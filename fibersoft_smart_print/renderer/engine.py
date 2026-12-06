"""Design JSON -> print HTML.

Layout model
------------
* Page header and footer are fixed-height "bands" of freely positioned elements. In the PDF they
  are rendered by the PDF engine on every page (`#header-html` / `#footer-html`), optionally with a
  different first-page band.
* The body is a vertical stack of sections:
    - free sections: fixed height, elements absolutely positioned (millimetres) inside
    - table sections: a child table (or computed source) that grows, paginates and repeats its
      header row on every page
    - page breaks
* All sizes are millimetres, font sizes points. The same CSS is used by the browser print view,
  the studio preview and the PDF, so the output matches the editor.
"""

import base64
import html as _html
import json
import mimetypes
import os
import re
from urllib.parse import unquote

import frappe
from frappe import _
from frappe.utils import cint, cstr, flt, now_datetime
from frappe.utils.html_utils import sanitize_html

from .codes import code128_svg, qr_svg
from .icons import icon_data_uri
from .resolver import Resolved, Resolver
from .schema import PAPER_SIZES, normalize_design
from .tables import get_rows

THEME_DEFAULTS = {
	"primary": "#1f4e79",
	"accent": "#2e86de",
	"text": "#1f2933",
	"muted": "#6b7280",
	"border": "#d1d5db",
	"header_bg": "#1f4e79",
	"header_color": "#ffffff",
	"zebra": "#f5f7fa",
	"body": "Helvetica, Arial, sans-serif",
	"heading": "Helvetica, Arial, sans-serif",
	"font_size": 9.5,
}

TOKEN_RE = re.compile(r"\{([A-Za-z_][\w.]*)(?:\|([a-z]+)(?::([^}]*))?)?\}")
MAX_FILE_BYTES = 4 * 1024 * 1024


def esc(s):
	return _html.escape(cstr(s), quote=True)


def mm(v):
	return f"{flt(v, 3):g}mm"


def get_settings():
	try:
		s = frappe.get_cached_doc("Smart Print Settings")
		return frappe._dict(s.as_dict())
	except Exception:
		return frappe._dict(allow_expressions=1)


def theme_from_record(name):
	out = dict(THEME_DEFAULTS)
	if not name or not frappe.db.exists("Smart Print Theme", name):
		return out
	t = frappe.get_cached_doc("Smart Print Theme", name)
	mapping = {
		"primary": "primary_color", "accent": "accent_color", "text": "text_color", "muted": "muted_color",
		"border": "border_color", "header_bg": "table_header_bg", "header_color": "table_header_color",
		"zebra": "zebra_color", "body": "font_family", "heading": "heading_font_family",
		"font_size": "base_font_size",
	}
	for k, f in mapping.items():
		if t.get(f):
			out[k] = t.get(f)
	return out


