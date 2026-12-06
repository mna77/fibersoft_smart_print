// Left sidebar (library of things to add) and right sidebar (properties of the selection).
import { BLOCKS } from "./blocks";
import { render_inner, box_style } from "./render";
import { clone, content_width, esc, h, new_column, page_dims, round, resolve_color } from "./util";

export const FONTS = [
	["", __("Theme body font")],
	["@heading", __("Theme heading font")],
	["Helvetica, Arial, sans-serif", "Helvetica / Arial"],
	["Georgia, 'Times New Roman', serif", "Georgia"],
	["'Times New Roman', Times, serif", "Times New Roman"],
	["Verdana, Geneva, sans-serif", "Verdana"],
	["Tahoma, Geneva, sans-serif", "Tahoma"],
	["'Trebuchet MS', sans-serif", "Trebuchet MS"],
	["'Courier New', Courier, monospace", "Courier New"],
	["'Noto Sans', 'DejaVu Sans', sans-serif", "Noto Sans"],
	["'Noto Serif', 'DejaVu Serif', serif", "Noto Serif"],
	["'Noto Nastaliq Urdu', 'Noto Naskh Arabic', 'Jameel Noori Nastaleeq', serif", __("Urdu (Nastaliq)")],
	["'Noto Naskh Arabic', 'Noto Sans Arabic', serif", __("Arabic / Urdu (Naskh)")],
];

export const ELEMENT_TILES = [
	{ type: "text", label: __("Text"), glyph: "T", preset: { props: { text: __("Your text") } } },
	{ type: "text", label: __("Heading"), glyph: "H", preset: { props: { text: __("Heading") }, style: { font_size: 16, font_weight: "700", color: "@primary", font_family: "@heading" }, h: 9, w: 80 } },
	{ type: "text", label: __("Paragraph"), glyph: "¶", preset: { props: { text: __("Write a paragraph here. Use {fieldname} to print document data.") }, h: 16, w: 90 } },
	{ type: "field", label: __("Field"), glyph: "{ }", preset: { props: { field: "", show_label: true }, w: 70, h: 5.5 } },
	{ type: "image", label: __("Image"), glyph: "🖼", preset: { w: 40, h: 25 } },
	{ type: "logo", label: __("Company Logo"), glyph: "◆", preset: { props: { source: "company" }, w: 40, h: 18 } },
	{ type: "shape", label: __("Rectangle"), glyph: "▭", preset: { props: { shape: "rect" }, style: { bg: "#eef2f7", radius: 1.5 }, w: 50, h: 20 } },
	{ type: "shape", label: __("Ellipse"), glyph: "◯", preset: { props: { shape: "ellipse" }, style: { bg: "#eef2f7" }, w: 20, h: 20 } },
	{ type: "line", label: __("Line"), glyph: "―", preset: { props: { orientation: "h", thickness: 0.3 }, w: 80, h: 2 } },
	{ type: "line", label: __("Vertical Line"), glyph: "│", preset: { props: { orientation: "v", thickness: 0.3 }, w: 2, h: 30 } },
	{ type: "shape", label: __("Border Box"), glyph: "⬚", preset: { props: { shape: "rect" }, style: { border_width: 0.3, border_color: "@border", radius: 1 }, w: 80, h: 30 } },
	{ type: "qrcode", label: __("QR Code"), glyph: "▦", preset: { props: { value: "{name}" }, w: 22, h: 22 } },
	{ type: "barcode", label: __("Barcode"), glyph: "▮▯▮", preset: { props: { value: "{name}", show_text: true }, style: { font_size: 7 }, w: 55, h: 14 } },
	{ type: "page_number", label: __("Page Number"), glyph: "#", preset: { props: { format: "Page {page} of {total}" }, style: { font_size: 8, align: "right" }, w: 40, h: 5 } },
	{ type: "signature", label: __("Signature"), glyph: "✍", preset: { props: { label: __("Authorised Signatory"), show_line: true, image_height: 60 }, style: { align: "center", font_size: 8 }, w: 60, h: 20 } },
	{ type: "stamp", label: __("Stamp"), glyph: "◎", preset: { props: { fit: "contain" }, w: 30, h: 30, rotation: -8 } },
	{ type: "amount_words", label: __("Amount in Words"), glyph: "Aa", preset: { style: { italic: true }, w: 110, h: 9 } },
	{ type: "rich_text", label: __("Terms / Rich Text"), glyph: "≡", preset: { props: { field: "terms", text: "" }, style: { font_size: 8 }, w: 120, h: 25 } },
	{ type: "expression", label: __("Calculation"), glyph: "ƒ", preset: { props: { expr: "doc.grand_total - doc.outstanding_amount" }, style: { align: "right" }, w: 50, h: 6 } },
	{ type: "date_time", label: __("Print Date"), glyph: "◷", preset: { props: { what: "date" }, style: { font_size: 8 }, w: 40, h: 5 } },
	{ type: "icon", label: __("Icon"), glyph: "☎", preset: { props: { icon: "phone" }, w: 5, h: 5 } },
	{ type: "__table", label: __("Table"), glyph: "▤", preset: {} },
	{ type: "__section", label: __("Section"), glyph: "▬", preset: {} },
	{ type: "__watermark", label: __("Watermark"), glyph: "W", preset: {} },
];

export const ICONS = ["phone", "mail", "globe", "map-pin", "building", "user", "calendar", "check", "check-circle", "star", "truck", "credit-card", "bank", "file", "info", "alert", "hash", "package", "whatsapp", "clock", "tag", "arrow-right"];

const DATE_FORMATS = [["", __("System default")], ["dd-MM-yyyy", "31-12-2026"], ["dd/MM/yyyy", "31/12/2026"], ["MM/dd/yyyy", "12/31/2026"], ["yyyy-MM-dd", "2026-12-31"], ["dd MMM yyyy", "31 Dec 2026"], ["d MMMM yyyy", "31 December 2026"], ["MMMM d, yyyy", "December 31, 2026"], ["EEE, dd MMM yyyy", "Thu, 31 Dec 2026"]];
const FORMAT_TYPES = [["auto", __("Automatic")], ["currency", __("Currency")], ["number", __("Number")], ["integer", __("Whole number")], ["percent", __("Percent")], ["date", __("Date")], ["datetime", __("Date & time")], ["time", __("Time")], ["words", __("Amount in words")], ["upper", __("UPPERCASE")], ["lower", __("lowercase")], ["title", __("Title Case")], ["yesno", __("Yes / No")], ["text", __("Plain text")]];
const COND_PRESETS = [
	["", __("Always show")],
	["doc.docstatus == 0", __("Only on drafts")],
	["doc.docstatus == 1", __("Only when submitted")],
	["doc.docstatus == 2", __("Only when cancelled")],
	["doc.outstanding_amount > 0", __("Only when an amount is outstanding")],
	["not doc.outstanding_amount", __("Only when fully paid")],
	["doc.discount_amount", __("Only when there is a discount")],
	["doc.taxes", __("Only when there are taxes")],
	["doc.currency != 'PKR'", __("Only for foreign currency")],
];

// ======================================================================= form controls

function row(label, ...controls) {
	return h("div", { class: "fsp-prop-row" }, h("label", null, label), h("div", { class: "fsp-prop-ctl" }, ...controls));
}

function group(title, open, ...children) {
	const g = h("details", { class: "fsp-group", open: open ? true : undefined }, h("summary", null, title));
	children.flat().filter(Boolean).forEach((c) => g.appendChild(c));
	return g;
}

export class Controls {
	constructor(studio) {
		this.studio = studio;
		this.store = studio.store;
	}

	_commit(reason = "prop") {
		this.store.commit(reason);
	}

