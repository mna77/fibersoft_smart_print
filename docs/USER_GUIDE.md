# Smart Print Studio — User Guide

## 1. Getting started

1. Open **Smart Print** in the sidebar and click **Open Studio** (or use *Design in Smart Print Studio*
   from the ⋯ menu of any document — the studio then opens with that document as the sample).
2. Pick a **Document Type** (for example *Sales Invoice*). You see your own templates and the
   ready-made designs for that type.
3. Click a ready-made design → give it a name → **Create & edit**.
4. Change what you like, then press **Save** (Ctrl+S).
5. Open any Sales Invoice → **Print** → choose your template in the *Print Format* list.
   To make it the default, use ⋯ → *Set as default* in the studio.

## 2. The editor

| Area | What it does |
|---|---|
| Top bar | Back to templates, template name, undo / redo, zoom, grid / snapping / ruler toggles, sample document, Check, Preview, PDF, Print, Save, ⋯ more |
| Left tabs | **Elements**, **Fields**, **Tables**, **Blocks**, **Images**, **Templates**, **Layers** |
| Centre | The page. Header and footer bands are shaded; sections are stacked below each other |
| Right | Properties of whatever is selected (or document settings when nothing is selected) |
| Bottom | Hints, rendering warnings and save status |

### Page structure

- **Header / Footer** — repeat on every page of the PDF. Put the logo, company details and page
  numbers here. Tick *Different on the first page* for a bigger first-page header.
- **Sections** — blocks of freely placed elements. Drag the bottom edge to change the height.
  Hover the section's label (left of the page) for move up / down, duplicate and delete.
- **Table sections** — print the rows of a child table (Items, Taxes, Payments …). They grow with
  the data and continue on the next page with the header row repeated.
- **Page break** — content after it starts on a new page.

Add sections with the buttons under the page, from the Elements tab (*Table*, *Section*) or from
the Blocks tab.

### Adding things

- **Elements tab** — text, heading, paragraph, field, image, company logo, rectangle, ellipse,
  lines, border box, QR code, barcode, page number, signature, stamp, amount in words, terms /
  rich text, calculation, print date, icon, table, section, watermark. Click to add or drag onto
  the page.
- **Fields tab** — every field of the document including custom fields (★), child-table fields,
  company and bank details, special values (amount in words, status, printed on …) and
  **Linked records** (expand a link, e.g. *Customer → Customer Group*). Drag a field onto a section
  to create a labelled field; drag a child-table field onto a table to add a column.
- **Blocks tab** — ready-made groups: company header, bill-to, document details, totals box, amount
  in words, bank details, payment information, terms, signatures, footer line, QR verification.
- **Images tab** — upload and reuse logos, signatures, stamps, backgrounds and fonts.
- **Double-click** empty space to add a text there; double-click a text to edit it in place.

### Text with data

In any text you can insert fields with braces: `Invoice {name} dated {posting_date}`.
Use the **+ Insert field…** picker below the text box. Optional formats:

| Token | Result |
|---|---|
| `{posting_date|date:dd MMM yyyy}` | 06 Dec 2026 |
| `{grand_total|currency}` | Rs 260,190.00 |
| `{grand_total|number:0}` | 260,190 |
| `{grand_total|words}` | PKR Two Hundred … only |
| `{customer_name|upper}` | AL-NOOR MOBILES |

### Moving and arranging

- Drag to move; drag the square handles to resize (Shift keeps proportions, Alt turns off snapping).
- Pink guide lines show alignment with other elements and the centre / edges of the section.
- Arrow keys move 1 mm (Shift 5 mm, Alt 0.2 mm).
- Select several elements with Shift-click or by dragging a rectangle on empty space; the right
  panel then offers align, distribute and same width / height.
- Right-click for cut / copy / paste / duplicate / order / group / lock / hide / align.
- **Layers tab** — every element per area, with show / hide (in print) and lock toggles.

### Properties

- **Content** — the field, text, image, format etc.
- **Position & size** in millimetres, rotation, lock, hidden in print.
- **Typography** — font (including uploaded fonts and Urdu fonts), size, weight, colour, alignment,
  vertical alignment, line height, letter spacing, decoration, case.
- **Fill & border** — background, border width / style / colour / sides, radius, padding, opacity,
  shadow, clip.
