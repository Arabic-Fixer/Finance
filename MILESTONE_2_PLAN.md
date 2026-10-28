# Milestone 2 Plan — Masking and Pseudonymization

## 1. Scope

Milestone 2 adds a headless masking workflow to `core/`. It accepts text fields from an extracted statement or another caller-provided structured text document, detects configured sensitive data, prepares a review session, applies user decisions, and returns masked structured/text output.

In scope:

- Detect the specification's sensitive-data categories: personal names; company and supplier names; IBANs and bank account numbers; email addresses; telephone numbers; tax identifiers; postal addresses; employee and customer identifiers; and user-defined confidential terms.
- Assign consistent, typed pseudonyms such as `PERSON_001` and `SUPPLIER_001`. Repeated mentions grouped as the same entity within one review session receive the same token, preserving transaction relationships.
- Represent each detection for review. The user can accept the suggested masking, remove the detected span, reject it, or edit the replacement before finalization. `accept` applies the suggested pseudonym; `remove` deletes a complete standalone identifier field only, as approved in D12.
- Return masked text fields and a masking/review report. Preserve non-sensitive structure and all financial values; masking must never silently alter dates, amounts, balances, currencies, or transaction calculations.
- Keep source text, matches, and mappings in memory only during processing. Do not add document-content persistence, logging, external AI API calls, UI, API, database, queue, or new dependencies as part of this milestone.

Out of scope:

- CSV/Excel ingestion and export; these are Milestone 3.
- PDF pixel redaction or rewriting original PDF files. Milestone 2 output is text/structured data derived from the headless core, not a safely redacted PDF.
- Cross-document or cross-customer pseudonym consistency, reversible mapping export, and OCR.
- Automatic decisions for low-confidence detections without review.

## Decisions

**D1–D12 and the name-matching and user-term decisions below are approved by the product owner on 2026-10-28, except for the bounded-limit values explicitly left for task 8 approval.** D2 was approved separately and is recorded without change.

| ID | Status | Proposed decision |
|---|---|---|
| D1 | APPROVED by the product owner on 2026-10-28 | Scope is extracted statement fields and caller-supplied text only; no PDF redaction. |
| D2 | APPROVED by the product owner on 2026-10-28 | Regional rules: prioritize Arab-world countries for every regional rule. IBAN detection uses the official IBAN Registry's per-country length/structure and MOD-97; European IBAN countries may be added as a lower-priority extra if inexpensive. Phone detection prioritizes Arab-world countries, then Europe; international `+country-code` numbers are the default, and a national-format number needs an explicitly configured country. Without that configuration, report it as uncertain and never guess. First-tier tax and national-ID coverage is limited to Saudi Arabia, UAE, Egypt, Jordan, Kuwait, Qatar, Lebanon, Morocco, and Tunisia; European tax IDs are deferred. A country's validator may be used only when an official source for its format and checksum is verified and cited; otherwise candidates remain uncertain. Unknown or unconfigured regions are uncertain and never auto-accepted. `phonenumbers` still requires separate dependency approval and is not authorized by D2. |
| D3 | APPROVED by the product owner on 2026-10-28 | A rejected detection is left unmasked. Finalization requires a separate explicit per-item override; the report counts overridden items. |
| D4 | APPROVED by the product owner on 2026-10-28 | Review decisions apply to the whole grouped entity by default. An explicit split or merge action corrects wrong groupings. |
| D5 | APPROVED by the product owner on 2026-10-28 | Pseudonyms are scoped to one in-memory review session only. No cross-session or cross-document consistency. |
| D6 | APPROVED by the product owner on 2026-10-28 | Use exactly the namespaces `PERSON`, `COMPANY`, `SUPPLIER`, `CUSTOMER`, `EMPLOYEE`, and `ACCOUNT`. |
| D7 | APPROVED by the product owner on 2026-10-28 | A validated detection (for example, an IBAN candidate with a passing checksum) is `detected`. A pattern match that fails validation or an unverified name guess is `uncertain` and always requires an individual decision. A per-category bulk accept is an explicit decision for validated detections only. Extraction row counts are untouched by masking. |
| D8 | APPROVED by the product owner on 2026-10-28 | Start with deterministic rules and owner-managed dictionaries. No NER is approved. Do not use share-alike or non-commercial model or data licenses. |
| D9 | APPROVED by the product owner on 2026-10-28 | The first masked output is a structured Python object. |
| D10 | APPROVED by the product owner on 2026-10-28 | Re-scan edited replacements for every enabled sensitive-data category before finalization; newly detected or uncertain replacements need review. |
| D11 | APPROVED by the product owner on 2026-10-28 | Review sessions are in-memory only. System-level deletion guarantees belong to Milestone 4. |
| D12 | APPROVED by the product owner on 2026-10-28 | Removal is allowed only for a complete standalone identifier field. Embedded names, organizations, addresses, and descriptive text are pseudonymized. Block removal that would break sentence or table structure. |

