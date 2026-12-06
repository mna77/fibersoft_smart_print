// Client-side drawing of elements on the canvas (and gallery thumbnails).
// When a sample document is selected the canvas shows server-rendered HTML instead
// (exactly what the PDF prints); this module draws the design-time placeholders.
import { esc, resolve_color, resolve_font } from "./util";

const ICON_GLYPH = {
	phone: "☎", mail: "✉", globe: "🌐", "map-pin": "⌖", building: "▦", user: "👤", calendar: "▤", check: "✓",
	"check-circle": "✔", star: "★", truck: "⛟", "credit-card": "▭", bank: "⌂", file: "▯", info: "ⓘ", alert: "⚠",
	hash: "#", package: "▣", whatsapp: "✆", clock: "◷", tag: "⌑", "arrow-right": "→",
};

export function box_style(el, theme) {
	const st = el.style || {};
	const s = {
		left: el.x + "mm",
		top: el.y + "mm",
		width: el.w + "mm",
		height: el.h + "mm",
		zIndex: el.z || 1,
	};
	if (el.rotation) s.transform = `rotate(${el.rotation}deg)`;
	if (st.opacity < 1) s.opacity = st.opacity;
	const bg = resolve_color(st.bg, theme);
	if (bg) s.backgroundColor = bg;
	if (st.border_width) {
		const b = `${st.border_width}mm ${st.border_style || "solid"} ${resolve_color(st.border_color, theme, "#000")}`;
		const sides = {
			all: ["Top", "Right", "Bottom", "Left"], top: ["Top"], bottom: ["Bottom"], left: ["Left"], right: ["Right"],
			"top-bottom": ["Top", "Bottom"], "left-right": ["Left", "Right"],
		}[st.border_sides || "all"];
		for (const side of sides) s["border" + side] = b;
	}
	if (el.type === "shape" && el.props.shape === "ellipse") s.borderRadius = "50%";
	else if (st.radius) s.borderRadius = st.radius + "mm";
	if (st.padding) s.padding = st.padding + "mm";
	if (st.shadow) s.boxShadow = "0 0.4mm 1.4mm rgba(0,0,0,0.18)";
	if (st.overflow === "hidden") s.overflow = "hidden";
	return s;
}

export function text_css(st, theme, direction = "ltr") {
	const css = [];
	const ff = resolve_font(st.font_family, theme);
	if (ff) css.push(`font-family:${ff}`);
	css.push(`font-size:${st.font_size}pt`);
	if (st.font_weight && st.font_weight !== "400") css.push(`font-weight:${st.font_weight}`);
	if (st.italic) css.push("font-style:italic");
	css.push(`color:${resolve_color(st.color, theme, theme.text)}`);
	let align = st.align || "left";
	if (align === "start" || align === "end") {
		align = align === "start" ? "left" : "right";
		if (direction === "rtl") align = align === "left" ? "right" : "left";
	}
	css.push(`text-align:${align}`);
	css.push(`line-height:${st.line_height}`);
	if (st.letter_spacing) css.push(`letter-spacing:${st.letter_spacing}pt`);
	if (st.decoration && st.decoration !== "none") css.push(`text-decoration:${st.decoration}`);
	if (st.transform && st.transform !== "none") css.push(`text-transform:${st.transform}`);
	return css.join(";");
}

export function wrap_text(el, inner, theme, direction) {
	return `<div class="fsp-cw"><div class="fsp-c" style="vertical-align:${el.style.valign};${text_css(
		el.style,
		theme,
		direction
	)}">${inner}</div></div>`;
}

function token_html(text, label_of) {
	return esc(text || "").replace(/\{([A-Za-z_][\w.]*)(?:\|[^}]*)?\}/g, (m, path) => {
		return `<span class="fsp-token">${esc(label_of(path))}</span>`;
	});
}

function bg_image(src, fit = "contain", pos = "center") {
	if (!src) return "";
	const size = { contain: "contain", cover: "cover", fill: "100% 100%" }[fit] || "contain";
	const p = { center: "center", left: "left center", right: "right center", top: "center top", bottom: "center bottom" }[pos] || "center";
	return `<div class="fsp-img" style="background-image:url('${encodeURI(src)}');background-size:${size};background-position:${p}"></div>`;
}

