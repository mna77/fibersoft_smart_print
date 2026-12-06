"""Resolves field paths of a design against a real document and formats the values.

Path syntax (dots separate parts):
    customer_name            field on the document (or on the row inside a table)
    doc.customer_name        always the parent document
    row.qty                  always the current table row
    customer.territory       field of the record linked by the Link field `customer`
    item_code.item_group     same, from a table row
    company.phone_no         the document's company (also company.address, company.logo)
    party.tax_id             the document's customer / supplier / party record
    bank.bank_account_no     the company's default bank account
    __amount_in_words, __printed_on, __printed_by, __doctype, __status, __total_qty
"""

import frappe
from frappe import _
from frappe.utils import cint, cstr, flt, format_datetime, formatdate, get_datetime, getdate, now_datetime
from frappe.utils.html_utils import sanitize_html

from .expr import Evaluator

NO_VALUE_TYPES = {"Section Break", "Column Break", "Tab Break", "HTML", "Button", "Fold", "Heading", "Image"}
RICH_TYPES = {"Text Editor", "HTML Editor", "Markdown Editor"}
NUMERIC_TYPES = {"Currency", "Float", "Int", "Percent"}

PARTY_FIELDS = (
	("customer", "Customer"),
	("supplier", "Supplier"),
	("employee", "Employee"),
)


class Resolved:
	__slots__ = ("value", "df", "ctx", "rich")

	def __init__(self, value=None, df=None, ctx=None, rich=False):
		self.value = value
		self.df = df
		self.ctx = ctx
		self.rich = rich


