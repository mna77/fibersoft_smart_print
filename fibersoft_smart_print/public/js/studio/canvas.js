// The live document canvas: drawing, selection, drag / resize, snapping, guides, rulers, drop targets.
import { box_style, render_inner, table_preview, text_css } from "./render";
import { PX_PER_MM, clamp, content_width, esc, h, page_dims, round } from "./util";

const HANDLES = ["nw", "n", "ne", "e", "se", "s", "sw", "w"];
const SNAP_PX = 6; // snapping distance on screen

export class Canvas {
	constructor(studio, parent) {
		this.studio = studio;
		this.store = studio.store;
		this.zoom = 1;
		this.show_grid = true;
		this.snap = true;
		this.show_rulers = true;
		this.grid_mm = 1;
		this.scroll = h("div", { class: "fsp-canvas-scroll" });
		this.stage = h("div", { class: "fsp-stage" });
		this.scroll.appendChild(this.stage);
		parent.appendChild(this.scroll);
		this.drag = null;
		this.bind();
	}

	get scale() {
		return PX_PER_MM * this.zoom;
	}

	ctx() {
		return {
			theme: this.studio.theme(),
			label_of: (p, table) => this.studio.label_of(p, table),
			direction: this.store.design.direction,
			company_logo: this.studio.company_logo,
		};
	}

	// ------------------------------------------------------------------ drawing

	render() {
		const d = this.store.design;
		const [pw, ph] = page_dims(d.page);
		const m = d.page.margin;
		const cw = content_width(d);
		const theme = this.studio.theme();
		const keep = { top: this.scroll.scrollTop, left: this.scroll.scrollLeft };

		const paper = h("div", {
			class: "fsp-paper" + (this.show_grid ? " show-grid" : ""),
			dir: d.direction,
			style: {
				width: pw + "mm",
				minHeight: ph + "mm",
				padding: `${m.top}mm ${m.right}mm ${m.bottom}mm ${m.left}mm`,
				fontFamily: theme.body,
				fontSize: theme.font_size + "pt",
				color: theme.text,
			},
		});
		this.paper = paper;
		const body = h("div", { class: "fsp-paper-body", style: { width: cw + "mm" } });
		paper.appendChild(body);

		if (this.show_rulers) {
			paper.appendChild(this.ruler("x", cw, m.left, m.top));
		}
		// page end guides (approximate: table heights depend on data)
		paper.appendChild(h("div", { class: "fsp-page-end", style: { top: ph + "mm" } }, h("span", null, __("End of page 1 (approx.)"))));
		paper.appendChild(h("div", { class: "fsp-margin-guide", style: { left: m.left + "mm", top: 0, bottom: 0 } }));
		paper.appendChild(h("div", { class: "fsp-margin-guide", style: { left: pw - m.right + "mm", top: 0, bottom: 0 } }));

		for (const c of this.store.containers()) body.appendChild(this.container_el(c, cw));
		body.appendChild(
			h(
				"div",
				{ class: "fsp-add-section" },
				h("button", { class: "btn btn-xs btn-default", onclick: () => this.studio.add_section("free") }, "+ " + __("Section")),
				h("button", { class: "btn btn-xs btn-default", onclick: () => this.studio.add_section("table") }, "+ " + __("Table")),
				h("button", { class: "btn btn-xs btn-default", onclick: () => this.studio.add_section("page_break") }, "+ " + __("Page Break"))
			)
		);

		const wrap = h("div", {
			class: "fsp-paper-wrap",
			style: { width: pw * this.scale + 60 + "px", height: Math.max(ph, 50) * this.scale + 400 + "px" },
		});
		paper.style.transform = `scale(${this.zoom})`;
		wrap.appendChild(paper);
		this.stage.innerHTML = "";
		this.stage.appendChild(wrap);
		this.scroll.scrollTop = keep.top;
		this.scroll.scrollLeft = keep.left;
		this.refresh_selection();
		requestAnimationFrame(() => {
			wrap.style.height = paper.offsetHeight * this.zoom + 120 + "px";
		});
	}

