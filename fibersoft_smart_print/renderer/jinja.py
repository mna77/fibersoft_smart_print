import frappe
from markupsafe import Markup


def smart_print_render(doc, template_name):
	"""Called from a published Print Format: {{ smart_print_render(doc, "Template") }}."""
	from .engine import render_template_for_doc

	if not frappe.db.exists("Smart Print Template", template_name):
		return Markup(
			f"<div style='padding:10mm;color:#b91c1c'>Smart Print template "
			f"'{frappe.utils.escape_html(template_name)}' was not found.</div>"
		)
	return Markup(render_template_for_doc(doc, template_name))