export function sanitize(html) {
	const tpl = document.createElement("template");
	tpl.innerHTML = html;
	tpl.content.querySelectorAll("script,style,iframe,object,embed,link,meta").forEach((n) => n.remove());
	tpl.content.querySelectorAll("*").forEach((n) => {
		for (const a of [...n.attributes]) {
			if (/^on/i.test(a.name) || /javascript:/i.test(a.value)) n.removeAttribute(a.name);
		}
	});
	return tpl.innerHTML;
}

function placeholder(label, iconchar = "▧") {
	return `<div class="fsp-ph"><span>${iconchar}</span><small>${esc(label)}</small></div>`;
}

// ctx: { theme, label_of(path), direction, company_logo }
export function render_inner(el, ctx) {
	const { theme, label_of } = ctx;
	const p = el.props || {};
	const dir = ctx.direction || "ltr";
	switch (el.type) {
		case "text":
			return wrap_text(el, `<div class="fsp-t">${token_html(p.text, label_of) || "&nbsp;"}</div>`, theme, dir);
		case "rich_text":
			if (p.field) return wrap_text(el, `<div class="fsp-rich"><span class="fsp-token">${esc(label_of(p.field))}</span></div>`, theme, dir);
			return wrap_text(el, `<div class="fsp-rich">${sanitize(p.text || "")}</div>`, theme, dir);
		case "field": {
			let v = `<span class="fsp-token">${esc(p.field ? label_of(p.field) : __("Choose a field"))}</span>`;
			if (p.show_label) {
				const label = esc(p.label || label_of(p.field));
				const lc = resolve_color(p.label_color, theme, theme.muted);
				if (p.label_position === "top")
					v = `<div style="color:${lc};font-weight:${p.label_weight || 600};font-size:0.85em">${label}</div><div>${v}</div>`;
				else
					v = `<span class="fsp-lbl" style="width:${p.label_width || 28}mm;color:${lc};font-weight:${p.label_weight || 600}">${label}</span>${v}`;
			}
			return wrap_text(el, v, theme, dir);
		}
		case "amount_words":
			return wrap_text(el, `<span class="fsp-t">${esc(p.prefix || "")}<span class="fsp-token">${__("Amount in words")}</span></span>`, theme, dir);
		case "expression":
			return wrap_text(el, `<span class="fsp-t">${esc(p.prefix || "")}<span class="fsp-token">ƒ ${esc(p.expr || __("expression"))}</span></span>`, theme, dir);
		case "date_time":
			return wrap_text(el, `<span class="fsp-t">${esc(p.prefix || "")}<span class="fsp-token">${__("Print date")}</span></span>`, theme, dir);
		case "page_number":
			return wrap_text(el, `<span class="fsp-t">${esc(__(p.format || "Page {page} of {total}")).replace("{page}", "1").replace("{total}", "3")}</span>`, theme, dir);
		case "image":
			if (p.src) return bg_image(p.src, p.fit, p.position);
			return placeholder(p.field ? label_of(p.field) : __("Image"), "🖼");
		case "logo":
			if (p.source === "custom" && p.src) return bg_image(p.src, p.fit, p.position);
			if (ctx.company_logo && p.source !== "letter_head") return bg_image(ctx.company_logo, p.fit, p.position);
			return placeholder(p.source === "letter_head" ? __("Letter head image") : __("Company logo"), "◆");
		case "stamp":
			return p.src ? bg_image(p.src, p.fit) : placeholder(__("Stamp"), "◎");
		case "signature": {
			const img = p.src ? bg_image(p.src, "contain", "bottom") : "";
			const line = p.show_line !== false ? `border-top:0.3mm solid ${resolve_color(el.style.border_color, theme, "#333")};` : "";
			return `<div style="height:${(el.h * (p.image_height || 60)) / 100}mm">${img}</div>
				<div style="${line}padding-top:1mm;${text_css(el.style, theme, dir)}"><div>${token_html(p.label, label_of)}</div>${
				p.sub_label ? `<div style="font-size:.85em;color:${theme.muted}">${token_html(p.sub_label, label_of)}</div>` : ""
			}</div>`;
		}
		case "shape":
			return "";
		case "line": {
			const t = p.thickness || 0.3;
			const c = resolve_color(p.color, theme, theme.border);
			const ls = p.line_style || "solid";
			if (p.orientation === "v")
				return `<div style="position:absolute;top:0;bottom:0;left:50%;margin-left:-${t / 2}mm;border-left:${t}mm ${ls} ${c}"></div>`;
			return `<div style="position:absolute;left:0;right:0;top:50%;margin-top:-${t / 2}mm;border-top:${t}mm ${ls} ${c}"></div>`;
		}
		case "qrcode":
			return `<div class="fsp-code fsp-qr" title="${esc(p.value)}"></div>`;
		case "barcode":
			return `<div class="fsp-code fsp-bar"></div>${p.show_text ? `<div class="fsp-bar-t" style="font-size:${el.style.font_size}pt">${esc(p.value || "{name}")}</div>` : ""}`;
		case "icon":
			return `<div class="fsp-icon-ph" style="color:${resolve_color(p.color, theme, theme.primary)};font-size:${Math.min(el.w, el.h) * 2.2}pt">${ICON_GLYPH[p.icon] || "ⓘ"}</div>`;
		default:
			return "";
	}
}

