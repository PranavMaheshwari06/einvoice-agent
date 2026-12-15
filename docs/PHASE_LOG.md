# Phase log

One entry per finished step, newest last. Each entry says what happened in technical terms,
what was verified, and what is still open. Written by the session that did the work.

## A0 to A3 (2026-10-31, first build)

Scaffold, core models/parsers/KoSIT client/rules, the synthetic data generator with the AP
policy and SKR03 subset, and the extraction path (text, OCR, LLM extraction with a quote
check). Built and unit-tested on a machine without Docker, Postgres or an LLM, so twelve
things are listed as UNVERIFIED in `STATE.md`. The choices are in its decision log.

## S1, instruction files (2026-11-02)

Replaced the old editor prompt files by one conventions file (working principles, session
protocol) and three session commands. SPEC section 8 now splits every phase into `build` and `live`, adds
R0a/R0b and A6a, and has the release gate; section 3.13 adds `pipeline.py`. `STATE.md` has
the session table, branch names and the "Next session" block. `Settings` got the OpenAI and
Anthropic key fields and the SQLite MLflow default (tested in `test_config.py`). Checked
before the change: ruff clean, 162 passed, 2 skipped (OCR). Open: the R0b fixes.

## S1, R0b fixes (2026-11-02)

Added tests for `rules/legal.py` and for the `db migrate` and `db load` CLI handlers (the
database connection is replaced by a fake; the handlers' printed summaries and arguments are
checked). Audit finding 7 turned out not to be a defect: the engine emits the code
`LOW_EXTRACTION_CONFIDENCE` once and de-duplicates codes, so the reason list is complete. The
count-only replay test stays because the parametrized test already validates each fixture.
Result: ruff clean, 168 passed, 2 skipped (OCR). Live part of R0b (KoSIT, Postgres, tesseract)
needs the laptop and is listed under UNVERIFIED. Next: S2, A4 build.

## S2, A4 build (2026-11-02)

Built `ml/coding.py` (TF-IDF baseline, e5 embeddings with an injected encoder, isotonic
calibration on seller-grouped folds, ECE, coverage at 98 % precision, `suggest_account`),
`ml/train.py` (vendor-grouped split check, champion on validation macro-F1, MLflow runs,
`gl-coder@champion`, `reports/gl_coder.json`), `pipeline.py` (`process`), `evaluate.py`
(threshold sweep, operating point on validation, test report, rule of three, plot),
`convert.to_xrechnung` and the `train`, `eval` and `convert` commands. The rules engine got
`decide`, so the sweep reuses stored check results instead of copying the GL gate, and
extraction reasons now travel in `RuleContext`. A run on seed 1 (2000 invoices, hashing
stub instead of e5, KoSIT skipped, no services) worked end to end: the rules sent every must-review
invoice to review and every remaining wrong booking was a GL account. Two weak results are
recorded in STATE.md: isotonic calibration did not beat the raw model on validation ECE and
cut coverage at 98 % precision, and the test coverage at zero wrong bookings is low. Reports
from that run stayed out of the repo because they come from a stub. Result: ruff clean, 211
passed, 2 skipped (OCR). Next: S3, A5 build.

## L1, R0a (2026-11-02)

Built the dev environment: `.devcontainer/devcontainer.json`, `deploy/docker/Dockerfile`
(python 3.12 slim, tesseract with German data, packages from `requirements.lock`, uid 1000),
`deploy/docker/validator.Dockerfile` (Temurin 21 JRE, KoSIT validator 1.6.3, XRechnung
configuration 2026-08-31, daemon on 8081), `deploy/compose.yaml` (dev, postgres with pgvector,
validator; profile `core`, localhost ports), `requirements.lock` (172 lines, torch CPU wheel,
no CUDA packages) and the Makefile targets `up`, `down`, `test-integration`, `lock`; the README
quick start is rewritten. Verified live: the validator daemon answers a POST of 01.01a UBL
with 200 and a report; in the container `make check` gives 213 passed and none skipped (the two
OCR tests ran for the first time), `make test-integration` gives 1 passed, Postgres answers
and offers pgvector 0.8.7; the devcontainer CLI brings the stack up and runs the same tests;
a fresh clone of the pushed branch repeated all of it. One bug found on the way: a downloaded
`ADD` file is unreadable for the non-root validator user, fixed with `--chmod=644`. Not
checked: the "Reopen in Container" button itself. Next: R0b live, or S3 (A5 build).