	num(get, set, opts = {}) {
		const inp = h("input", { type: "number", class: "form-control input-xs", step: opts.step || 0.5, min: opts.min, max: opts.max });
		const cur = get();
		inp.value = cur === null || cur === undefined || cur === "" ? "" : round(cur, 3);
		inp.addEventListener("change", () => {
			const v = inp.value === "" ? opts.empty ?? 0 : parseFloat(inp.value);
			set(isNaN(v) ? 0 : v);
			this._commit();
		});
		inp.addEventListener("keydown", (e) => e.stopPropagation());
		return inp;
	}

	txt(get, set, opts = {}) {
		const inp = h(opts.area ? "textarea" : "input", { class: "form-control input-xs" + (opts.mono ? " fsp-mono" : ""), placeholder: opts.placeholder || "", rows: opts.rows || 3 });
		inp.value = get() || "";
		inp.addEventListener("change", () => {
			set(inp.value);
			this._commit();
		});
		inp.addEventListener("keydown", (e) => e.stopPropagation());
		return inp;
	}

	sel(get, set, options) {
		const s = h("select", { class: "form-control input-xs" });
		for (const o of options) {
			if (o && o.group) {
				const og = h("optgroup", { label: o.group });
				for (const [v, l] of o.options) og.appendChild(h("option", { value: v }, l));
				s.appendChild(og);
			} else {
				const [v, l] = Array.isArray(o) ? o : [o, o];
				s.appendChild(h("option", { value: v }, l));
			}
		}
		s.value = get() ?? "";
		if (s.value !== String(get() ?? "") && get()) s.appendChild(h("option", { value: get(), selected: true }, get()));
		s.addEventListener("change", () => {
			set(s.value);
			this._commit();
		});
		return s;
	}

	chk(get, set, label) {
		const c = h("input", { type: "checkbox" });
		c.checked = !!get();
		c.addEventListener("change", () => {
			set(c.checked);
			this._commit();
		});
		return h("label", { class: "fsp-chk" }, c, " ", label || "");
	}

	color(get, set, allow_empty = true) {
		const theme = this.studio.theme();
		const v = get() || "";
		const picker = h("input", { type: "color", class: "fsp-color" });
		picker.value = /^#[0-9a-f]{6}$/i.test(resolve_color(v, theme)) ? resolve_color(v, theme) : "#000000";
		const tokens = [["", allow_empty ? __("None") : __("Default")], ["@primary", __("Theme: primary")], ["@accent", __("Theme: accent")], ["@text", __("Theme: text")], ["@muted", __("Theme: muted")], ["@border", __("Theme: border")], ["@header_bg", __("Theme: table header")], ["@zebra", __("Theme: alternate row")], ["#ffffff", __("White")], ["#000000", __("Black")]];
		const s = h("select", { class: "form-control input-xs fsp-color-sel" });
		for (const [tv, tl] of tokens) s.appendChild(h("option", { value: tv }, tl));
		if (v && !tokens.find((t) => t[0] === v)) s.appendChild(h("option", { value: v }, v));
		s.value = v;
		picker.addEventListener("change", () => {
			set(picker.value);
			this._commit();
		});
		s.addEventListener("change", () => {
			set(s.value);
			this._commit();
		});
		return h("div", { class: "fsp-color-wrap" }, picker, s);
	}

	seg(get, set, options) {
		const wrap = h("div", { class: "btn-group fsp-seg" });
		for (const [v, label, title] of options) {
			const b = h("button", { class: "btn btn-xs " + (get() === v ? "btn-primary" : "btn-default"), title: title || "", html: label });
			b.addEventListener("click", () => {
				set(v);
				this._commit();
			});
			wrap.appendChild(b);
		}
		return wrap;
	}

	field_picker(get, set, opts = {}) {
		const studio = this.studio;
		const options = [["", __("— choose —")]];
		const f = studio.fields;
		if (f) {
			if (opts.table) {
				const t = f.tables.find((x) => x.fieldname === opts.table);
				if (t) options.push({ group: t.label, options: t.fields.map((x) => [x.path, `${x.label} (${x.path})`]) });
				options.push({ group: __("Document"), options: f.fields.map((x) => ["doc." + x.path, x.label]) });
			} else {
				const filt = (list) => (opts.types ? list.filter((x) => opts.types.includes(x.fieldtype)) : list);
				options.push({ group: __("Document"), options: filt(f.fields).map((x) => [x.path, `${x.label}${x.custom ? " ★" : ""}`]) });
				if (f.company.length) options.push({ group: __("Company"), options: filt(f.company).map((x) => [x.path, x.label]) });
				if (f.bank.length && !opts.types) options.push({ group: __("Bank"), options: f.bank.map((x) => [x.path, x.label]) });
				if (!opts.types) options.push({ group: __("Special"), options: f.special.map((x) => [x.path, x.label]) });
				const linked = Object.entries(studio.link_cache || {});
				for (const [lf, fields] of linked) options.push({ group: __("Linked: {0}", [lf]), options: fields.map((x) => [lf + "." + x.path, x.label]) });
			}
		}
		return this.sel(get, set, options);
	}

	token_inserter(target_get, target_set, table) {
		const s = this.field_picker(() => "", (v) => {
			if (!v) return;
			target_set((target_get() || "") + `{${v}}`);
		}, { table });
		s.title = __("Insert a field into the text");
		s.classList.add("fsp-token-picker");
		s.options[0].text = __("+ Insert field…");
		return s;
	}

	condition(get, set) {
		const wrap = h("div", { class: "fsp-cond" });
		wrap.appendChild(this.sel(() => (COND_PRESETS.find((p) => p[0] === get()) ? get() : "__custom"), (v) => v !== "__custom" && set(v), [...COND_PRESETS, ["__custom", __("Custom expression…")]]));
		wrap.appendChild(this.txt(get, set, { placeholder: "doc.grand_total > 0", mono: true }));
		wrap.appendChild(h("div", { class: "fsp-help" }, __("Python-style expression using doc (and row inside tables). Evaluated safely on the server.")));
		return wrap;
	}

	format(fmt, opts = {}) {
		const f = fmt;
		return [
			row(__("Format"), this.sel(() => f.type || "auto", (v) => (f.type = v), FORMAT_TYPES)),
			row(__("Decimals"), this.num(() => f.decimals, (v) => (f.decimals = v === "" ? null : v), { step: 1, min: 0, max: 9, empty: null })),
			["date", "datetime", "auto"].includes(f.type || "auto") ? row(__("Date format"), this.sel(() => f.date_format || "", (v) => (f.date_format = v), DATE_FORMATS)) : null,
			row(__("Prefix / Suffix"), h("div", { class: "fsp-two" }, this.txt(() => f.prefix, (v) => (f.prefix = v)), this.txt(() => f.suffix, (v) => (f.suffix = v)))),
			row("", this.chk(() => f.hide_zero, (v) => (f.hide_zero = v), __("Hide when zero"))),
		];
	}

	asset_picker(get, set, type) {
		const wrap = h("div", { class: "fsp-asset-pick" });
		const prev = h("div", { class: "fsp-asset-prev" });
		if (get()) prev.style.backgroundImage = `url('${encodeURI(get())}')`;
		wrap.appendChild(prev);
		wrap.appendChild(
			h("button", { class: "btn btn-xs btn-default", onclick: () => this.studio.pick_asset(type, (url) => { set(url); this._commit(); }) }, __("Choose…"))
		);
		if (get()) wrap.appendChild(h("button", { class: "btn btn-xs btn-link", onclick: () => { set(""); this._commit(); } }, __("Remove")));
		return wrap;
	}
}

// ======================================================================= properties panel

export function render_properties(studio, root) {
	const store = studio.store;
	const C = new Controls(studio);
	root.innerHTML = "";
	const sel = store.selected();
	if (sel.length) return element_props(studio, C, root, sel);
	if (store.active && store.active.kind === "section") {
		const s = store.section(store.active.id);
		if (s) return section_props(studio, C, root, s);
	}
	if (store.active && store.active.kind === "band") return band_props(studio, C, root, store.active.id);
	return document_props(studio, C, root);
}

