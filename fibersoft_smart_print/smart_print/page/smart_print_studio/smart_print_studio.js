frappe.pages["smart-print-studio"].on_page_load = function (wrapper) { frappe.require(["smart_print_studio.bundle.js", "smart_print_studio.bundle.css"], () => new fsp.Studio(wrapper)); };
