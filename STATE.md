# Build state

Read this first in every chat. Update it before every commit.

Current unit: **A6b-1.1b, not started**. A6b-1.1 was split at a commit boundary: A6b-1.1a
(reviews of the old A5 diff, the run_gold line, `pip-audit`) is done and pushed. A0 to A5, R0a,
R0b and A6a are done. Design: `docs/SPEC.md`. History: `docs/PHASE_LOG.md`.

## Next session
New chat in the dev container. Paste: `/build A6b-1.1b`

Branch `pranav/a6b1-api-security` (exists, started from `origin/main`): `git fetch origin`,
`git switch pranav/a6b1-api-security`.

Before the chat, owner on the host: `make lock`, then `make up` (mlflow 3.18 pin, setuptools and
filelock from the audit). In the chat, after the integration tests: rerun `pip-audit` from a
throwaway venv; if only orjson and torch remain, close the `[open: A6b-1]` audit line and move
orjson to an A9 line.

A6b-1.1b builds: migrations for `users`, `sessions`, `audit_log`, `invoice_files`, the roles and
grants (SPEC 3.14 items 1, 2, 5, 10), the Compose login users with the local passwords, the
persistence functions in `db/db.py`, and the grant tests (app role cannot UPDATE `audit_log` or
`invoice_files` and cannot DELETE anywhere; read-only role cannot write; a second migration in a
second throwaway schema works). Guardrail-grade slice: `builder` on opus, then `reviewer`.

Unit U (the UI design artifact) is published and waits for the owner's comments and approval
(link in the Units table). Comments are answered in a chat with `/build U`; the approval is
recorded here and in `docs/ui/brief.md`. A6b-2.1 starts only after it.

Do not touch: the files under `docs/ui/` until unit U or A6b-2.1.

### Audit 2026-12-15 (for A6b-1)
ruff clean, 357 unit and 8 integration tests pass, hooks present, no skipped test. The XML parser
refused a billion-laughs sample (libxml2 amplification limit) and left an external entity
unresolved, checked by hand; the A6b-1 tests still have to pin both.
- `agent/graph.py::mcp_tools` hands the whole environment, keys included, to the MCP subprocess;
  3.14 item 5 replaces it with `agent_database_url` only.
- `parsing/detect.py::detect_format` parses the PDF and extracts text from every page before any
  limit applies. The page cap of 3.14 item 4 has to run before detection, not only before OCR.
- `llm.py`: only the `openai` branch sets `REQUEST_TIMEOUT_SECONDS`; set it on the `ollama` and
  `anthropic` branches when they are first used (UNVERIFIED line, A6b).
- `parse_xml` and the extraction validation errors quote invoice text in their messages; the API
  error handler must log the type and request id only (3.14 item 7).
- The champion is loaded from MLflow with cloudpickle, so whoever can write to the registry can
  run code in the API. MLflow has no login and is bound to localhost; name it in
  `docs/notes/security.md`; A8 bakes the model into the image.
- Size: 4,398 lines of Python in `src/` (1,151 of them the generator) before the API, UI and
  monitoring, above the 3-4k aim of the working rules; keep the new modules small.

## Units
One chat per unit (owner decision 2026-12-15). Each unit runs the full quality gate on its diff,
updates the files of the end-of-unit list in the working rules, pushes, and ends with the paste
prompt of the next unit. A unit that outgrows one chat is split at a commit boundary into `.a`
and `.b` here. A phase box is ticked when its last unit passes.

| Unit | Status | Branch | Builds | Ends with |
|---|---|---|---|---|
| 0 | done 2026-12-15 | `pranav/a6b1-api-security` | plan written into SPEC, STATE, working rules and commands | prompt for A6b-1.1 |
| U | waiting for owner approval (second redesign published 2026-12-15) | none (hosted design page); source in `docs/ui/design/` | UI design artifact with motion and depth, from `docs/ui/brief.md`, `strings.js` and `data.js`; owner comments and approves. Canvas "Rechnungseingang UI design", https://claude.ai/artifact/H1QxUVLqL1Np5TS3EkzooK (private, version `1797340086-a6ef`): landing with login, inbox, invoice view, review queue, states; each at desktop and phone width | approval date and link here and in `docs/ui/brief.md` |
| A6b-1.1a | done 2026-12-15 | `pranav/a6b1-api-security` | old-diff reviews (4 fixes), `[open: A5]` closed, A3 and A5 live ticked, `pip-audit` rerun and mlflow pin raised | pushed |
| A6b-1.1b | next | same | migrations (users, sessions, audit_log, invoice_files, roles and grants), persistence in `db/db.py`, grant tests | integration green |
| A6b-1.2 | open | same | `api/main.py` with the endpoints of 3.12 and brief answer 2; login, sessions, roles; CSRF and Origin check; headers; error handler; upload checks with the page cap before `detect_format`; `einvoice user add` | upload, review, approve through the API with a login against Compose Postgres |
| A6b-1.3 | open | same | agent read-only role and MCP environment, LLM timeouts, no invoice text in logs, hostile-PDF fixtures and the two injection tests, live write-up, `docs/notes/security.md` with the data-flow table (corpus row included), phase reviews | STOP: owner reads the table; A6b-1 box |
| A6b-2.1 | open | `pranav/a6b2-ui` | templates and static files from the approved artifact, strings dict, vendored htmx, streamlit and the `ui` extra out, jinja2 and playwright in (owner: `make lock`, `make up`) | every screen works in the app |
| A6b-2.2 | open | same | Playwright UI gate of 3.12; `README.md` draft | STOP: owner tries 5 cases; A6b-2 box |
| E1.1 | open | `pranav/e1-real-layout` | `benchmark.py` and `einvoice benchmark` (SPEC 4.2): screen, text and scan inputs, recording, metrics, regex baseline, synthetic side by side, testsuite against KoSIT, `reports/real_layout.json` with its replay test | report checked for plausibility and leakage |
| E1.2 | open | same | model probe, two more agent recordings, `reports/agent_eval_runs.json`; README numbers updated | E1 box |
| A7 | open | `pranav/a7-monitoring` | `/metrics`, `ml/drift.py`, `einvoice drift`, `einvoice retrain`, Prometheus and Grafana in Compose | Grafana live, a drift row written |
| A8 | open | `pranav/a8-infra` | full Dockerfiles, Compose with api, CI dispatch-only with the Compose smoke test, Terraform for Azure, 3.14 items 4, 5, 8, 9 | STOP before the first GHCR push |
| A9.1 | open | `pranav/a9-ship` | CI on push and PR with the eval gates, Azure demo | STOP before Azure (owner sets a budget) |
| A9.2 | open | same | final README, demo GIF, `docs/RELEASE_CHECKLIST.md`, release gate | STOP: sign-off; go-ahead for the history rewrite |
| after A9.2 | open | | history cleanup before the repository is public (decision log 2026-12-05) | |

## Phases
From A6a on a phase has one box, ticked when its code, unit tests, live checks and integration
tests pass. Older phases keep two: `build` = code and unit tests, `live` = checked against the
real service.