const TYPE_LABEL = () => Object.fromEntries(ELEMENT_TILES.filter((t) => !t.type.startsWith("__")).map((t) => [t.type, t.label]));

function element_props(studio, C, root, sel) {
	const store = studio.store;
	const e = sel[0];
	const multi = sel.length > 1;
	const all = (fn) => (v) => sel.forEach((x) => fn(x, v));
	const title = multi ? __("{0} elements selected", [sel.length]) : TYPE_LABEL()[e.type] || e.type;
	root.appendChild(
		h(
			"div",
			{ class: "fsp-prop-head" },
			h("b", null, title),
			h(
				"span",
				{ class: "fsp-prop-actions" },
				h("button", { class: "btn btn-xs btn-default", title: __("Duplicate (Ctrl+D)"), onclick: () => store.duplicate_selected() }, "⧉"),
				h("button", { class: "btn btn-xs btn-default", title: __("Lock / unlock (Ctrl+L)"), onclick: () => studio.toggle_lock() }, e.locked ? "🔒" : "🔓"),
				h("button", { class: "btn btn-xs btn-danger", title: __("Delete (Del)"), onclick: () => store.remove_selected() }, "✕")
			)
		)
	);

	if (multi) {
		root.appendChild(
			group(
				__("Arrange"),
				true,
				h(
					"div",
					{ class: "fsp-align-grid" },
					...[
						["left", "⇤", __("Align left")], ["hcenter", "↔", __("Align centres")], ["right", "⇥", __("Align right")],
						["top", "⤒", __("Align top")], ["vcenter", "↕", __("Align middles")], ["bottom", "⤓", __("Align bottom")],
						["dist_h", "⋯", __("Distribute horizontally")], ["dist_v", "⋮", __("Distribute vertically")],
						["same_w", "W=", __("Same width")], ["same_h", "H=", __("Same height")],
					].map(([k, g, t]) => h("button", { class: "btn btn-xs btn-default", title: t, onclick: () => studio.align(k) }, g))
				),
				row("", h("button", { class: "btn btn-xs btn-default", onclick: () => store.group_selected() }, __("Group")), " ", h("button", { class: "btn btn-xs btn-default", onclick: () => store.ungroup_selected() }, __("Ungroup")))
			)
		);
	} else {
		root.appendChild(row(__("Name"), C.txt(() => e.name, (v) => (e.name = v), { placeholder: __("optional, shown in Layers") })));
		root.appendChild(group(__("Content"), true, content_controls(studio, C, e)));
	}

	if (!multi) {
		root.appendChild(
			group(
				__("Position & size (mm)"),
				true,
				h(
					"div",
					{ class: "fsp-grid4" },
					h("label", null, "X"), C.num(() => e.x, (v) => (e.x = v)),
					h("label", null, "Y"), C.num(() => e.y, (v) => (e.y = v)),
					h("label", null, "W"), C.num(() => e.w, (v) => (e.w = Math.max(0.5, v))),
					h("label", null, "H"), C.num(() => e.h, (v) => (e.h = Math.max(0.3, v)))
				),
				row(__("Rotation °"), C.num(() => e.rotation, (v) => (e.rotation = v), { step: 1, min: -360, max: 360 })),
				row("", C.chk(() => e.locked, (v) => (e.locked = v), __("Locked")), " ", C.chk(() => e.hidden, (v) => (e.hidden = v), __("Hidden in print")))
			)
		);
	}

	const texty = ["text", "field", "amount_words", "expression", "page_number", "rich_text", "date_time", "signature", "barcode"];
	if (sel.some((x) => texty.includes(x.type))) {
		const st = e.style;
		const fonts = [...FONTS, ...(studio.boot.fonts || []).map((f) => [`'${f.family}'`, f.family + " ★"])];
		root.appendChild(
			group(
				__("Typography"),
				true,
				row(__("Font"), C.sel(() => st.font_family, all((x, v) => { x.style.font_family = v; studio.ensure_font(v); }), fonts)),
				row(
					__("Size / weight"),
					h(
						"div",
						{ class: "fsp-two" },
						C.num(() => st.font_size, all((x, v) => (x.style.font_size = v)), { step: 0.5, min: 3 }),
						C.sel(() => st.font_weight, all((x, v) => (x.style.font_weight = v)), [["300", __("Light")], ["400", __("Regular")], ["500", __("Medium")], ["600", __("Semi-bold")], ["700", __("Bold")], ["800", __("Extra bold")]])
					)
				),
				row(__("Colour"), C.color(() => st.color, all((x, v) => (x.style.color = v || "@text")), false)),
				row(__("Align"), C.seg(() => st.align, all((x, v) => (x.style.align = v)), [["left", "⯇", __("Left")], ["center", "≡", __("Centre")], ["right", "⯈", __("Right")], ["justify", "☰", __("Justify")]])),
				row(__("Vertical"), C.seg(() => st.valign, all((x, v) => (x.style.valign = v)), [["top", "⤒", __("Top")], ["middle", "↕", __("Middle")], ["bottom", "⤓", __("Bottom")]])),
				row(
					__("Line height / spacing"),
					h("div", { class: "fsp-two" }, C.num(() => st.line_height, all((x, v) => (x.style.line_height = v)), { step: 0.05, min: 0.6 }), C.num(() => st.letter_spacing, all((x, v) => (x.style.letter_spacing = v)), { step: 0.1 }))
				),
				row(
					__("Style"),
					C.seg(() => (st.italic ? "i" : ""), all((x, v) => (x.style.italic = v === "i" ? !x.style.italic : x.style.italic)), [["i", "<i>I</i>", __("Italic")]]),
					C.sel(() => st.decoration, all((x, v) => (x.style.decoration = v)), [["none", __("No decoration")], ["underline", __("Underline")], ["line-through", __("Strike-through")], ["overline", __("Overline")]]),
					C.sel(() => st.transform, all((x, v) => (x.style.transform = v)), [["none", __("Normal case")], ["uppercase", __("UPPERCASE")], ["lowercase", __("lowercase")], ["capitalize", __("Capitalise")]])
				)
			)
		);
	}

	const st = e.style;
	root.appendChild(
		group(
			__("Fill & border"),
			!multi && ["shape"].includes(e.type),
			row(__("Background"), C.color(() => st.bg, all((x, v) => (x.style.bg = v)))),
			row(
				__("Border"),
				h(
					"div",
					{ class: "fsp-two" },
					C.num(() => st.border_width, all((x, v) => (x.style.border_width = v)), { step: 0.1, min: 0 }),
					C.sel(() => st.border_style, all((x, v) => (x.style.border_style = v)), [["solid", __("Solid")], ["dashed", __("Dashed")], ["dotted", __("Dotted")], ["double", __("Double")]])
				)
			),
			row(__("Border colour"), C.color(() => st.border_color, all((x, v) => (x.style.border_color = v || "@border")), false)),
			row(__("Border sides"), C.sel(() => st.border_sides, all((x, v) => (x.style.border_sides = v)), [["all", __("All sides")], ["top", __("Top")], ["bottom", __("Bottom")], ["left", __("Left")], ["right", __("Right")], ["top-bottom", __("Top & bottom")], ["left-right", __("Left & right")]])),
			row(__("Radius / padding"), h("div", { class: "fsp-two" }, C.num(() => st.radius, all((x, v) => (x.style.radius = v)), { step: 0.5, min: 0 }), C.num(() => st.padding, all((x, v) => (x.style.padding = v)), { step: 0.5, min: 0 }))),
			row(__("Opacity"), C.num(() => st.opacity, all((x, v) => (x.style.opacity = Math.min(1, Math.max(0, v)))), { step: 0.05, min: 0, max: 1 })),
			row("", C.chk(() => st.shadow, all((x, v) => (x.style.shadow = v)), __("Shadow")), " ", C.chk(() => st.overflow === "hidden", all((x, v) => (x.style.overflow = v ? "hidden" : "visible")), __("Clip overflowing content")))
		)
	);

	if (!multi) {
		root.appendChild(group(__("Show only when…"), !!e.visible_if, C.condition(() => e.visible_if, (v) => (e.visible_if = v))));
	}
}

