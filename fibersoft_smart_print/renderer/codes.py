"""QR code and Code 128 barcode generation as SVG data URIs (no external services)."""

import base64
import io
from functools import lru_cache

# Code 128 bar/space width patterns, values 0..106 (106 = stop, 7 modules wide pattern)
_C128 = (
	"212222 222122 222221 121223 121322 131222 122213 122312 132212 221213 "
	"221312 231212 112232 122132 122231 113222 123122 123221 223211 221132 "
	"221231 213212 223112 312131 311222 321122 321221 312212 322112 322211 "
	"212123 212321 232121 111323 131123 131321 112313 132113 132311 211313 "
	"231113 231311 112133 112331 132131 113123 113321 133121 313121 211331 "
	"231131 213113 213311 213131 311123 311321 331121 312113 312311 332111 "
	"314111 221411 431111 111224 111422 121124 121421 141122 141221 112214 "
	"112412 122114 122411 142112 142211 241211 221114 413111 241112 134111 "
	"111242 121142 121241 114212 124112 124211 411212 421112 421211 212141 "
	"214121 412121 111143 111341 131141 114113 114311 411113 411311 113141 "
	"114131 311141 411131 211412 211214 211232 2331112"
).split()

START_B, START_C, CODE_B, CODE_C, STOP = 104, 105, 100, 99, 106


def _encode_values(text):
	"""Return list of code values for text, using Code C for even digit runs (>=4)."""
	values = []
	i, n = 0, len(text)
	mode = None

	def digit_run(pos):
		j = pos
		while j < n and text[j].isdigit():
			j += 1
		return j - pos

	while i < n:
		run = digit_run(i)
		if run >= 4 or (run == n - i and run >= 2 and run % 2 == 0):
			use = run - (run % 2)
			if mode is None:
				values.append(START_C)
			elif mode != "C":
				values.append(CODE_C)
			mode = "C"
			for k in range(i, i + use, 2):
				values.append(int(text[k : k + 2]))
			i += use
			continue
		ch = text[i]
		code = ord(ch)
		if code < 32 or code > 126:
			ch, code = "?", 63
		if mode is None:
			values.append(START_B)
		elif mode != "B":
			values.append(CODE_B)
		mode = "B"
		values.append(code - 32)
		i += 1
	checksum = values[0]
	for pos, v in enumerate(values[1:], start=1):
		checksum += pos * v
	values.append(checksum % 103)
	values.append(STOP)
	return values


@lru_cache(maxsize=512)
def code128_svg(text, color="#000000", height=40):
	text = (text or "").strip()[:80] or " "
	modules = []
	for v in _encode_values(text):
		modules.extend(int(c) for c in _C128[v])
	quiet = 10
	total = sum(modules) + 2 * quiet
	x = quiet
	rects = []
	for idx, wdt in enumerate(modules):
		if idx % 2 == 0:
			rects.append(f'<rect x="{x}" y="0" width="{wdt}" height="{height}"/>')
		x += wdt
	svg = (
		f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total} {height}" '
		f'preserveAspectRatio="none" width="{total}" height="{height}">'
		f'<rect width="100%" height="100%" fill="#ffffff"/><g fill="{color}">{"".join(rects)}</g></svg>'
	)
	return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


@lru_cache(maxsize=512)
def qr_svg(text, color="#000000"):
	"""QR code as an SVG of solid rectangles (robust in every PDF engine)."""
	import pyqrcode

	text = (text or "").strip()[:1500] or " "
	try:
		matrix = pyqrcode.create(text, error="M", encoding="utf-8").code
	except Exception:
		matrix = pyqrcode.create(text.encode("ascii", "replace").decode(), error="M").code
	quiet = 2
	n = len(matrix) + 2 * quiet
	rects = []
	for y, row in enumerate(matrix):
		x = 0
		while x < len(row):
			if row[x]:
				start = x
				while x < len(row) and row[x]:
					x += 1
				rects.append(f'<rect x="{start + quiet}" y="{y + quiet}" width="{x - start}" height="1"/>')
			else:
				x += 1
	svg = (
		f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" width="{n * 4}" height="{n * 4}" '
		f'shape-rendering="crispEdges"><rect width="{n}" height="{n}" fill="#ffffff"/>'
		f'<g fill="{color}">{"".join(rects)}</g></svg>'
	)
	return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()
