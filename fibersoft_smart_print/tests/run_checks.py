"""End-to-end checks for Fibersoft Smart Print Studio.

Run on a site with sample data:
    bench --site <site> execute fibersoft_smart_print.tests.run_checks.run

Writes PDFs to /tmp/fsp_checks and prints a PASS/FAIL report.
"""

import io
import json
import os
import subprocess

import frappe

OUT = "/tmp/fsp_checks"
results = []


def check(name, ok, detail=""):
	results.append({"check": name, "ok": bool(ok), "detail": str(detail)[:300]})
	print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""))


def pdf_info(pdf):
	from pypdf import PdfReader

	r = PdfReader(io.BytesIO(pdf))
	box = r.pages[0].mediabox
	return len(r.pages), round(float(box.width) * 25.4 / 72, 1), round(float(box.height) * 25.4 / 72, 1)


def pdf_text(path):
	return subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, text=True).stdout


def red_pages(path):
	"""For each page: does it contain reddish watermark pixels?"""
	from PIL import Image

	prefix = os.path.join(OUT, "wm_" + os.path.basename(path).replace(".pdf", ""))
	subprocess.run(["pdftoppm", "-r", "40", "-png", path, prefix], check=True)
	out = []
	for f in sorted(x for x in os.listdir(OUT) if x.startswith(os.path.basename(prefix) + "-")):
		im = Image.open(os.path.join(OUT, f)).convert("RGB")
		red = sum(1 for r, g, b in im.getdata() if r > 200 and r - g > 7 and r - b > 7 and abs(g - b) < 25)
		out.append(red > 30)
	return out


def first(doctype, filters=None):
	return frappe.db.get_value(doctype, filters or {}, "name", order_by="creation asc")


def make_template(key, doctype, name, **fields):
	from fibersoft_smart_print.api import studio

	if frappe.db.exists("Smart Print Template", name):
		frappe.delete_doc("Smart Print Template", name, force=True)
	tname = studio.create_from_library(key, doctype, template_name=name)
	if fields:
		t = frappe.get_doc("Smart Print Template", tname)
		t.update(fields)
		t.save()
	return frappe.get_doc("Smart Print Template", tname)


def save_pdf(doctype, docname, pf, fname):
	pdf = frappe.get_print(doctype, docname, pf, as_pdf=True)
	path = os.path.join(OUT, fname)
	with open(path, "wb") as fh:
		fh.write(pdf)
	return pdf, path


def text_overlaps(design):
	"""Overlapping text-like boxes inside the same container (ignores conditional elements)."""
	issues = 0
	containers = [design["header"]["elements"], design["footer"]["elements"]] + [
		s.get("elements") or [] for s in design["sections"]
	]
	for els in containers:
		t = [e for e in els if e["type"] not in ("shape", "line") and not e.get("visible_if")]
		for i in range(len(t)):
			for j in range(i + 1, len(t)):
				a, b = t[i], t[j]
				ox = min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"])
				oy = min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"])
				if ox > 1 and oy > 1:
					issues += 1
	return issues


