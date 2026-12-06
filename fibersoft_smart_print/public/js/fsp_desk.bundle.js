// Fibersoft Smart Print Studio - desk integration (loaded on every desk page, kept tiny).
// 1. Adds "Design in Smart Print Studio" to the form menu for designers.
// 2. Applies Smart Print Rules (document / user / company specific templates) to the Print button.

(function () {
	const DESIGNER_ROLES = ["System Manager", "Smart Print Designer"];
	const SKIP = new Set([
		"Smart Print Template", "Smart Print Asset", "Smart Print Theme", "Smart Print Settings",
		"Smart Print Log", "Smart Print Rule", "Smart Print Template Version",
	]);
	const original_default = {};
	const rule_cache = {};

	function is_designer() {
		return (frappe.user_roles || []).some((r) => DESIGNER_ROLES.includes(r));
	}

	function apply_rule(frm) {
		const dt = frm.doctype;
		if (!(dt in original_default)) original_default[dt] = frm.meta.default_print_format || "";
		const key = [dt, frm.doc.name, frm.doc.company || ""].join("::");
		const set = (pf) => {
			frm.meta.default_print_format = pf || original_default[dt];
		};
		if (key in rule_cache) return set(rule_cache[key]);
		frappe
			.xcall("fibersoft_smart_print.api.studio.get_print_rule", {
				doctype: dt,
				name: frm.doc.name,
				company: frm.doc.company || null,
			})
			.then((pf) => {
				rule_cache[key] = pf || null;
				set(pf);
			})
			.catch(() => {});
	}

	$(document).on("form-refresh", function (e, frm) {
		if (!frm || !frm.doc || frm.is_new() || SKIP.has(frm.doctype) || frm.meta.istable || frm.meta.issingle) return;
		if (!frappe.boot || !frappe.boot.user) return;
		apply_rule(frm);
		if (is_designer() && frm.page && frm.page.add_menu_item && !frm.__fsp_menu) {
			frm.__fsp_menu = true;
			frm.page.add_menu_item(__("Design in Smart Print Studio"), () => {
				frappe.route_options = { doctype: frm.doctype, docname: frm.doc.name };
				frappe.set_route("smart-print-studio");
			});
		}
	});
})();
