"""Whitelisted API used by Smart Print Studio. Every method checks permissions server-side."""

import json

import frappe
from frappe import _
from frappe.utils import cint, cstr, flt

from fibersoft_smart_print.renderer.engine import full_html, render_design
from fibersoft_smart_print.renderer.pdf import html_to_pdf, log_action
from fibersoft_smart_print.renderer.schema import PAPER_SIZES, normalize_design
from fibersoft_smart_print.renderer.tables import VIRTUAL_SOURCES

DESIGNER_ROLES = {"System Manager", "Smart Print Designer"}
SKIP_TYPES = {"Section Break", "Column Break", "Tab Break", "HTML", "Button", "Fold", "Heading"}
TABLE_TYPES = {"Table", "Table MultiSelect"}
TEMPLATE_FIELDS = (
	"template_name", "doc_type", "category", "for_company", "visibility", "is_default", "disabled", "paper_size",
	"orientation", "page_width", "page_height", "margin_top", "margin_bottom", "margin_left", "margin_right",
	"direction", "theme", "description",
)


# ---------------------------------------------------------------------- permissions


def can_design(user=None):
	user = user or frappe.session.user
	if user == "Administrator":
		return True
	return bool(DESIGNER_ROLES & set(frappe.get_roles(user)))


def check_can_design():
	if not can_design():
		frappe.throw(_("You need the Smart Print Designer role to use Smart Print Studio"), frappe.PermissionError)


def _json(value, default=None):
	if value is None:
		return default
	if isinstance(value, str):
		value = value.strip()
		if not value:
			return default
		return json.loads(value)
	return value


# ---------------------------------------------------------------------- boot


@frappe.whitelist()
def get_boot():
	check_can_design()
	settings = frappe.get_cached_doc("Smart Print Settings")
	themes = frappe.get_all(
		"Smart Print Theme",
		fields=["name", "is_default", "primary_color", "accent_color", "text_color", "muted_color", "border_color",
		        "table_header_bg", "table_header_color", "zebra_color", "font_family", "heading_font_family",
		        "base_font_size"],
		order_by="is_default desc, name asc",
	)
	fonts = frappe.get_list(
		"Smart Print Asset", filters={"asset_type": "Font"}, fields=["font_family_name as family", "file as src"],
		limit=50,
	)
	companies = frappe.get_list("Company", pluck="name", limit=200) if frappe.db.exists("DocType", "Company") else []
	return {
		"can_design": True,
		"is_admin": "System Manager" in frappe.get_roles(),
		"ai_enabled": bool(cint(settings.enable_ai) and settings.ai_model),
		"themes": themes,
		"default_theme": settings.default_theme,
		"fonts": fonts,
		"paper_sizes": {k: list(v) for k, v in PAPER_SIZES.items()},
		"categories": frappe.get_meta("Smart Print Template").get_field("category").options.split("\n"),
		"companies": companies,
		"default_company": frappe.defaults.get_user_default("Company"),
		"company_logo": _company_logo(),
		"default_paper_size": settings.default_paper_size or "A4",
		"allow_expressions": cint(settings.allow_expressions),
		"virtual_sources": {k: v["label"] for k, v in VIRTUAL_SOURCES.items()},
		"app_version": frappe.get_attr("fibersoft_smart_print.__version__"),
	}


def _company_logo():
	company = frappe.defaults.get_user_default("Company") or frappe.db.get_single_value("Global Defaults", "default_company")
	if company and frappe.db.exists("Company", company):
		return frappe.db.get_value("Company", company, "company_logo") or ""
	return ""


# ---------------------------------------------------------------------- fields


def _field_list(meta, include_tables=False):
	out = []
	for df in meta.fields:
		if not df.fieldname or df.fieldtype in SKIP_TYPES:
			continue
		if df.fieldtype in TABLE_TYPES and not include_tables:
			continue
		out.append(
			{
				"path": df.fieldname,
				"label": _(df.label or df.fieldname),
				"fieldtype": df.fieldtype,
				"options": df.options if df.fieldtype in ("Link", "Dynamic Link", "Currency", "Select") else "",
				"custom": cint(df.get("is_custom_field")),
			}
		)
	return out