class Renderer:
	def __init__(self, design, doc, template_name=None, theme_name=None, mode="print"):
		self.design = normalize_design(design)
		self.doc = doc
		self.mode = mode
		self.template_name = template_name or ""
		self.settings = get_settings()
		self.r = Resolver(doc, self.settings)
		self.ev = self.r.evaluator
		theme_name = theme_name or self.settings.get("default_theme")
		self.theme = theme_from_record(theme_name)
		self.theme.update(self.design.get("theme") or {})
		self.warnings = []
		self._files = {}
		p = self.design["page"]
		m = p["margin"]
		self.page = p
		self.cw = p["width"] - m["left"] - m["right"]

	# ------------------------------------------------------------------ theme helpers

	def color(self, v, default=""):
		v = cstr(v)
		if not v:
			return default
		if v.startswith("@"):
			return self.theme.get(v[1:]) or THEME_DEFAULTS.get(v[1:]) or default
		return v

	def font(self, v):
		v = cstr(v)
		if not v:
			return ""
		if v == "@heading":
			return self.theme.get("heading")
		if v == "@body":
			return self.theme.get("body")
		return v

	# ------------------------------------------------------------------ files

	def file_uri(self, src):
		"""Inline local files as data URIs so the PDF never needs network access to the site."""
		src = cstr(src).strip()
		if not src:
			return ""
		if src.startswith("data:image/"):
			return src
		if src in self._files:
			return self._files[src]
		path, base = None, None
		clean = unquote(src.split("?", 1)[0])
		if clean.startswith("/files/"):
			base = os.path.realpath(frappe.get_site_path("public", "files"))
			path = os.path.join(base, clean[len("/files/"):])
		elif clean.startswith("/private/files/"):
			base = os.path.realpath(frappe.get_site_path("private", "files"))
			path = os.path.join(base, clean[len("/private/files/"):])
			if not self._may_read_private(src):
				path = None
		elif clean.startswith("/assets/"):
			base = os.path.realpath(os.path.join(frappe.local.sites_path, "assets"))
			path = os.path.join(base, clean[len("/assets/"):])
		uri = ""
		if path:
			real = os.path.realpath(path)
			if real.startswith(base + os.sep) and os.path.isfile(real) and os.path.getsize(real) <= MAX_FILE_BYTES:
				mime = mimetypes.guess_type(real)[0] or "application/octet-stream"
				if real.lower().endswith(".svg"):
					mime = "image/svg+xml"
				with open(real, "rb") as fh:
					uri = f"data:{mime};base64," + base64.b64encode(fh.read()).decode()
		self._files[src] = uri
		return uri

	def _may_read_private(self, url):
		if frappe.db.exists("Smart Print Asset", {"file": url}):
			return True
		if self.doc is not None and frappe.db.exists(
			"File", {"file_url": url, "attached_to_doctype": self.doc.doctype, "attached_to_name": self.doc.name}
		):
			return True
		if url == self.r.company().get("logo"):
			return True
		name = frappe.db.get_value("File", {"file_url": url}, "name")
		if name:
			try:
				return frappe.get_doc("File", name).is_downloadable()
			except Exception:
				return False
		return False

	# ------------------------------------------------------------------ text tokens

	def tokens(self, text, row=None, html_ok=False):
		"""Replace {field|format:arg} tokens in a literal text. Returns HTML."""
		out = []
		pos = 0
		for m in TOKEN_RE.finditer(text or ""):
			out.append(esc(text[pos : m.start()]))
			path, ftype, arg = m.group(1), m.group(2), m.group(3)
			fmt = {}
			if ftype:
				fmt["type"] = ftype
				if ftype in ("date", "datetime") and arg:
					fmt["date_format"] = arg
				elif arg and arg.isdigit():
					fmt["decimals"] = int(arg)
			res = self.r.resolve(path, row)
			val, is_html = self.r.format(res, fmt)
			if is_html:
				out.append(val if html_ok else esc(frappe.utils.strip_html(val)))
			else:
				out.append(esc(val))
			pos = m.end()
		out.append(esc((text or "")[pos:]))
		return "".join(out)

	def token_text(self, text, row=None):
		"""Like tokens() but plain text (for QR / barcode values and watermarks)."""
		return _html.unescape(frappe.utils.strip_html(self.tokens(text, row)))

	# ------------------------------------------------------------------ css

	def band_heights(self):
		d = self.design
		hh = fh = 0
		if d["header"]["enabled"]:
			hh = d["header"]["height"]
			if d["header"]["first_page"]["enabled"]:
				hh = max(hh, d["header"]["first_page"]["height"])
		if d["footer"]["enabled"]:
			fh = d["footer"]["height"]
			if d["footer"]["first_page"]["enabled"]:
				fh = max(fh, d["footer"]["first_page"]["height"])
		return hh, fh

	def pdf_option_css(self):
		p = self.page
		m = p["margin"]
		hh, fh = self.band_heights()
		opts = [
			f"margin-top: {mm(m['top'] + hh)}",
			f"margin-bottom: {mm(m['bottom'] + fh)}",
			f"margin-left: {mm(m['left'])}",
			f"margin-right: {mm(m['right'])}",
			"header-spacing: 0",
		]
		if p["size"] in PAPER_SIZES:
			opts.append(f"page-size: {p['size']}")
			opts.append(f"orientation: {p['orientation']}")
		else:
			opts.append(f"page-width: {mm(p['width'])}")
			opts.append(f"page-height: {mm(p['height'])}")
		return ".print-format { " + "; ".join(opts) + "; }"

	def css(self):
		p = self.page
		m = p["margin"]
		hh, fh = self.band_heights()
		t = self.theme
		font_faces = []
		for f in self.design.get("fonts") or []:
			uri = self.file_uri(f["src"])
			if uri:
				fmt = "truetype"
				if ".woff2" in f["src"]:
					fmt = "woff2"
				elif ".woff" in f["src"]:
					fmt = "woff"
				elif ".otf" in f["src"]:
					fmt = "opentype"
				font_faces.append(
					f"@font-face {{ font-family: '{f['family']}'; src: url({uri}) format('{fmt}'); }}"
				)
		return f"""
{''.join(font_faces)}
{self.pdf_option_css()}
@page {{ size: {mm(p['width'])} {mm(p['height'])}; margin: {mm(m['top'] + hh)} {mm(m['right'])} {mm(m['bottom'] + fh)} {mm(m['left'])}; }}
@media print {{
	html, html body {{ margin: 0 !important; padding: 0 !important; background: transparent !important; }}
	html body .print-format, html body .print-format .wrapper, html body .print-format-gutter {{
		margin: 0 !important; padding: 0 !important; width: auto !important; max-width: none !important;
		min-height: 0 !important; box-shadow: none !important; border: 0 !important; }}
}}
@media screen {{
	html body .print-format {{ width: {mm(p['width'])} !important; max-width: none !important;
		min-height: {mm(p['height'])}; padding: {mm(m['top'])} {mm(m['right'])} {mm(m['bottom'])} {mm(m['left'])} !important;
		margin: 0 auto !important; box-sizing: border-box; }}
	.fsp-wrap > #header-html, .fsp-wrap > #footer-html {{ display: none !important; }}
}}
.fsp-root {{ position: relative; width: {mm(self.cw)}; font-family: {t['body']}; font-size: {flt(t['font_size'])}pt;
	color: {t['text']}; line-height: 1.3; text-align: left; -webkit-print-color-adjust: exact; }}
.fsp-root[dir=rtl], .fsp-wrap[dir=rtl] .fsp-root {{ text-align: right; }}
.fsp-root * {{ box-sizing: border-box; }}
.fsp-band, .fsp-sec {{ position: relative; width: 100%; }}
.fsp-el {{ position: absolute; }}
.fsp-cw {{ display: table; width: 100%; height: 100%; table-layout: fixed; }}
.fsp-c {{ display: table-cell; }}
.fsp-t {{ white-space: pre-wrap; word-wrap: break-word; }}
.fsp-img {{ width: 100%; height: 100%; background-repeat: no-repeat; }}
.fsp-rich p {{ margin: 0 0 0.8mm 0; }} .fsp-rich ul, .fsp-rich ol {{ margin: 0; padding-left: 5mm; }}
.fsp-rich table {{ border-collapse: collapse; }}
.fsp-lbl {{ display: inline-block; vertical-align: top; }}
.fsp-keep {{ page-break-inside: avoid; }}
.fsp-break {{ page-break-before: always; }}
.fsp-table {{ width: 100%; border-collapse: collapse; table-layout: fixed; }}
.fsp-table thead {{ display: table-header-group; }}
.fsp-table.fsp-norepeat thead {{ display: table-row-group; }}
.fsp-table tr.fsp-avoid, .fsp-table tr.fsp-avoid td {{ page-break-inside: avoid; }}
.fsp-table th, .fsp-table td {{ vertical-align: top; word-wrap: break-word; overflow: hidden; }}
.fsp-table td.fsp-nowrap {{ white-space: nowrap; }}
.fsp-table img {{ max-width: 100%; }}
.fsp-wm {{ position: absolute; left: 0; right: 0; top: 30%; text-align: center; pointer-events: none; z-index: 9999; }}
"""

	# ------------------------------------------------------------------ element rendering

	def box_css(self, el):
		st = el["style"]
		css = [
			f"left:{mm(el['x'])}",
			f"top:{mm(el['y'])}",
			f"width:{mm(el['w'])}",
			f"height:{mm(el['h'])}",
			f"z-index:{el['z']}",
		]
		if el["rotation"]:
			css += [f"-webkit-transform:rotate({el['rotation']:g}deg)", f"transform:rotate({el['rotation']:g}deg)"]
		if st["opacity"] < 1:
			css.append(f"opacity:{st['opacity']:g}")
		bg = self.color(st["bg"])
		if bg:
			css.append(f"background-color:{bg}")
		bw = st["border_width"]
		if bw:
			bc = self.color(st["border_color"], "#000")
			b = f"{mm(bw)} {st['border_style']} {bc}"
			sides = {
				"all": ("top", "right", "bottom", "left"), "top": ("top",), "bottom": ("bottom",),
				"left": ("left",), "right": ("right",), "top-bottom": ("top", "bottom"), "left-right": ("left", "right"),
			}[st["border_sides"]]
			css += [f"border-{s}:{b}" for s in sides]
		if el["type"] == "shape" and el["props"].get("shape") == "ellipse":
			css.append("border-radius:50%")
		elif st["radius"]:
			css.append(f"border-radius:{mm(st['radius'])}")
		if st["padding"]:
			css.append(f"padding:{mm(st['padding'])}")
		if st["shadow"]:
			css.append("box-shadow:0 0.4mm 1.4mm rgba(0,0,0,0.18)")
		if st["overflow"] == "hidden":
			css.append("overflow:hidden")
		return ";".join(css)

	def text_css(self, st):
		css = []
		ff = self.font(st["font_family"])
		if ff:
			css.append(f"font-family:{ff}")
		css.append(f"font-size:{st['font_size']:g}pt")
		if st["font_weight"] != "400":
			css.append(f"font-weight:{st['font_weight']}")
		if st["italic"]:
			css.append("font-style:italic")
		css.append(f"color:{self.color(st['color'], self.theme['text'])}")
		align = st["align"]
		if align in ("start", "end"):
			align = {"start": "left", "end": "right"}[align]
			if self.design["direction"] == "rtl":
				align = "right" if align == "left" else "left"
		css.append(f"text-align:{align}")
		css.append(f"line-height:{st['line_height']:g}")
		if st["letter_spacing"]:
			css.append(f"letter-spacing:{st['letter_spacing']:g}pt")
		if st["decoration"] != "none":
			css.append(f"text-decoration:{st['decoration']}")
		if st["transform"] != "none":
			css.append(f"text-transform:{st['transform']}")
		return ";".join(css)

	def wrap_text(self, el, inner):
		st = el["style"]
		return (
			f'<div class="fsp-cw"><div class="fsp-c" style="vertical-align:{st["valign"]};{self.text_css(st)}">'
			f"{inner}</div></div>"
		)

	def bg_image(self, uri, fit="contain", position="center"):
		if not uri:
			return ""
		size = {"contain": "contain", "cover": "cover", "fill": "100% 100%"}.get(fit, "contain")
		pos = {"center": "center center", "left": "left center", "right": "right center",
		       "top": "center top", "bottom": "center bottom"}.get(position, "center center")
		return (
			f'<div class="fsp-img" style="background-image:url({uri});background-size:{size};'
			f'-webkit-background-size:{size};background-position:{pos}"></div>'
		)

	def element_inner(self, el, band=None):
		"""Return inner HTML, or None when the element is hidden for this document."""
		if el["hidden"]:
			return None
		if el["visible_if"] and not self.ev.truthy(el["visible_if"]):
			return None
		try:
			return getattr(self, "el_" + el["type"])(el, band)
		except Exception as e:
			self.warnings.append(f"{el.get('name') or el['type']}: {e}")
			return ""

	def element(self, el, band=None, inner=None, dy=0.0):
		if inner is None:
			inner = self.element_inner(el, band)
		if inner is None:
			return ""
		if dy:
			el = dict(el, y=el["y"] - dy)
		return f'<div class="fsp-el fsp-{el["type"]}" style="{self.box_css(el)}">{inner}</div>'

	# each el_* returns inner HTML (or None to hide the element)

	def el_text(self, el, band):
		html = self.tokens(el["props"].get("text", ""))
		return self.wrap_text(el, f'<div class="fsp-t">{html}</div>')

	def el_rich_text(self, el, band):
		p = el["props"]
		if p.get("field"):
			val, is_html = self.r.format(self.r.resolve(p["field"]))
			html = val if is_html else esc(val).replace("\n", "<br>")
		else:
			html = sanitize_html(self.tokens(p.get("text", ""), html_ok=True).replace("&lt;", "<").replace("&gt;", ">"))
		return self.wrap_text(el, f'<div class="fsp-rich">{html}</div>')

	def el_field(self, el, band):
		p = el["props"]
		res = self.r.resolve(p.get("field"))
		val, is_html = self.r.format(res, p.get("format"))
		if not val:
			if p.get("hide_if_empty"):
				return None
			val, is_html = p.get("empty_text") or "", False
		value_html = f'<span class="fsp-rich">{val}</span>' if is_html else f'<span class="fsp-t">{esc(val)}</span>'
		if p.get("show_label"):
			label = p.get("label") or (res.df.label if res.df and res.df.get("label") else p.get("field"))
			lcolor = self.color(p.get("label_color"), self.theme["muted"])
			if p.get("label_position") == "top":
				value_html = (
					f'<div style="color:{lcolor};font-weight:{p.get("label_weight", "600")};font-size:0.85em">{esc(_(label))}</div>'
					f"<div>{value_html}</div>"
				)
			else:
				value_html = (
					f'<span class="fsp-lbl" style="width:{mm(p.get("label_width", 28))};color:{lcolor};'
					f'font-weight:{p.get("label_weight", "600")}">{esc(_(label))}</span>{value_html}'
				)
		return self.wrap_text(el, value_html)

	def el_amount_words(self, el, band):
		p = el["props"]
		from frappe.utils import money_in_words

		if p.get("field"):
			res = self.r.resolve(p["field"])
			currency = self.r.currency_for(res, {"currency_field": p.get("currency_field")})
			text = money_in_words(flt(res.value), currency) if res.value not in (None, "") else ""
		else:
			text = cstr(self.r.special("__amount_in_words").value)
		return self.wrap_text(el, f'<span class="fsp-t">{esc(p.get("prefix", ""))}{esc(text)}</span>')

	def el_expression(self, el, band):
		p = el["props"]
		value = self.ev.eval(p.get("expr"))
		text, is_html = self.r.format(Resolved(value), p.get("format"))
		if not text and p.get("hide_if_empty"):
			return None
		return self.wrap_text(el, f'<span class="fsp-t">{esc(p.get("prefix", ""))}{esc(text)}</span>')

	def el_date_time(self, el, band):
		p = el["props"]
		from frappe.utils import format_datetime, format_time, formatdate

		now = now_datetime()
		if p.get("what") == "time":
			text = format_time(now)
		elif p.get("what") == "datetime":
			text = format_datetime(now)
		else:
			text = formatdate(now.date(), p.get("date_format") or None)
		return self.wrap_text(el, f'<span class="fsp-t">{esc(p.get("prefix", ""))}{esc(text)}</span>')

	def el_image(self, el, band):
		p = el["props"]
		src = p.get("src")
		if p.get("field"):
			src = cstr(self.r.resolve(p["field"]).value) or src
		return self.bg_image(self.file_uri(src), p.get("fit"), p.get("position"))

	def el_logo(self, el, band):
		p = el["props"]
		src = ""
		if p.get("source") == "custom":
			src = p.get("src")
		elif p.get("source") == "letter_head":
			lh = self.doc.get("letter_head") if self.doc else None
			lh = lh or frappe.db.get_value("Letter Head", {"is_default": 1}, "name")
			if lh:
				src = frappe.db.get_value("Letter Head", lh, "image")
		else:
			src = self.r.company().get("logo") or p.get("src")
		return self.bg_image(self.file_uri(src), p.get("fit"), p.get("position"))

	def el_stamp(self, el, band):
		p = el["props"]
		return self.bg_image(self.file_uri(p.get("src")), p.get("fit"), "center")

	def el_signature(self, el, band):
		p = el["props"]
		st = el["style"]
		img_h = el["h"] * flt(p.get("image_height", 60)) / 100.0
		img = self.bg_image(self.file_uri(p.get("src")), "contain", "bottom") if p.get("src") else ""
		line = ""
		if p.get("show_line", True):
			line = f'border-top:{mm(0.3)} solid {self.color(st["border_color"], "#333")};'
		label = self.tokens(p.get("label", ""))
		sub = self.tokens(p.get("sub_label", ""))
		return (
			f'<div style="height:{mm(img_h)}">{img}</div>'
			f'<div style="{line}padding-top:1mm;{self.text_css(st)}"><div>{label}</div>'
			+ (f'<div style="font-size:0.85em;color:{self.theme["muted"]}">{sub}</div>' if sub else "")
			+ "</div>"
		)

	def el_shape(self, el, band):
		return ""

	def el_line(self, el, band):
		p = el["props"]
		t = flt(p.get("thickness", 0.3))
		color = self.color(p.get("color"), self.theme["border"])
		style = p.get("line_style", "solid")
		if p.get("orientation") == "v":
			return (f'<div style="position:absolute;top:0;bottom:0;left:50%;margin-left:-{mm(t / 2)};'
			        f'border-left:{mm(t)} {style} {color}"></div>')
		return (f'<div style="position:absolute;left:0;right:0;top:50%;margin-top:-{mm(t / 2)};'
		        f'border-top:{mm(t)} {style} {color}"></div>')

	def el_qrcode(self, el, band):
		p = el["props"]
		value = self.token_text(p.get("value", "")) or (self.doc.name if self.doc else "")
		return self.bg_image(qr_svg(value, self.color(p.get("color"), "#000000")), "contain")

	def el_barcode(self, el, band):
		p = el["props"]
		value = self.token_text(p.get("value", "")) or (self.doc.name if self.doc else "")
		uri = code128_svg(value, self.color(p.get("color"), "#000000"))
		if not p.get("show_text"):
			return self.bg_image(uri, "fill")
		st = el["style"]
		text_h = max(st["font_size"] * 0.3528 * 1.4, 2.5)
		bar_h = max(el["h"] - text_h, 1)
		return (
			f'<div style="height:{mm(bar_h)}">{self.bg_image(uri, "fill")}</div>'
			f'<div style="text-align:center;font-size:{st["font_size"]:g}pt;line-height:1.2;'
			f'color:{self.color(p.get("color"), "#000")};letter-spacing:0.5pt">{esc(value)}</div>'
		)

	def el_page_number(self, el, band):
		fmt = el["props"].get("format") or "Page {page} of {total}"
		in_pdf_band = band in ("header", "footer")
		page = '<span class="fsp-pg">1</span>' if in_pdf_band else "1"
		total = '<span class="fsp-tp">1</span>' if in_pdf_band else "1"
		html = esc(_(fmt)).replace("{page}", page).replace("{total}", total)
		return self.wrap_text(el, f'<span class="fsp-t">{html}</span>')

	def el_icon(self, el, band):
		p = el["props"]
		return self.bg_image(icon_data_uri(p.get("icon") or "info", self.color(p.get("color"), self.theme["primary"])))

	# ------------------------------------------------------------------ bands & sections

	def elements_html(self, elements, band=None, collapse=False):
		"""Render elements. With collapse=True, the vertical space of hidden elements is removed
		(elements below move up) wherever no visible element shares that space. Returns html and
		the total height removed."""
		ordered = sorted(elements, key=lambda e: e["z"])
		rendered = [(e, self.element_inner(e, band)) for e in ordered]
		if not collapse:
			return "".join(self.element(e, band, inner) for e, inner in rendered), 0.0
		visible = [e for e, inner in rendered if inner is not None and not e["hidden"]]
		hidden = [e for e, inner in rendered if inner is None and not e["hidden"]]

		def xoverlap(a, b):
			return a["x"] < b["x"] + b["w"] - 0.01 and b["x"] < a["x"] + a["w"] - 0.01

		def free_intervals(scope=None):
			ivs = []
			for h in hidden:
				if scope is not None and not xoverlap(h, scope):
					continue
				lo, hi = h["y"], h["y"] + h["h"]
				for v in visible:
					if (scope is None or xoverlap(v, scope)) and v["y"] < hi - 0.01 and v["y"] + v["h"] > lo + 0.01:
						lo = hi  # space is still used by a visible element
						break
				if hi > lo:
					ivs.append((lo, hi))
			ivs.sort()
			merged = []
			for lo, hi in ivs:
				if merged and lo <= merged[-1][1]:
					merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
				else:
					merged.append((lo, hi))
			return merged

		html = []
		for e, inner in rendered:
			if inner is None:
				continue
			dy = sum(hi - lo for lo, hi in free_intervals(e) if hi <= e["y"] + 0.01)
			html.append(self.element(e, band, inner, dy))
		removed = sum(hi - lo for lo, hi in free_intervals(None))
		return "".join(html), removed

	def band_div(self, elements, height, band, extra_class=""):
		radius_fix = ""
		html, _r = self.elements_html(elements, band)
		return f'<div class="fsp-band {extra_class}" style="height:{mm(height)}{radius_fix}">{html}</div>'

	def band_variants(self, key):
		b = self.design[key]
		if not b["enabled"]:
			return None
		rest = self.band_div(b["elements"], b["height"], key, "fsp-rest")
		first = None
		if b["first_page"]["enabled"]:
			first = self.band_div(b["first_page"]["elements"], b["first_page"]["height"], key, "fsp-first")
		return first, rest

	PAGE_SCRIPT = (
		"<script>(function(){var s=window.location.search.substring(1).split('&'),v={};"
		"for(var i=0;i<s.length;i++){var z=s[i].split('=');v[z[0]]=decodeURIComponent(z[1]||'');}"
		"var p=parseInt(v.page||'1',10),t=parseInt(v.topage||'1',10);"
		"var f=document.getElementsByClassName('fsp-first'),r=document.getElementsByClassName('fsp-rest');"
		"for(i=0;i<f.length;i++){f[i].style.display=(p==1)?'block':'none';}"
		"for(i=0;i<r.length;i++){r[i].style.display=(p==1&&f.length)?'none':'block';}"
		"var a=document.getElementsByClassName('fsp-pg'),b=document.getElementsByClassName('fsp-tp');"
		"for(i=0;i<a.length;i++){a[i].innerHTML=p;}for(i=0;i<b.length;i++){b[i].innerHTML=t;}"
		"})();</script>"
	)

	def pdf_band(self, key):
		v = self.band_variants(key)
		if not v:
			return ""
		first, rest = v
		m = self.page["margin"]
		inner = (first or "") + rest
		pad = f"padding-top:{mm(m['top'])}" if key == "header" else ""
		dir_attr = self.design["direction"]
		return (
			f'<div id="{key}-html" class="visible-pdf">'
			f'<div class="fsp-root" dir="{dir_attr}" style="{pad}">{inner}</div>{self.PAGE_SCRIPT}</div>'
		)

	def screen_band(self, key):
		v = self.band_variants(key)
		if not v:
			return ""
		first, rest = v
		chosen = (first or rest) if key == "header" else rest
		chosen = chosen.replace("fsp-first", "").replace("fsp-rest", "")
		return f'<div class="fsp-root hidden-pdf fsp-screen-{key}" dir="{self.design["direction"]}">{chosen}</div>'

	def section(self, s):
		if s.get("visible_if") and not self.ev.truthy(s["visible_if"]):
			return ""
		if s["type"] == "page_break":
			return '<div class="fsp-break"></div>'
		cls = ["fsp-sec"]
		if s.get("page_break_before"):
			cls.append("fsp-break")
		css = []
		if s.get("margin_top"):
			css.append(f"margin-top:{mm(s['margin_top'])}")
		if s.get("margin_bottom"):
			css.append(f"margin-bottom:{mm(s['margin_bottom'])}")
		bg = self.color(s.get("bg"))
		if bg:
			css.append(f"background-color:{bg}")
		if s["type"] == "free":
			if s.get("keep_together", True):
				cls.append("fsp-keep")
			body, removed = self.elements_html(s.get("elements") or [], collapse=s.get("collapse_empty"))
			css.append(f"height:{mm(max(s['height'] - removed, 1))}")
		else:
			body = self.table(s["table"])
		return f'<div class="{" ".join(cls)}" style="{";".join(css)}">{body}</div>'

	# ------------------------------------------------------------------ tables

	def cell(self, col, row, index):
		"""Return (html, numeric_value, df) for one cell."""
		ctype = col["type"]
		fmt = col.get("format") or {}
		if ctype == "serial":
			return esc(index + 1), None, None
		if ctype == "expression":
			val = self.ev.eval(col.get("expr"), row)
			text, is_html = self.r.format(Resolved(val), fmt)
			num = flt(val) if isinstance(val, (int, float)) else None
			return (text if is_html else esc(text)), num, None
		if ctype == "template":
			html = self.tokens(col.get("template", ""), row, html_ok=True).replace("\n", "<br>")
			return html, None, None
		res = self.r.resolve(col.get("field"), row)
		if ctype == "image":
			uri = self.file_uri(res.value) if res.value else ""
			if not uri:
				return "", None, None
			return f'<img src="{uri}" style="max-height:{mm(col.get("image_height", 14))};max-width:100%">', None, None
		text, is_html = self.r.format(res, fmt)
		num = None
		if res.value not in (None, "") and (
			(res.df and res.df.fieldtype in ("Currency", "Float", "Int", "Percent"))
			or isinstance(res.value, (int, float)) and not isinstance(res.value, bool)
		):
			num = flt(res.value)
		html = f'<div class="fsp-rich">{text}</div>' if is_html else esc(text)
		return html, num, res

	def table(self, t):
		rows = get_rows(t["source"], self.doc, self.r)
		if t.get("row_filter"):
			rows = [r for r in rows if self.ev.truthy(t["row_filter"], r)]
		cols = [c for c in t["columns"] if not c.get("visible_if") or self.ev.truthy(c["visible_if"])]
		if not cols:
			return ""

		matrix = []
		for i, row in enumerate(rows):
			matrix.append([self.cell(c, row, i) for c in cols])

		if t.get("hide_empty_rows"):
			keep = []
			for cells in matrix:
				content = [h for (h, n, d), c in zip(cells, cols) if c["type"] != "serial"]
				if any(re.sub(r"<[^>]+>", "", h).strip() for h in content):
					keep.append(cells)
			matrix = keep
			# renumber serials
			for i, cells in enumerate(matrix):
				for j, c in enumerate(cols):
					if c["type"] == "serial":
						cells[j] = (esc(i + 1), None, None)

		# drop columns that are empty in every row when asked
		drop = set()
		for j, c in enumerate(cols):
			if c.get("hide_if_empty") and matrix and all(
				not re.sub(r"<[^>]+>", "", cells[j][0]).strip()
				or (cells[j][1] is not None and flt(cells[j][1]) == 0)
				for cells in matrix
			):
				drop.add(j)
			elif c.get("hide_if_empty") and not matrix:
				drop.add(j)
		if drop and len(drop) < len(cols):
			cols = [c for j, c in enumerate(cols) if j not in drop]
			matrix = [[cell for j, cell in enumerate(cells) if j not in drop] for cells in matrix]

		total_w = sum(c["width"] for c in cols) or 1
		bc = self.color(t["border_color"], self.theme["border"])
		bw = mm(t["border_width"]) if t["border_width"] else "0"
		pad = mm(t["cell_padding"])
		mode = t["border"]

		def cell_border(is_header=False):
			if mode == "grid":
				return f"border:{bw} solid {bc};"
			if mode == "horizontal":
				return f"border-bottom:{bw} solid {bc};"
			if mode == "header" and is_header:
				return f"border-bottom:{mm(max(t['border_width'], 0.3))} solid {bc};"
			return ""

		table_css = [f"font-size:{t['font_size']:g}pt", f"color:{self.color(t['color'], self.theme['text'])}"]
		if t.get("font_family"):
			table_css.append(f"font-family:{self.font(t['font_family'])}")
		if mode == "outer":
			table_css.append(f"border:{bw} solid {bc}")

		cls = "fsp-table" + ("" if t.get("repeat_header", True) else " fsp-norepeat")
		out = [f'<table class="{cls}" style="{";".join(table_css)}"><colgroup>']
		for c in cols:
			out.append(f'<col style="width:{c["width"] * 100.0 / total_w:.3f}%">')
		out.append("</colgroup>")

		if t.get("show_header", True):
			hbg = self.color(t["header_bg"])
			hcol = self.color(t["header_color"], self.theme["text"])
			hfs = f"font-size:{t['header_font_size']:g}pt;" if t.get("header_font_size") else ""
			out.append("<thead><tr>")
			for c in cols:
				align = c.get("header_align") or c["align"]
				out.append(
					f'<th style="text-align:{align};padding:{pad};{cell_border(True)}'
					f'{"background-color:" + hbg + ";" if hbg else ""}color:{hcol};font-weight:{t["header_weight"]};{hfs}">'
					f"{esc(_(c['label']))}</th>"
				)
			out.append("</tr></thead>")

		out.append("<tbody>")
		zebra = self.color(t["zebra_color"]) if t.get("zebra") else ""
		row_cls = ' class="fsp-avoid"' if t.get("avoid_row_split", True) else ""
		if not matrix and t.get("empty_text"):
			out.append(f'<tr><td colspan="{len(cols)}" style="padding:{pad};text-align:center;color:{self.theme["muted"]}">'
			           f"{esc(t['empty_text'])}</td></tr>")
		for i, cells in enumerate(matrix):
			bg = f"background-color:{zebra};" if zebra and i % 2 == 1 else ""
			out.append(f"<tr{row_cls}>")
			for c, (h, n, d) in zip(cols, cells):
				weight = "font-weight:600;" if c.get("bold") else ""
				nowrap = "" if c.get("wrap", True) else ' class="fsp-nowrap"'
				out.append(f'<td{nowrap} style="text-align:{c["align"]};padding:{pad};{cell_border()}{bg}{weight}">{h}</td>')
			out.append("</tr>")

		if t.get("show_totals") and matrix:
			tbg = self.color(t.get("totals_bg"))
			out.append(f"<tr{row_cls}>")
			label_done = False
			lead = 0
			for c in cols:
				if c.get("total", "none") == "none":
					lead += 1
				else:
					break
			if lead:
				out.append(
					f'<td colspan="{lead}" style="text-align:right;padding:{pad};font-weight:700;{cell_border()}'
					f'{"background-color:" + tbg + ";" if tbg else ""}">{esc(_(t["totals_label"]))}</td>'
				)
				label_done = True
			for j, c in enumerate(cols[lead:], start=lead):
				agg = c.get("total", "none")
				val_html = ""
				if agg != "none":
					nums = [cells[j][1] for cells in matrix if cells[j][1] is not None]
					if agg == "count":
						v = len(nums)
					elif agg == "avg":
						v = (sum(nums) / len(nums)) if nums else 0
					else:
						v = sum(nums)
					ref = next((cells[j][2] for cells in matrix if cells[j][2] is not None), None)
					res = Resolved(v, ref.df if ref else None, ref.ctx if ref else None)
					if agg == "count":
						res = Resolved(v)
					text, _h = self.r.format(res, c.get("format"))
					val_html = esc(text)
				elif not label_done:
					val_html = esc(_(t["totals_label"]))
					label_done = True
				out.append(
					f'<td style="text-align:{c["align"]};padding:{pad};font-weight:700;{cell_border()}'
					f'{"background-color:" + tbg + ";" if tbg else ""}">{val_html}</td>'
				)
			out.append("</tr>")
		out.append("</tbody></table>")
		return "".join(out)

	# ------------------------------------------------------------------ page-level extras

	def watermark_spec(self):
		wm = self.design["watermark"]
		if not wm["enabled"]:
			return None
		if wm.get("condition") and not self.ev.truthy(wm["condition"]):
			return None
		text = self.token_text(wm.get("text") or "")
		if not text.strip():
			return None
		return {
			"text": text,
			"opacity": wm["opacity"],
			"angle": wm["angle"],
			"font_size": wm["font_size"],
			"color": self.color(wm["color"], "#000000"),
			"font": self.theme["heading"],
		}

	def background_spec(self):
		bg = self.design["background"]
		if not bg["enabled"] or not bg["src"]:
			return None
		uri = self.file_uri(bg["src"])
		if not uri:
			return None
		return {"src": uri, "opacity": bg["opacity"], "fit": bg["fit"]}

	# ------------------------------------------------------------------ output

	def render(self):
		d = self.design
		body = "".join(self.section(s) for s in d["sections"])
		wm = self.watermark_spec()
		bg = self.background_spec()
		spec = {
			"v": 1,
			"watermark": wm,
			"background": bg,
			"ref": {
				"doctype": self.doc.doctype if self.doc else "",
				"name": self.doc.name if self.doc else "",
				"template": self.template_name,
			},
		}
		spec_b64 = base64.b64encode(json.dumps(spec, default=str).encode()).decode()
		screen_wm = ""
		if wm:
			screen_wm = (
				f'<div class="fsp-wm hidden-pdf" style="opacity:{wm["opacity"]:g};font-size:{wm["font_size"]:g}pt;'
				f'color:{wm["color"]};-webkit-transform:rotate({wm["angle"]:g}deg);transform:rotate({wm["angle"]:g}deg);'
				f'font-family:{wm["font"]};font-weight:700">{esc(wm["text"])}</div>'
			)
		direction = d["direction"]
		parts = [
			f"<style>{self.css()}</style>",
			f'<div class="fsp-wrap" dir="{direction}" data-fsp-template="{esc(self.template_name)}">',
			self.pdf_band("header"),
			self.pdf_band("footer"),
			self.screen_band("header"),
			f'<div class="fsp-root fsp-body" dir="{direction}">{screen_wm}{body}</div>',
			self.screen_band("footer"),
			f'<div id="fsp-pdf-spec" style="display:none" data-spec="{spec_b64}"></div>',
			"</div>",
		]
		return "".join(parts)