// Rough client-side preview of a table section (used when no sample document is selected).
export function table_preview(t, ctx) {
	const { theme, label_of } = ctx;
	const cols = t.columns || [];
	if (!t.source) return `<div class="fsp-table-empty">${__("Choose the table to print (for example Items) in the panel on the right.")}</div>`;
	if (!cols.length) return `<div class="fsp-table-empty">${__("Drag fields here or add columns in the panel on the right.")}</div>`;
	const total = cols.reduce((a, c) => a + (c.width || 1), 0) || 1;
	const bc = resolve_color(t.border_color, theme, theme.border);
	const bw = t.border_width ? t.border_width + "mm" : "0";
	const pad = t.cell_padding + "mm";
	const border = (hdr) =>
		t.border === "grid" ? `border:${bw} solid ${bc};` : t.border === "horizontal" ? `border-bottom:${bw} solid ${bc};` : t.border === "header" && hdr ? `border-bottom:${Math.max(t.border_width, 0.3)}mm solid ${bc};` : "";
	const hbg = resolve_color(t.header_bg, theme);
	const hc = resolve_color(t.header_color, theme, theme.text);
	let html = `<table class="fsp-table" style="font-size:${t.font_size}pt;color:${resolve_color(t.color, theme, theme.text)};${
		t.font_family ? "font-family:" + resolve_font(t.font_family, theme) + ";" : ""
	}${t.border === "outer" ? `border:${bw} solid ${bc};` : ""}"><colgroup>`;
	for (const c of cols) html += `<col style="width:${((c.width || 1) * 100) / total}%">`;
	html += "</colgroup>";
	if (t.show_header)
		html +=
			"<thead><tr>" +
			cols
				.map(
					(c) =>
						`<th data-col="${c.id}" style="text-align:${c.header_align || c.align};padding:${pad};${border(true)}${hbg ? "background:" + hbg + ";" : ""}color:${hc};font-weight:${t.header_weight}${
							t.header_font_size ? ";font-size:" + t.header_font_size + "pt" : ""
						}">${esc(c.label)}</th>`
				)
				.join("") +
			"</tr></thead>";
	html += "<tbody>";
	const zebra = t.zebra ? resolve_color(t.zebra_color, theme) : "";
	for (let i = 0; i < 3; i++) {
		html += "<tr>";
		for (const c of cols) {
			let v = "";
			if (c.type === "serial") v = String(i + 1);
			else if (c.type === "template") v = token_html(c.template, label_of).replace(/\n/g, "<br>");
			else if (c.type === "expression") v = `<span class="fsp-token">ƒ</span>`;
			else if (c.type === "image") v = `<span class="fsp-token">🖼</span>`;
			else v = `<span class="fsp-token">${esc(label_of(c.field, t.source))}</span>`;
			html += `<td style="text-align:${c.align};padding:${pad};${border()}${zebra && i % 2 ? "background:" + zebra + ";" : ""}${c.bold ? "font-weight:600;" : ""}">${v}</td>`;
		}
		html += "</tr>";
	}
	if (t.show_totals) {
		html += "<tr>" + cols.map((c, i) => `<td style="text-align:${c.align};padding:${pad};font-weight:700;${border()}">${c.total !== "none" ? "Σ" : i === 0 ? esc(t.totals_label) : ""}</td>`).join("") + "</tr>";
	}
	html += "</tbody></table>";
	return html;
}