function content_controls(studio, C, e) {
	const p = e.props;
	const out = [];
	switch (e.type) {
		case "text":
			out.push(C.txt(() => p.text, (v) => (p.text = v), { area: true, rows: 4 }));
			out.push(C.token_inserter(() => p.text, (v) => { p.text = v; C._commit(); }));
			out.push(h("div", { class: "fsp-help" }, __("Tip: double-click the text on the canvas to edit it. Use {field|date:dd MMM yyyy} or {field|currency} to format.")));
			break;
		case "rich_text":
			out.push(row(__("From field"), C.field_picker(() => p.field, (v) => (p.field = v), { types: ["Text Editor", "Small Text", "Text", "Long Text", "HTML Editor", "Markdown Editor"] })));
			out.push(row(__("Or fixed text (HTML allowed)"), C.txt(() => p.text, (v) => (p.text = v), { area: true, rows: 5 })));
			break;
		case "field":
			out.push(row(__("Field"), C.field_picker(() => p.field, (v) => (p.field = v))));
			out.push(row("", C.chk(() => p.show_label, (v) => (p.show_label = v), __("Show label"))));
			if (p.show_label) {
				out.push(row(__("Label"), C.txt(() => p.label, (v) => (p.label = v), { placeholder: studio.label_of(p.field) })));
				out.push(row(__("Label position"), C.seg(() => p.label_position, (v) => (p.label_position = v), [["left", __("Left")], ["top", __("Above")]])));
				if (p.label_position !== "top") out.push(row(__("Label width (mm)"), C.num(() => p.label_width, (v) => (p.label_width = v))));
				out.push(row(__("Label colour"), C.color(() => p.label_color, (v) => (p.label_color = v || "@muted"), false)));
			}
			out.push(group(__("Number / date format"), false, C.format(p.format)));
			out.push(row("", C.chk(() => p.hide_if_empty, (v) => (p.hide_if_empty = v), __("Hide when empty"))));
			out.push(row(__("Text when empty"), C.txt(() => p.empty_text, (v) => (p.empty_text = v))));
			break;
		case "amount_words":
			out.push(row(__("Amount field"), C.field_picker(() => p.field, (v) => (p.field = v), { types: ["Currency", "Float"] })));
			out.push(h("div", { class: "fsp-help" }, __("Leave empty to use the document's grand total.")));
			out.push(row(__("Prefix"), C.txt(() => p.prefix, (v) => (p.prefix = v))));
			break;
		case "expression":
			out.push(row(__("Expression"), C.txt(() => p.expr, (v) => (p.expr = v), { area: true, rows: 3, mono: true })));
			out.push(h("div", { class: "fsp-help" }, __("Examples: doc.grand_total - doc.outstanding_amount · sum(r.qty for r in doc.items) · round(doc.total * 0.18, 2)")));
			out.push(row(__("Prefix"), C.txt(() => p.prefix, (v) => (p.prefix = v))));
			out.push(group(__("Format"), true, C.format(p.format)));
			out.push(row("", C.chk(() => p.hide_if_empty, (v) => (p.hide_if_empty = v), __("Hide when empty"))));
			break;
		case "date_time":
			out.push(row(__("Show"), C.sel(() => p.what, (v) => (p.what = v), [["date", __("Date")], ["datetime", __("Date & time")], ["time", __("Time")]])));
			out.push(row(__("Date format"), C.sel(() => p.date_format, (v) => (p.date_format = v), DATE_FORMATS)));
			out.push(row(__("Prefix"), C.txt(() => p.prefix, (v) => (p.prefix = v), { placeholder: __("Printed on ") })));
			break;
		case "image":
			out.push(row(__("Image"), C.asset_picker(() => p.src, (v) => (p.src = v), "Image")));
			out.push(row(__("Or from field"), C.field_picker(() => p.field, (v) => (p.field = v), { types: ["Attach Image", "Attach", "Data"] })));
			out.push(fit_controls(C, p));
			break;
		case "logo":
			out.push(row(__("Source"), C.sel(() => p.source, (v) => (p.source = v), [["company", __("Company logo")], ["letter_head", __("Letter head image")], ["custom", __("Uploaded image")]])));
			if (p.source === "custom") out.push(row(__("Image"), C.asset_picker(() => p.src, (v) => (p.src = v), "Logo")));
			out.push(fit_controls(C, p));
			break;
		case "stamp":
			out.push(row(__("Stamp image"), C.asset_picker(() => p.src, (v) => (p.src = v), "Stamp")));
			out.push(h("div", { class: "fsp-help" }, __("Use rotation and opacity below for a realistic stamp.")));
			break;
		case "signature":
			out.push(row(__("Signature image"), C.asset_picker(() => p.src, (v) => (p.src = v), "Signature")));
			out.push(row(__("Caption"), C.txt(() => p.label, (v) => (p.label = v))));
			out.push(row(__("Second line"), C.txt(() => p.sub_label, (v) => (p.sub_label = v), { placeholder: "{owner}" })));
			out.push(row(__("Image height %"), C.num(() => p.image_height, (v) => (p.image_height = v), { step: 5, min: 0, max: 100 })));
			out.push(row("", C.chk(() => p.show_line !== false, (v) => (p.show_line = v), __("Signature line"))));
			break;
		case "shape":
			out.push(row(__("Shape"), C.seg(() => p.shape, (v) => (p.shape = v), [["rect", "▭ " + __("Rectangle")], ["ellipse", "◯ " + __("Ellipse")]])));
			break;
		case "line":
			out.push(row(__("Direction"), C.seg(() => p.orientation, (v) => { p.orientation = v; if (v === "v" && e.h < 5) [e.w, e.h] = [2, Math.max(e.w, 10)]; if (v === "h" && e.w < 5) [e.w, e.h] = [Math.max(e.h, 10), 2]; }, [["h", "― " + __("Horizontal")], ["v", "│ " + __("Vertical")]])));
			out.push(row(__("Thickness (mm)"), C.num(() => p.thickness, (v) => (p.thickness = v), { step: 0.1, min: 0.05 })));
			out.push(row(__("Style"), C.sel(() => p.line_style, (v) => (p.line_style = v), [["solid", __("Solid")], ["dashed", __("Dashed")], ["dotted", __("Dotted")], ["double", __("Double")]])));
			out.push(row(__("Colour"), C.color(() => p.color, (v) => (p.color = v || "@border"), false)));
			break;
		case "qrcode":
		case "barcode":
			out.push(row(__("Value"), C.txt(() => p.value, (v) => (p.value = v), { placeholder: "{name}" })));
			out.push(C.token_inserter(() => p.value, (v) => { p.value = v; C._commit(); }));
			if (e.type === "barcode") out.push(row("", C.chk(() => p.show_text, (v) => (p.show_text = v), __("Print the value under the bars"))));
			out.push(row(__("Colour"), C.color(() => p.color, (v) => (p.color = v || "#000000"), false)));
			out.push(h("div", { class: "fsp-help" }, e.type === "barcode" ? __("Code 128 barcode, generated on the server.") : __("QR code, generated on the server.")));
			break;
		case "page_number":
			out.push(row(__("Format"), C.txt(() => p.format, (v) => (p.format = v), { placeholder: "Page {page} of {total}" })));
			out.push(h("div", { class: "fsp-help" }, __("Page numbers are filled in the PDF when placed in the header or footer.")));
			break;
		case "icon": {
			const grid = h("div", { class: "fsp-icon-grid" });
			for (const name of ICONS) {
				grid.appendChild(h("button", { class: "btn btn-xs " + (p.icon === name ? "btn-primary" : "btn-default"), title: name, onclick: () => { p.icon = name; C._commit(); } }, name));
			}
			out.push(grid);
			out.push(row(__("Colour"), C.color(() => p.color, (v) => (p.color = v || "@primary"), false)));
			break;
		}
	}
	return out;
}