@frappe.whitelist()
def get_fields(doctype):
	check_can_design()
	if not frappe.db.exists("DocType", doctype):
		frappe.throw(_("Document type {0} not found").format(doctype))
	meta = frappe.get_meta(doctype)
	fields = [{"path": "name", "label": _("ID / Number"), "fieldtype": "Data", "options": ""}]
	fields += _field_list(meta)
	if meta.is_submittable:
		fields.append({"path": "docstatus", "label": _("Document Status (0/1/2)"), "fieldtype": "Int", "options": ""})
	fields += [
		{"path": "owner", "label": _("Created By"), "fieldtype": "Link", "options": "User"},
		{"path": "creation", "label": _("Created On"), "fieldtype": "Datetime", "options": ""},
		{"path": "modified", "label": _("Last Updated On"), "fieldtype": "Datetime", "options": ""},
	]

	tables = []
	for df in meta.fields:
		if df.fieldtype in TABLE_TYPES and df.options:
			cmeta = frappe.get_meta(df.options)
			cfields = [{"path": "idx", "label": _("Row No"), "fieldtype": "Int", "options": ""}] + _field_list(cmeta)
			tables.append({"fieldname": df.fieldname, "label": _(df.label or df.fieldname), "doctype": df.options,
			               "fields": cfields})

	party = None
	for f, dt in (("customer", "Customer"), ("supplier", "Supplier"), ("employee", "Employee")):
		if meta.has_field(f):
			party = dt
			break
	if not party and meta.has_field("party"):
		party = "Customer"
	if doctype in ("Customer", "Supplier", "Employee"):
		party = doctype

	virtual = []
	if party in ("Customer", "Supplier"):
		virtual.append("__account_statement")
	if meta.is_submittable and frappe.db.exists("DocType", "GL Entry"):
		virtual.append("__gl_entries")
	virtual_tables = [
		{
			"fieldname": key,
			"label": _(VIRTUAL_SOURCES[key]["label"]),
			"doctype": "",
			"virtual": 1,
			"fields": [{"path": f, "label": _(l), "fieldtype": t, "options": ""} for f, t, l in VIRTUAL_SOURCES[key]["fields"]],
		}
		for key in virtual
	]

	company_fields = []
	if frappe.db.exists("DocType", "Company"):
		company_fields = [
			{"path": "company.company_name", "label": _("Company Name"), "fieldtype": "Data"},
			{"path": "company.address", "label": _("Company Address"), "fieldtype": "Small Text"},
			{"path": "company.logo", "label": _("Company Logo (path)"), "fieldtype": "Attach Image"},
			{"path": "company.phone_no", "label": _("Company Phone"), "fieldtype": "Data"},
			{"path": "company.email", "label": _("Company Email"), "fieldtype": "Data"},
			{"path": "company.website", "label": _("Company Website"), "fieldtype": "Data"},
			{"path": "company.tax_id", "label": _("Company Tax ID"), "fieldtype": "Data"},
			{"path": "company.abbr", "label": _("Company Abbreviation"), "fieldtype": "Data"},
			{"path": "company.default_currency", "label": _("Company Currency"), "fieldtype": "Link"},
			{"path": "company.country", "label": _("Company Country"), "fieldtype": "Link"},
		]
		cmeta = frappe.get_meta("Company")
		known = {f["path"].split(".", 1)[1] for f in company_fields}
		for f in _field_list(cmeta):
			if f["custom"] and f["path"] not in known:
				company_fields.append(dict(f, path="company." + f["path"]))

	bank_fields = []
	if frappe.db.exists("DocType", "Bank Account"):
		for fname, label in (("bank", "Bank Name"), ("account_name", "Account Title"),
		                     ("bank_account_no", "Account Number"), ("iban", "IBAN"), ("branch_code", "Branch Code"),
		                     ("bank.swift_number", "SWIFT Code")):
			bank_fields.append({"path": "bank." + fname, "label": _(label), "fieldtype": "Data"})

	special = [
		{"path": "__amount_in_words", "label": _("Amount in Words"), "fieldtype": "Data"},
		{"path": "__status", "label": _("Document Status"), "fieldtype": "Data"},
		{"path": "__doctype", "label": _("Document Type Name"), "fieldtype": "Data"},
		{"path": "__printed_on", "label": _("Printed On"), "fieldtype": "Datetime"},
		{"path": "__printed_by", "label": _("Printed By"), "fieldtype": "Data"},
		{"path": "__total_qty", "label": _("Total Quantity (items)"), "fieldtype": "Float"},
		{"path": "__item_count", "label": _("Number of Items"), "fieldtype": "Int"},
	]

	links = [
		{"fieldname": df.fieldname, "label": _(df.label or df.fieldname), "doctype": df.options}
		for df in meta.fields
		if df.fieldtype == "Link" and df.options and df.fieldname
	]

	return {
		"doctype": doctype,
		"label": _(doctype),
		"fields": fields,
		"tables": tables + virtual_tables,
		"links": links,
		"company": company_fields,
		"bank": bank_fields,
		"party": party,
		"special": special,
	}


