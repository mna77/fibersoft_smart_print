"""Restricted expression evaluation for conditions and computed values.

Expressions are single Python expressions evaluated with the framework's RestrictedPython
sandbox (`safe_eval`). They receive read-only copies of the document (`doc`) and the
current table row (`row`) as dictionaries; they cannot call the database or write data.
"""

import frappe
from frappe.utils import cint, cstr, flt

MAX_LEN = 500
import re

BLOCKED_WORDS = re.compile(r"\b(import|lambda|exec|eval|open|globals|locals|getattr|setattr|delattr|compile|vars|frappe|yield|await)\b")


class ExpressionError(Exception):
	pass


def validate_expression(expr):
	"""Raise ExpressionError if expr is not allowed. Returns cleaned expression."""
	expr = cstr(expr).strip()
	if not expr:
		return expr
	if len(expr) > MAX_LEN:
		raise ExpressionError(f"Expression is longer than {MAX_LEN} characters")
	if "__" in expr:
		raise ExpressionError("'__' is not allowed in expressions")
	m = BLOCKED_WORDS.search(expr)
	if m:
		raise ExpressionError(f"'{m.group(1)}' is not allowed in expressions")
	if "\n" in expr or ";" in expr:
		raise ExpressionError("Only single-line expressions are allowed")
	try:
		from RestrictedPython import compile_restricted_eval

		result = compile_restricted_eval(expr, "<smart-print>")
		if result.errors:
			raise ExpressionError("; ".join(result.errors))
	except ImportError:
		compile(expr, "<smart-print>", "eval")
	except SyntaxError as e:
		raise ExpressionError(f"Syntax error: {e.msg}")
	return expr


def _to_plain(value, depth=0):
	if depth > 3:
		return None
	from frappe.model.base_document import BaseDocument

	if isinstance(value, BaseDocument):
		value = value.as_dict(no_default_fields=False, convert_dates_to_str=False)
	if isinstance(value, dict):
		return frappe._dict({k: _to_plain(v, depth + 1) for k, v in value.items() if not str(k).startswith("_")})
	if isinstance(value, (list, tuple)):
		return [_to_plain(v, depth + 1) for v in value]
	return value


class Evaluator:
	def __init__(self, doc, enabled=True):
		self.enabled = enabled
		self._doc = doc
		self._doc_plain = None
		self.errors = []

	@property
	def doc_plain(self):
		if self._doc_plain is None:
			self._doc_plain = _to_plain(self._doc) if self._doc is not None else frappe._dict()
		return self._doc_plain

	def eval(self, expr, row=None, default=None):
		expr = cstr(expr).strip()
		if not expr:
			return default
		if not self.enabled:
			return default
		try:
			validate_expression(expr)
			row_plain = _to_plain(row) if row is not None else frappe._dict()
			ctx = {
				"doc": self.doc_plain,
				"row": row_plain,
				"flt": flt,
				"cint": cint,
				"cstr": cstr,
				"abs": abs,
				"round": round,
				"len": len,
				"sum": sum,
				"min": min,
				"max": max,
			}
			return frappe.safe_eval(expr, None, ctx)
		except Exception as e:
			msg = f"{expr}: {e}"
			if msg not in self.errors:
				self.errors.append(msg[:300])
			return default

	def truthy(self, expr, row=None):
		if not cstr(expr).strip():
			return True
		if not self.enabled:
			return True
		return bool(self.eval(expr, row, default=False))