	ruler(axis, len, left, top) {
		const r = h("div", { class: "fsp-ruler fsp-ruler-x", style: { left: left + "mm", width: len + "mm", top: Math.max(top - 6, 0) + "mm" } });
		for (let i = 0; i <= len; i += 10) r.appendChild(h("span", { style: { left: i + "mm" } }, String(i)));
		return r;
	}

	container_el(c, cw) {
		const store = this.store;
		const active = store.active && ((store.active.kind === "section" && store.active.id === c.key) || (store.active.kind === "band" && store.active.id === c.key));
		const s = c.kind === "section" ? c.ref : null;
		const cls = ["fsp-ctr", "fsp-ctr-" + (s ? s.type : "band"), active ? "active" : ""];
		if (s && s.visible_if) cls.push("conditional");
		const style = {};
		if (s) {
			if (s.margin_top) style.marginTop = s.margin_top + "mm";
			if (s.margin_bottom) style.marginBottom = s.margin_bottom + "mm";
			if (s.bg) style.backgroundColor = this.studio.color(s.bg);
		}
		const el = h("div", { class: cls.join(" "), dataset: { key: c.key }, style });
		const tag = h(
			"div",
			{ class: "fsp-ctr-tag", title: __("Click to select") },
			h("span", { class: "fsp-ctr-name" }, c.label + (s && s.visible_if ? " ⚑" : "") + (s && s.page_break_before ? " ⤓" : ""))
		);
		if (s) {
			tag.appendChild(
				h(
					"span",
					{ class: "fsp-ctr-tools" },
					h("a", { title: __("Move up"), onclick: (e) => (e.stopPropagation(), store.move_section(s.id, -1)) }, "▲"),
					h("a", { title: __("Move down"), onclick: (e) => (e.stopPropagation(), store.move_section(s.id, 1)) }, "▼"),
					h("a", { title: __("Duplicate"), onclick: (e) => (e.stopPropagation(), this.studio.duplicate_section(s.id)) }, "⧉"),
					h("a", { title: __("Delete section"), onclick: (e) => (e.stopPropagation(), this.studio.delete_section(s.id)) }, "✕")
				)
			);
		}
		el.appendChild(tag);

		if (s && s.type === "page_break") {
			el.appendChild(h("div", { class: "fsp-pagebreak" }, __("Page break — content after this starts on a new page")));
			return el;
		}
		if (s && s.type === "table") {
			const parts = this.studio.parts;
			const html = parts && parts.tables && s.id in parts.tables ? parts.tables[s.id] || `<div class="fsp-table-empty">${__("No rows for this document")}</div>` : table_preview(s.table, this.ctx());
			el.appendChild(h("div", { class: "fsp-table-wrap", html }));
			return el;
		}
		const height = c.ref.height;
		const inner = h("div", { class: "fsp-ctr-inner", style: { height: height + "mm" } });
		const ctx = this.ctx();
		const parts = this.studio.parts;
		for (const e of (c.ref.elements || []).slice().sort((a, b) => a.z - b.z)) inner.appendChild(this.element_el(e, ctx, parts));
		el.appendChild(inner);
		el.appendChild(h("div", { class: "fsp-ctr-resize", dataset: { key: c.key }, title: __("Drag to change height") }));
		el.appendChild(h("div", { class: "fsp-ctr-size" }, `${round(height, 1)} mm`));
		return el;
	}

	element_el(e, ctx, parts) {
		const style = box_style(e, ctx.theme);
		const cls = ["fsp-el", "fsp-" + e.type];
		if (e.locked) cls.push("locked");
		if (e.hidden) cls.push("is-hidden");
		if (e.visible_if) cls.push("conditional");
		let inner;
		if (parts && parts.elements && e.id in parts.elements) {
			inner = parts.elements[e.id];
			if (inner === null) {
				cls.push("data-hidden");
				inner = render_inner(e, ctx);
			}
		} else inner = render_inner(e, ctx);
		const el = h("div", { class: cls.join(" "), dataset: { id: e.id }, style, html: inner });
		// server HTML may be a moment old: always apply the current text style immediately
		const cell = el.querySelector(":scope > .fsp-cw > .fsp-c");
		if (cell) cell.setAttribute("style", `vertical-align:${e.style.valign};${text_css(e.style, ctx.theme, ctx.direction)}`);
		return el;
	}

