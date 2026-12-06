// Design state, selection and undo/redo history.
import { clone, uid } from "./util";

const MAX_HISTORY = 120;

export class Store {
	constructor(design, meta) {
		this.design = design;
		this.meta = meta; // template fields: name, template_name, doc_type, ...
		this.selection = []; // element ids
		this.active = null; // {kind: "section"|"band", id}
		this.history = [JSON.stringify(design)];
		this.pointer = 0;
		this.listeners = new Set();
		this.dirty = false;
		this._batch = 0;
	}

	on(fn) {
		this.listeners.add(fn);
		return () => this.listeners.delete(fn);
	}

	emit(reason) {
		for (const fn of this.listeners) fn(reason);
	}

	// ---------------------------------------------------------------- history

	commit(reason = "change") {
		const snap = JSON.stringify(this.design);
		if (snap === this.history[this.pointer]) {
			this.emit(reason);
			return;
		}
		this.history = this.history.slice(0, this.pointer + 1);
		this.history.push(snap);
		if (this.history.length > MAX_HISTORY) this.history.shift();
		this.pointer = this.history.length - 1;
		this.dirty = true;
		this.emit(reason);
	}

	undo() {
		if (this.pointer <= 0) return;
		this.pointer--;
		this.design = JSON.parse(this.history[this.pointer]);
		this.prune_selection();
		this.dirty = true;
		this.emit("history");
	}

	redo() {
		if (this.pointer >= this.history.length - 1) return;
		this.pointer++;
		this.design = JSON.parse(this.history[this.pointer]);
		this.prune_selection();
		this.dirty = true;
		this.emit("history");
	}

	can_undo() {
		return this.pointer > 0;
	}
	can_redo() {
		return this.pointer < this.history.length - 1;
	}

	replace(design, reason = "replace") {
		this.design = design;
		this.selection = [];
		this.active = null;
		this.commit(reason);
	}

	mark_saved() {
		this.dirty = false;
		this.emit("saved");
	}

	// ---------------------------------------------------------------- containers

	containers() {
		// every place elements can live: [{key, kind, label, ref(obj with elements), height}]
		const d = this.design;
		const out = [];
		if (d.header.enabled) {
			if (d.header.first_page.enabled)
				out.push({ key: "header_first", kind: "band", band: "header", first: true, label: __("Header (first page)"), ref: d.header.first_page });
			out.push({ key: "header", kind: "band", band: "header", first: false, label: d.header.first_page.enabled ? __("Header (other pages)") : __("Header"), ref: d.header });
		}
		for (const s of d.sections) {
			out.push({ key: s.id, kind: "section", label: s.name || __("Section"), ref: s });
		}
		if (d.footer.enabled) {
			if (d.footer.first_page.enabled)
				out.push({ key: "footer_first", kind: "band", band: "footer", first: true, label: __("Footer (first page)"), ref: d.footer.first_page });
			out.push({ key: "footer", kind: "band", band: "footer", first: false, label: d.footer.first_page.enabled ? __("Footer (other pages)") : __("Footer"), ref: d.footer });
		}
		return out;
	}

	container_of(el_id) {
		for (const c of this.containers()) {
			const els = c.ref.elements;
			if (els && els.find((e) => e.id === el_id)) return c;
		}
		return null;
	}

	container(key) {
		return this.containers().find((c) => c.key === key) || null;
	}

	element(id) {
		const c = this.container_of(id);
		return c ? c.ref.elements.find((e) => e.id === id) : null;
	}

	all_elements() {
		const out = [];
		for (const c of this.containers()) for (const e of c.ref.elements || []) out.push([e, c]);
		return out;
	}

	selected() {
		return this.selection.map((id) => this.element(id)).filter(Boolean);
	}

	section(id) {
		return this.design.sections.find((s) => s.id === id) || null;
	}

	prune_selection() {
		this.selection = this.selection.filter((id) => this.element(id));
		if (this.active && this.active.kind === "section" && !this.section(this.active.id)) this.active = null;
	}

	// ---------------------------------------------------------------- selection

	select(ids, additive = false) {
		ids = Array.isArray(ids) ? ids : [ids];
		// expand groups
		const expanded = new Set(additive ? this.selection : []);
		for (const id of ids) {
			const el = this.element(id);
			if (!el) continue;
			if (el.group) {
				for (const [e] of this.all_elements()) if (e.group === el.group) expanded.add(e.id);
			} else expanded.add(id);
		}
		this.selection = [...expanded];
		if (this.selection.length) this.active = null;
		this.emit("selection");
	}

	toggle(id) {
		if (this.selection.includes(id)) {
			const el = this.element(id);
			const drop = new Set([id]);
			if (el && el.group) for (const [e] of this.all_elements()) if (e.group === el.group) drop.add(e.id);
			this.selection = this.selection.filter((x) => !drop.has(x));
			this.emit("selection");
		} else this.select(id, true);
	}

	clear_selection() {
		if (!this.selection.length && !this.active) return;
		this.selection = [];
		this.active = null;
		this.emit("selection");
	}

	activate(kind, id) {
		this.selection = [];
		this.active = { kind, id };
		this.emit("selection");
	}

	// ---------------------------------------------------------------- element ops