- [x] A0 Scaffold: build, live
- [x] A1 Core (models, parsers, KoSIT client, rules): build; [x] live (R0b live, L1)
- [x] A2 Data (generator, AP policy, SKR03 subset, migrations): build; [x] live (R0b live, L1; the PDF/A line moved to A9)
- [x] A3 Extraction (text, OCR, LLM extraction, evidence check): build; [x] live (R0b, A5; closed in A6b-1.1)
- [x] R0a Environment (dev container, Dockerfile, Compose, lockfile): [x] build, [x] live (L1)
- [x] R0b Catch-up: [x] build (S1), [x] live (L1; the PDF/A line moved to A9)
- [x] A4 Models + eval: [x] build (S2), [x] live (L1; raw scores, no calibration, owner decision)
- [x] A5 Agent: [x] build (S3), [x] live (L1: recordings done; owner review done 2026-12-05; closed in A6b-1.1; extraction replies stay local, UNVERIFIED line to A9)
- [x] A6a UI design: [x] prototype built (S4), [x] owner approval (2026-12-04, answers in `docs/ui/brief.md`)
- [ ] A6b-1 API and security base (STOP: the owner reads the LLM data-flow table)
- [ ] A6b-2 UI and first README (STOP: the owner tries 5 cases)
- [ ] E1 Real-layout benchmark and agent repeat runs
- [ ] A7 Monitoring
- [ ] A8 Infra (no Kubernetes; STOP before the first GHCR push)
- [ ] A9 Ship: CI, Azure, release gate, final README, demo GIF (STOPs)

## R0b findings (from the audit before S1)
1. `config.py` had no key or base-URL fields and an MLflow default the library refuses. Done in S1.
2. The instruction file pointed at Stage B while this file said Stage A. Done in S1.
3. `engine._evidence_reasons` reports one code once; `run` de-duplicates codes, so REVIEW reasons are complete. Not a defect, closed.
4. `legal.py` lacks the §27 Abs. 38 UStG transition dates. Deferred until a rule needs them.
5. Missing tests for `legal.py` and the `db migrate` / `db load` handlers. Done in S1 (`test_legal.py`, `test_cli.py`).
6. No end-to-end function and no DB persistence or `RuleContext` builder: `pipeline.py` in A4 (SPEC 3.13), persistence in A6b.

## Decision log
One line each: date, decision, reason.

