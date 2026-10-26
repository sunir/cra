# RC431 bilingual input/output contract

RC431 is a T2 supporting input for requesting re-appropriation of statute-barred T2 credits to an established debt. CRA's English and French pages provide 2021 accessible fillable PDFs and instruct filers to download them and open them with Acrobat Reader. The captured purpose text and source URLs are stored in the language-specific manifests. This edition is identified as `RC431-2021`; its year is the PDF edition, not the taxpayer's fiscal period.

- [English CRA page and fillable PDF](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/rc431.html) · [PDF](https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/rc431/rc431-fill-21e.pdf)
- [French CRA page and fillable PDF](https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/formulaires/rc431.html) · [PDF](https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/rc431/rc431-fill-21f.pdf)

The deterministic normalizer uses localized XFA accessible labels and exact field paths, then checks the corresponding PDF widgets. It exposes 43 semantic fields per language, with the same canonical IDs in English and French:

| Section | Canonical inputs |
|---|---|
| Part 1 | corporation name, business number, mailing address, postal code, city, province/territory, authorized contact, telephone, alternate telephone |
| Part 2 | four statute-barred credit year-ends and four corresponding amounts |
| Part 3 | established-debt yes/no choice; four program account numbers, four year-ends, and four credit amounts |
| Part 4 | five reason checkboxes and late-filing explanation |
| Part 5 | supporting circumstances |
| Part 6 | subsequent-review yes/no choice, file number, and additional information |
| Part 7 | signing officer name, position, and date |

The seven date values remain separate typed date fields, and all four repeated table rows retain their occurrence numbers. Business and program account numbers remain strings. The mapped date-cell and multiline PDF aliases are language- and path-checked; they are not guessed from labels alone. The visible signature line has no fillable widget and is not represented as a writable field.

Both manifests pin the official PDF SHA-256 and the 43-field capability scope. Each artifact accounts for 45 mapped widgets; the five unmapped widgets are Clear Data actions. Eleven unresolved XFA paths consist of the Clear Data control and page-number metadata on five pages. Ingestion rejects changed hashes, field counts, widget counts, or exclusion paths. The whole document remains review-required even though its 43-field read/fill scope is reported supported.

`tests/test_rc431.py` removes LLM API keys, ingests both official PDFs through the public CLI, reads blank fields without identity hints, fills every field, reads the generated PDFs without hints, and checks exact values, checkboxes/radio choices, and blank-versus-zero behavior. Scope-drift checks run for both languages. The optional independent PDF.js test checks that all 43 mapped values and choice states are visible in each language. No tax calculations, eligibility decisions, letter attachment parsing, digital signature writing, or OCR are implemented.
