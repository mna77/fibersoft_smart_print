# Test results

**Environment:** fresh v15 bench (framework 15.130, Fibersoft ERP v15 apps), MariaDB 10.11, Python 3.11,
wkhtmltopdf 0.12.6.1 (patched qt), headless Chrome for UI tests. Test data: 2 companies, a company bank
account, 45 items (some with long HTML descriptions), submitted Sales Invoices with 3 and 45 rows plus a
draft, submitted Purchase Invoices with 8 and 30 rows, a custom field on Sales Invoice and on Sales
Invoice Item, a Sales User without designer rights.

The app was installed, uninstalled (Print Formats and the Property Setter were removed, no leftovers)
and installed again; all checks below were run on the reinstalled app.

## Automated end-to-end checks — 52 / 52 passed

`bench --site test.local execute fibersoft_smart_print.tests.run_checks.run`

 DONE  Total Build Time: 168.146ms
Done in 0.54s.
- ✅ All 220 library designs render
- ✅ Library designs have no overlapping text boxes  [0 overlaps]
- ✅ Sales Invoice [modern] PDF via standard print path  [4 pages 209.9x297.0mm]
- ✅ All 45 item rows printed across pages (no lost rows)  [45/45]
- ✅ Table header repeats on every page  ['Amount' x4 on 4 pages]
- ✅ Page numbers 'Page N of M' in footer
- ✅ Amount in words printed
- ✅ Bank details printed
- ✅ Submitted invoice has no draft watermark
- ✅ Sales Invoice [corporate] PDF via standard print path  [4 pages 209.9x297.0mm]
- ✅ Sales Invoice [minimal] PDF via standard print path  [4 pages 209.9x297.0mm]
- ✅ Sales Invoice [elegant] PDF via standard print path  [4 pages 209.9x297.0mm]
- ✅ Sales Invoice [premium] PDF via standard print path  [4 pages 209.9x297.0mm]
- ✅ Sales Invoice [classic] PDF via standard print path  [4 pages 209.9x297.0mm]
- ✅ Sales Invoice [compact] PDF via standard print path  [3 pages 209.9x297.0mm]
- ✅ Sales Invoice [manufacturing] PDF via standard print path  [4 pages 209.9x297.0mm]
- ✅ Sales Invoice [financial] PDF via standard print path  [4 pages 209.9x297.0mm]
- ✅ Draft invoice gets a red 'Draft' watermark on every page  [[True, True]]
- ✅ Purchase Invoice ACC-PINV-2026-00001 prints  [2 pages]
- ✅ Purchase Invoice ACC-PINV-2026-00002 prints  [3 pages]
- ✅ Custom field on document prints
- ✅ Custom field in child table prints
- ✅ Paper A5 Portrait  [148.2x209.9mm]
- ✅ Paper Letter Portrait  [215.9x279.4mm]
- ✅ Paper A4 Landscape  [297.0x209.9mm]
- ✅ Paper Legal Portrait  [215.9x355.6mm]
- ✅ Custom 80 mm receipt size  [80.1x297.0mm]
- ✅ Code 128 barcode decodes to document number  [decoded by zbar]
- ✅ QR code decodes
- ✅ RTL direction applied
- ✅ Urdu text embedded with an Urdu-capable font  [['TeXGyreHeros-Bold', 'TeXGyreHeros-Regular', 'LiberationSans', 'LiberationSans-Bold', 'NotoNastaliqUrdu-Bold', 'TeXGyreHeros-Italic']]
- ✅ Custom watermark on every page of a multi-page PDF  [[True, True, True, True]]
- ✅ Core bulk print (multiple documents in one PDF)  [5 pages]
- ✅ Dangerous expressions are rejected  [5/5]
- ✅ Safe expressions evaluate (sum over child rows)
- ✅ Path traversal in image URLs is blocked
- ✅ Company-specific rule picks template for that company
- ✅ Other company is not affected by the rule
- ✅ Document-specific override wins
- ✅ Default template becomes default Print Format
- ✅ Clearing default removes it again
- ✅ Non-designer user can print with a published template
- ✅ Studio API refuses users without the designer role
- ✅ Private templates hidden from other users
- ✅ Non-designer cannot edit templates
- ✅ Saving creates a version  [2 versions]
- ✅ Restore previous version
- ✅ Export / import round trip
- ✅ Customer statement lists invoices with running balance
- ✅ Accounting entries of a voucher print
- ✅ Print Format Builder layout converts to a design
- ✅ Direct studio PDF preview

All PDFs above were produced through the **standard print path** (`frappe.get_print(..., as_pdf=True)`,
the same call the Print button, email attachments and bulk print use), except the "Direct studio PDF
preview" check. Barcode and QR codes were rasterised at 300 dpi and decoded with zbar. Watermarks were
verified by pixel analysis on every page.

## Editor UI tests (headless Chrome, 1600×950) — all passed

| Test | Result |
|---|---|
| Studio home loads, templates gallery with live thumbnails | ✅ |
| Library for Sales Invoice: 20 designs with style chips | ✅ |
| Open template, canvas shows real invoice data | ✅ |
| Click to select, properties panel updates | ✅ |
| Arrow keys move 1 mm / Shift 5 mm; Ctrl+Z undoes | ✅ |
| Drag QR, barcode, signature tiles from the sidebar onto a section | ✅ (+1 element each) |
| Drag a custom field onto a section — shows its real value (LEA-1234) | ✅ |
| Drag a child-table custom field (IMEI) onto the item table — new column | ✅ |
| Mouse drag with snapping | ✅ |
| Resize with corner handle | ✅ (+41 × +22 px) |
| Change font size in the Typography panel — applied immediately | ✅ (14 pt) |
| Right-click menu → Duplicate, Delete key | ✅ |
| Drag a section's bottom edge to change its height | ✅ (36 → 46 mm) |
| Add a block (Signatures) as a new section | ✅ |
| Rectangle (marquee) multi-select, Ctrl+G group | ✅ (4 selected) |
| Layers tab, Templates tab (apply a library design, undo) | ✅ |
| Switch to landscape — page re-fits | ✅ |
| Live preview (page HTML) and "Actual PDF (all pages)" | ✅ |
| Ctrl+S save — new version, status "Saved · version 2" | ✅ |
| Design check dialog finds overlaps and offers fixes | ✅ |
| Form menu of a Sales Invoice shows "Design in Smart Print Studio" | ✅ |
| Browser print view (`/printview`) renders the design | ✅ |
| JavaScript errors during all UI tests | none (only the realtime socket, not running in the test bench) |

## Not tested in this build

- AI generation / suggestions against a live provider (no API key in the test environment).
- Salary Slip templates (HR app not installed on the test bench; designs are skipped automatically
  when the DocType is missing).
- Very old v15 builds without the `pdf_generator` hook (formats then print without page watermarks /
  backgrounds by design).
