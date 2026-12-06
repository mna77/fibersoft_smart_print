// Copyright (c) 2026, Fibersoft and contributors
frappe.ui.form.on("Smart Print Template", {
	refresh(frm) {
		if (frm.is_new()) {
			frm.set_intro(__("Tip: create templates visually in Smart Print Studio."), "blue");
			frm.add_custom_button(__("Open Smart Print Studio"), () => frappe.set_route("smart-print-studio"));
			return;
		}
		frm.add_custom_button(__("Open in Studio"), () => {
			frappe.route_options = { template: frm.doc.name };
			frappe.set_route("smart-print-studio");
		}).addClass("btn-primary");
		if (frm.doc.print_format) {
			frm.add_custom_button(__("Print Format"), () => frappe.set_route("Form", "Print Format", frm.doc.print_format), __("View"));
		}
		frm.add_custom_button(__("Versions"), () => frappe.set_route("List", "Smart Print Template Version", { template: frm.doc.name }), __("View"));
		frm.add_custom_button(__("Print Log"), () => frappe.set_route("List", "Smart Print Log", { template: frm.doc.name }), __("View"));
		frm.add_custom_button(__("Export"), () => {
			window.location.href = `/api/method/fibersoft_smart_print.api.studio.export_template?name=${encodeURIComponent(frm.doc.name)}`;
		}, __("Actions"));
		frm.add_custom_button(__("Duplicate"), async () => {
			const name = await frappe.xcall("fibersoft_smart_print.api.studio.duplicate_template", { name: frm.doc.name });
			frappe.set_route("Form", "Smart Print Template", name);
		}, __("Actions"));
	},
});