function fit_controls(C, p) {
	return h(
		"div",
		null,
		row(__("Fit"), C.seg(() => p.fit, (v) => (p.fit = v), [["contain", __("Fit")], ["cover", __("Fill")], ["fill", __("Stretch")]])),
		row(__("Position"), C.sel(() => p.position, (v) => (p.position = v), [["center", __("Centre")], ["left", __("Left")], ["right", __("Right")], ["top", __("Top")], ["bottom", __("Bottom")]]))
	);
}

// ----------------------------------------------------------------------- sections

function section_props(studio, C, root, s) {
	const store = studio.store;
	root.appendChild(
		h(
			"div",
			{ class: "fsp-prop-head" },
			h("b", null, s.type === "table" ? __("Table section") : s.type === "page_break" ? __("Page break") : __("Section")),
			h(
				"span",
				{ class: "fsp-prop-actions" },
				h("button", { class: "btn btn-xs btn-default", title: __("Move up"), onclick: () => store.move_section(s.id, -1) }, "▲"),
				h("button", { class: "btn btn-xs btn-default", title: __("Move down"), onclick: () => store.move_section(s.id, 1) }, "▼"),
				h("button", { class: "btn btn-xs btn-default", title: __("Duplicate"), onclick: () => studio.duplicate_section(s.id) }, "⧉"),
				h("button", { class: "btn btn-xs btn-danger", title: __("Delete"), onclick: () => studio.delete_section(s.id) }, "✕")
			)
		)
	);
	root.appendChild(row(__("Name"), C.txt(() => s.name, (v) => (s.name = v))));
	if (s.type === "free") {
		root.appendChild(row(__("Height (mm)"), C.num(() => s.height, (v) => (s.height = Math.max(1, v)))));
	}
	if (s.type === "table") table_props(studio, C, root, s);
	if (s.type !== "page_break") {
		root.appendChild(
			group(
				__("Spacing & page flow"),
				s.type !== "table",
				row(__("Space above / below"), h("div", { class: "fsp-two" }, C.num(() => s.margin_top, (v) => (s.margin_top = v)), C.num(() => s.margin_bottom, (v) => (s.margin_bottom = v)))),
				row(__("Background"), C.color(() => s.bg, (v) => (s.bg = v))),
				row("", C.chk(() => s.page_break_before, (v) => (s.page_break_before = v), __("Start on a new page"))),
				s.type === "free" ? row("", C.chk(() => s.keep_together, (v) => (s.keep_together = v), __("Keep on one page"))) : null,
				s.type === "free" ? row("", C.chk(() => s.collapse_empty, (v) => (s.collapse_empty = v), __("Remove space of hidden elements"))) : null
			)
		);
	}
	root.appendChild(group(__("Show this section only when…"), !!s.visible_if, C.condition(() => s.visible_if, (v) => (s.visible_if = v))));
}

function table_props(studio, C, root, s) {
	const t = s.table;
	const f = studio.fields || { tables: [] };
	const sources = f.tables.map((x) => [x.fieldname, x.label + (x.virtual ? " ✦" : "")]);
	root.appendChild(
		row(
			__("Print rows from"),
			C.sel(() => t.source, (v) => {
				const changed = v !== t.source;
				t.source = v;
				if (changed && v && !t.columns.length) studio.auto_columns(t);
			}, [["", __("— choose a table —")], ...sources])
		)
	);
	if (!t.source) return;

	// columns list
	const list = h("div", { class: "fsp-cols" });
	const child = f.tables.find((x) => x.fieldname === t.source);
	t.columns.forEach((col, idx) => {
		const open = studio.focused_column === col.id;
		const item = h("div", { class: "fsp-col" + (open ? " open" : ""), draggable: "true", dataset: { idx } });
		const head = h(
			"div",
			{ class: "fsp-col-head" },
			h("span", { class: "fsp-drag", title: __("Drag to reorder") }, "⠿"),
			h("span", { class: "fsp-col-name" }, col.label || (col.type === "serial" ? "#" : studio.label_of(col.field, t.source)) || __("(column)")),
			h("span", { class: "fsp-col-w" }, round(col.width, 1)),
			h("a", { title: __("Remove column"), onclick: (e) => { e.stopPropagation(); t.columns.splice(idx, 1); C._commit(); } }, "✕")
		);
		head.addEventListener("click", () => {
			studio.focused_column = open ? null : col.id;
			studio.refresh_properties();
		});
		item.appendChild(head);
		if (open) item.appendChild(column_editor(studio, C, t, col, child));
		item.addEventListener("dragstart", (ev) => {
			ev.dataTransfer.setData("text/fsp-col", String(idx));
			item.classList.add("dragging");
		});
		item.addEventListener("dragover", (ev) => {
			if (ev.dataTransfer.types.includes("text/fsp-col")) {
				ev.preventDefault();
				item.classList.add("over");
			}
		});
		item.addEventListener("dragleave", () => item.classList.remove("over"));
		item.addEventListener("drop", (ev) => {
			const from = parseInt(ev.dataTransfer.getData("text/fsp-col"));
			if (isNaN(from)) return;
			ev.preventDefault();
			const [moved] = t.columns.splice(from, 1);
			t.columns.splice(idx, 0, moved);
			C._commit();
		});
		list.appendChild(item);
	});
	root.appendChild(group(__("Columns"), true, list,
		h("div", { class: "fsp-col-add" },
			C.sel(() => "", (v) => {
				if (!v) return;
				if (v === "__serial") t.columns.push(new_column({ type: "serial", label: "#", width: 5, align: "center" }));
				else if (v === "__template") t.columns.push(new_column({ type: "template", label: __("Item"), template: "{item_code}\n{item_name}", width: 30 }));
				else if (v === "__expr") t.columns.push(new_column({ type: "expression", label: __("Calculated"), expr: "row.qty * row.rate", width: 14, align: "right" }));
				else {
					const fd = child && child.fields.find((x) => x.path === v);
					const num = fd && ["Currency", "Float", "Int", "Percent"].includes(fd.fieldtype);
					t.columns.push(new_column({ field: v, label: fd ? fd.label : v, width: num ? 13 : 22, align: num ? "right" : "left", type: fd && fd.fieldtype === "Attach Image" ? "image" : "field" }));
				}
			}, [["", __("+ Add column…")], ["__serial", __("Row number (#)")], ["__template", __("Combined text (several fields)")], ["__expr", __("Calculation")], { group: __("Fields"), options: (child ? child.fields : []).map((x) => [x.path, `${x.label}${x.custom ? " ★" : ""}`]) }]),
			h("button", { class: "btn btn-xs btn-default", title: __("Make widths add up to 100"), onclick: () => { const tot = t.columns.reduce((a, c) => a + c.width, 0) || 1; t.columns.forEach((c) => (c.width = round((c.width * 100) / tot, 1))); C._commit(); } }, __("Balance widths"))
		)
	));

	root.appendChild(
		group(
			__("Table style"),
			false,
			row(__("Borders"), C.sel(() => t.border, (v) => (t.border = v), [["horizontal", __("Row lines")], ["grid", __("Full grid")], ["header", __("Header line only")], ["outer", __("Outer border")], ["none", __("None")]])),
			row(__("Border width / colour"), h("div", { class: "fsp-two" }, C.num(() => t.border_width, (v) => (t.border_width = v), { step: 0.1, min: 0 }), C.color(() => t.border_color, (v) => (t.border_color = v || "@border"), false))),
			row(__("Font size / cell padding"), h("div", { class: "fsp-two" }, C.num(() => t.font_size, (v) => (t.font_size = v), { step: 0.5 }), C.num(() => t.cell_padding, (v) => (t.cell_padding = v), { step: 0.2, min: 0 }))),
			row(__("Font"), C.sel(() => t.font_family, (v) => (t.font_family = v), FONTS)),
			row(__("Header background"), C.color(() => t.header_bg, (v) => (t.header_bg = v))),
			row(__("Header text"), C.color(() => t.header_color, (v) => (t.header_color = v || "@text"), false)),
			row(__("Header size / weight"), h("div", { class: "fsp-two" }, C.num(() => t.header_font_size, (v) => (t.header_font_size = v), { step: 0.5, min: 0 }), C.sel(() => t.header_weight, (v) => (t.header_weight = v), [["400", __("Regular")], ["500", __("Medium")], ["600", __("Semi-bold")], ["700", __("Bold")]]))),
			row("", C.chk(() => t.zebra, (v) => (t.zebra = v), __("Alternate row colour"))),
			t.zebra ? row(__("Alternate colour"), C.color(() => t.zebra_color, (v) => (t.zebra_color = v || "@zebra"), false)) : null
		)
	);
	root.appendChild(
		group(
			__("Rows, totals & pages"),
			false,
			row("", C.chk(() => t.show_header, (v) => (t.show_header = v), __("Show header row"))),
			row("", C.chk(() => t.repeat_header, (v) => (t.repeat_header = v), __("Repeat header on every page"))),
			row("", C.chk(() => t.avoid_row_split, (v) => (t.avoid_row_split = v), __("Do not split a row across pages"))),
			row("", C.chk(() => t.hide_empty_rows, (v) => (t.hide_empty_rows = v), __("Hide empty rows"))),
			row("", C.chk(() => t.show_totals, (v) => (t.show_totals = v), __("Totals row (set 'Total' on columns)"))),
			t.show_totals ? row(__("Totals label"), C.txt(() => t.totals_label, (v) => (t.totals_label = v))) : null,
			t.show_totals ? row(__("Totals background"), C.color(() => t.totals_bg, (v) => (t.totals_bg = v))) : null,
			row(__("Text when no rows"), C.txt(() => t.empty_text, (v) => (t.empty_text = v))),
			row(__("Only print rows where"), C.txt(() => t.row_filter, (v) => (t.row_filter = v), { placeholder: "row.qty > 0", mono: true }))
		)
	);
}