- **Show only when…** — presets such as *Only on drafts*, *Only when an amount is outstanding*, or
  your own expression, e.g. `doc.discount_amount > 0`.

Colours offer *theme* choices (Theme: primary, accent …). Using them means a template follows the
theme: change the theme and every template using it changes.

### Tables

Select a table section to see its settings on the right:

- **Print rows from** — the child table (or a computed source such as *Account Statement*).
- **Columns** — click a column to edit it; drag ⠿ to reorder; ✕ to remove; *+ Add column…* for
  fields, a row number, *Combined text* (several fields in one cell, e.g. item code + name) or a
  *Calculation* (`row.qty * row.rate`). Each column has width, alignment, format, total
  (sum / count / average), bold, wrap, *Hide if empty in all rows* and a condition.
- **Table style** — borders, colours, fonts, header style, alternate row colour.
- **Rows, totals & pages** — header row, repeat on every page, keep rows together, hide empty rows,
  totals row, text when there are no rows, row filter (e.g. `row.qty > 0`).

### Document settings (click empty space)

Paper size, orientation, margins, text direction (RTL for Urdu / Arabic), theme and colour / font
overrides, watermark (text can include fields, e.g. `{__status}`, with a condition) and a page
background image.

## 3. Preview, PDF and printing

- **Sample** in the top bar chooses the document whose data appears on the canvas.
- **Preview** opens a live preview that refreshes while you work. *Page* shows the layout;
  *Actual PDF (all pages)* shows the exact PDF with real page breaks.
- **PDF** downloads the PDF; **Print** opens the browser's print dialog with the PDF (choose pages
  there).
- ⋯ → **Batch PDF** prints several documents into one PDF. List views also support the standard
  bulk *Print* action with any Smart Print template.

## 4. Managing templates

- **Save** creates a new version each time the design changes. ⋯ → **Version history** restores
  any earlier version (the current one stays in the history).
- ⋯ → **Save as new template**, **Set as default**, **Export template file**.
- On the home screen: duplicate ⧉, export ⤓, delete ✕, **Import** a `.smartprint.json` file,
  **Convert a Print Format** made with the drag-and-drop Print Format Builder.
- ⋯ → **Template settings** opens the template record: company, *Private / Shared* visibility,
  disabled flag and description.
- **Smart Print Rule** (Smart Print → Print Rules) picks a template automatically for a company,
  a user or one specific document; the most specific rule wins.

## 5. Design check and assistant

- **Check** lists overlapping elements, content outside the page, text taller than its box, missing
  or unknown fields and empty tables, with *Show* and *Fix* buttons, plus **Auto-align everything**.
- **✨ AI** (only when a System Manager configured a provider in *Smart Print Settings*): describe a
  layout to generate it, or ask for suggestions and apply recommended colours and fonts. Use Undo to
  go back.

## 6. Keyboard shortcuts

| Keys | Action |
|---|---|
| Ctrl+S | Save |
| Ctrl+Z / Ctrl+Y | Undo / redo |
| Ctrl+C / X / V | Copy / cut / paste (also between templates) |
| Ctrl+D | Duplicate |
| Delete | Delete |
| Arrows (Shift / Alt) | Move 1 mm (5 mm / 0.2 mm) |
| Ctrl+A | Select all in the current area |
| Ctrl+G / Ctrl+Shift+G | Group / ungroup |
| Ctrl+L | Lock / unlock |
| ] / [ | Bring forward / send backward (Ctrl: to front / to back) |
| Ctrl+P | Toggle preview |
| Ctrl+wheel, + / − | Zoom |
| Esc | Clear selection |

## 7. Settings (System Manager)

*Smart Print Settings*: default theme and paper size, keep audit log, allow expressions, show linked
record data without a permission check, maximum documents per batch PDF, and the optional AI
provider (provider, model, API key, base URL for compatible endpoints).

## 8. Tips

- Unsaved work is kept in your browser; if the page closes, the studio offers to restore it.
- Use *Remove space of hidden elements* on a section (e.g. totals) so hidden rows (zero discount)
  leave no gap.
- For Urdu, set text direction to *Right to left* and use the *Urdu (Nastaliq)* font; the server
  needs the Noto fonts installed (see the README).
