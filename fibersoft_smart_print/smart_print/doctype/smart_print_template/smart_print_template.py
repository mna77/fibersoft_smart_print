# Copyright (c) 2026, Fibersoft and contributors
# For license information, please see license.txt

import json
import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt

from fibersoft_smart_print.renderer.expr import ExpressionError, validate_expression
from fibersoft_smart_print.renderer.schema import PAPER_SIZES, default_design, iter_expressions, normalize_design

NAME_RE = re.compile(r"^[^\"'\\{}<>%#/]{2,120}$")
GENERATOR = "Smart Print"
MAX_VERSIONS = 50


class SmartPrintTemplate(Document):
	def get_design(self):
		try:
			design = json.loads(self.design_json or "{}")
		except ValueError:
			design = {}
		design = normalize_design(design or default_design(self.doc_type))
		return self.apply_page_fields(design)

	def apply_page_fields(self, design):
		page = design["page"]
		page["size"] = self.paper_size or "A4"
		page["orientation"] = self.orientation or "Portrait"
		if page["size"] == "Custom":
			page["width"] = flt(self.page_width) or 210
			page["height"] = flt(self.page_height) or 297
		else:
			w, h = PAPER_SIZES.get(page["size"], (210, 297))
			if page["orientation"] == "Landscape":
				w, h = h, w
			page["width"], page["height"] = w, h
		for side in ("top", "bottom", "left", "right"):
			v = self.get(f"margin_{side}")
			page["margin"][side] = flt(v) if v is not None else 10
		design["direction"] = "rtl" if self.direction == "RTL" else "ltr"
		design["doc_type"] = self.doc_type
		return design

	def validate(self):
		self.template_name = (self.template_name or "").strip()
		if not NAME_RE.match(self.template_name):
			frappe.throw(_("Template name may not contain quotes, slashes, braces, < > % or #"))
		meta = frappe.get_meta(self.doc_type)
		if meta.istable or meta.issingle:
			frappe.throw(_("Templates can only be created for regular document types"))
		if self.paper_size == "Custom" and (flt(self.page_width) < 30 or flt(self.page_height) < 30):
			frappe.throw(_("Please set a page width and height of at least 30 mm for a custom paper size"))

		design = normalize_design(self.design_json or default_design(self.doc_type))
		design = self.apply_page_fields(design)
		if cint(frappe.db.get_single_value("Smart Print Settings", "allow_expressions") or 1):
			for where, expr in iter_expressions(design):
				try:
					validate_expression(expr)
				except ExpressionError as e:
					frappe.throw(_("Invalid expression in {0}: {1}").format(where, str(e)))
		self.design_json = json.dumps(design, separators=(",", ":"))
		self.check_print_format_name()

	def check_print_format_name(self):
		existing = frappe.db.get_value("Print Format", self.template_name, ["name", "html"], as_dict=True)
		if existing and existing.name != self.print_format and "smart_print_render" not in (existing.html or ""):
			frappe.throw(
				_("A Print Format named {0} already exists. Please choose another template name.").format(
					frappe.bold(self.template_name)
				)
			)

	def on_update(self):
		self.publish()
		if self.is_default:
			self.make_default()
		else:
			self.clear_default()

	def publish(self):
		"""Create or update the standard Print Format that renders this template."""
		pf_name = self.template_name
		html = '{{ smart_print_render(doc, "%s") }}' % self.template_name
		values = {
			"doc_type": self.doc_type,
			"module": "Smart Print",
			"standard": "No",
			"custom_format": 1,
			"print_format_type": "Jinja",
			"print_format_builder": 0,
			"print_format_builder_beta": 0,
			"raw_printing": 0,
			"html": html,
			"disabled": cint(self.disabled),
			"margin_top": flt(self.margin_top),
			"margin_bottom": flt(self.margin_bottom),
			"margin_left": flt(self.margin_left),
			"margin_right": flt(self.margin_right),
			"align_labels_right": 0,
			"show_section_headings": 0,
			"line_breaks": 0,
			"absolute_value": 0,
		}
		pf_meta = frappe.get_meta("Print Format")
		gen_df = pf_meta.get_field("pdf_generator")
		if gen_df and GENERATOR in (gen_df.options or "").split("\n"):
			values["pdf_generator"] = GENERATOR
		if pf_meta.get_field("page_number"):
			values["page_number"] = "Hide"

		old = self.print_format
		if old and old != pf_name and frappe.db.exists("Print Format", old):
			frappe.flags.fsp_deleting_print_format = True
			try:
				frappe.delete_doc("Print Format", old, ignore_permissions=True, force=True)
			finally:
				frappe.flags.fsp_deleting_print_format = False

		if frappe.db.exists("Print Format", pf_name):
			pf = frappe.get_doc("Print Format", pf_name)
		else:
			pf = frappe.new_doc("Print Format")
			pf.name = pf_name
		pf.update({k: v for k, v in values.items() if pf_meta.get_field(k)})
		pf.flags.ignore_permissions = True
		if pf.is_new():
			pf.insert(ignore_permissions=True)
		else:
			pf.save(ignore_permissions=True)
		if self.print_format != pf.name:
			self.db_set("print_format", pf.name, update_modified=False)

	def make_default(self):
		# one default per document type + company
		others = frappe.get_all(
			"Smart Print Template",
			filters={
				"doc_type": self.doc_type,
				"is_default": 1,
				"name": ["!=", self.name],
				"for_company": self.for_company or ["is", "not set"],
			},
			pluck="name",
		)
		for o in others:
			frappe.db.set_value("Smart Print Template", o, "is_default", 0)
		if not self.for_company:
			from frappe.custom.doctype.property_setter.property_setter import make_property_setter

			make_property_setter(
				self.doc_type, None, "default_print_format", self.print_format or self.template_name, "Data",
				for_doctype=True, validate_fields_for_doctype=False,
			)
			frappe.clear_cache(doctype=self.doc_type)

	def clear_default(self):
		if self.for_company:
			return
		name = frappe.db.get_value(
			"Property Setter",
			{"doc_type": self.doc_type, "property": "default_print_format", "value": self.print_format or self.template_name},
		)
		if name:
			frappe.delete_doc("Property Setter", name, ignore_permissions=True)
			frappe.clear_cache(doctype=self.doc_type)

	def on_trash(self):
		self.clear_default()
		for v in frappe.get_all("Smart Print Template Version", filters={"template": self.name}, pluck="name"):
			frappe.delete_doc("Smart Print Template Version", v, ignore_permissions=True)
		for r in frappe.get_all("Smart Print Rule", filters={"template": self.name}, pluck="name"):
			frappe.delete_doc("Smart Print Rule", r, ignore_permissions=True)
		frappe.db.set_value("Smart Print Log", {"template": self.name}, "template", None)
		if self.print_format and frappe.db.exists("Print Format", self.print_format):
			frappe.flags.fsp_deleting_print_format = True
			try:
				frappe.delete_doc("Print Format", self.print_format, ignore_permissions=True, force=True)
			finally:
				frappe.flags.fsp_deleting_print_format = False

	# ------------------------------------------------------------------ versions

	def add_version(self, note=None):
		version_no = cint(self.version) + 1
		frappe.get_doc(
			{
				"doctype": "Smart Print Template Version",
				"template": self.name,
				"version_no": version_no,
				"note": (note or "")[:140],
				"design_json": self.design_json,
			}
		).insert(ignore_permissions=True)
		self.db_set("version", version_no, update_modified=False)
		old = frappe.get_all(
			"Smart Print Template Version",
			filters={"template": self.name},
			order_by="version_no desc",
			pluck="name",
			start=MAX_VERSIONS,
			limit=500,
		)
		for name in old:
			frappe.delete_doc("Smart Print Template Version", name, ignore_permissions=True)
		return version_no


def on_print_format_trash(doc, method=None):
	"""Someone deleted a published Print Format by hand: unlink it so the next save republishes."""
	if frappe.flags.fsp_deleting_print_format:
		return
	name = frappe.db.get_value("Smart Print Template", {"print_format": doc.name}, "name")
	if name:
		frappe.db.set_value("Smart Print Template", name, "print_format", None, update_modified=False)