- 2026-10-31: `cli.py` has one subcommand (`config`) in A0; later phases add theirs when the code exists. Reason: no stubs, but `--help` must list something real.
- 2026-10-31: `fetch_data.py` takes the latest release of each KoSIT repo and the master commit of the ZUGFeRD corpus, and records the version in `DATA_SOURCES.md`. Reason: the SPEC names no fixed versions.
- 2026-10-31: setuptools as build backend, no extra dependency. CPU torch was installed in the venv before the rest to avoid CUDA wheels; `pyproject.toml` does not pin torch (comes with sentence-transformers).
- 2026-10-31: `tesseract` binary is not installed in this WSL; OCR tests in A3 must skip when it is missing.
- 2026-10-31: `Evidence` has a `bt` field next to `xpath`. `Invoice` also holds buyer address (BG-8), invoice period (BT-73/74), BT-107/108/113/114, and lines hold BT-132, BT-136/141 and BT-149. Reason: §14 needs the buyer address and period; arithmetic on real fixtures fails without allowances, charges and price base quantity.
- 2026-10-31: Rule context types (`Vendor`, `PurchaseOrder`, `PoLine`, `PriorInvoice`, `RuleContext`) live in `models.py`. `PoLine.received_quantity` is the summed goods receipts; `None` means 2-way match only.
- 2026-10-31: `engine.run` returns `(results, Decision)` so the caller can store every check. Missing GL probability counts as `LOW_GL_CONFIDENCE`.
- 2026-10-31: `legal.py` holds only constants a rule uses (VAT rates, §33 UStDV limit). The §27 Abs. 38 transition dates go in when a rule needs them.
- 2026-10-31: Price check is two-sided, code `PRICE_OUTSIDE_TOLERANCE`. VAT rate check: category S must be 19 or 7, other categories 0. A2's "wrong VAT rate" problem must use a rate outside these (e.g. 16), since rules cannot know the right rate for an item.
- 2026-10-31: Non-German seller VAT ids pass `INVALID_VAT_ID` with severity info (format only checked for DE).
- 2026-10-31: Fixtures: 14 public files, including the 03.07a pair (the only public files with line-level allowances). The corpus `unstructured/` Hetzner PDF is not used: it names a private person (DSGVO). Plain-PDF and scan tests build their files with reportlab and Pillow.
- 2026-10-31: No Java in this WSL, so the KoSIT report fixture is written by hand from `report.xsd` / `default-report.xsl`.
- 2026-10-31: `db/` is the package `einvoice.db` (`db.py` plus `migrations/*.sql`), listed under `package-data` in `pyproject.toml`. `einvoice db migrate` applies the SQL; `einvoice db load` loads vendors, purchase orders and goods receipts from the seed output (B1 needs it, SPEC names no command).
- 2026-10-31: `convert.py` exists since A2 with only `invoice_to_cii` (drafthorse), because the generator needs it; A4 adds the `convert` command and the KoSIT check. It refuses allowances and charges instead of dropping them. It writes placeholder contact and electronic address, since XRechnung requires them and the canonical `Invoice` has neither.
- 2026-10-31: Generator is split into `synth/catalogue.py` (37 items, data), `synth/render.py` (UBL writer, 3 PDF layouts, scan) and `synth/generate.py`. Each is over 300 lines because `ruff format` puts one argument per line and the logic needs several steps; none has a second implementation or option behind it.
- 2026-10-31: `einvoice seed` has `--count` (default 2000) because unit tests need a small set. Output: `vendors.json`, `purchase_orders.json` (lines carry their goods receipt or `null` for 2-way match), `gold.jsonl`, `invoices/`. Scans are PNG files.
- 2026-10-31: Gold labels: the invoice `gl_account` is the account of its largest line; `reasons` hold only rule codes (no `KOSIT_REJECTED`, no `LOW_GL_CONFIDENCE`); for `vat_sum_off` the gold amounts are the correct ones, the document states the wrong VAT. `test_generate.py` runs the A1 rules engine over every structured file and requires reasons == gold reasons; the same check over all 2000 files of seed 1 agreed.
- 2026-10-31: `missing_vat_id` and `missing_delivery_date` are only injected into invoices above 250 EUR, because the rules (correctly) do not require them for small amounts (§33 UStDV). The generator scales the first line up to get there.
- 2026-10-31: The same seed gives identical files except ZUGFeRD PDFs: drafthorse writes the current time into them. The test compares the embedded XML for those.
- 2026-10-31: Vendor split 24 train / 6 validation / 10 test; an unknown-vendor invoice has its own one-off vendor and gets a random split.
- 2026-10-31: SKR03 numbers and names in `skr03_subset.csv` were written from memory (generic names). 2026-11-03: every number was checked against the DATEV Standardkontenrahmen SKR 03, Art.-Nr. 11174, valid 2026 (the datev.de PDF, read as text). 22 numbers exist there with a matching account; 0650 and 0670 are bank-liability sub-accounts and 4610 does not exist, so they became 0420, 0480 and 4600. The names stay the project's own short forms (the DATEV list may not be reprinted); 4210, 4530, 4800, 4940, 4964 and 4980 are worded differently from DATEV's, and DATEV's 4800 is narrower (technical equipment and machines). Not checked: whether each catalogue item belongs on its account. `tests/unit/synth/test_catalogue.py` pins the pairs.
- 2026-10-31: `extract_invoice(pages, format, complete)` takes a plain `complete(prompt) -> str` instead of a chat model, since `llm.py` only arrives in A5; A5 wraps the chat model in a lambda. It returns `(Invoice, reasons)`; the reason `EVIDENCE_NOT_FOUND` is for the caller to add to the decision, the engine itself reports `LOW_EXTRACTION_CONFIDENCE` for the zeroed field.
- 2026-10-31: `ExtractedInvoice` is typed (`Extracted[Decimal]`, `Extracted[date]`), so a bad amount or date fails validation and triggers the one retry. It carries what the rules need (addresses, line price, line net sum, VAT breakdown, amount due). Line VAT category is set to `S` only for a positive rate; a 0 % rate leaves it empty.
- 2026-10-31: Replay fixtures `tests/fixtures/replay/extract_*.json` hold `{pdf, content}`, `content` being the JSON object the model would return. The third PDF is the synthetic `inv_00001.pdf` (copied to `tests/fixtures/synth/`), not a third corpus file: the corpus has no other plain-layout PDF in the fixtures and the unstructured Hetzner PDF names a person.
- 2026-10-31: Quote check compares with whitespace collapsed (line breaks in the PDF text layer would otherwise reject correct quotes); it is case- and character-exact otherwise.
- 2026-11-02: Stage A/B split dropped. Each phase had a `build` and a `live` part, built on different machines. Reason: the whole repo is on the owner's laptop now, and writing five phases without running them only moves the risk to the end.
- 2026-11-02: The old editor prompt files were replaced by one conventions file and three session commands (`build`, `check`, `verify`). Reason: one place for the working rules.
- 2026-11-02: Branches are named `pranav/<phase>-<topic>`, one per session. Reason: a random branch name says nothing about the work.
- 2026-11-02: `Makefile` gets `check` only; `up`, `down`, `test-integration` and `lock` arrive with the Compose file in R0a. Reason: no target for a file that does not exist.
- 2026-11-02: `Settings` holds `openai_api_key`, `openai_base_url` and `anthropic_api_key` (SecretStr); `mlflow_tracking_uri` defaults to `sqlite:///mlflow.db`. Reason: `.env` is read by pydantic-settings and not copied into `os.environ`, so `llm.py` must pass keys explicitly; MLflow 3.17 refuses the file store.
- 2026-11-02: The "tesseract binary is not installed in this WSL" line above is obsolete: R0a puts tesseract with the `deu` data into the dev container image.
- 2026-11-02: `pipeline.py` added to the SPEC (3.13). Reason: `evaluate.py` and the API need the same end-to-end function.
- 2026-11-02: UI stack is open until A6a; `streamlit` stays in `pyproject.toml` until then. Reason: the owner wants a designed, more interactive UI and reviews a prototype first.
- 2026-11-02: `test_three_replay_cases_exist` stays. The parametrized replay test already validates every fixture and its PDF, and the count guards against the parametrization silently becoming empty.
- 2026-11-02: LLM for recording: try a free OpenAI-compatible provider (Gemini first) behind a probe in A5; ask the owner before using a paid provider. Reason: owner's request; replay fixtures keep tests independent of the provider.
- 2026-11-02: GL model input is "item name | seller name" per line; the invoice account is predicted from the largest line, matching the gold label. The past-account feature is left out because grouped test sellers never have history.
- 2026-11-02: MLflow models are logged with `serialization_format="cloudpickle"`. Reason: skops (the default in 3.17) refuses `_CalibratedClassifier` and the injected encoder; the models come only from our own training run.
- 2026-11-02: `E5Encoder` caches vectors by text and returns itself from `__deepcopy__`. Reason: `CalibratedClassifierCV` clones the pipeline per fold and `clone` deep-copies `kw_args`, which would load the model and encode the same texts five times.
- 2026-11-02: `train` writes `reports/gl_coder.json` (both models, validation and test, raw-model ECE). Reason: the baseline comparison needs a file under `reports/` to be quoted.
- 2026-11-02: `engine.decide(invoice, context, results)` split out of `engine.run`, and `RuleContext.extraction_reasons` added. Reason: the threshold sweep re-decides stored results without running the checks again, and AUTO_BOOK is decided in one place.
- 2026-11-02: `pipeline.process` takes file bytes, not a path (SPEC 3.13 says path). Reason: the API receives uploads.
- 2026-11-02: `einvoice convert <file> --out <xml>` instead of `convert <invoice_id>` (SPEC 3.11). Reason: no stored invoices before A6b; switch to the id there.
- 2026-11-02: `einvoice eval` reads replay responses from `<dir>/replay/<id>.json` (`{pdf, content}`, the A3 fixture format); PDFs and scans without one are skipped and counted. Thresholds: extraction 0.5 to 0.99 (6 values), GL 0 to 1 in steps of 0.01; the operating point is the highest validation coverage with zero wrong bookings, ties to the stricter thresholds; the rule-of-three bound is capped at 1.
- 2026-11-02: `cli.main` sets `MLFLOW_DISABLE_TELEMETRY=true` unless set, and `tests/conftest.py` sets it. Reason: MLflow 3.17 sends usage telemetry over the network by default; the proxy of the build machine blocked it during a test run.
- 2026-11-02: R0a: `requirements.lock` is a plain `pip freeze` written by `make lock` from a clean python:3.12-slim container, with torch installed first from the PyTorch CPU index and that index as the first line of the file. Reason: pip alone is enough because `pyproject.toml` already pins with `~=`; uv or pip-tools would be a new tool for a file that changes rarely.
- 2026-11-02: R0a: one `Dockerfile` for dev and later api and ui, with the dev tools (pytest, ruff, make, git) in it; the user is uid 1000. Reason: tests run on the image that ships; a root user would leave root-owned `.pytest_cache` and `data/synth` in the mounted repo. The HF model cache is a named volume so a rebuild does not download e5 again.
- 2026-11-02: R0a: all three services sit in the Compose profile `core`, ports are bound to 127.0.0.1, the Postgres image is `pgvector/pgvector:pg16`, and `devcontainer.json` names the three services in `runServices`. `make install` is removed (the lock replaces it); `up`, `down` and `lock` run on the host, the other targets inside the container.
- 2026-11-02: R0a: the validator image pins jar v1.6.3 and configuration v2026-08-31 (XRechnung 3.0.2) as build ARGs, the same versions as `DATA_SOURCES.md`; Temurin 21 JRE because the configuration docs ask for Java 11 or later. `ADD --chmod=644` because a downloaded file is root-only otherwise and the daemon runs as a system user.
- 2026-11-02: `models.value_of` and `ustg14.compact_vat_id` are shared helpers. Reason: the field-unwrap and VAT-id compaction had several copies; evaluation must compare an extracted "DE 123 456 789" with the compact master-data id.
- 2026-11-02: S3 branch `pranav/a5-agent` starts from `origin/main` (owner: A4 and R0a are merged). That venv has no torch: the PyTorch CPU index was blocked there, so the lock was installed without torch and sentence-transformers; unit tests stub the encoder anyway.
- 2026-11-02: `llm.chat_model(settings, replay_file=None)`; replay needs the file. Agent replay fixtures are `{case, source, responses: [{content, tool_calls}]}` with `source` "hand-written" or "recorded from <provider>:<model>", so a report can say where its answers came from. Extraction keeps its `{pdf, content}` format (A3, brief). `llm.complete(model, prompt)` is the `complete` extraction takes.
- 2026-11-02: `agent/evals.py` (not named in the SPEC) runs `evals/agent_cases.yaml`; `einvoice agent-eval [--record]` writes `reports/agent_eval.json`. Each case fixes the tool answers and `search_rules` returns the case's chunks for any query, so a run depends only on the model and a recording replays identically. Baseline: escalate every invoice. PyYAML (already in the lock) is now a direct dependency of the `agent` extra for the SPEC's YAML file.
- 2026-11-02: `einvoice db index` builds `rule_chunks` from `data/raw` and the AP policy. Reason: the RAG needs the table filled and the SPEC names no command.
- 2026-11-02: Source ids: `UStG-14-<Absatz>`, `AP-<heading slug>`, BR-DE rule ids. BR-DE texts come from the UBL schematron of the validator configuration (39 rules incl. BR-DE-CVD-* and BR-DE-TMP-32, no BR-DEX; UBL texts are all German, CII has one English text). The schematron is copied unchanged to `tests/fixtures/kosit/`.
- 2026-11-02: e5 prefixes for retrieval: `query: ` for queries, `passage: ` for indexed texts, confirmed in the authors' code (`microsoft/unilm`, `e5/mteb_beir_eval.py`; Hugging Face is blocked here). `E5Encoder` takes the prefix. An encoder pickled before this change has no `_prefix`; no champion is registered yet (A4 live not run), so retraining in A4 live is enough.
- 2026-11-02: `AgentProposal` has `reasons` for the guardrail codes. A fourth code, `INVALID_PROPOSAL`, covers an answer that is not valid proposal JSON (also prose or code fences), and a run cut off after `MAX_TOOL_ROUNDS` = 6 rounds of tool calls. An overruled proposal keeps no model text, citations or email. `INSUFFICIENT_EVIDENCE` also applies when `search_rules` was never called.
- 2026-11-02: `search_rules` returns `{"chunks": [...]}`, at most `MAX_CHUNKS` = 8. Reason: FastMCP splits a returned list into several content items, and every returned chunk becomes citable. `MIN_SIMILARITY` = 0.80 is provisional; the SPEC rule "best below the cut-off, no chunks" is applied literally.
- 2026-11-02: `models.NotFound(LookupError)` marks a missing invoice or PO. The tool node sends only `NotFound` back to the model, because `KeyError` is a `LookupError` too and would hide programming errors. Over MCP the adapter returns every server error as a message (its default), so a database failure ends as an escalation.
- 2026-11-02: `get_invoice` returns field values without evidence (`invoice_summary`), plus review reasons and failed checks. Reason: the canonical record with XPaths and quotes is several times larger and the agent cites rules, not fields.
- 2026-11-02: `evaluate.run_gold` takes `complete_for(record)` (`replay` or `recording`) instead of a replay directory. `einvoice eval --record` sends PDFs and scans to `LLM_PROVIDER` and keeps the last reply that parses as JSON, so extraction's one retry still works while recording. `metrics.json` has an `extraction` field naming the source of the replies.
- 2026-11-02: `einvoice agent-eval` builds the corpus from `data/raw` also in replay mode, although replay never reads chunk texts. Reason: the same run checks that every case's source id exists in the real sources; CI does not run the agent eval (SPEC 7 gates only `einvoice eval`).
- 2026-11-03: R0b live found two writer defects through KoSIT over `data/synth`: the UBL writer put `currencyID` on every element of a multi-step path (`render._sub`), and the CII writer lacked BT-23 (`convert.PEPPOL_BILLING_PROCESS`, PEPPOL-EN16931-R001). Both are fixed, each with a test that failed before. `render.py` takes the XRechnung id, the contact fields and the Peppol URN from `convert.py`, so the two writers cannot drift apart.
- 2026-11-03: `tests/fixtures/kosit/report_reject_br_de_15.xml` is a real daemon report (406, BuyerReference missing) and replaces the hand-written one. `tests/fixtures/corpus/XRECHNUNG_Einfach.pdf` (public corpus file, listed in `tests/fixtures/NOTICE`) is the fixture for the `xrechnung.xml` attachment.
- 2026-11-03: The OCR integration test requires the invoice number and the seller name on every generated scan and leaves the amounts out. Tesseract misreads a digit now and then (inv_00187 of seed 1 gives 36,64 for 35,27); the arithmetic rule and the evidence check are what catch that.
- 2026-11-03: `SMALL_AMOUNT_LIMIT` = 250 EUR confirmed by the owner against §33 UStDV (gesetze-im-internet.de). `test_ustg14.py` pins 250.00 (relief applies) and 250.01 (it does not). The §33 exclusion for services under §§ 3c, 6a and 13b UStG is not implemented, on the owner's decision (open item in UNVERIFIED).
- 2026-11-03: The ZUGFeRD PDFs of the generator are not valid PDF/A-3 (Mustang 2.26.0 with veraPDF). The owner accepted this as a limitation: generate.py is unchanged, the README Limitations names it, and the UNVERIFIED line is tagged `[open: A9]`. R0b live and A2 live are ticked on that basis.
- 2026-11-12: A4 live: `mlflow` service in Compose profile `ml`, built from the project Dockerfile (mlflow 3.17.2 from the lock, no second image), SQLite backend and artifacts on the volume `mlflow-data` at `/home/dev/mlflow` (created in the Dockerfile, since a volume over a missing path is root-owned), port bound to 127.0.0.1. `--allowed-hosts mlflow:5000,localhost:5000,127.0.0.1:5000` because MLflow 3.17 compares the Host header exactly, port included, and only allows localhost and private IPs by default. `make up` starts `core` and `ml`; the dev service gets `MLFLOW_TRACKING_URI=http://mlflow:5000`. Reason: SPEC 7 adds mlflow in A4; every later phase needs the champion.
- 2026-11-12: No calibration step for the GL model (owner decision at the A4 STOP; SPEC 3.6 changed, `ml/coding.py::calibrate` and `E5Encoder.__deepcopy__` removed; the latter only let the calibration folds share one encoder). The gate uses the logistic regression's top probability with the threshold chosen on validation. Reason: isotonic as specified cut coverage at 98 % precision about tenfold and its plateaus kept 4 wrong bookings above GL 0.60 to 0.85; top-label isotonic on out-of-fold scores calibrated best but had four score levels and lower coverage; the threshold is picked empirically, so ranking decides. ECE stays in the report; the UI should call the number a model score.
- 2026-11-12: Closed live: the real e5 model loads with the `query: ` prefix and both models log to the Compose MLflow; `einvoice eval` loaded `gl-coder@champion` from it; `einvoice convert` output is accepted by KoSIT (`test_live_validator_accepts_a_ubl_invoice_written_as_cii`). `load_champion` from the Compose server gets no integration test: a test would have to register a model there and would move the shared `champion` alias; `test_train.py` covers the round trip on a temporary SQLite store.
- 2026-11-12: `MIN_SIMILARITY` = 0.82 from a live probe with the real e5 index (55 chunks): 8 invoice questions scored 0.836 to 0.937 at the top, 6 unrelated questions 0.749 to 0.804. The margin is 0.03 on 14 queries, so the cut-off is a judgement, not a measurement. `UStG-14-4` is 523 tokens with the `passage: ` prefix; e5 embeds the first 512 and the agent still gets the full text, accepted rather than splitting one Absatz.
- 2026-11-12: `llm.SignedToolCallsChatOpenAI` (a second class in `llm.py`) for `LLM_PROVIDER=openai`. Reason: Gemini 3 rejects every tool result whose call comes back without its `extra_content.google.thought_signature` (ai.google.dev thought-signatures and OpenAI-compatibility pages; thinking cannot be turned off on Gemini 3), and langchain-openai 1.7.3 drops that field. It copies the field into `AIMessage.additional_kwargs` on the way in and back onto the tool call on the way out; real OpenAI never sends it. Replay fixtures keep only content and tool calls, so no signature is in git. `test_llm.py` round-trips a raw Gemini response, so an upgrade that breaks the hook fails in CI.
- 2026-11-12: `llm.REQUEST_TIMEOUT_SECONDS` = 120 on the `openai` branch. Reason: the client waits forever by default and a free-tier Gemini call hung for over 5 minutes; the A6b API must not hang with it.
- 2026-11-12: Setting `LLM_REQUESTS_PER_MINUTE` (0 = no limit) feeds langchain-core's `InMemoryRateLimiter` (bucket of one) on every live provider. Two real values: 14 for the Gemini free tier (15 per minute per model), 0 for a paid key. The limiter is per process; several API workers on one free key would need a lower value.
- 2026-11-12: Recording model `gemini-3.5-flash-lite` through `OPENAI_BASE_URL` (free tier: 15 requests per minute, 500 per day). Probed and refused: `gemini-2.5-flash` returns 404; `gemini-3.5-flash` is served as `gemini-3.6-flash` with 20 requests per day on the free tier, too few for one run (about 130 agent plus 300 extraction requests); `gemma-4-31b-it` writes `<thought>` text before its JSON and finished 5 cases in 10 minutes with 500 errors. Paying for Gemini would lift the quotas but not the signature requirement.
- 2026-11-12: `evaluate.recording` reuses a reply already saved under `<dir>/replay/`. Reason: the daily quota cut the first full run off; a rerun now asks the model only for the missing invoices.
- 2026-11-12: `live_connection` moved from `test_db.py` to `tests/conftest.py`, since `test_rag.py` needs the throwaway schema for its pgvector test.
- 2026-11-12: Recorded agent fixtures are kept in `evals/recorded/gemini-3.5-flash-lite/` and `tests/fixtures/replay/agent_*.json` stay hand-written until the owner decides. Reason: three tests in `test_evals.py` require every replay to reach the expected proposal, which holds for hand-written answers and not for a model that passes 25 of 32; a test is not weakened to fit.
- 2026-11-16: The recorded agent fixtures and `reports/agent_eval.json` are committed (140 KB) so they are not only on one laptop; no test reads them yet. How they sit next to the hand-written replays is still the owner's decision at the A5 STOP. The extraction replies stay git-ignored until that decision.
- 2026-11-16: SPEC 3.14 "Security" added from the owner's 2026-11-12 choice of real-use hardening, one row per item with its phase and its test (A6b-1: login and roles, audit trail, CSRF and headers, uploads, database roles, prompt injection, data flow, retention, ruff `S`; A8: secrets wiring, validator network, deploy-time users, Azure TLS, encryption and backups; A9: scans, restore test). Choices and reasons: passwords with `hashlib.scrypt` and server-side sessions with a hashed token in a cookie, so no hashing or session library is added; CSRF token plus Origin check, because htmx sends one header; originals stored as `bytea` in Postgres; no customer-managed keys or key vault, because they add cost and moving parts to a demo. Not built, named in the README Limitations: rate limiting, lockout, password reset, MFA, write-once storage.
- 2026-11-16: Retention read from the law on gesetze-im-internet.de: 8 years for received invoices (§ 14b Abs. 1 UStG) and for Buchungsbelege (§ 147 Abs. 1 Nr. 4, Abs. 3 AO), from the end of the calendar year, not ending while the assessment period is open. The application never deletes these rows (no DELETE grant); deleting after the period is manual. Reason: a retention column and a purge job would be a feature the demo does not need, and the grant gives the same protection with one migration.
- 2026-11-16: A6b is split into A6b-1 (API, persistence and the security base) and A6b-2 (the UI). Reason: with the hardening scope one session is too large to review and to defend; the first half has its own STOP (the data-flow table), the second keeps "owner tries 5 cases in the UI". A6b-2 also gets a UI quality gate (SPEC 3.12).
- 2026-11-16: Ruff `S` rules are enabled in A6b-1. Reason: they are security lints inside the linter the project already runs, so no new tool. A first run found no defect in the code: tests and the seeded generator need per-file ignores, and the single hit in `scripts/fetch_data.py` (S202) is a false positive, checked with a zip containing `../` and absolute names.
- 2026-11-16: From A6a on a phase has one box and one session, all on the laptop in the dev container; the `build` / `live` split and the separate build machine are dropped. Reason: every service runs in the dev container, so the split only delayed the live checks.
- 2026-11-16: `pranav/spec-hardening` is based on `pranav/a5-live`, not on `main`, and is a plain branch instead of a worktree. Reason: the A5 branch already changed SPEC and STATE, so a branch from `main` would conflict there, and the recording that needed the isolation has finished.
- 2026-11-16: A fresh-context review of the SPEC 3.14 draft found 19 points; the ones that changed the design are applied. A correction books the invoice, so only the `approver` may correct, approve or reject. Originals go to their own table `invoice_files` (INSERT and SELECT only) because the app role must not be able to UPDATE a stored original; `audit_log` is append-only the same way. The agent's database tools get a read-only role through a second setting `agent_database_url`, which `agent/graph.py` hands to the MCP subprocess (two real values: the app role and the read-only role). The role migration creates roles only if missing and grants on the current schema, because roles are cluster-wide and the integration tests use throwaway schemas. Password hashing runs with an explicit `maxmem` and at most two parallel hashes (checked: the default limit rejects the usual scrypt cost, and there is no rate limiting). Upload type detection follows `parsing/detect.py`, and a rendered-size cap is added because `ocr.py` renders at 300 dpi. The prompt-injection test asserts the rules' decision, not model text, and its live run is a write-up, not a new report file. `config.py` defaults `database_url` to the Compose password, so A6b-1 removes that default. `bookings`, `corrections` and `audit_log` are kept on the 10-year side (Aufzeichnungen).
- 2026-12-02: One Python image `einvoice-app`: `dev` builds it, `mlflow` reuses the tag. Reason: two services built the same Dockerfile into two tags (`einvoice-dev`, `einvoice-mlflow`), so a changed `requirements.lock` could leave the MLflow server on older packages than the client.
- 2026-12-04: A5 review. Guardrail `UNVERIFIABLE_ACTION` in `agent/graph.py::check_action` (SPEC 3.7): `approve_booking` is refused for `NOT_VALIDATED`, `EVIDENCE_NOT_FOUND` and `LOW_EXTRACTION_CONFIDENCE`, and with `BANK_DETAILS_CHANGED` only reject or escalate stand and no vendor email is drafted. Reason: in the recorded run the model approved three invoices it could not have checked, with an invented check in the explanation, and drafted an email asking the invoice's sender to confirm a new IBAN, the usual invoice-fraud path; the AP policy asks for a known channel. Written after seeing these cases, so the guarded action accuracy is not a held-out number; the prompt and the cases are unchanged.
- 2026-12-04: Recorded and hand-written agent replies coexist: `tests/fixtures/replay/` stays hand-written and is the contract of the graph and guardrails (every case reaches its expected proposal); `evals/recorded/<model>/` is the evidence, and `reports/agent_eval.json` is its replay, pinned by `test_the_committed_agent_report_is_the_replay_of_the_recorded_run`. `einvoice agent-eval --replay-dir` chooses between them (two real values). `evals/recorded/gemini-3.5-flash-lite/agent_eval.json` keeps the report of the recording run itself.
- 2026-12-04: A6a answers (owner): FastAPI + Jinja2 + HTMX with motion from CSS and the View Transitions API; React was considered and not taken (Node build, npm supply chain outside the A9 scans, JSON API with token CSRF, more code to defend). Points 2 to 6 as recommended in the brief; SPEC 3.14 overrides the brief on login and inline script.
- 2026-12-04: `gh` from Debian (2.46.0 in trixie) in the image and a `gh-config` volume for its login. Reason: pushes and pull requests from the dev container without the editor's credential helper; the token stays out of the repository and survives rebuilds.
- 2026-12-04: The two S4 commits were rewritten to the owner's name and noreply address and without tool trailers, and `pranav/a6a-ui-design` was force-pushed with a lease, on the owner's request. `main` keeps 13 older commits authored as the tool from the cloud sessions; `main` is never rewritten.
- 2026-12-04: `pranav/dev-env-single-image` (which holds A5 live and the SPEC hardening) merged into `pranav/a6a-ui-design`. Reason: the A6a branch started from `pranav/a5-agent` and missed 21 commits of `main` and the chain; one branch with everything gives one pull request and lets A6b-1 start from `main` after one merge. Only STATE.md, GUIDE.md and PHASE_LOG.md conflicted; both sides kept.
- 2026-12-02: `init: true` on `dev`, `mlflow` and `validator`. Reason: `sleep infinity` and the JVM ignore SIGTERM as PID 1, so every stop waited 10 s and ended in exit 137.
- 2026-12-02: Dev container settings `updateRemoteUserUID: false`, `shutdownAction: none`, and `mlflow` removed from `runServices`. Reason: the image user and the host user are both uid 1000, so the UID wrapper image `vsc-einvoice-agent-*-uid` only added a duplicate; the validator needs about 60 s to become healthy, so the stack stays up between sessions; MLflow is first needed in A4 and not at editor start.

