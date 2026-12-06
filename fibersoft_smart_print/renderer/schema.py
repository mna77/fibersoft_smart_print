"""Design document schema: defaults, normalisation and sanitisation.

A design is a JSON object. Everything coming from the browser passes through
`normalize_design` before it is stored or rendered, so the renderer can trust types
and never emits unsanitised CSS.
"""

import copy
import re
import uuid

PAPER_SIZES = {
	"A4": (210.0, 297.0),
	"A5": (148.0, 210.0),
	"A3": (297.0, 420.0),
	"Letter": (215.9, 279.4),
	"Legal": (215.9, 355.6),
}

ELEMENT_TYPES = {
	"text",
	"field",
	"image",
	"logo",
	"shape",
	"line",
	"qrcode",
	"barcode",
	"page_number",
	"signature",
	"stamp",
	"amount_words",
	"icon",
	"expression",
	"rich_text",
	"date_time",
}

MAX_ELEMENTS = 1500
MAX_TEXT = 20000
MAX_EXPR = 500

COLOR_RE = re.compile(r"^(#[0-9a-fA-F]{3,8}|rgba?\([\d\s.,%]+\)|transparent|@[a-z_]+)$")
FONT_RE = re.compile(r"^[\w\s,'\"\-@.]{1,120}$")
SRC_RE = re.compile(r"^(/files/|/private/files/|/assets/|data:image/(png|jpeg|jpg|gif|svg\+xml|webp);base64,)", re.I)
ID_RE = re.compile(r"^[A-Za-z0-9_\-]{1,40}$")
PATH_RE = re.compile(r"^[A-Za-z_][\w]*(\.[A-Za-z_][\w]*){0,3}$")

DEFAULT_STYLE = {
	"font_family": "",
	"font_size": 9.5,
	"font_weight": "400",
	"italic": False,
	"color": "@text",
	"bg": "",
	"align": "left",
	"valign": "top",
	"line_height": 1.3,
	"letter_spacing": 0,
	"decoration": "none",
	"transform": "none",
	"border_width": 0,
	"border_style": "solid",
	"border_color": "@border",
	"border_sides": "all",
	"radius": 0,
	"padding": 0,
	"opacity": 1,
	"shadow": False,
	"overflow": "visible",
}


def new_id(prefix="e"):
	return prefix + uuid.uuid4().hex[:8]


def default_design(doc_type=None):
	return {
		"schema": 1,
		"doc_type": doc_type or "",
		"page": {"size": "A4", "orientation": "Portrait", "width": 210, "height": 297,
		         "margin": {"top": 10, "right": 10, "bottom": 10, "left": 10}},
		"direction": "ltr",
		"theme": {},
		"fonts": [],
		"header": {"enabled": True, "height": 28, "elements": [],
		           "first_page": {"enabled": False, "height": 40, "elements": []}},
		"footer": {"enabled": True, "height": 12, "elements": [],
		           "first_page": {"enabled": False, "height": 12, "elements": []}},
		"sections": [{"id": new_id("s"), "name": "Body", "type": "free", "height": 60, "elements": []}],
		"watermark": {"enabled": False, "text": "", "condition": "", "opacity": 0.08, "angle": -35,
		              "font_size": 90, "color": "#000000"},
		"background": {"enabled": False, "src": "", "opacity": 1, "fit": "cover"},
	}


# ---------------------------------------------------------------- helpers

def _num(v, default=0.0, lo=None, hi=None):
	try:
		v = float(v)
	except (TypeError, ValueError):
		v = float(default)
	if v != v:  # NaN
		v = float(default)
	if lo is not None:
		v = max(lo, v)
	if hi is not None:
		v = min(hi, v)
	return round(v, 3)


def _bool(v):
	return bool(v) and v not in ("0", "false", "False")


def _str(v, maxlen=500):
	if v is None:
		return ""
	return str(v)[:maxlen]


def _choice(v, options, default):
	return v if v in options else default


def clean_color(v, default=""):
	v = _str(v, 60).strip()
	return v if v and COLOR_RE.match(v) else default


def clean_font(v):
	v = _str(v, 120).strip()
	return v if v and FONT_RE.match(v) else ""


def clean_src(v):
	v = _str(v, 3_000_000).strip()
	return v if v and SRC_RE.match(v) else ""


