# Amjad knowledge base

One JSON file per organ. It is the only source the engine reads; `chest_review.csv` is a copy for a coder to check.

Draft: codes are not yet verified against the 2024 code books. CPT codes are owned by the AMA.

- `symptoms`: symptoms and exam reasons (`alone` = never mixed with symptoms)
- `synonyms`: wording that means a symptom (English and Arabic)
- `findings`: diagnoses in the report; `integral` symptoms are not coded with them
- `normal`: the whole study is normal
- `partial_normal`: one part is normal; the value lists findings it contradicts
- `negatable`: things a report may deny
- `lead_ins`: words dropped from the start of a sentence

## Wording rules
`knowledge/phrases.json` maps different wordings to one form (add new ones there, then a test). "consistent with / compatible with" count as uncertain.

## Folder layout
```
knowledge/
  radiology/    sections.json + xray/ ultrasound/ ct_mri/ mammography/ dexa/
  cardiology/   sections.json + files
  clinic/       sections.json + files
  shared/       rules used by every department
  review/       CSV files for the coder
```
- New section: add its JSON file and one entry in the department's `sections.json`.
- New department: add a folder with its own `sections.json`. No code change needed.
- A section id must be unique across departments.