function column_editor(studio, C, t, col, child) {
	const box = h("div", { class: "fsp-col-body" });
	box.appendChild(row(__("Heading"), C.txt(() => col.label, (v) => (col.label = v))));
	box.appendChild(row(__("Type"), C.sel(() => col.type, (v) => (col.type = v), [["field", __("Field")], ["serial", __("Row number")], ["template", __("Combined text")], ["expression", __("Calculation")], ["image", __("Image")]])));
	if (col.type === "field" || col.type === "image") box.appendChild(row(__("Field"), C.field_picker(() => col.field, (v) => (col.field = v), { table: t.source })));
	if (col.type === "template") {
		box.appendChild(C.txt(() => col.template, (v) => (col.template = v), { area: true, rows: 3 }));
		box.appendChild(C.token_inserter(() => col.template, (v) => { col.template = v; C._commit(); }, t.source));
	}
	if (col.type === "expression") box.appendChild(row(__("Expression"), C.txt(() => col.expr, (v) => (col.expr = v), { mono: true, placeholder: "row.qty * row.rate" })));
	if (col.type === "image") box.appendChild(row(__("Max image height (mm)"), C.num(() => col.image_height, (v) => (col.image_height = v))));
	box.appendChild(row(__("Width (relative)"), C.num(() => col.width, (v) => (col.width = Math.max(1, v)), { step: 1, min: 1 })));
	box.appendChild(row(__("Align"), C.seg(() => col.align, (v) => (col.align = v), [["left", "⯇"], ["center", "≡"], ["right", "⯈"]])));
	box.appendChild(row(__("Total"), C.sel(() => col.total, (v) => (col.total = v), [["none", __("No total")], ["sum", __("Sum")], ["count", __("Count")], ["avg", __("Average")]])));
	box.appendChild(row("", C.chk(() => col.bold, (v) => (col.bold = v), __("Bold")), " ", C.chk(() => col.wrap, (v) => (col.wrap = v), __("Wrap text")), " ", C.chk(() => col.hide_if_empty, (v) => (col.hide_if_empty = v), __("Hide if empty in all rows"))));
	if (col.type !== "serial" && col.type !== "image") box.appendChild(group(__("Format"), false, C.format(col.format)));
	box.appendChild(group(__("Show column only when…"), !!col.visible_if, C.condition(() => col.visible_if, (v) => (col.visible_if = v))));
	return box;
}

// ----------------------------------------------------------------------- bands

function band_props(studio, C, root, key) {
	const d = studio.store.design;
	const band = key.startsWith("header") ? d.header : d.footer;
	const name = key.startsWith("header") ? __("Page header") : __("Page footer");
	root.appendChild(h("div", { class: "fsp-prop-head" }, h("b", null, name)));
	root.appendChild(h("div", { class: "fsp-help" }, __("Repeats on every page of the PDF. Put page numbers here.")));
	root.appendChild(row("", C.chk(() => band.enabled, (v) => (band.enabled = v), __("Enabled"))));
	root.appendChild(row(__("Height (mm)"), C.num(() => band.height, (v) => (band.height = Math.max(0, v)))));
	root.appendChild(row("", C.chk(() => band.first_page.enabled, (v) => {
		band.first_page.enabled = v;
		if (v && !band.first_page.elements.length) {
			band.first_page.elements = clone(band.elements).map((e) => Object.assign(e, { id: "e" + Math.random().toString(16).slice(2, 10) }));
			band.first_page.height = band.height;
		}
	}, __("Different on the first page"))));
	if (band.first_page.enabled) root.appendChild(row(__("First page height"), C.num(() => band.first_page.height, (v) => (band.first_page.height = Math.max(0, v)))));
}

// ----------------------------------------------------------------------- document

