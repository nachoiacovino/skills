# Working with scans and PDFs

Adapted from [Ethical Genealogy Agent Kit](https://github.com/starl3xx/ethical-genealogy-agent-kit) (MIT).

## Rules

1. **Never overwrite the original scan.** Keep untouched originals in one folder (`originals/` or `scans/`) and save any cleaned working copy separately.
2. **Never run generative AI on handwriting, dates, or printed text.** Local neural upscalers (`SwinIR`, `Real-ESRGAN`) are only for photographs and paintings — never for parish registers, civil acts, census pages, manifests, or newspaper clippings, where invented strokes look like real ink.
3. **Verify magic bytes after every download.** Run `python3 scripts/log.py check` so an HTML error or bot-check page saved as `.jpg` never slips into your archive.
4. **Keep proportions intact** when you store normalized mark boxes (`x, y, w, h`) on a scan.

## Deterministic cleanup for faint manuscripts (zero generative AI)

When iron-gall ink on old paper is hard to read, work on a copy with standard optical steps only:
- Mask dark scanner borders (`L < 45` connected to the edge) before evening out page lighting so bindings don't create bright halos.
- Weight the blue channel higher to separate faded brown ink from warm/yellowed paper.
- Level shadows and fold creases smoothly, then inspect zoomed 100% crops side by side against the untouched original to verify no thin stroke disappeared.
- For photographs only: auto-detect B&W/sepia before any RGB upscaler so it never adds colour fringes, and keep grain rather than smoothing faces plastic.

## Adding a searchable text layer to printed PDFs (`scripts/ocr_pdfs.py`)

For big printed PDFs (newspapers, military lists, directories, printed books), `scripts/ocr_pdfs.py` wraps local `ocrmypdf --skip-text --optimize 1 --output-type pdf` to embed an invisible searchable text layer without altering the scanned pixels:

```sh
# Install once: brew install ocrmypdf tesseract
python3 scripts/ocr_pdfs.py --dry-run newspapers/
python3 scripts/ocr_pdfs.py --lang eng+ita newspapers/1895-06-12.pdf
python3 scripts/ocr_pdfs.py --deskew --backup-dir ./originals newspapers/
```
