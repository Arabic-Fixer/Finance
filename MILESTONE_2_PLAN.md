# Milestone 2 Plan — Masking and Pseudonymization

## 1. Scope

Milestone 2 adds a headless masking workflow to `core/`. It accepts text fields from an extracted statement or another caller-provided structured text document, detects configured sensitive data, prepares a review session, applies user decisions, and returns masked structured/text output.

In scope:

- Detect the specification's sensitive-data categories: personal names; company and supplier names; IBANs and bank account numbers; email addresses; telephone numbers; tax identifiers; postal addresses; employee and customer identifiers; and user-defined confidential terms.
- Assign consistent, typed pseudonyms such as `PERSON_001` and `SUPPLIER_001`. Repeated mentions grouped as the same entity within one review session receive the same token, preserving transaction relationships.
- Represent each detection for review. The user can accept the suggested masking, remove the detected span, reject it, or edit the replacement before finalization. `accept` applies the suggested pseudonym; `remove` deletes the span, subject to the removal-category policy still open below.
- Return masked text fields and a masking/review report. Preserve non-sensitive structure and all financial values; masking must never silently alter dates, amounts, balances, currencies, or transaction calculations.
- Keep source text, matches, and mappings in memory only during processing. Do not add document-content persistence, logging, external AI API calls, UI, API, database, queue, or new dependencies as part of this milestone.

Out of scope:

- CSV/Excel ingestion and export; these are Milestone 3.
- PDF pixel redaction or rewriting original PDF files. Milestone 2 output is text/structured data derived from the headless core, not a safely redacted PDF.
- Cross-document or cross-customer pseudonym consistency, reversible mapping export, and OCR.
- Automatic decisions for low-confidence detections without review.

## Decisions

**Every item in this section is proposed and pending product-owner confirmation. None is approved.** D2 and D6 remain explicitly open.

| ID | Status | Proposed decision |
|---|---|---|
| D1 | PROPOSED | Scope is extracted statement fields and caller-supplied text only; no PDF redaction. |
| D2 | OPEN | Regions and jurisdictions for detection rules, and behavior when a region is unknown, still need a product-owner decision. |
| D3 | PROPOSED | A rejected detection is left unmasked. Finalization requires a separate explicit per-item override; the report counts overridden items. |
| D4 | PROPOSED | Review decisions apply to the whole grouped entity by default. An explicit split or merge action corrects wrong groupings. |
| D5 | PROPOSED | Pseudonyms are scoped to one in-memory review session only. No cross-session or cross-document consistency. |
| D6 | OPEN | Proposed pseudonym namespaces are `PERSON`, `COMPANY`, `SUPPLIER`, `CUSTOMER`, `EMPLOYEE`, and `ACCOUNT`; the final namespace set and label mapping need a product-owner decision. |
| D7 | PROPOSED | A validated detection (for example, an IBAN candidate with a passing checksum) is `detected`. A pattern match that fails validation or an unverified name guess is `uncertain` and always requires an individual decision. A per-category bulk accept is an explicit decision for validated detections only. Extraction row counts are untouched by masking. |
| D8 | PROPOSED | Start with deterministic rules and owner-managed dictionaries. No NER is approved. Do not use share-alike or non-commercial model or data licenses. |
| D9 | PROPOSED | The first masked output is a structured Python object. |
| D10 | PROPOSED | Re-scan edited replacements for every enabled sensitive-data category before finalization; newly detected or uncertain replacements need review. |
| D11 | PROPOSED | Review sessions are in-memory only. System-level deletion guarantees belong to Milestone 4. |
| D12 | OPEN | Which sensitive-data categories may use the `remove` action needs a product-owner decision. Recommended default: allow removal only for a complete standalone identifier field (for example, an IBAN or account/ID field); embedded names, organization names, addresses, and descriptive text should be masked with a pseudonym. Removal that would break a sentence or table structure should be blocked unless an explicit safe replacement/structure-preserving handling is selected. |

Additional proposed defaults pending confirmation: transliterated and mixed-script names use exact normalized matching only. Fuzzy or partial near-matches become uncertain merge suggestions and are never auto-grouped. User-defined terms still need decisions about who supplies them, matching rules, and limits.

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

The decision action set is `accept` (apply the suggested pseudonym), `remove` (delete the detected span), `reject`, and `edit` (supply replacement text). The protocol also needs explicit `override_unmasked`, `split`, and `merge` actions. `override_unmasked` targets one detection item and is required after rejection before finalization. `split` and `merge` target session-local entity IDs and update grouping explicitly. Category-level bulk acceptance is permitted only for validated `detected` items; it never decides an `uncertain` item. Whether `remove` is permitted for each category remains open under D12.

Suggested workflow:

1. Caller supplies extracted text fields with stable-in-session field paths and row indices where available.
2. Local detectors return occurrence spans, category, method, confidence, and validation state. Validated matches are `detected`; failed validation and unverified name guesses are `uncertain` and require individual decisions. A temporary review session groups occurrences and assigns suggested pseudonyms in first-occurrence order by category.
3. The user reviews detections and submits accept, remove, reject, or edit decisions. Entity-level decisions apply to every occurrence in the group by default; explicit split/merge actions fix incorrect groupings. A category bulk accept covers validated detections only. Removal follows D12's category allowlist and must preserve sentence and table structure.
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

## 6. Test-first task breakdown

All fixtures must be synthetic and use invented English and Arabic data. Do not use `tests/samples/`, real statements, or real personal data. Do not add dependencies until separately approved. After each task, run its focused tests and the full suite.

