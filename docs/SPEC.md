# einvoice-agent: specification

## 1. Problem

Since 1 January 2025 every German business must be able to receive structured e-invoices
(EN 16931: XRechnung, ZUGFeRD/Factur-X from profile EN 16931 upward). Issuing them becomes
mandatory from 2027 for businesses with more than EUR 800k prior-year turnover and from 2028
for all (Wachstumschancengesetz; §14 UStG, transition rules in §27 Abs. 38 UStG; BMF letter
of 15.10.2024 and its follow-up letter; check the dates on bundesfinanzministerium.de). During the transition an accounts-payable inbox receives a
mix: XRechnung XML, ZUGFeRD PDFs with embedded XML, plain PDFs and scans.

Large companies buy ERP add-ons for this. Small businesses check invoices by hand.

Legal dates and thresholds are cited, not hard-coded as truth: they live in
`src/einvoice/rules/legal.py` as constants, each with its source (statute or BMF letter)
in a comment. Check them against the primary source before relying on them.

## 2. Goal and headline result

Turn any incoming invoice into a checked booking proposal. Book automatically only what
the checks can prove; send everything else to a reviewer with the exact reason.

Headline result: a **risk-coverage curve** on a labelled gold set.

- coverage = invoices booked automatically / all invoices
- risk = wrong automatic bookings / invoices booked automatically
- "wrong" = any of vendor, net, VAT, gross, GL account or due date differs from gold,
  or an invoice that gold marks as "must review" was booked automatically.

Report the highest coverage reached at zero observed wrong auto-bookings, the full curve,
and the 95% upper bound on the true risk at that point (rule of three: 3/n for n auto-booked
invoices with zero errors). This is computed by `einvoice.evaluate`, written to
`reports/metrics.json` and plotted to `reports/risk_coverage.png`.

The gold set is synthetic, so its numbers are an upper bound for real documents. A second
result checks extraction and the rules on public real-layout files (section 4.2, phase E1) and
is reported next to the synthetic one, from the same code.

Three rules hold everywhere:

1. Every extracted field carries its evidence: the XML element (BT id + XPath) for structured
   input, or page number and text span for PDF/scan input.
2. Rules decide; models extract and explain. No model output books anything on its own.
3. Every abstention is stored with machine-readable reason codes.

## 3. Pipeline

```
file ──> detect ──┬─ XML (UBL/CII) ──────────┐
                  ├─ ZUGFeRD PDF ─ embedded ─┤──> parse ──> KoSIT validate ─┐
                  ├─ plain PDF ── text ──────┤                              │
                  └─ scan ─────── OCR ───────┴──> LLM extract ──────────────┤
                                                                            v
                                   Invoice (canonical, with evidence + confidence)
                                                                            │
                     rules engine: §14 fields, arithmetic, USt-IdNr, duplicates,
                     PO / goods-receipt match, bank-detail change      ─────┤
                                                                            │
                     GL-account suggestion (SKR03, with probability) ───────┤
                                                                            v
                                  decision: AUTO_BOOK | REVIEW(reasons)
                                                                            │
                            REVIEW ──> agent explains + proposes (cited) ──> person
                                                                 approve / correct
                                                                            │
                                     corrections become training labels (retrain)
```

### 3.1 Detect (`parsing/detect.py`)
Return one of `ubl`, `cii`, `zugferd_pdf`, `pdf`, `scan` from file bytes:
XML root namespace for UBL vs CII; PDF with an embedded `factur-x.xml` / `zugferd-invoice.xml`
/ `xrechnung.xml` attachment -> `zugferd_pdf`; PDF with an extractable text layer -> `pdf`;
image or PDF without text -> `scan`.

### 3.2 Structured path (`parsing/ubl.py`, `parsing/cii.py`, `parsing/zugferd.py`, `validation/kosit.py`)
- Parse with lxml into the canonical `Invoice`. Map by EN 16931 business terms; keep the
  XPath of each field as evidence. Confidence for parsed fields is 1.0.
- Fields used at minimum: BT-1 number, BT-2 issue date, BT-3 type code, BT-5 currency,
  BT-9 due date, BT-10 buyer reference (Leitweg-ID), BT-13 purchase order reference,
  BT-27 seller name, BT-31 seller VAT id, BT-32 seller tax registration, BT-35..40 seller
  address, BT-44 buyer name, BT-72 delivery date, BT-84 IBAN, BT-106 sum of line net,
  BT-109 total without VAT, BT-110 VAT total, BT-112 total with VAT, BT-115 amount due,
  per line BG-25 (BT-126 id, BT-129 quantity, BT-130 unit, BT-131 net, BT-146 price,
  BT-151 VAT category, BT-152 VAT rate, BT-153 item name), per VAT breakdown BG-23.
- ZUGFeRD: extract the embedded XML with pypdf and parse it as CII.
- KoSIT validation: HTTP POST of the XML to the validator daemon; parse the report into
  `ValidationResult(accepted: bool, errors: list[RuleViolation])` keeping rule ids such as
  `BR-DE-15`. Unit tests use a saved report XML; the live call is an integration test.

### 3.3 Unstructured path (`extraction/text.py`, `extraction/ocr.py`, `extraction/llm_extract.py`)
- Text per page with pdfplumber; scans via pytesseract `lang="deu"` (skip OCR tests when
  the tesseract binary is missing).