@frappe.whitelist()
def get_link_fields(doctype):
	check_can_design()
	if not frappe.db.exists("DocType", doctype):
		return []
	return _field_list(frappe.get_meta(doctype))


@frappe.whitelist()
def search_documents(doctype, txt=None):
	check_can_design()
	meta = frappe.get_meta(doctype)
	fields = ["name", "modified"]
	title = meta.title_field if meta.title_field and meta.title_field != "name" else None
	if title:
		fields.append(f"{title} as title")
	for f in ("customer_name", "supplier_name", "posting_date", "transaction_date", "grand_total", "status"):
		if meta.has_field(f) and f != title:
			fields.append(f)
	or_filters = None
	if txt:
		or_filters = {"name": ["like", f"%{txt}%"]}
		if title:
			or_filters[title] = ["like", f"%{txt}%"]
	return frappe.get_list(doctype, fields=fields, or_filters=or_filters, order_by="modified desc", limit=20)


# ---------------------------------------------------------------------- preview / pdf


def _doc_for_preview(doctype, name):
	if name:
		doc = frappe.get_doc(doctype, name)
		doc.check_permission("read")
		return doc
	doc = frappe.new_doc(doctype)
	doc.name = _("Sample") + "-0001"
	return doc


@frappe.whitelist(methods=["POST"])
def render_preview(design, doctype, name=None, theme=None, template_name=None):
	check_can_design()
	design = normalize_design(_json(design, {}))
	doc = _doc_for_preview(doctype, name)
	html, r = render_design(design, doc, template_name=template_name, theme_name=theme)
	return {
		"html": full_html(html, title=doc.name, direction=design["direction"], screen=True),
		"warnings": (r.warnings + r.ev.errors)[:30],
	}


@frappe.whitelist(methods=["POST"])
def preview_pdf(design, doctype, name=None, theme=None, template_name=None):
	check_can_design()
	design = normalize_design(_json(design, {}))
	doc = _doc_for_preview(doctype, name)
	html, r = render_design(design, doc, template_name=template_name, theme_name=theme)
	pdf = html_to_pdf(full_html(html, title=doc.name, direction=design["direction"]))
	log_action("Preview", template_name, doctype if name else None, name, commit=False)
	frappe.local.response.filename = f"{(name or 'preview').replace('/', '-')}.pdf"
	frappe.local.response.filecontent = pdf
	frappe.local.response.type = "pdf"


@frappe.whitelist()
def batch_pdf(doctype, names, template):
	"""Merge many documents into one PDF using a template's Print Format."""
	from pypdf import PdfWriter

	names = _json(names, [])
	if not isinstance(names, list) or not names:
		frappe.throw(_("Select at least one document"))
	limit = cint(frappe.db.get_single_value("Smart Print Settings", "max_batch_documents")) or 200
	if len(names) > limit:
		frappe.throw(_("You can print at most {0} documents at once").format(limit))
	tpl = frappe.get_doc("Smart Print Template", template)
	tpl.check_permission("read")
	if tpl.doc_type != doctype:
		frappe.throw(_("Template {0} is not for {1}").format(template, doctype))
	if not tpl.print_format:
		tpl.publish()
	writer = PdfWriter()
	for n in names:
		doc = frappe.get_doc(doctype, n)
		if not frappe.has_permission(doctype, "print", doc=doc) and not frappe.has_permission(doctype, "read", doc=doc):
			frappe.throw(_("No permission to print {0}").format(n), frappe.PermissionError)
		frappe.get_print(doctype, n, tpl.print_format, doc=doc, as_pdf=True, output=writer)
	import io

	buf = io.BytesIO()
	writer.write(buf)
	log_action("Batch PDF", template, doctype, None, count=len(names), details=", ".join(names[:50]), commit=False)
	frappe.local.response.filename = f"{doctype.replace(' ', '-')}-batch.pdf"
	frappe.local.response.filecontent = buf.getvalue()
	frappe.local.response.type = "pdf"


