"""Builds ready-made designs from (style x document profile).

Key format:  "<style>:<profile>"   e.g. "modern:Sales Invoice", "corporate:payment_receipt",
             "minimal:__generic__" (any document type, built from its metadata).
"""

import copy

import frappe
from frappe import _

from fibersoft_smart_print.renderer.schema import default_design, new_id, normalize_design

from .profiles import LEDGER_DOCTYPES, PROFILES, VARIANTS

STYLES = {
	"modern": dict(title="Modern Professional", category="Modern Professional", primary="#1f4e79", accent="#2e86de",
	               font="Helvetica, Arial, sans-serif", heading="Helvetica, Arial, sans-serif", header="modern",
	               table_border="horizontal", zebra=True),
	"corporate": dict(title="Corporate", category="Corporate", primary="#0b3d91", accent="#f2a900",
	                  font="Helvetica, Arial, sans-serif", heading="Helvetica, Arial, sans-serif", header="band",
	                  table_border="grid", zebra=False),
	"minimal": dict(title="Minimal", category="Minimal", primary="#111827", accent="#9ca3af",
	                font="Helvetica, Arial, sans-serif", heading="Helvetica, Arial, sans-serif", header="minimal",
	                table_border="header", zebra=False, header_bg="", header_color="#111827"),
	"elegant": dict(title="Elegant", category="Elegant", primary="#7f1d1d", accent="#b45309",
	                font="Georgia, 'Times New Roman', serif", heading="Georgia, 'Times New Roman', serif",
	                header="centered", table_border="horizontal", zebra=False, header_bg="#fdf6ee", header_color="#7f1d1d"),
	"premium": dict(title="Premium", category="Premium", primary="#111827", accent="#b8860b",
	                font="Helvetica, Arial, sans-serif", heading="Georgia, 'Times New Roman', serif", header="dark",
	                table_border="horizontal", zebra=True, header_bg="#111827", header_color="#f5d78e"),
	"classic": dict(title="Classic", category="Classic", primary="#000000", accent="#444444",
	                font="'Times New Roman', Times, serif", heading="'Times New Roman', Times, serif", header="boxed",
	                table_border="grid", zebra=False, header_bg="#eeeeee", header_color="#000000"),
	"compact": dict(title="Compact", category="Compact", primary="#334155", accent="#0ea5e9",
	                font="Helvetica, Arial, sans-serif", heading="Helvetica, Arial, sans-serif", header="compact",
	                table_border="grid", zebra=True, font_size=8, compact=True),
	"retail": dict(title="Retail Receipt (80 mm)", category="Retail", primary="#000000", accent="#000000",
	               font="Helvetica, Arial, sans-serif", heading="Helvetica, Arial, sans-serif", header="receipt",
	               table_border="header", zebra=False, header_bg="", header_color="#000000", receipt=True),
	"manufacturing": dict(title="Manufacturing", category="Manufacturing", primary="#9a3412", accent="#ea580c",
	                      font="Helvetica, Arial, sans-serif", heading="Helvetica, Arial, sans-serif", header="modern",
	                      table_border="grid", zebra=True, barcode=True),
	"financial": dict(title="Financial", category="Financial", primary="#0f766e", accent="#14b8a6",
	                  font="Helvetica, Arial, sans-serif", heading="Helvetica, Arial, sans-serif", header="band",
	                  table_border="horizontal", zebra=True, qr=True),
}


def style_info(key):
	style = key.split(":", 1)[0]
	return STYLES.get(style, {})


# ---------------------------------------------------------------------- element helpers


def el(etype, x, y, w, h, props=None, **style):
	return {"id": new_id(), "type": etype, "x": round(x, 2), "y": round(y, 2), "w": round(w, 2), "h": round(h, 2),
	        "props": props or {}, "style": style, "z": 1}


def text(x, y, w, h, value, **style):
	return el("text", x, y, w, h, {"text": value}, **style)


def field(x, y, w, h, path, label=None, show_label=False, label_width=28, fmt=None, hide=True, **style):
	props = {"field": path, "label": label or "", "show_label": show_label, "label_width": label_width,
	         "hide_if_empty": hide, "format": fmt or {}}
	return el("field", x, y, w, h, props, **style)


def hline(x, y, w, color="@border", thickness=0.3, style="solid"):
	return el("line", x, y - 1, w, 2, {"orientation": "h", "thickness": thickness, "color": color, "line_style": style})


