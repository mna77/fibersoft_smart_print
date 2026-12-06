# Copyright (c) 2026, Fibersoft and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint


class SmartPrintSettings(Document):
	def validate(self):
		if cint(self.max_batch_documents) <= 0:
			self.max_batch_documents = 200
		if self.enable_ai and not self.ai_model:
			frappe.throw(_("Please set the AI model name"))
		if self.ai_base_url and not self.ai_base_url.startswith("https://"):
			frappe.throw(_("The AI base URL must start with https://"))

	def on_update(self):
		frappe.clear_document_cache("Smart Print Settings", "Smart Print Settings")