## S3, A5 build (2026-11-02)

Built `llm.py` (`chat_model` with replay, ollama, openai and anthropic branches; `ReplayChatModel`
answers with recorded messages and tool calls), `agent/rag.py` (chunks of § 14 UStG per Absatz,
the AP policy per heading and the 39 BR-DE rules from the XRechnung UBL schematron; pgvector store
and search with a similarity cut-off and at most 8 chunks), `agent/mcp_server.py` (FastMCP with
the four read-only tools; reads in `db.py`), `agent/graph.py` (LangGraph agent and tool node,
`finalize` with the guardrails `INVALID_PROPOSAL`, `INSUFFICIENT_EVIDENCE`,
`UNSUPPORTED_EXPLANATION`, a cap of 6 tool rounds) and `agent/evals.py` with 32 cases in
`evals/agent_cases.yaml` and one hand-written replay fixture each. New commands: `db index`,
`agent-eval [--record]` and `eval --record`; `run_gold` now takes `complete_for`. Verified here:
the MCP server lists exactly the four read-only tools in process and over stdio (a real
subprocess), every guardrail escalates with its code, every kept citation in the 32 replayed
cases came from a tool call of the same run, and the e5 retrieval prefixes match the authors'
code. Not verified: no provider, Postgres, e5 model or UStG XML was reachable from the build machine, so
the replay results only show that the pipeline works; six lines were left in the UNVERIFIED list.
The simplify pass and the code review led to the k cap, `models.NotFound` instead of `LookupError` (a
`KeyError` in a tool no longer looks like a lookup miss), the round cap and citation recall over
citing cases only. Result: ruff clean, 334 passed, 2 skipped (OCR). Next: S4, A6a UI design;
A5 live on the laptop.

## S4, A6a UI design (2026-11-03)

Wrote `docs/ui/brief.md` (user, principles, screens mapped to SPEC 3.12, four user flows with a
diagram, stack recommendation, six open points) and a clickable prototype in
`docs/ui/prototype/`: inbox with upload, invoice view with the XML tree or the page next to the
fields (click a field to mark its evidence), checks tab, and the review queue with the
assistant's proposal, citations, vendor email draft and Approve / Correct / Reject. The string
list (`strings.js`, 178 keys, German and English, every reason code) and the sample data
(`data.js`, 13 invoices plus one for the upload) are separate files. Checked here: every flow
driven in headless Chromium in both languages, light and dark, at 1360, 768 and 390 px wide (no
console errors, no horizontal scroll); every string has both languages and the same
placeholders; the sample data satisfies the engine's invariants (amounts, VAT check digits,
real check messages, the extraction and GL gates). Two gaps in SPEC 3.12 came up: no list
endpoint for the inbox and no reject endpoint; also a page-image endpoint is needed. Not built:
any package code. `/simplify` removed an unused CSS rule (its review agents' reports were lost to
a container restart, so the pass was repeated by hand); `/code-review` found nothing. Result:
ruff clean, 334 passed, 2 skipped. Next: the owner's review (STOP), then S5, A6b build.

## L1, R0b live (2026-11-03)