def rect(x, y, w, h, bg="", border=0, border_color="@border", radius=0):
	return el("shape", x, y, w, h, {"shape": "rect"}, bg=bg, border_width=border, border_color=border_color, radius=radius)


class Ctx:
	def __init__(self, meta, profile, style, cw):
		self.meta = meta
		self.p = profile
		self.s = style
		self.cw = cw
		self.fs = style.get("font_size", 9.5)

	def has(self, path):
		if not path:
			return False
		if path.startswith("__") or path in ("name", "creation", "modified", "owner"):
			return True
		head = path.split(".", 1)[0]
		return bool(self.meta.get_field(head))

	def table_exists(self, source):
		if source and source.startswith("__"):
			return True
		df = self.meta.get_field(source) if source else None
		return bool(df and df.fieldtype in ("Table", "Table MultiSelect"))


# ---------------------------------------------------------------------- header variants


def fit_pt(title, width_mm, base_pt, letter_spacing=0):
	"""Largest font size (<= base) at which `title` fits on one line in width_mm (approximation)."""
	n = max(len(title), 1)
	per_char = 0.64 * 0.3528  # mm per pt per character for bold sans/serif capitals
	pt = (width_mm - 1) / (n * per_char + n * letter_spacing * 0.3528 / max(base_pt, 1))
	return round(max(8.0, min(base_pt, pt)), 1)


def header_band(c, title):
	s, cw = c.s, c.cw
	h = s.get("header")
	els = []
	title_style = dict(font_family="@heading", font_size=20, font_weight="700", color="@primary", align="right")
	if h == "modern":
		els += [
			el("logo", 0, 0, 42, 18, {"source": "company", "fit": "contain", "position": "left"}),
			text(46, 0.5, 60, 7, "{company.company_name}", font_family="@heading", font_size=13, font_weight="700", color="@primary"),
			field(46, 7.5, 60, 13, "company.address", font_size=7.5, color="@muted", line_height=1.25),
			text(cw - 80, 0, 80, 10, title.upper(), **dict(title_style, letter_spacing=1, font_size=fit_pt(title.upper(), 80, 20, 1))),
			text(cw - 80, 10, 80, 6, "{name}", font_size=10, font_weight="600", align="right", color="@text"),
			rect(0, 23, cw, 1.2, bg="@primary"),
			rect(0, 23, 40, 1.2, bg="@accent"),
		]
		return els, 26
	if h == "band":
		els += [
			rect(-0.01, 0, cw, 22, bg="@primary", radius=1.5),
			rect(3, 3, 40, 16, bg="#ffffff", radius=1.5),
			el("logo", 4, 4, 38, 14, {"source": "company", "fit": "contain"}),
			text(47, 3, 64, 7, "{company.company_name}", font_family="@heading", font_size=13, font_weight="700", color="#ffffff"),
			field(47, 10, 64, 10, "company.address", font_size=7, color="#e5e7eb"),
			text(cw - 75, 3, 72, 9, title.upper(), font_family="@heading", font_size=fit_pt(title.upper(), 72, 17, 1), font_weight="700",
			     color="#ffffff", align="right", letter_spacing=1),
			text(cw - 75, 12.5, 72, 6, "{name}", font_size=10, color="@accent", align="right", font_weight="600"),
		]
		return els, 26
	if h == "minimal":
		els += [
			el("logo", 0, 0, 30, 12, {"source": "company", "fit": "contain", "position": "left"}),
			text(0, 13, 100, 6, "{company.company_name}", font_size=10, font_weight="600"),
			text(cw - 90, 0, 90, 9, title.upper(), font_size=fit_pt(title.upper(), 90, 16, 3), font_weight="300", align="right", letter_spacing=3,
			     color="#111827"),
			text(cw - 90, 10, 90, 6, "{name}", font_size=9, align="right", color="@muted"),
			hline(0, 21, cw, color="#111827", thickness=0.2),
		]
		return els, 24
	if h == "centered":
		els += [
			el("logo", cw / 2 - 18, 0, 36, 13, {"source": "company", "fit": "contain"}),
			text(0, 13.5, cw, 7, "{company.company_name}", font_family="@heading", font_size=14, font_weight="700",
			     align="center", color="@primary", letter_spacing=1),
			field(20, 20.5, cw - 40, 6, "company.address", font_size=7, align="center", color="@muted"),
			hline(cw / 2 - 45, 29, 90, color="@accent", thickness=0.3, style="double"),
		]
		return els, 32
	if h == "dark":
		els += [
			rect(0, 0, cw, 26, bg="#111827"),
			rect(0, 26, cw, 0.8, bg="@accent"),
			el("logo", 4, 4, 36, 18, {"source": "company", "fit": "contain", "position": "left"}),
			text(44, 5, 62, 7, "{company.company_name}", font_family="@heading", font_size=13, font_weight="700", color="#f9fafb"),
			field(44, 12, 62, 10, "company.address", font_size=7, color="#9ca3af"),
			text(cw - 80, 4, 76, 11, title.upper(), font_family="@heading", font_size=fit_pt(title.upper(), 76, 19, 2), font_weight="700",
			     color="@accent", align="right", letter_spacing=2),
			text(cw - 80, 15, 76, 6, "{name}", font_size=10, color="#f9fafb", align="right"),
		]
		return els, 29
	if h == "boxed":
		els += [
			rect(0, 0, cw, 26, border=0.4, border_color="#000000"),
			el("logo", 3, 3, 36, 20, {"source": "company", "fit": "contain", "position": "left"}),
			text(42, 3, 90, 7, "{company.company_name}", font_family="@heading", font_size=14, font_weight="700", color="#000000"),
			field(42, 10, 90, 14, "company.address", font_size=8, color="#222222"),
			el("line", cw - 58, 0, 2, 26, {"orientation": "v", "thickness": 0.4, "color": "#000000"}),
			text(cw - 55, 5, 52, 9, title.upper(), font_family="@heading", font_size=fit_pt(title.upper(), 52, 15), font_weight="700",
			     align="center", color="#000000"),
			text(cw - 55, 15, 52, 6, "{name}", font_size=10, align="center", color="#000000"),
		]
		return els, 29
	if h == "compact":
		els += [
			el("logo", 0, 0, 26, 11, {"source": "company", "fit": "contain", "position": "left"}),
			text(29, 0, 88, 5.5, "{company.company_name}", font_size=10, font_weight="700", color="@primary"),
			field(29, 5.5, 88, 6, "company.address", font_size=6.5, color="@muted"),
			text(cw - 70, 0, 70, 7, title.upper(), font_size=fit_pt(title.upper(), 70, 12), font_weight="700", align="right", color="@primary"),
			text(cw - 70, 7, 70, 5, "{name}", font_size=8, align="right"),
			rect(0, 13, cw, 0.6, bg="@primary"),
		]
		return els, 15
	return [], 0