	refresh_selection() {
		if (!this.paper) return;
		const sel = new Set(this.store.selection);
		this.paper.querySelectorAll(".fsp-el").forEach((n) => {
			const on = sel.has(n.dataset.id);
			n.classList.toggle("selected", on);
			n.querySelectorAll(":scope > .fsp-h").forEach((x) => x.remove());
			if (on && sel.size <= 12) {
				const e = this.store.element(n.dataset.id);
				if (e && !e.locked) for (const k of HANDLES) n.appendChild(h("div", { class: "fsp-h fsp-h-" + k, dataset: { h: k } }));
			}
		});
		this.paper.querySelectorAll(".fsp-ctr").forEach((n) => {
			const a = this.store.active;
			n.classList.toggle("active", !!a && a.id === n.dataset.key);
		});
	}

	// ------------------------------------------------------------------ geometry helpers

	to_mm(ev, container_node) {
		const r = (container_node.querySelector(".fsp-ctr-inner") || container_node).getBoundingClientRect();
		return { x: (ev.clientX - r.left) / this.scale, y: (ev.clientY - r.top) / this.scale };
	}

	container_node(key) {
		return this.paper && this.paper.querySelector(`.fsp-ctr[data-key="${CSS.escape(key)}"]`);
	}

	snap_candidates(container, exclude) {
		const xs = [0, container.cw / 2, container.cw];
		const ys = [0, container.h / 2, container.h];
		for (const e of container.ref.elements || []) {
			if (exclude.has(e.id) || e.hidden) continue;
			xs.push(e.x, e.x + e.w / 2, e.x + e.w);
			ys.push(e.y, e.y + e.h / 2, e.y + e.h);
		}
		return { xs, ys };
	}

	snap_value(values, candidates, use_grid) {
		const thr = SNAP_PX / this.scale;
		let best = null;
		for (const v of values) {
			for (const c of candidates) {
				const d = c - v;
				if (Math.abs(d) <= thr && (best === null || Math.abs(d) < Math.abs(best.d))) best = { d, at: c };
			}
		}
		if (best) return best;
		if (use_grid && this.grid_mm) {
			const v = values[0];
			const g = Math.round(v / this.grid_mm) * this.grid_mm;
			return { d: g - v, at: null };
		}
		return { d: 0, at: null };
	}

	show_guides(container_node, gx, gy) {
		container_node.querySelectorAll(".fsp-guide").forEach((n) => n.remove());
		const inner = container_node.querySelector(".fsp-ctr-inner");
		if (!inner) return;
		if (gx !== null && gx !== undefined) inner.appendChild(h("div", { class: "fsp-guide fsp-guide-v", style: { left: gx + "mm" } }));
		if (gy !== null && gy !== undefined) inner.appendChild(h("div", { class: "fsp-guide fsp-guide-h", style: { top: gy + "mm" } }));
	}

	clear_guides() {
		this.paper && this.paper.querySelectorAll(".fsp-guide, .fsp-marquee").forEach((n) => n.remove());
	}

	// ------------------------------------------------------------------ events

	bind() {
		this.scroll.addEventListener("pointerdown", (ev) => this.on_down(ev));
		window.addEventListener("pointermove", (this._move = (ev) => this.on_move(ev)));
		window.addEventListener("pointerup", (this._up = (ev) => this.on_up(ev)));
		this.scroll.addEventListener("dblclick", (ev) => this.on_dblclick(ev));
		this.scroll.addEventListener("contextmenu", (ev) => this.on_context(ev));
		this.scroll.addEventListener(
			"wheel",
			(ev) => {
				if (ev.ctrlKey || ev.metaKey) {
					ev.preventDefault();
					this.studio.set_zoom(this.zoom * (ev.deltaY < 0 ? 1.1 : 1 / 1.1));
				}
			},
			{ passive: false }
		);
		this.scroll.addEventListener("dragover", (ev) => {
			const ctr = ev.target.closest && ev.target.closest(".fsp-ctr");
			if (ctr && ev.dataTransfer.types.includes("application/x-fsp")) {
				ev.preventDefault();
				ev.dataTransfer.dropEffect = "copy";
				this.paper.querySelectorAll(".drop-target").forEach((n) => n !== ctr && n.classList.remove("drop-target"));
				ctr.classList.add("drop-target");
			}
		});
		this.scroll.addEventListener("dragleave", (ev) => {
			const ctr = ev.target.closest && ev.target.closest(".fsp-ctr");
			if (ctr && !ctr.contains(ev.relatedTarget)) ctr.classList.remove("drop-target");
		});
		this.scroll.addEventListener("drop", (ev) => {
			const ctr = ev.target.closest && ev.target.closest(".fsp-ctr");
			this.paper && this.paper.querySelectorAll(".drop-target").forEach((n) => n.classList.remove("drop-target"));
			if (!ctr) return;
			const raw = ev.dataTransfer.getData("application/x-fsp");
			if (!raw) return;
			ev.preventDefault();
			const pos = this.to_mm(ev, ctr);
			this.studio.drop(JSON.parse(raw), ctr.dataset.key, pos.x, pos.y);
		});
	}