def clean_path(v):
	v = _str(v, 120).strip()
	return v if v and PATH_RE.match(v) else ""


def clean_expr(v):
	return _str(v, MAX_EXPR).strip()


def clean_format(fmt):
	fmt = fmt if isinstance(fmt, dict) else {}
	return {
		"type": _choice(fmt.get("type"), {"auto", "currency", "number", "percent", "date", "datetime", "time",
		                                  "text", "upper", "lower", "title", "words", "yesno", "integer", "raw"},
		                "auto"),
		"decimals": None if fmt.get("decimals") in (None, "") else int(_num(fmt.get("decimals"), 2, 0, 9)),
		"date_format": _str(fmt.get("date_format"), 30),
		"currency_field": clean_path(fmt.get("currency_field")),
		"hide_zero": _bool(fmt.get("hide_zero")),
		"prefix": _str(fmt.get("prefix"), 60),
		"suffix": _str(fmt.get("suffix"), 60),
	}


def clean_style(st):
	st = st if isinstance(st, dict) else {}
	out = dict(DEFAULT_STYLE)
	out.update({
		"font_family": clean_font(st.get("font_family")),
		"font_size": _num(st.get("font_size"), DEFAULT_STYLE["font_size"], 3, 200),
		"font_weight": _choice(str(st.get("font_weight", "400")), {"300", "400", "500", "600", "700", "800", "900"}, "400"),
		"italic": _bool(st.get("italic")),
		"color": clean_color(st.get("color"), "@text"),
		"bg": clean_color(st.get("bg"), ""),
		"align": _choice(st.get("align"), {"left", "center", "right", "justify", "start", "end"}, "left"),
		"valign": _choice(st.get("valign"), {"top", "middle", "bottom"}, "top"),
		"line_height": _num(st.get("line_height"), 1.3, 0.6, 4),
		"letter_spacing": _num(st.get("letter_spacing"), 0, -5, 30),
		"decoration": _choice(st.get("decoration"), {"none", "underline", "line-through", "overline"}, "none"),
		"transform": _choice(st.get("transform"), {"none", "uppercase", "lowercase", "capitalize"}, "none"),
		"border_width": _num(st.get("border_width"), 0, 0, 20),
		"border_style": _choice(st.get("border_style"), {"solid", "dashed", "dotted", "double"}, "solid"),
		"border_color": clean_color(st.get("border_color"), "@border"),
		"border_sides": _choice(st.get("border_sides"), {"all", "top", "bottom", "left", "right", "top-bottom", "left-right"}, "all"),
		"radius": _num(st.get("radius"), 0, 0, 200),
		"padding": _num(st.get("padding"), 0, 0, 50),
		"opacity": _num(st.get("opacity"), 1, 0, 1),
		"shadow": _bool(st.get("shadow")),
		"overflow": _choice(st.get("overflow"), {"visible", "hidden"}, "visible"),
	})
	return out