function document_props(studio, C, root) {
	const d = studio.store.design;
	const p = d.page;
	root.appendChild(h("div", { class: "fsp-prop-head" }, h("b", null, __("Document settings"))));
	root.appendChild(h("div", { class: "fsp-help" }, __("Select an element or section on the canvas to edit it.")));
	const sizes = [["A4", "A4 (210 × 297)"], ["A5", "A5 (148 × 210)"], ["A3", "A3 (297 × 420)"], ["Letter", "Letter"], ["Legal", "Legal"], ["Custom", __("Custom size")]];
	root.appendChild(
		group(
			__("Page"),
			true,
			row(__("Paper"), C.sel(() => p.size, (v) => (p.size = v), sizes)),
			p.size === "Custom" ? row(__("Width × height (mm)"), h("div", { class: "fsp-two" }, C.num(() => p.width, (v) => (p.width = Math.max(30, v))), C.num(() => p.height, (v) => (p.height = Math.max(30, v))))) : null,
			p.size !== "Custom" ? row(__("Orientation"), C.seg(() => p.orientation, (v) => (p.orientation = v), [["Portrait", "▯ " + __("Portrait")], ["Landscape", "▭ " + __("Landscape")]])) : null,
			h("div", { class: "fsp-grid4" },
				h("label", null, __("Top")), C.num(() => p.margin.top, (v) => (p.margin.top = v)),
				h("label", null, __("Bottom")), C.num(() => p.margin.bottom, (v) => (p.margin.bottom = v)),
				h("label", null, __("Left")), C.num(() => p.margin.left, (v) => (p.margin.left = v)),
				h("label", null, __("Right")), C.num(() => p.margin.right, (v) => (p.margin.right = v))
			),
			row(__("Text direction"), C.seg(() => d.direction, (v) => (d.direction = v), [["ltr", __("Left to right")], ["rtl", __("Right to left (Urdu / Arabic)")]]))
		)
	);
	const themes = (studio.boot.themes || []).map((t) => [t.name, t.name + (t.is_default ? " ★" : "")]);
	const th = d.theme;
	root.appendChild(
		group(
			__("Theme & branding"),
			true,
			row(__("Theme"), C.sel(() => studio.store.meta.theme || "", (v) => { studio.store.meta.theme = v; studio.store.dirty = true; }, [["", __("Default theme")], ...themes])),
			h("div", { class: "fsp-help" }, __("Override individual theme colours for this template:")),
			...[["primary", __("Primary")], ["accent", __("Accent")], ["text", __("Text")], ["muted", __("Muted text")], ["border", __("Borders")], ["header_bg", __("Table header")], ["header_color", __("Table header text")], ["zebra", __("Alternate rows")]].map(([k, l]) =>
				row(l, C.color(() => th[k] || "", (v) => { if (v && v[0] !== "@") th[k] = v; else delete th[k]; }))
			),
			row(__("Body font"), C.sel(() => th.body || "", (v) => { if (v) th.body = v; else delete th.body; studio.ensure_font(v); }, [["", __("Theme default")], ...FONTS.slice(2), ...(studio.boot.fonts || []).map((f) => [`'${f.family}'`, f.family + " ★"])])),
			row(__("Heading font"), C.sel(() => th.heading || "", (v) => { if (v) th.heading = v; else delete th.heading; studio.ensure_font(v); }, [["", __("Theme default")], ...FONTS.slice(2), ...(studio.boot.fonts || []).map((f) => [`'${f.family}'`, f.family + " ★"])])),
			row(__("Base font size (pt)"), C.num(() => th.font_size || "", (v) => { if (v) th.font_size = v; else delete th.font_size; }, { step: 0.5, empty: "" }))
		)
	);
	const wm = d.watermark;
	root.appendChild(
		group(
			__("Watermark"),
			wm.enabled,
			row("", C.chk(() => wm.enabled, (v) => (wm.enabled = v), __("Print a watermark on every page"))),
			row(__("Text"), C.txt(() => wm.text, (v) => (wm.text = v), { placeholder: "{__status}  or  COPY" })),
			row(__("Only when"), C.condition(() => wm.condition, (v) => (wm.condition = v))),
			row(__("Size / angle"), h("div", { class: "fsp-two" }, C.num(() => wm.font_size, (v) => (wm.font_size = v), { step: 5 }), C.num(() => wm.angle, (v) => (wm.angle = v), { step: 5 }))),
			row(__("Opacity"), C.num(() => wm.opacity, (v) => (wm.opacity = v), { step: 0.02, min: 0, max: 1 })),
			row(__("Colour"), C.color(() => wm.color, (v) => (wm.color = v || "#000000"), false))
		)
	);
	const bg = d.background;
	root.appendChild(
		group(
			__("Page background image"),
			bg.enabled,
			row("", C.chk(() => bg.enabled, (v) => (bg.enabled = v), __("Use a background image on every page"))),
			row(__("Image"), C.asset_picker(() => bg.src, (v) => (bg.src = v), "Background")),
			row(__("Fit"), C.sel(() => bg.fit, (v) => (bg.fit = v), [["cover", __("Fill page")], ["contain", __("Fit inside")], ["fill", __("Stretch")]])),
			row(__("Opacity"), C.num(() => bg.opacity, (v) => (bg.opacity = v), { step: 0.05, min: 0, max: 1 }))
		)
	);
}

// ======================================================================= left sidebar

export function render_left(studio, root, tab) {
	root.innerHTML = "";
	const fn = { elements: left_elements, fields: left_fields, blocks: left_blocks, images: left_images, templates: left_templates, layers: left_layers }[tab] || left_elements;
	fn(studio, root);
}

function drag_payload(node, payload) {
	node.setAttribute("draggable", "true");
	node.addEventListener("dragstart", (ev) => {
		ev.dataTransfer.setData("application/x-fsp", JSON.stringify(payload));
		ev.dataTransfer.effectAllowed = "copy";
	});
}

function left_elements(studio, root) {
	root.appendChild(h("div", { class: "fsp-left-hint" }, __("Drag onto the page, or click to add.")));
	const grid = h("div", { class: "fsp-tiles" });
	for (const t of ELEMENT_TILES) {
		const tile = h("div", { class: "fsp-tile", title: t.label, onclick: () => studio.add_tile(t) }, h("div", { class: "fsp-tile-g" }, t.glyph), h("div", { class: "fsp-tile-l" }, t.label));
		drag_payload(tile, { kind: "element", tile: ELEMENT_TILES.indexOf(t) });
		grid.appendChild(tile);
	}
	root.appendChild(grid);
}

function left_fields(studio, root) {
	const f = studio.fields;
	if (!f) {
		root.appendChild(h("div", { class: "fsp-left-hint" }, __("Loading fields…")));
		return;
	}
	const search = h("input", { class: "form-control input-sm", placeholder: __("Search fields…") });
	search.addEventListener("keydown", (e) => e.stopPropagation());
	root.appendChild(search);
	root.appendChild(h("div", { class: "fsp-left-hint" }, __("Drag a field onto a section (or a child field onto a table). ★ = custom field.")));
	const list = h("div", { class: "fsp-fieldlist" });
	root.appendChild(list);
	const groups = [
		{ title: __("{0} fields", [__(f.doctype)]), items: f.fields.map((x) => ({ ...x })) },
		...f.tables.map((t) => ({ title: (t.virtual ? "✦ " : "▤ ") + t.label, table: t.fieldname, items: t.fields })),
		{ title: __("Company"), items: f.company },
		{ title: __("Bank account"), items: f.bank },
		{ title: __("Special values"), items: f.special },
	];
	const draw = () => {
		const q = (search.value || "").toLowerCase();
		list.innerHTML = "";
		for (const g of groups) {
			const items = g.items.filter((x) => !q || x.label.toLowerCase().includes(q) || x.path.toLowerCase().includes(q));
			if (!items.length) continue;
			const det = h("details", { class: "fsp-fgroup", open: q || g === groups[0] ? true : undefined }, h("summary", null, g.title, h("span", { class: "fsp-count" }, items.length)));
			for (const x of items) {
				const item = h(
					"div",
					{ class: "fsp-fitem", title: x.path, onclick: () => studio.add_field(x, g.table) },
					h("span", null, x.label, x.custom ? " ★" : ""),
					h("small", null, x.fieldtype)
				);
				drag_payload(item, { kind: "field", path: x.path, label: x.label, fieldtype: x.fieldtype, table: g.table || null });
				det.appendChild(item);
			}
			list.appendChild(det);
		}
		// linked records (lazy)
		const linked = h("details", { class: "fsp-fgroup" }, h("summary", null, __("Linked records")));
		for (const l of f.links.filter((x) => !q || x.label.toLowerCase().includes(q))) {
			const sub = h("details", { class: "fsp-fgroup fsp-sub" }, h("summary", null, `${l.label} → ${__(l.doctype)}`));
			sub.addEventListener("toggle", async () => {
				if (!sub.open || sub.dataset.loaded) return;
				sub.dataset.loaded = 1;
				const fields = await studio.load_link_fields(l.fieldname, l.doctype);
				for (const x of fields) {
					const path = l.fieldname + "." + x.path;
					const item = h("div", { class: "fsp-fitem", title: path, onclick: () => studio.add_field({ ...x, path, label: `${l.label}: ${x.label}` }) }, h("span", null, x.label), h("small", null, x.fieldtype));
					drag_payload(item, { kind: "field", path, label: `${l.label}: ${x.label}`, fieldtype: x.fieldtype, table: null });
					sub.appendChild(item);
				}
			});
			linked.appendChild(sub);
		}
		list.appendChild(linked);
	};
	search.addEventListener("input", draw);
	draw();
}