Closed the R0b lines in the dev container against the live Postgres, KoSIT validator and
tesseract. Verified live: the daemon answers 406 for a UBL without BuyerReference, and its real
report replaces the hand-written fixture; a public XRechnung PDF (`XRECHNUNG_Einfach.pdf`)
carries the `xrechnung.xml` attachment that `parse_zugferd` reads; `db migrate` and `db load`
run twice without change, and the unique and check constraints reject a duplicate invoice and
an unknown decision; the validator accepts every structured file of the generated sample (200
invoices) except those with a problem it can see (`vat_sum_off`, `missing_vat_id`); OCR reads
number and seller on all 13 scans of that sample, but not every amount (a digit was misread on
inv_00187 of seed 1). Found and fixed: the UBL writer put `currencyID` on every element of a
multi-step path, and the CII writer lacked BT-23. Three SKR03 numbers were wrong against DATEV's
Standardkontenrahmen SKR 03 (Art.-Nr. 11174, valid 2026): 0650, 0670 and 4610 became 0420, 0480
and 4600. `data/synth` was regenerated; the gold is identical after the rename and the training
report is byte-identical (hashing stub, so an invariance check and not a measurement). The owner
confirmed the §33 UStDV limit of 250 EUR; the 250.00 and 250.01 boundary is pinned, and the
exclusion for §§ 3c, 6a and 13b UStG is not implemented and sits in the README Limitations. The
generated ZUGFeRD PDFs fail PDF/A-3 (Mustang 2.26.0 with veraPDF, run in a container without
network; the control passes); the owner accepted this as a limitation, the README Limitations
names it, `generate.py` is unchanged and the open line moved to A9. `main` (A5) was merged
into the branch. The simplify pass made `render.py` take its KoSIT constants from `convert.py` and
let two tests reuse `read_structured` and `db.connect`. The code review raised nine points; one
(this entry) was applied, the others were owner decisions or theoretical. Result: ruff clean,
344 passed, 6 integration passed. Next: A4 live on `pranav/a4-live`, started from `main`.

## L1, A4 live (2026-11-12)

Added the `mlflow` service (Compose profile `ml`, same image as dev, SQLite and artifacts on a
volume, localhost port, `--allowed-hosts` because MLflow 3.17 rejects unknown Host headers).
`einvoice train` ran with the real e5 model and registered `gl-coder@champion` on it;
`einvoice eval` loaded the champion from it and validated every structured invoice with the
live KoSIT daemon; `einvoice convert` output is accepted by KoSIT, now pinned by an integration
test. Leakage checks before writing numbers: no seller in two splits, thresholds chosen on
validation only, worst errors read. With isotonic calibration as specified the pipeline booked
4 % of the test invoices; a line-level comparison showed that isotonic cut TF-IDF coverage at
98 % precision from 0.43 to 0.05 and that top-label isotonic on out-of-fold scores had the best
ECE but only four score levels. The owner chose raw scores without calibration; `calibrate()`
is removed and SPEC 3.6 changed. Result in `reports/metrics.json`: on test 66 of 334 structured
invoices booked automatically, 0 wrong, 95 % upper bound on risk 0.045; the rules sent every
must-review invoice to review, so the limit is the GL account of unseen sellers. PDFs and scans
are not counted until A5 records extraction replies. The isotonic comparison numbers come from
a throwaway script and are not in `reports/`. Registry: `gl-coder` v2 (raw scores) holds the
`champion` alias; v1 (isotonic) stays as history. The simplify pass removed `E5Encoder.__deepcopy__`,
which only let the calibration folds share one encoder, and the stale fold wording in the design
note; its test keeps the one-encode-per-text assertion without the fold simulation.
The code review found no correctness defect in the diff. Result: ruff clean, 344 passed, 7
integration passed. Next: the docs-only SPEC hardening PR, then A5 live.

## L1, A5 live, part 1 (2026-11-12)

