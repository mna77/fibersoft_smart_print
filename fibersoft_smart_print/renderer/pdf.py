"""PDF generation helpers.

The standard wkhtmltopdf engine renders the page body plus the repeating header/footer bands.
This module adds what that engine cannot do natively: a watermark and a background image on
*every* page. They are drawn as a single-page overlay PDF and merged onto each page.
"""

import base64
import io
import json
import re

import frappe
from frappe.utils import cint, flt

GENERATOR = "Smart Print"
SPEC_RE = re.compile(r'id="fsp-pdf-spec"[^>]*data-spec="([A-Za-z0-9+/=]+)"')


def extract_spec(html):
	m = SPEC_RE.search(html or "")
	if not m:
		return None
	try:
		return json.loads(base64.b64decode(m.group(1)))
	except Exception:
		return None


def _overlay_pdf(inner_html, w_mm, h_mm, background=False):
	import pdfkit

	html = (
		'<!DOCTYPE html><html><head><meta charset="utf-8"><style>'
		"html,body{margin:0;padding:0;background:transparent}"
		f".ov{{position:relative;width:{w_mm:.2f}mm;height:{h_mm:.2f}mm;overflow:hidden}}"
		f"</style></head><body><div class=\"ov\">{inner_html}</div></body></html>"
	)
	options = {
		"page-width": f"{w_mm:.2f}mm",
		"page-height": f"{h_mm:.2f}mm",
		"margin-top": "0mm",
		"margin-bottom": "0mm",
		"margin-left": "0mm",
		"margin-right": "0mm",
		"disable-smart-shrinking": "",
		"disable-javascript": "",
		"disable-local-file-access": "",
		"encoding": "UTF-8",
		"quiet": "",
	}
	options["background" if background else "no-background"] = ""
	return pdfkit.from_string(html, False, options=options)


def _hex_to_rgba(color, alpha):
	c = (color or "#000000").lstrip("#")
	if len(c) == 3:
		c = "".join(ch * 2 for ch in c)
	try:
		r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
	except ValueError:
		r = g = b = 0
	return f"rgba({r},{g},{b},{flt(alpha):.3f})"


def watermark_overlay(wm, w_mm, h_mm):
	from html import escape

	color = _hex_to_rgba(wm.get("color"), wm.get("opacity", 0.08)) if str(wm.get("color", "")).startswith("#") else wm.get("color")
	# a very wide box centred on the page, so long texts stay centred (and rotate around the centre)
	inner = (
		f'<div style="position:absolute;left:{w_mm / 2 - 500:.2f}mm;top:{h_mm / 2 - 50:.2f}mm;width:1000mm;height:100mm;'
		f'display:table;-webkit-transform:rotate({flt(wm.get("angle", -35)):g}deg)">'
		'<div style="display:table-cell;vertical-align:middle;text-align:center">'
		f'<span style="font-size:{flt(wm.get("font_size", 90)):g}pt;color:{color};font-weight:700;'
		f'font-family:{escape(wm.get("font") or "Helvetica, Arial, sans-serif")};white-space:nowrap">'
		f'{escape(wm.get("text") or "")}</span></div></div>'
	)
	return _overlay_pdf(inner, w_mm, h_mm)


def background_overlay(bg, w_mm, h_mm):
	size = {"contain": "contain", "cover": "cover", "fill": "100% 100%"}.get(bg.get("fit"), "cover")
	inner = (
		f'<div style="position:absolute;left:0;top:0;width:{w_mm:.2f}mm;height:{h_mm:.2f}mm;'
		f'background-image:url({bg["src"]});background-size:{size};-webkit-background-size:{size};'
		f'background-position:center center;background-repeat:no-repeat;opacity:{flt(bg.get("opacity", 1)):g}"></div>'
	)
	return _overlay_pdf(inner, w_mm, h_mm, background=True)


def apply_overlays(pdf_bytes, spec):
	if not spec or not (spec.get("watermark") or spec.get("background")):
		return pdf_bytes
	from pypdf import PdfReader, PdfWriter

	reader = PdfReader(io.BytesIO(pdf_bytes))
	if not reader.pages:
		return pdf_bytes
	box = reader.pages[0].mediabox
	w_mm = float(box.width) * 25.4 / 72
	h_mm = float(box.height) * 25.4 / 72

	wm_page = bg_page = None
	try:
		if spec.get("watermark"):
			wm_page = PdfReader(io.BytesIO(watermark_overlay(spec["watermark"], w_mm, h_mm))).pages[0]
		if spec.get("background"):
			bg_page = PdfReader(io.BytesIO(background_overlay(spec["background"], w_mm, h_mm))).pages[0]
	except Exception:
		frappe.log_error(title="Smart Print: overlay generation failed")
		return pdf_bytes

	writer = PdfWriter()
	for page in reader.pages:
		if bg_page is not None:
			page.merge_page(bg_page, over=False)
		if wm_page is not None:
			page.merge_page(wm_page, over=True)
		writer.add_page(page)
	out = io.BytesIO()
	writer.write(out)
	return out.getvalue()


def html_to_pdf(html, options=None):
	"""Render a full HTML document to PDF with the standard engine, then apply page overlays."""
	from frappe.utils.pdf import get_pdf

	pdf = get_pdf(html, options=options or {})
	return apply_overlays(pdf, extract_spec(html))


# ---------------------------------------------------------------------- hooks


def pdf_generator(print_format=None, html=None, options=None, output=None, pdf_generator=None, **kwargs):
	"""`pdf_generator` hook. Handles Print Formats published by Smart Print Studio."""
	if pdf_generator != GENERATOR:
		return None
	pdf = html_to_pdf(html, options=options or {})
	spec = extract_spec(html) or {}
	ref = spec.get("ref") or {}
	log_action("PDF", ref.get("template"), ref.get("doctype"), ref.get("name"))
	return pdf


def on_print_pdf(doctype=None, name=None, print_format=None, **kwargs):
	"""Audit hook for the plain engine path (used when the generator option is unavailable)."""
	if not print_format:
		return
	template = frappe.db.get_value("Smart Print Template", {"print_format": print_format}, "name")
	if template:
		log_action("PDF", template, doctype, name)


def log_action(action, template=None, doctype=None, name=None, count=None, details=None, commit=True):
	try:
		if not cint(frappe.db.get_single_value("Smart Print Settings", "enable_audit_log")):
			return
		if template and not frappe.db.exists("Smart Print Template", template):
			template = None
		if doctype and not frappe.db.exists("DocType", doctype):
			doctype, name = None, None
		frappe.get_doc(
			{
				"doctype": "Smart Print Log",
				"action": action,
				"template": template,
				"reference_doctype": doctype,
				"reference_name": name,
				"user": frappe.session.user,
				"document_count": count,
				"details": (details or "")[:1000],
			}
		).insert(ignore_permissions=True)
		if commit and getattr(frappe.local, "request", None) and frappe.local.request.method == "GET":
			frappe.db.commit()
	except Exception:
		frappe.log_error(title="Smart Print: audit log failed")