def clean_props(etype, p):
	p = p if isinstance(p, dict) else {}
	out = {}
	if etype in ("text", "rich_text"):
		out["text"] = _str(p.get("text"), MAX_TEXT)
	if etype in ("field", "amount_words", "image", "rich_text"):
		out["field"] = clean_path(p.get("field"))
	if etype == "field":
		out["label"] = _str(p.get("label"), 200)
		out["show_label"] = _bool(p.get("show_label"))
		out["label_position"] = _choice(p.get("label_position"), {"left", "top"}, "left")
		out["label_width"] = _num(p.get("label_width"), 28, 0, 300)
		out["label_color"] = clean_color(p.get("label_color"), "@muted")
		out["label_weight"] = _choice(str(p.get("label_weight", "600")), {"400", "500", "600", "700"}, "600")
		out["format"] = clean_format(p.get("format"))
		out["hide_if_empty"] = _bool(p.get("hide_if_empty"))
		out["empty_text"] = _str(p.get("empty_text"), 100)
	if etype == "amount_words":
		out["currency_field"] = clean_path(p.get("currency_field"))
		out["prefix"] = _str(p.get("prefix"), 100)
	if etype in ("image", "logo", "signature", "stamp"):
		out["src"] = clean_src(p.get("src"))
		out["fit"] = _choice(p.get("fit"), {"contain", "cover", "fill"}, "contain")
		out["position"] = _choice(p.get("position"), {"center", "left", "right", "top", "bottom"}, "center")
	if etype == "logo":
		out["source"] = _choice(p.get("source"), {"company", "letter_head", "custom"}, "company")
	if etype == "signature":
		out["label"] = _str(p.get("label"), 200)
		out["sub_label"] = _str(p.get("sub_label"), 200)
		out["show_line"] = _bool(p.get("show_line", True))
		out["image_height"] = _num(p.get("image_height"), 60, 0, 100)
	if etype == "shape":
		out["shape"] = _choice(p.get("shape"), {"rect", "ellipse"}, "rect")
	if etype == "line":
		out["orientation"] = _choice(p.get("orientation"), {"h", "v"}, "h")
		out["thickness"] = _num(p.get("thickness"), 0.3, 0.05, 20)
		out["line_style"] = _choice(p.get("line_style"), {"solid", "dashed", "dotted", "double"}, "solid")
		out["color"] = clean_color(p.get("color"), "@border")
	if etype in ("qrcode", "barcode"):
		out["value"] = _str(p.get("value"), 2000)
		out["show_text"] = _bool(p.get("show_text"))
		out["color"] = clean_color(p.get("color"), "#000000")
	if etype == "page_number":
		out["format"] = _str(p.get("format") or "Page {page} of {total}", 100)
	if etype == "icon":
		out["icon"] = _str(p.get("icon"), 40)
		out["color"] = clean_color(p.get("color"), "@primary")
	if etype == "expression":
		out["expr"] = clean_expr(p.get("expr"))
		out["format"] = clean_format(p.get("format"))
		out["prefix"] = _str(p.get("prefix"), 100)
		out["hide_if_empty"] = _bool(p.get("hide_if_empty"))
	if etype == "date_time":
		out["what"] = _choice(p.get("what"), {"date", "datetime", "time"}, "date")
		out["date_format"] = _str(p.get("date_format"), 30)
		out["prefix"] = _str(p.get("prefix"), 100)
	return out


def clean_element(el, seen):
	if not isinstance(el, dict):
		return None
	etype = el.get("type")
	if etype not in ELEMENT_TYPES:
		return None
	eid = el.get("id") if isinstance(el.get("id"), str) and ID_RE.match(el.get("id")) else new_id()
	while eid in seen:
		eid = new_id()
	seen.add(eid)
	return {
		"id": eid,
		"type": etype,
		"name": _str(el.get("name"), 80),
		"x": _num(el.get("x"), 0, -500, 2000),
		"y": _num(el.get("y"), 0, -500, 5000),
		"w": _num(el.get("w"), 40, 0.5, 2000),
		"h": _num(el.get("h"), 8, 0.1, 5000),
		"rotation": _num(el.get("rotation"), 0, -360, 360),
		"z": int(_num(el.get("z"), 1, -100, 10000)),
		"locked": _bool(el.get("locked")),
		"hidden": _bool(el.get("hidden")),
		"group": _str(el.get("group"), 40) or None,
		"visible_if": clean_expr(el.get("visible_if")),
		"style": clean_style(el.get("style")),
		"props": clean_props(etype, el.get("props")),
	}


def clean_elements(els, seen, counter):
	out = []
	for el in (els if isinstance(els, list) else []):
		if counter[0] >= MAX_ELEMENTS:
			break
		c = clean_element(el, seen)
		if c:
			counter[0] += 1
			out.append(c)
	return out


def clean_column(col, seen):
	col = col if isinstance(col, dict) else {}
	cid = col.get("id") if isinstance(col.get("id"), str) and ID_RE.match(col.get("id")) else new_id("c")
	while cid in seen:
		cid = new_id("c")
	seen.add(cid)
	return {
		"id": cid,
		"label": _str(col.get("label"), 200),
		"type": _choice(col.get("type"), {"field", "serial", "expression", "template", "image"}, "field"),
		"field": clean_path(col.get("field")),
		"expr": clean_expr(col.get("expr")),
		"template": _str(col.get("template"), 2000),
		"width": _num(col.get("width"), 10, 1, 100),
		"align": _choice(col.get("align"), {"left", "center", "right"}, "left"),
		"header_align": _choice(col.get("header_align"), {"", "left", "center", "right"}, ""),
		"format": clean_format(col.get("format")),
		"visible_if": clean_expr(col.get("visible_if")),
		"hide_if_empty": _bool(col.get("hide_if_empty")),
		"total": _choice(col.get("total"), {"none", "sum", "count", "avg"}, "none"),
		"bold": _bool(col.get("bold")),
		"image_height": _num(col.get("image_height"), 14, 3, 80),
		"wrap": _bool(col.get("wrap", True)),
	}