Indexed the rule texts with the real e5 model (55 chunks in pgvector) and set `MIN_SIMILARITY`
to 0.82 from 8 invoice questions and 6 unrelated ones; a new integration test pins the cosine
ranking in pgvector. The provider probe found that every Gemini 3 model refuses tool results
unless the call's thought signature comes back, which langchain-openai drops; `llm.py` now keeps
it, with a unit test on a raw Gemini response. Requests time out after 120 s and
`LLM_REQUESTS_PER_MINUTE` paces them for the free tier. The probe also found that a live
agent eval failed from its second case on, because each case ran in a new event loop; fixed with
a test that failed before. Of the free models only gemini-3.5-flash-lite has a usable quota
(15 per minute, 500 per day); gemini-3.5-flash allows 20 per day. Recorded agent run: 25 of 32
cases passed against 7 for "escalate everything"; 3 answers were not valid JSON and escalated, 3
approved invoices the cases expect to escalate, 1 asked the vendor instead of escalating. The
recordings are kept in `evals/recorded/` until the owner decides how they relate to the
hand-written replay tests. The extraction recording stopped twice: once on a DNS failure inside
Docker while the host was out of memory, once at the daily quota after 197 of 254 invoices;
`recording` now reuses saved replies so the rerun resumes. Result: ruff clean, unit tests pass,
integration tests for rag and db pass. Next: finish `einvoice eval --record`, then the owner's
review (STOP).

## L1, A5 live, part 2 (2026-11-16)

Finished `einvoice eval --record` from the 197 saved replies: 254 of 254 validation and test PDFs
and scans now have a reply from gemini-3.5-flash-lite. `einvoice eval` in replay mode gives the
same `reports/metrics.json` as the recording run. With PDFs and scans counted the test split has
484 invoices; at the validation operating point (extraction 0.99, GL 0.90) 75 are booked, 0
wrong, rule-of-three bound 0.04. Coverage on test fell from 0.198 to 0.155 because extracted
documents also have to pass the quote check and the extraction confidence. A field-by-field
comparison of the replies with the gold file (throwaway script) found number, dates and PO
number right on all 254, and 11 misses in vendor id, VAT or gross, of which 7 are seeded
problems the document itself shows, one is a known OCR digit and three are empty VAT totals.
None of them is booked at the operating point. The agent recording and the extraction replies
are the same model, so both share its limits; the invoices are synthetic, so the accuracy is an
upper bound. Result: ruff clean, 349 passed. Next: the owner's A5 review (STOP).

## SPEC hardening (2026-11-16)

Docs only. SPEC 3.14 "Security" lists eleven items with the phase that builds each and the test
that fails when it breaks: login and roles (scrypt from the standard library, server-side
sessions), audit trail, CSRF and headers, uploads in Postgres, database roles, prompt injection,
LLM data flow, secrets, Azure encryption and backups, retention, and dependency checks. The
retention periods were read from § 147 AO and § 14b UStG on gesetze-im-internet.de, not taken
from memory: 8 years for received invoices and Buchungsbelege, 10 for Bücher, counted from the
end of the calendar year. Two checks on the current code: the XML parser already resolves no
external entities and opens no network access (an external-entity test since A1; billion-laughs and
DTD-subset tests come in A6b-1), and ruff's `S` rules find no defect (one
false positive on `ZipFile.extractall`, confirmed with a zip that contains `../`). A6b is split
into A6b-1 (API and security base) and A6b-2 (UI), and SPEC 3.12 gets a UI quality gate. Not
verified: the Azure settings of item 9 and the provider's data-retention terms of item 7, which
are read in A8 and A6b-1. A review of the draft by a reader with a fresh context found 19 points against
the code; the main ones are applied (who may correct, a separate table for the originals, a read-only
role for the agent, roles in throwaway test schemas, the scrypt memory limit) and listed in the STATE.md
decision log. Result: docs only, ruff clean. Next: the owner's A5 review, then A6b-1.

## L1, A5 owner review and A6a answers (2026-12-04)

