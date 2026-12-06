"""Convert a Print Format Builder layout (format_data JSON) into an editable design."""

import json

import frappe
from frappe import _
from frappe.utils.html_utils import sanitize_html

from fibersoft_smart_print.renderer.schema import default_design, new_id, normalize_design

from .factory import el, footer_band, header_band, Ctx, STYLES, text


def convert(print_format):
	if not print_format.format_data:
		frappe.throw(
			_("Only Print Formats made with the Print Format Builder can be converted. "
			  "HTML / Jinja formats keep working as they are; create a new design from a library template instead.")
		)
	try:
		data = json.loads(print_format.format_data)
	except ValueError:
		frappe.throw(_("The Print Format layout could not be read"))

	meta = frappe.get_meta(print_format.doc_type)
	design = default_design(print_format.doc_type)
	page = design["page"]
	cw = page["width"] - page["margin"]["left"] - page["margin"]["right"]
	style = STYLES["modern"]
	c = Ctx(meta, {"title": print_format.doc_type}, style, cw)
	hdr, hh = header_band(c, _(print_format.doc_type))
	design["header"].update({"enabled": True, "height": hh, "elements": hdr})
	ftr, fh = footer_band(c)
	design["footer"].update({"enabled": True, "height": fh, "elements": ftr})

	sections = []
	cur = None  # current free section: {"cols": [[elements]], ...}

	def flush():
		nonlocal cur
		if not cur:
			return
		ncols = max(len(cur["cols"]), 1)
		colw = cw / ncols
		els, height = [], 0
		if cur.get("label"):
			els.append(text(0, 0, cw, 6, cur["label"], font_size=10, font_weight="700", color="@primary"))
			height = 7
		start = height
		for ci, items in enumerate(cur["cols"]):
			y = start
			for item in items:
				h = item.pop("_h")
				item["x"], item["y"], item["w"] = round(ci * colw, 2), round(y, 2), round(colw - 3, 2)
				item["h"] = h
				els.append(item)
				y += h + 0.8
			height = max(height, y)
		if els:
			sections.append({"id": new_id("s"), "name": cur.get("label") or _("Section"), "type": "free",
			                 "height": round(height + 2, 1), "elements": els, "margin_top": 2})
		cur = None

	for d in data:
		ftype = d.get("fieldtype")
		fname = d.get("fieldname")
		if fname == "print_heading_template":
			continue
		if ftype == "Section Break":
			flush()
			cur = {"label": d.get("label"), "cols": [[]]}
			continue
		if cur is None:
			cur = {"label": None, "cols": [[]]}
		if ftype == "Column Break":
			cur["cols"].append([])
			continue
		if ftype == "Custom HTML":
			e = el("rich_text", 0, 0, 10, 12, {"text": sanitize_html(d.get("options") or "")}, font_size=8.5)
			e["_h"] = 12
			cur["cols"][-1].append(e)
			continue
		if d.get("print_hide"):
			continue
		df = meta.get_field(fname) if fname else None
		if df and df.fieldtype in ("Table", "Table MultiSelect"):
			flush()
			cmeta = frappe.get_meta(df.options)
			cols = []
			vis = d.get("visible_columns") or [{"fieldname": f.fieldname} for f in cmeta.fields if f.in_list_view]
			for vc in vis:
				cdf = cmeta.get_field(vc.get("fieldname"))
				if not cdf or vc.get("print_hide"):
					continue
				num = cdf.fieldtype in ("Currency", "Float", "Int", "Percent")
				try:
					width = float(str(vc.get("print_width") or "").replace("px", "").replace("%", "") or 0)
				except ValueError:
					width = 0
				cols.append({"label": cdf.label or cdf.fieldname, "field": cdf.fieldname, "width": width or (14 if num else 24),
				             "align": "right" if num else "left", "total": "sum" if cdf.fieldtype == "Currency" else "none"})
			cols.insert(0, {"label": "#", "type": "serial", "width": 5, "align": "center"})
			sections.append({"id": new_id("s"), "name": df.label or df.fieldname, "type": "table", "margin_top": 2,
			                 "table": {"source": df.fieldname, "columns": cols, "show_totals": any(c.get("total") == "sum" for c in cols)}})
			continue
		if not df:
			continue
		rich = df.fieldtype in ("Text Editor", "Small Text", "Text", "Long Text", "HTML Editor")
		h = 14 if rich else 5.5
		e = el("field", 0, 0, 10, h, {"field": df.fieldname, "label": d.get("label") or df.label, "show_label": True,
		                                "label_width": 30, "hide_if_empty": True,
		                                "label_position": "top" if rich else "left"}, font_size=8.5)
		e["_h"] = h
		cur["cols"][-1].append(e)
	flush()
	design["sections"] = sections or design["sections"]
	return normalize_design(design)