def clean_table(t, seen):
	t = t if isinstance(t, dict) else {}
	cols = [clean_column(c, seen) for c in (t.get("columns") or [])[:40]]
	return {
		"source": _str(t.get("source"), 80),
		"columns": cols,
		"show_header": _bool(t.get("show_header", True)),
		"repeat_header": _bool(t.get("repeat_header", True)),
		"avoid_row_split": _bool(t.get("avoid_row_split", True)),
		"zebra": _bool(t.get("zebra", True)),
		"hide_empty_rows": _bool(t.get("hide_empty_rows")),
		"row_filter": clean_expr(t.get("row_filter")),
		"font_size": _num(t.get("font_size"), 9, 4, 30),
		"header_font_size": _num(t.get("header_font_size"), 0, 0, 30),
		"font_family": clean_font(t.get("font_family")),
		"color": clean_color(t.get("color"), "@text"),
		"header_bg": clean_color(t.get("header_bg"), "") if "header_bg" in t else "@header_bg",
		"header_color": clean_color(t.get("header_color"), "@text") if "header_color" in t else "@header_color",
		"header_weight": _choice(str(t.get("header_weight", "600")), {"400", "500", "600", "700"}, "600"),
		"zebra_color": clean_color(t.get("zebra_color"), "") if "zebra_color" in t else "@zebra",
		"border": _choice(t.get("border"), {"grid", "horizontal", "outer", "none", "header"}, "horizontal"),
		"border_color": clean_color(t.get("border_color"), "@border"),
		"border_width": _num(t.get("border_width"), 0.2, 0, 3),
		"cell_padding": _num(t.get("cell_padding"), 1.4, 0, 8),
		"show_totals": _bool(t.get("show_totals")),
		"totals_label": _str(t.get("totals_label") or "Total", 80),
		"totals_bg": clean_color(t.get("totals_bg"), ""),
		"empty_text": _str(t.get("empty_text"), 200),
		"radius": _num(t.get("radius"), 0, 0, 10),
	}


def clean_band(b, seen, counter, default_h):
	b = b if isinstance(b, dict) else {}
	fp = b.get("first_page") if isinstance(b.get("first_page"), dict) else {}
	return {
		"enabled": _bool(b.get("enabled", True)),
		"height": _num(b.get("height"), default_h, 0, 200),
		"elements": clean_elements(b.get("elements"), seen, counter),
		"first_page": {
			"enabled": _bool(fp.get("enabled")),
			"height": _num(fp.get("height"), default_h, 0, 250),
			"elements": clean_elements(fp.get("elements"), seen, counter),
		},
	}


def clean_section(s, seen, counter):
	s = s if isinstance(s, dict) else {}
	sid = s.get("id") if isinstance(s.get("id"), str) and ID_RE.match(s.get("id")) else new_id("s")
	while sid in seen:
		sid = new_id("s")
	seen.add(sid)
	stype = _choice(s.get("type"), {"free", "table", "page_break"}, "free")
	out = {
		"id": sid,
		"name": _str(s.get("name"), 80),
		"type": stype,
		"visible_if": clean_expr(s.get("visible_if")),
		"page_break_before": _bool(s.get("page_break_before")),
		"keep_together": _bool(s.get("keep_together", True)),
		"collapse_empty": _bool(s.get("collapse_empty")),
		"margin_top": _num(s.get("margin_top"), 0, 0, 100),
		"margin_bottom": _num(s.get("margin_bottom"), 0, 0, 100),
		"bg": clean_color(s.get("bg"), ""),
	}
	if stype == "free":
		out["height"] = _num(s.get("height"), 40, 1, 2000)
		out["elements"] = clean_elements(s.get("elements"), seen, counter)
	elif stype == "table":
		out["table"] = clean_table(s.get("table"), seen)
	return out


def clean_theme(t):
	t = t if isinstance(t, dict) else {}
	out = {}
	for k in ("primary", "accent", "text", "muted", "border", "header_bg", "header_color", "zebra"):
		c = clean_color(t.get(k), "")
		if c and not c.startswith("@"):
			out[k] = c
	for k in ("body", "heading"):
		f = clean_font(t.get(k))
		if f:
			out[k] = f
	if t.get("font_size"):
		out["font_size"] = _num(t.get("font_size"), 9.5, 4, 30)
	return out