	add_element(container_key, el, select = true) {
		const c = this.container(container_key);
		if (!c || !c.ref.elements) return null;
		const maxz = Math.max(0, ...c.ref.elements.map((e) => e.z || 0));
		el.z = maxz + 1;
		c.ref.elements.push(el);
		if (select) this.selection = [el.id];
		this.commit("add");
		return el;
	}

	remove_selected() {
		const ids = new Set(this.selection.filter((id) => !(this.element(id) || {}).locked));
		if (!ids.size) return;
		for (const c of this.containers()) if (c.ref.elements) c.ref.elements = c.ref.elements.filter((e) => !ids.has(e.id));
		this.selection = [];
		this.commit("delete");
	}

	duplicate_selected(offset = 3) {
		const map = {};
		const new_ids = [];
		const groups = {};
		for (const id of this.selection) {
			const c = this.container_of(id);
			const el = this.element(id);
			if (!c || !el) continue;
			const copy = clone(el);
			copy.id = uid();
			copy.x += offset;
			copy.y += offset;
			copy.locked = false;
			if (copy.group) copy.group = groups[copy.group] = groups[copy.group] || uid("g");
			copy.z = Math.max(0, ...c.ref.elements.map((e) => e.z || 0)) + 1;
			c.ref.elements.push(copy);
			map[id] = copy.id;
			new_ids.push(copy.id);
		}
		this.selection = new_ids;
		this.commit("duplicate");
	}

	paste(items, container_key, at = null) {
		const c = this.container(container_key) || this.containers().find((x) => x.ref.elements);
		if (!c) return;
		const groups = {};
		const minx = Math.min(...items.map((e) => e.x));
		const miny = Math.min(...items.map((e) => e.y));
		const ids = [];
		for (const src of items) {
			const el = clone(src);
			el.id = uid();
			if (el.group) el.group = groups[el.group] = groups[el.group] || uid("g");
			if (at) {
				el.x = at.x + (src.x - minx);
				el.y = at.y + (src.y - miny);
			} else {
				el.x += 4;
				el.y += 4;
			}
			el.z = Math.max(0, ...c.ref.elements.map((e) => e.z || 0)) + 1;
			c.ref.elements.push(el);
			ids.push(el.id);
		}
		this.selection = ids;
		this.commit("paste");
	}

	update_selected(fn, reason = "edit") {
		for (const el of this.selected()) fn(el);
		this.commit(reason);
	}

	move_to_container(el_id, target_key, dy_mm) {
		const from = this.container_of(el_id);
		const to = this.container(target_key);
		if (!from || !to || !to.ref.elements || from.key === to.key) return;
		const el = from.ref.elements.find((e) => e.id === el_id);
		from.ref.elements = from.ref.elements.filter((e) => e.id !== el_id);
		el.y = Math.max(0, dy_mm);
		el.z = Math.max(0, ...to.ref.elements.map((e) => e.z || 0)) + 1;
		to.ref.elements.push(el);
	}

	// z-order within each element's own container
	reorder(mode) {
		const by_container = {};
		for (const id of this.selection) {
			const c = this.container_of(id);
			if (c) (by_container[c.key] = by_container[c.key] || { c, ids: new Set() }).ids.add(id);
		}
		for (const { c, ids } of Object.values(by_container)) {
			const els = c.ref.elements.slice().sort((a, b) => a.z - b.z);
			let order = els.map((e) => e.id);
			if (mode === "front") order = order.filter((i) => !ids.has(i)).concat(order.filter((i) => ids.has(i)));
			else if (mode === "back") order = order.filter((i) => ids.has(i)).concat(order.filter((i) => !ids.has(i)));
			else if (mode === "forward") {
				for (let i = order.length - 2; i >= 0; i--)
					if (ids.has(order[i]) && !ids.has(order[i + 1])) [order[i], order[i + 1]] = [order[i + 1], order[i]];
			} else if (mode === "backward") {
				for (let i = 1; i < order.length; i++)
					if (ids.has(order[i]) && !ids.has(order[i - 1])) [order[i], order[i - 1]] = [order[i - 1], order[i]];
			}
			order.forEach((id, idx) => (c.ref.elements.find((e) => e.id === id).z = idx + 1));
		}
		this.commit("order");
	}

	group_selected() {
		if (this.selection.length < 2) return;
		const g = uid("g");
		for (const el of this.selected()) el.group = g;
		this.commit("group");
	}

	ungroup_selected() {
		for (const el of this.selected()) el.group = null;
		this.commit("ungroup");
	}

	// ---------------------------------------------------------------- sections

	add_section(section, after_id = null) {
		const list = this.design.sections;
		const idx = after_id ? list.findIndex((s) => s.id === after_id) : -1;
		if (idx >= 0) list.splice(idx + 1, 0, section);
		else list.push(section);
		this.active = { kind: "section", id: section.id };
		this.selection = [];
		this.commit("add-section");
		return section;
	}

	remove_section(id) {
		this.design.sections = this.design.sections.filter((s) => s.id !== id);
		if (this.active && this.active.id === id) this.active = null;
		this.prune_selection();
		this.commit("remove-section");
	}

	move_section(id, dir) {
		const list = this.design.sections;
		const i = list.findIndex((s) => s.id === id);
		const j = i + dir;
		if (i < 0 || j < 0 || j >= list.length) return;
		[list[i], list[j]] = [list[j], list[i]];
		this.commit("move-section");
	}
}