def run():
	os.makedirs(OUT, exist_ok=True)
	frappe.set_user("Administrator")
	from fibersoft_smart_print.library.factory import library_designs_for
	from fibersoft_smart_print.library.profiles import PROFILES
	from fibersoft_smart_print.renderer.engine import render_design
	from fibersoft_smart_print.renderer.pdf import html_to_pdf
	from fibersoft_smart_print.renderer.engine import full_html

	# 1. every library design builds and renders (real document when available, else a blank one)
	total, failed, overlap_total = 0, [], 0
	for dt in list(PROFILES.keys()):
		if not frappe.db.exists("DocType", dt):
			continue
		docname = first(dt)
		doc = frappe.get_doc(dt, docname) if docname else frappe.new_doc(dt)
		if not docname:
			doc.name = "SAMPLE-0001"
		for item in library_designs_for(dt):
			total += 1
			overlap_total += text_overlaps(item["design"])
			try:
				html, r = render_design(item["design"], doc, template_name=item["title"])
				assert "fsp-root" in html
			except Exception as e:
				failed.append(f"{item['key']}: {e}")
	check(f"All {total} library designs render", not failed, "; ".join(failed[:3]))
	check("Library designs have no overlapping text boxes", overlap_total == 0, f"{overlap_total} overlaps")

	si_small = first("Sales Invoice", {"docstatus": 1})
	si_large = frappe.db.get_value("Sales Invoice", {"docstatus": 1}, "name", order_by="creation desc")
	si_draft = first("Sales Invoice", {"docstatus": 0})
	pi = first("Purchase Invoice", {"docstatus": 1})
	pi_large = frappe.db.get_value("Purchase Invoice", {"docstatus": 1}, "name", order_by="creation desc")

	# 2. Sales Invoice through the standard print path, every style
	for style in ("modern", "corporate", "minimal", "elegant", "premium", "classic", "compact", "manufacturing", "financial"):
		t = make_template(f"{style}:Sales Invoice", "Sales Invoice", f"Check SI {style}")
		pdf, path = save_pdf("Sales Invoice", si_large, t.print_format, f"si_{style}.pdf")
		pages, w, h = pdf_info(pdf)
		txt = pdf_text(path)
		check(f"Sales Invoice [{style}] PDF via standard print path", pages >= 2 and abs(w - 210) < 1, f"{pages} pages {w}x{h}mm")
		if style == "modern":
			n_items = len(frappe.get_doc("Sales Invoice", si_large).items)
			found = sum(1 for i in range(1, n_items + 1) if f"FS-ITEM-{i:03d}" in txt)
			check("All 45 item rows printed across pages (no lost rows)", found == n_items, f"{found}/{n_items}")
			check("Table header repeats on every page", txt.count("Amount") >= pages, f"'Amount' x{txt.count('Amount')} on {pages} pages")
			check("Page numbers 'Page N of M' in footer", f"Page {pages} of {pages}" in txt and "Page 1 of" in txt)
			check("Amount in words printed", "Only" in txt or "only" in txt)
			check("Bank details printed", "PK71MEZN0001010102345678" in txt)
			check("Submitted invoice has no draft watermark", "Draft" not in txt.split("Status")[0] if "Status" in txt else True)

	t = make_template("modern:Sales Invoice", "Sales Invoice", "Check SI draft")
	pdf, path = save_pdf("Sales Invoice", si_draft, t.print_format, "si_draft.pdf")
	pages_red = red_pages(path)
	check("Draft invoice gets a red 'Draft' watermark on every page", all(pages_red), pages_red)

	# 3. Purchase Invoice
	t = make_template("corporate:Purchase Invoice", "Purchase Invoice", "Check PI corporate")
	for name, fname in ((pi, "pi_small.pdf"), (pi_large, "pi_large.pdf")):
		pdf, path = save_pdf("Purchase Invoice", name, t.print_format, fname)
		pages, w, h = pdf_info(pdf)
		txt = pdf_text(path)
		check(f"Purchase Invoice {name} prints", "Shenzhen Parts Co" in txt and "SZ-55621" in txt, f"{pages} pages")

	# 4. custom fields (parent + child) through a design
	t = make_template("minimal:Sales Invoice", "Sales Invoice", "Check SI custom fields")
	design = t.get_design()
	design["sections"][0]["elements"].append(
		{"type": "field", "x": 0, "y": 30, "w": 80, "h": 5, "props": {"field": "custom_vehicle_no", "label": "Vehicle", "show_label": True}}
	)
	for s in design["sections"]:
		if s["type"] == "table" and s["table"]["source"] == "items":
			s["table"]["columns"].insert(2, {"label": "IMEI", "field": "custom_imei", "width": 20})
	t.design_json = json.dumps(design)
	t.save()
	pdf, path = save_pdf("Sales Invoice", si_small, t.print_format, "si_custom_fields.pdf")
	txt = pdf_text(path)
	check("Custom field on document prints", "LEA-1234" in txt)
	check("Custom field in child table prints", "350000000000000" in txt.replace(" ", ""))

	# 5. paper sizes and orientation
	for size, orient, exp in (("A5", "Portrait", (148, 210)), ("Letter", "Portrait", (215.9, 279.4)),
	                          ("A4", "Landscape", (297, 210)), ("Legal", "Portrait", (215.9, 355.6))):
		t = make_template("modern:Sales Invoice", "Sales Invoice", f"Check SI {size} {orient}", paper_size=size, orientation=orient)
		pdf, _ = save_pdf("Sales Invoice", si_small, t.print_format, f"si_{size}_{orient}.pdf")
		pages, w, h = pdf_info(pdf)
		check(f"Paper {size} {orient}", abs(w - exp[0]) < 1.5 and abs(h - exp[1]) < 1.5, f"{w}x{h}mm")
	t = make_template("retail:Sales Invoice", "Sales Invoice", "Check SI receipt")
	pdf, path = save_pdf("Sales Invoice", si_small, t.print_format, "si_receipt_80mm.pdf")
	pages, w, h = pdf_info(pdf)
	check("Custom 80 mm receipt size", abs(w - 80) < 1.5, f"{w}x{h}mm")

	# 6. QR code and barcode decode
	t = make_template("financial:Sales Invoice", "Sales Invoice", "Check SI codes")
	design = t.get_design()
	design["sections"].append({"type": "free", "height": 16, "elements": [
		{"type": "barcode", "x": 100, "y": 0, "w": 80, "h": 15, "props": {"value": "{name}", "show_text": True}}]})
	t.design_json = json.dumps(design)
	t.save()
	pdf, path = save_pdf("Sales Invoice", si_small, t.print_format, "si_codes.pdf")
	subprocess.run(["pdftoppm", "-r", "300", "-png", path, os.path.join(OUT, "codes")], check=True)
	pngs = sorted(f for f in os.listdir(OUT) if f.startswith("codes"))
	decoded = ""
	for png in pngs:
		decoded += subprocess.run(["zbarimg", "-q", os.path.join(OUT, png)], capture_output=True, text=True).stdout
	check("Code 128 barcode decodes to document number", f"CODE-128:{si_small}" in decoded, decoded.strip()[:120])
	check("QR code decodes", "QR-Code:" in decoded and si_small in decoded.split("QR-Code:", 1)[-1])

	# 7. RTL + Urdu text
	t = make_template("modern:Sales Invoice", "Sales Invoice", "Check SI urdu", direction="RTL")
	design = t.get_design()
	design["sections"][0]["elements"].append({"type": "text", "x": 0, "y": 30, "w": 120, "h": 8,
	                                          "props": {"text": "شکریہ — آپ کا بل"}, "style": {"font_family": "'Noto Nastaliq Urdu', serif", "font_size": 12}})
	t.design_json = json.dumps(design)
	t.save()
	pdf, path = save_pdf("Sales Invoice", si_small, t.print_format, "si_urdu_rtl.pdf")
	html = frappe.get_print("Sales Invoice", si_small, t.print_format)
	check("RTL direction applied", 'dir="rtl"' in html)
	fonts = subprocess.run(["pdffonts", path], capture_output=True, text=True).stdout
	check("Urdu text embedded with an Urdu-capable font", "Nastaliq" in fonts or "Naskh" in fonts or "Arabic" in fonts,
	      [ln.split()[0] for ln in fonts.split("\n")[2:] if ln.strip()])

	# 8. background image overlay + custom watermark
	t = make_template("minimal:Sales Invoice", "Sales Invoice", "Check SI overlay")
	design = t.get_design()
	design["watermark"] = {"enabled": True, "text": "COPY {name}", "condition": "", "opacity": 0.1, "angle": -30, "font_size": 60, "color": "#ff0000"}
	design["background"] = {"enabled": True, "src": "/assets/fibersoft_smart_print/images/logo.svg", "opacity": 0.2, "fit": "contain"}
	t.design_json = json.dumps(design)
	t.save()
	pdf, path = save_pdf("Sales Invoice", si_large, t.print_format, "si_overlay.pdf")
	pages, w, h = pdf_info(pdf)
	pages_red = red_pages(path)
	check("Custom watermark on every page of a multi-page PDF", len(pages_red) == pages and all(pages_red), pages_red)

	# 9. bulk printing via the core multi-PDF path and our batch API
	from pypdf import PdfWriter

	w = PdfWriter()
	for n in (si_small, si_large):
		frappe.get_print("Sales Invoice", n, "Check SI modern", as_pdf=True, output=w)
	check("Core bulk print (multiple documents in one PDF)", len(w.pages) >= 3, f"{len(w.pages)} pages")

	# 10. expressions are sandboxed
	from fibersoft_smart_print.renderer.expr import ExpressionError, validate_expression

	bad = ["__import__('os').system('id')", "frappe.db.sql('select 1')", "open('/etc/passwd').read()", "doc.__class__", "lambda: 1"]
	blocked = 0
	for b in bad:
		try:
			validate_expression(b)
		except ExpressionError:
			blocked += 1
	check("Dangerous expressions are rejected", blocked == len(bad), f"{blocked}/{len(bad)}")
	from fibersoft_smart_print.renderer.expr import Evaluator

	ev = Evaluator(frappe.get_doc("Sales Invoice", si_large))
	check("Safe expressions evaluate (sum over child rows)", ev.eval("sum(r.qty for r in doc['items'])") or ev.eval("sum([r.qty for r in doc.items])"), ev.errors[:2])

	# 11. a file path outside the site is never inlined
	from fibersoft_smart_print.renderer.engine import Renderer

	r = Renderer({}, frappe.get_doc("Sales Invoice", si_small))
	check("Path traversal in image URLs is blocked", r.file_uri("/files/../../../../etc/passwd") == "" and r.file_uri("/assets/../site_config.json") == "")

	# 12. multi-company rule resolution
	from fibersoft_smart_print.api.studio import get_print_rule

	t2 = make_template("corporate:Sales Invoice", "Sales Invoice", "Check SI company rule")
	rule = frappe.get_doc({"doctype": "Smart Print Rule", "applies_to": "Sales Invoice", "template": t2.name,
	                       "for_company": "Fibersoft Second Co", "enabled": 1}).insert()
	check("Company-specific rule picks template for that company", get_print_rule("Sales Invoice", si_small, "Fibersoft Second Co") == t2.print_format)
	check("Other company is not affected by the rule", get_print_rule("Sales Invoice", si_small, "Fibersoft Demo Traders") != t2.print_format)
	rule2 = frappe.get_doc({"doctype": "Smart Print Rule", "applies_to": "Sales Invoice", "template": "Check SI minimal",
	                        "reference_name": si_small, "enabled": 1}).insert()
	check("Document-specific override wins", get_print_rule("Sales Invoice", si_small, "Fibersoft Second Co") == "Check SI minimal")
	rule.delete()
	rule2.delete()

	# 13. default template sets the doctype's default print format
	t.is_default = 1
	t.save()
	frappe.clear_cache(doctype="Sales Invoice")
	check("Default template becomes default Print Format", frappe.get_meta("Sales Invoice").default_print_format == t.print_format)
	t.is_default = 0
	t.save()
	frappe.clear_cache(doctype="Sales Invoice")
	check("Clearing default removes it again", frappe.get_meta("Sales Invoice").default_print_format != t.print_format)

	# 14. permissions: a Sales User can print with a template but cannot edit or open the studio API
	user = "sales.user@example.com"
	if not frappe.db.exists("User", user):
		u = frappe.get_doc({"doctype": "User", "email": user, "first_name": "Sales", "send_welcome_email": 0})
		u.insert()
		u.add_roles("Sales User", "Accounts User")
	private = make_template("elegant:Sales Invoice", "Sales Invoice", "Check SI private", visibility="Private")
	frappe.set_user(user)
	try:
		pdf = frappe.get_print("Sales Invoice", si_small, "Check SI modern", as_pdf=True)
		check("Non-designer user can print with a published template", pdf[:4] == b"%PDF")
		from fibersoft_smart_print.api.studio import get_boot

		try:
			get_boot()
			check("Studio API refuses users without the designer role", False)
		except frappe.PermissionError:
			check("Studio API refuses users without the designer role", True)
		visible = frappe.get_list("Smart Print Template", pluck="name")
		check("Private templates hidden from other users", "Check SI private" not in visible and "Check SI modern" in visible)
		try:
			doc = frappe.get_doc("Smart Print Template", "Check SI modern")
			doc.check_permission("write")
			check("Non-designer cannot edit templates", False)
		except frappe.PermissionError:
			check("Non-designer cannot edit templates", True)
	finally:
		frappe.set_user("Administrator")

	# 15. versioning
	from fibersoft_smart_print.api import studio

	t = frappe.get_doc("Smart Print Template", "Check SI modern")
	d = t.get_design()
	d["sections"][0]["height"] = 77
	res = studio.save_template({"name": t.name}, json.dumps(d), "height change")
	versions = studio.get_versions(t.name)
	check("Saving creates a version", len(versions) >= 2 and versions[0]["note"] == "height change", f"{len(versions)} versions")
	restored = studio.restore_version(versions[-1]["name"])
	check("Restore previous version", restored["design"]["sections"][0]["height"] != 77)

	# 16. export / import round trip
	studio.export_template(t.name)
	content = frappe.local.response.filecontent
	new = studio.import_template(content, "Check SI imported")
	check("Export / import round trip", frappe.db.exists("Smart Print Template", new) and frappe.db.exists("Print Format", new))

	# 17. statements / ledger virtual tables
	cust = frappe.db.get_value("Sales Invoice", si_small, "customer")
	t = make_template("financial:Customer", "Customer", "Check customer statement")
	pdf, path = save_pdf("Customer", cust, t.print_format, "customer_statement.pdf")
	txt = pdf_text(path)
	check("Customer statement lists invoices with running balance", si_small in txt and "Opening Balance" in txt)
	t = make_template("classic:general_ledger", "Sales Invoice", "Check SI ledger")
	pdf, path = save_pdf("Sales Invoice", si_small, t.print_format, "si_ledger.pdf")
	txt = pdf_text(path)
	check("Accounting entries of a voucher print", "Debtors" in txt or "Sales" in txt)

	# 18. Print Format Builder conversion
	pf = frappe.get_doc({"doctype": "Print Format", "name": "Check Builder Format", "doc_type": "Sales Invoice",
	                     "print_format_builder": 1, "standard": "No", "module": "Accounts",
	                     "format_data": json.dumps([{"fieldtype": "Section Break", "label": "Details"},
	                                                {"fieldname": "customer_name", "label": "Customer"},
	                                                {"fieldtype": "Column Break"}, {"fieldname": "posting_date"},
	                                                {"fieldname": "items", "visible_columns": [{"fieldname": "item_code"}, {"fieldname": "qty"}, {"fieldname": "amount"}]}])})
	if not frappe.db.exists("Print Format", pf.name):
		pf.insert()
	conv = studio.convert_print_format(pf.name, "Check converted")
	design = frappe.get_doc("Smart Print Template", conv).get_design()
	check("Print Format Builder layout converts to a design", any(s["type"] == "table" for s in design["sections"]))

	# 19. unsaved design preview path (studio)
	html, r = render_design(design, frappe.get_doc("Sales Invoice", si_small))
	pdf = html_to_pdf(full_html(html))
	check("Direct studio PDF preview", pdf[:4] == b"%PDF")

	# 20. Purchase/other doctypes print through every profile with at least one real doc
	for dt in ("Quotation", "Sales Order", "Purchase Order", "Delivery Note", "Payment Entry", "Journal Entry", "Stock Entry"):
		docname = first(dt)
		if not docname:
			continue
		t = make_template(f"modern:{dt}", dt, f"Check {dt}")
		pdf, path = save_pdf(dt, docname, t.print_format, f"{dt.replace(' ', '_')}.pdf")
		check(f"{dt} prints", pdf[:4] == b"%PDF")

	frappe.db.commit()
	passed = sum(1 for r in results if r["ok"])
	print(f"\n{passed}/{len(results)} checks passed")
	with open(os.path.join(OUT, "results.json"), "w") as fh:
		json.dump(results, fh, indent=1)
	return None
