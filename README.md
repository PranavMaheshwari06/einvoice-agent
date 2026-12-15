# Proofbook

**Accounts-payable checks for German e-invoices** (repository: `einvoice-agent`)

![Python 3.12](https://img.shields.io/badge/python-3.12-blue) ![License: MIT](https://img.shields.io/badge/license-MIT-green)

Since 1 January 2025 every German business must be able to receive structured e-invoices.
During the transition an accounts-payable inbox gets a mix: XRechnung XML, ZUGFeRD PDFs with
XML inside, plain PDFs and scans. Large companies buy ERP add-ons for this. Small businesses
check every invoice by hand.

Proofbook takes one incoming invoice and turns it into a checked booking proposal. It reads or
extracts every field together with its evidence, validates the file against the official KoSIT
validator, runs the legal and business checks, suggests the SKR03 ledger account, and **books
automatically only what the checks can prove**. Every other invoice goes to a person with
machine-readable reasons, and an LLM agent explains the case and cites the rule it relies on.

One principle runs through the whole design: **rules decide; models extract and explain.** No
model output books anything on its own.

### At a glance

- **Document AI with proof.** Every extracted value carries its source, either an XPath or a
  page and an exact quote, and the code rejects quotes that aren't on the page.
- **Legal rules as code.** §14 UStG mandatory fields, invoice arithmetic, VAT-id check digits,
  duplicates, PO and goods-receipt matching and bank-detail fraud signals, with each rule cited.
- **Machine learning measured honestly.** A baseline and an embedding model, splits by seller
  against leakage, thresholds chosen on validation and reported once on test, and a risk bound.
- **An LLM agent with guardrails.** A LangGraph agent with read-only MCP tools, retrieval over
  pgvector, mandatory citations and no booking tool, evaluated against a baseline.
- **Reproducible engineering.** A dev container, pinned dependencies, replayable model answers
  so tests need no key, and integration tests against real Postgres and the KoSIT validator.

**Contents:** [Results](#results) · [How it works](#how-it-works) ·
[Design decisions](#design-decisions) · [Tech stack](#tech-stack) ·
[Quick start](#quick-start) · [Testing](#testing-and-evaluation) ·
[Security](#security-and-data) · [Status](#status) · [Limitations](#limitations)

---

## Results

All numbers come from files the code wrote under [`reports/`](reports/). The gold set is
synthetic, so read them as an upper bound for real documents (see [Limitations](#limitations)).

| What | Result | Source |
|---|---|---|
| Automatic booking on the held-out test split (484 invoices, all formats) | **75 booked (coverage 15.5 %), 0 wrong**; 95 % upper bound on the true error rate 0.04 (rule of three) | `reports/metrics.json` |
| Thresholds | Extraction confidence ≥ 0.99, GL score ≥ 0.90, both chosen on the validation split (77 of 297 booked, 0 wrong) and then applied once to test | `reports/metrics.json` |
| GL-account model (champion: TF-IDF + logistic regression) | Test macro-F1 0.82, accuracy 0.83; the e5-embedding model reached 0.80 and 0.82 | `reports/gl_coder.json` |
| Review agent (32 cases, replay of one recorded run) | 25 of 32 cases passed; right action in 0.906 of cases against 0.219 for "always escalate"; citation recall 0.9 | `reports/agent_eval.json` |

![Risk-coverage curve on the test split](reports/risk_coverage.png)

**How to read the headline.** I don't report accuracy. I report *coverage*: the share of
invoices booked with no person involved, taken at the point where **no** automatic booking was
wrong. A wrong booking is a wrong vendor, amount, VAT, account or due date, or booking an
invoice that should have gone to review. Zero errors in 75 bookings does not prove the error
rate is zero, so I also give the rule-of-three bound (3 / n). Coverage is lower on test than on
validation because the test split has sellers the model has never seen.

---

## How it works

```
file ──> detect ──┬─ XML (UBL / CII) ─────────┐
                  ├─ ZUGFeRD PDF ─ embedded ──┤──> parse ──> KoSIT validation ──┐
                  ├─ plain PDF ── text layer ─┤                                 │
                  └─ scan ─────── OCR ────────┴──> LLM extraction + quote check ┤
                                                                                v
                                  Invoice (canonical, every field with evidence and confidence)
                                                                                │
                 rules: §14 UStG fields, arithmetic, VAT id, duplicates,        │
                        PO / goods-receipt match, changed bank details ─────────┤
                 GL-account suggestion (SKR03, with a score) ───────────────────┤
                                                                                v
                                          decision: AUTO_BOOK  |  REVIEW(reasons)
                                                                                │
                            REVIEW ──> agent explains and proposes, with citations
                                       ──> a person approves, corrects or rejects
```

1. **Detect** ([`parsing/detect.py`](src/einvoice/parsing/detect.py)). The format is decided
   from the file's content, never from its name: the XML namespace (UBL or CII), an embedded
   `factur-x.xml` / `xrechnung.xml` attachment, a text layer, or none of those (a scan).
2. **Structured path** ([`parsing/`](src/einvoice/parsing/),
   [`validation/kosit.py`](src/einvoice/validation/kosit.py)). XML is parsed with lxml into one
   canonical model, mapped by EN 16931 business terms (BT-1 invoice number, BT-112 gross, …).
   Every field keeps the XPath it came from. The XML is then sent to the KoSIT validator daemon,
   and its report is kept with rule ids such as `BR-DE-15`.
3. **Unstructured path** ([`extraction/`](src/einvoice/extraction/)). Text comes from pdfplumber,
   or from tesseract (German) for scans. An LLM returns JSON in which every field has a value,
   a page, the exact quote it was read from, and a confidence. The code then checks that each
   quote really appears on that page. If it doesn't, the field's confidence drops to 0 and the
   invoice gets the reason `EVIDENCE_NOT_FOUND`. A made-up value can't pass as a read one.
4. **Rules engine** ([`rules/`](src/einvoice/rules/)). These are plain functions with no model
   in them: the mandatory content of §14 Abs. 4 UStG (with the §33 UStDV small-invoice relief),
   line and total arithmetic in cents, the German VAT-id check digit (ISO 7064 MOD 11,10),
   duplicate detection, 2-way and 3-way PO matching with the tolerances of the AP policy, and
   fraud signals (unknown vendor, IBAN differs from the vendor master record).
5. **GL-account suggestion** ([`ml/`](src/einvoice/ml/)). This predicts the SKR03 account per
   line from the item text and the seller name. Two models are trained, compared on validation
   and logged to MLflow: TF-IDF + logistic regression (the baseline) and multilingual-e5-small
   embeddings + logistic regression. The better one is registered as the `champion`.
6. **Decision** ([`rules/engine.py`](src/einvoice/rules/engine.py)). The invoice is booked
   automatically only if all of these hold: the file was validated (or every required extracted
   field has confidence ≥ the extraction threshold), every check passes, the PO match passes, and
   the GL score is ≥ the GL threshold. Otherwise it goes to review with *every* failing reason
   code, not just the first.
7. **Review agent** ([`agent/`](src/einvoice/agent/)). This is a LangGraph loop over read-only
   tools served by an MCP server: `get_invoice`, `get_purchase_order`, `get_vendor_history` and
   `search_rules`. `search_rules` is retrieval over pgvector, built from §14 UStG, the AP policy
   and the XRechnung BR-DE rules. The agent proposes approve, request a correction, reject or
   escalate, and it can draft a German email to the vendor. It has **no tool that books**.
8. **One path for measuring and serving** ([`pipeline.py`](src/einvoice/pipeline.py)). The
   evaluation and the API call the same `process()` function, so what I measure is what would
   run. The validator, the language model and the GL model are passed in as arguments, which is
   also how the tests replace them.

---

## Design decisions

These are the choices I would defend in a review, each with the reason behind it.

- **Evidence on every field.** Every value carries either an XPath or a page and an exact quote.
  A reviewer sees where each number came from, and the quote check turns a model's
  hallucination into a low-confidence field instead of a wrong booking.
- **A deterministic gate, not a model, decides what is booked.** Models are good at reading
  messy documents and explaining cases. They are not a control. The booking decision uses only
  rule results, extraction confidence and the GL score, never model prose.
- **The metric fits the business risk.** A wrong automatic booking costs far more than a manual
  review, so I sweep both thresholds and report the highest coverage at zero observed errors,
  with an upper bound on the risk.
- **Leakage controls.** Train, validation and test are split by seller, so the test set holds
  sellers the model has never seen. Thresholds are chosen on validation and reported once on
  test. Coverage on test came out lower than on validation, which is the direction I'd expect
  if there is no leakage.
- **I removed calibration after measuring it.** The design originally had isotonic
  calibration. On real runs it cut coverage at 98 % precision about tenfold, and its flat steps
  kept wrong bookings above the threshold. The gate only needs a good ranking, so the threshold
  is picked from the raw score on validation. Expected calibration error is still reported.
- **Guardrails come from observed failures.** In the recorded agent run the model approved
  invoices it could not have checked, and in one case it drafted an email asking the invoice's
  sender to confirm a new IBAN, which is the usual invoice-fraud path. The guardrails now refuse
  `approve_booking` whenever a review reason can only be cleared by the document, the validator
  or the vendor master data. With changed bank details they allow only reject or escalate, and
  they draft no email. Every citation must come from a tool result in the same run; otherwise
  the proposal is escalated.
- **Tests need no API key.** A replay chat model returns recorded answers, including tool
  calls, from fixture files. Tests and CI never call a hosted model, and a recorded run replays
  the same way every time.
- **A small, explainable stack.** I use plain SQL migrations instead of an ORM, pgvector inside
  Postgres instead of a separate vector database, numpy instead of a drift library, and plain
  functions instead of class hierarchies. Each module does one thing.

---

## Tech stack

| Area | Tools |
|---|---|
| Language and models | Python 3.12, pydantic v2, `decimal` for all money |
| Documents | lxml, pypdf, pdfplumber, pypdfium2, tesseract (`deu`), drafthorse (CII writer) |
| Validation | KoSIT validator daemon with the XRechnung 3.0.2 configuration (Java, own container) |
| Machine learning | scikit-learn, sentence-transformers (`intfloat/multilingual-e5-small`), MLflow model registry |
| Agent and retrieval | LangGraph, MCP (FastMCP server, `langchain-mcp-adapters`), PostgreSQL 16 with pgvector |
| LLM providers | replay (tests), any OpenAI-compatible endpoint (recorded with Gemini), Ollama, Anthropic |
| Infrastructure | Docker Compose, VS Code dev container, pinned `requirements.lock` |
| Quality | pytest (unit and integration markers), ruff with the security (`S`) rules |
| In progress | FastAPI + Jinja2 + HTMX web app with login and roles, Prometheus/Grafana, Terraform for Azure |

---

## Repository layout

```
src/einvoice/
  parsing/      format detection; UBL, CII and ZUGFeRD parsers; safe XML parsing
  validation/   KoSIT validator client and report parser
  extraction/   PDF text, OCR, LLM extraction with the quote check
  rules/        §14 UStG, arithmetic, duplicates, PO matching, fraud signals, decision engine
  ml/           GL-account models, training and MLflow registration
  agent/        LangGraph review agent, MCP server, retrieval, agent evaluation
  synth/        seeded generator for vendors, POs, goods receipts and invoices with gold labels
  db/           psycopg access and plain SQL migrations
  pipeline.py   one end-to-end function used by the evaluation and the API
  evaluate.py   risk-coverage evaluation and threshold sweep
  convert.py    outgoing side: write XRechnung CII and validate it
  llm.py        one function that returns the chat model for the configured provider
  cli.py        the `einvoice` command
tests/          unit tests mirror the package; integration tests need the services
evals/          agent cases and the recorded model run
reports/        every published number and the risk-coverage plot
docs/           specification, design notes per component, UI design
deploy/         Dockerfiles and Compose
```

---

## Quick start

Docker with Compose is required. Python, tesseract with German data and the pinned packages
live in the dev container. Postgres with pgvector and the KoSIT validator run beside it.

```bash
git clone https://github.com/PranavMaheshwari06/einvoice-agent.git
cd einvoice-agent
make up             # builds the images, starts dev, postgres, validator and mlflow
```

Open the folder in VS Code and choose "Reopen in Container". In the container terminal:

```bash
make fetch              # public test data (ZUGFeRD corpus, XRechnung testsuite, KoSIT rules) into data/raw/
make check              # ruff and the unit tests
make test-integration   # tests against Postgres and the validator
```

Then run the pipeline end to end:

```bash
einvoice seed --seed 1             # 2,000 synthetic invoices with gold labels in data/synth/
einvoice db migrate                # apply the SQL migrations
einvoice db load                   # vendors, purchase orders and goods receipts
einvoice db index                  # embed §14 UStG, the AP policy and BR-DE rules for retrieval
einvoice train                     # train both GL models, register the champion in MLflow
einvoice eval                      # risk-coverage evaluation -> reports/metrics.json
einvoice agent-eval --replay-dir evals/recorded/gemini-3.5-flash-lite
                                   # replay the recorded agent run -> reports/agent_eval.json
einvoice convert <file> --out out.xml   # write XRechnung CII and validate it with KoSIT
```

Without VS Code, run any command with
`docker compose -f deploy/compose.yaml exec dev <command>`. `make down` stops the services;
the database and the model cache stay in Docker volumes. On Windows, clone inside the WSL
filesystem (`~/`), not under `/mnt/c`.

An API key is only needed to record new model answers. It goes in `.env` (git-ignored);
`.env.example` lists the variable names. Without a key, `LLM_PROVIDER=replay` is used.

---

## Testing and evaluation

- **Unit tests** (`pytest -m "not integration"`) run on the real public sample invoices in
  `tests/fixtures/` and on replayed model answers. They need no services and no key.
- **Integration tests** (`pytest -m integration`) run against the live Postgres, the KoSIT
  daemon and the e5 model, each in a throwaway database schema.
- **Generator self-check.** The synthetic generator injects about 20 % labelled problems
  (missing VAT id, wrong VAT sum, duplicate, price above PO, changed IBAN, …). A test runs the
  rules engine over every structured file and requires its reasons to equal the gold reasons.
- **Pipeline evaluation** (`einvoice eval`). It sweeps the two thresholds on validation, picks
  the operating point with the highest coverage at zero wrong bookings, and reports it once on
  test, with the curve and the worst errors.
- **Agent evaluation** (`einvoice agent-eval`). 32 cases in `evals/agent_cases.yaml` check the
  action, the citations and the guardrail behaviour against a baseline that always escalates.
  A recorded run is replayed, and a test pins the committed report to that replay.

---

## Security and data

- Invoices are treated as untrusted input. XML is parsed without resolving external entities,
  expanding entities or touching the network.
- The agent can't book. Its proposals need citations from its own tool results, and a person
  decides. Prompt injection inside an invoice can't change the decision, because the decision
  never reads model text.
- Only public data (listed with licences in [`DATA_SOURCES.md`](DATA_SOURCES.md)) and synthetic
  data are used. Only synthetic invoices and screened public corpus files are sent to a hosted
  model.
- No secrets in git. The Compose ports are bound to localhost.
- Still being built: login with roles (clerk and approver), CSRF protection and security
  headers, upload size and type limits, an append-only audit log, and separate database roles
  with no DELETE grant. These are specified in [`docs/SPEC.md`](docs/SPEC.md) section 3.14.

---

## Status

| Done | In progress | Next |
|---|---|---|
| Parsers, KoSIT client, rules engine | API with login, roles and audit trail | Benchmark on real-layout public invoices |
| Synthetic data generator with gold labels | Web UI (design done, templates next) | Monitoring and drift (Prometheus, Grafana) |
| Text, OCR and LLM extraction with evidence | | Dockerfiles, CI, Terraform for Azure |
| GL-account models, MLflow, risk-coverage evaluation | | CI eval gates, hosted demo |
| Review agent with MCP tools, retrieval and guardrails | | |

---

## Limitations

- **Synthetic gold set.** The invoices come from my own generator with three PDF layouts, so
  extraction and booking numbers are an upper bound for real documents. A benchmark on public
  real-layout invoices is the next phase.
- **Coverage is modest.** 15.5 % of test invoices are booked automatically. The limit is the GL
  model on sellers it has never seen, not the rules. At a GL threshold of 0 the rules alone
  booked exactly the clean structured invoices and no invoice that needed review.
- **The agent figure is not held-out.** The guardrails were written after I saw the recorded
  run, so 0.906 action accuracy is measured on the same cases. It is also one run of a
  non-deterministic model; repeat runs are planned and will be reported as a spread.
- **The headline isn't reproducible from a fresh clone yet.** The recorded extraction answers
  behind `reports/metrics.json` are not committed, and the run also needs the generated data,
  the MLflow champion and the live validator.
- **No web app yet.** The pipeline runs from the command line. The API and the UI are in
  progress.
- The ZUGFeRD PDFs that `einvoice seed` writes are not valid PDF/A-3. I ran two of them through
  Mustang 2.26.0, which includes veraPDF, and both fail the same two rules: the Helvetica fonts
  are not embedded, and DeviceGray is used without an output intent. The XML inside them passes,
  and my parsers and rules read these files, but a strict PDF/A check would reject them.
- The mandatory-field rule gives every invoice with a gross total up to 250 EUR the small-invoice
  relief of §33 UStDV. §33 excludes services under §§ 3c, 6a and 13b UStG, and the rule doesn't
  check for those, so it can accept such an invoice with fields missing that §14 UStG requires.
- Left out on purpose, since this is a demo and not an audited archive: rate limiting and
  account lockout, password reset, MFA, tenant separation and write-once storage.

---

## Further reading

- [`docs/SPEC.md`](docs/SPEC.md): the full specification, including the pipeline, the
  security items and the data.
- [`docs/notes/`](docs/notes/): one design note per component (pipeline, GL coder,
  evaluation, agent, retrieval, LLM providers).
- [`DATA_SOURCES.md`](DATA_SOURCES.md): every public data source with its version and licence.

Licensed under the [MIT License](LICENSE).