	destroy() {
		window.removeEventListener("pointermove", this._move);
		window.removeEventListener("pointerup", this._up);
	}

	on_down(ev) {
		if (ev.button !== 0) return;
		const t = ev.target;
		if (this.editing) {
			if (t.closest(".fsp-inline-edit")) return;
			this.finish_inline_edit(true);
		}
		if (t.closest(".fsp-ctr-tools") || t.closest(".fsp-add-section")) return;
		const store = this.store;

		const rh = t.closest(".fsp-ctr-resize");
		if (rh) {
			const c = store.container(rh.dataset.key);
			this.drag = { mode: "height", c, start_y: ev.clientY, start_h: c.ref.height };
			ev.preventDefault();
			return;
		}
		const handle = t.closest(".fsp-h");
		const el_node = t.closest(".fsp-el");
		if (handle && el_node) {
			const e = store.element(el_node.dataset.id);
			if (!e || e.locked) return;
			const c = store.container_of(e.id);
			this.drag = { mode: "resize", h: handle.dataset.h, id: e.id, start: { ...e }, sx: ev.clientX, sy: ev.clientY, c, node: el_node };
			ev.preventDefault();
			return;
		}
		if (el_node) {
			const id = el_node.dataset.id;
			if (ev.shiftKey || ev.ctrlKey || ev.metaKey) store.toggle(id);
			else if (!store.selection.includes(id)) store.select(id);
			const moving = store.selected().filter((e) => !e.locked);
			if (!moving.length) return;
			const c = store.container_of(id);
			this.drag = {
				mode: "move",
				id,
				sx: ev.clientX,
				sy: ev.clientY,
				items: moving.map((e) => ({ e, x: e.x, y: e.y, node: this.paper.querySelector(`.fsp-el[data-id="${e.id}"]`) })),
				c,
				moved: false,
			};
			ev.preventDefault();
			return;
		}
		const ctr = t.closest(".fsp-ctr");
		if (ctr) {
			const c = store.container(ctr.dataset.key);
			if (t.closest(".fsp-ctr-tag") || !c.ref.elements) {
				const th = t.closest("th[data-col]");
				store.activate(c.kind, c.key);
				if (th) this.studio.focus_column(c.key, th.dataset.col);
				return;
			}
			const p = this.to_mm(ev, ctr);
			this.drag = { mode: "marquee", c, node: ctr, x0: p.x, y0: p.y, additive: ev.shiftKey, moved: false };
			ev.preventDefault();
			return;
		}
		if (t.closest(".fsp-stage")) store.clear_selection();
	}

