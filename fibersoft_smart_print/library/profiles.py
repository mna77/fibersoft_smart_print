"""What each document type shows: party block, key facts, item table, totals and signatures.

Fields that do not exist on a site (different version, app not installed) are dropped
automatically when a design is built, so profiles can list generous options.
"""

C = lambda label, field, width, align="left", **kw: dict(label=label, field=field, width=width, align=align, **kw)  # noqa: E731
SERIAL = dict(label="#", type="serial", width=5, align="center")
ITEM_TPL = dict(label="Item", type="template", template="{item_code}\n{item_name}", width=36)

SALES_ITEMS = [
	SERIAL,
	ITEM_TPL,
	C("Qty", "qty", 9, "right", format={"type": "number"}),
	C("UOM", "uom", 8, "center"),
	C("Rate", "rate", 13, "right"),
	C("Disc %", "discount_percentage", 8, "right", hide_if_empty=True),
	C("Amount", "amount", 15, "right", total="sum"),
]

PURCHASE_ITEMS = SALES_ITEMS

TOTALS_SALES = [
	("Sub Total", "total"),
	("Discount", "discount_amount"),
	("Taxes & Charges", "total_taxes_and_charges"),
	("Grand Total", "grand_total"),
	("Rounded Total", "rounded_total"),
	("Paid", "paid_amount"),
	("Balance Due", "outstanding_amount"),
]
TOTALS_ORDER = [("Sub Total", "total"), ("Discount", "discount_amount"),
                ("Taxes & Charges", "total_taxes_and_charges"), ("Grand Total", "grand_total")]

