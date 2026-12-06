"""Row sources for table sections: child tables plus a few computed (virtual) sources."""

import frappe
from frappe import _
from frappe.utils import add_months, flt, getdate, today

VIRTUAL_SOURCES = {
	"__account_statement": {
		"label": "Account Statement (party ledger)",
		"fields": [
			("posting_date", "Date", "Date"),
			("voucher_type", "Data", "Voucher Type"),
			("voucher_no", "Data", "Voucher No"),
			("remarks", "Small Text", "Remarks"),
			("debit", "Currency", "Debit"),
			("credit", "Currency", "Credit"),
			("balance", "Currency", "Balance"),
		],
	},
	"__gl_entries": {
		"label": "Accounting Entries of this document",
		"fields": [
			("account", "Data", "Account"),
			("party", "Data", "Party"),
			("cost_center", "Data", "Cost Center"),
			("debit", "Currency", "Debit"),
			("credit", "Currency", "Credit"),
			("remarks", "Small Text", "Remarks"),
		],
	},
}


class VirtualMeta:
	def __init__(self, fields):
		self._fields = {
			f: frappe._dict(fieldname=f, fieldtype=t, label=l) for f, t, l in fields
		}

	def get_field(self, fieldname):
		return self._fields.get(fieldname)

	def has_field(self, fieldname):
		return fieldname in self._fields


class VirtualRow(dict):
	"""A dict row that also carries `meta`, so the resolver can format its values."""

	def __init__(self, data, meta):
		super().__init__(data)
		self.meta = meta


def _rows(source, data):
	meta = VirtualMeta(VIRTUAL_SOURCES[source]["fields"])
	out = []
	for i, d in enumerate(data, start=1):
		row = VirtualRow(d, meta)
		row["idx"] = i
		out.append(row)
	return out


def get_rows(source, doc, resolver):
	"""Return a list of row objects (child Documents or VirtualRow) for a table source."""
	if not source or doc is None:
		return []
	if source == "__account_statement":
		return _rows(source, account_statement(doc, resolver))
	if source == "__gl_entries":
		return _rows(source, gl_entries(doc))
	df = doc.meta.get_field(source)
	if df and df.fieldtype in ("Table", "Table MultiSelect"):
		return list(doc.get(source) or [])
	return []


def account_statement(doc, resolver):
	party_type, party = resolver.party_ref()
	if not party or not frappe.db.exists("DocType", "GL Entry"):
		return []
	if not frappe.has_permission("GL Entry", "read"):
		return [{"remarks": _("You do not have permission to read the ledger")}]
	company = resolver.company_name()
	to_date = getdate(doc.get("to_date") or today())
	from_date = getdate(doc.get("from_date") or add_months(to_date, -12))
	cond = {"party_type": party_type, "party": party, "company": company}
	opening = frappe.db.sql(
		"""select coalesce(sum(debit) - sum(credit), 0) from `tabGL Entry`
		where party_type=%(party_type)s and party=%(party)s and company=%(company)s
		and is_cancelled=0 and posting_date < %(from_date)s""",
		dict(cond, from_date=from_date),
	)[0][0]
	entries = frappe.db.sql(
		"""select posting_date, voucher_type, voucher_no,
			sum(debit) as debit, sum(credit) as credit,
			max(remarks) as remarks
		from `tabGL Entry`
		where party_type=%(party_type)s and party=%(party)s and company=%(company)s
			and is_cancelled=0 and posting_date between %(from_date)s and %(to_date)s
		group by posting_date, voucher_type, voucher_no
		order by posting_date, min(creation)""",
		dict(cond, from_date=from_date, to_date=to_date),
		as_dict=True,
	)
	balance = flt(opening)
	rows = [{"posting_date": from_date, "voucher_type": _("Opening Balance"), "voucher_no": "", "remarks": "",
	         "debit": None, "credit": None, "balance": balance}]
	for e in entries:
		balance += flt(e.debit) - flt(e.credit)
		e["balance"] = balance
		e["remarks"] = (e.get("remarks") or "")[:200]
		rows.append(e)
	return rows


def gl_entries(doc):
	if not frappe.db.exists("DocType", "GL Entry") or not frappe.has_permission("GL Entry", "read"):
		return []
	return frappe.get_all(
		"GL Entry",
		filters={"voucher_type": doc.doctype, "voucher_no": doc.name, "is_cancelled": 0},
		fields=["account", "party", "cost_center", "debit", "credit", "remarks"],
		order_by="debit desc, creation asc",
		limit=500,
	)
