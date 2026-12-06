# Copyright (c) 2026, Fibersoft and contributors
# For license information, please see license.txt

import os

import frappe
from frappe import _
from frappe.model.document import Document

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp"}
FONT_EXT = {".ttf", ".otf", ".woff", ".woff2"}


class SmartPrintAsset(Document):
	def validate(self):
		ext = os.path.splitext((self.file or "").split("?")[0])[1].lower()
		if self.asset_type == "Font":
			if ext not in FONT_EXT:
				frappe.throw(_("Fonts must be .ttf, .otf, .woff or .woff2 files"))
			if not self.font_family_name:
				self.font_family_name = os.path.splitext(os.path.basename(self.file))[0].replace("-", " ")
		elif ext not in IMAGE_EXT:
			frappe.throw(_("Images must be PNG, JPG, GIF, SVG or WEBP files"))
		self.font_family_name = (self.font_family_name or "").replace("'", "").replace('"', "")[:80]