- 2026-11-03: S4 branch `pranav/a6a-ui-design` starts from `pranav/a5-agent` (not merged). The prototype is static: `docs/ui/prototype/index.html` with inline CSS and JS, `strings.js` (the string list, 178 keys) and `data.js` (sample data), loaded with `<script src>` so it opens from disk without a server. No web fonts, CDNs or libraries. Reason: the brief asks for a clickable prototype with no API, and the owner reviews it on any device.
- 2026-11-03: Stack recommendation for A6b: FastAPI + Jinja2 + HTMX (vendored `htmx.min.js`); Jinja2 becomes a direct dependency of `api`, the `ui` extra with streamlit goes. Proposed, not decided: the owner approves at the A6a STOP.
- 2026-11-03: Decision buttons appear only when a proposal row exists, because SPEC 3.12 approve and correct are `/proposals/{id}/...`; the agent runs on demand (`POST /reviews/{id}/agent`). "Correct" changes what was read (account, amounts, due date), not the vendor's invoice; net + VAT = gross is checked in cents before saving.
- 2026-11-03: Prototype sample data is checked against the package: VAT ids pass `ustg14.is_valid_german_vat_id`, IBANs have valid check digits, amounts add up, check messages are the engine's real strings, and LOW_EXTRACTION_CONFIDENCE is set exactly when one of `engine.REQUIRED_EXTRACTED_FIELDS` is below 0.9. Found on the way: the A5 eval cases use VAT id `DE100000001`, which fails the check digit; harmless there because each case fixes the failed checks the agent sees.
- 2026-12-05: Owner: the 254 extraction replies stay local (git-ignored) until A9, and no paid LLM key is used for now. Reason: committing the replies alone does not make `reports/metrics.json` reproducible in a fresh clone, and no CI reads them before A9; one agent run stays one sample.

