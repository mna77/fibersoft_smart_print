# Fibersoft Smart Print Studio

A visual print designer and template manager for **Fibersoft ERP (v15)**.

Open a document, pick a professional template, drag fields onto the page, see the real
document data while you design, preview the actual PDF and print. No HTML, CSS or Jinja needed.

Designs are published as standard **Print Formats**, so they work everywhere printing already
works: the Print button, PDF download, email attachments, bulk printing from list views and
apps that send documents as PDF (e.g. WhatsApp integrations).

---

## Highlights

- **Visual editor**: drag & drop, resize with handles, smart alignment guides and snapping, grid,
  ruler, zoom / fit, undo / redo (120 steps), copy / paste / duplicate, group / ungroup, lock,
  layers, keyboard shortcuts, right-click menu, double-click text editing, multi-select with a
  selection rectangle.
- **Real data on the canvas**: choose a sample document and every field shows its real,
  formatted value (rendered by the same engine that makes the PDF).
- **220+ ready-made designs**: 10 styles (Modern Professional, Corporate, Minimal, Elegant,
  Premium, Classic, Compact, Retail 80 mm receipt, Manufacturing, Financial) × 18 document types,
  plus a generated layout for **any** other document type, including your own.
- **Fields**: standard and custom fields, child tables, linked records (e.g. `customer.territory`),
  company details, the company's bank account, the party record, amount in words, print date …
- **Table designer**: multiple tables per document, drag to reorder columns, widths, headings,
  alignment, number / currency / date formats, conditional columns, auto-hide empty columns,
  zebra rows, borders, totals (sum / count / average), row filters, images in rows, long
  descriptions, repeated header on every page, rows never split across pages.
- **Page setup**: A4, A5, A3, Letter, Legal or custom (e.g. 80 mm receipts), portrait / landscape,
  margins, page header and footer on every page (optionally different on the first page),
  page numbers "Page N of M", page breaks.
- **Branding**: themes (colours + fonts) applied across templates, uploaded fonts, logos,
  signatures, stamps, background images, dynamic watermarks (e.g. "Draft" only on drafts).
- **Barcodes & QR codes** generated on the server (Code 128, QR) — no external services.
- **RTL / Urdu** documents (Urdu text prints with the Noto Nastaliq font when installed).
- **Template management**: library, search & filter, save as new, duplicate, import / export
  (`.smartprint.json`), version history with restore, default per document type, company /
  user / single-document rules, private or shared templates, role permissions.
- **Optional AI assistant** (OpenAI, Anthropic or any OpenAI-compatible endpoint): generate a
  layout from a description or get improvement suggestions. Off unless configured — printing never
  depends on it. Built-in, non-AI tools cover auto-align and overlap / overflow detection.
- **Print audit log**, batch PDF of many documents, safe sandboxed expressions.

See [docs/FEATURES.md](docs/FEATURES.md) for the full feature list and status.

---

## Installation

Requirements: a v15 bench with the Fibersoft ERP apps installed and `wkhtmltopdf 0.12.6 (with patched qt)`
— the same requirement as standard PDF printing. No extra Python or Node packages are needed.

```bash
cd ~/frappe-bench
bench get-app https://github.com/mna77/fibersoft_smart_print.git
bench --site your-site.com install-app fibersoft_smart_print
bench build --app fibersoft_smart_print
bench restart
```

Optional, for Urdu / Arabic documents (on the server):

```bash
sudo apt install fonts-noto-core fonts-noto-extra
```

Then give designers the **Smart Print Designer** role (System Managers already have access) and open
**Smart Print** from the desk sidebar, or **Smart Print Studio** from the app switcher.

### Updating

```bash
bench update --apps fibersoft_smart_print   # or: cd apps/fibersoft_smart_print && git pull
bench --site your-site.com migrate
bench build --app fibersoft_smart_print
bench restart
```

### Uninstalling

```bash
bench --site your-site.com uninstall-app fibersoft_smart_print
```

Uninstalling removes the Print Formats the app published, its Property Setter on
`Print Format.pdf_generator`, and its own DocTypes. No core files are ever modified.

---

## How it works (architecture)

```
Smart Print Studio (desk page, plain JS, no external libraries)
        │  design JSON (mm units)
        ▼
Smart Print Template  ──on save──►  Print Format (Jinja stub: {{ smart_print_render(doc, "Template") }})
        │                                  │
        │                                  ▼
        └──────────────►  Renderer (Python): design + document ──► HTML + CSS
                                                   │
                         standard PDF engine (wkhtmltopdf) + page header/footer bands
                                                   │
                         overlay step (pypdf): watermark / background on every page
```

- **Layout model.** The page header and footer are fixed-height bands of freely positioned
  elements, printed on every page by the PDF engine. The body is a stack of *sections*: free
  sections (absolute positioning in millimetres), table sections (grow and paginate with
  the data) and page breaks. This keeps Canva-style freedom while tables can run over many pages.
- **One renderer.** The same server code renders the PDF, the browser print view, the studio's
  live preview and the real values on the canvas, so the editor matches the output.
- **Integration.** Each template is published as a normal Print Format (type Jinja, module
  *Smart Print*). Defaults use the standard `default_print_format` property. A small desk script
  adds "Design in Smart Print Studio" to form menus and applies template rules to the Print button.
- **PDF generator hook.** Published formats use the generator name "Smart Print", registered
  through the standard `pdf_generator` hook. It calls the normal PDF engine and then adds page-level
  watermarks / background images. On a build without that hook, formats still print through the
  normal engine (watermarks and backgrounds are then skipped).
- **Security.** All API methods check roles and document permissions on the server. Designs are
  normalised and sanitised (colours, fonts, image sources) before storage. Images are inlined only
  from the site's own files (no network fetches, path traversal blocked; private files only if the
  user may read them). Expressions run in the RestrictedPython sandbox with read-only copies of
  the document and a blocklist (no imports, no attribute magic, no database access). Linked-record
  values respect read permissions unless a System Manager turns that off.

### DocTypes

| DocType | Purpose |
|---|---|
| Smart Print Template | The design, page setup, theme, company, visibility, default flag and linked Print Format |
| Smart Print Template Version | Version history (last 50 per template) |
| Smart Print Asset | Logos, signatures, stamps, images, backgrounds, icons, fonts |
| Smart Print Theme | Reusable colours and fonts |
| Smart Print Rule | Use a template for a company, a user or one specific document |
| Smart Print Settings | Defaults, expression switch, batch limit, audit log, optional AI provider |
| Smart Print Log | Print audit log (PDF, preview, batch, save, restore, import, export, AI) |

### Running the test suite

On a site with sample documents (Sales and Purchase Invoices):

```bash
bench --site your-site.com execute fibersoft_smart_print.tests.run_checks.run
```

Results of the latest run: [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md).

## Documentation

- [User guide](docs/USER_GUIDE.md)
- [Feature list & status](docs/FEATURES.md)
- [Test results](docs/TEST_RESULTS.md)
- [Known limitations](docs/FEATURES.md#known-limitations)

## License

MIT — see [license.txt](license.txt).
