# Blank-form textual coverage gate

The goal is to preserve **all information needed to read a form**, not to require pixel-identical frames.
This is a text-completeness gate for a particular original PDF revision, **not a statement that its copy is legally valid or accepted by an authority**, nor a checker of filled applicant values.

## Responsibility and use

- The existing [Tokyo intake / text-layer benchmark](tokyo_pdf_text_layer.md) stores official references, SHA256 and measurements. Do not publish the original PDF, a full transcription, images, coordinates, fonts or applicants' data when redistribution is not established.
- Existing PyMuPDF native text extraction, the fixed kana-power-context CPU OCR pathway (see benchmark), and Ironmate's TOON serialization remain the providers. The caller reads and matches independent original text regions, not just individual glyph accuracy. No new OCR engine, parser, renderer, or runtime dependency is introduced here.
- This Aoi research contract combines original, candidate, review, and final-output observations. Portfolio can pass the final SVG/PDF text by stable per-page region IDs; use BTK for actual visibility, clipping, and print/export evidence, independently of this comparison. Don't claim a font or layout is supported merely because the string matches.
- The official form's source SHA256 binds the original and observations. A new revision must have a new verified inventory. Obtain the original URL from the existing source registration, not by guessing from a title.

The application can use **native text first**, then run OCR only on missing/incorrect/unsupported regions (including scanned pages, printed instructions and text in image regions). A reviewer checks those regions against the original and confirms or corrects their literal text. Native text still needs comparison with an independently reviewed original inventory. The original inventory, including any intentionally blank page, and the final output inventory are checked separately from candidate string matches. Region assignment is not inferred by this gate. A missing, extra, unknown, or not-reviewed region/page leaves coverage incomplete. Enumerate required options and notes as independent instruction regions, not merged into nearby field labels. Expected pages must be in original physical order; observed pages list their original page IDs in actual output physical order, including blank pages. Never sort or fill missing IDs from the original when observing the output. The receipt reports `page_sequence_matches` separately: even a rearranged document with every region text matching is incomplete. Same wording on two pages is two checks. A filled applicant value or placeholder is not a replacement for a printed label.

Expected input is a dict parsed with the existing TOON codec. Use per-page region IDs (ASCII identifiers) from an independent inventory, not generated from the very OCR which is being assessed. Only these fields are accepted:

```toon
source_sha256: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
pages[1]:
  - number: 1
    inventory_verified: true
    regions[2]{id,kind,text}:
      name,field-label,試験用の氏名欄
      note,instruction,内容を確認してください。
```

The observation with the same source hash uses the same page number, independently checked output inventory, and each region's native text (or null), OCR candidates, reviewed text (or null), and actual final-output text (or null). For example, the image-only name region has a plausible candidate which still needs explicit review; the output text is read from the produced document:

```toon
source_sha256: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
pages[1]:
  - number: 1
    inventory_checked: true
    regions[2]:
      - id: name
        native: null
        ocr_candidates[2]: 試験用の氏名欄,試験用の姓名欄
        reviewed_text: null
        rendered: 試験用の氏名欄
      - id: note
        native: 内容を確認してください。
        ocr_candidates[0]:
        reviewed_text: null
        rendered: 内容を確認してください。
```

Call `audit_text_coverage(expected, observed)` from [research/pdf_text_coverage.py](pdf_text_coverage.py). Receipts include per-page and per-kind counters, source and output states, page-sequence match, region IDs and source SHA, but no expected/recognized/corrected/output strings. The comparison uses NFC and equivalent line endings only; spacing, width variants, numbers, case and punctuation changes are not silently normalized. The synthetic example above remains incomplete until the reviewer verifies the name region. Store the receipt's coverage flag separately from layout measurements, official-reuse rights, legal submission suitability, input completeness and revision availability. Only publish source identifiers and metrics as allowed; local working inventories can contain copyrighted text, so do not include them in public fixtures.

## Synthetic independent check (2026-12-30 JST)

PyMuPDF 1.26.6 in-memory PDF, two deliberately synthetic blank pages: page 1 native Japanese (heading, field label, instruction), page 2 raster-only (English field label and instruction).
Page 1 native extraction (rawdict) returned 3/3 exact regions; page 2 returned zero native text regions. An independent local Tesseract 5.5.0 English check of the two known raster line crops at 4x recognized 2/2. This was an already installed local comparator, **not** an OCR engine added to Aoi or Portfolio, and not a result for the existing kana-power model. No external services, official sources, or real values were used. The final PDF was separately generated and its own rawdict native text read back before comparison.

| Condition | Source verified | Output text exact | Expected coverage gate |
| --- | ---: | ---: | --- |
| Native + unreviewed OCR | 3/5 | 5/5 | incomplete |
| Native + independently checked OCR | 5/5 | 5/5 | complete |
| Same verified text shifted by 1 pt | 5/5 | 5/5 | complete |
| Final output drops page 2 instruction | 5/5 | 4/5 | incomplete |

All four gate verdicts agreed with the synthetic expectations. This is not document-wide OCR accuracy, browser printing, a visual result for real forms, or a guarantee that the original information has been independently enumerated by an automatic extractor. The stdlib unit suite tests negative cases (missing / extra page or region, no inventory check, unreviewed/wrong OCR, wrong original SHA, bad records, missing instruction despite correct extraction, exact Unicode distinctions) and coverage counters. Run `python -B -m unittest discover -s tests -p test_pdf_text_coverage.py` from the Aoi source checkout.

The two TOON examples and resulting receipt were also loaded and round-tripped with the actual pinned vendor TOON 4.4 codec, without creating any new syntax or data format. The CI test calls Aoi's existing Ironmate adapter for this same check. The read-only local environment executed the ten core tests in memory; the adapter-level test awaits the normal source-checkout CI.