- 2026-12-05: Owner: the git history is cleaned after the A9 work and before the repository is
  made public, in one planned rewrite of `main` (this replaces "`main` is never rewritten").
  To fix: older commits authored by a tool, their trailer lines, and commits under a personal or
  work address instead of the no-reply one. The A9 release gate cannot pass before it. Until
  then local `pre-commit`, `commit-msg` and `pre-push` hooks keep new commits clean.

- 2026-12-15: SPEC 3.12, 5 and 7 brought in line with the 2026-12-04 stack decision: the UI is
  served by the FastAPI app (no `ui` service in Compose, Kubernetes or Azure), jinja2 joins the
  `api` extra and the `ui` extra with streamlit goes, both in A6b-2.
- 2026-12-15: Owner: the rest of the build runs as units, one chat each (Units table above). Each
  unit runs the full quality gate on its diff, updates every affected file and ends with the
  paste prompt of the next unit. Reason: one long session per phase degrades the context; a
  fresh chat that starts from this file keeps the same rules and quality.
- 2026-12-15: Owner: phase E1 "Real-layout benchmark" added (SPEC 4.2). The public ZUGFeRD corpus
  PDFs with embedded CII are the gold for extraction from the visible page, text and scan path,
  and the XRechnung testsuite checks the rules against KoSIT. Reason: every number so far comes
  from synthetic invoices of three layouts; SPEC 4 already named the corpus as real-layout gold
  and it was never used. Checked 2026-12-15: 104 such PDFs parse, 14 distinct sellers (38 files
  are variants of one sample), the XML invoice number is on the visible page in 102 and the gross
  in 103.