The owner reviewed A5 and A6a. A product-owner reading of the recorded agent run found two
patterns the citation guardrail lets through: approvals of invoices whose reason only the
document or the validator can clear (the explanations claim a check the model never made), and
a vendor email asking the invoice's sender to confirm a changed IBAN, which is the usual
invoice-fraud path. A new guardrail (`UNVERIFIABLE_ACTION`, SPEC 3.7) escalates those, keeps the
model's citations and drops the email; five tests failed before it. Replaying the recorded run:
25 of 32 passed as before, action accuracy 0.781 to 0.906, and the report states which
escalations the guardrail made. The rule was written after seeing the cases, so that number is
not held-out. `agent-eval --replay-dir` reads either the hand-written fixtures or a recording,
and a test pins the committed report to the replay of the recording. A6a: FastAPI + Jinja2 +
HTMX with motion from CSS and the View Transitions API; the answers are in the brief. The dev
image gets `gh` and a volume for its login. `pip-audit` found an mlflow and a setuptools
advisory, neither reachable in this setup; both are raised in A6b-1. The two S4 commits were
rewritten to the owner's identity on request. Open: whether to commit the extraction replies.
Result: ruff clean, 357 passed, 8 integration passed.

## Audit before A6b-1 (2026-12-15)

Docs only, no code changed. An audit of the repository before A6b-1: ruff clean, 357 unit and 8
integration tests pass, the three git hooks are present, no test is skipped. A manual read of the
A5 guardrail and dev-stack diff that reached `main` without the end-of-phase reviews found no
defect; the two review skills still run at the start of A6b-1. A billion-laughs sample was refused
by `parse_xml` and an external entity stayed unresolved (checked by hand, tests come in A6b-1).
Five points for A6b-1 are listed in `STATE.md` ("Audit 2026-12-15"): the MCP subprocess gets the
whole environment, PDF text is extracted before any page cap, two LLM branches have no timeout,
error messages quote invoice text, and the champion is a pickle loaded from an MLflow server
without a login. The learning guide had no section for R0a, A4 and A5; they are written, and the
working rules now ask for one per phase. SPEC 3.12, 5 and 7 now match the decided stack (the UI
is served by the API app). Five proposals wait for the owner, also in `STATE.md`. Result: docs
only, ruff clean.

## Unit 0, plan of the remaining work (2026-12-15)

Docs only. The owner accepted the four proposals of the audit and chose how the rest is built:
one unit per chat, each running the full quality gate, updating every file it made stale and
ending with the prompt for the next chat (Units table in `STATE.md`). New phase E1 (SPEC 4.2):
the public ZUGFeRD corpus PDFs, whose embedded XML is the gold, test extraction from the visible
page on real layouts, and the XRechnung testsuite tests the rules against KoSIT. A read-only
check found 104 usable PDFs from 14 sellers; the XML invoice number is on the visible page in 102
and the gross in 103, so the gold matches what a reader sees. These public files may go to the
hosted model after a personal-data screen. The agent eval gets two more recordings, Kubernetes
and the kind test are dropped, a first README comes after the UI, the UI design is reviewed as an
artifact before the templates (unit U), and the browser gate uses Playwright. SPEC 2, 3.12,
3.14, 4.2, 5, 7 and 8, the working rules and the commands were updated to match. Result: docs
only, ruff clean. Next: `/build A6b-1.1`, and unit U in its own chat.

## Unit U, UI design artifact (2026-12-15)