def footer_band(c):
	cw = c.cw
	fs = 7 if not c.s.get("compact") else 6.5
	return [
		hline(0, 1, cw, color="@border", thickness=0.2),
		text(0, 2.5, cw * 0.6, 5, "{company.company_name}  ·  {company.phone_no}  ·  {company.email}  ·  {company.website}",
		     font_size=fs, color="@muted"),
		el("page_number", cw - 50, 2.5, 50, 5, {"format": "Page {page} of {total}"}, font_size=fs, color="@muted",
		   align="right"),
	], 9


# ---------------------------------------------------------------------- body blocks


def info_section(c, title, include_title=False):
	p, cw = c.p, c.cw
	els = []
	y0 = 0
	if include_title:
		els.append(text(0, 0, cw, 9, title.upper(), font_family="@heading", font_size=15, font_weight="700",
		                color="@primary", align="center", letter_spacing=2))
		els.append(text(0, 9, cw, 5, "{name}", font_size=9, align="center", color="@muted"))
		y0 = 16
	left_w = cw * 0.52
	photo = bool(p.get("photo") and c.has(p["photo"]))
	text_w = left_w - (34 if photo else 0)
	y = y0 + 1
	if p.get("party") and c.has(p["party"]):
		box = c.s.get("header") in ("boxed",)
		if box:
			els.append(rect(0, y0, left_w, 34, border=0.3, border_color="#000000"))
		els.append(text(2 if box else 0, y, text_w, 5, (p.get("party_label") or "").upper(), font_size=7,
		                font_weight="700", color="@accent" if not box else "#000000", letter_spacing=1))
		els.append(field(2 if box else 0, y + 5, text_w - 4, 6, p["party"], font_size=11, font_weight="700",
		                 hide=False))
		yy = y + 11.5
		for extra in p.get("party_extra") or []:
			if c.has(extra):
				hgt = 14 if "address" in extra else 5
				els.append(field(2 if box else 0, yy, text_w - 4, hgt, extra, font_size=8, color="@text",
				                 line_height=1.3))
				yy += hgt + 0.5
		if photo:
			els.append(el("image", left_w - 30, y0, 28, 34, {"field": p["photo"], "fit": "cover"}, radius=1.5))
	facts = [(l, f) for l, f in p.get("facts") or [] if c.has(f)]
	fx = cw * 0.56
	fw = cw - fx
	row_h = 5.3 if not c.s.get("compact") else 4.6
	if c.s.get("header") in ("band", "modern", "dark", "compact") or True:
		bg = "#f8fafc" if c.s.get("header") in ("modern", "band") else ""
		if bg:
			els.append(rect(fx - 2, y0, fw + 2, len(facts) * row_h + 3, bg=bg, radius=1.5))
	fy = y0 + 1.5
	for label, f in facts:
		fmt = {"type": "datetime"} if f == "__printed_on" else {}
		els.append(text(fx, fy, fw * 0.45, row_h, label, font_size=c.fs - 1, color="@muted", font_weight="600"))
		els.append(field(fx + fw * 0.45, fy, fw * 0.55, row_h, f, font_size=c.fs - 0.5, align="right", fmt=fmt,
		                 hide=False, font_weight="600" if f == "name" else "400"))
		fy += row_h
	height = max(36 + y0, fy - y0 + 4 + y0, (yy if p.get("party") and c.has(p.get("party") or "") else 0) + 2)
	return {"id": new_id("s"), "name": "Parties & details", "type": "free", "height": round(height, 1), "elements": els,
	        "margin_top": 3, "margin_bottom": 3}