class Resolver:
	def __init__(self, doc, settings=None):
		self.doc = doc
		self.settings = settings or frappe._dict()
		self._link_cache = {}
		self._company_cache = None
		self._bank_cache = None
		self.evaluator = Evaluator(doc, enabled=cint(self.settings.get("allow_expressions", 1)))

	# ---------------------------------------------------------------- context records

	def company_name(self):
		doc = self.doc
		return (
			(doc.get("company") if doc else None)
			or frappe.defaults.get_user_default("Company")
			or frappe.db.get_single_value("Global Defaults", "default_company")
		)

	def company(self):
		if self._company_cache is None:
			name = self.company_name()
			data = frappe._dict()
			if name and frappe.db.exists("Company", name):
				data = frappe._dict(frappe.get_cached_doc("Company", name).as_dict())
				try:
					from frappe.contacts.doctype.address.address import get_company_address

					addr = get_company_address(name) or {}
					data["address"] = addr.get("company_address_display") or ""
				except Exception:
					data["address"] = ""
				data["logo"] = data.get("company_logo") or ""
				data["name"] = name
			self._company_cache = data
		return self._company_cache

	def bank(self):
		if self._bank_cache is None:
			data = frappe._dict()
			company = self.company_name()
			if company and frappe.db.exists("DocType", "Bank Account"):
				name = frappe.db.get_value(
					"Bank Account", {"company": company, "is_company_account": 1, "is_default": 1}, "name"
				) or frappe.db.get_value("Bank Account", {"company": company, "is_company_account": 1}, "name")
				if name:
					data = frappe._dict(frappe.get_cached_doc("Bank Account", name).as_dict())
			self._bank_cache = data
		return self._bank_cache

	def party_ref(self):
		doc = self.doc
		if not doc:
			return None, None
		for field, dt in PARTY_FIELDS:
			if doc.meta.has_field(field) and doc.get(field):
				return dt, doc.get(field)
		if doc.get("party_type") and doc.get("party"):
			return doc.get("party_type"), doc.get("party")
		if doc.doctype in ("Customer", "Supplier", "Employee"):
			return doc.doctype, doc.name
		return None, None

	def linked(self, doctype, name):
		key = (doctype, name)
		if key not in self._link_cache:
			data = None
			if doctype and name and frappe.db.exists(doctype, name):
				if cint(self.settings.get("linked_data_ignore_permissions")) or frappe.has_permission(
					doctype, "read", doc=name
				):
					data = frappe.get_cached_doc(doctype, name)
			self._link_cache[key] = data
		return self._link_cache[key]

	# ---------------------------------------------------------------- resolution

	def special(self, key):
		doc = self.doc
		if key == "__amount_in_words":
			if doc.get("in_words"):
				return Resolved(doc.get("in_words"))
			total = doc.get("rounded_total") or doc.get("grand_total") or doc.get("paid_amount") or 0
			currency = doc.get("currency") or doc.get("paid_from_account_currency") or self.company().get(
				"default_currency"
			)
			from frappe.utils import money_in_words

			return Resolved(money_in_words(total, currency))
		if key == "__printed_on":
			return Resolved(now_datetime(), frappe._dict(fieldtype="Datetime"))
		if key == "__printed_by":
			return Resolved(frappe.utils.get_fullname(frappe.session.user))
		if key == "__doctype":
			return Resolved(_(doc.doctype))
		if key == "__status":
			if doc.docstatus == 2:
				return Resolved(_("Cancelled"))
			if doc.docstatus == 0:
				return Resolved(_("Draft"))
			return Resolved(_(doc.get("status") or "Submitted"))
		if key == "__total_qty":
			rows = doc.get("items") or []
			return Resolved(sum(flt(r.get("qty")) for r in rows), frappe._dict(fieldtype="Float"))
		if key == "__item_count":
			return Resolved(len(doc.get("items") or []), frappe._dict(fieldtype="Int"))
		if key == "__name":
			return Resolved(doc.name)
		return Resolved(None)

	def resolve(self, path, row=None):
		"""Return a Resolved for `path`. Never raises for bad paths (returns empty)."""
		if not path or not self.doc:
			return Resolved(None)
		parts = path.split(".")
		head = parts[0]

		if head.startswith("__"):
			return self.special(head)

		if head == "doc":
			return self._walk(self.doc, parts[1:])
		if head == "row":
			return self._walk(row, parts[1:]) if row is not None else Resolved(None)
		if head == "company" and len(parts) > 1:
			return self._from_dict(self.company(), parts[1:], "Company")
		if head == "bank" and len(parts) > 1:
			return self._from_dict(self.bank(), parts[1:], "Bank Account")
		if head == "party" and len(parts) > 1:
			dt, name = self.party_ref()
			rec = self.linked(dt, name) if dt else None
			return self._walk(rec, parts[1:]) if rec else Resolved(None)

		if row is not None and _has_field(row, head):
			return self._walk(row, parts)
		return self._walk(self.doc, parts)

	def _from_dict(self, data, parts, doctype):
		if not data:
			return Resolved(None)
		key = parts[0]
		df = None
		try:
			df = frappe.get_meta(doctype).get_field(key)
		except Exception:
			df = None
		if key in ("address",):
			return Resolved(data.get(key), frappe._dict(fieldtype="Small Text"), rich=True)
		val = data.get(key)
		if df and df.fieldtype == "Link" and len(parts) > 1:
			rec = self.linked(df.options, val)
			return self._walk(rec, parts[1:]) if rec else Resolved(None)
		return Resolved(val, df)

	def _walk(self, rec, parts):
		depth = 0
		while rec is not None and parts:
			key = parts[0]
			meta = getattr(rec, "meta", None)
			df = meta.get_field(key) if meta else None
			if len(parts) == 1:
				if df is None and meta is not None and key not in ("name", "owner", "creation", "modified", "idx", "docstatus"):
					# unknown field: still allow plain attributes on the record
					val = rec.get(key) if hasattr(rec, "get") else None
					return Resolved(val, None, rec)
				if key in ("creation", "modified"):
					df = frappe._dict(fieldtype="Datetime")
				val = rec.get(key)
				return Resolved(val, df, rec, rich=bool(df and df.fieldtype in RICH_TYPES))
			if df and df.fieldtype == "Link":
				rec = self.linked(df.options, rec.get(key))
			elif df and df.fieldtype == "Dynamic Link":
				rec = self.linked(rec.get(df.options), rec.get(key))
			else:
				return Resolved(None)
			parts = parts[1:]
			depth += 1
			if depth > 3:
				return Resolved(None)
		return Resolved(None)

	# ---------------------------------------------------------------- formatting

	def currency_for(self, res, fmt):
		if fmt and fmt.get("currency_field"):
			c = self.resolve(fmt["currency_field"]).value
			if c:
				return c
		df = res.df
		ctx = res.ctx
		if df and df.get("options") and df.fieldtype == "Currency":
			opt = df.options
			if ctx is not None and ":" not in opt:
				val = ctx.get(opt) if hasattr(ctx, "get") else None
				if not val and getattr(ctx, "parent_doc", None):
					val = ctx.parent_doc.get(opt)
				if not val and self.doc.get(opt):
					val = self.doc.get(opt)
				if val:
					return val
		return self.doc.get("currency") or self.company().get("default_currency")

	def format(self, res, fmt=None):
		"""Format a Resolved into (text, is_html)."""
		fmt = fmt or {}
		value = res.value
		ftype = fmt.get("type") or "auto"
		df = res.df

		if value is None or value == "":
			return "", False
		is_num = isinstance(value, (int, float)) and not isinstance(value, bool)
		if fmt.get("hide_zero") and (is_num or (df and df.fieldtype in NUMERIC_TYPES)) and flt(value) == 0:
			return "", False

		decimals = fmt.get("decimals")
		text, is_html = None, False
		try:
			if ftype == "auto":
				if res.rich or (df and df.fieldtype in RICH_TYPES):
					return sanitize_html(cstr(value)), True
				if isinstance(value, str) and "<" in value and (not df or df.fieldtype in TEXT_TYPES) and _looks_html(value):
					return sanitize_html(value), True
				if df and df.fieldtype in ("Attach Image", "Attach", "Signature"):
					text = cstr(value)
				elif df:
					if df.fieldtype == "Currency" and decimals is None:
						text = frappe.utils.fmt_money(value, currency=self.currency_for(res, fmt),
						                              precision=_precision(df, res.ctx))
					elif df.fieldtype in ("Currency", "Float", "Percent") and decimals is not None:
						text = frappe.utils.fmt_money(value, precision=decimals,
						                              currency=self.currency_for(res, fmt) if df.fieldtype == "Currency" else None)
						if df.fieldtype == "Percent":
							text += "%"
					elif df.fieldtype == "Check":
						text = _("Yes") if cint(value) else _("No")
					else:
						text = frappe.format_value(value, df, res.ctx if hasattr(res.ctx, "meta") else None)
				elif is_num:
					text = frappe.utils.fmt_money(value, precision=decimals if decimals is not None else None)
				else:
					text = cstr(value)
			elif ftype == "currency":
				text = frappe.utils.fmt_money(flt(value), precision=decimals if decimals is not None else _precision(df, res.ctx),
				                              currency=self.currency_for(res, fmt))
			elif ftype == "number":
				text = frappe.utils.fmt_money(flt(value), precision=decimals if decimals is not None else _precision(df, res.ctx))
			elif ftype == "integer":
				text = frappe.utils.fmt_money(cint(round(flt(value))), precision=0)
			elif ftype == "percent":
				text = frappe.utils.fmt_money(flt(value), precision=decimals if decimals is not None else 2) + "%"
			elif ftype == "date":
				text = formatdate(getdate(value), fmt.get("date_format") or None)
			elif ftype == "datetime":
				text = format_datetime(get_datetime(value), (fmt.get("date_format") + " HH:mm") if fmt.get("date_format") else None)
			elif ftype == "time":
				text = get_datetime(value).strftime("%H:%M") if not isinstance(value, str) or ":" not in value else value[:5]
			elif ftype == "words":
				from frappe.utils import money_in_words

				text = money_in_words(flt(value), self.currency_for(res, fmt))
			elif ftype == "yesno":
				text = _("Yes") if cint(value) else _("No")
			elif ftype in ("upper", "lower", "title", "text", "raw"):
				text = cstr(value)
				if res.rich or (df and df.fieldtype in RICH_TYPES):
					text = frappe.utils.strip_html(text)
				text = {"upper": text.upper(), "lower": text.lower(), "title": text.title()}.get(ftype, text)
			else:
				text = cstr(value)
		except Exception:
			text = cstr(value)

		text = cstr(text)
		if df and df.fieldtype in ("Date",) and ftype == "auto" and fmt.get("date_format"):
			text = formatdate(value, fmt.get("date_format"))
		if text and (fmt.get("prefix") or fmt.get("suffix")):
			text = f"{fmt.get('prefix') or ''}{text}{fmt.get('suffix') or ''}"
		return text, is_html


TEXT_TYPES = {"Small Text", "Text", "Long Text", "Data", "Read Only", "Code"}
_HTML_HINT = ("<br", "<p", "<div", "<b>", "<strong", "<ul", "<ol", "<span", "<table", "<i>", "<em")


def _looks_html(value):
	low = value.lower()
	return any(h in low for h in _HTML_HINT)


def _has_field(rec, key):
	meta = getattr(rec, "meta", None)
	if meta is not None:
		return bool(meta.get_field(key)) or key in ("idx", "name")
	return isinstance(rec, dict) and key in rec


def _precision(df, ctx):
	try:
		if df and ctx is not None and hasattr(ctx, "precision"):
			return ctx.precision(df.fieldname)
	except Exception:
		pass
	return None