# ---------------------------------------------------------------------- templates


def _template_payload(doc):
	return {
		"doc": {f: doc.get(f) for f in TEMPLATE_FIELDS + ("name", "print_format", "version", "owner", "modified",
		                                                  "source_library_key")},
		"design": doc.get_design(),
		"can_write": bool(doc.has_permission("write")),
	}


@frappe.whitelist()
def load_template(name):
	check_can_design()
	doc = frappe.get_doc("Smart Print Template", name)
	doc.check_permission("read")
	return _template_payload(doc)


@frappe.whitelist(methods=["POST"])
def save_template(data, design, note=None):
	check_can_design()
	data = _json(data, {})
	design = normalize_design(_json(design, {}))
	name = data.get("name")
	if name:
		doc = frappe.get_doc("Smart Print Template", name)
		doc.check_permission("write")
		new_name = cstr(data.get("template_name")).strip()
		if new_name and new_name != doc.name:
			if frappe.db.exists("Smart Print Template", new_name):
				frappe.throw(_("A template named {0} already exists").format(new_name))
			frappe.rename_doc("Smart Print Template", doc.name, new_name, force=True)
			doc = frappe.get_doc("Smart Print Template", new_name)
	else:
		frappe.has_permission("Smart Print Template", "create", throw=True)
		doc = frappe.new_doc("Smart Print Template")
	before = doc.design_json
	for f in TEMPLATE_FIELDS:
		if f in data:
			doc.set(f, data.get(f))
	_page_to_fields(doc, design)
	doc.design_json = json.dumps(design, separators=(",", ":"))
	doc.save()
	if doc.design_json != before or not cint(doc.version):
		doc.add_version(note or (_("Created") if not before else None))
	log_action("Save", doc.name, None, None, commit=False)
	return _template_payload(doc)


def _page_to_fields(doc, design):
	page = design.get("page") or {}
	doc.paper_size = page.get("size") or doc.paper_size or "A4"
	doc.orientation = page.get("orientation") or doc.orientation or "Portrait"
	if doc.paper_size == "Custom":
		doc.page_width = flt(page.get("width"))
		doc.page_height = flt(page.get("height"))
	m = page.get("margin") or {}
	for side in ("top", "bottom", "left", "right"):
		if side in m:
			doc.set(f"margin_{side}", flt(m[side]))
	doc.direction = "RTL" if design.get("direction") == "rtl" else "LTR"


@frappe.whitelist()
def list_templates(doc_type=None, category=None, txt=None, scope=None, limit=60):
	check_can_design()
	filters = {}
	if doc_type:
		filters["doc_type"] = doc_type
	if category:
		filters["category"] = category
	if scope == "mine":
		filters["owner"] = frappe.session.user
	or_filters = {"template_name": ["like", f"%{txt}%"], "doc_type": ["like", f"%{txt}%"]} if txt else None
	rows = frappe.get_list(
		"Smart Print Template",
		fields=["name", "template_name", "doc_type", "category", "for_company", "visibility", "is_default", "disabled",
		        "owner", "modified", "version", "design_json", "theme", "print_format"],
		filters=filters,
		or_filters=or_filters,
		order_by="modified desc",
		limit=min(cint(limit) or 60, 200),
	)
	for r in rows:
		try:
			r["design"] = json.loads(r.pop("design_json") or "{}")
		except ValueError:
			r["design"] = {}
	return rows


@frappe.whitelist(methods=["POST"])
def duplicate_template(name, new_name=None):
	check_can_design()
	src = frappe.get_doc("Smart Print Template", name)
	src.check_permission("read")
	new_name = cstr(new_name).strip() or _unique_name(f"{src.template_name} (Copy)")
	if frappe.db.exists("Smart Print Template", new_name):
		frappe.throw(_("A template named {0} already exists").format(new_name))
	doc = frappe.copy_doc(src)
	doc.template_name = new_name
	doc.is_default = 0
	doc.print_format = None
	doc.version = 0
	doc.visibility = "Private" if not can_design() else src.visibility
	doc.insert()
	doc.add_version(_("Duplicated from {0}").format(name))
	return doc.name


