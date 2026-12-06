"""Optional AI design assistant. Works only when an AI provider is configured in
Smart Print Settings; nothing else in the app depends on it."""

import json
import re

import frappe
import requests
from frappe import _
from frappe.utils import cint

from fibersoft_smart_print.api.studio import check_can_design, get_fields
from fibersoft_smart_print.renderer.pdf import log_action
from fibersoft_smart_print.renderer.schema import normalize_design

SCHEMA_GUIDE = """
You design print layouts for business documents. Reply with ONE JSON object only (no prose, no markdown).
Units are millimetres, font sizes are points. Content width is {cw} mm.
Design JSON shape:
{{
 "header": {{"enabled": true, "height": <mm>, "elements": [ELEMENT...]}},
 "footer": {{"enabled": true, "height": <mm>, "elements": [ELEMENT...]}},
 "sections": [
   {{"type": "free", "name": "...", "height": <mm>, "elements": [ELEMENT...]}},
   {{"type": "table", "name": "Items", "table": {{"source": "<child table fieldname>", "zebra": true,
      "border": "horizontal|grid|header|outer|none", "show_totals": true,
      "columns": [{{"label": "...", "type": "field|serial|template", "field": "<child field>",
                   "template": "{{item_code}}\\n{{item_name}}", "width": <relative number>, "align": "left|right|center",
                   "total": "none|sum"}}]}}}}
 ],
 "theme": {{"primary": "#hex", "accent": "#hex", "body": "font stack", "heading": "font stack"}}
}}
ELEMENT = {{"type": "text|field|logo|shape|line|qrcode|barcode|page_number|signature|amount_words",
  "x": <mm>, "y": <mm>, "w": <mm>, "h": <mm>,
  "props": {{ ...type specific... }},
  "style": {{"font_size": <pt>, "font_weight": "400|600|700", "color": "#hex or @primary/@accent/@muted",
            "bg": "#hex", "align": "left|center|right", "valign": "top|middle|bottom",
            "border_width": <mm>, "border_color": "#hex", "radius": <mm>}}}}
props: text -> {{"text": "Literal with {{fieldname}} tokens"}}; field -> {{"field": "<path>", "label": "...", "show_label": true|false}};
logo -> {{"source": "company"}}; line -> {{"orientation": "h|v", "thickness": 0.3}}; shape -> {{"shape": "rect|ellipse"}};
qrcode/barcode -> {{"value": "{{name}}"}}; page_number -> {{"format": "Page {{page}} of {{total}}"}};
signature -> {{"label": "Authorised Signatory"}}; amount_words -> {{"field": "grand_total"}}.
Field paths: document fields by fieldname; company.company_name, company.address, company.phone_no, company.email;
__amount_in_words; __status. Use ONLY these available fields:
{fields}
Tables available: {tables}
"""


def _settings():
	s = frappe.get_single("Smart Print Settings")
	if not cint(s.enable_ai) or not s.ai_model:
		frappe.throw(_("The AI design assistant is not configured. A System Manager can enable it in Smart Print Settings."))
	key = s.get_password("ai_api_key", raise_exception=False)
	if not key:
		frappe.throw(_("Please set the AI provider API key in Smart Print Settings"))
	return s, key


def _call(system, user):
	s, key = _settings()
	try:
		if s.ai_provider == "Anthropic":
			r = requests.post(
				"https://api.anthropic.com/v1/messages",
				headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
				json={"model": s.ai_model, "max_tokens": 8000, "system": system,
				      "messages": [{"role": "user", "content": user}]},
				timeout=120,
			)
			r.raise_for_status()
			return "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text")
		base = (s.ai_base_url or "https://api.openai.com/v1").rstrip("/") if s.ai_provider == "OpenAI Compatible" else "https://api.openai.com/v1"
		r = requests.post(
			f"{base}/chat/completions",
			headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
			json={"model": s.ai_model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
			      "temperature": 0.4},
			timeout=120,
		)
		r.raise_for_status()
		return r.json()["choices"][0]["message"]["content"]
	except requests.RequestException as e:
		frappe.log_error(title="Smart Print AI request failed")
		frappe.throw(_("The AI provider could not be reached: {0}").format(str(e)[:200]))


def _extract_json(text):
	text = (text or "").strip()
	m = re.search(r"\{.*\}", text, re.S)
	if not m:
		frappe.throw(_("The AI reply did not contain a design"))
	try:
		return json.loads(m.group(0))
	except ValueError:
		frappe.throw(_("The AI reply was not valid JSON. Please try again."))


def _field_summary(doctype):
	info = get_fields(doctype)
	fields = ", ".join(f"{f['path']} ({f['label']})" for f in info["fields"][:120])
	tables = "; ".join(
		f"{t['fieldname']}: " + ", ".join(f["path"] for f in t["fields"][:25]) for t in info["tables"][:6]
	)
	return fields, tables


@frappe.whitelist(methods=["POST"])
def generate_layout(prompt, doctype, page=None):
	check_can_design()
	page = json.loads(page) if isinstance(page, str) and page else (page or {})
	width = float(page.get("width") or 210)
	m = page.get("margin") or {}
	cw = width - float(m.get("left", 10)) - float(m.get("right", 10))
	fields, tables = _field_summary(doctype)
	system = SCHEMA_GUIDE.format(cw=round(cw, 1), fields=fields, tables=tables)
	reply = _call(system, f"Document type: {doctype}\nDesign request: {prompt}")
	design = _extract_json(reply)
	design["page"] = page or design.get("page")
	design["doc_type"] = doctype
	log_action("AI", None, None, None, details=f"generate: {prompt[:200]}", commit=False)
	return normalize_design(design)


@frappe.whitelist(methods=["POST"])
def suggest(design, doctype, question=None):
	check_can_design()
	design = normalize_design(design)
	compact = json.dumps({"page": design["page"], "header": design["header"], "footer": design["footer"],
	                      "sections": design["sections"]})[:60000]
	system = (
		"You are a senior document designer reviewing a print layout (JSON, millimetres). "
		"Give 3-8 short, specific suggestions to improve readability, alignment, spacing, hierarchy, fonts and colours. "
		"Reply as JSON: {\"suggestions\": [\"...\"], \"theme\": {\"primary\": \"#hex\", \"accent\": \"#hex\", "
		"\"body\": \"font stack\", \"heading\": \"font stack\"}}"
	)
	reply = _call(system, f"Document type: {doctype}\n{question or ''}\nLayout:\n{compact}")
	data = _extract_json(reply)
	log_action("AI", None, None, None, details="suggest", commit=False)
	return {
		"suggestions": [str(s)[:400] for s in (data.get("suggestions") or [])][:10],
		"theme": normalize_design({"theme": data.get("theme") or {}})["theme"],
	}