def table_section(c, source, columns, name="Items"):
	s = c.s
	cols = []
	for col in columns:
		col = copy.deepcopy(col)
		if col.get("type", "field") == "field" and not c.meta_child_has(source, col.get("field")):
			continue
		if col.get("type") == "template":
			# keep only tokens that exist on the child table
			tpl = col.get("template", "")
			parts = [ln for ln in tpl.split("\n") if c.meta_child_has(source, ln.strip("{}").split("|")[0])
			         or "{" not in ln]
			col["template"] = "\n".join(parts) if parts else tpl
		cols.append(col)
	return {
		"id": new_id("s"),
		"name": name,
		"type": "table",
		"margin_top": 1,
		"margin_bottom": 2,
		"table": {
			"source": source,
			"columns": cols,
			"show_header": True,
			"repeat_header": True,
			"avoid_row_split": True,
			"zebra": s.get("zebra", True),
			"font_size": c.fs - 0.5 if not s.get("compact") else 7.5,
			"header_bg": s.get("header_bg", "@header_bg"),
			"header_color": s.get("header_color", "@header_color"),
			"border": s.get("table_border", "horizontal"),
			"cell_padding": 1.5 if not s.get("compact") else 1,
			"show_totals": any(col.get("total", "none") != "none" for col in cols),
			"totals_label": "Total",
			"empty_text": "",
		},
	}


