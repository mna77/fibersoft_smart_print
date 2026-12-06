import frappe

ROLE = "Smart Print Designer"
GENERATOR = "Smart Print"


def before_install():
	if not frappe.db.exists("Role", ROLE):
		frappe.get_doc({"doctype": "Role", "role_name": ROLE, "desk_access": 1}).insert(ignore_permissions=True)


def after_install():
	ensure_pdf_generator_option()
	create_default_themes()
	frappe.db.commit()


def after_migrate():
	ensure_pdf_generator_option()


def ensure_pdf_generator_option():
	"""Register our PDF generator name on Print Format.pdf_generator (a customisation,
	not a core change). The generator itself still uses the standard wkhtmltopdf engine and
	only adds page-level watermarks / backgrounds on top."""
	meta = frappe.get_meta("Print Format")
	df = meta.get_field("pdf_generator")
	if not df:
		return
	options = [o for o in (df.options or "").split("\n") if o]
	if GENERATOR in options:
		return
	options.append(GENERATOR)
	from frappe.custom.doctype.property_setter.property_setter import make_property_setter

	make_property_setter(
		"Print Format", "pdf_generator", "options", "\n".join(options), "Text", validate_fields_for_doctype=False
	)


def remove_pdf_generator_option():
	ps = frappe.db.get_value(
		"Property Setter",
		{"doc_type": "Print Format", "field_name": "pdf_generator", "property": "options"},
		["name", "value"],
		as_dict=True,
	)
	if not ps:
		return
	options = [o for o in (ps.value or "").split("\n") if o and o != GENERATOR]
	if options == ["wkhtmltopdf"] or not options:
		frappe.delete_doc("Property Setter", ps.name, ignore_permissions=True)
	else:
		frappe.db.set_value("Property Setter", ps.name, "value", "\n".join(options))


THEMES = [
	dict(theme_name="Fibersoft Blue", is_default=1, primary_color="#1f4e79", accent_color="#2e86de",
	     table_header_bg="#1f4e79", zebra_color="#f3f6fa"),
	dict(theme_name="Emerald", primary_color="#065f46", accent_color="#10b981", table_header_bg="#065f46",
	     zebra_color="#f0fdf4"),
	dict(theme_name="Charcoal", primary_color="#111827", accent_color="#6b7280", table_header_bg="#111827",
	     zebra_color="#f9fafb"),
	dict(theme_name="Burgundy", primary_color="#7f1d1d", accent_color="#b45309", table_header_bg="#7f1d1d",
	     zebra_color="#fdf6f0", font_family="Georgia, 'Times New Roman', serif",
	     heading_font_family="Georgia, 'Times New Roman', serif"),
]


def create_default_themes():
	for t in THEMES:
		if not frappe.db.exists("Smart Print Theme", t["theme_name"]):
			frappe.get_doc({"doctype": "Smart Print Theme", **t}).insert(ignore_permissions=True)
	settings = frappe.get_single("Smart Print Settings")
	if not settings.max_batch_documents:  # never configured: apply defaults
		settings.default_theme = settings.default_theme or "Fibersoft Blue"
		settings.default_paper_size = "A4"
		settings.enable_audit_log = 1
		settings.allow_expressions = 1
		settings.max_batch_documents = 200
		settings.save(ignore_permissions=True)


def before_uninstall():
	"""Remove the Print Formats we published (they would point at a missing renderer) and our
	Property Setter. Templates themselves are removed with the app's DocTypes."""
	names = frappe.get_all("Smart Print Template", pluck="print_format", filters={"print_format": ["is", "set"]})
	for pf in names:
		if frappe.db.exists("Print Format", pf):
			_clear_default_print_format(pf)
			frappe.delete_doc("Print Format", pf, ignore_permissions=True, force=True)
	remove_pdf_generator_option()
	frappe.db.commit()


def _clear_default_print_format(pf):
	for ps in frappe.get_all(
		"Property Setter", filters={"property": "default_print_format", "value": pf}, pluck="name"
	):
		frappe.delete_doc("Property Setter", ps, ignore_permissions=True)
