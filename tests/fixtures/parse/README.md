# parse fixtures

These self-written files contain synthetic content.

- `table-formula.docx` has a two-column table and the formula `E = mc²`.
- `two-slides.pptx` has distinct text on each of two slides.
- `two-pages.pdf` has distinct text on each of two pages.

The PDF anchor test uses Docling's native PDF pipeline. It reads encoded text
without downloading layout model weights. DOCX tests check the table and formula
blocks through the configured parser.