def normalize_design(design):
	if isinstance(design, str):
		import json

		design = json.loads(design or "{}")
	if not isinstance(design, dict):
		design = {}
	base = default_design(design.get("doc_type"))
	seen, counter = set(), [0]

	page = design.get("page") if isinstance(design.get("page"), dict) else {}
	size = _choice(page.get("size"), set(PAPER_SIZES) | {"Custom"}, "A4")
	orient = _choice(page.get("orientation"), {"Portrait", "Landscape"}, "Portrait")
	if size == "Custom":
		w = _num(page.get("width"), 210, 30, 1500)
		h = _num(page.get("height"), 297, 30, 3000)
	else:
		w, h = PAPER_SIZES[size]
		if orient == "Landscape":
			w, h = h, w
	m = page.get("margin") if isinstance(page.get("margin"), dict) else {}
	out = copy.deepcopy(base)
	out["page"] = {
		"size": size,
		"orientation": orient,
		"width": w,
		"height": h,
		"margin": {k: _num(m.get(k), 10, 0, 100) for k in ("top", "right", "bottom", "left")},
	}
	out["direction"] = _choice(design.get("direction"), {"ltr", "rtl"}, "ltr")
	out["theme"] = clean_theme(design.get("theme"))
	out["fonts"] = [
		{"family": clean_font(f.get("family")), "src": clean_src(f.get("src"))}
		for f in (design.get("fonts") or [])[:10]
		if isinstance(f, dict) and clean_font(f.get("family")) and clean_src(f.get("src"))
	]
	out["header"] = clean_band(design.get("header"), seen, counter, 28)
	out["footer"] = clean_band(design.get("footer"), seen, counter, 12)
	secs = design.get("sections")
	out["sections"] = [clean_section(s, seen, counter) for s in (secs if isinstance(secs, list) else [])[:200]]
	wm = design.get("watermark") if isinstance(design.get("watermark"), dict) else {}
	out["watermark"] = {
		"enabled": _bool(wm.get("enabled")),
		"text": _str(wm.get("text"), 200),
		"condition": clean_expr(wm.get("condition")),
		"opacity": _num(wm.get("opacity"), 0.08, 0, 1),
		"angle": _num(wm.get("angle"), -35, -90, 90),
		"font_size": _num(wm.get("font_size"), 90, 8, 300),
		"color": clean_color(wm.get("color"), "#000000"),
	}
	bg = design.get("background") if isinstance(design.get("background"), dict) else {}
	out["background"] = {
		"enabled": _bool(bg.get("enabled")),
		"src": clean_src(bg.get("src")),
		"opacity": _num(bg.get("opacity"), 1, 0, 1),
		"fit": _choice(bg.get("fit"), {"cover", "contain", "fill"}, "cover"),
	}
	out["doc_type"] = _str(design.get("doc_type"), 140)
	return out


def iter_elements(design):
	for band in ("header", "footer"):
		b = design.get(band) or {}
		yield from b.get("elements", [])
		yield from (b.get("first_page") or {}).get("elements", [])
	for s in design.get("sections", []):
		yield from s.get("elements", []) or []


def iter_expressions(design):
	"""Yield (where, expression) for validation."""
	for s in design.get("sections", []):
		if s.get("visible_if"):
			yield (f"section {s.get('name') or s['id']}", s["visible_if"])
		t = s.get("table")
		if t:
			if t.get("row_filter"):
				yield ("table row filter", t["row_filter"])
			for c in t.get("columns", []):
				if c.get("visible_if"):
					yield (f"column {c.get('label')}", c["visible_if"])
				if c.get("type") == "expression" and c.get("expr"):
					yield (f"column {c.get('label')}", c["expr"])
	for el in iter_elements(design):
		if el.get("visible_if"):
			yield (f"element {el.get('name') or el['id']}", el["visible_if"])
		if el["type"] == "expression" and el["props"].get("expr"):
			yield (f"element {el.get('name') or el['id']}", el["props"]["expr"])
	if design.get("watermark", {}).get("condition"):
		yield ("watermark", design["watermark"]["condition"])