def _unique_name(base):
	name, i = base, 2
	while frappe.db.exists("Smart Print Template", name) or frappe.db.exists("Print Format", name):
		name = f"{base} {i}"
		i += 1
	return name


@frappe.whitelist(methods=["POST"])
def delete_template(name):
	check_can_design()
	frappe.delete_doc("Smart Print Template", name)
	return True


@frappe.whitelist(methods=["POST"])
def set_default(name, value=1):
	check_can_design()
	doc = frappe.get_doc("Smart Print Template", name)
	doc.check_permission("write")
	doc.is_default = cint(value)
	doc.save()
	return doc.is_default


@frappe.whitelist()
def export_template(name):
	check_can_design()
	doc = frappe.get_doc("Smart Print Template", name)
	doc.check_permission("read")
	payload = {
		"fsp_export": 1,
		"app_version": frappe.get_attr("fibersoft_smart_print.__version__"),
		"template": {f: doc.get(f) for f in TEMPLATE_FIELDS if f not in ("for_company", "is_default", "theme")},
		"design": doc.get_design(),
	}
	log_action("Export", doc.name, None, None)
	frappe.local.response.filename = f"{doc.name}.smartprint.json"
	frappe.local.response.filecontent = json.dumps(payload, indent=1)
	frappe.local.response.type = "download"


@frappe.whitelist(methods=["POST"])
def import_template(content, template_name=None):
	check_can_design()
	frappe.has_permission("Smart Print Template", "create", throw=True)
	try:
		payload = _json(content, {})
	except ValueError:
		frappe.throw(_("The file is not valid JSON"))
	if not isinstance(payload, dict) or not payload.get("fsp_export"):
		frappe.throw(_("This file is not a Smart Print Studio template export"))
	t = payload.get("template") or {}
	if not frappe.db.exists("DocType", t.get("doc_type")):
		frappe.throw(_("Document type {0} does not exist on this site").format(t.get("doc_type")))
	doc = frappe.new_doc("Smart Print Template")
	for f in TEMPLATE_FIELDS:
		if f in t and f not in ("for_company", "is_default", "theme"):
			doc.set(f, t[f])
	doc.template_name = _unique_name(cstr(template_name).strip() or cstr(t.get("template_name")) or "Imported Template")
	design = normalize_design(payload.get("design") or {})
	doc.design_json = json.dumps(design)
	doc.insert()
	doc.add_version(_("Imported"))
	log_action("Import", doc.name, None, None, commit=False)
	return doc.name


@frappe.whitelist()
def get_versions(name):
	check_can_design()
	frappe.get_doc("Smart Print Template", name).check_permission("read")
	return frappe.get_all(
		"Smart Print Template Version",
		filters={"template": name},
		fields=["name", "version_no", "note", "owner", "creation"],
		order_by="version_no desc",
		limit=50,
	)


@frappe.whitelist(methods=["POST"])
def restore_version(version):
	check_can_design()
	v = frappe.get_doc("Smart Print Template Version", version)
	doc = frappe.get_doc("Smart Print Template", v.template)
	doc.check_permission("write")
	doc.design_json = v.design_json
	_page_to_fields(doc, normalize_design(v.design_json))
	doc.save()
	doc.add_version(_("Restored version {0}").format(v.version_no))
	log_action("Restore", doc.name, None, None, details=f"v{v.version_no}", commit=False)
	return _template_payload(doc)


# ---------------------------------------------------------------------- library


@frappe.whitelist()
def get_library(doc_type=None):
	check_can_design()
	from fibersoft_smart_print.library.factory import library_index, library_designs_for

	if doc_type:
		return library_designs_for(doc_type)
	return library_index()


@frappe.whitelist(methods=["POST"])
def create_from_library(key, doc_type, template_name=None, company=None, theme=None):
	check_can_design()
	frappe.has_permission("Smart Print Template", "create", throw=True)
	from fibersoft_smart_print.library.factory import build_design, style_info

	design, title, category = build_design(key, doc_type)
	doc = frappe.new_doc("Smart Print Template")
	doc.template_name = _unique_name(cstr(template_name).strip() or title)
	doc.doc_type = doc_type
	doc.category = category
	doc.for_company = company
	doc.theme = theme
	doc.source_library_key = key
	_page_to_fields(doc, design)
	doc.design_json = json.dumps(design)
	doc.insert()
	doc.add_version(_("Created from library: {0}").format(style_info(key).get("title", key)))
	return doc.name