def totals_section(c):
	p, cw = c.p, c.cw
	totals = [(l, f) for l, f in p.get("totals") or [] if c.has(f)]
	els = []
	tx = cw * 0.58
	tw = cw - tx
	row_h = 6 if not c.s.get("compact") else 5
	y = 1
	for label, f in totals:
		is_grand = f == p.get("grand")
		if is_grand:
			els.append(rect(tx, y, tw, row_h + 1.5, bg="@primary", radius=1))
			els.append(text(tx + 2, y + 0.5, tw * 0.38, row_h, label, font_size=c.fs + 0.5, font_weight="700",
			                color="#ffffff", valign="middle"))
			els.append(field(tx + tw * 0.4, y + 0.5, tw * 0.6 - 2, row_h, f, font_size=c.fs + 1.5, font_weight="700",
			                 align="right", color="#ffffff", valign="middle", hide=False))
			y += row_h + 2.5
		else:
			lbl = text(tx + 2, y, tw * 0.38, row_h, label, font_size=c.fs - 0.5, color="@muted", valign="middle")
			lbl["visible_if"] = f"doc.{f}" if not f.startswith("__") else ""
			els.append(lbl)
			fld = field(tx + tw * 0.4, y, tw * 0.6 - 2, row_h, f, font_size=c.fs, align="right", valign="middle",
			            fmt={"hide_zero": True})
			els.append(fld)
			y += row_h
	has_qr = bool(c.s.get("qr") or p.get("qr"))
	lw = tx - 6 - (24 if has_qr else 0)
	ly = 1
	if p.get("words"):
		path = p.get("words_field") if p.get("words_field") and c.has(p.get("words_field")) else "__amount_in_words"
		if path == "__amount_in_words" and c.has("in_words"):
			path = "in_words"
		els.append(text(0, ly, lw, 4.5, "AMOUNT IN WORDS", font_size=6.5, font_weight="700", color="@accent", letter_spacing=1))
		els.append(field(0, ly + 4.5, lw, 10, path, font_size=c.fs - 0.5, italic=True, hide=False))
		ly += 16
	if p.get("remarks") and c.has(p["remarks"]):
		els.append(text(0, ly, lw, 4.5, "REMARKS", font_size=6.5, font_weight="700", color="@accent", letter_spacing=1))
		els.append(field(0, ly + 4.5, lw, 14, p["remarks"], font_size=c.fs - 1))
		ly += 19
	if has_qr:
		els.append(el("qrcode", tx - 26, 1, 20, 20, {"value": "{__doctype} {name} {grand_total|number}"}))
		ly = max(ly, 23)
	height = max(y, ly) + 3
	if not els:
		return None
	return {"id": new_id("s"), "name": "Totals", "type": "free", "height": round(max(height, 8), 1), "elements": els,
	        "margin_top": 2, "margin_bottom": 2, "collapse_empty": True}


def bank_terms_section(c):
	p, cw = c.p, c.cw
	els = []
	h = 0
	if p.get("bank") and frappe.db.exists("DocType", "Bank Account"):
		els += [
			text(0, 0, 90, 4.5, "BANK DETAILS", font_size=6.5, font_weight="700", color="@accent", letter_spacing=1),
			field(0, 5, 90, 4.5, "bank.bank", label="Bank", show_label=True, label_width=24, font_size=8),
			field(0, 9.5, 90, 4.5, "bank.account_name", label="Account Title", show_label=True, label_width=24, font_size=8),
			field(0, 14, 90, 4.5, "bank.bank_account_no", label="Account No", show_label=True, label_width=24, font_size=8),
			field(0, 18.5, 90, 4.5, "bank.iban", label="IBAN", show_label=True, label_width=24, font_size=8),
		]
		h = 24
	if p.get("terms") and c.has(p["terms"]):
		x = 96 if els else 0
		w = cw - x
		els += [
			text(x, 0, w, 4.5, "TERMS & CONDITIONS", font_size=6.5, font_weight="700", color="@accent", letter_spacing=1),
			el("rich_text", x, 5, w, 22, {"field": p["terms"]}, font_size=7.5, color="@muted"),
		]
		h = max(h, 28)
	if not els:
		return None
	return {"id": new_id("s"), "name": "Bank & terms", "type": "free", "height": h, "elements": els, "margin_top": 3,
	        "visible_if": ""}


def signature_section(c):
	sigs = c.p.get("signatures") or []
	if not sigs:
		return None
	cw = c.cw
	n = len(sigs)
	gap = 12
	w = min(60, (cw - gap * (n - 1)) / n)
	total = n * w + (n - 1) * gap
	x0 = cw - total
	els = []
	for i, label in enumerate(sigs):
		els.append(el("signature", x0 + i * (w + gap), 0, w, 20, {"label": label, "show_line": True, "image_height": 60},
		              font_size=8, align="center", color="@text"))
	return {"id": new_id("s"), "name": "Signatures", "type": "free", "height": 22, "elements": els, "margin_top": 8}


def barcode_section(c):
	cw = c.cw
	return {"id": new_id("s"), "name": "Barcode", "type": "free", "height": 14, "margin_top": 2, "elements": [
		el("barcode", cw - 60, 0, 60, 13, {"value": "{name}", "show_text": True}, font_size=7),
	]}


# ---------------------------------------------------------------------- assembly


def _theme(style):
	t = {"primary": style["primary"], "accent": style["accent"], "body": style["font"], "heading": style["heading"]}
	if "header_bg" in style:
		if style["header_bg"]:
			t["header_bg"] = style["header_bg"]
	else:
		t["header_bg"] = style["primary"]
	if style.get("header_color"):
		t["header_color"] = style["header_color"]
	if style.get("font_size"):
		t["font_size"] = style["font_size"]
	return t