	on_move(ev) {
		const d = this.drag;
		if (!d) return;
		const s = this.scale;
		if (d.mode === "height") {
			const nh = clamp(d.start_h + (ev.clientY - d.start_y) / s, 1, 2000);
			const snapped = ev.altKey ? nh : Math.round(nh * 2) / 2;
			d.c.ref.height = round(snapped, 1);
			const node = this.container_node(d.c.key);
			if (node) {
				node.querySelector(".fsp-ctr-inner").style.height = d.c.ref.height + "mm";
				node.querySelector(".fsp-ctr-size").textContent = d.c.ref.height + " mm";
			}
			d.moved = true;
			return;
		}
		if (d.mode === "move") {
			let dx = (ev.clientX - d.sx) / s;
			let dy = (ev.clientY - d.sy) / s;
			if (!d.moved && Math.abs(dx) + Math.abs(dy) < 0.6) return;
			d.moved = true;
			if (ev.shiftKey) Math.abs(dx) > Math.abs(dy) ? (dy = 0) : (dx = 0);
			const lead = d.items.find((i) => i.e.id === d.id) || d.items[0];
			let gx = null,
				gy = null;
			if (this.snap && !ev.altKey && d.c) {
				const cinfo = this.cinfo(d.c);
				const cand = this.snap_candidates(cinfo, new Set(d.items.map((i) => i.e.id)));
				const nx = lead.x + dx,
					ny = lead.y + dy;
				const sx = this.snap_value([nx, nx + lead.e.w / 2, nx + lead.e.w], cand.xs, true);
				const sy = this.snap_value([ny, ny + lead.e.h / 2, ny + lead.e.h], cand.ys, true);
				dx += sx.d;
				dy += sy.d;
				gx = sx.at;
				gy = sy.at;
			}
			for (const it of d.items) {
				it.e.x = round(it.x + dx, 2);
				it.e.y = round(it.y + dy, 2);
				if (it.node) {
					it.node.style.left = it.e.x + "mm";
					it.node.style.top = it.e.y + "mm";
				}
			}
			const cnode = this.container_node(d.c.key);
			if (cnode) this.show_guides(cnode, gx, gy);
			this.studio.status(`X ${round(lead.e.x, 1)}  Y ${round(lead.e.y, 1)} mm`);
			return;
		}
		if (d.mode === "resize") {
			const e = this.store.element(d.id);
			const dx = (ev.clientX - d.sx) / s;
			const dy = (ev.clientY - d.sy) / s;
			let { x, y, w, h: hh } = d.start;
			const k = d.h;
			if (k.includes("e")) w = d.start.w + dx;
			if (k.includes("s")) hh = d.start.h + dy;
			if (k.includes("w")) {
				w = d.start.w - dx;
				x = d.start.x + dx;
			}
			if (k.includes("n")) {
				hh = d.start.h - dy;
				y = d.start.y + dy;
			}
			if (ev.shiftKey && k.length === 2 && d.start.h > 0) {
				const ratio = d.start.w / d.start.h;
				if (Math.abs(w - d.start.w) > Math.abs(hh - d.start.h) * ratio) hh = w / ratio;
				else w = hh * ratio;
				if (k.includes("w")) x = d.start.x + d.start.w - w;
				if (k.includes("n")) y = d.start.y + d.start.h - hh;
			}
			let gx = null,
				gy = null;
			if (this.snap && !ev.altKey) {
				const cand = this.snap_candidates(this.cinfo(d.c), new Set([d.id]));
				if (k.includes("e")) {
					const r = this.snap_value([x + w], cand.xs, true);
					w += r.d;
					gx = r.at;
				}
				if (k.includes("w")) {
					const r = this.snap_value([x], cand.xs, true);
					x += r.d;
					w -= r.d;
					gx = r.at;
				}
				if (k.includes("s")) {
					const r = this.snap_value([y + hh], cand.ys, true);
					hh += r.d;
					gy = r.at;
				}
				if (k.includes("n")) {
					const r = this.snap_value([y], cand.ys, true);
					y += r.d;
					hh -= r.d;
					gy = r.at;
				}
			}
			w = Math.max(w, 0.5);
			hh = Math.max(hh, 0.3);
			Object.assign(e, { x: round(x), y: round(y), w: round(w), h: round(hh) });
			Object.assign(d.node.style, { left: e.x + "mm", top: e.y + "mm", width: e.w + "mm", height: e.h + "mm" });
			this.show_guides(this.container_node(d.c.key), gx, gy);
			this.studio.status(`W ${round(e.w, 1)}  H ${round(e.h, 1)} mm`);
			d.moved = true;
			return;
		}
		if (d.mode === "marquee") {
			const p = this.to_mm(ev, d.node);
			const x = Math.min(p.x, d.x0),
				y = Math.min(p.y, d.y0);
			const w = Math.abs(p.x - d.x0),
				hh = Math.abs(p.y - d.y0);
			if (w + hh < 0.8 && !d.moved) return;
			d.moved = true;
			let m = d.node.querySelector(".fsp-marquee");
			if (!m) {
				m = h("div", { class: "fsp-marquee" });
				d.node.querySelector(".fsp-ctr-inner").appendChild(m);
			}
			Object.assign(m.style, { left: x + "mm", top: y + "mm", width: w + "mm", height: hh + "mm" });
			d.rect = { x, y, w, h: hh };
		}
	}