- 2026-12-15: Owner: the public corpus files of SPEC 4.2 may go to the hosted model after a
  personal-data screen; the replies are committed so CI replays them. The rule "only synthetic
  data goes to a hosted LLM" now reads "synthetic data and screened public corpus files".
- 2026-12-15: Owner: the agent eval is recorded three times (the 2026-11-12 run plus two) and
  reported as a spread with the cases passed in all three. Reason: the model is not
  deterministic; an unpaced probe passed 21 of 32 where the recorded run passed 25.
- 2026-12-15: Owner: `deploy/k8s/` and the kind smoke test are dropped; CI gets a Compose smoke
  test instead. Reason: Compose and Azure Container Apps cover the local stack and the demo, and
  the owner shows Kubernetes in other projects.
- 2026-12-15: Owner: a first `README.md` is written at the end of A6b-2, not in A9. Reason: a
  visitor judges the repository by its README; numbers in it still come only from `reports/`.
- 2026-12-15: Owner: before the templates, a design artifact (a hosted interactive page, unit U) with motion
  and depth is reviewed and commented on by the owner; once approved it replaces the A6a
  prototype as design source. Its motion is rebuilt under the CSP (SPEC 3.14 item 3). The
  `impeccable` skill is not used.
- 2026-12-15: Owner: the UI gate of SPEC 3.12 runs with Playwright for Python and headless
  Chromium (dev extra, Chromium in the image), as integration tests; it also records the A9 demo
  GIF. Reason: the gate can be run again after every change, and the container had no browser.
- 2026-12-15: `docs/GUIDE.md` gets a section per phase at the end of each session (working rules
  and `/check`). Reason: only A6a had one, so R0a, A4 and A5 were missing; they are written now.