1. **Approve boundaries and public types.** Confirm input scope (extracted fields/text only), output format, review grouping, and no-persistence rule. Write type/contract tests first for field paths, opaque session IDs, categories, and detection spans. Check that repr/serialization surfaces no source text.
2. **Create synthetic text cases.** Add a generator and expected JSON with fabricated English/Arabic names, suppliers, addresses, emails, phones, IBANs, configurable IDs, Unicode/RTL text, repeated entities, overlapping candidates, and lookalike non-PII values. Self-check expected offsets and fixture-only provenance. Run fixture checks.
3. **Implement detector result and report contracts.** Test candidate occurrence/entity/row counts, uncertainty, and overlap with the existing extraction report. Run report and full suites.
4. **Implement deterministic recognizer interface and email detection.** Tests cover valid/invalid structure, Unicode policy, offsets, and false-positive controls. No dependency. Run focused and full suites.
5. **Implement IBAN detection and checksum validation.** Test invented valid and checksum-invalid examples, spacing, case, and Arabic/Western digits as approved. Invalid candidates are uncertain, not silently accepted. Run focused and full suites.
6. **Implement phone and configured identifier recognizers.** Begin with country-configured formats; test missing/ambiguous jurisdiction and exact configured rules. If `phonenumbers` is proposed, stop for dependency/license approval before adding it. Run focused and full suites.
7. **Implement tax-ID recognizer registry.** Add only jurisdictions with documented official formats/checksums and synthetic cases. Unknown jurisdiction or unsupported schemes return uncertain candidates. Run focused and full suites.
8. **Implement dictionary/user-term matching.** Test invented English/Arabic cases for alef/hamza variants, tatweel, diacritics, Arabic-Indic digits, attached prefixes and clitics, case variants, whole-token boundaries, repeated mentions, and overlap resolution. Exact normalized matches may group; fuzzy/partial near-matches become uncertain merge suggestions and are never auto-grouped. Preserve original input text in the temporary review session only. Run focused and full suites.
9. **Implement entity grouping and pseudonym assignment.** Tests verify stable first-occurrence numbering within one session, consistent repeated-entity tokens, proposed namespaces, explicit split/merge grouping, and no cross-session linking. Include a synthetic source containing a token-like string such as `PERSON_001`; generated pseudonyms must not collide with token-like literals already in source text. Run focused and full suites.
10. **Implement review decisions.** Tests cover accept, remove, reject plus per-item `override_unmasked`, edit, validated-only category bulk accept, uncertain-item individual decisions, split/merge, duplicate/unknown IDs, missing decisions, grouped-entity consistency, invalid replacements, and non-mutation of source fields. Test an edited replacement that collides with another entity's pseudonym; it must be rejected or explicitly resolved before finalization. Re-scan edited replacements for all categories. Add removal tests for a span embedded in a sentence and for a table cell where naive deletion would break sentence readability or shift/break the table row; unsafe removal must be blocked or preserve structure according to the confirmed category policy. Undecided results cannot finalize. Run focused and full suites.
11. **Implement masking transform and result report.** Test span-safe replacement and removal, adjacent/overlapping matches, RTL spans, financial-field preservation, rejected/unresolved/removed counts, and that output contains no accepted or removed source match. Verify removal does not join sentence fragments or delete/shift a table row or financial cell; unsafe cases remain blocked for review. Run focused and full suites.
12. **Measure detector accuracy by category.** Using a labeled synthetic English/Arabic corpus with invented positive and negative examples, compute per-category precision, recall, false-positive count/rate, and false-negative count/rate. Define denominators explicitly; report precision or recall as `N/A` when its denominator is zero. Keep the evaluation corpus distinct from rule-development examples where practical, make the measurement repeatable, and include the per-category results and corpus limitations in the Milestone 2 closeout. Run the measurement checks and full suite.
13. **Privacy and threat-model closeout.** Add tests for no source text in logs/stdout/stderr/repr/errors, no persistent temporary state after session cleanup, and no external network/model downloads. Audit every dependency and model license. Run the full suite and document known detector coverage, measured per-category accuracy, and false-positive/negative limits.

## 7. Open decisions

All proposals in the Decisions section remain pending confirmation. The following items remain open:

1. **D2 — Regions and jurisdictions:** Which countries' phone, tax, national, and account-number rules should be supported first? What should happen when the region is unknown?
2. **D6 — Pseudonym namespaces:** Confirm the proposed `PERSON`, `COMPANY`, `SUPPLIER`, `CUSTOMER`, `EMPLOYEE`, and `ACCOUNT` namespaces and their category mapping.
3. **Transliterated/mixed-script names and near-matches:** Proposed default is exact normalized matching only. Near-matches are uncertain merge suggestions, never auto-grouped. Confirm the normalization and review behavior.
4. **User-defined terms:** Who supplies them, which matching rules apply, and what length/count/character limits should be enforced?
5. **Validation evidence:** Which jurisdiction-specific sources and validators are authoritative for each supported identifier category? A detector without validation evidence must return an uncertain candidate.
6. **Dependency gates:** If a future implementation proposes an optional permissively licensed dependency or model, approve its exact version, model/data terms, transitive dependencies, offline distribution, and privacy behavior before adding it. No NER, share-alike, or non-commercial model/data is approved by this plan.
7. **D12 — Removal categories:** Which detection categories may a reviewer remove rather than pseudonymize? Recommended default is removal only for a complete standalone identifier field; embedded names, organizations, addresses, and descriptive text are pseudonymized. Block removal that would break sentence or table structure unless a safe, structure-preserving handling is explicitly selected.

## Sources and verification status

Every link below was opened and checked on **2026-10-28**. Status applies to the linked page and the specific license/version fact stated here; model cards and repository contents can change, so re-verify before implementation or release.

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