PROFILES = {
	"Sales Invoice": dict(
		title="Invoice", party_label="Bill To", party="customer_name", party_extra=["address_display", "tax_id"],
		facts=[("Invoice No", "name"), ("Date", "posting_date"), ("Due Date", "due_date"), ("Customer PO", "po_no"),
		       ("Status", "__status")],
		table="items", columns=SALES_ITEMS, totals=TOTALS_SALES, grand="grand_total", words=True,
		taxes=True, terms="terms", bank=True, signatures=["Prepared By", "Authorised Signatory"], qr=True,
	),
	"Purchase Invoice": dict(
		title="Purchase Invoice", party_label="Supplier", party="supplier_name", party_extra=["address_display", "tax_id"],
		facts=[("Number", "name"), ("Posting Date", "posting_date"), ("Supplier Invoice", "bill_no"),
		       ("Invoice Date", "bill_date"), ("Due Date", "due_date")],
		table="items", columns=PURCHASE_ITEMS, totals=TOTALS_SALES, grand="grand_total", words=True,
		taxes=True, terms="terms", signatures=["Checked By", "Approved By"],
	),
	"Quotation": dict(
		title="Quotation", party_label="Prepared For", party="customer_name", party_extra=["address_display"],
		facts=[("Quotation No", "name"), ("Date", "transaction_date"), ("Valid Till", "valid_till")],
		table="items", columns=SALES_ITEMS, totals=TOTALS_ORDER, grand="grand_total", words=True,
		taxes=True, terms="terms", signatures=["Authorised Signatory"],
	),
	"Sales Order": dict(
		title="Sales Order", party_label="Customer", party="customer_name", party_extra=["address_display"],
		facts=[("Order No", "name"), ("Order Date", "transaction_date"), ("Delivery Date", "delivery_date"),
		       ("Customer PO", "po_no")],
		table="items", columns=SALES_ITEMS, totals=TOTALS_ORDER, grand="grand_total", words=True,
		taxes=True, terms="terms", signatures=["Prepared By", "Authorised Signatory"],
	),
	"Purchase Order": dict(
		title="Purchase Order", party_label="Supplier", party="supplier_name", party_extra=["address_display"],
		facts=[("PO Number", "name"), ("PO Date", "transaction_date"), ("Required By", "schedule_date")],
		table="items",
		columns=[SERIAL, ITEM_TPL, C("Required By", "schedule_date", 12, "center"),
		         C("Qty", "qty", 9, "right", format={"type": "number"}), C("UOM", "uom", 8, "center"),
		         C("Rate", "rate", 12, "right"), C("Amount", "amount", 15, "right", total="sum")],
		totals=TOTALS_ORDER, grand="grand_total", words=True, taxes=True, terms="terms",
		signatures=["Prepared By", "Approved By"],
	),
	"Delivery Note": dict(
		title="Delivery Note", party_label="Deliver To", party="customer_name",
		party_extra=["shipping_address", "address_display"],
		facts=[("Delivery No", "name"), ("Date", "posting_date"), ("Customer PO", "po_no"), ("Vehicle", "vehicle_no"),
		       ("Driver", "driver_name")],
		table="items",
		columns=[SERIAL, dict(ITEM_TPL, width=44), C("Batch", "batch_no", 12, hide_if_empty=True),
		         C("Qty", "qty", 10, "right", format={"type": "number"}, total="sum"), C("UOM", "uom", 8, "center"),
		         C("Warehouse", "warehouse", 18)],
		totals=[("Total Quantity", "total_qty")], grand=None, words=False, terms="terms",
		signatures=["Dispatched By", "Received By (Name & Stamp)"], barcode=True,
	),
	"Purchase Receipt": dict(
		title="Goods Received Note", party_label="Supplier", party="supplier_name", party_extra=["address_display"],
		facts=[("GRN No", "name"), ("Date", "posting_date"), ("Supplier DN", "supplier_delivery_note")],
		table="items",
		columns=[SERIAL, dict(ITEM_TPL, width=36), C("Received", "received_qty", 10, "right", format={"type": "number"}),
		         C("Accepted", "qty", 10, "right", format={"type": "number"}, total="sum"),
		         C("Rejected", "rejected_qty", 10, "right", format={"type": "number"}, hide_if_empty=True),
		         C("UOM", "uom", 8, "center"), C("Warehouse", "warehouse", 18)],
		totals=[("Total Quantity", "total_qty"), ("Grand Total", "grand_total")], grand=None, words=False,
		signatures=["Received By", "Store Incharge", "Quality Check"], barcode=True,
	),
	"Payment Entry": dict(
		title="Payment Voucher", party_label="Party", party="party_name", party_extra=[],
		facts=[("Voucher No", "name"), ("Date", "posting_date"), ("Payment Type", "payment_type"),
		       ("Mode", "mode_of_payment"), ("Reference No", "reference_no"), ("Reference Date", "reference_date")],
		table="references",
		columns=[SERIAL, C("Document Type", "reference_doctype", 22), C("Document", "reference_name", 25),
		         C("Total", "total_amount", 16, "right"), C("Outstanding", "outstanding_amount", 16, "right"),
		         C("Allocated", "allocated_amount", 16, "right", total="sum")],
		totals=[("Paid Amount", "paid_amount"), ("Received Amount", "received_amount")], grand="paid_amount",
		words=True, signatures=["Prepared By", "Received By"],
	),
	"Journal Entry": dict(
		title="Journal Voucher", party_label=None, party=None, party_extra=[],
		facts=[("Voucher No", "name"), ("Date", "posting_date"), ("Type", "voucher_type"), ("Cheque No", "cheque_no"),
		       ("Cheque Date", "cheque_date")],
		table="accounts",
		columns=[SERIAL, C("Account", "account", 38), C("Party", "party", 22),
		         C("Debit", "debit_in_account_currency", 17, "right", total="sum"),
		         C("Credit", "credit_in_account_currency", 17, "right", total="sum")],
		totals=[], grand=None, words=False, remarks="user_remark",
		signatures=["Prepared By", "Checked By", "Approved By"],
	),
	"Stock Entry": dict(
		title="Stock Entry", party_label=None, party=None, party_extra=[],
		facts=[("Entry No", "name"), ("Date", "posting_date"), ("Type", "stock_entry_type"), ("Purpose", "purpose")],
		table="items",
		columns=[SERIAL, dict(ITEM_TPL, width=34), C("From", "s_warehouse", 17), C("To", "t_warehouse", 17),
		         C("Qty", "qty", 10, "right", format={"type": "number"}, total="sum"), C("UOM", "uom", 8, "center"),
		         C("Value", "amount", 12, "right", hide_if_empty=True)],
		totals=[("Total Value", "total_amount")], grand=None, words=False, remarks="remarks",
		signatures=["Issued By", "Received By", "Approved By"], barcode=True,
	),
	"Material Request": dict(
		title="Material Request", party_label=None, party=None, party_extra=[],
		facts=[("Request No", "name"), ("Date", "transaction_date"), ("Type", "material_request_type"),
		       ("Required By", "schedule_date")],
		table="items",
		columns=[SERIAL, dict(ITEM_TPL, width=42), C("Qty", "qty", 10, "right", format={"type": "number"}, total="sum"),
		         C("UOM", "uom", 8, "center"), C("Warehouse", "warehouse", 20), C("Required By", "schedule_date", 13, "center")],
		totals=[], grand=None, words=False, signatures=["Requested By", "Approved By"],
	),
	"Pick List": dict(
		title="Pick List", party_label="Customer", party="customer_name", party_extra=[],
		facts=[("Pick List No", "name"), ("Purpose", "purpose"), ("Date", "creation")],
		table="locations",
		columns=[SERIAL, dict(ITEM_TPL, width=38), C("Warehouse", "warehouse", 20), C("Batch", "batch_no", 12, hide_if_empty=True),
		         C("Qty", "qty", 10, "right", format={"type": "number"}, total="sum"), C("Picked", "picked_qty", 10, "right"),
		         dict(label="Check", type="template", template="☐", width=7, align="center")],
		totals=[], grand=None, words=False, signatures=["Picked By", "Checked By"], barcode=True,
	),
	"Work Order": dict(
		title="Work Order", party_label=None, party=None, party_extra=[],
		facts=[("Work Order", "name"), ("Item", "production_item"), ("Item Name", "item_name"), ("Quantity", "qty"),
		       ("BOM", "bom_no"), ("Start", "planned_start_date"), ("Target Warehouse", "fg_warehouse")],
		table="required_items",
		columns=[SERIAL, dict(ITEM_TPL, width=40), C("Source Warehouse", "source_warehouse", 20),
		         C("Required", "required_qty", 12, "right", format={"type": "number"}),
		         C("Transferred", "transferred_qty", 12, "right", format={"type": "number"}),
		         C("Consumed", "consumed_qty", 11, "right", format={"type": "number"})],
		totals=[], grand=None, words=False, signatures=["Production Planner", "Production Manager"], barcode=True,
	),
	"Job Card": dict(
		title="Job Card", party_label=None, party=None, party_extra=[],
		facts=[("Job Card", "name"), ("Work Order", "work_order"), ("Operation", "operation"),
		       ("Workstation", "workstation"), ("For Quantity", "for_quantity"), ("Completed", "total_completed_qty")],
		table="time_logs",
		columns=[SERIAL, C("Employee", "employee", 22), C("From", "from_time", 20), C("To", "to_time", 20),
		         C("Minutes", "time_in_mins", 12, "right", total="sum"),
		         C("Completed Qty", "completed_qty", 14, "right", total="sum")],
		totals=[], grand=None, words=False, signatures=["Operator", "Supervisor"], barcode=True,
	),
	"Customer": dict(
		title="Statement of Account", party_label="Customer", party="customer_name", party_extra=["primary_address", "tax_id"],
		facts=[("Customer ID", "name"), ("Printed On", "__printed_on")],
		table="__account_statement",
		columns=[C("Date", "posting_date", 12), dict(label="Particulars", type="template", template="{voucher_type}\n{voucher_no}", width=30),
		         C("Debit", "debit", 19, "right", format={"type": "currency", "hide_zero": True}, total="sum"),
		         C("Credit", "credit", 19, "right", format={"type": "currency", "hide_zero": True}, total="sum"),
		         C("Balance", "balance", 20, "right", format={"type": "currency"}, bold=True)],
		totals=[], grand=None, words=False, signatures=[], statement=True,
	),
	"Supplier": dict(
		title="Supplier Statement", party_label="Supplier", party="supplier_name", party_extra=["primary_address", "tax_id"],
		facts=[("Supplier ID", "name"), ("Printed On", "__printed_on")],
		table="__account_statement",
		columns=[C("Date", "posting_date", 12), dict(label="Particulars", type="template", template="{voucher_type}\n{voucher_no}", width=30),
		         C("Debit", "debit", 19, "right", format={"type": "currency", "hide_zero": True}, total="sum"),
		         C("Credit", "credit", 19, "right", format={"type": "currency", "hide_zero": True}, total="sum"),
		         C("Balance", "balance", 20, "right", format={"type": "currency"}, bold=True)],
		totals=[], grand=None, words=False, signatures=[], statement=True,
	),
	"Salary Slip": dict(
		title="Salary Slip", party_label="Employee", party="employee_name", party_extra=["designation", "department"],
		facts=[("Slip No", "name"), ("Employee ID", "employee"), ("Period From", "start_date"), ("Period To", "end_date"),
		       ("Working Days", "total_working_days"), ("Payment Days", "payment_days")],
		table="earnings",
		columns=[C("Earnings", "salary_component", 70), C("Amount", "amount", 30, "right", total="sum")],
		table2=("deductions", [C("Deductions", "salary_component", 70), C("Amount", "amount", 30, "right", total="sum")]),
		totals=[("Gross Pay", "gross_pay"), ("Total Deduction", "total_deduction"), ("Net Pay", "net_pay")],
		grand="net_pay", words=True, words_field="total_in_words", signatures=["Employee Signature", "Authorised Signatory"],
	),
	"Employee": dict(
		title="Employee Profile", party_label="Employee", party="employee_name", party_extra=["current_address"],
		facts=[("Employee ID", "name"), ("Designation", "designation"), ("Department", "department"),
		       ("Date of Joining", "date_of_joining"), ("Date of Birth", "date_of_birth"), ("Gender", "gender"),
		       ("Mobile", "cell_number"), ("Email", "company_email"), ("Status", "status")],
		table=None, columns=[], totals=[], grand=None, words=False, signatures=["HR Manager"], photo="image",
	),
}

# Extra library entries that reuse a document type with a different layout
VARIANTS = {
	"payment_receipt": dict(doctype="Payment Entry", title="Payment Receipt", receipt=True),
	"general_ledger": dict(doctype=None, title="Accounting Ledger", ledger=True),
}

LEDGER_DOCTYPES = ("Journal Entry", "Sales Invoice", "Purchase Invoice", "Payment Entry")