def generic_profile(meta):
	facts = [("Number", "name")]
	for df in meta.fields:
		if df.fieldtype in ("Date", "Datetime") and len(facts) < 4:
			facts.append((df.label, df.fieldname))
	party = None
	for df in meta.fields:
		if df.fieldtype == "Link" and df.options in ("Customer", "Supplier", "Employee"):
			party = df.fieldname
			break
	table, cols = None, []
	for df in meta.fields:
		if df.fieldtype == "Table" and df.options:
			table = df.fieldname
			cmeta = frappe.get_meta(df.options)
			lv = [f for f in cmeta.fields if f.in_list_view and f.fieldtype not in ("Section Break", "Column Break")][:6]
			if not lv:
				lv = [f for f in cmeta.fields if f.fieldtype in ("Data", "Link", "Float", "Currency", "Int")][:5]
			cols = [dict(label="#", type="serial", width=5, align="center")]
			for f in lv:
				num = f.fieldtype in ("Float", "Currency", "Int", "Percent")
				cols.append(dict(label=f.label or f.fieldname, field=f.fieldname, width=16 if num else 24,
				                 align="right" if num else "left", total="sum" if f.fieldtype == "Currency" else "none"))
			break
	totals = [(df.label, df.fieldname) for df in meta.fields if df.fieldtype == "Currency" and not df.hidden][:4]
	details = [df for df in meta.fields if df.in_list_view and df.fieldtype not in ("Table",)][:6]
	for df in details:
		if (df.label, df.fieldname) not in facts and len(facts) < 7:
			facts.append((df.label, df.fieldname))
	return dict(title=meta.name, party_label="", party=party, party_extra=[], facts=facts, table=table, columns=cols,
	            totals=totals, grand=totals[-1][1] if totals else None, words=False, signatures=["Authorised Signatory"])


def _profile_for(profile_key, doc_type):
	if profile_key == "__generic__":
		return generic_profile(frappe.get_meta(doc_type)), None
	if profile_key in VARIANTS:
		v = VARIANTS[profile_key]
		base = copy.deepcopy(PROFILES.get(v.get("doctype") or doc_type) or generic_profile(frappe.get_meta(doc_type)))
		base["title"] = v["title"]
		if v.get("ledger"):
			base["table"] = "__gl_entries"
			base["columns"] = [
				dict(label="Account", field="account", width=40), dict(label="Party", field="party", width=24),
				dict(label="Debit", field="debit", width=18, align="right", format={"type": "currency"}, total="sum"),
				dict(label="Credit", field="credit", width=18, align="right", format={"type": "currency"}, total="sum"),
			]
			base["table2"] = None
			base["totals"] = []
			base["words"] = False
		return base, v
	return copy.deepcopy(PROFILES[profile_key]), None