function left_blocks(studio, root) {
	root.appendChild(h("div", { class: "fsp-left-hint" }, __("Ready-made building blocks. Click to add as a new section, or drag into an existing one.")));
	for (const b of BLOCKS) {
		const item = h("div", { class: "fsp-block", onclick: () => studio.add_block(b.key) }, h("b", null, b.label), h("small", null, b.hint));
		drag_payload(item, { kind: "block", key: b.key });
		root.appendChild(item);
	}
}

function left_images(studio, root) {
	const bar = h(
		"div",
		{ class: "fsp-left-bar" },
		h("button", { class: "btn btn-xs btn-primary", onclick: () => studio.upload_asset(null, () => left_images(studio, root)) }, __("Upload")),
		h("a", { class: "btn btn-xs btn-default", href: "/app/smart-print-asset", target: "_blank" }, __("Manage"))
	);
	root.innerHTML = "";
	root.appendChild(bar);
	root.appendChild(h("div", { class: "fsp-left-hint" }, __("Logos, signatures, stamps and images. Drag onto the page.")));
	const grid = h("div", { class: "fsp-assets" });
	root.appendChild(grid);
	frappe.xcall("fibersoft_smart_print.api.studio.list_assets").then((rows) => {
		if (!rows.length) grid.appendChild(h("div", { class: "fsp-left-hint" }, __("No assets yet. Upload your logo, signature or stamp.")));
		for (const a of rows.filter((x) => x.asset_type !== "Font")) {
			const tile = h(
				"div",
				{ class: "fsp-asset", title: `${a.asset_name} (${a.asset_type})`, onclick: () => studio.add_asset(a) },
				h("div", { class: "fsp-asset-img", style: { backgroundImage: `url('${encodeURI(a.file)}')` } }),
				h("small", null, a.asset_name)
			);
			drag_payload(tile, { kind: "asset", file: a.file, asset_type: a.asset_type, name: a.asset_name });
			grid.appendChild(tile);
		}
	});
}

function left_templates(studio, root) {
	root.appendChild(h("div", { class: "fsp-left-hint" }, __("Apply a ready-made design to this template. Your current design is kept in the version history after saving.")));
	const grid = h("div", { class: "fsp-mini-gallery" });
	root.appendChild(grid);
	grid.appendChild(h("div", { class: "fsp-left-hint" }, __("Loading…")));
	frappe.xcall("fibersoft_smart_print.api.studio.get_library", { doc_type: studio.store.meta.doc_type }).then((rows) => {
		grid.innerHTML = "";
		for (const r of rows) {
			const card = h("div", { class: "fsp-mini-card", title: r.title, onclick: () => studio.apply_library(r) }, thumbnail(studio, r.design, 140), h("small", null, r.title));
			grid.appendChild(card);
		}
	});
}

function left_layers(studio, root) {
	const store = studio.store;
	const sel = new Set(store.selection);
	for (const c of store.containers()) {
		const head = h("div", { class: "fsp-layer-head" + (store.active && store.active.id === c.key ? " active" : ""), onclick: () => store.activate(c.kind, c.key) }, c.label);
		root.appendChild(head);
		if (!c.ref.elements) {
			if (c.ref.type === "table") root.appendChild(h("div", { class: "fsp-layer fsp-layer-table" }, "▤ " + (c.ref.table.source || __("no table chosen"))));
			continue;
		}
		const els = c.ref.elements.slice().sort((a, b) => b.z - a.z);
		for (const e of els) {
			const label = e.name || describe(studio, e);
			const item = h(
				"div",
				{ class: "fsp-layer" + (sel.has(e.id) ? " selected" : "") + (e.hidden ? " hidden" : ""), onclick: (ev) => (ev.shiftKey ? store.toggle(e.id) : store.select(e.id)) },
				h("span", { class: "fsp-layer-name" }, (e.group ? "⛓ " : "") + label),
				h("a", { title: __("Hide in print"), onclick: (ev) => { ev.stopPropagation(); e.hidden = !e.hidden; store.commit("hide"); } }, e.hidden ? "◌" : "●"),
				h("a", { title: __("Lock"), onclick: (ev) => { ev.stopPropagation(); e.locked = !e.locked; store.commit("lock"); } }, e.locked ? "🔒" : "🔓")
			);
			root.appendChild(item);
		}
		if (!els.length) root.appendChild(h("div", { class: "fsp-layer empty" }, __("empty")));
	}
	root.appendChild(
		h(
			"div",
			{ class: "fsp-left-bar" },
			h("button", { class: "btn btn-xs btn-default", onclick: () => store.reorder("front") }, __("To front")),
			h("button", { class: "btn btn-xs btn-default", onclick: () => store.reorder("forward") }, "▲"),
			h("button", { class: "btn btn-xs btn-default", onclick: () => store.reorder("backward") }, "▼"),
			h("button", { class: "btn btn-xs btn-default", onclick: () => store.reorder("back") }, __("To back"))
		)
	);
}

function describe(studio, e) {
	const p = e.props || {};
	const label = TYPE_LABEL()[e.type] || e.type;
	if (e.type === "text") return `${label}: ${(p.text || "").slice(0, 28)}`;
	if (e.type === "field") return `${label}: ${studio.label_of(p.field)}`;
	return label;
}

// Scaled-down drawing of a design (gallery cards).
export function thumbnail(studio, design, width_px) {
	const page = design.page;
	const [pw, ph] = page_dims(page);
	const scale = width_px / (pw * (96 / 25.4));
	const theme = studio.theme_for(design);
	const ctx = { theme, label_of: (p) => studio.label_of(p), direction: design.direction, company_logo: studio.company_logo };
	const paper = h("div", { class: "fsp-thumb-paper", style: { width: pw + "mm", height: ph + "mm", padding: `${page.margin.top}mm ${page.margin.right}mm 0 ${page.margin.left}mm`, transform: `scale(${scale})`, fontFamily: theme.body, color: theme.text } });
	const add = (els, height, extra = {}) => {
		const c = h("div", { class: "fsp-thumb-ctr", style: { height: height + "mm", ...extra } });
		for (const e of els || []) {
			const n = h("div", { class: "fsp-el fsp-" + e.type, style: box_style(e, theme), html: render_inner(e, ctx) });
			c.appendChild(n);
		}
		paper.appendChild(c);
	};
	if (design.header.enabled) add(design.header.first_page.enabled ? design.header.first_page.elements : design.header.elements, design.header.first_page.enabled ? design.header.first_page.height : design.header.height);
	for (const s of design.sections) {
		const mt = { marginTop: (s.margin_top || 0) + "mm", marginBottom: (s.margin_bottom || 0) + "mm" };
		if (s.type === "free") add(s.elements, s.height, mt);
		else if (s.type === "table") {
			const t = s.table;
			const cols = t.columns || [];
			const tot = cols.reduce((a, c) => a + c.width, 0) || 1;
			let html = `<table class="fsp-table" style="font-size:${t.font_size}pt"><tr>${cols.map((c) => `<th style="width:${(c.width * 100) / tot}%;background:${resolve_color(t.header_bg, theme)};color:${resolve_color(t.header_color, theme, theme.text)};padding:${t.cell_padding}mm;text-align:${c.align}">${esc(c.label)}</th>`).join("")}</tr>`;
			for (let i = 0; i < 4; i++) html += `<tr>${cols.map(() => `<td style="padding:${t.cell_padding}mm;border-bottom:0.2mm solid ${theme.border};${t.zebra && i % 2 ? "background:" + resolve_color(t.zebra_color, theme) : ""}">&nbsp;</td>`).join("")}</tr>`;
			paper.appendChild(h("div", { style: mt, html: html + "</table>" }));
		}
	}
	const holder = h("div", { class: "fsp-thumb", style: { width: width_px + "px", height: ph * (96 / 25.4) * scale + "px" } }, paper);
	return holder;
}
