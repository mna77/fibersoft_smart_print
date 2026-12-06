# Copyright (c) 2026, Fibersoft and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class SmartPrintTheme(Document):
	def on_update(self):
		if self.is_default:
			frappe.db.sql(
				"update `tabSmart Print Theme` set is_default=0 where name!=%s and is_default=1", self.name
			)
			frappe.db.set_single_value("Smart Print Settings", "default_theme", self.name)
		frappe.clear_document_cache("Smart Print Theme", self.name)
