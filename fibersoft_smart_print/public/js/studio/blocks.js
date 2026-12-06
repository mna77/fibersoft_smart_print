// Ready-made blocks (groups of elements) inserted from the "Blocks" tab.
import { new_element, uid } from "./util";

const T = (x, y, w, hh, text, style = {}) => new_element("text", { text }, style, { x, y, w, h: hh });
const F = (x, y, w, hh, field, extra = {}, style = {}) =>
	new_element(
		"field",
		Object.assign({ field, label: "", show_label: false, label_position: "left", label_width: 26, label_color: "@muted", label_weight: "600", hide_if_empty: true, empty_text: "", format: {} }, extra),
		style,
		{ x, y, w, h: hh }
	);
const LINE = (x, y, w, color = "@border", thickness = 0.3) => new_element("line", { orientation: "h", thickness, color, line_style: "solid" }, {}, { x, y: y - 1, w, h: 2 });
const RECT = (x, y, w, hh, bg, radius = 0) => new_element("shape", { shape: "rect" }, { bg, radius }, { x, y, w, h: hh });

export const BLOCKS = [
	{
		key: "company_header",
		label: __("Company header"),
		hint: __("Logo, company name, address and document title"),
		build: (cw) => ({
			height: 26,
			elements: [
				new_element("logo", { source: "company", fit: "contain", position: "left", src: "" }, {}, { x: 0, y: 0, w: 40, h: 18 }),
				T(44, 0, 90, 7, "{company.company_name}", { font_size: 13, font_weight: "700", color: "@primary", font_family: "@heading" }),
				F(44, 7, 90, 12, "company.address", {}, { font_size: 7.5, color: "@muted" }),
				T(cw - 70, 0, 70, 10, "{__doctype}", { font_size: 18, font_weight: "700", color: "@primary", align: "right", transform: "uppercase" }),
				T(cw - 70, 10, 70, 6, "{name}", { font_size: 10, align: "right", font_weight: "600" }),
				RECT(0, 22, cw, 1, "@primary"),
			],
		}),
	},
	{
		key: "bill_to",
		label: __("Bill to / party"),
		hint: __("Customer or supplier name, address and tax ID"),
		build: (cw, ctx) => {
			const party = ctx.party_field || "customer_name";
			return {
				height: 30,
				elements: [
					T(0, 0, 90, 5, __("BILL TO"), { font_size: 7, font_weight: "700", color: "@accent", letter_spacing: 1 }),
					F(0, 5, 90, 6, party, { hide_if_empty: false }, { font_size: 11, font_weight: "700" }),
					F(0, 11.5, 90, 13, "address_display", {}, { font_size: 8 }),
					F(0, 25, 90, 5, "tax_id", { label: __("Tax ID"), show_label: true, label_width: 16 }, { font_size: 8 }),
				],
			};
		},
	},
	{
		key: "doc_details",
		label: __("Document details"),
		hint: __("Number, dates and reference fields as label / value rows"),
		build: (cw, ctx) => {
			const x = cw - 80;
			const rows = ctx.date_fields.slice(0, 3);
			const els = [RECT(x - 2, 0, 82, 6 + rows.length * 5.5 + 2, "#f8fafc", 1.5)];
			let y = 2;
			for (const [label, path] of [[__("Number"), "name"], ...rows]) {
				els.push(T(x, y, 34, 5.5, label, { font_size: 8, color: "@muted", font_weight: "600" }));
				els.push(F(x + 34, y, 46, 5.5, path, { hide_if_empty: false }, { font_size: 8.5, align: "right" }));
				y += 5.5;
			}
			return { height: y + 4, elements: els };
		},
	},
	{
		key: "totals",
		label: __("Totals box"),
		hint: __("Sub total, taxes and a highlighted grand total"),
		build: (cw) => {
			const x = cw - 75;
			const els = [];
			let y = 0;
			for (const [label, f] of [[__("Sub Total"), "total"], [__("Discount"), "discount_amount"], [__("Taxes & Charges"), "total_taxes_and_charges"]]) {
				const l = T(x, y, 35, 6, label, { font_size: 9, color: "@muted", valign: "middle" });
				l.visible_if = `doc.${f}`;
				els.push(l, F(x + 30, y, 45, 6, f, { format: { type: "auto", hide_zero: true } }, { font_size: 9.5, align: "right", valign: "middle" }));
				y += 6;
			}
			els.push(RECT(x, y + 0.5, 75, 8, "@primary", 1));
			els.push(T(x + 2, y + 0.5, 35, 8, __("Grand Total"), { font_size: 10, font_weight: "700", color: "#ffffff", valign: "middle" }));
			els.push(F(x + 28, y + 0.5, 45, 8, "grand_total", { hide_if_empty: false }, { font_size: 11, font_weight: "700", color: "#ffffff", align: "right", valign: "middle" }));
			return { height: y + 11, elements: els, collapse: true };
		},
	},
	{
		key: "amount_words",
		label: __("Amount in words"),
		hint: __("The document total written in words"),
		build: (cw) => ({
			height: 14,
			elements: [
				T(0, 0, cw * 0.55, 4.5, __("AMOUNT IN WORDS"), { font_size: 6.5, font_weight: "700", color: "@accent", letter_spacing: 1 }),
				new_element("amount_words", { field: "", currency_field: "", prefix: "" }, { italic: true, font_size: 9 }, { x: 0, y: 4.5, w: cw * 0.55, h: 9 }),
			],
		}),
	},
	{
		key: "bank",
		label: __("Bank details"),
		hint: __("The company's default bank account"),
		build: () => ({
			height: 24,
			elements: [
				T(0, 0, 90, 4.5, __("BANK DETAILS"), { font_size: 6.5, font_weight: "700", color: "@accent", letter_spacing: 1 }),
				F(0, 5, 90, 4.5, "bank.bank", { label: __("Bank"), show_label: true, label_width: 24 }, { font_size: 8 }),
				F(0, 9.5, 90, 4.5, "bank.account_name", { label: __("Account Title"), show_label: true, label_width: 24 }, { font_size: 8 }),
				F(0, 14, 90, 4.5, "bank.bank_account_no", { label: __("Account No"), show_label: true, label_width: 24 }, { font_size: 8 }),
				F(0, 18.5, 90, 4.5, "bank.iban", { label: __("IBAN"), show_label: true, label_width: 24 }, { font_size: 8 }),
			],
		}),
	},
	{
		key: "payment",
		label: __("Payment information"),
		hint: __("Due date, payment terms and balance due"),
		build: () => ({
			height: 20,
			elements: [
				T(0, 0, 90, 4.5, __("PAYMENT INFORMATION"), { font_size: 6.5, font_weight: "700", color: "@accent", letter_spacing: 1 }),
				F(0, 5, 90, 4.5, "due_date", { label: __("Due Date"), show_label: true, label_width: 28 }, { font_size: 8 }),
				F(0, 9.5, 90, 4.5, "payment_terms_template", { label: __("Payment Terms"), show_label: true, label_width: 28 }, { font_size: 8 }),
				F(0, 14, 90, 4.5, "outstanding_amount", { label: __("Balance Due"), show_label: true, label_width: 28 }, { font_size: 8, font_weight: "700" }),
			],
		}),
	},
	{
		key: "terms",
		label: __("Terms & conditions"),
		hint: __("Prints the document's terms field"),
		build: (cw) => ({
			height: 28,
			elements: [
				T(0, 0, cw, 4.5, __("TERMS & CONDITIONS"), { font_size: 6.5, font_weight: "700", color: "@accent", letter_spacing: 1 }),
				new_element("rich_text", { field: "terms", text: "" }, { font_size: 7.5, color: "@muted" }, { x: 0, y: 5, w: cw, h: 22 }),
			],
		}),
	},
	{
		key: "signatures",
		label: __("Signatures"),
		hint: __("Two signature lines"),
		build: (cw) => ({
			height: 22,
			elements: [
				new_element("signature", { label: __("Prepared By"), sub_label: "", show_line: true, image_height: 60, src: "", fit: "contain", position: "center" }, { align: "center", font_size: 8 }, { x: 0, y: 0, w: 60, h: 20 }),
				new_element("signature", { label: __("Authorised Signatory"), sub_label: "", show_line: true, image_height: 60, src: "", fit: "contain", position: "center" }, { align: "center", font_size: 8 }, { x: cw - 60, y: 0, w: 60, h: 20 }),
			],
		}),
	},
	{
		key: "footer",
		label: __("Footer line"),
		hint: __("Contact line and page numbers (best placed in the footer)"),
		build: (cw) => ({
			height: 9,
			elements: [
				LINE(0, 1, cw),
				T(0, 2.5, cw * 0.65, 5, "{company.company_name} · {company.phone_no} · {company.email} · {company.website}", { font_size: 7, color: "@muted" }),
				new_element("page_number", { format: "Page {page} of {total}" }, { font_size: 7, color: "@muted", align: "right" }, { x: cw - 45, y: 2.5, w: 45, h: 5 }),
			],
		}),
	},
	{
		key: "qr_verify",
		label: __("QR verification"),
		hint: __("QR code with document number and total"),
		build: () => ({
			height: 24,
			elements: [
				new_element("qrcode", { value: "{__doctype} {name} {grand_total|number}", show_text: false, color: "#000000" }, {}, { x: 0, y: 0, w: 22, h: 22 }),
				T(25, 6, 60, 10, __("Scan to verify this document"), { font_size: 7.5, color: "@muted", valign: "middle" }),
			],
		}),
	},
];

export function place_block(block_key, cw, ctx) {
	const b = BLOCKS.find((x) => x.key === block_key);
	if (!b) return null;
	const out = b.build(cw, ctx);
	const g = out.elements.length > 1 ? uid("g") : null;
	out.elements.forEach((e, i) => {
		e.z = i + 1;
		e.group = null;
	});
	out.group = g;
	return out;
}
