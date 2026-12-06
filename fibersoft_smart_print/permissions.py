import frappe

DESIGNER_ROLES = {"System Manager", "Smart Print Designer"}


def _is_admin(user):
	return user == "Administrator" or "System Manager" in frappe.get_roles(user)


def template_query(user=None):
	user = user or frappe.session.user
	if _is_admin(user):
		return ""
	u = frappe.db.escape(user)
	return f"(`tabSmart Print Template`.visibility != 'Private' or `tabSmart Print Template`.owner = {u})"


def template_has_permission(doc, ptype=None, user=None):
	user = user or frappe.session.user
	if _is_admin(user):
		return True
	if doc.get("visibility") == "Private" and doc.owner != user:
		return False
	return None  # fall back to role permissions


def asset_query(user=None):
	user = user or frappe.session.user
	if _is_admin(user):
		return ""
	u = frappe.db.escape(user)
	return f"(`tabSmart Print Asset`.visibility != 'Private' or `tabSmart Print Asset`.owner = {u})"


def asset_has_permission(doc, ptype=None, user=None):
	user = user or frappe.session.user
	if _is_admin(user):
		return True
	if doc.get("visibility") == "Private" and doc.owner != user:
		return False
	return None