Design only, no code. The A6a prototype became a Design canvas on claude.ai with four
interactive artboards: inbox (filter, language toggle, upload with the four steps), invoice
view (page beside the fields, a marker that moves to each field's quote, the Checks tab),
review queue (assistant loading, citations, email draft, Approve with the IBAN gate, Correct
with the sum check in cents, Reject) and login with the empty, error, loading, role and session
states that SPEC 3.14 adds. The look is a green band with a raised white sheet, lime for
evidence, coral for review; motion uses transform and opacity and stops under reduced motion.
The styling is one stylesheet of classes, as the CSP of A6b-2 needs. WCAG contrast was computed
for 22 colour pairs: one, the coral border, failed 3:1 and was darkened. Not checked: the
artboards were read, not rendered in a browser here (the A6b-2 gate renders the real pages).
Result: published privately; waiting for the owner's comments and approval (STOP).

## A6b-1.1a, reviews, the run_gold line and the dependency audit (2026-12-15)

The A5 diff that reached `main` without the end-of-phase reviews (`adfb85f..6d96d5e`) got
`/code-review high` and `/security-review`. The security review found nothing. Four review
findings held and were fixed, each with a test that failed first: the agent guardrail now also
refuses `approve_booking` for `KOSIT_REJECTED` and `UNKNOWN_VENDOR` (SPEC 3.7 updated);
`einvoice agent-eval` replays the recorded run by default, so a plain run reproduces
`reports/agent_eval.json` instead of overwriting it with the hand-written 32 of 32; `--record`
refuses a folder that already holds fixtures and creates a new one. The committed report is
unchanged, since no recorded reply approved either case. The `[open: A5]` line on
`evaluate.run_gold` closed: a run over the local seed-1 data processed all 254 validation and test
PDFs and scans with their replies and tesseract, none skipped; A3 and A5 `live` are ticked.
`pip-audit` was rerun: mlflow (pin raised to 3.18), setuptools and filelock have fixes that the
owner's `make lock` brings in; orjson has none yet and is reached only by unused tracing code. The
owner narrowed the tool-name rule to commit messages, authors and code, so Markdown docs may link
the design artifact; the local pre-push hook skips `*.md`. The unit was split here; A6b-1.1b
builds the migrations, roles and persistence. Result: ruff clean, 362 unit and 8 integration
tests pass.

## Unit U, redesign after the owner's review (2026-12-15)

Design only, no code. The owner asked for a phone version, better colours, clearer
instructions and a landing page, buildable exactly as drawn. The canvas now has five screens,
each at 1280 and 390 px: a landing page that is also the login page, inbox, invoice, review
queue and states. The phone artboards import the desktop screens, so phone and desktop are the
same HTML rearranged by one stylesheet; that stylesheet and the artboards are committed in
`docs/ui/design/` for A6b-2. New palette (petrol, cool neutrals, three status colours with
icons, a yellow highlighter for evidence); each screen states its next step, the review case
has three numbered steps, and each decision says what it does. WCAG contrast computed for 36
pairs, all pass; the highlighter keeps its light colours in dark mode because the page stays
white. A fit pass by reading the source fixed four layout faults (tablet top bar, phone banner,
decision bar margin, badge position). The `impeccable` skill the owner named is not installed;
the agent-skills front-end skills were used. Not checked: the artboards were not rendered in a
browser here; OCR on phone photos is an UNVERIFIED line for A6b-2. Result: published privately,
waiting for the owner's approval (STOP).

## Unit U, second redesign (2026-12-15)

Design only, no code. The owner asked for a more professional look without the 20 patterns of
a generated design, phone first, a page anyone can use and a section for recruiters. The
design now has one idea, a paper invoice and a highlighter: yellow is the only accent and marks
what needs a person's eyes; ink on white, graphite at night; system fonts, ruled tables instead
of cards. The landing page shows the sample invoice in CSS perspective with the check result in
front, then how an invoice is handled, how to start, who may do what, the limits and a project
section with three numbers from `reports/` (75 of 484 test invoices booked without a person,
none wrong; GL macro-F1 0.82; 25 of 32 agent cases), each with its source file and the replay
caveat. On the phone nothing is pinned; tapping a field opens a window onto the page under it.
Checked by reading the source and a scan for the 20 patterns (none left); contrast computed for
every pair that occurs in light, dark and the project band, all pass after selected rows got an
ink rule. Not checked: rendering in a browser (A6b-2 gate). Result: published privately
(version `1797340086-a6ef`), waiting for the owner's approval (STOP).