	on_up(ev) {
		const d = this.drag;
		this.drag = null;
		if (!d) return;
		this.clear_guides();
		this.studio.status("");
		if (d.mode === "height") {
			if (d.moved) this.store.commit("height");
			return;
		}
		if (d.mode === "move") {
			if (!d.moved) return;
			// dropped into another container?
			if (d.items.length === 1) {
				const under = document.elementsFromPoint(ev.clientX, ev.clientY).find((n) => n.classList && n.classList.contains("fsp-ctr"));
				if (under && under.dataset.key !== d.c.key) {
					const target = this.store.container(under.dataset.key);
					if (target && target.ref.elements) {
						const p = this.to_mm(ev, under);
						const e = d.items[0].e;
						const grab_dy = (d.sy - d.items[0].node.getBoundingClientRect().top) / this.scale;
						this.store.move_to_container(e.id, target.key, round(p.y - Math.max(grab_dy, 0), 2));
					}
				}
			}
			this.store.commit("move");
			return;
		}
		if (d.mode === "resize") {
			if (d.moved) this.store.commit("resize");
			return;
		}
		if (d.mode === "marquee") {
			if (!d.moved || !d.rect) {
				this.store.activate(d.c.kind, d.c.key);
				return;
			}
			const r = d.rect;
			const ids = (d.c.ref.elements || [])
				.filter((e) => !e.locked && e.x < r.x + r.w && e.x + e.w > r.x && e.y < r.y + r.h && e.y + e.h > r.y)
				.map((e) => e.id);
			if (ids.length) this.store.select(ids, d.additive);
			else if (!d.additive) this.store.clear_selection();
		}
	}

	cinfo(c) {
		return { ref: c.ref, cw: content_width(this.store.design), h: c.ref.height || 0 };
	}

	// ------------------------------------------------------------------ inline text editing

	on_dblclick(ev) {
		const node = ev.target.closest(".fsp-el");
		if (!node) {
			const ctr = ev.target.closest(".fsp-ctr");
			if (ctr && !ev.target.closest(".fsp-ctr-tag")) {
				const c = this.store.container(ctr.dataset.key);
				if (c && c.ref.elements) {
					const p = this.to_mm(ev, ctr);
					this.studio.add_element_at("text", c.key, p.x, p.y);
				}
			}
			return;
		}
		const e = this.store.element(node.dataset.id);
		if (!e || e.locked || !["text", "rich_text"].includes(e.type) || (e.type === "rich_text" && e.props.field)) return;
		this.start_inline_edit(e, node);
	}

	start_inline_edit(e, node) {
		const ta = h("textarea", { class: "fsp-inline-edit" });
		ta.value = e.props.text || "";
		Object.assign(ta.style, {
			fontSize: e.style.font_size + "pt",
			fontWeight: e.style.font_weight,
			textAlign: e.style.align,
			lineHeight: e.style.line_height,
		});
		node.appendChild(ta);
		this.editing = { e, ta };
		ta.focus();
		ta.select();
		ta.addEventListener("keydown", (k) => {
			k.stopPropagation();
			if (k.key === "Escape") this.finish_inline_edit(false);
			if (k.key === "Enter" && (k.ctrlKey || k.metaKey)) this.finish_inline_edit(true);
		});
		ta.addEventListener("blur", () => this.finish_inline_edit(true));
	}

	finish_inline_edit(save) {
		const ed = this.editing;
		if (!ed) return;
		this.editing = null;
		if (save && ed.ta.value !== ed.e.props.text) {
			ed.e.props.text = ed.ta.value;
			this.store.commit("text");
		} else this.render();
	}

