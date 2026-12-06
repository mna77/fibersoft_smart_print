// Copyright (c) 2026, Fibersoft and contributors
frappe.ui.form.on("Smart Print Asset", {
	refresh(frm) {
		const f = frm.doc.file;
		let html = `<p class="text-muted">${__("Upload a file to see a preview.")}</p>`;
		if (f && frm.doc.asset_type === "Font") {
			const fam = (frm.doc.font_family_name || "PreviewFont").replace(/'/g, "");
			html = `<style>@font-face{font-family:'${fam}';src:url('${encodeURI(f)}')}</style>
				<div style="font-family:'${fam}';font-size:22px">The quick brown fox — 0123456789 — شکریہ</div>`;
		} else if (f) {
			html = `<div style="background:#f8fafc;border:1px solid var(--border-color);border-radius:8px;padding:12px;text-align:center">
				<img src="${encodeURI(f)}" style="max-width:100%;max-height:220px"></div>`;
		}
		frm.get_field("preview").$wrapper.html(html);
	},
	file(frm) {
		frm.trigger("refresh");
	},
});