def full_html(fragment, title="", direction="ltr", screen=False):
	"""Wrap a rendered fragment in a complete HTML document (studio preview / direct PDF)."""
	from frappe.utils.jinja_globals import include_style

	try:
		css_link = include_style("print.bundle.css")
	except Exception:
		css_link = ""
	screen_css = ""
	if screen:
		screen_css = (
			"<style>@media screen{html,body{background:#e9ecf1 !important;margin:0}"
			".print-format-gutter{padding:8mm 0}"
			"html body .print-format{background:#fff;box-shadow:0 2px 12px rgba(15,23,42,.18)}}</style>"
		)
	return (
		f'<!DOCTYPE html><html dir="{direction}"><head><meta charset="utf-8"><title>{esc(title)}</title>'
		f"{css_link}{screen_css}</head><body>"
		f'<div class="print-format-gutter"><div class="print-format">{fragment}</div></div></body></html>'
	)


def render_design(design, doc, template_name=None, theme_name=None, mode="print"):
	r = Renderer(design, doc, template_name=template_name, theme_name=theme_name, mode=mode)
	html = r.render()
	return html, r


def render_template_for_doc(doc, template_name):
	tpl = frappe.get_cached_doc("Smart Print Template", template_name)
	html, r = render_design(tpl.get_design(), doc, template_name=template_name, theme_name=tpl.theme)
	return html