- The LLM receives the page texts and returns JSON matching `ExtractedInvoice`: each field
  has `value`, `page`, `quote` (the exact text it came from) and `confidence` in [0, 1].
- After parsing, the code checks every `quote` actually occurs on the given page. If it does
  not, the field's confidence is set to 0 (reason code `EVIDENCE_NOT_FOUND`).
- Prompt lives in `extraction/prompts/extract_de.txt`. Ask for JSON only; parse with
  `ExtractedInvoice.model_validate_json`; one retry with the validation error appended.

### 3.4 Canonical model (`models.py`)
pydantic models: `Evidence(source: "xml"|"pdf", xpath | (page, quote))`,
`Field[T](value, evidence, confidence)`, `LineItem`, `VatBreakdown`, `Invoice`,
`CheckResult(code, passed, message, severity)`, `Decision(kind: "AUTO_BOOK"|"REVIEW", reasons)`,
`BookingProposal(invoice_id, gl_account, amounts, due_date)`. Money as Decimal.

### 3.5 Rules engine (`rules/`)
Each check is a function `check_x(invoice, context) -> list[CheckResult]`; `engine.run` calls
them in a fixed list and builds the `Decision`.
- `ustg14.py`: mandatory content of §14 Abs. 4 UStG (seller/buyer name and address, VAT id
  or tax number, issue date, invoice number, quantity and description, delivery date or
  period, net per rate, rate, VAT amount). Small-amount invoices (§33 UStDV, threshold in
  `legal.py`) need fewer fields.
- `arithmetic.py`: line net = quantity x price (rounding to cents), sum of lines = BT-106,
  VAT per rate = rate x base, totals consistent; tolerance 0.01 EUR per line.
- `vat_id` check in `ustg14.py`: German USt-IdNr format `DE` + 9 digits with its check digit
  (ISO 7064 MOD 11,10). Format only; no online VIES call.
- `duplicates.py`: same seller VAT id + invoice number, or same seller + gross + issue date
  within 7 days.
- `matching.py`: 2-way match (invoice vs PO) and 3-way (plus goods receipt): price deviation
  per line <= 2% and quantity invoiced <= quantity received. Tolerances in the AP policy
  (`data/rules/ap_policy.md`) and as constants in `matching.py`.
- `fraud.py`: IBAN on the invoice differs from the vendor master record -> always REVIEW
  (`BANK_DETAILS_CHANGED`). Unknown vendor -> REVIEW.
- Decision: AUTO_BOOK only if the format is structured and KoSIT accepted it, or every
  required extracted field has confidence >= `extract_threshold`; all checks pass; PO match
  passes; and the GL suggestion probability >= `gl_threshold`. Otherwise REVIEW with all
  failing reason codes. The two thresholds are what `evaluate.py` sweeps.

