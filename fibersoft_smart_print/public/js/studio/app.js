// Fibersoft Smart Print Studio - main controller (home gallery + editor).
import { place_block } from "./blocks";
import { Canvas } from "./canvas";
import { ELEMENT_TILES, render_left, render_properties, thumbnail } from "./panels";
import { Store } from "./state";
import {
	THEME_DEFAULTS, clamp, clone, content_width, debounce, download_blob, esc, h, new_column, new_element, new_section,
	page_dims, post_blob, resolve_color, round, uid,
} from "./util";

const API = "fibersoft_smart_print.api.studio.";
const call = (m, args) => frappe.xcall(API + m, args);

const ELEMENT_DEFAULTS = {
	text: { props: { text: "" } },
	field: { props: { field: "", label: "", show_label: false, label_position: "left", label_width: 28, label_color: "@muted", label_weight: "600", format: { type: "auto", decimals: null, date_format: "", currency_field: "", hide_zero: false, prefix: "", suffix: "" }, hide_if_empty: false, empty_text: "" }, w: 70, h: 5.5 },
	image: { props: { src: "", field: "", fit: "contain", position: "center" }, w: 40, h: 25 },
	logo: { props: { source: "company", src: "", fit: "contain", position: "left" }, w: 40, h: 18 },
	shape: { props: { shape: "rect" }, w: 40, h: 20 },
	line: { props: { orientation: "h", thickness: 0.3, line_style: "solid", color: "@border" }, w: 80, h: 2 },
	qrcode: { props: { value: "{name}", show_text: false, color: "#000000" }, w: 22, h: 22 },
	barcode: { props: { value: "{name}", show_text: true, color: "#000000" }, w: 55, h: 14 },
	page_number: { props: { format: "Page {page} of {total}" }, w: 40, h: 5 },
	signature: { props: { src: "", label: "Authorised Signatory", sub_label: "", show_line: true, image_height: 60, fit: "contain", position: "center" }, w: 60, h: 20 },
	stamp: { props: { src: "", fit: "contain", position: "center" }, w: 30, h: 30 },
	amount_words: { props: { field: "", currency_field: "", prefix: "" }, w: 110, h: 9 },
	icon: { props: { icon: "phone", color: "@primary" }, w: 5, h: 5 },
	expression: { props: { expr: "", format: { type: "auto" }, prefix: "", hide_if_empty: false }, w: 50, h: 6 },
	rich_text: { props: { field: "", text: "" }, w: 120, h: 25 },
	date_time: { props: { what: "date", date_format: "", prefix: "" }, w: 40, h: 5 },
};

export class Studio {
	constructor(wrapper) {
		this.wrapper = wrapper;
		this.page = frappe.ui.make_app_page({ parent: wrapper, title: __("Smart Print Studio"), single_column: true });
		this.root = h("div", { class: "fsp-root-app" });
		$(this.page.body).empty().append(this.root);
		$(wrapper).find(".page-head").addClass("fsp-hide-head");
		$(wrapper).addClass("fsp-page-wrapper");
		this.clipboard = null;
		this.parts = null;
		this.link_cache = {};
		this.left_tab = "elements";
		this._keydown = (e) => this.on_key(e);
		document.addEventListener("keydown", this._keydown);
		window.addEventListener("beforeunload", (e) => {
			if (this.store && this.store.dirty && this.mode === "editor") {
				e.preventDefault();
				e.returnValue = "";
			}
		});
		$(wrapper).on("show", () => this.on_show());
		this.init();
	}

	async init() {
		this.root.innerHTML = `<div class="fsp-loading">${__("Loading Smart Print Studio…")}</div>`;
		try {
			this.boot = await call("get_boot");
		} catch (e) {
			this.root.innerHTML = `<div class="fsp-loading">${__("You do not have access to Smart Print Studio. Ask a System Manager for the Smart Print Designer role.")}</div>`;
			return;
		}
		this.company_logo = this.boot.company_logo || "";
		this.load_fonts();
		this.on_show();
	}

	on_show() {
		if (!this.boot) return;
		const ro = frappe.route_options || {};
		frappe.route_options = null;
		const q = new URLSearchParams(window.location.search);
		const template = ro.template || q.get("template");
		if (template) return this.open_template(template, ro.docname);
		if (ro.doctype) {
			this.home_filters = { doc_type: ro.doctype };
			this.preset_sample = { doctype: ro.doctype, name: ro.docname };
			return this.show_home();
		}
		if (this.mode !== "editor") this.show_home();
	}

	load_fonts() {
		const css = (this.boot.fonts || []).map((f) => `@font-face{font-family:'${f.family}';src:url('${encodeURI(f.src)}');}`).join("\n");
		if (css) document.head.appendChild(h("style", { html: css, "data-fsp-fonts": 1 }));
	}

	// ================================================================== theme / labels

	theme_for(design, theme_name) {
		const name = theme_name || (this.store && design === this.store.design ? this.store.meta.theme : null) || this.boot.default_theme;
		const rec = (this.boot.themes || []).find((t) => t.name === name);
		const t = { ...THEME_DEFAULTS };
		if (rec) {
			const map = { primary: "primary_color", accent: "accent_color", text: "text_color", muted: "muted_color", border: "border_color", header_bg: "table_header_bg", header_color: "table_header_color", zebra: "zebra_color", body: "font_family", heading: "heading_font_family", font_size: "base_font_size" };
			for (const [k, f] of Object.entries(map)) if (rec[f]) t[k] = rec[f];
		}
		return Object.assign(t, design.theme || {});
	}

	theme() {
		return this.theme_for(this.store.design, this.store.meta.theme);
	}

	color(v) {
		return resolve_color(v, this.theme());
	}