@frappe.whitelist(methods=["POST"])
def convert_print_format(print_format, template_name=None):
	check_can_design()
	from fibersoft_smart_print.library.convert import convert

	pf = frappe.get_doc("Print Format", print_format)
	pf.check_permission("read")
	design = convert(pf)
	doc = frappe.new_doc("Smart Print Template")
	doc.template_name = _unique_name(cstr(template_name).strip() or f"{pf.name} (Studio)")
	doc.doc_type = pf.doc_type
	doc.category = "Custom"
	_page_to_fields(doc, design)
	doc.design_json = json.dumps(design)
	doc.insert()
	doc.add_version(_("Converted from Print Format {0}").format(pf.name))
	return doc.name


# ---------------------------------------------------------------------- assets


@frappe.whitelist()
def list_assets(asset_type=None):
	check_can_design()
	filters = {"asset_type": asset_type} if asset_type else {}
	return frappe.get_list(
		"Smart Print Asset",
		filters=filters,
		fields=["name", "asset_name", "asset_type", "file", "for_company", "font_family_name"],
		order_by="modified desc",
		limit=200,
	)


# ---------------------------------------------------------------------- rules (used on every form)


@frappe.whitelist()
def get_print_rule(doctype, name=None, company=None):
	"""Pick the best template for this document: specific document > user > company > default."""
	if not frappe.has_permission(doctype, "read"):
		return None
	user = frappe.session.user
	best, best_score = None, -1
	for r in frappe.get_all(
		"Smart Print Rule",
		filters={"enabled": 1, "applies_to": doctype},
		fields=["template", "for_company", "user", "reference_name", "priority"],
		ignore_permissions=True,
	):
		if r.reference_name and r.reference_name != name:
			continue
		if r.user and r.user != user:
			continue
		if r.for_company and r.for_company != company:
			continue
		score = (8 if r.reference_name else 0) + (4 if r.user else 0) + (2 if r.for_company else 0)
		score = score * 1000 + cint(r.priority)
		if score > best_score:
			best, best_score = r.template, score
	if not best and company:
		best = frappe.db.get_value(
			"Smart Print Template", {"doc_type": doctype, "for_company": company, "is_default": 1, "disabled": 0}, "name"
		)
	if not best:
		return None
	pf, disabled = frappe.db.get_value("Smart Print Template", best, ["print_format", "disabled"]) or (None, 1)
	if disabled or not pf:
		return None
	return pf


@frappe.whitelist()
def templates_for_doctype(doctype):
	if not frappe.has_permission(doctype, "read"):
		return []
	return frappe.get_list(
		"Smart Print Template",
		filters={"doc_type": doctype, "disabled": 0},
		fields=["name", "print_format", "is_default", "for_company", "category"],
		order_by="is_default desc, modified desc",
	)


@frappe.whitelist(methods=["POST"])
def render_parts(design, doctype, name=None, theme=None):
	"""Server-rendered inner HTML for every element and table, so the editor canvas can show real
	document data with exactly the same formatting as the PDF."""
	check_can_design()
	from fibersoft_smart_print.renderer.engine import Renderer
	from fibersoft_smart_print.renderer.schema import iter_elements

	design = normalize_design(_json(design, {}))
	doc = _doc_for_preview(doctype, name)
	r = Renderer(design, doc, theme_name=theme)
	elements = {}
	for band in ("header", "footer"):
		for e in design[band]["elements"] + design[band]["first_page"]["elements"]:
			elements[e["id"]] = r.element_inner(e, band)
	for s in design["sections"]:
		for e in s.get("elements") or []:
			elements[e["id"]] = r.element_inner(e, None)
	tables = {}
	for s in design["sections"]:
		if s["type"] == "table":
			try:
				tables[s["id"]] = r.table(s["table"])
			except Exception as e:
				tables[s["id"]] = f"<div style='color:#b91c1c'>{frappe.utils.escape_html(str(e))}</div>"
	return {"elements": elements, "tables": tables, "css": r.css(), "warnings": (r.warnings + r.ev.errors)[:30],
	        "theme": r.theme}