def build_design(key, doc_type):
	style_key, _sep, profile_key = key.partition(":")
	style = STYLES.get(style_key)
	if not style:
		frappe.throw(_("Unknown library style {0}").format(style_key))
	if not profile_key:
		profile_key = doc_type if doc_type in PROFILES else "__generic__"
	if profile_key not in PROFILES and profile_key not in VARIANTS and profile_key != "__generic__":
		frappe.throw(_("Unknown library template {0}").format(profile_key))
	meta = frappe.get_meta(doc_type)
	profile, variant = _profile_for(profile_key, doc_type)

	design = default_design(doc_type)
	receipt = style.get("receipt")
	if receipt:
		design["page"] = {"size": "Custom", "orientation": "Portrait", "width": 80, "height": 297,
		                  "margin": {"top": 4, "right": 4, "bottom": 4, "left": 4}}
	cw = design["page"]["width"] - design["page"]["margin"]["left"] - design["page"]["margin"]["right"]
	c = Ctx(meta, profile, style, cw)

	def meta_child_has(source, fieldname):
		if not fieldname:
			return False
		if source.startswith("__"):
			from fibersoft_smart_print.renderer.tables import VIRTUAL_SOURCES

			return fieldname in {f[0] for f in VIRTUAL_SOURCES.get(source, {}).get("fields", [])}
		df = meta.get_field(source)
		if not df or not df.options:
			return False
		head = fieldname.split(".", 1)[0]
		return head in ("idx", "name") or bool(frappe.get_meta(df.options).get_field(head))

	c.meta_child_has = meta_child_has
	design["theme"] = _theme(style)
	title = profile.get("title") or doc_type

	if receipt:
		return _receipt_design(design, c, title), f"{title} - {style['title']}", style["category"]

	hdr, hh = header_band(c, title)
	design["header"].update({"enabled": True, "height": hh, "elements": hdr})
	ftr, fh = footer_band(c)
	design["footer"].update({"enabled": True, "height": fh, "elements": ftr})

	sections = [info_section(c, title, include_title=style.get("header") == "centered")]
	if variant and variant.get("receipt"):
		sections = [_receipt_amount_section(c, title)]
	if profile.get("table") and c.table_exists(profile["table"]) and not (variant and variant.get("receipt")):
		sections.append(table_section(c, profile["table"], profile.get("columns") or []))
		if profile.get("table2") and c.table_exists(profile["table2"][0]):
			sections.append(table_section(c, profile["table2"][0], profile["table2"][1], name="Deductions"))
		if profile.get("taxes") and c.table_exists("taxes"):
			tax = table_section(c, "taxes", [
				dict(label="Tax / Charge", field="description", width=60),
				dict(label="Rate %", field="rate", width=15, align="right", hide_if_empty=True),
				dict(label="Amount", field="tax_amount", width=25, align="right"),
			], name="Taxes")
			tax["visible_if"] = "doc.taxes"
			tax["table"]["show_totals"] = False
			tax["table"]["zebra"] = False
			tax["table"]["font_size"] = max(c.fs - 1.5, 7)
			tax["table"]["header_bg"] = ""
			tax["table"]["header_color"] = "@muted"
			tax["table"]["border"] = "header"
			sections.append(tax)
	tot = totals_section(c)
	if tot and not (variant and variant.get("receipt")):
		sections.append(tot)
	bank = bank_terms_section(c)
	if bank:
		sections.append(bank)
	if (style.get("barcode") or profile.get("barcode")) and not (variant and variant.get("receipt")):
		sections.append(barcode_section(c))
	sig = signature_section(c)
	if sig:
		sections.append(sig)
	design["sections"] = [s for s in sections if s]
	if profile.get("statement"):
		design["watermark"] = {"enabled": False, "text": "", "condition": "", "opacity": 0.08, "angle": -35,
		                       "font_size": 90, "color": "#000000"}
	elif meta.is_submittable:
		design["watermark"] = {"enabled": True, "text": "{__status}", "condition": "doc.docstatus != 1",
		                       "opacity": 0.08, "angle": -35, "font_size": 90, "color": "#b91c1c"}
	name = f"{title} - {style['title']}"
	return normalize_design(design), name, style["category"]


def _receipt_amount_section(c, title):
	cw = c.cw
	p = c.p
	amount = p.get("grand") or "paid_amount"
	els = [
		text(0, 0, cw, 10, title.upper(), font_family="@heading", font_size=16, font_weight="700", color="@primary",
		     align="center", letter_spacing=2),
		text(0, 12, cw, 6, "Received with thanks from", font_size=9, align="center", color="@muted"),
		field(0, 18, cw, 8, p.get("party") or "party_name", font_size=14, font_weight="700", align="center", hide=False),
		rect(cw / 2 - 45, 30, 90, 16, bg="#f8fafc", border=0.3, border_color="@primary", radius=2),
		field(cw / 2 - 45, 30, 90, 16, amount, font_size=18, font_weight="700", align="center", valign="middle",
		      color="@primary", hide=False),
		field(10, 49, cw - 20, 10, "in_words" if c.has("in_words") else "__amount_in_words", font_size=9, italic=True,
		      align="center", hide=False),
	]
	y = 62
	for label, f in [(l, f) for l, f in (p.get("facts") or []) if c.has(f)]:
		els.append(text(cw / 2 - 60, y, 50, 5.5, label, font_size=8.5, color="@muted", align="right"))
		els.append(field(cw / 2 - 6, y, 66, 5.5, f, font_size=9, font_weight="600", hide=False))
		y += 6
	return {"id": new_id("s"), "name": "Receipt", "type": "free", "height": y + 4, "elements": els, "margin_top": 4}