	label_of(path, table) {
		if (!path) return "";
		const f = this.fields;
		let p = path;
		if (p.startsWith("row.")) p = p.slice(4);
		if (f) {
			if (p.startsWith("doc.")) return this.label_of(p.slice(4));
			if (table) {
				const t = f.tables.find((x) => x.fieldname === table);
				const x = t && t.fields.find((y) => y.path === p);
				if (x) return x.label;
			}
			for (const list of [f.fields, f.company, f.bank, f.special]) {
				const x = list.find((y) => y.path === p);
				if (x) return x.label;
			}
			const [head, ...rest] = p.split(".");
			if (rest.length && this.link_cache[head]) {
				const x = this.link_cache[head].find((y) => y.path === rest.join("."));
				const l = f.links.find((y) => y.fieldname === head);
				if (x) return `${l ? l.label : head}: ${x.label}`;
			}
		}
		return p.replace(/^__/, "").replace(/[._]/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
	}

	async load_link_fields(fieldname, doctype) {
		if (!this.link_cache[fieldname]) this.link_cache[fieldname] = await call("get_link_fields", { doctype });
		return this.link_cache[fieldname];
	}

	// ================================================================== home / gallery

	show_home() {
		this.mode = "home";
		this.destroy_editor();
		frappe.utils.set_title(__("Smart Print Studio"));
		const f = (this.home_filters = this.home_filters || {});
		const root = this.root;
		root.innerHTML = "";
		const home = h("div", { class: "fsp-home" });
		root.appendChild(home);
		home.appendChild(
			h(
				"div",
				{ class: "fsp-home-hero" },
				h("div", null, h("h2", null, __("Smart Print Studio")), h("p", null, __("Design beautiful print formats visually: pick a template, drag in fields, preview with real data and print."))),
				h(
					"div",
					{ class: "fsp-home-actions" },
					h("button", { class: "btn btn-primary", onclick: () => this.new_blank_dialog() }, "+ " + __("New blank design")),
					h("button", { class: "btn btn-default", onclick: () => this.import_dialog() }, __("Import")),
					h("button", { class: "btn btn-default", onclick: () => this.convert_dialog() }, __("Convert a Print Format"))
				)
			)
		);
		const filters = h("div", { class: "fsp-home-filters" });
		home.appendChild(filters);
		const dt_field = frappe.ui.form.make_control({
			parent: filters,
			df: { fieldtype: "Link", options: "DocType", label: __("Document Type"), placeholder: __("All document types"), get_query: () => ({ filters: { istable: 0, issingle: 0 } }), change: () => { const v = dt_field.get_value(); if (v !== (f.doc_type || "")) { f.doc_type = v; this.load_home_lists(); } } },
			render_input: true,
		});
		dt_field.set_value(f.doc_type || "");
		const search = h("input", { class: "form-control", placeholder: __("Search templates…") });
		search.value = f.txt || "";
		search.addEventListener("input", debounce(() => { f.txt = search.value; this.load_home_lists(true); }, 300));
		filters.appendChild(h("div", { class: "fsp-filter-search" }, search));
		const scope = h("select", { class: "form-control" }, h("option", { value: "" }, __("All templates")), h("option", { value: "mine" }, __("My templates")));
		scope.value = f.scope || "";
		scope.addEventListener("change", () => { f.scope = scope.value; this.load_home_lists(true); });
		filters.appendChild(h("div", { class: "fsp-filter-scope" }, scope));

		home.appendChild(h("h4", { class: "fsp-home-title" }, __("Your templates")));
		this.mine_grid = h("div", { class: "fsp-gallery" });
		home.appendChild(this.mine_grid);
		this.lib_title = h("h4", { class: "fsp-home-title" });
		home.appendChild(this.lib_title);
		this.lib_box = h("div", null);
		home.appendChild(this.lib_box);
		this.load_home_lists();
	}

	async load_home_lists(only_mine = false) {
		const f = this.home_filters;
		const rows = await call("list_templates", { doc_type: f.doc_type || null, txt: f.txt || null, scope: f.scope || null });
		this.mine_grid.innerHTML = "";
		if (!rows.length) this.mine_grid.appendChild(h("div", { class: "fsp-empty" }, __("No templates yet. Start from a ready-made template below.")));
		for (const r of rows) this.mine_grid.appendChild(this.template_card(r));
		if (only_mine) return;
		this.load_library(f.doc_type);
	}

	template_card(r) {
		const badges = [];
		if (r.is_default) badges.push(h("span", { class: "fsp-badge blue" }, __("Default")));
		if (r.visibility === "Private") badges.push(h("span", { class: "fsp-badge" }, __("Private")));
		if (r.disabled) badges.push(h("span", { class: "fsp-badge red" }, __("Disabled")));
		if (r.for_company) badges.push(h("span", { class: "fsp-badge" }, r.for_company));
		const actions = h(
			"div",
			{ class: "fsp-card-actions" },
			h("button", { class: "btn btn-xs btn-primary", onclick: (e) => { e.stopPropagation(); this.open_template(r.name); } }, __("Edit")),
			h("button", { class: "btn btn-xs btn-default", title: __("Duplicate"), onclick: async (e) => { e.stopPropagation(); await call("duplicate_template", { name: r.name }); frappe.show_alert({ message: __("Duplicated"), indicator: "green" }); this.load_home_lists(true); } }, "⧉"),
			h("a", { class: "btn btn-xs btn-default", title: __("Export"), href: `/api/method/${API}export_template?name=${encodeURIComponent(r.name)}`, onclick: (e) => e.stopPropagation() }, "⤓"),
			h("button", { class: "btn btn-xs btn-default", title: __("Delete"), onclick: (e) => { e.stopPropagation(); frappe.confirm(__("Delete template {0}? Its Print Format will be removed too.", [esc(r.name)]), async () => { await call("delete_template", { name: r.name }); this.load_home_lists(true); }); } }, "✕")
		);
		const card = h(
			"div",
			{ class: "fsp-card", onclick: () => this.open_template(r.name) },
			h("div", { class: "fsp-card-thumb" }, r.design && r.design.page ? thumbnail(this, r.design, 190) : ""),
			h("div", { class: "fsp-card-body" }, h("b", { title: r.name }, r.name), h("small", null, __(r.doc_type) + " · " + __(r.category || "")), h("div", { class: "fsp-badges" }, ...badges)),
			actions
		);
		return card;
	}

	async load_library(doc_type) {
		const box = this.lib_box;
		box.innerHTML = "";
		if (!doc_type) {
			this.lib_title.textContent = __("Start from a ready-made template");
			const idx = await call("get_library");
			const grid = h("div", { class: "fsp-doctype-grid" });
			for (const d of idx.doctypes) {
				grid.appendChild(h("div", { class: "fsp-doctype-card", onclick: () => { this.home_filters.doc_type = d.doc_type; this.show_home(); } }, h("b", null, __(d.doc_type)), h("small", null, __("{0} designs", [d.count]))));
			}
			grid.appendChild(h("div", { class: "fsp-doctype-card other", onclick: () => this.new_blank_dialog() }, h("b", null, __("Any other document type")), h("small", null, __("Pick the type above to get generated designs"))));
			box.appendChild(h("p", { class: "text-muted" }, __("Choose a document type to see its designs. Every design can be customised and saved as your own template.")));
			box.appendChild(grid);
			return;
		}
		this.lib_title.textContent = __("Ready-made templates for {0}", [__(doc_type)]);
		box.appendChild(h("div", { class: "fsp-empty" }, __("Loading designs…")));
		const rows = await call("get_library", { doc_type });
		box.innerHTML = "";
		const cats = [...new Set(rows.map((r) => r.category))];
		const chips = h("div", { class: "fsp-chips" });
		const grid = h("div", { class: "fsp-gallery" });
		let active = "";
		const draw = () => {
			grid.innerHTML = "";
			for (const r of rows.filter((x) => !active || x.category === active)) {
				grid.appendChild(
					h(
						"div",
						{ class: "fsp-card lib", onclick: () => this.use_library_dialog(r, doc_type) },
						h("div", { class: "fsp-card-thumb" }, thumbnail(this, r.design, 190)),
						h("div", { class: "fsp-card-body" }, h("b", null, r.title), h("small", null, __(r.category))),
						h("div", { class: "fsp-card-actions" }, h("button", { class: "btn btn-xs btn-primary" }, __("Use this template")))
					)
				);
			}
		};
		for (const c of ["", ...cats]) {
			const chip = h("button", { class: "fsp-chip" + (c === active ? " active" : ""), onclick: () => { active = c; chips.querySelectorAll(".fsp-chip").forEach((n) => n.classList.toggle("active", n === chip)); draw(); } }, c ? __(c) : __("All styles"));
			chips.appendChild(chip);
		}
		box.appendChild(chips);
		box.appendChild(grid);
		draw();
	}

	use_library_dialog(r, doc_type) {
		const d = new frappe.ui.Dialog({
			title: __("Create template"),
			fields: [
				{ fieldname: "template_name", fieldtype: "Data", label: __("Template name"), reqd: 1, default: r.title },
				{ fieldname: "company", fieldtype: "Link", options: "Company", label: __("Company (optional)") },
			],
			primary_action_label: __("Create & edit"),
			primary_action: async (v) => {
				d.hide();
				const name = await call("create_from_library", { key: r.key, doc_type, template_name: v.template_name, company: v.company });
				this.open_template(name, this.preset_sample && this.preset_sample.doctype === doc_type ? this.preset_sample.name : null);
			},
		});
		d.show();
	}

	new_blank_dialog() {
		const d = new frappe.ui.Dialog({
			title: __("New design"),
			fields: [
				{ fieldname: "doc_type", fieldtype: "Link", options: "DocType", label: __("Document type"), reqd: 1, default: (this.home_filters || {}).doc_type, get_query: () => ({ filters: { istable: 0, issingle: 0 } }) },
				{ fieldname: "template_name", fieldtype: "Data", label: __("Template name"), reqd: 1 },
				{ fieldname: "start", fieldtype: "Select", label: __("Start with"), options: [__("Generated layout for this document type"), __("Blank page")].join("\n"), default: __("Generated layout for this document type") },
			],
			primary_action_label: __("Create"),
			primary_action: async (v) => {
				d.hide();
				let name;
				if (v.start === __("Blank page")) {
					const design = this.blank_design(v.doc_type);
					const res = await call("save_template", { data: { template_name: v.template_name, doc_type: v.doc_type, category: "Custom" }, design, note: __("Created") });
					name = res.doc.name;
				} else {
					name = await call("create_from_library", { key: "modern:", doc_type: v.doc_type, template_name: v.template_name });
				}
				this.open_template(name);
			},
		});
		d.show();
	}

	blank_design(doc_type) {
		return {
			schema: 1, doc_type,
			page: { size: this.boot.default_paper_size || "A4", orientation: "Portrait", width: 210, height: 297, margin: { top: 10, right: 10, bottom: 10, left: 10 } },
			direction: "ltr", theme: {}, fonts: [],
			header: { enabled: true, height: 25, elements: [], first_page: { enabled: false, height: 30, elements: [] } },
			footer: { enabled: true, height: 10, elements: [], first_page: { enabled: false, height: 10, elements: [] } },
			sections: [new_section("free", { name: __("Body"), height: 60 })],
			watermark: { enabled: false, text: "", condition: "", opacity: 0.08, angle: -35, font_size: 90, color: "#000000" },
			background: { enabled: false, src: "", opacity: 1, fit: "cover" },
		};
	}

	import_dialog() {
		new frappe.ui.FileUploader({
			restrictions: { allowed_file_types: [".json"] },
			allow_multiple: false,
			as_dataurl: true,
			on_success: async (file) => {
				try {
					const content = atob(file.dataurl.split(",")[1]);
					const name = await call("import_template", { content: decodeURIComponent(escape(content)) });
					frappe.show_alert({ message: __("Imported {0}", [name]), indicator: "green" });
					this.open_template(name);
				} catch (e) {
					/* server shows message */
				}
			},
		});
	}

	convert_dialog() {
		const d = new frappe.ui.Dialog({
			title: __("Convert a Print Format"),
			fields: [
				{ fieldname: "print_format", fieldtype: "Link", options: "Print Format", label: __("Print Format"), reqd: 1, get_query: () => ({ filters: { print_format_builder: 1 } }) },
				{ fieldname: "info", fieldtype: "HTML", options: `<p class="text-muted small">${__("Works for formats made with the drag-and-drop Print Format Builder. HTML formats keep working unchanged.")}</p>` },
			],
			primary_action_label: __("Convert"),
			primary_action: async (v) => {
				d.hide();
				const name = await call("convert_print_format", { print_format: v.print_format });
				this.open_template(name);
			},
		});
		d.show();
	}

	// ================================================================== editor

	async open_template(name, sample_name) {
		const res = await call("load_template", { name });
		this.open_editor(res.doc, res.design, res.can_write, sample_name);
	}

	destroy_editor() {
		if (this.canvas) this.canvas.destroy();
		this.canvas = null;
		this.store = null;
		this.parts = null;
	}

	async open_editor(meta, design, can_write = true, sample_name = null) {
		this.destroy_editor();
		this.mode = "editor";
		this.can_write = can_write;
		this.store = new Store(design, meta);
		this.fields = null;
		this.link_cache = {};
		this.sample = null;
		frappe.utils.set_title(meta.template_name + " · " + __("Smart Print Studio"));
		this.build_editor_dom();
		this.store.on((reason) => this.on_change(reason));
		this.canvas.render();
		this.refresh_panels();
		this.fit_zoom();
		// fields & sample document
		call("get_fields", { doctype: meta.doc_type }).then((f) => {
			this.fields = f;
			if (this.left_tab === "fields" || this.left_tab === "tables") this.refresh_left();
			this.refresh_properties();
			this.canvas.render();
		});
		const preset = sample_name || (this.preset_sample && this.preset_sample.doctype === meta.doc_type ? this.preset_sample.name : null);
		if (preset) this.set_sample(preset);
		else
			call("search_documents", { doctype: meta.doc_type }).then((rows) => {
				if (rows.length && !this.sample) this.set_sample(rows[0].name);
			});
		this.check_draft();
	}

	build_editor_dom() {
		const root = this.root;
		root.innerHTML = "";
		const top = h("div", { class: "fsp-topbar" });
		const meta = this.store.meta;
		this.name_input = h("input", { class: "fsp-name", value: meta.template_name, title: __("Template name") });
		this.name_input.addEventListener("change", () => { this.store.meta.template_name = this.name_input.value.trim(); this.store.dirty = true; this.update_toolbar(); });
		this.name_input.addEventListener("keydown", (e) => e.stopPropagation());
		const btn = (label, title, fn, cls = "btn-default") => h("button", { class: `btn btn-sm ${cls}`, title, onclick: fn, html: label });
		this.btn_undo = btn("↶", __("Undo (Ctrl+Z)"), () => this.store.undo());
		this.btn_redo = btn("↷", __("Redo (Ctrl+Y)"), () => this.store.redo());
		this.zoom_label = h("span", { class: "fsp-zoom-label" }, "100%");
		this.sample_btn = btn(__("Sample: none"), __("Preview the design with a real document"), () => this.pick_sample());
		this.save_btn = btn(__("Save"), __("Save (Ctrl+S)"), () => this.save(), "btn-primary");
		const more = h("div", { class: "dropdown fsp-more" });
		const more_btn = h("button", { class: "btn btn-sm btn-default dropdown-toggle", "data-toggle": "dropdown", html: "⋯" });
		const menu = h("ul", { class: "dropdown-menu dropdown-menu-right" });
		const mi = (label, fn) => h("li", null, h("a", { class: "dropdown-item", href: "#", onclick: (e) => { e.preventDefault(); fn(); } }, label));
		[
			[__("Save as new template…"), () => this.save_as()],
			[__("Version history…"), () => this.versions_dialog()],
			[__("Set as default for {0}", [__(meta.doc_type)]), () => this.set_default()],
			[__("Template settings (company, sharing)…"), () => frappe.set_route("Form", "Smart Print Template", this.store.meta.name)],
			[__("Batch PDF of several documents…"), () => this.batch_dialog()],
			[__("Export template file"), () => (window.location.href = `/api/method/${API}export_template?name=${encodeURIComponent(this.store.meta.name)}`)],
			[__("Design check"), () => this.design_check()],
			[__("Keyboard shortcuts"), () => this.shortcuts_dialog()],
		].forEach(([l, f]) => menu.appendChild(mi(l, f)));
		more.append(more_btn, menu);

		const parts = [
			btn("← " + __("Templates"), __("Back to all templates"), () => this.leave_editor()),
			this.name_input,
			h("span", { class: "fsp-dt-badge" }, __(meta.doc_type)),
			h("span", { class: "fsp-sep" }),
			this.btn_undo, this.btn_redo,
			h("span", { class: "fsp-sep" }),
			btn("−", __("Zoom out"), () => this.set_zoom(this.canvas.zoom / 1.15)),
			this.zoom_label,
			btn("+", __("Zoom in"), () => this.set_zoom(this.canvas.zoom * 1.15)),
			btn(__("Fit"), __("Fit page to window"), () => this.fit_zoom()),
			(this.grid_btn = btn("▦", __("Toggle grid"), () => { this.canvas.show_grid = !this.canvas.show_grid; this.canvas.render(); this.update_toolbar(); })),
			(this.snap_btn = btn("🧲", __("Toggle snapping (hold Alt to skip)"), () => { this.canvas.snap = !this.canvas.snap; this.update_toolbar(); })),
			(this.ruler_btn = btn("📏", __("Toggle rulers"), () => { this.canvas.show_rulers = !this.canvas.show_rulers; this.canvas.render(); this.update_toolbar(); })),
			h("span", { class: "fsp-sep" }),
			this.sample_btn,
			h("span", { class: "fsp-grow" }),
			this.boot.ai_enabled ? btn("✨ " + __("AI"), __("AI design assistant"), () => this.ai_dialog()) : null,
			btn(__("Check"), __("Find overlapping, overflowing and broken elements"), () => this.design_check()),
			btn(__("Preview"), __("Live preview with real data (Ctrl+P)"), () => this.toggle_preview()),
			btn(__("PDF"), __("Download PDF"), () => this.download_pdf()),
			btn("🖨 " + __("Print"), __("Print"), () => this.print()),
			this.save_btn,
			more,
		];
		top.append(...parts.filter(Boolean));
		root.appendChild(top);
		$(this.wrapper).addClass("fsp-page-wrapper");

		const main = h("div", { class: "fsp-main" });
		const tabs = [
			["elements", "✚", __("Elements")], ["fields", "{ }", __("Fields")], ["tables", "▤", __("Tables")], ["blocks", "▣", __("Blocks")],
			["images", "🖼", __("Images")], ["templates", "❖", __("Templates")], ["layers", "☰", __("Layers")],
		];
		const tabbar = h("div", { class: "fsp-tabbar" });
		for (const [k, g, l] of tabs) {
			tabbar.appendChild(h("div", { class: "fsp-tab" + (this.left_tab === k ? " active" : ""), dataset: { tab: k }, onclick: () => { this.left_tab = k; tabbar.querySelectorAll(".fsp-tab").forEach((n) => n.classList.toggle("active", n.dataset.tab === k)); this.refresh_left(); } }, h("div", { class: "fsp-tab-g" }, g), h("div", { class: "fsp-tab-l" }, l)));
		}
		this.left = h("div", { class: "fsp-left" });
		this.center = h("div", { class: "fsp-center" });
		this.right = h("div", { class: "fsp-right" });
		main.append(tabbar, this.left, this.center, this.right);
		root.appendChild(main);
		this.canvas = new Canvas(this, this.center);
		this.preview_box = h("div", { class: "fsp-preview" });
		this.center.appendChild(this.preview_box);
		this.statusbar = h("div", { class: "fsp-status" });
		this.status_msg = h("span", { class: "fsp-status-msg" });
		this.status_save = h("span", { class: "fsp-status-save" });
		this.status_warn = h("a", { class: "fsp-status-warn", onclick: () => this.show_warnings() });
		this.statusbar.append(this.status_msg, h("span", { class: "fsp-grow" }), this.status_warn, this.status_save);
		root.appendChild(this.statusbar);
		this.update_toolbar();
	}

	leave_editor() {
		const go = () => {
			this.store && (this.store.dirty = false);
			this.mode = "home";
			this.show_home();
		};
		if (this.store && this.store.dirty) frappe.confirm(__("You have unsaved changes. Leave without saving? (A recovery copy is kept in this browser.)"), go);
		else go();
	}

	on_change(reason) {
		if (reason === "selection") {
			this.canvas.refresh_selection();
			this.refresh_properties();
			if (this.left_tab === "layers") this.refresh_left();
			this.update_toolbar();
			return;
		}
		const dims = page_dims(this.store.design.page).join("x");
		if (this._dims && this._dims !== dims) this.fit_zoom();
		else this.canvas.render();
		this._dims = dims;
		this.refresh_properties();
		if (this.left_tab === "layers") this.refresh_left();
		this.update_toolbar();
		if (reason !== "saved") {
			this.save_draft();
			this.refresh_parts();
			if (this.preview_open) this.refresh_preview();
		}
	}

	refresh_panels() {
		this.refresh_left();
		this.refresh_properties();
	}

	refresh_left() {
		if (!this.left) return;
		if (this.left_tab === "tables") return this.left_tables();
		render_left(this, this.left, this.left_tab);
	}

	refresh_properties() {
		if (!this.right || !this.store) return;
		const scroll = this.right.scrollTop;
		render_properties(this, this.right);
		this.right.scrollTop = scroll;
	}

	left_tables() {
		const root = this.left;
		root.innerHTML = "";
		root.appendChild(h("div", { class: "fsp-left-hint" }, __("Add a table that prints the rows of a child table. Several tables per document are supported.")));
		if (!this.fields) return root.appendChild(h("div", { class: "fsp-left-hint" }, __("Loading…")));
		for (const t of this.fields.tables) {
			const used = this.store.design.sections.filter((s) => s.type === "table" && s.table.source === t.fieldname).length;
			root.appendChild(
				h(
					"div",
					{ class: "fsp-block", onclick: () => this.add_table_section(t.fieldname) },
					h("b", null, (t.virtual ? "✦ " : "▤ ") + t.label),
					h("small", null, (t.virtual ? __("Computed rows") : __(t.doctype)) + (used ? " · " + __("used {0}×", [used]) : ""))
				)
			);
		}
	}

	update_toolbar() {
		if (!this.store || !this.btn_undo) return;
		this.btn_undo.disabled = !this.store.can_undo();
		this.btn_redo.disabled = !this.store.can_redo();
		this.zoom_label.textContent = Math.round(this.canvas.zoom * 100) + "%";
		this.grid_btn.classList.toggle("active", this.canvas.show_grid);
		this.snap_btn.classList.toggle("active", this.canvas.snap);
		this.ruler_btn.classList.toggle("active", this.canvas.show_rulers);
		this.status_save.textContent = this.store.dirty ? "● " + __("Unsaved changes") : "✓ " + __("Saved · version {0}", [this.store.meta.version || 0]);
		this.status_save.classList.toggle("dirty", this.store.dirty);
		this.save_btn.disabled = !this.can_write;
		const n = this.store.selection.length;
		if (!this._status_override) this.status_msg.textContent = n ? __("{0} selected · arrows move 1 mm (Shift = 5 mm)", [n]) : __("Double-click to add text · drag fields from the left · right-click for more");
	}

	status(msg) {
		this._status_override = !!msg;
		if (this.status_msg) this.status_msg.textContent = msg || "";
		if (!msg) this.update_toolbar();
	}

	set_zoom(z) {
		this.canvas.zoom = clamp(z, 0.25, 4);
		this.canvas.render();
		this.update_toolbar();
	}

	fit_zoom() {
		const [pw] = page_dims(this.store.design.page);
		const avail = this.center.clientWidth - 80;
		this.set_zoom(avail > 100 ? avail / (pw * (96 / 25.4)) : 1);
	}

	// ================================================================== sample document & real data

	pick_sample() {
		const dt = this.store.meta.doc_type;
		const d = new frappe.ui.Dialog({
			title: __("Preview with a document"),
			fields: [
				{ fieldname: "docname", fieldtype: "Link", options: dt, label: __(dt), default: this.sample },
				{ fieldname: "info", fieldtype: "HTML", options: `<p class="text-muted small">${__("The canvas and preview show this document's real values. Leave empty to see field names instead.")}</p>` },
			],
			primary_action_label: __("Use"),
			primary_action: (v) => {
				d.hide();
				this.set_sample(v.docname || null);
			},
		});
		d.show();
	}

	set_sample(name) {
		this.sample = name || null;
		this.sample_btn.textContent = name ? __("Sample: {0}", [name]) : __("Sample: none");
		if (!name) {
			this.parts = null;
			this.canvas.render();
		} else this.refresh_parts(true);
		if (this.preview_open) this.refresh_preview();
	}

	refresh_parts(now = false) {
		if (!this.sample) return;
		clearTimeout(this._parts_t);
		this._parts_t = setTimeout(async () => {
			const seq = (this._parts_seq = (this._parts_seq || 0) + 1);
			try {
				const res = await frappe.xcall(API + "render_parts", { design: JSON.stringify(this.store.design), doctype: this.store.meta.doc_type, name: this.sample, theme: this.store.meta.theme || null });
				if (seq !== this._parts_seq || !this.store) return;
				this.parts = res;
				this.warnings = res.warnings || [];
				this.status_warn.textContent = this.warnings.length ? "⚠ " + __("{0} warnings", [this.warnings.length]) : "";
				this.canvas.render();
			} catch (e) {
				/* keep placeholders */
			}
		}, now ? 0 : 350);
	}

	show_warnings() {
		frappe.msgprint({ title: __("Rendering warnings"), message: "<ul>" + (this.warnings || []).map((w) => `<li><code>${esc(w)}</code></li>`).join("") + "</ul>" });
	}

	// ================================================================== preview / pdf / print

	toggle_preview() {
		this.preview_open = !this.preview_open;
		this.preview_box.classList.toggle("open", this.preview_open);
		if (!this.preview_open) return;
		this.preview_box.innerHTML = "";
		const bar = h(
			"div",
			{ class: "fsp-preview-bar" },
			h("b", null, __("Live preview")),
			(this.pv_mode_html = h("button", { class: "btn btn-xs btn-primary", onclick: () => { this.preview_mode = "html"; this.refresh_preview(); } }, __("Page"))),
			(this.pv_mode_pdf = h("button", { class: "btn btn-xs btn-default", onclick: () => { this.preview_mode = "pdf"; this.refresh_preview(); } }, __("Actual PDF (all pages)"))),
			h("span", { class: "fsp-grow" }),
			h("button", { class: "btn btn-xs btn-default", onclick: () => this.refresh_preview() }, "⟳ " + __("Refresh")),
			h("button", { class: "btn btn-xs btn-default", onclick: () => this.toggle_preview() }, "✕")
		);
		this.preview_frame = h("iframe", { class: "fsp-preview-frame" });
		this.preview_box.append(bar, this.preview_frame);
		this.preview_mode = this.preview_mode || "html";
		this.refresh_preview();
	}

	refresh_preview = debounce(async function () {
		if (!this.preview_open || !this.store) return;
		const args = { design: JSON.stringify(this.store.design), doctype: this.store.meta.doc_type, name: this.sample, theme: this.store.meta.theme || null, template_name: this.store.meta.name };
		this.pv_mode_html.className = "btn btn-xs " + (this.preview_mode === "html" ? "btn-primary" : "btn-default");
		this.pv_mode_pdf.className = "btn btn-xs " + (this.preview_mode === "pdf" ? "btn-primary" : "btn-default");
		try {
			if (this.preview_mode === "pdf") {
				const blob = await post_blob(API + "preview_pdf", args);
				if (this._pv_url) URL.revokeObjectURL(this._pv_url);
				this._pv_url = URL.createObjectURL(blob);
				this.preview_frame.removeAttribute("srcdoc");
				this.preview_frame.src = this._pv_url;
			} else {
				const res = await frappe.xcall(API + "render_preview", args);
				this.preview_frame.removeAttribute("src");
				this.preview_frame.srcdoc = res.html;
			}
		} catch (e) {
			frappe.show_alert({ message: e.message || __("Preview failed"), indicator: "red" });
		}
	}, 500);

	async pdf_blob() {
		return post_blob(API + "preview_pdf", { design: JSON.stringify(this.store.design), doctype: this.store.meta.doc_type, name: this.sample, theme: this.store.meta.theme || null, template_name: this.store.meta.name });
	}

	async download_pdf() {
		frappe.show_alert({ message: __("Generating PDF…"), indicator: "blue" });
		try {
			download_blob(await this.pdf_blob(), `${this.sample || "preview"}.pdf`);
		} catch (e) {
			frappe.msgprint(e.message);
		}
	}

	async print() {
		frappe.show_alert({ message: __("Preparing print…"), indicator: "blue" });
		try {
			const url = URL.createObjectURL(await this.pdf_blob());
			const frame = h("iframe", { style: { position: "fixed", right: 0, bottom: 0, width: "1px", height: "1px", border: 0, opacity: 0 }, src: url });
			document.body.appendChild(frame);
			frame.onload = () => {
				try {
					frame.contentWindow.focus();
					frame.contentWindow.print();
				} catch (e) {
					window.open(url, "_blank");
				}
				setTimeout(() => frame.remove(), 60000);
			};
		} catch (e) {
			frappe.msgprint(e.message);
		}
	}

	// ================================================================== save / versions / drafts

	draft_key() {
		return `fsp-draft::${frappe.boot.sitename || ""}::${this.store.meta.name}`;
	}

	save_draft = debounce(function () {
		if (!this.store || !this.store.dirty) return;
		try {
			localStorage.setItem(this.draft_key(), JSON.stringify({ ts: Date.now(), design: this.store.design, meta: this.store.meta }));
		} catch (e) {
			/* storage full or disabled */
		}
	}, 1500);

	check_draft() {
		let draft;
		try {
			draft = JSON.parse(localStorage.getItem(this.draft_key()) || "null");
		} catch (e) {
			draft = null;
		}
		if (!draft) return;
		const saved_ts = frappe.datetime.str_to_obj(this.store.meta.modified).getTime();
		if (draft.ts > saved_ts && JSON.stringify(draft.design) !== JSON.stringify(this.store.design)) {
			frappe.confirm(
				__("Unsaved changes from {0} were found in this browser. Restore them?", [frappe.datetime.comment_when(new Date(draft.ts))]),
				() => this.store.replace(draft.design, "restore"),
				() => localStorage.removeItem(this.draft_key())
			);
		} else localStorage.removeItem(this.draft_key());
	}

	page_fields() {
		const p = this.store.design.page;
		return {
			paper_size: p.size, orientation: p.orientation, page_width: p.width, page_height: p.height,
			margin_top: p.margin.top, margin_bottom: p.margin.bottom, margin_left: p.margin.left, margin_right: p.margin.right,
			direction: this.store.design.direction === "rtl" ? "RTL" : "LTR",
		};
	}

	async save(note) {
		if (!this.can_write) return frappe.msgprint(__("You can view this template but not change it."));
		const m = this.store.meta;
		if (!m.template_name) return frappe.msgprint(__("Please enter a template name"));
		this.save_btn.disabled = true;
		try {
			const res = await call("save_template", {
				data: { name: m.name, template_name: m.template_name, doc_type: m.doc_type, theme: m.theme || null, ...this.page_fields() },
				design: JSON.stringify(this.store.design),
				note: note || null,
			});
			localStorage.removeItem(this.draft_key());
			this.store.meta = res.doc;
			this.store.design = res.design;
			this.store.history[this.store.pointer] = JSON.stringify(res.design);
			this.name_input.value = res.doc.template_name;
			this.store.mark_saved();
			frappe.show_alert({ message: __("Saved. Select “{0}” in the Print menu of any {1}.", [res.doc.print_format, __(m.doc_type)]), indicator: "green" }, 6);
		} finally {
			this.save_btn.disabled = false;
		}
	}

	save_as() {
		const d = new frappe.ui.Dialog({
			title: __("Save as new template"),
			fields: [{ fieldname: "name", fieldtype: "Data", label: __("New template name"), reqd: 1, default: this.store.meta.template_name + " " + __("(Copy)") }],
			primary_action_label: __("Save"),
			primary_action: async (v) => {
				d.hide();
				const m = this.store.meta;
				const res = await call("save_template", { data: { template_name: v.name, doc_type: m.doc_type, category: m.category || "Custom", for_company: m.for_company, theme: m.theme || null, ...this.page_fields() }, design: JSON.stringify(this.store.design), note: __("Saved as copy of {0}", [m.name]) });
				this.store.dirty = false;
				this.open_editor(res.doc, res.design, true, this.sample);
			},
		});
		d.show();
	}

	async versions_dialog() {
		const rows = await call("get_versions", { name: this.store.meta.name });
		const d = new frappe.ui.Dialog({ title: __("Version history"), size: "large", fields: [{ fieldname: "list", fieldtype: "HTML" }] });
		const box = d.fields_dict.list.$wrapper[0];
		const table = h("table", { class: "table table-sm" }, h("thead", null, h("tr", null, h("th", null, __("Version")), h("th", null, __("Saved")), h("th", null, __("By")), h("th", null, __("Note")), h("th", null, ""))));
		const tb = h("tbody");
		for (const r of rows) {
			tb.appendChild(
				h(
					"tr",
					null,
					h("td", null, "v" + r.version_no),
					h("td", null, frappe.datetime.str_to_user(r.creation)),
					h("td", null, frappe.user.full_name(r.owner)),
					h("td", null, r.note || ""),
					h("td", null, r.version_no === this.store.meta.version ? h("span", { class: "text-muted" }, __("current")) : h("button", { class: "btn btn-xs btn-default", onclick: () => frappe.confirm(__("Restore version {0}? The current design stays in the history.", [r.version_no]), async () => { d.hide(); const res = await call("restore_version", { version: r.name }); this.store.meta = res.doc; this.store.replace(res.design, "restore"); this.store.mark_saved(); }) }, __("Restore")))
				)
			);
		}
		table.appendChild(tb);
		box.appendChild(rows.length ? table : h("p", { class: "text-muted" }, __("No versions yet.")));
		d.show();
	}

	async set_default() {
		if (this.store.dirty) await this.save();
		await call("set_default", { name: this.store.meta.name, value: 1 });
		frappe.show_alert({ message: __("Now the default print format for {0}", [__(this.store.meta.doc_type)]), indicator: "green" });
	}

	batch_dialog() {
		const dt = this.store.meta.doc_type;
		if (this.store.dirty) frappe.show_alert({ message: __("Batch PDF uses the last saved version of this template."), indicator: "orange" });
		new frappe.ui.form.MultiSelectDialog({
			doctype: dt,
			target: {},
			setters: {},
			add_filters_group: 1,
			date_field: frappe.meta.has_field(dt, "posting_date") ? "posting_date" : undefined,
			primary_action_label: __("Create PDF"),
			action: async (selections) => {
				if (!selections || !selections.length) return frappe.msgprint(__("Select at least one document"));
				cur_dialog && cur_dialog.hide();
				frappe.show_alert({ message: __("Creating PDF of {0} documents…", [selections.length]), indicator: "blue" });
				try {
					download_blob(await post_blob(API + "batch_pdf", { doctype: dt, names: JSON.stringify(selections), template: this.store.meta.name }), `${dt}-batch.pdf`);
				} catch (e) {
					frappe.msgprint(e.message);
				}
			},
		});
	}

	shortcuts_dialog() {
		const rows = [
			["Ctrl + S", __("Save")], ["Ctrl + Z / Ctrl + Y", __("Undo / redo")], ["Ctrl + C / X / V", __("Copy / cut / paste")], ["Ctrl + D", __("Duplicate")],
			["Delete", __("Delete selection")], ["Arrows (Shift / Alt)", __("Move 1 mm (5 mm / 0.2 mm)")], ["Ctrl + A", __("Select all in the current area")],
			["Ctrl + G / Ctrl + Shift + G", __("Group / ungroup")], ["Ctrl + L", __("Lock / unlock")], ["] / [", __("Bring forward / send backward")],
			["Ctrl + ] / Ctrl + [", __("Bring to front / send to back")], ["Ctrl + P", __("Toggle live preview")], ["Ctrl + wheel, + / −", __("Zoom")],
			["Shift + drag", __("Move along one axis / keep proportions")], ["Alt + drag", __("Move without snapping")], ["Double-click", __("Edit text / add text")], ["Esc", __("Clear selection")],
		];
		frappe.msgprint({ title: __("Keyboard shortcuts"), message: `<table class="table table-sm">${rows.map(([k, v]) => `<tr><td><kbd>${k}</kbd></td><td>${v}</td></tr>`).join("")}</table>` });
	}

	// ================================================================== adding things

	target_container() {
		const s = this.store;
		if (s.active) {
			const c = s.container(s.active.id);
			if (c && c.ref.elements) return c;
		}
		if (s.selection.length) {
			const c = s.container_of(s.selection[0]);
			if (c) return c;
		}
		const free = s.containers().find((c) => c.kind === "section" && c.ref.elements);
		if (free) return free;
		const sec = new_section("free", { name: __("Body"), height: 40 });
		s.design.sections.push(sec);
		return s.container(sec.id);
	}

	next_free_y(c) {
		const els = c.ref.elements || [];
		return els.length ? round(Math.max(...els.map((e) => e.y + e.h)) + 2, 1) : 2;
	}

	grow(c, el) {
		if (c.ref.height !== undefined && el.y + el.h > c.ref.height) c.ref.height = Math.ceil(el.y + el.h + 2);
	}

	make_element(type, preset = {}) {
		const def = ELEMENT_DEFAULTS[type] || { props: {} };
		const props = Object.assign(clone(def.props || {}), clone(preset.props || {}));
		const el = new_element(type, props, preset.style || {}, { w: preset.w || def.w || 50, h: preset.h || def.h || 7 });
		if (preset.rotation) el.rotation = preset.rotation;
		return el;
	}

	add_tile(tile, key = null, x = null, y = null) {
		if (tile.type === "__table") return this.add_section("table");
		if (tile.type === "__section") return this.add_section("free");
		if (tile.type === "__watermark") {
			const wm = this.store.design.watermark;
			wm.enabled = true;
			if (!wm.text) wm.text = "{__status}";
			this.store.active = null;
			this.store.selection = [];
			this.store.commit("watermark");
			frappe.show_alert({ message: __("Watermark enabled — adjust it under Document settings on the right."), indicator: "blue" });
			return;
		}
		const c = key ? this.store.container(key) : this.target_container();
		if (!c || !c.ref.elements) return frappe.show_alert({ message: __("Elements go into a normal section, the header or the footer."), indicator: "orange" });
		const el = this.make_element(tile.type, tile.preset);
		const cw = content_width(this.store.design);
		el.x = x === null ? 0 : round(clamp(x - el.w / 2, 0, Math.max(0, cw - el.w)), 1);
		el.y = y === null ? this.next_free_y(c) : round(Math.max(0, y - el.h / 2), 1);
		this.grow(c, el);
		this.store.add_element(c.key, el);
	}

	add_element_at(type, key, x, y) {
		const el = this.make_element(type, type === "text" ? { props: { text: __("Text") }, w: 40, h: 6 } : {});
		el.x = round(Math.max(0, x), 1);
		el.y = round(Math.max(0, y - el.h / 2), 1);
		const c = this.store.container(key);
		this.grow(c, el);
		this.store.add_element(key, el);
		setTimeout(() => {
			const node = this.canvas.paper.querySelector(`.fsp-el[data-id="${el.id}"]`);
			if (node && type === "text") this.canvas.start_inline_edit(el, node);
		}, 30);
	}

	field_element(x) {
		const t = x.fieldtype;
		if (t === "Attach Image" || x.path.endsWith(".logo")) return this.make_element("image", { props: { field: x.path }, w: 35, h: 20 });
		if (["Text Editor", "HTML Editor", "Markdown Editor"].includes(t)) return this.make_element("rich_text", { props: { field: x.path }, w: 120, h: 20 });
		const el = this.make_element("field", { props: { field: x.path, label: "", show_label: !["Small Text", "Text", "Long Text"].includes(t) && !x.path.includes("address"), hide_if_empty: true }, w: 75, h: 5.5 });
		if (["Small Text", "Text", "Long Text"].includes(t) || x.path.includes("address")) el.h = 14;
		if (["Currency", "Float", "Int", "Percent"].includes(t)) el.style.align = "right";
		return el;
	}

	add_field(x, table = null) {
		if (table) {
			let s = this.store.active && this.store.section(this.store.active.id);
			if (!s || s.type !== "table" || (s.table.source && s.table.source !== table)) s = this.store.design.sections.find((y) => y.type === "table" && y.table.source === table);
			if (!s) s = this.add_table_section(table, true);
			this.add_column(s, x);
			return;
		}
		const c = this.target_container();
		const el = this.field_element(x);
		el.y = this.next_free_y(c);
		this.grow(c, el);
		this.store.add_element(c.key, el);
	}

	add_column(s, x) {
		const t = s.table;
		if (!t.source) t.source = x.table || t.source;
		const num = ["Currency", "Float", "Int", "Percent"].includes(x.fieldtype);
		t.columns.push(new_column({ field: x.path, label: x.label, width: num ? 13 : 22, align: num ? "right" : "left", type: x.fieldtype === "Attach Image" ? "image" : "field" }));
		this.store.active = { kind: "section", id: s.id };
		this.store.selection = [];
		this.store.commit("column");
	}

	add_table_section(source, silent = false) {
		const s = new_section("table", { name: this.fields ? (this.fields.tables.find((t) => t.fieldname === source) || {}).label || __("Table") : __("Table"), margin_top: 1, margin_bottom: 2 });
		s.table.source = source;
		this.auto_columns(s.table);
		const after = this.store.active && this.store.active.kind === "section" ? this.store.active.id : null;
		this.store.add_section(s, after);
		return s;
	}

	auto_columns(t) {
		const child = this.fields && this.fields.tables.find((x) => x.fieldname === t.source);
		if (!child) return;
		const has = (p) => child.fields.find((f) => f.path === p);
		const cols = [];
		if (!child.virtual) cols.push(new_column({ type: "serial", label: "#", width: 5, align: "center" }));
		if (has("item_code") && has("item_name")) cols.push(new_column({ type: "template", label: __("Item"), template: "{item_code}\n{item_name}", width: 36 }));
		const prefer = ["qty", "uom", "rate", "discount_percentage", "amount", "posting_date", "voucher_type", "voucher_no", "account", "party", "debit", "credit", "balance", "salary_component", "allocated_amount"];
		for (const p of prefer) {
			const f = has(p);
			if (!f) continue;
			const num = ["Currency", "Float", "Int", "Percent"].includes(f.fieldtype);
			cols.push(new_column({ field: p, label: f.label, width: num ? 13 : 16, align: num ? "right" : "left", total: ["amount", "debit", "credit", "allocated_amount"].includes(p) ? "sum" : "none", hide_if_empty: p === "discount_percentage" }));
		}
		if (cols.length <= 1) {
			for (const f of child.fields.filter((f) => f.path !== "idx").slice(0, 5)) {
				const num = ["Currency", "Float", "Int", "Percent"].includes(f.fieldtype);
				cols.push(new_column({ field: f.path, label: f.label, width: num ? 14 : 22, align: num ? "right" : "left" }));
			}
		}
		t.columns = cols;
		t.show_totals = cols.some((c) => c.total !== "none");
	}

	add_section(type) {
		if (type === "table") {
			const s = new_section("table", { margin_top: 1, margin_bottom: 2 });
			const after = this.store.active && this.store.active.kind === "section" ? this.store.active.id : null;
			return this.store.add_section(s, after);
		}
		const s = new_section(type, type === "page_break" ? { name: __("Page break") } : {});
		const after = this.store.active && this.store.active.kind === "section" ? this.store.active.id : this.store.selection.length ? (this.store.container_of(this.store.selection[0]) || {}).key : null;
		this.store.add_section(s, after && this.store.section(after) ? after : null);
	}

	duplicate_section(id) {
		const s = this.store.section(id);
		if (!s) return;
		const copy = clone(s);
		copy.id = uid("s");
		copy.name = (s.name || "") + " " + __("(copy)");
		for (const e of copy.elements || []) e.id = uid();
		for (const c of (copy.table && copy.table.columns) || []) c.id = uid("c");
		this.store.add_section(copy, id);
	}

	delete_section(id) {
		const s = this.store.section(id);
		if (!s) return;
		const n = (s.elements || []).length;
		const go = () => this.store.remove_section(id);
		if (n || s.type === "table") frappe.confirm(__("Delete section “{0}”{1}?", [esc(s.name || ""), n ? __(" and its {0} elements", [n]) : ""]), go);
		else go();
	}

	add_block(key, container_key = null, y = null) {
		const ctx = { party_field: this.party_field(), date_fields: this.date_fields() };
		const cw = content_width(this.store.design);
		const b = place_block(key, cw, ctx);
		if (!b) return;
		if (container_key) {
			const c = this.store.container(container_key);
			if (!c || !c.ref.elements) return;
			const base = y === null ? this.next_free_y(c) : Math.max(0, y);
			const maxz = Math.max(0, ...c.ref.elements.map((e) => e.z));
			for (const e of b.elements) {
				e.y = round(e.y + base, 2);
				e.z += maxz;
				c.ref.elements.push(e);
				this.grow(c, e);
			}
			this.store.selection = b.elements.map((e) => e.id);
			this.store.commit("block");
			return;
		}
		const s = new_section("free", { name: BLOCK_NAME(key), height: b.height, elements: b.elements, collapse_empty: !!b.collapse, margin_top: 2 });
		const after = this.store.active && this.store.active.kind === "section" ? this.store.active.id : null;
		this.store.add_section(s, after);
	}

	party_field() {
		const f = this.fields;
		if (!f) return "customer_name";
		for (const p of ["customer_name", "supplier_name", "party_name", "employee_name", "title"]) if (f.fields.find((x) => x.path === p)) return p;
		return "name";
	}

	date_fields() {
		const f = this.fields;
		if (!f) return [];
		return f.fields.filter((x) => ["Date", "Datetime"].includes(x.fieldtype) && !["creation", "modified"].includes(x.path)).map((x) => [x.label, x.path]);
	}

	add_asset(a, key = null, x = null, y = null) {
		const type = { Signature: "signature", Stamp: "stamp", Logo: "logo", Background: "__bg" }[a.asset_type] || "image";
		if (type === "__bg") {
			Object.assign(this.store.design.background, { enabled: true, src: a.file });
			this.store.active = null;
			this.store.selection = [];
			this.store.commit("background");
			return frappe.show_alert({ message: __("Set as page background."), indicator: "green" });
		}
		const preset = type === "logo" ? { props: { source: "custom", src: a.file } } : { props: { src: a.file } };
		this.add_tile({ type, preset: Object.assign(preset, type === "image" ? { w: 40, h: 25 } : {}) }, key, x, y);
	}

	drop(payload, key, x, y) {
		const c = this.store.container(key);
		if (!c) return;
		if (payload.kind === "element") {
			const tile = ELEMENT_TILES[payload.tile];
			if (tile.type.startsWith("__")) return this.add_tile(tile);
			if (!c.ref.elements) return frappe.show_alert({ message: __("Drop elements on a normal section, the header or the footer."), indicator: "orange" });
			return this.add_tile(tile, key, x, y);
		}
		if (payload.kind === "field") {
			if (c.kind === "section" && c.ref.type === "table") {
				const t = c.ref.table;
				if (payload.table && (!t.source || t.source === payload.table)) {
					t.source = payload.table;
					return this.add_column(c.ref, payload);
				}
				return frappe.show_alert({ message: __("This table prints rows of {0}. Drop fields of that table here.", [t.source || "—"]), indicator: "orange" });
			}
			if (payload.table) return frappe.show_alert({ message: __("Fields of a child table belong in a table section. Use the Tables tab or drop it onto a table."), indicator: "orange" });
			if (!c.ref.elements) return;
			const el = this.field_element(payload);
			el.x = round(clamp(x, 0, Math.max(0, content_width(this.store.design) - el.w)), 1);
			el.y = round(Math.max(0, y - el.h / 2), 1);
			this.grow(c, el);
			return this.store.add_element(key, el);
		}
		if (payload.kind === "block") return this.add_block(payload.key, c.ref.elements ? key : null, y);
		if (payload.kind === "asset") return this.add_asset({ file: payload.file, asset_type: payload.asset_type }, c.ref.elements ? key : null, x, y);
	}

	apply_library(r) {
		frappe.confirm(__("Replace the current design with “{0}”? You can undo this, and saved versions stay in the history.", [esc(r.title)]), () => {
			const d = clone(r.design);
			d.page = clone(this.store.design.page.size === d.page.size ? d.page : d.page);
			this.store.replace(d, "library");
		});
	}

	focus_column(section_key, col_id) {
		this.focused_column = col_id;
		this.store.activate("section", section_key);
	}

	ensure_font(v) {
		if (!v) return;
		const fam = v.replace(/^'|'$/g, "");
		const f = (this.boot.fonts || []).find((x) => x.family === fam);
		if (f && !this.store.design.fonts.find((x) => x.family === fam)) this.store.design.fonts.push({ family: f.family, src: f.src });
	}

	// ================================================================== assets

	upload_asset(type, cb) {
		const d = new frappe.ui.Dialog({
			title: __("Upload asset"),
			fields: [
				{ fieldname: "asset_name", fieldtype: "Data", label: __("Name"), reqd: 1 },
				{ fieldname: "asset_type", fieldtype: "Select", label: __("Type"), options: "Logo\nSignature\nStamp\nImage\nBackground\nIcon\nFont", default: type || "Image", reqd: 1 },
				{ fieldname: "file", fieldtype: "Attach", label: __("File"), reqd: 1 },
				{ fieldname: "visibility", fieldtype: "Select", label: __("Visibility"), options: "Shared\nPrivate", default: "Shared" },
			],
			primary_action_label: __("Save"),
			primary_action: async (v) => {
				const doc = await frappe.xcall("frappe.client.insert", { doc: { doctype: "Smart Print Asset", ...v } });
				d.hide();
				if (v.asset_type === "Font") {
					this.boot.fonts = this.boot.fonts || [];
					this.boot.fonts.push({ family: doc.font_family_name, src: doc.file });
					this.load_fonts();
				}
				cb && cb(doc);
			},
		});
		d.show();
	}

	async pick_asset(type, cb) {
		const rows = await call("list_assets");
		const d = new frappe.ui.Dialog({ title: __("Choose image"), size: "large", fields: [{ fieldname: "grid", fieldtype: "HTML" }] });
		const grid = h("div", { class: "fsp-assets big" });
		const show = rows.filter((r) => r.asset_type !== "Font").sort((a, b) => (a.asset_type === type ? -1 : 0) - (b.asset_type === type ? -1 : 0));
		for (const a of show) {
			grid.appendChild(h("div", { class: "fsp-asset", onclick: () => { d.hide(); cb(a.file); } }, h("div", { class: "fsp-asset-img", style: { backgroundImage: `url('${encodeURI(a.file)}')` } }), h("small", null, `${a.asset_name} · ${__(a.asset_type)}`)));
		}
		grid.appendChild(h("div", { class: "fsp-asset upload", onclick: () => { d.hide(); this.upload_asset(type, (doc) => cb(doc.file)); } }, h("div", { class: "fsp-asset-img plus" }, "+"), h("small", null, __("Upload new"))));
		d.fields_dict.grid.$wrapper[0].appendChild(grid);
		d.show();
	}

	// ================================================================== clipboard & arrange

	copy() {
		const sel = this.store.selected();
		if (!sel.length) return;
		this.clipboard = clone(sel);
		try {
			localStorage.setItem("fsp-clipboard", JSON.stringify(this.clipboard));
		} catch (e) {
			/* ignore */
		}
		frappe.show_alert({ message: __("Copied {0} element(s)", [sel.length]), indicator: "blue" }, 2);
	}

	cut() {
		this.copy();
		this.store.remove_selected();
	}

	paste(key = null, at = null) {
		let items = this.clipboard;
		if (!items) {
			try {
				items = JSON.parse(localStorage.getItem("fsp-clipboard") || "null");
			} catch (e) {
				items = null;
			}
		}
		if (!items || !items.length) return;
		const c = key ? this.store.container(key) : this.target_container();
		this.store.paste(items, c.key, at);
	}

	toggle_lock() {
		const sel = this.store.selected();
		const lock = !sel.every((e) => e.locked);
		sel.forEach((e) => (e.locked = lock));
		this.store.commit("lock");
	}

	toggle_hidden() {
		const sel = this.store.selected();
		const hide = !sel.every((e) => e.hidden);
		sel.forEach((e) => (e.hidden = hide));
		this.store.commit("hide");
	}

	align(kind) {
		const sel = this.store.selected().filter((e) => !e.locked);
		if (!sel.length) return;
		let box;
		if (sel.length === 1) {
			const c = this.store.container_of(sel[0].id);
			box = { x: 0, y: 0, r: content_width(this.store.design), b: c.ref.height || 0 };
		} else {
			box = { x: Math.min(...sel.map((e) => e.x)), y: Math.min(...sel.map((e) => e.y)), r: Math.max(...sel.map((e) => e.x + e.w)), b: Math.max(...sel.map((e) => e.y + e.h)) };
		}
		const cx = (box.x + box.r) / 2,
			cy = (box.y + box.b) / 2;
		if (kind === "left") sel.forEach((e) => (e.x = box.x));
		if (kind === "right") sel.forEach((e) => (e.x = round(box.r - e.w)));
		if (kind === "hcenter") sel.forEach((e) => (e.x = round(cx - e.w / 2)));
		if (kind === "top") sel.forEach((e) => (e.y = box.y));
		if (kind === "bottom") sel.forEach((e) => (e.y = round(box.b - e.h)));
		if (kind === "vcenter") sel.forEach((e) => (e.y = round(cy - e.h / 2)));
		if (kind === "same_w") sel.forEach((e) => (e.w = sel[0].w));
		if (kind === "same_h") sel.forEach((e) => (e.h = sel[0].h));
		if (kind === "dist_h" && sel.length > 2) {
			const s = sel.slice().sort((a, b) => a.x - b.x);
			const total = s.reduce((a, e) => a + e.w, 0);
			const gap = (box.r - box.x - total) / (s.length - 1);
			let x = box.x;
			s.forEach((e) => { e.x = round(x); x += e.w + gap; });
		}
		if (kind === "dist_v" && sel.length > 2) {
			const s = sel.slice().sort((a, b) => a.y - b.y);
			const total = s.reduce((a, e) => a + e.h, 0);
			const gap = (box.b - box.y - total) / (s.length - 1);
			let y = box.y;
			s.forEach((e) => { e.y = round(y); y += e.h + gap; });
		}
		this.store.commit("align");
	}

	// ================================================================== keyboard

	on_key(e) {
		if (this.mode !== "editor" || !this.store || !$(this.wrapper).is(":visible")) return;
		const t = e.target;
		if (t && (t.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(t.tagName))) return;
		if (document.querySelector(".modal.show")) return;
		const ctrl = e.ctrlKey || e.metaKey;
		const k = e.key;
		const s = this.store;
		const handled = () => { e.preventDefault(); e.stopPropagation(); };
		if (ctrl && k.toLowerCase() === "s") return handled(), this.save();
		if (ctrl && k.toLowerCase() === "z" && !e.shiftKey) return handled(), s.undo();
		if (ctrl && (k.toLowerCase() === "y" || (k.toLowerCase() === "z" && e.shiftKey))) return handled(), s.redo();
		if (ctrl && k.toLowerCase() === "p") return handled(), this.toggle_preview();
		if (ctrl && k.toLowerCase() === "v") return handled(), this.paste();
		if (k === "+" || k === "=") return handled(), this.set_zoom(this.canvas.zoom * 1.15);
		if (k === "-") return handled(), this.set_zoom(this.canvas.zoom / 1.15);
		if (ctrl && k.toLowerCase() === "a") {
			handled();
			const c = this.target_container();
			return s.select((c.ref.elements || []).filter((x) => !x.locked).map((x) => x.id));
		}
		if (k === "Escape") return s.clear_selection();
		if (!s.selection.length) return;
		if (k === "Delete" || k === "Backspace") return handled(), s.remove_selected();
		if (ctrl && k.toLowerCase() === "c") return handled(), this.copy();
		if (ctrl && k.toLowerCase() === "x") return handled(), this.cut();
		if (ctrl && k.toLowerCase() === "d") return handled(), s.duplicate_selected();
		if (ctrl && k.toLowerCase() === "g") return handled(), e.shiftKey ? s.ungroup_selected() : s.group_selected();
		if (ctrl && k.toLowerCase() === "l") return handled(), this.toggle_lock();
		if (k === "]") return handled(), s.reorder(ctrl ? "front" : "forward");
		if (k === "[") return handled(), s.reorder(ctrl ? "back" : "backward");
		const step = e.shiftKey ? 5 : e.altKey ? 0.2 : 1;
		const mv = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[k];
		if (mv) {
			handled();
			s.selected().filter((x) => !x.locked).forEach((x) => { x.x = round(x.x + mv[0]); x.y = round(x.y + mv[1]); });
			clearTimeout(this._arrow_t);
			this.canvas.render();
			this._arrow_t = setTimeout(() => s.commit("nudge"), 350);
		}
	}

	// ================================================================== design check & AI

	design_check() {
		const s = this.store;
		const issues = [];
		const cw = content_width(s.design);
		const known = new Set();
		if (this.fields) {
			for (const l of [this.fields.fields, this.fields.company, this.fields.bank, this.fields.special]) l.forEach((x) => known.add(x.path));
		}
		for (const c of s.containers()) {
			if (c.ref.type === "table") {
				if (!c.ref.table.source) issues.push({ level: "error", msg: __("Table “{0}” has no table chosen", [c.label]), section: c.key });
				else if (!c.ref.table.columns.length) issues.push({ level: "error", msg: __("Table “{0}” has no columns", [c.label]), section: c.key });
				continue;
			}
			const els = (c.ref.elements || []).filter((e) => !e.hidden);
			for (const e of els) {
				if (e.x < -0.5 || e.x + e.w > cw + 0.5) issues.push({ level: "warn", msg: __("{0} sticks out of the printable width in {1}", [this.describe(e), c.label]), ids: [e.id], fix: () => { e.x = clamp(e.x, 0, Math.max(0, cw - e.w)); if (e.w > cw) e.w = cw; } });
				if (c.ref.height !== undefined && (e.y < -0.5 || e.y + e.h > c.ref.height + 0.5)) issues.push({ level: "warn", msg: __("{0} sticks out of {1}", [this.describe(e), c.label]), ids: [e.id], fix: () => { if (e.y < 0) e.y = 0; if (e.y + e.h > c.ref.height) c.ref.height = Math.ceil(e.y + e.h + 1); } });
				if (e.type === "field" && !e.props.field) issues.push({ level: "error", msg: __("A field element has no field chosen"), ids: [e.id] });
				if (e.type === "field" && e.props.field && this.fields && !known.has(e.props.field) && !e.props.field.includes(".")) issues.push({ level: "error", msg: __("Field “{0}” does not exist on {1}", [e.props.field, s.meta.doc_type]), ids: [e.id] });
				if (e.type === "page_number" && c.kind === "section") issues.push({ level: "warn", msg: __("Page numbers only count pages in the header or footer"), ids: [e.id] });
				const node = this.canvas.paper && this.canvas.paper.querySelector(`.fsp-el[data-id="${e.id}"] .fsp-c`);
				if (node && node.scrollHeight > node.parentNode.parentNode.clientHeight + 3) issues.push({ level: "warn", msg: __("Text in {0} is taller than its box", [this.describe(e)]), ids: [e.id], fix: () => { e.h = round(node.scrollHeight / this.canvas.scale + 0.5, 1); } });
			}
			const texty = els.filter((e) => !["shape", "line"].includes(e.type));
			for (let i = 0; i < texty.length; i++)
				for (let j = i + 1; j < texty.length; j++) {
					const a = texty[i], b = texty[j];
					const ox = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
					const oy = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
					if (ox > 1 && oy > 1 && !(a.visible_if || b.visible_if)) issues.push({ level: "warn", msg: __("{0} overlaps {1}", [this.describe(a), this.describe(b)]), ids: [a.id, b.id] });
				}
		}
		const d = new frappe.ui.Dialog({ title: __("Design check"), size: "large", fields: [{ fieldname: "out", fieldtype: "HTML" }] });
		const box = d.fields_dict.out.$wrapper[0];
		if (!issues.length) box.appendChild(h("div", { class: "fsp-check-ok" }, "✓ " + __("No problems found.")));
		const list = h("div", { class: "fsp-check-list" });
		for (const it of issues) {
			list.appendChild(
				h(
					"div",
					{ class: "fsp-check " + it.level },
					h("span", null, it.level === "error" ? "⛔ " : "⚠ ", it.msg),
					h(
						"span",
						null,
						it.ids ? h("button", { class: "btn btn-xs btn-default", onclick: () => { d.hide(); s.select(it.ids); } }, __("Show")) : null,
						it.section ? h("button", { class: "btn btn-xs btn-default", onclick: () => { d.hide(); s.activate("section", it.section); } }, __("Show")) : null,
						it.fix ? h("button", { class: "btn btn-xs btn-primary", onclick: (ev) => { it.fix(); ev.target.disabled = true; ev.target.textContent = __("Fixed"); s.commit("fix"); } }, __("Fix")) : null
					)
				)
			);
		}
		box.appendChild(list);
		d.set_primary_action(__("Auto-align everything"), () => {
			this.auto_align();
			d.hide();
		});
		d.show();
	}

	auto_align() {
		// snap edges to a 0.5 mm grid and line up left edges that are almost equal (per container)
		for (const c of this.store.containers()) {
			const els = (c.ref.elements || []).filter((e) => !e.locked);
			for (const e of els) {
				e.x = Math.round(e.x * 2) / 2;
				e.y = Math.round(e.y * 2) / 2;
				e.w = Math.max(0.5, Math.round(e.w * 2) / 2);
				e.h = Math.max(0.5, Math.round(e.h * 2) / 2);
			}
			const xs = els.map((e) => e.x).sort((a, b) => a - b);
			const anchors = [];
			for (const x of xs) if (!anchors.length || x - anchors[anchors.length - 1] > 1.5) anchors.push(x);
			for (const e of els) {
				const a = anchors.find((v) => Math.abs(v - e.x) <= 1.5);
				if (a !== undefined) e.x = a;
			}
		}
		this.store.commit("auto-align");
		frappe.show_alert({ message: __("Elements aligned"), indicator: "green" });
	}

	describe(e) {
		if (e.name) return `“${e.name}”`;
		if (e.type === "text") return `“${(e.props.text || "").slice(0, 24)}”`;
		if (e.type === "field") return `[${this.label_of(e.props.field)}]`;
		return e.type;
	}

	ai_dialog() {
		const d = new frappe.ui.Dialog({
			title: "✨ " + __("AI design assistant"),
			fields: [
				{ fieldname: "mode", fieldtype: "Select", label: __("What do you want?"), options: [__("Create a new layout from a description"), __("Suggest improvements to this design")].join("\n"), default: __("Create a new layout from a description") },
				{ fieldname: "prompt", fieldtype: "Small Text", label: __("Describe the design"), description: __("e.g. A clean modern invoice with a dark blue header band, logo on the left, item table with item code, description, qty, rate and amount, and bank details at the bottom.") },
			],
			primary_action_label: __("Go"),
			primary_action: async (v) => {
				d.hide();
				frappe.dom.freeze(__("Asking the AI assistant…"));
				try {
					if (v.mode === __("Suggest improvements to this design")) {
						const res = await frappe.xcall("fibersoft_smart_print.api.ai.suggest", { design: JSON.stringify(this.store.design), doctype: this.store.meta.doc_type, question: v.prompt || "" });
						frappe.dom.unfreeze();
						const dd = new frappe.ui.Dialog({ title: __("Suggestions"), fields: [{ fieldname: "h", fieldtype: "HTML", options: "<ul>" + res.suggestions.map((s) => `<li>${esc(s)}</li>`).join("") + "</ul>" }] });
						if (res.theme && Object.keys(res.theme).length) dd.set_primary_action(__("Apply suggested colours & fonts"), () => { Object.assign(this.store.design.theme, res.theme); this.store.commit("ai-theme"); dd.hide(); });
						dd.show();
					} else {
						const design = await frappe.xcall("fibersoft_smart_print.api.ai.generate_layout", { prompt: v.prompt || "", doctype: this.store.meta.doc_type, page: JSON.stringify(this.store.design.page) });
						frappe.dom.unfreeze();
						this.store.replace(design, "ai");
						frappe.show_alert({ message: __("AI layout applied. Use Undo to go back."), indicator: "green" });
					}
				} catch (e) {
					frappe.dom.unfreeze();
				}
			},
		});
		d.show();
	}
}

const BLOCK_NAME = (key) => ({ company_header: __("Company header"), bill_to: __("Bill to"), doc_details: __("Document details"), totals: __("Totals"), amount_words: __("Amount in words"), bank: __("Bank details"), payment: __("Payment information"), terms: __("Terms & conditions"), signatures: __("Signatures"), footer: __("Footer"), qr_verify: __("QR verification") }[key] || __("Block"));
