# Guide to the project

For the owner, to learn and explain the project. Extended in every phase. Design decisions are
in `docs/SPEC.md`, per-component notes in `docs/notes/`, history in `docs/PHASE_LOG.md`. Where the
build stands and what the next session does: the "Next session" block of `STATE.md`.

## What the project does

An accounts-payable team receives invoices as XML, PDFs with embedded XML, plain PDFs and
scans. The pipeline reads each one into the same `Invoice` model, checks it against the rules
a booking clerk would apply, and either proposes a booking automatically or sends it to a
person with the reasons. Models read and explain; rules decide.

## Terms

- **XRechnung**: the German e-invoice standard (XML, EN 16931). Syntaxes: UBL and CII.
- **ZUGFeRD / Factur-X**: a PDF with the invoice XML embedded.
- **EN 16931**: the European semantic model. Fields are numbered business terms (BT-1 is the
  invoice number, BT-109 the net total).
- **KoSIT validator**: the official checker for XRechnung; it returns rule ids such as
  BR-DE-15.
- **§14 UStG**: the German VAT law section that lists what an invoice must contain.
- **§33 UStDV**: lowers those requirements for invoices up to 250 EUR.
- **SKR03**: a standard chart of accounts; the GL (general ledger) coder predicts one.
- **2-way / 3-way match**: invoice against purchase order / against purchase order and goods
  receipt.
- **Risk-coverage curve**: share of invoices booked automatically (coverage) against the share
  of wrong automatic bookings (risk), as the thresholds change. The headline result.

## Reading order for the code

1. `models.py`: the data everything else passes around.
2. `parsing/`: XML and ZUGFeRD to `Invoice`, with evidence.
3. `rules/`: the checks and `engine.py`, which builds the decision.
4. `extraction/`: PDF text, OCR, LLM extraction and the quote check.
5. `synth/`: how test invoices and gold labels are made.
6. `ml/`: the GL-account model (`coding.py`) and its training run (`train.py`).
7. `pipeline.py`: one invoice from bytes to decision; `evaluate.py` runs it over the gold set.
8. `llm.py` and `agent/`: the chat model, the MCP tools, the rule search and the guardrails.
9. Later phases add `api/`, the UI templates, `ml/drift.py` and `deploy/` beyond Compose.

## How to run

See the quick start in `README.md`. `make check` runs lint and the unit tests. Integration
tests need the services from `deploy/compose.yaml` (added in phase R0a).

## How the build continues

The remaining work is split into units, listed in the Units table of `STATE.md`. One chat
builds one unit, runs every check on it, updates the docs it made stale, pushes, and prints the
prompt for the next chat, for example `/build A6b-1.2`. I open a new chat and paste it; the new
chat starts from `STATE.md`, so nothing depends on the old conversation.

What is still to come and why: the API with login and the security base (A6b-1); the UI, first
reviewed as a design artifact, then built and checked in a real browser, plus a first README
(A6b-2); a benchmark on public real-layout invoices, because every number so far comes from my
synthetic generator (E1); monitoring (A7); Docker, CI and an Azure demo (A8, A9).

## Sections added by later phases

Each phase appends a short section here: what was added, how to run it, what to look at.
The release checklist (`docs/RELEASE_CHECKLIST.md`) is linked here when A9 writes it.

### R0a and R0b: the dev environment

`make up` on the host starts three containers from `deploy/compose.yaml`: `dev` (Python,
tesseract, the pinned packages), `postgres` (with pgvector) and `validator` (the KoSIT daemon).
VS Code attaches to `dev`; every `make` target except `up`, `down` and `lock` runs inside it.
`requirements.lock` pins every package so a fresh clone gets the same versions. Look at
`docs/notes/dev-environment.md` for why there is one Python image and why the stack stays up when
the editor closes.

### A4: GL model and the risk-coverage evaluation

`einvoice train` trains two GL-account models on the training sellers (TF-IDF and e5 embeddings,
each with a logistic regression), logs both to MLflow and registers the better one on validation
as `gl-coder@champion`. `einvoice eval` runs the validation and test invoices through
`pipeline.process`, picks the extraction and GL thresholds on validation (highest coverage with
zero wrong bookings) and reports that point on test. Results: `reports/metrics.json`,
`reports/risk_coverage.png`, `reports/gl_coder.json`. Three things to be able to defend:

- Sellers are split, not invoices: no seller is in two splits, so the test measures unseen
  vendors (`ml/train.py::split_lines` raises otherwise).
- Thresholds are chosen on validation and only reported on test, so the test number is held out.
- The rule of three: with n bookings and no error, the true error rate is below 3/n with 95 %
  confidence. That bound is in the report next to the coverage.

The GL score is the model's raw top probability, not a calibrated one (owner decision at the A4
STOP, reasons in the `STATE.md` decision log); call it a model score.

### A5: the review agent