	// ------------------------------------------------------------------ context menu

	on_context(ev) {
		const node = ev.target.closest(".fsp-el");
		const ctr = ev.target.closest(".fsp-ctr");
		if (!node && !ctr) return;
		ev.preventDefault();
		const store = this.store;
		if (node && !store.selection.includes(node.dataset.id)) store.select(node.dataset.id);
		const S = this.studio;
		const items = [];
		if (node) {
			const sel = store.selected();
			items.push(
				[__("Cut"), "Ctrl+X", () => S.cut()],
				[__("Copy"), "Ctrl+C", () => S.copy()],
				[__("Paste"), "Ctrl+V", () => S.paste()],
				[__("Duplicate"), "Ctrl+D", () => store.duplicate_selected()],
				[__("Delete"), "Del", () => store.remove_selected()],
				"-",
				[__("Bring to Front"), "Ctrl+]", () => store.reorder("front")],
				[__("Bring Forward"), "]", () => store.reorder("forward")],
				[__("Send Backward"), "[", () => store.reorder("backward")],
				[__("Send to Back"), "Ctrl+[", () => store.reorder("back")],
				"-",
				sel.length > 1 ? [__("Group"), "Ctrl+G", () => store.group_selected()] : null,
				sel.some((e) => e.group) ? [__("Ungroup"), "Ctrl+Shift+G", () => store.ungroup_selected()] : null,
				[sel.every((e) => e.locked) ? __("Unlock") : __("Lock"), "Ctrl+L", () => S.toggle_lock()],
				[sel.every((e) => e.hidden) ? __("Show in print") : __("Hide in print"), "", () => S.toggle_hidden()],
				"-",
				[__("Align left"), "", () => S.align("left")],
				[__("Align centre"), "", () => S.align("hcenter")],
				[__("Align right"), "", () => S.align("right")],
				[__("Align top"), "", () => S.align("top")],
				[__("Align middle"), "", () => S.align("vcenter")],
				[__("Align bottom"), "", () => S.align("bottom")]
			);
		} else {
			const c = store.container(ctr.dataset.key);
			if (c && c.ref.elements) {
				const p = this.to_mm(ev, ctr);
				items.push([__("Paste here"), "Ctrl+V", () => S.paste(c.key, p)]);
				items.push([__("Add text here"), "", () => S.add_element_at("text", c.key, p.x, p.y)]);
				items.push([__("Select all in this area"), "", () => store.select((c.ref.elements || []).filter((e) => !e.locked).map((e) => e.id))]);
			}
			if (c && c.kind === "section") {
				items.push("-", [__("Section settings"), "", () => store.activate("section", c.key)]);
				items.push([__("Duplicate section"), "", () => S.duplicate_section(c.key)]);
				items.push([__("Delete section"), "", () => S.delete_section(c.key)]);
			}
		}
		this.show_menu(ev.clientX, ev.clientY, items.filter((x) => x !== null));
	}

	show_menu(x, y, items) {
		document.querySelectorAll(".fsp-ctxmenu").forEach((n) => n.remove());
		const menu = h("div", { class: "fsp-ctxmenu" });
		for (const it of items) {
			if (it === "-") {
				menu.appendChild(h("div", { class: "fsp-ctx-sep" }));
				continue;
			}
			const [label, key, fn] = it;
			menu.appendChild(
				h(
					"div",
					{
						class: "fsp-ctx-item",
						onclick: () => {
							menu.remove();
							fn();
						},
					},
					h("span", null, label),
					h("kbd", null, key || "")
				)
			);
		}
		document.body.appendChild(menu);
		const r = menu.getBoundingClientRect();
		menu.style.left = Math.min(x, window.innerWidth - r.width - 8) + "px";
		menu.style.top = Math.min(y, window.innerHeight - r.height - 8) + "px";
		const close = (e) => {
			if (!menu.contains(e.target)) {
				menu.remove();
				document.removeEventListener("pointerdown", close, true);
			}
		};
		setTimeout(() => document.addEventListener("pointerdown", close, true), 0);
	}
}
