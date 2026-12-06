// Small DOM + data helpers shared by the studio modules.

export const PX_PER_MM = 96 / 25.4;

export function h(tag, attrs, ...children) {
	const el = document.createElement(tag);
	if (attrs) {
		for (const [k, v] of Object.entries(attrs)) {
			if (v === undefined || v === null || v === false) continue;
			if (k === "class") el.className = v;
			else if (k === "style" && typeof v === "object") Object.assign(el.style, v);
			else if (k === "html") el.innerHTML = v;
			else if (k === "text") el.textContent = v;
			else if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
			else if (k === "dataset") Object.assign(el.dataset, v);
			else el.setAttribute(k, v === true ? "" : v);
		}
	}
	for (const c of children.flat()) {
		if (c === null || c === undefined || c === false) continue;
		el.appendChild(typeof c === "string" || typeof c === "number" ? document.createTextNode(String(c)) : c);
	}
	return el;
}

export function esc(s) {
	return frappe.utils.escape_html(s === undefined || s === null ? "" : String(s));
}

export function uid(prefix = "e") {
	return prefix + Math.random().toString(16).slice(2, 10);
}

export function clone(o) {
	return JSON.parse(JSON.stringify(o));
}

export function round(v, d = 2) {
	const f = Math.pow(10, d);
	return Math.round((Number(v) || 0) * f) / f;
}

export function clamp(v, lo, hi) {
	return Math.max(lo, Math.min(hi, v));
}

export function debounce(fn, ms) {
	let t;
	return function (...args) {
		clearTimeout(t);
		t = setTimeout(() => fn.apply(this, args), ms);
	};
}

export function icon(name, size = "sm") {
	// Desk icon sprite; falls back silently if the icon does not exist.
	return h("span", { class: "fsp-ico", html: frappe.utils.icon(name, size) });
}

export const THEME_DEFAULTS = {
	primary: "#1f4e79",
	accent: "#2e86de",
	text: "#1f2933",
	muted: "#6b7280",
	border: "#d1d5db",
	header_bg: "#1f4e79",
	header_color: "#ffffff",
	zebra: "#f5f7fa",
	body: "Helvetica, Arial, sans-serif",
	heading: "Helvetica, Arial, sans-serif",
	font_size: 9.5,
};

export function resolve_color(v, theme, fallback = "") {
	if (!v) return fallback;
	if (v[0] === "@") return theme[v.slice(1)] || THEME_DEFAULTS[v.slice(1)] || fallback;
	return v;
}

export function resolve_font(v, theme) {
	if (!v) return "";
	if (v === "@heading") return theme.heading;
	if (v === "@body") return theme.body;
	return v;
}

export const PAPER = {
	A4: [210, 297],
	A5: [148, 210],
	A3: [297, 420],
	Letter: [215.9, 279.4],
	Legal: [215.9, 355.6],
};

export function page_dims(page) {
	if (page.size === "Custom") return [page.width, page.height];
	let [w, hh] = PAPER[page.size] || PAPER.A4;
	if (page.orientation === "Landscape") [w, hh] = [hh, w];
	return [w, hh];
}

export function content_width(design) {
	const p = design.page;
	const [w] = page_dims(p);
	return w - p.margin.left - p.margin.right;
}

export const DEFAULT_STYLE = {
	font_family: "",
	font_size: 9.5,
	font_weight: "400",
	italic: false,
	color: "@text",
	bg: "",
	align: "left",
	valign: "top",
	line_height: 1.3,
	letter_spacing: 0,
	decoration: "none",
	transform: "none",
	border_width: 0,
	border_style: "solid",
	border_color: "@border",
	border_sides: "all",
	radius: 0,
	padding: 0,
	opacity: 1,
	shadow: false,
	overflow: "visible",
};

export function new_element(type, props = {}, style = {}, geom = {}) {
	return {
		id: uid(),
		type,
		name: "",
		x: 0,
		y: 0,
		w: 50,
		h: 7,
		rotation: 0,
		z: 1,
		locked: false,
		hidden: false,
		group: null,
		visible_if: "",
		style: Object.assign({}, DEFAULT_STYLE, style),
		props,
		...geom,
	};
}

export function new_section(type = "free", extra = {}) {
	const s = {
		id: uid("s"),
		name: type === "table" ? __("Table") : __("Section"),
		type,
		visible_if: "",
		page_break_before: false,
		keep_together: true,
		collapse_empty: false,
		margin_top: 0,
		margin_bottom: 0,
		bg: "",
	};
	if (type === "free") Object.assign(s, { height: 30, elements: [] });
	if (type === "table")
		s.table = {
			source: "",
			columns: [],
			show_header: true,
			repeat_header: true,
			avoid_row_split: true,
			zebra: true,
			hide_empty_rows: false,
			row_filter: "",
			font_size: 9,
			header_font_size: 0,
			font_family: "",
			color: "@text",
			header_bg: "@header_bg",
			header_color: "@header_color",
			header_weight: "600",
			zebra_color: "@zebra",
			border: "horizontal",
			border_color: "@border",
			border_width: 0.2,
			cell_padding: 1.4,
			show_totals: false,
			totals_label: "Total",
			totals_bg: "",
			empty_text: "",
			radius: 0,
		};
	return Object.assign(s, extra);
}

export function new_column(extra = {}) {
	return Object.assign(
		{
			id: uid("c"),
			label: "",
			type: "field",
			field: "",
			expr: "",
			template: "",
			width: 15,
			align: "left",
			header_align: "",
			format: { type: "auto", decimals: null, date_format: "", currency_field: "", hide_zero: false, prefix: "", suffix: "" },
			visible_if: "",
			hide_if_empty: false,
			total: "none",
			bold: false,
			image_height: 14,
			wrap: true,
		},
		extra
	);
}

export function download_blob(blob, filename) {
	const url = URL.createObjectURL(blob);
	const a = h("a", { href: url, download: filename });
	document.body.appendChild(a);
	a.click();
	setTimeout(() => {
		URL.revokeObjectURL(url);
		a.remove();
	}, 1000);
}

// POST to a whitelisted method and get a binary (PDF) response back.
export async function post_blob(method, args) {
	const body = new URLSearchParams();
	for (const [k, v] of Object.entries(args)) {
		if (v === undefined || v === null) continue;
		body.append(k, typeof v === "string" ? v : JSON.stringify(v));
	}
	const res = await fetch(`/api/method/${method}`, {
		method: "POST",
		headers: { "X-Frappe-CSRF-Token": frappe.csrf_token, Accept: "application/pdf" },
		body,
	});
	if (!res.ok) {
		let msg = __("Could not generate the PDF");
		try {
			const j = await res.json();
			if (j._server_messages) msg = JSON.parse(JSON.parse(j._server_messages)[0]).message;
			else if (j.exception) msg = j.exception.split(":").slice(1).join(":") || msg;
		} catch (e) {
			/* ignore */
		}
		throw new Error(msg);
	}
	return await res.blob();
}
