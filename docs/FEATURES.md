# Feature list & status

✅ implemented and tested · 🟡 implemented with a limitation (see notes) · 🔜 future feature

## 1. Visual designer

| Feature | Status | Notes |
|---|---|---|
| Drag & drop from sidebar, add / remove / move / resize / duplicate | ✅ | |
| WYSIWYG with real document data on the canvas | ✅ | Server-rendered values, same engine as the PDF |
| Multi-page documents | 🟡 | Flow layout: tables paginate automatically, page breaks and "start on new page" are supported. The canvas shows one continuous page with a page-end guide; *Actual PDF* preview shows every page |
| Page thumbnails & navigation | 🟡 | Template thumbnails in the gallery; page-by-page view via the PDF preview. No per-page thumbnail strip in the editor |
| Undo / redo | ✅ | 120 steps |
| Copy / paste / duplicate / delete | ✅ | Clipboard also works between templates (same browser) |
| Alignment guides & snapping | ✅ | Edges, centres, section edges, 1 mm grid; Alt disables |
| Grid & ruler | ✅ | Horizontal mm ruler |
| Zoom / fit to page | ✅ | Buttons, Ctrl+wheel, + / − |
| Layers, bring forward / send backward | ✅ | |
| Group / ungroup | ✅ | |
| Lock / unlock | ✅ | |
| Keyboard shortcuts | ✅ | See user guide |
| Right-click context menu | ✅ | |
| Left: Elements, Templates, Fields, Images, Tables, Blocks (+ Layers) | ✅ | |
| Right: Properties, Styling, Position, Typography, Settings | ✅ | |
| Top: Save, Preview, Undo, Redo, Export, Print | ✅ | |
| Inline text editing | ✅ | Double-click |
| Crash / close recovery | ✅ | Local draft per template |

## 2. Templates

| Feature | Status | Notes |
|---|---|---|
| Sales Invoice, Purchase Invoice, Quotation, Sales Order, Purchase Order, Delivery Note, Purchase Receipt, Payment Entry, Journal Entry, Stock Entry, Material Request, Pick List, Work Order, Job Card | ✅ | 10 styles each |
| Customer Statement, Supplier Statement | ✅ | Templates for Customer / Supplier with a party-ledger table (last 12 months, opening + running balance) |
| General Ledger | ✅ | "Accounting Ledger" designs print the GL entries of a voucher (Journal Entry, Sales / Purchase Invoice, Payment Entry) |
| Payment Receipt | ✅ | Receipt layout for Payment Entry |
| Salary Slip | ✅ | When the HR app is installed |
| Employee documents | 🟡 | Employee profile sheet; letters (experience, appointment) can be built from it but are not shipped |
| Custom DocTypes | ✅ | Generated layout from the DocType's fields for any type |
| Categories: Modern Professional, Corporate, Minimal, Elegant, Premium, Classic, Compact, Retail, Manufacturing, Financial | ✅ | Retail = 80 mm thermal receipt |
| Customise and save as own template | ✅ | |

## 3. Elements

Text, headings, paragraphs, company logo, images, background images, rectangles, ellipses, lines,
borders / separators, icons (22 built-in), QR codes, Code 128 barcodes, watermarks, signature
blocks, stamps, tables, dynamic fields, page numbers, headers and footers, payment information, bank
details, terms and conditions, amount in words, calculations, print date — ✅.

Transparency, opacity, rotation, spacing, margins, padding, borders, radius, shadows, absolute
positioning — ✅.

## 4. Field integration

| Feature | Status | Notes |
|---|---|---|
| Fields fetched from the selected DocType | ✅ | |
| Standard & custom fields (parent and child) | ✅ | Tested with custom fields on Sales Invoice and Sales Invoice Item |
| Child tables, multiple per document | ✅ | |
| Nested child tables | 🟡 | The framework has no child-of-child tables; linked-record fields of a row are supported (`item_code.item_group`, up to 3 levels) |
| Linked DocType information | ✅ | Permission-checked |
| Calculations, conditional fields | ✅ | Sandboxed expressions |
| Currency / date / number formatting | ✅ | Document currency aware |
| Company, customer / supplier, item, taxes, totals, payment info | ✅ | |
| Amount in words | ✅ | |

## 5. Table designer

Drag to reorder columns, add / remove, widths, headings, conditional visibility, auto-hide empty
columns, alignment, currency / number formats, row borders, alternate row colours, dynamic row height,
header repeated on every page, automatic pagination, rows not split across pages, totals (sum /
count / average), custom calculations, long descriptions (rich text kept), images in rows, multiple
tables — ✅.

🟡 Column widths are set in the properties panel (relative numbers + "Balance widths"), not by
dragging column borders on the canvas. Subtotals per page / per group are 🔜.