For an invoice in review, `agent/graph.py` lets a chat model call four read-only tools
(`agent/mcp_server.py`: invoice, purchase order, vendor history, rule search over pgvector) and
then checks its answer in `finalize`. Guardrails turn the answer into an escalation when it is not
valid JSON, cites a rule text that no tool returned, found no rule text, or approves something it
could not check (`UNVERIFIABLE_ACTION`, for example a changed IBAN). The agent has no tool that
books; a person decides. `einvoice agent-eval` runs the 32 cases of `evals/agent_cases.yaml` and
writes `reports/agent_eval.json` with "escalate everything" as baseline. Without options it
replays the recorded run in `evals/recorded/gemini-3.5-flash-lite/`, so it reproduces the
committed report; `--record --replay-dir evals/recorded/<model>` records into a new folder and
refuses one that already holds fixtures.

Two kinds of replay files, and why both exist: `tests/fixtures/replay/` is hand-written and is
the contract every test relies on; `evals/recorded/<model>/` is what a real model answered and is
the evidence for the report. `LLM_PROVIDER=replay` makes tests and CI run without a key. The one
recorded model is free-tier Gemini, so the agent result is one sample of a non-deterministic
model, and the `UNVERIFIABLE_ACTION` rule was written after seeing these cases, so its effect on
the report is not a held-out number.

### A6a UI design (S4)

`docs/ui/brief.md` describes who uses the UI, the three screens, the user flows and the stack
recommendation, and ends with the open points for your review. Open
`docs/ui/prototype/index.html` in a browser to click through it: inbox, invoice view (click a
field to see its evidence), checks, and the review queue with Approve, Correct and Reject. All
data in it is invented (`data.js`); all UI text is in `strings.js`, German and English.

Unit U replaced the prototype with a design artifact: a Design canvas on claude.ai (link in
`docs/ui/brief.md`, files in `docs/ui/design/`) with a landing page and four app screens, each at
desktop and phone width, which you can play and comment on. What to be able to defend: why the
whole look is one stylesheet of classes (the CSP of SPEC 3.14 forbids inline `style` and script,
so the templates of A6b-2 can only use classes); why the phone version is the same HTML
rearranged by CSS instead of a second set of pages (one template per screen, nothing to keep in
step); why the landing page is the login page (no extra public route); why the upload shows one
progress bar and not four ticking steps (the pipeline runs inside one request, so step-by-step
progress would be invented); why status carries an icon and a word as well as a colour (colour
alone fails people who cannot tell red from green). The contrast of every colour pair was
computed against WCAG 2.2 AA (4.5:1 for text, 3:1 for interface parts) before the owner saw it.

The second redesign gave the design one idea: a paper invoice and a highlighter. Yellow marks
only what needs a person's eyes (evidence, the selected field, the current step, invoices to
review), everything else is ink on white. Be able to defend: why there is one accent colour (a
colour that means "look here" loses its meaning if it also decorates); why system fonts (the
app loads only its own files); why nothing is pinned on the phone (a pinned bar covers the
content it belongs to); why the project numbers on the landing page are read from `reports/`
instead of typed (a typed number goes stale the day the model is retrained); and why motion
appears only when something changes (motion on load says nothing and slows the page).

## Branches and pull requests in this repo

- A **branch** is a movable name that points at a commit. Each commit moves the name forward.
  Each session gets its own branch, so its work stays apart from `main` until I merge it.
- **N ahead, M behind `main`** counts commits: ahead = on the branch but not in `main`, behind =
  in `main` but not on the branch. A new branch starts at the tip of `main`, so behind is 0.
  Behind grows when `main` moves on after the branch was created.
- A **pull request** (PR) asks to bring the commits of one branch into `main` and gives them a
  review page. The PR is not the branch; the branch exists without it.
- **Create a merge commit** adds one commit to `main` with two parents, the old tip of `main`
  and the tip of the branch. Nothing is rewritten.

Example from phase A5. `pranav/a5-agent` (4 commits) and `pranav/r0b-live` (6 commits) both
started at `de3d970`, the tip of `main` after PR #2:

```
                6896c2b - 033283a - 740a376 - dcc73a6   pranav/a5-agent   (PR #3)
               /
... - de3d970 (main)
               \
                bb8f3db - 33a59ba - af8e289 - f2957fd - 50a4482 - 2be45d5   pranav/r0b-live
```

Merging PR #3 created `db86a88` with parents `de3d970` and `dcc73a6`:

```
... - de3d970 ------------------------------------- db86a88 (main)
          \                                        /
           6896c2b - 033283a - 740a376 - dcc73a6
```

After that `pranav/r0b-live` was 6 ahead and 5 behind (the four A5 commits and the merge
commit). I ran `git merge main` on it, which produced `8d8fb57`. Git joined `STATE.md` by
itself; `tests/unit/db/test_db.py` conflicted because both sides added tests at the same
places, and I kept both. Right after the merge it was 7 ahead and 0 behind.

Why the next branch starts from the updated `main`: a branch started from an older branch
carries commits that are already merged, or misses newer ones, and then the same files collide
as here. `pranav/a5-agent` and a second copy of it both ended
at the same commit, which is now in `main`, so either branch can be deleted; its commits stay.