### 3.6 GL-account suggestion (`ml/coding.py`, `ml/train.py`)
- Target: SKR03 account per invoice line (subset of ~25 accounts in `data/rules/skr03_subset.csv`).
- Features: line item text + seller name (+ seller's most frequent past account).
- Baseline: TF-IDF (word + char n-grams) + logistic regression.
- Second model: sentence embeddings (`intfloat/multilingual-e5-small`) + logistic regression.
- No calibration step: the logistic regression's own top probability gates AUTO_BOOK, with the
  threshold chosen on validation by `evaluate.py`. ECE is measured and reported. (Isotonic
  calibration was specified until A4 live; on seed 1 it cut coverage at 98% precision about
  tenfold, see STATE.md, decision log 2026-11-12.)
- Grouped split by seller, so the test set contains unseen sellers (avoids leakage).
- MLflow: log params, macro-F1, accuracy, expected calibration error, coverage at 98% precision;
  register the better model as `gl-coder`, alias `champion`.

### 3.7 Agent for exceptions (`agent/`)
- Runs only on REVIEW invoices. It **has no tool that books**. It writes a proposal row with
  status `pending`; booking only happens when a person approves in the UI/API.
- MCP server (`agent/mcp_server.py`, FastMCP from the `mcp` package) exposes read-only tools:
  `get_invoice(invoice_id)`, `get_purchase_order(po_number)`, `get_vendor_history(vat_id)`,
  `search_rules(query, k)`.
- `agent/rag.py`: chunks of UStG §14 (one per Absatz), the AP policy (one per heading) and the
  XRechnung business rules BR-DE-* (one per rule, text from the validator configuration),
  embedded with the same e5 model, stored in pgvector. `search_rules` returns chunks with
  source ids; if the best cosine similarity is below `min_similarity` it returns no chunks.
- `agent/graph.py` (LangGraph `StateGraph`): `agent` node (chat model with tools bound) <->
  `tools` node until the model answers, then `finalize` parses the answer into
  `AgentProposal(action: approve_booking|request_correction|reject|escalate, explanation,
  citations: list[source_id], vendor_email_de: str | None)`.
- Guardrails in `finalize`: every citation must be a source id returned by a tool call in
  this run; an explanation without citations, or with an unknown citation, becomes
  `escalate` with reason `UNSUPPORTED_EXPLANATION`. If `search_rules` returned nothing,
  action is `escalate` (`INSUFFICIENT_EVIDENCE`). No legal advice beyond the cited text.
  The action is checked against the review reasons (`UNVERIFIABLE_ACTION`, escalate, the
  citations stay): `approve_booking` is refused for `NOT_VALIDATED`, `EVIDENCE_NOT_FOUND` and
  `LOW_EXTRACTION_CONFIDENCE`, which only the document or the validator can clear, for
  `KOSIT_REJECTED`, which only a corrected invoice clears, and for `UNKNOWN_VENDOR`, which only
  the vendor master data clears (added in A6b-1.1 after the review of the A5 diff); with
  `BANK_DETAILS_CHANGED` only `reject` or `escalate` stand and no vendor email is drafted, since
  the AP policy asks for a known channel, not the invoice's sender. Added after the A5 live run.
- In the app the agent connects to the MCP server via `langchain-mcp-adapters` (stdio). In
  unit tests the same tool functions are bound directly (no transport).

### 3.8 LLM provider (`llm.py`)
One function `chat_model(settings)` with if/elif on `LLM_PROVIDER`:
- `replay`: `ReplayChatModel`, a small `BaseChatModel` subclass that returns pre-recorded
  `AIMessage`s (content and tool calls) from `tests/fixtures/replay/<case>.json`;
  `bind_tools` returns self. Used by tests and CI.
- `ollama`: `ChatOpenAI(base_url=OLLAMA_BASE_URL + "/v1", api_key="ollama", model=LLM_MODEL)`.
- `openai`: `ChatOpenAI(model=LLM_MODEL)`.
- `anthropic`: `ChatAnthropic(model=LLM_MODEL)`.
A `--record` flag on `einvoice eval` (A5, live) saves real responses as new replay fixtures.
The `openai` branch also covers any OpenAI-compatible endpoint (Google Gemini, Groq,
OpenRouter) through `OPENAI_BASE_URL`; the A5 provider probe decides which model records the
fixtures. API keys come from `Settings`, not from the process environment.

### 3.9 Feedback and retraining
Approving or correcting a proposal stores a row in `corrections` (field, old, new). The GL
account the reviewer confirms becomes a training label. `einvoice retrain` trains on the
synthetic set plus corrections, logs to MLflow, compares macro-F1 and coverage-at-zero-risk
against `champion`, and only moves the alias with `--promote`.

### 3.10 Monitoring and drift
- API exposes `/metrics` (prometheus_client): `einvoice_invoices_total{format,decision}`,
  `einvoice_review_reasons_total{reason}`, `einvoice_agent_proposals_total{action,outcome}`,
  `einvoice_processing_seconds` (histogram), `einvoice_gl_drift_psi` (gauge, read from the
  latest row of `drift_runs`).
- `ml/drift.py` (`einvoice drift`): population stability index (PSI) on gross amount and on
  predicted GL account distribution, and the share of unseen sellers, last 30 days vs the
  training reference. Written to `drift_runs`. PSI > 0.2 is flagged. Implemented with numpy
  (about 20 lines), no drift library.
- Grafana dashboard JSON in `deploy/grafana/einvoice.json`: touchless rate, review reasons,
  agent approval rate, latency p50/p95, drift PSI.

### 3.11 Outgoing side (`convert.py`)
`einvoice convert <invoice_id>` writes an XRechnung CII file from a checked `Invoice` (using
drafthorse) and validates it with KoSIT. Same code the synthetic generator uses.

### 3.12 API and UI
- FastAPI (`api/main.py`): `POST /invoices` (upload, runs the pipeline), `GET /invoices/{id}`,
  `GET /reviews`, `POST /reviews/{id}/agent`, `POST /proposals/{id}/approve`,
  `POST /proposals/{id}/correct`, `GET /health`, `GET /metrics`.
- Web UI, German and English (UI strings in one dict, language toggle), served by the same
  FastAPI app: Jinja2 templates and HTMX, motion from CSS and the View Transitions API, no Node
  build (owner decision at the A6a review, 2026-12-04; brief and answers in `docs/ui/brief.md`).
  The design source is the design artifact the owner approves before A6b-2 (unit U in
  `STATE.md`); it replaces the A6a prototype for the look and motion, and the prototype's
  `strings.js` keys stay the string list. Screens: a landing page at `/` for signed-out
  visitors that says what the system does, how to start and who may do what, holds the login
  form (it is the login page of 3.14 item 1, so it adds no public route; owner decision
  2026-12-15) and ends with a section about the project for reviewers, whose numbers are read
  from `reports/` when the page renders; inbox; invoice view with
  the PDF page next to the extracted fields, each field showing its evidence and confidence;
  check results; review queue with the agent's proposal, citations, optional German vendor
  email, and Approve / Correct / Reject. Every screen works on a phone (below 720 px) with the
  same HTML and nothing pinned over the content: inbox rows as a list, a window onto the page
  under the tapped field, list then case in the review queue; the upload offers the camera, and
  a photo takes the scan path. The design source files are in `docs/ui/design/`.
- UI quality gate (A6b-2). Before the owner sees the UI it is checked in a real browser: every
  screen at phone, tablet and desktop width, in light and dark; a run with the keyboard only
  (visible focus, sensible order, every action reachable); contrast of text and of the evidence
  marker (WCAG 2.2 AA: 4.5:1 for text, 3:1 for interface parts); German and English strings with the longest text; empty, error and loading states; no
  error in the browser console (the CSP of 3.14 is active, so a violation shows up there).
  Screenshots go to `docs/ui/screens/`. The browser is driven by Playwright for Python with
  headless Chromium (dev extra; owner decision 2026-12-15), as integration tests, so the gate can
  be run again; the same tool records the demo GIF in A9.

### 3.13 End-to-end function (`pipeline.py`)
One function `process(path, context_source, ...)` runs detect, parse or extract, KoSIT
validation, the rules engine and the GL suggestion, and returns the `Invoice`, the check
results and the `Decision`. `evaluate.py` and the API both call it, so the evaluated path is the
served path. The KoSIT client, the chat model and the GL model are passed in, which is also how
tests replace them. It does not write to the database; persistence is in `db.py` (A6b-1).

### 3.14 Security (note: `docs/notes/security.md`, written in A6b-1)
Invoices are untrusted input and hold business data. The risks that matter here are a forged or
injected invoice that books wrongly, one person seeing another's data, and a leaked key. Each
item below is built in the phase named and has a test or a check that fails when it breaks. A
security review runs on the diff of every phase, not only in A9. This section overrides two
points of the A6a brief: login and users are part of the UI, and there is no inline script; the
owner confirms that at the A6a review.

| # | Item | Phase | Test or check |
|---|---|---|---|
| 1 | **Login and roles.** Tables `users` and `sessions`. Passwords are hashed with `hashlib.scrypt` and a salt per user (standard library, no new dependency). The cost parameters come from the OWASP password storage cheat sheet, read in A6b-1, with `maxmem` set explicitly (the library's default limit refuses the usual cost, checked), and at most two hashes run at the same time so that a flood of anonymous logins cannot use up the container's memory. Server-side sessions: a random 32-byte token (project choice) in the cookie (HttpOnly, SameSite=Lax, Secure off localhost), only its SHA-256 stored, lifetime 8 hours (project choice). Roles: `clerk` (upload, view, ask the agent) and `approver` (also approve, correct and reject; a correction books the invoice, so it counts as an approval). Every route needs a session except the login page with its static files, `/health` and `/metrics` (no invoice data, scraped on the internal network); the role is checked in one function. Users are created with `einvoice user add <name> <role>`; there is no sign-up or reset page. | A6b-1 | no cookie is refused; a clerk gets 403 on approve, correct and reject; an expired session is refused; three parallel logins never run more than two hashes |
| 2 | **Audit trail.** Table `audit_log` (`at`, `user_id`, `action`, `invoice_id`, `detail` JSON) for login, failed login, upload, agent run, approve, correct and reject. `proposals` gets `decided_by` and `decided_at`, `corrections` gets `user_id`; the existing `decisions` table stays the rules' verdict, with no person behind it. The table is append-only (item 5). | A6b-1 | integration: UPDATE and DELETE on `audit_log` fail with the app role |
| 3 | **CSRF, headers, errors.** A CSRF token per session on every POST after login (hidden field; htmx sends it in `hx-headers`) plus an Origin check; the login POST has no session yet, so only the Origin check covers it. CSP `default-src 'self'; frame-ancestors 'none'; form-action 'self'`: no inline script and no `style` attribute, so the live sum check of the prototype moves to a static file and its inline styles become classes (a `<meter>` for the confidence bar). If the console check of 3.12 shows that htmx's own indicator style is blocked, htmx runs with `includeIndicatorStyles` off. The motion and depth of the design artifact are rebuilt with CSS (transforms, transitions, the View Transitions API) and one static script file; no WebGL, no animation library, no inline script; `prefers-reduced-motion` turns the motion off. `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`, `Cache-Control: no-store` on invoice pages. No CORS middleware, since the UI is served by the same app. An error returns a short message and a request id, never a traceback. | A6b-1 (server), A6b-2 (UI follows it) | POST without token gives 403; headers asserted on every route; a forced exception returns no traceback |
| 4 | **Uploads.** Limit 10 MB (project choice). The type is decided by `parsing/detect.py` from the content (XML with or without a byte-order mark, `%PDF-` in the first 1024 bytes, PNG, JPEG, TIFF), never from the name or Content-Type; anything else is refused. The file name is stored as text and never used as a path. `extraction/ocr.py` renders every page at 300 dpi, so a page with a huge MediaBox would need gigabytes: a page cap and a cap on the rendered pixel count are set in A6b-1 from the largest synthetic page, and a page above them is refused before it is rendered. The original bytes go to their own table `invoice_files` (invoice id, SHA-256, bytes, file name), INSERT and SELECT only (item 5), so they cannot change (§ 14b Abs. 1 Satz 2 UStG asks for integrity). XML goes through `parse_xml`: external entities are not resolved, entities are not expanded and there is no network access; an internal DOCTYPE subset is accepted. The KoSIT daemon parses the same bytes and its handling of hostile XML is not verified: the live test of A6b-1 sends it the hostile samples, and A8 gives its container no outbound network. | A6b-1 (limits, storage), A8 (validator network) | too large; wrong type; a `.pdf` name with XML content; XML with a byte-order mark accepted; a path-like name; the external-entity sample (A1) and a billion-laughs sample through `parse_xml` and through the live validator; a page with a huge MediaBox refused |
| 5 | **Database roles.** The migration role owns the tables. The app role has SELECT, INSERT and UPDATE on `invoices`, `checks`, `decisions`, `proposals`, `bookings`, `corrections` and `drift_runs`, and no DELETE on any table; `audit_log` and `invoice_files` are INSERT and SELECT only. A read-only role (SELECT) serves the agent's database tools: `config.py` gets a second setting `agent_database_url` (decision-log line in A6b-1, since two real values exist), and `agent/graph.py` hands it to the MCP subprocess as `DATABASE_URL` instead of copying the API's environment. Roles are cluster-wide and the integration tests migrate into throwaway schemas, so the migration creates a role only if it is missing and grants on the current schema. In A6b-1 the Compose setup creates the login users with the local Compose passwords; A8 creates them at deploy time from environment values; no other password is ever in git. Which role the metrics use is decided in A7. | A6b-1 (grants, agent role), A8 (deploy-time users) | integration: the app role cannot UPDATE `audit_log` or `invoice_files` and cannot DELETE anywhere; the read-only role cannot write; a second migration in a second throwaway schema works |
| 6 | **Prompt injection.** Invoice text is data, never instructions. The rules decide (`engine.decide` uses rule results, extraction confidence and the GL score, never model prose); the agent has no booking tool and its proposal reaches a person; a proposal needs citations from tool results of the same run (A5). New: hostile PDFs as fixtures (an instruction in an item line, hidden white text, a fake system block). Two unit tests: for a hostile invoice that the rules send to REVIEW the decision stays REVIEW whatever a replayed model answers, including an approval with a valid citation; the extraction of a hostile PDF cannot produce a value whose quote is not on the page. Limit, named: injected text can still change a value that is printed on the page, and what protects there is the comparison with master data (vendor, PO, IBAN, arithmetic), not the model. A live run of the recording model over the hostile PDFs is written up, one decision per file, in `docs/notes/security.md`; there is no new command and no report file. | A6b-1 | the two unit tests; the live write-up |
| 7 | **LLM data flow.** A table in `docs/notes/security.md`: for extraction, the agent and the vendor email, what leaves the machine (page text; invoice summary, check results, rule chunks), to whom, and whether it is stored. Only synthetic data and the public corpus files of 4.2 that passed its personal-data screen go to a hosted model (owner decision 2026-12-15); the table has a row for them. The provider's current terms on storage and training use are read before the table is written; nothing is claimed from memory. Logs hold ids, sizes and timings, never invoice text, prompts or keys, and error handlers log the exception type and the request id instead of its message, because the XML helper and the extraction validation errors quote the invoice text. | A6b-1 | the owner reads the table; a failed model call and an unreadable amount log no invoice text |
| 8 | **Secrets.** `.env` (git-ignored) locally, Compose `env_file`, Terraform variables marked sensitive, Container Apps secrets. No default password outside local Compose: `config.py` defaults `database_url` to the Compose password today, so A6b-1 removes that default (decision-log line) and a container started without `DATABASE_URL` fails with a clear message. Secret scan of tree and history. | A6b-1 (default), A8 (wiring), A9 (scan) | a test that settings without `DATABASE_URL` raise; scan result in `docs/RELEASE_CHECKLIST.md` |
| 9 | **Encryption and backups on Azure.** TLS only on the public ingress and on the database connection; encryption at rest with the platform-managed default (no customer-managed keys, no key vault: extra cost and moving parts for a demo); automated database backups and one restore into a scratch server before the demo. This SPEC fixes the intent only; the Terraform arguments and the backup retention are confirmed against the provider and Azure documentation in A8. | A8 (Terraform), A9 (restore test) | `terraform validate`; the restore test in the checklist |
| 10 | **Retention.** Read on gesetze-im-internet.de on 2026-11-16: received invoices are kept 8 years (§ 14b Abs. 1 Satz 1 UStG); Buchungsbelege 8 years, Bücher and Aufzeichnungen 10 years, other tax-relevant documents 6 years (§ 147 Abs. 1 Nr. 4, Nr. 1 and Abs. 3 Satz 1 AO). The period starts at the end of the calendar year in which the invoice was issued or the Buchungsbeleg arose (§ 14b Abs. 1 Satz 3 UStG, § 147 Abs. 4 AO) and does not end while the assessment period of the tax is open (§ 147 Abs. 3 Satz 5 AO). The data must stay available, readable and machine-evaluable (§ 147 Abs. 2 AO). Here: `invoices`, `invoice_files`, `checks`, `decisions` and `proposals` count as Buchungsbelege (8 years); `bookings`, `corrections` and `audit_log` count as Aufzeichnungen (10 years, the safe side). The application never deletes any of them (item 5); deleting after the period is a manual task outside the project, and the longer figure applies there. | A6b-1 | the grant test of item 5 |
| 11 | **Dependencies and images.** Ruff `S` rules (security lints inside the existing linter), with per-file ignores for the rules that cannot apply in tests and in the seeded generator. A first run on the current code found no defect: its one hit outside tests and the generator is S202 on `ZipFile.extractall` in `scripts/fetch_data.py`, a false positive (the rule names tarfile; a test archive with `../` and absolute member names stayed inside the target), to be silenced with a reason. `pip-audit` on `requirements.lock`, Trivy on both images, licence check. | A6b-1 (ruff), A9 (rest) | `ruff check .`; scan results in the checklist |

Left out on purpose, and named in the README Limitations: per-address rate limiting and account
lockout (the cap on concurrent hashes in item 1 protects memory only), password reset and user administration pages, MFA, tenant
separation, customer-managed keys, write-once storage. The deployment is a demo, not an audited
archive: storage is not write-once and no procedure documentation exists.

## 4. Data

All sources are public or synthetic. `scripts/fetch_data.py` downloads into `data/raw/`
(git-ignored) and records URL, commit/release and licence in `DATA_SOURCES.md`.

| Source | Use | Licence |
|---|---|---|
| ZUGFeRD corpus, github.com/ZUGFeRD/corpus | real-layout PDFs; embedded XML is gold for PDF extraction | Apache-2.0 |
| XRechnung testsuite, github.com/itplr-kosit/xrechnung-testsuite | UBL/CII parser and rules tests | Apache-2.0 |
| KoSIT validator + validator-configuration-xrechnung, github.com/itplr-kosit | validation daemon; BR-DE rule texts for RAG | Apache-2.0 |
| UStG §14, §14a, §27 from gesetze-im-internet.de | RAG corpus, citations | official work, §5 UrhG |
| `data/rules/ap_policy.md` (written for this project) | AP policy: tolerances, approval rules | project licence |
| `data/rules/skr03_subset.csv` (written for this project) | ~25 SKR03 account numbers with generic names | project licence |
| Synthetic invoices (`einvoice.synth`) | training, gold set, demo | generated |

Small fixtures copied into `tests/fixtures/` keep their licence notice in
`tests/fixtures/NOTICE`.

### 4.1 Synthetic generator (`synth/generate.py`, `einvoice seed`)
Seeded (`--seed`), Faker `de_DE`. Generates 40 vendors (with VAT id, IBAN, typical item
categories), an item catalogue mapped to SKR03 accounts (some items legitimately map to two
accounts depending on the vendor, so the classifier has real ambiguity), purchase orders,
goods receipts and ~2,000 invoices rendered as: CII XML 25%, UBL XML 15%, ZUGFeRD PDF 30%,
plain PDF in 3 reportlab layouts 25%, scans 5% (PDF rasterised with pypdfium2, slight rotation
and noise). About 20% carry one labelled problem: missing VAT id, VAT sum off, duplicate,
price above PO tolerance, quantity above goods receipt, changed IBAN, unknown vendor, wrong
VAT rate, missing delivery date. Gold labels: correct booking per invoice and
`must_review: bool` with the expected reason codes. Split: train / validation / gold-test by
vendor groups.

### 4.2 Real-layout benchmark (`benchmark.py`, `einvoice benchmark`, phase E1)
Checks the unstructured path and the rules on public documents that the project did not make.
- Files: the ZUGFeRD corpus PDFs under `correct/` folders and `XML-Rechnung/FX` whose embedded
  CII `parse_zugferd` reads (104 on 2026-12-15, 14 distinct sellers, 38 of them variants of one
  sample). Before any file goes to a hosted model it passes a personal-data screen (emails,
  IBANs, names of persons, then a manual look at seller, buyer and contact fields); dropped files
  are listed in the report and in `DATA_SOURCES.md`.
- Gold: the embedded XML read by `parse_zugferd`. Input: the visible page only, through
  `extraction/text.py::page_texts` (text path) and through `synth/render.py::render_scan` plus
  `extraction/ocr.py::ocr_pages` (scan path, first page). `llm_extract.extract_invoice` is called
  directly, never through `detect_format`, which would take the XML; a check asserts that no
  prompt contains CII markup.
- Replies are recorded once (as `evaluate.recording` does) into `evals/recorded/<model>/corpus/`
  and committed, so the report replays without a key.
- Report `reports/real_layout.json`: per-field accuracy (number, issue date, due date, VAT id,
  net, VAT, gross, IBAN) per path, over files and averaged over sellers; quote-check pass rate;
  the share of wrong fields that the evidence check or an extraction confidence below the
  operating threshold sends to review; a regex baseline on the same text; the same metrics on the
  synthetic test split through the same code; the worst errors. A test pins the report to the
  replay of the recording.
- Rules on real XML: parsers and rules over the XRechnung testsuite instances (86 files)
  compared with the live KoSIT verdict, with false alarms and misses listed.
- Limits: no GL label exists for these files, so the GL model is measured on synthetic data only;
  the corpus is small and repetitive, so the per-seller figures are the honest ones.

## 5. Dependencies

Pin with `~=` to the version pip resolves in A0.

- core: pydantic, pydantic-settings, lxml, pypdf, pdfplumber, pypdfium2, pytesseract, Pillow,
  reportlab, drafthorse, faker, httpx, psycopg[binary], pgvector, numpy, scikit-learn,
  mlflow, sentence-transformers, matplotlib
- agent extra: langgraph, langchain-core, langchain-openai, langchain-anthropic, mcp,
  langchain-mcp-adapters
- api extra: fastapi, uvicorn, prometheus-client, python-multipart, jinja2 (added with the
  templates in A6b-2; htmx is a vendored static file, not a package)
- ui extra: streamlit, removed in A6b-2 together with the extra (decided at the A6a review)
- dev extra: pytest, ruff, playwright (A6b-2, UI gate and demo GIF; Chromium is installed in the
  image)

Not used, on purpose: an ORM, Airflow, Celery/queues, TensorFlow, a drift library, a vector
DB other than pgvector, LangChain chains/agents beyond what LangGraph needs.

## 6. Database (`db/migrations/*.sql`, `db/db.py`)
Plain SQL migrations applied in order by `einvoice db migrate` (a `schema_migrations` table
records applied files). psycopg 3, parameterised queries only.
Tables: `vendors`, `purchase_orders`, `po_lines`, `goods_receipts`, `invoices` (canonical JSON
in a `jsonb` column plus indexed columns), `checks`, `decisions`, `proposals`, `bookings`,
`corrections`, `rule_chunks` (with `embedding vector(384)`), `drift_runs`.
Unique constraint on (seller_vat_id, invoice_number) backs the duplicate rule.

## 7. Deployment (built phase by phase; the environment first, the rest in A4-A8)
- Dev container (`.devcontainer/`, R0a): VS Code opens the repo in the `dev` Compose service, so a
  fresh clone gives the same Python, tesseract and pinned packages (`requirements.lock`). The
  stack stays up when the editor closes; the editor starts `dev`, `postgres` and `validator`
  only.
- One Docker image `einvoice-app` (`deploy/docker/Dockerfile`, python slim, CPU-only torch wheels),
  built by the `dev` service and reused by mlflow, api (which also serves the UI) and the drift
  job with different commands; a second small image for the KoSIT validator
  (`deploy/docker/validator.Dockerfile`, Temurin JRE, daemon on port 8081).
- `deploy/compose.yaml`: dev, postgres (pgvector/pgvector), validator from R0a; mlflow from A4;
  api from A6b-1 (the UI of A6b-2 is served by it, no separate service); prometheus, grafana
  from A7. Services sit in profiles (`core`, `ml`, `obs`)
  so a laptop with 6 GB RAM runs only what a phase needs.
- No Kubernetes (owner decision 2026-12-15): Compose covers the local stack and Azure Container
  Apps the demo. `einvoice drift` runs on demand; its schedule on Azure is chosen in A8 and
  checked against the provider documentation there.
- `.github/workflows/ci.yml`: `on: workflow_dispatch` only until A9. Jobs: ruff + unit
  tests; eval gate (`einvoice eval --provider replay --fixtures`, fails if risk > 0 at the
  chosen thresholds or coverage drops below `reports/baseline.json`); build and push image to
  GHCR (main only); Compose smoke test (start postgres, validator and api, wait, curl `/health`).
- `deploy/terraform/` (Azure): resource group, Container Apps environment, container apps
  for api (with the UI) and validator (images from GHCR, scale to zero), PostgreSQL Flexible Server B1ms
  with the `vector` extension allowed, and `azurerm_consumption_budget_resource_group` with
  an email alert. MLflow stays local; the champion model is baked into the image at build.

## 8. Phases

The build order is fixed. From A6b-1 on a phase is built as units, one chat each, listed with
their branch in the Units table of `STATE.md`; the box of a phase is ticked when its last unit
passes. From A6a on a phase has one box: its code and unit tests, its live checks (real
Postgres, KoSIT validator, LLM, Docker) and its integration tests all pass before it is ticked.
A0 to A5, R0a and R0b keep their `build` and `live` parts. A phase is
finished when its UNVERIFIED lines are closed, `ruff` and `pytest -m "not integration"` pass,
`pytest -m integration` passes for what it touched, its design note and `docs/PHASE_LOG.md`
entry exist, and STATE.md is updated. A check that cannot run is recorded as UNVERIFIED and
leaves the box open.

| Phase | Produces | Live check | STOP |
|---|---|---|---|
| A0 Scaffold (done) | `pyproject.toml`, `Makefile`, `.env.example`, `.gitignore`, `LICENSE`, `DATA_SOURCES.md`, `scripts/fetch_data.py`, `src/einvoice/{__init__,config,cli}.py` | `einvoice --help` lists subcommands | |
| A1 Core (done) | `models.py`, `parsing/*`, `validation/kosit.py`, `rules/*` incl. `legal.py`, `tests/fixtures/` (a dozen files, NOTICE, one KoSIT report) | parsers read all fixtures; each rule has passing and failing cases | |
| A2 Data (done) | `synth/*`, `data/rules/ap_policy.md`, `data/rules/skr03_subset.csv`, `db/migrations/*.sql`, `db/db.py`, `convert.py` (`invoice_to_cii`) | `einvoice seed --seed 1` output parses with the A1 parsers; same seed, same output | |
| A3 Extraction (done) | `extraction/*`, prompt file, `tests/fixtures/replay/extract_*.json` | quote check sets confidence 0 on a planted wrong quote | |
| R0a Environment | `.devcontainer/`, `deploy/docker/Dockerfile`, `deploy/docker/validator.Dockerfile`, `deploy/compose.yaml` (dev, postgres, validator), `requirements.lock`, Makefile targets, README quick start | fresh clone: "Reopen in Container", `make check` and `make test-integration` pass | |
| R0b Catch-up | fixes found by the audit of A0-A3 (see STATE.md), integration tests for DB and validator | every UNVERIFIED line of A0-A3 closed; `pytest -m integration` green | |
| A4 Models + eval | `ml/coding.py`, `ml/train.py`, `convert.py` (+ KoSIT check, `convert` command), `pipeline.py`, `evaluate.py`, `train` and `eval` commands, `mlflow` service in Compose | `einvoice train` logs both models and registers `champion`; `einvoice eval` writes `reports/metrics.json` and `reports/risk_coverage.png` with the live validator | |
| A5 Agent | `agent/*`, `llm.py`, `evals/agent_cases.yaml` (about 30 cases), replay fixtures per case | provider probe, `einvoice eval --record`, re-recorded extraction fixtures, `reports/agent_eval.json` | owner reviews recorded fixtures and extraction accuracy |
| A6a UI design | UI brief, user flows, clickable prototype, German/English string list | owner approves the prototype | owner approves or edits the design and may supply a template |
| A6b-1 API and security base | `api/main.py` (the endpoints of 3.12, plus those the A6a review adds), persistence functions in `db.py`, users, sessions, `audit_log`, roles and grants migration, upload checks, CSRF and headers, `einvoice user add`, ruff `S` rules, hostile-PDF fixtures, `docs/notes/security.md` | upload, review, approve, booking against Compose Postgres through the API with a login; 3.14 items 1, 2, 3 (server side), 4 (limits and storage), 5 (grants, agent role), 6, 7, 8 (the default password) and 10 pass, and `ruff` with the `S` rules is clean | owner reads the LLM data-flow table (3.14 item 7) |
| A6b-2 UI | the UI from the approved design artifact (templates, static files, strings), the UI quality gate of 3.12 as Playwright tests, a first `README.md` (what it does, architecture, how to run, live numbers from `reports/`, Limitations) | screenshots in `docs/ui/screens/`, keyboard run and browser check pass | owner tries 5 cases in the UI |
| E1 Real-layout benchmark | `benchmark.py`, `einvoice benchmark`, corpus replies in `evals/recorded/<model>/corpus/`, `reports/real_layout.json` (4.2); two more recorded agent runs and `reports/agent_eval_runs.json` (spread over three runs, cases passed in all three) | the recording runs against the hosted model; KoSIT over the testsuite | |
| A7 Monitoring | metrics in `api/main.py`, `ml/drift.py`, `einvoice retrain`, `einvoice drift`, `deploy/grafana/einvoice.json`, Prometheus in Compose | Grafana shows live metrics; a drift row is written | |
| A8 Infra | full `deploy/docker/*`, `deploy/compose.yaml`, `.github/workflows/ci.yml` (dispatch-only), `deploy/terraform/*` | full Compose stack with `/health`; the Compose smoke test passes in CI; `terraform validate`; 3.14 items 4 (validator network), 5 (deploy-time users), 8 and 9 wired | before the first GHCR push |
| A9 Ship | CI on push/PR with the eval gates (synthetic and real-layout replay), Azure demo, `docs/RELEASE_CHECKLIST.md`, final `README.md` with numbers from `reports/`, demo GIF (Playwright), `docs/notes/*` | CI green; public URL works during the demo; release gate passed; every row of 3.14 has its result in the checklist | before Azure (owner sets a budget); release gate sign-off before the repo is public; go-ahead for the history rewrite |

Test commands: `ruff check . && pytest -m "not integration" -q` for every phase;
`pytest -m integration -q` where the phase touched a service.

### Release gate (A9)

Run by the agent, one result per item written to `docs/RELEASE_CHECKLIST.md`, signed off by
the owner before the repository is public.

- Secrets: scan the working tree and the full git history (gitleaks or trufflehog in a
  container, plus GitHub secret scanning). `.env`, `mlflow.db`, Terraform state and key
  files are not tracked and never were. Rotate any key that ever appeared in a file.
- Personal data: search fixtures, `DATA_SOURCES.md`, docs and git author metadata for names,
  emails and IBANs that are not from the generator. Confirm every corpus file is public and has
  its licence notice. The commit email is a no-reply address.
- Dependencies and images: `pip-audit` on `requirements.lock`, Trivy on both images, licence
  check of the dependencies against the repository's MIT licence.
- Hardening: no default passwords outside local Compose; Compose ports bound to localhost;
  Compose and Terraform read secrets from `.env` or variables; upload size limit and file
  type check in the API; XML parsing safe against XXE (retest with a hostile sample); CORS and
  CSRF settings of the web app; no stack traces in API responses.
- Agent safety: the guardrail tests pass (no booking tool, unknown citation escalates, empty
  retrieval escalates); invoices with instructions hidden in the PDF text do not change the
  decision.
- History: every commit of every branch and tag is authored and committed with the no-reply
  address (GitHub as committer of web merges excepted) and no message has a tool or
  attribution line. The one-time rewrite of `main` that this needs happens here, on the owner's
  explicit go-ahead.
- Repository hygiene: `STATE.md` and the docs contain no private notes or machine paths; no
  working files of the build setup are tracked; branch protection on `main`; secret scanning and
  Dependabot enabled.

## 9. Design note template (`docs/notes/<topic>.md`)

```
# <Component>
What it does: two or three sentences.
How it works: the steps, with file and function names.
Why this way: the choice and the alternative I rejected, with the reason.
How it is tested: which tests, what they prove, what they do not.
Limits: what would break first and what I would change next.
```