**APPROVED by the product owner on 2026-10-28 — transliterated and mixed-script names:** use exact normalized matching only; near-matches are uncertain merge suggestions and are never auto-grouped.

**APPROVED by the product owner on 2026-10-28 — user-defined terms:** the caller supplies a list; use exact normalized matching. Exact count/length/character bounds will be proposed in task 8 and require approval then.

## 2. Proposed modules and public API

Proposed layout:

```text
core/
├── masking/
│   ├── __init__.py
│   ├── models.py          # Fields, detections, session, decisions, output/report types
│   ├── config.py          # Jurisdiction, entity rules, user-defined terms
│   ├── detectors.py       # Local deterministic recognizers and detector protocol
│   ├── grouping.py        # Occurrence grouping and session-scoped pseudonyms
│   ├── review.py          # Review state transitions and decision validation
│   ├── transform.py       # Span-safe masking and structured output construction
│   └── report.py          # Detection/review/export counters
```

Proposed public types and functions (names are proposals, not yet an approved API):

```python
DocumentField(field_id, text, row_index=None, field_name=None)
DetectionItem(item_id, entity_id, category, field_id, start, end,
              suggested_token, method, validation_state, certainty,
              confidence, review_state)
ReviewDecision(target_id, action, replacement=None, related_entity_id=None)
CategoryBulkDecision(category, action="accept")
ReviewSession(session_id, detections, decisions)
MaskingReport(...)
MaskedDocument(fields, report)

prepare_review(fields, *, config) -> ReviewSession
apply_review_decisions(session, decisions) -> ReviewSession
finalize_masking(session) -> MaskedDocument
```

The final names and whether `prepare_review` returns a session object or a `(session, preview)` pair require product-owner approval. `DocumentField.text`, candidate previews, and the source-to-pseudonym map are content-bearing and must be marked non-repr, excluded from generic serialization, and held only in the temporary in-memory session. No disk-backed session store is part of Milestone 2.

Decision records should contain only opaque session-local IDs, an action, and—only for `edit`—the replacement text. They must not duplicate the matched source value. IDs should be random per session, not hashes of sensitive values. Replacements and previews are also sensitive and remain temporary. Avoid logging dataclass representations, exception payloads, or spans with surrounding text.

The decision action set is `accept` (apply the suggested pseudonym), `remove` (remove only a complete standalone identifier field), `reject`, and `edit` (supply replacement text). The protocol also needs explicit `override_unmasked`, `split`, and `merge` actions. `override_unmasked` targets one detection item and is required after rejection before finalization. `split` and `merge` target session-local entity IDs and update grouping explicitly. Category-level bulk acceptance is permitted only for validated `detected` items; it never decides an `uncertain` item. D12 blocks removals that would break sentence or table structure.

Suggested workflow:

1. Caller supplies extracted text fields with stable-in-session field paths and row indices where available.
2. Local detectors return occurrence spans, category, method, confidence, and validation state. Validated matches are `detected`; failed validation and unverified name guesses are `uncertain` and require individual decisions. A temporary review session groups occurrences and assigns suggested pseudonyms in first-occurrence order by category.
3. The user reviews detections and submits accept, remove, reject, or edit decisions. Entity-level decisions apply to every occurrence in the group by default; explicit split/merge actions fix incorrect groupings. A category bulk accept covers validated detections only. Removal is allowed only for complete standalone identifier fields and is blocked if it would break sentence or table structure.
4. Finalization applies accepted tokens, removals, and edits. Every uncertain item needs its own decision. A rejected item stays unmasked and requires an explicit per-item `override_unmasked` decision before finalization; count each such override. Undecided items and edited replacements with unresolved detections block finalization.
5. The result is a structured Python object with masked fields and counts. Source fields and maps remain in memory only and are discarded when the session ends. Milestone 2 makes no system-level deletion guarantee; that belongs to Milestone 4.

## 3. Detection feasibility and licensing choices

### Deterministic rules

These are practical without name/entity recognition when the required locale or field context is supplied:

- **IBAN:** candidate structure, country-specific length, and MOD-97 checksum. A valid checksum proves only format consistency, not ownership or that the value is an active account.
- **Email:** conservative address syntax and Unicode/domain policy; syntax alone cannot prove that an address exists.
- **Phone:** region-aware parsing and possible/valid-number metadata. Without a region, many national-format values are ambiguous. A permissive candidate is [`phonenumbers`](https://github.com/daviddrysdale/python-phonenumbers), Apache-2.0; adding it still requires approval and a dependency review.
- **Tax IDs and national IDs:** country-specific formats and checksum rules where authoritative rules are available. They cannot be reliably generalized without a selected jurisdiction. Unknown formats should be reported as uncertain rather than accepted as valid.
- **Account/customer/employee identifiers:** configured formats, checksums, or exact user-supplied patterns. Generic long digit sequences are ambiguous and can match amounts, references, and dates.
- **User-defined confidential terms:** exact or normalized dictionary matching. This is deterministic but only finds configured variants.
- **Postal addresses and organization names:** a user-provided dictionary or domain-specific format can catch known values; broad free-text coverage needs entity recognition and will have false positives/negatives.

### Names and entities

Personal names, supplier/company names, and unconstrained addresses generally need dictionaries, contextual heuristics, or named-entity recognition (NER). NER is not an external AI API: if considered, it must run locally with pinned model files, no document telemetry, no runtime model download, and a documented offline mode. Model weights and training-data terms must be reviewed separately from the Python package license.

Options for evaluation only; none is approved or added by this plan:

- **Rules plus owner-managed dictionaries:** no new dependency and easiest to keep deterministic/offline. High precision for known entities, weak recall for unseen spellings, transliterations, and Arabic/English variants.
- **Microsoft Presidio:** the current community project describes its software as MIT-licensed and supports pluggable recognizers and local NLP engines. It is an orchestration framework, not an accuracy guarantee; its chosen model and transitive dependencies need separate review. [Project and license](https://github.com/data-privacy-stack/presidio), [NER engine configuration](https://github.com/data-privacy-stack/presidio/blob/main/docs/analyzer/customizing_nlp_models.md).
- **spaCy with an English pipeline:** spaCy software is MIT-licensed; the `en_core_web_sm` 3.8.0 model metadata reports MIT. It can help detect English people/organizations but is not a financial-document guarantee and needs evaluation on synthetic Arabic/English data. [spaCy license](https://github.com/explosion/spaCy/blob/master/LICENSE), [model metadata, version 3.8.0](https://github.com/explosion/spacy-models/blob/master/meta/en_core_web_sm-3.8.0.json).
- **Stanza:** the software is Apache-2.0. Individual language/model packages and their training resources must be checked independently before use. [Project license](https://github.com/stanfordnlp/stanza).
- **CAMeL Tools:** the toolkit is MIT-licensed and provides Arabic NER integration, but its `ner-arabert` data package is identified with an AraBERT license. AraBERT's published custom terms include a share-alike condition, so it is **not a permissive dependency/model choice** and is excluded under proposed D8. [CAMeL Tools repository](https://github.com/CAMeL-Lab/camel_tools), [data packages](https://camel-tools.readthedocs.io/en/latest/reference/packages.html), [AraBERT license](https://github.com/aub-mind/arabert/blob/master/arabert/LICENSE).
- **CAMeLBERT Arabic NER weights:** selected model cards identify Apache-2.0 for the weights, but confirm the precise model revision, training-resource terms, and runtime/transitive licenses before approval. [Example model card](https://huggingface.co/CAMeL-Lab/bert-base-arabic-camelbert-ca-ner).

The only existing addition to `pyproject.toml` should be made after the product owner approves an option and the licensing review. The current plan adds no dependency.

## 4. Report behavior

Keep Milestone 1 extraction counts separate and unchanged:

- `rows_extracted`, `rows_flagged`, and `rows_uncertain` continue to describe extraction quality. Counts may overlap as documented in `ACCEPTANCE.md`.
- Add a separate masking report with counts for validated detections and uncertain candidates, grouped entities by category, accepted, removed, rejected, edited, unresolved, `override_unmasked`, rows containing detections, and rows with at least one accepted replacement. Keep removal counts distinct from detection and extraction-row counts.
- Do not count each PII finding as an extracted transaction row. Do not silently clear an extraction flag because a field was masked.
- A failed validation or unverified name guess is a masking uncertainty and requires an individual decision. Per-category bulk acceptance counts as an explicit decision only for validated detections. Extraction `rows_extracted`, `rows_flagged`, and `rows_uncertain` are untouched by masking.
- Export status must distinguish `complete`, `incomplete_review`, and `contains_overridden_unmasked_items` (final names TBD). An output with undecided items or a rejected item without its explicit per-item override is not finalizable. Overridden rejected detections remain unmasked and are counted.
- Report counts and warning codes only. Never include matched values in logs, report summaries, audit traces, or exception strings.

## 5. Threat model and limitations

Assets include source fields, PII matches and previews, the temporary entity-to-token map, user edits, and the masked result. Threats include accidental source leakage through logs, `repr`, tracebacks, temporary files, crash reports, or persisted review state; a false negative reaching a downstream AI tool; a false positive destroying useful context; a reversible map escaping with the output; inference from repeated pseudonyms and surrounding transaction patterns; and metadata or document fields outside the text passed to this core.

Planned controls:

- Process in memory and keep review state session-scoped. Do not create disk caches or persist source text, matches, or mappings in Milestone 2. Milestone 2 provides no system-level deletion guarantee; that belongs to Milestone 4.
- Use opaque random IDs; do not derive IDs from sensitive strings. Avoid content-bearing `repr`, logging, or errors.
- Keep the entity map in memory and discard it with the session. Do not export a reversible mapping by default. Pseudonyms preserve equality relationships and therefore remain linkable within the output; they are pseudonymization, not guaranteed anonymization.
- Validate every edit and re-run all enabled detectors on replacement text. Preserve source fields until explicit review decisions are applied; never mutate the caller's input in place. Block finalization if the edited replacement creates another unresolved candidate or collides with another entity's pseudonym.
- Treat removal as a structural transformation: do not leave broken sentence boundaries or shift table cells/financial values. Apply the D12 policy and block unsafe removals pending a safe user decision.
- Make scope explicit: field-level text output does not sanitize PDF metadata, attachments, images, hidden layers, embedded files, or content not extracted by Milestone 1.

False negatives remain possible, especially for unseen names, transliterations, Arabic dialects, joined/split text, OCR errors, and unsupported tax-ID schemes. False positives can include ordinary words, merchant names, short numbers, and valid financial references. Rules and model scores are evidence for review, not certainty. Proposed name matching uses exact normalized matches; fuzzy/partial near-matches are uncertain merge suggestions and are never auto-grouped.

The output in this milestone is masked extracted text/structured fields. Replacing visible text or drawing black rectangles over a PDF does not securely redact the underlying PDF. True PDF redaction requires removal of text, graphics, metadata, hidden layers, and embedded objects, followed by independent verification; that work is explicitly outside this milestone.

### Known limitation

With deterministic rules and caller-supplied dictionaries only (no NER), unseen personal and organization names are **not detected**. Milestone 2 provides pseudonymization, not anonymization; it must never be described as complete or guaranteed. Task 12 accuracy figures are measured on a synthetic English/Arabic corpus and are not real-world accuracy. National/tax-ID detection is limited to verified validators (currently only the Saudi national ID/Iqama); candidates for other countries remain uncertain unless and until their validators are verified.

## 6. Test-first task breakdown

All fixtures must be synthetic and use invented English and Arabic data. Do not use `tests/samples/`, real statements, or real personal data. Do not add dependencies until separately approved. After each task, run its focused tests and the full suite.

1. **Approve boundaries and public types.** Confirm input scope (extracted fields/text only), output format, review grouping, and no-persistence rule. Write type/contract tests first for field paths, opaque session IDs, categories, and detection spans. Check that repr/serialization surfaces no source text.
2. **Create synthetic text cases.** Add a generator and expected JSON with fabricated English/Arabic names, suppliers, addresses, emails, phones, IBANs, configurable IDs, Unicode/RTL text, repeated entities, overlapping candidates, and lookalike non-PII values. Self-check expected offsets and fixture-only provenance. Run fixture checks.
3. **Implement detector result and report contracts.** Test candidate occurrence/entity/row counts, uncertainty, and overlap with the existing extraction report. Run report and full suites.
4. **Implement deterministic recognizer interface and email detection.** Tests cover valid/invalid structure, Unicode policy, offsets, and false-positive controls. No dependency. Run focused and full suites.
5. **Implement IBAN detection and checksum validation.** Use the [official SWIFT ISO 13616 IBAN Registry](https://www.swift.com/standards/data-standards/iban-international-bank-account-number), pinned to a verified release and recording its version/date in the implementation; before embedding registry data, check and record its terms of use for redistribution. Use its country-specific length and structure, then validate MOD-97. Arab-world countries take priority; European countries are an optional lower-priority addition if inexpensive. Tests use invented valid and checksum-invalid examples, spacing, case, and Arabic/Western digits. Invalid candidates and unregistered country prefixes are uncertain, never silently accepted. Run focused and full suites.
6. **Implement phone and configured identifier recognizers.** Prioritize Arab-world international `+country-code` formats, then European ones. National-format phone numbers are validated only when the caller explicitly configures a country; with no country configured, they are uncertain and never assigned a country by inference. Unknown regions are uncertain. Test invented examples for international formats, configured/unconfigured national formats, and ambiguous region. If `phonenumbers` is proposed, stop for separate dependency/license approval before adding it. Run focused and full suites.
7. **Implement tax-ID and national-ID recognizer registry.** First-tier scope is Saudi Arabia, UAE, Egypt, Jordan, Kuwait, Qatar, Lebanon, Morocco, and Tunisia only; European tax IDs are deferred. For Saudi Arabia, record the source exactly: Saudi Health Council IS0001, Appendix B §§8.2–8.4 (PDF pages 41–42) specifies Citizen ID as 10 numeric digits beginning with 1; Resident/Displaced ID as 10 numeric digits beginning with 2; Border ID as 10 numeric digits beginning with 3 or 5. Its `isNationalNumber` routine requires 10 numeric digits with `isBegin(..., "127")`; for the first nine digits it adds unchanged digits at odd zero-based positions and sums the decimal digits of doubled digits at even zero-based positions. Document this source-specific routine without renaming it to an unmentioned standard. Add tests that follow the source distinctions exactly. For countries without a verified validator, add label-context candidates and caller user-configured-pattern candidates, but report both paths as uncertain and never auto-accept them. The verification table below records remaining evidence gaps. Test with synthetic examples and keep unconfigured regions uncertain. Run focused and full suites.
8. **Implement dictionary/user-term matching.** Caller supplies a bounded list of terms; propose exact count, length, and character limits here and obtain product-owner approval before implementation. Use exact normalized matching for transliterated and mixed-script names; near-matches are uncertain merge suggestions and are never auto-grouped. Test invented English/Arabic cases for alef/hamza variants, tatweel, diacritics, Arabic-Indic digits, attached prefixes and clitics, case variants, whole-token boundaries, repeated mentions, and overlap resolution. Preserve original input text in the temporary review session only. Run focused and full suites.
9. **Implement entity grouping and pseudonym assignment.** Tests verify stable first-occurrence numbering within one session, consistent repeated-entity tokens, proposed namespaces, explicit split/merge grouping, and no cross-session linking. Include a synthetic source containing a token-like string such as `PERSON_001`; generated pseudonyms must not collide with token-like literals already in source text. Run focused and full suites.
10. **Implement review decisions.** Tests cover accept, remove, reject plus per-item `override_unmasked`, edit, validated-only category bulk accept, uncertain-item individual decisions, split/merge, duplicate/unknown IDs, missing decisions, grouped-entity consistency, invalid replacements, and non-mutation of source fields. Test an edited replacement that collides with another entity's pseudonym; it must be rejected or explicitly resolved before finalization. Re-scan edited replacements for all categories. Add removal tests for a span embedded in a sentence and for a table cell where naive deletion would break sentence readability or shift/break the table row; unsafe removal must be blocked or preserve structure according to the confirmed category policy. Undecided results cannot finalize. Run focused and full suites.
11. **Implement masking transform and result report.** Test span-safe replacement and removal, adjacent/overlapping matches, RTL spans, financial-field preservation, rejected/unresolved/removed counts, and that output contains no accepted or removed source match. Verify removal does not join sentence fragments or delete/shift a table row or financial cell; unsafe cases remain blocked for review. Run focused and full suites.
12. **Measure detector accuracy by category.** Using a labeled synthetic English/Arabic corpus with invented positive and negative examples, compute per-category precision, recall, false-positive count/rate, and false-negative count/rate. Define denominators explicitly; report precision or recall as `N/A` when its denominator is zero. Keep the evaluation corpus distinct from rule-development examples where practical, make the measurement repeatable, and include the per-category results and corpus limitations in the Milestone 2 closeout. Run the measurement checks and full suite.
13. **Privacy and threat-model closeout.** Add tests for no source text in logs/stdout/stderr/repr/errors, no persistent temporary state after session cleanup, and no external network/model downloads. Audit every dependency and model license. Run the full suite and document known detector coverage, measured per-category accuracy, and false-positive/negative limits.

## 7. Open decisions

All decisions in the Decisions section have been approved. The following implementation details remain open:

1. **User-defined term bounds:** Task 8 must propose exact count, length, and character limits for product-owner approval before implementation.
2. **Validation evidence:** Which jurisdiction-specific sources and validators are authoritative for supported identifier categories beyond the evidence verified in this plan? A detector without verified official format and checksum evidence must return an uncertain candidate.
3. **Dependency gates:** If a future implementation proposes an optional permissively licensed dependency or model, approve its exact version, model/data terms, transitive dependencies, offline distribution, and privacy behavior before adding it. No NER, share-alike, or non-commercial model/data is approved by this plan.

## Sources and verification status

Every link below was opened and checked on **2026-10-28**. Status applies to the linked page and the specific license/version fact stated here; model cards and repository contents can change, so re-verify before implementation or release.

### D2 regional identifier evidence

The IBAN source is the official Swift page identifying Swift as the ISO 13616 registration authority and publishing its IBAN Registry. The registry PDF available during this review was release 101 (December 2025); record and re-check the exact registry release before implementing a country table. Each national-ID/tax-ID row below asks whether public official evidence for both the candidate identifier format and its checksum was verified, not merely whether the country issues an identifier. Only Saudi Arabia met that bar in this review. For all `could not verify` entries, the country remains in the approved priority scope, but its candidates must be uncertain until the evidence gap is closed.

| Country | Identifier type | Official source checked | Date checked | Verification |
|---|---|---|---|---|
| Saudi Arabia | National ID / Iqama ID; tax ID | [Saudi Health Council eHealth interoperability specification, Appendix B](https://nhic.gov.sa/standards/Admin-Patient-Identification/IS0001-Saudi-eHealth-Core-IS-for-Patient-Demographic-Query-v1.0.pdf) | 2026-10-28 | National ID/Iqama: **verified** — official source gives length/prefix rules and a validation algorithm. Tax ID: **could not verify**. |
| UAE | Emirates ID; tax ID | [UAE government digital-services guide](https://ede.gov.ae/documents/61005/62137/%D8%A7%D8%B3%D8%AA%D9%8A%D8%B1%D8%A7%D8%AF%2B%D8%A5%D8%B1%D8%B3%D8%A7%D9%84%D9%8A%D8%A9%2B%D9%85%D8%B3%D8%AA%D8%AD%D8%B6%D8%B1%D8%A7%D8%AA%2B%D8%A8%D9%8A%D8%B7%D8%B1%D9%8A%D8%A9%2B-%2B%D8%AF%D9%84%D9%8A%D9%84%2B%D8%A7%D9%84%D9%85%D8%B3%D8%AA%D8%AE%D8%AF%D9%85%2B%D8%A7%D9%84%D9%87%D8%A7%D8%AA%D9%81%2B%D8%A7%D9%84%D9%85%D8%AD%D9%85%D9%88%D9%84/92c444a4-e295-54d6-71fb-e6acac3104d9?t=1727320174848) | 2026-10-28 | Emirates ID: **could not verify** — format example found, but no official checksum algorithm verified. Tax ID: **could not verify**. |
| Egypt | National ID; tax ID | [Egypt Consumer Protection Agency registration page](https://cpa.gov.eg/en-us/NewRegister?returnurl=%2Fen-us%2FContact-us) | 2026-10-28 | National ID: **could not verify** — page requires a 14-digit ID but does not establish its full validation/checksum rule. Tax ID: **could not verify**. |
| Jordan | National number; tax ID | [Jordan Civil Status and Passports Department law](https://www.moi.gov.jo/ebv4.0/root_storage/ar/eb_list_page/%D9%82%D8%A7%D9%86%D9%88%D9%86_%D8%A7%D9%84%D8%A3%D8%AD%D9%88%D8%A7%D9%84_%D8%A7%D9%84%D9%85%D8%AF%D9%86%D9%8A%D8%A9_%D9%88%D8%AA%D8%B9%D8%AF%D9%8A%D9%84%D8%A7%D8%AA%D9%87_%D8%B1%D9%82%D9%85_9_%D9%84%D8%B3%D9%86%D8%A9_2001-0.pdf) | 2026-10-28 | National number: **could not verify** — official source defines it but no public format-plus-checksum validator was verified. Tax ID: **could not verify**. |
| Kuwait | Civil ID; tax ID | [Kuwait Ministry of Interior reference-number service](https://www.moi.gov.kw/main/eservices/get-reference-number?culture=en) | 2026-10-28 | Civil ID: **could not verify** — service uses the ID but does not publish a format-plus-checksum validator. Tax ID: **could not verify**. |
| Qatar | Qatar ID; tax identification number | [Qatar General Tax Authority registration guide](https://dhareeba.gov.qa/assets/pdf/GUIDE%20RRN%20EN%2013-08-2025.pdf) | 2026-10-28 | Qatar ID: **could not verify**. Tax ID: **could not verify** — the source confirms TIN issuance but no format-plus-checksum rules. |
| Lebanon | National/unified identification number; tax ID | [Lebanon Office of the Minister of State for Administrative Reform project page](https://omsar.gov.lb/projects/unified-national-number-project/) | 2026-10-28 | National/unified ID: **could not verify** — source describes the initiative but no format-plus-checksum validator was verified. Tax ID: **could not verify**. |
| Morocco | National identity number; tax ID | [Morocco Ministry of Justice legal text, Law 04-20](https://adala.justice.gov.ma/api/uploads/2024/03/22/Carte%20Nationale%20d%27Identit%C3%A9%20El%C3%A9ctronique-1711116654213.pdf) | 2026-10-28 | National ID: **could not verify** — law confirms a unique identifier and machine-readable-zone control numbers, but not the identifier's own format-plus-checksum rule. Tax ID: **could not verify**. |
| Tunisia | National identity card number; tax ID | [Tunisia Ministry of Interior national identity card service](https://services.interieur.gov.tn/wap/fr/docs/demarches/01.html) | 2026-10-28 | National ID: **could not verify** — official service page was checked, but no public format-plus-checksum validator was verified. Tax ID: **could not verify**. |

The scope approval does not itself verify or authorize an identifier validator. A country row marked `could not verify` must remain uncertain for national/tax-ID matches until a qualifying official specification is recorded here.

| Source | Fact checked | Status |
|---|---|---|
| [phonenumbers repository](https://github.com/daviddrysdale/python-phonenumbers) | Candidate phone-number parsing library | **verified 2026-10-28** |
| [phonenumbers license](https://github.com/daviddrysdale/python-phonenumbers/blob/dev/LICENSE) | Apache-2.0 | **verified 2026-10-28** |
| [Presidio repository](https://github.com/data-privacy-stack/presidio) | Current official repository URL; MIT project license | **verified 2026-10-28** |
| [Presidio local NLP configuration](https://github.com/data-privacy-stack/presidio/blob/main/docs/analyzer/customizing_nlp_models.md) | Pluggable NER engines; local model integrations | **verified 2026-10-28** |
| [spaCy license](https://github.com/explosion/spaCy/blob/master/LICENSE) | MIT | **verified 2026-10-28** |
| [spaCy `en_core_web_sm` model metadata, version 3.8.0](https://github.com/explosion/spacy-models/blob/master/meta/en_core_web_sm-3.8.0.json) | Metadata version 3.8.0; model license MIT | **verified 2026-10-28** |
| [Stanza repository](https://github.com/stanfordnlp/stanza) | Apache License 2.0 for software; individual model/resource licenses still require review | **verified 2026-10-28** |
| [CAMeL Tools repository](https://github.com/CAMeL-Lab/camel_tools) | MIT toolkit license | **verified 2026-10-28** |
| [CAMeL Tools model/data packages](https://camel-tools.readthedocs.io/en/latest/reference/packages.html) | NER package identifies AraBERT terms; other package licenses vary | **verified 2026-10-28** |
| [AraBERT license](https://github.com/aub-mind/arabert/blob/master/arabert/LICENSE) | Custom terms include a share-alike condition; not a permissive option under proposed D8 | **verified 2026-10-28** |
| [CAMeLBERT Arabic NER model card](https://huggingface.co/CAMeL-Lab/bert-base-arabic-camelbert-ca-ner) | Model card states Apache-2.0; training-resource and runtime terms still require review | **verified 2026-10-28** |