def _receipt_design(design, c, title):
	"""80 mm thermal receipt: everything flows in the body, no page header/footer."""
	cw = c.cw
	p = c.p
	design["header"]["enabled"] = False
	design["footer"]["enabled"] = False
	top = [
		el("logo", cw / 2 - 15, 0, 30, 12, {"source": "company", "fit": "contain"}),
		text(0, 13, cw, 6, "{company.company_name}", font_size=11, font_weight="700", align="center"),
		field(0, 19, cw, 10, "company.address", font_size=7, align="center"),
		text(0, 29, cw, 4, "{company.phone_no}", font_size=7, align="center"),
		hline(0, 34, cw, color="#000000", thickness=0.2, style="dashed"),
		text(0, 35.5, cw, 6, title.upper(), font_size=10, font_weight="700", align="center", letter_spacing=1),
		text(0, 41.5, cw / 2, 4.5, "{name}", font_size=7.5),
		text(cw / 2, 41.5, cw / 2, 4.5, "{posting_date}{transaction_date}", font_size=7.5, align="right"),
	]
	y = 46.5
	if p.get("party") and c.has(p["party"]):
		top.append(field(0, y, cw, 4.5, p["party"], font_size=7.5, font_weight="600"))
		y += 5
	top.append(hline(0, y + 0.5, cw, color="#000000", thickness=0.2, style="dashed"))
	sections = [{"id": new_id("s"), "name": "Receipt header", "type": "free", "height": y + 2, "elements": top}]
	source = p.get("table") if p.get("table") and c.table_exists(p.get("table")) else None
	if source:
		cols = [dict(label="Item", type="template", template="{item_name}", width=46),
		        dict(label="Qty", field="qty", width=14, align="right", format={"type": "number", "decimals": 0}),
		        dict(label="Amount", field="amount", width=26, align="right", format={"type": "number"})]
		t = table_section(c, source, cols)
		t["table"].update({"font_size": 7.5, "border": "header", "zebra": False, "cell_padding": 0.6,
		                   "show_totals": False, "header_bg": "", "header_color": "#000000"})
		sections.append(t)
	els = [hline(0, 0.5, cw, color="#000000", thickness=0.2, style="dashed")]
	y = 2
	for label, f in [(l, f) for l, f in (p.get("totals") or []) if c.has(f)][:5]:
		big = f == p.get("grand")
		lb = text(0, y, cw * 0.38, 5 if not big else 6.5, label, font_size=8 if not big else 10, font_weight="700" if big else "400")
		fl = field(cw * 0.4, y, cw * 0.6, 5 if not big else 6.5, f, font_size=8 if not big else 10.5,
		           font_weight="700" if big else "400", align="right", fmt={"hide_zero": True})
		if not big:
			lb["visible_if"] = f"doc.{f}"
		els += [lb, fl]
		y += 5 if not big else 7
	els.append(hline(0, y + 1, cw, color="#000000", thickness=0.2, style="dashed"))
	els.append(text(0, y + 3, cw, 5, "Thank you for shopping with us!", font_size=8, align="center", font_weight="600"))
	els.append(el("barcode", cw / 2 - 25, y + 9, 50, 11, {"value": "{name}", "show_text": True}, font_size=6.5))
	sections.append({"id": new_id("s"), "name": "Receipt totals", "type": "free", "height": y + 22, "elements": els})
	design["sections"] = sections
	design["watermark"]["enabled"] = False
	return normalize_design(design)


# ---------------------------------------------------------------------- index


def _profile_keys_for(doc_type):
	keys = []
	if doc_type in PROFILES:
		keys.append(doc_type)
	if doc_type == "Payment Entry":
		keys.append("payment_receipt")
	if doc_type in LEDGER_DOCTYPES:
		keys.append("general_ledger")
	if not keys:
		keys.append("__generic__")
	return keys


def library_index():
	"""List of document types that have ready-made templates (for the gallery filter)."""
	out = []
	for dt in list(PROFILES.keys()):
		if frappe.db.exists("DocType", dt):
			out.append({"doc_type": dt, "title": PROFILES[dt]["title"], "count": len(STYLES) * len(_profile_keys_for(dt))})
	return {"doctypes": out, "styles": [{"key": k, "title": v["title"], "category": v["category"]} for k, v in STYLES.items()]}


def library_designs_for(doc_type):
	if not frappe.db.exists("DocType", doc_type):
		return []
	out = []
	for pk in _profile_keys_for(doc_type):
		for sk, s in STYLES.items():
			key = f"{sk}:{pk}"
			try:
				design, title, category = build_design(key, doc_type)
			except Exception:
				frappe.log_error(title=f"Smart Print library build failed: {key}")
				continue
			out.append({"key": key, "title": title, "category": category, "style": sk, "design": design})
	return out