- 2026-12-15: A6b-1.1 review of the A5 diff that reached `main` unreviewed (`/code-review high`, `/security-review`; the security review found nothing). Fixed, each with a test that failed first: the agent guardrail also refuses `approve_booking` for `KOSIT_REJECTED` and `UNKNOWN_VENDOR` (SPEC 3.7 updated; no recorded reply approved either, so `reports/agent_eval.json` is unchanged); `einvoice agent-eval` replays `evals/recorded/gemini-3.5-flash-lite` by default, so a plain run reproduces the committed report instead of overwriting it with the hand-written 32 of 32; `--record` refuses a folder that already holds fixtures and creates a new one. Left as they are: a `request_correction` with an email for the document-only reasons (the approver reads it before anything is sent) and `pull_policy: never` for `mlflow` (`make up` builds the image first; cannot be checked without docker).
- 2026-12-15: Unit U: the design artifact is a Design canvas (the account's artifact type for UI mock-ups) with four interactive artboards. Look: deep green band (#00463c) as the ground, a white sheet raised over it, lime #e6f5c8 for evidence and booked states, coral for review and errors, a dark switch per artboard; type Inter and Inter Tight, which A6b-2 serves as woff2 from the app's static folder (OFL), since the app loads no outside files. All colours, components and motion sit in one stylesheet of classes, so A6b-2 can serve it under the CSP that forbids `style` attributes; the evidence marker moves its box in percent of the page, the shape the word boxes of brief answer 3 will have. Added beyond the A6a prototype, because SPEC 3.14 needs them in the UI: login, the signed-in user with sign-out, a clerk without the approver role, session expired, upload refused, assistant timeout and an error with a request id. WCAG contrast computed for 22 colour pairs in light and dark; the coral border failed 3:1 (2.74) and got a darker line colour.
- 2026-12-15: A6b-1.1 closed `[open: A5]` (`evaluate.run_gold`). Run in the dev container over the local `data/synth` (seed 1) with `replay` from `data/synth/replay` and tesseract 5 with `deu`: validation 297 processed (pdf 85, scan 19), test 484 (pdf 115, scan 35), 0 skipped in both, the same counts as the committed `reports/metrics.json`. No integration test was added: the counting rule is covered by `test_pdfs_and_scans_without_replay_are_skipped_and_counted` and the record-then-replay test, and a test over the git-ignored replies would fail on every fresh clone; that gap is the `[open: A9]` replies line. A3 and A5 `live` are ticked: no line tagged A3 or A5 is open.
- 2026-12-15: Owner: the rule against tool names covers commit messages, pull request texts, authors and committers, code and comments; Markdown docs may name and link the hosted design artifact. The local `pre-push` hook now skips `*.md` in its tree check (it had refused the unit U commit for the artifact link). Working rules updated.
- 2026-12-15: `pyproject.toml` pins `mlflow~=3.18.1` instead of `~=3.17.2` (CVE-2026-53995, fixed in 3.18.0); the compatible-release pin stays so a lock run cannot jump a minor version unseen. The 3.17 Host-header note in `deploy/compose.yaml` is rechecked after the owner's `make lock` and `make up`.
- 2026-12-15: Owner, on the first design: a phone version of every screen, better colours, clearer instructions on each screen and a landing page that says what the system is, designed so that A6b-2 can build exactly this. Done in unit U: the landing page is the login page at `/` (no extra public route, SPEC 3.14 item 1); phone below 720 px with the same HTML; palette petrol #0b5c73 with cool neutrals and three status colours that also differ in icon and word; a yellow highlighter marks evidence; every screen states its next step, the review case shows three numbered steps and each decision says what it does. The owner asked for the `impeccable` skill; it is not installed in this environment (and was left out on 2026-12-15), so the agent-skills `frontend-ui-engineering`, `frontend-design-direction`, `design-system` and `accessibility` were used. SPEC 3.12 updated.
- 2026-12-15: Owner, on the second design: more professional, without the 20 patterns of a generated look (arrows on buttons, middots, eyebrows, cards everywhere, numbered sections, three feature cards, coloured left borders, motion on load or scroll, made-up numbers, among others), phone first with nothing pinned over content, a page anyone can use and a section for recruiters about the project. Done in unit U: one idea, a paper invoice and a highlighter; yellow #ffdf3d is the only accent and marks only what needs a person's eyes; ink on white, graphite at night; system fonts instead of Inter, because the app may load only its own files (the canvas showed web fonts the app would never load); ruled tables and dividers instead of cards; the landing page shows the sample invoice in CSS perspective (the "3D" the owner asked for, made from the product instead of a decorative background); the project section quotes three numbers from `reports/` with their caveat, and A6b-2 reads them from the files when the page renders; review steps are named by verbs, not numbers; the "1 of 10 checks" of the first design was not backed by the rule modules and became a table of the real check groups; the sample read confidences are 0.99 or more, since the operating point in `reports/metrics.json` uses an extraction threshold of 0.99. `impeccable` was not installed: the owner's list is more specific than its general guidance, and CLAUDE.md had settled it out. SPEC 3.12 updated.
- 2026-12-15: Owner: the project README was written now, ahead of A6b-2.2, and merged to `main` through `pranav/readme` (PR #7). Provisional product name "Proofbook"; repository name unchanged. Numbers are those of `reports/` with their caveats. A6b-2.2 and A9.2 update it instead of writing a first draft.
- 2026-12-15: The design source is also committed to `docs/ui/design/` (`app.css` and the artboards). Reason: A6b-2 builds from fixed files, not from a hosted page that may still change; `app.css` becomes `static/app.css` almost unchanged. The artboards have no `style` attribute except the stand-in page text, which the app replaces with the page image, and the highlighter box, which the app's script sets through CSSOM. Upload progress is one indeterminate bar, because the pipeline runs inside one request and cannot report its steps.

## A5 live findings (L1, 2026-11-12, real e5 index, Gemini free tier)
- Index: `einvoice db index` stored 55 chunks (§ 14 UStG Absätze, AP policy, BR-DE) in pgvector; the
  real gesetze-im-internet.de XML has the structure `ustg_chunks` assumes, and every source id the
  cases cite exists (`agent-eval` in replay mode: 32 of 32).
- Agent, recorded from gemini-3.5-flash-lite (`evals/recorded/gemini-3.5-flash-lite/agent_eval.json`):
  25 of 32 passed, action accuracy 0.781 against 0.219 for "escalate everything", citation recall
  0.9, both guardrail cases passed. An unpaced probe the same day passed 21 of 32: the model is not
  deterministic, so one run is one sample.
- Failures: 3 answers were not valid JSON (a code fence, a broken escape `\u0¤gt`, a trailing `}`)
  and were escalated by the guardrail as `INVALID_PROPOSAL`; 3 approved an invoice whose reason was
  `LOW_EXTRACTION_CONFIDENCE`, `EVIDENCE_NOT_FOUND` or `NOT_VALIDATED` where the cases expect
  escalation (the model never sees the document); 1 asked the vendor to confirm a changed IBAN
  instead of escalating. The prompt was not changed to fit these cases (that would tune on the
  evaluation set); the owner decides.
- Owner review (2026-12-04): the same recorded run replayed through the new `UNVERIFIABLE_ACTION`
  guardrail (`reports/agent_eval.json`): still 25 of 32 passed, because the model's own answer did
  not change; action accuracy 0.906 (was 0.781), citation recall 0.9, guardrail escalations
  INVALID_PROPOSAL 3, UNVERIFIABLE_ACTION 4, INSUFFICIENT_EVIDENCE 2. The three wrong actions left
  are escalations of invalid JSON, the safe direction; no approval stands where a case expects
  escalation. The guardrail was written after these cases, so 0.906 is not a held-out figure.
- Defect found and fixed: `evals.run` started a new event loop per case, and langchain-openai keeps
  its async connection pool on the first loop, so a live run failed from the second case on.
- Extraction recording finished (2026-11-16): 254 of 254 validation and test PDFs and scans have a
  reply from gemini-3.5-flash-lite. `einvoice eval` in replay mode writes the same `metrics.json`
  as the recording run. PDFs and scans now count: 297 validation and 484 test invoices, nothing
  skipped. At the validation operating point (extraction 0.99, GL 0.90) the test split books 75 of
  484 (coverage 0.155), 0 wrong, rule-of-three bound 0.04. Test coverage fell from 0.198 (structured
  files only) because PDFs and scans need the quote check and extraction confidence to pass.
- Field-level extraction check (throwaway script outside the repo, replies against `gold.jsonl`,
  254 replies): number, issue date, due date and PO number matched on all 254; vendor VAT id 251,
  net 254, VAT 251, gross 249. Of the 11 misses booking depends on, 7 are invoices that carry a
  seeded problem (three have no VAT id, four state a wrong sum, and the model read what is
  printed). One is `inv_00187` (an OCR digit, 36.64 for 35.27, known). Three came back with an
  empty VAT total: `inv_01559` (a clean invoice, so a missed booking), `inv_01890` (seeded
  duplicate) and `inv_01537` (seeded unknown vendor). None of the 11 is booked at the operating
  point (0 wrong); I did not trace which rule stops each one.
  Limit: the invoices are synthetic and come from three reportlab layouts, so the accuracy is an
  upper bound for real documents.
- Not done: coverage split by format (structured, PDF, scan) at the operating point; the report
  has one number for all formats.

## A4 live findings (L1, 2026-11-12, seed 1, real e5, Compose MLflow, live KoSIT)
The first run used isotonic calibration as specified; its reports were replaced by the run with
raw scores after the owner's decision. The committed `reports/` are from that second run.
- Leakage checks: no seller is in two splits (`split_lines` raises otherwise; 53 / 17 / 19
  sellers incl. one-off unknown vendors); thresholds are chosen on validation, reported on test.
- Rules: at GL threshold 0 the test split books exactly its 284 clean structured invoices and
  no must-review one, so all 86 wrong bookings there are GL accounts. Rules are not the limit.
- Pipeline with isotonic as specified: operating point extraction 0.99 / GL 0.96; on test 14 of
  334 processed invoices booked (coverage 0.042), 0 wrong, rule-of-three bound 0.214. From GL
  0.60 to 0.85 the same 4 wrong bookings stay above the threshold (isotonic plateaus).
- Line-level comparison, train-only calibration (validation / test; throwaway script, not in
  the repo), coverage at 98 % precision and ECE:
  TF-IDF raw 0.430 / 0.376, ECE 0.072 / 0.134; isotonic as specified 0.047 / 0.065, ECE 0.173 /
  0.207; top-label isotonic on seller-grouped out-of-fold scores 0.303 / 0.238, ECE 0.041 /
  0.097 (4 distinct scores). e5 raw 0.467 / 0.334, ECE 0.307 / 0.380; isotonic 0.108 / 0.172;
  top-label 0.0 / 0.0 (11 distinct scores).
- Champion on validation macro-F1: TF-IDF (isotonic run 0.808 vs e5 0.755; raw run 0.782 vs
  0.772).
- Pipeline with raw scores (committed `reports/metrics.json`): operating point extraction 0.99 /
  GL 0.90 (validation: 63 booked, coverage 0.326, 0 wrong); on test 66 of 334 processed
  invoices booked (coverage 0.198), 0 wrong, rule-of-three bound 0.045. Test is below
  validation, the direction expected from unseen sellers. Only structured invoices count so far:
  104 validation and 150 test PDFs and scans are skipped until A5 records extraction replies.
- Worst errors (no wrong booking at the operating point, so the most confident wrong test
  lines of the champion): 0.86 hotel night 4650 for 4660, 0.82 caretaker hour 4800 for 4260,
  0.82 tax advice hour 4955 for 4950, then 0.67 and below. These are neighbouring accounts that
  the generator maps per vendor (`alt_account`), not a pipeline defect.

## A4 findings, superseded by the live findings above (S2, run without services on seed 1, 2000 invoices, hashing stub instead of e5, KoSIT skipped)
Numbers are not quoted here because they come from a stubbed run outside `reports/`; rerun
`einvoice train` and `einvoice eval` live to get them.
- Isotonic calibration as prescribed (`CalibratedClassifierCV`, seller-grouped `GroupKFold(5)`) did not beat the raw TF-IDF model on validation ECE, and it cut coverage at 98 % precision to a small fraction of the raw model's on both validation and test. `ensemble=False` and sigmoid did not change that. Cause: train folds (unseen sellers) are harder than the six validation sellers, so calibrated scores come out underconfident there, and isotonic steps put many lines on one plateau. Not turned into a passing test because it does not hold; `gl_coder.json` records `ece` and `ece_uncalibrated` side by side. Owner decision for the live run: keep as specified, or try top-label isotonic on out-of-fold scores.
- Pipeline on structured invoices (fixtures mode): the rules sent every must-review invoice to review and blocked no clean invoice; every wrong booking at low thresholds was the GL account of an unseen seller. Test coverage at zero wrong bookings was low, with a wide rule-of-three bound. The headline number therefore depends on the GL model, not on the rules.
- Part of the validation and test lines are ambiguous by item: the same item is booked to a different account by different vendors (the generator's `alt_account`), which caps accuracy for unseen sellers.

## UNVERIFIED
Things written without being able to run them. Tag `[open: <phase>]` names the phase that
closes the line. Closing means running the real check, adding an integration test if none
covers it, and deleting the line.

- [open: L1 owner] "Reopen in Container" in VS Code was not clicked; R0a checked `.devcontainer/devcontainer.json` with the devcontainer CLI (`up`, `exec`), which reads the same file.
- [open: owner] `rules/ustg14.py::check_mandatory_fields`: applies the §33 UStDV small-invoice relief to every invoice with a gross total up to 250 EUR. §33 says that relief does not apply to invoices for services under §§ 3c, 6a and 13b UStG, and the rule does not look at that. Left unchanged on the owner's decision; the README Limitations names the gap. Decide whether the rule should check it.
- [open: A9] `synth/generate.py`: the ZUGFeRD PDFs (reportlab plus `drafthorse.pdf.attach_xml`) are not valid PDF/A-3. Checked 2026-11-03 with Mustang-CLI 2.26.0 (the jar's sha256 equals GitHub's digest for core-2.26.0), run in a container without network: the control `tests/fixtures/corpus/MustangGnuaccountingBeispielRE-20201121_508.pdf` is PDF/A-3u compliant; `data/synth/invoices/inv_00011.pdf` and `inv_00012.pdf` (seed 1) fail PDF/A-3b on the same two rules, ISO 19005-3 §6.2.11.4.1 (Helvetica and Helvetica-Bold are not embedded) and §6.2.4.3 (DeviceGray without an output intent). The XML of inv_00012 is valid; the XML of inv_00011 fails only on its injected `vat_sum_off`. Mustang exits 0 for inv_00012 although its PDF is invalid, so a check must read the report, not the exit code. The owner accepted this as a limitation on 2026-11-03 and the README Limitations names it; generate.py is unchanged. A9 closes the line by making the generator write PDF/A-3 (embedded fonts, an output intent) or by keeping the README sentence.
- [open: A9] `extraction/prompts/extract_de.txt`: all 254 validation and test PDFs and scans recorded from gemini-3.5-flash-lite (2026-11-16); field accuracy is in "A5 live findings". The replies sit in the git-ignored `data/synth/replay/`, so a fresh clone cannot reproduce the committed `reports/metrics.json` and CI skips PDFs and scans, while they stay local (owner, 2026-12-05). Committing them alone does not make `metrics.json` reproducible in a fresh clone: that also needs the generated `data/synth`, the MLflow champion and the live validator.
- [open: A6b] `llm.py`: the `ollama` and `anthropic` branches never reached a provider. The `openai` branch is live-checked with Gemini (tool calls with thought signatures, JSON answers).
- [open: A6b] `db/db.py::fetch_invoice`, `fetch_purchase_order`, `fetch_vendor_history` and the MCP tools on top: never ran against Postgres; the stdio test only lists the tools. Full use needs stored invoices (A6b).
- [open: A6b-1] `pip-audit` 2.10.1 on `requirements.lock` (rerun 2026-12-15, throwaway venv, `--disable-pip --no-deps`): mlflow 3.17.2 CVE-2026-53995 (fixed 3.18.0; the pin is raised to `~=3.18.1`), setuptools 78.1.0 five advisories (fixed 84.1.0; build-time paths, pulled in by torch), filelock 4.2.4 thirty advisories (fixed 4.3.0; lock-file races and Windows cases, no code here uses it), orjson 3.13.0 four advisories with no fixed release yet (heap overflow in `dumps`, key-hash collision in `loads`; only `langsmith` tracing, which is off, and the unused `langgraph_sdk` import it). torch (CPU wheel) is not on PyPI and was not audited. Closes when the owner has run `make lock` and `make up`, the tests pass on mlflow 3.18 and a rerun shows only orjson and torch; orjson then moves to an A9 line.
- [open: A6b] `docs/ui/brief.md` open point 3: marking evidence on a real page image assumes the quote can be located with pdfplumber word positions (PDF) and tesseract word boxes (scan). Not tried; the prototype draws on an HTML page.
- [open: A6b-2] `docs/ui/design/`: the upload offers the phone camera and says a photo goes through the scan path; no phone photo of an invoice has been read by `extraction/ocr.py` yet (synthetic scans only). Close with a few photographed synthetic invoices in A6b-2, or drop the camera wording.

## Blockers
Anything that stopped progress twice in a row, with what was tried.

None.