## 6. Styling

Font family / size / weight / colour, background, alignment, line height, letter spacing, decoration,
case, borders, radius, margins & padding, size, opacity, rotation, vertical alignment — ✅.
Custom uploaded fonts (TTF / OTF / WOFF) — ✅ (embedded into the PDF). Global themes — ✅.

## 7. Header, footer & pages

Different first-page header / footer, custom footer, page numbers and total pages, repeating company
information, repeating table headers, margins, page breaks, A4 / A5 / A3 / Letter / Legal / custom
sizes, portrait / landscape, multi-page preview — ✅.

## 8. Smart design & AI

| Feature | Status | Notes |
|---|---|---|
| Generate a layout from a text description | 🟡 | Implemented for OpenAI / Anthropic / OpenAI-compatible providers; not tested against a live provider in this build |
| Suggest layouts, fonts and colours | 🟡 | Same as above; suggestions plus "apply colours & fonts" |
| Auto-align elements | ✅ | Built-in, no AI needed |
| Detect overlapping elements / content overflow | ✅ | Built-in Design Check with Show / Fix |
| Ready-made professional invoice design | ✅ | Library |
| Convert an existing Print Format | 🟡 | Print Format Builder (drag-and-drop) formats only; HTML / Jinja formats cannot be converted and keep working unchanged |
| Core printing independent of AI | ✅ | |

## 9. Template management

Save as new, edit, duplicate, import / export, share (Shared / Private + standard document sharing),
assign to DocType, default template, version history & restore, previews, search & filter,
company-specific, user-specific, permissions — ✅.

## 10. Preview & printing

Preview with an existing document, live preview, all pages, download PDF, direct print, PDF export,
print format selection, paper size, browser printing and the standard PDF system — ✅.

🟡 *Print selected pages*: choose pages in the browser's print dialog (the studio's Print button opens
the PDF in it). 🔜 Print quality settings (the standard engine's settings apply).

## 11. Assets

Upload logos, signatures, stamps, images, backgrounds, icons and fonts; reuse across templates; image
alignment, fit / fill / stretch, transparency; File attachments with permission checks — ✅.
🟡 Cropping is done with *Fill* + position (no free-form crop tool).

## 12. Advanced

| Feature | Status |
|---|---|
| Multi-column layouts, conditional sections, hide empty fields / rows | ✅ |
| Conditional formatting | 🟡 Show / hide by condition; colour-by-condition is 🔜 (workaround: two elements with opposite conditions) |
| Dynamic watermarks, multiple currencies, amount in words, barcode / QR | ✅ |
| Expressions with strict server-side validation | ✅ |
| RTL & multilingual, Urdu and English | ✅ (Urdu needs Noto fonts on the server) |
| Print settings by company / DocType, default by user or document type | ✅ (Smart Print Rule + default flag) |
| Batch PDF, bulk printing | ✅ |
| Email-ready and WhatsApp-ready PDFs | ✅ Templates are normal Print Formats, so email and PDF-sending integrations use them |
| Print audit log, document-specific overrides | ✅ |

## 13. Integration

Proper app structure, workspace, DocTypes, role permissions (*Smart Print Designer*), server-side
validation, whitelisted and permission-checked API, standard Print Format integration, standard and
custom DocTypes, existing document permissions, no core file changes, existing Print Formats untouched,
safe install / migrate / uninstall, caching of themes / settings / linked records — ✅.

---

## Known limitations

1. **Flow pagination.** Free sections keep a fixed height and are kept on one page; a section taller
   than a page is clipped by the PDF engine. Split very tall layouts into several sections.
2. **Absolutely positioned text does not push other elements.** Long values can overflow their box;
   use *Check* to find them, give fields enough height, or put long content in table sections.
3. **Page numbers** are only filled in the PDF and only in the header / footer bands. The browser print
   view (window.print) shows the header once at the top and the footer once at the end.
4. **First-page header taller than the others** reserves the taller height on every page (the PDF
   engine uses one top margin for all pages).
5. **Watermarks and background images** are added by the app's PDF generator hook. On older v15 builds
   without the `pdf_generator` hook they are skipped (everything else prints).
6. **Fonts** must be installed on the server or uploaded as assets to appear in the PDF. Browser-only
   fonts are not available to the PDF engine.
7. **AI features** were not exercised against a live provider in this build (no API key available in the
   test environment). They are optional and isolated.
8. **Print Format conversion** works only for Print Format Builder formats.
9. **Studio requires a desktop browser** (≥ 1100 px wide recommended). It works on tablets with a
   mouse / pen but is not designed for phones.
10. **The account statement** covers the 12 months up to today (or the document's `from_date` /
    `to_date` fields if present); there is no period picker on the print dialog.
