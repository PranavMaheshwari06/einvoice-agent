# UI brief (phase A6a)

Status: A6a prototype approved 2026-12-04; the design artifact of unit U (section "Design
artifact") waits for the owner's approval and then is the design source for A6b-2.

Files:
- `docs/ui/prototype/index.html`: clickable prototype. Open it in a browser, no server needed.
- `docs/ui/prototype/strings.js`: the German/English string list (178 keys).
- `docs/ui/prototype/data.js`: fixed sample data (invented companies, valid IBAN and VAT check digits).

## Who uses it and for what

One person in accounts payable (Kreditorenbuchhaltung) at a small German company. Their job is
to clear the review queue, and to be able to see why any invoice was or was not booked
automatically. They know SKR03 accounts and § 14 UStG; they are not technical.

## Principles

1. Rules decide, the person approves. Nothing is booked without an explicit click, and the
   assistant's text is always marked as a proposal with its sources.
2. Every value shows where it came from: the XML element (BT id, XPath) or the page and the
   quote, plus the extraction confidence. Clicking a field marks its evidence in the document.
3. Reason codes appear in plain words, with the engine's own message next to them, so the
   label can be checked against what the code said.
4. German first, English by toggle. Strings come from one list; data (vendor names, rule
   messages, agent explanation, vendor email) is shown as stored, not translated.
5. The app loads only its own files: no web fonts, CDNs or trackers (DSGVO). The prototype
   follows this already.

## Screens (SPEC 3.12)

| Screen | Shows | API in A6b |
|---|---|---|
| Inbox | every invoice with received date, vendor, number, format, gross, status, first reason; filter all / to review / done; upload | `POST /invoices`; a list endpoint (open point 2) |
| Invoice view, tab Fields | document (XML tree or page image) next to the fields in three groups and the lines; evidence and confidence per field | `GET /invoices/{id}`; page image (open point 2) |
| Invoice view, tab Checks | decision, failed checks with messages, KoSIT result, GL suggestion against the 0.90 threshold, PO match table, passed checks folded | `GET /invoices/{id}` |
| Review queue | open cases with reasons and the proposed action; one case: reasons, IBAN comparison where relevant, proposal with citations and the vendor email draft, vendor history, decision | `GET /reviews`, `POST /reviews/{id}/agent`, `POST /proposals/{id}/approve`, `.../correct`, reject (open point 2) |

Statuses in the inbox: Automatisch gebucht (AUTO_BOOK), Zu prüfen (REVIEW, proposal pending or
none), Nach Prüfung gebucht (`approved`), Korrigiert gebucht (`corrected`), Abgelehnt
(`rejected`); the last three are `proposals.status` values from `001_init.sql`.

## User flows

```mermaid
flowchart LR
  U[Upload file] --> P[pipeline.process]
  P -->|AUTO_BOOK| B[(bookings)]
  P -->|REVIEW| Q[Review queue]
  Q --> A[Ask assistant]
  A --> R[Proposal pending]
  R --> D{Person decides}
  D -->|Approve| B
  D -->|Correct| C[(corrections)] --> B
  D -->|Reject| X[No booking]
```

1. Upload. The person picks a file; the inbox shows the four steps (detect, read, check,
   decide) and then the new row, booked automatically or to review.
2. Check an automatic booking. Inbox, then the invoice: fields with evidence on the left page or
   XML, then the Checks tab with every passed check and the GL probability.
3. Review a case. Review queue, then a case: why it is in review (labels plus engine messages),
   then "Ask assistant" if there is no proposal yet. The proposal shows the action, the
   explanation, the cited rule texts (click a source id to read it), the account and an email
   draft to copy. The decision buttons appear once a proposal exists, because approve and
   correct are endpoints of the proposal row (`/proposals/{id}/...`).
4. Decide.
   - Approve: shows the booking (account, net, VAT, gross, due date). If the assistant advised
     something else, a line says so; the person can still book. For `BANK_DETAILS_CHANGED`
     the button stays disabled until the person ticks that the new IBAN was confirmed with
     the vendor through a known contact (AP policy, "Bank details").
   - Correct: edits what we read (account, net, VAT, gross, due date), not the vendor's
     invoice. Net plus VAT must equal gross (checked in cents) before saving; each changed
     value becomes a `corrections` row (field, old, new) and the invoice is booked.
   - Reject: no booking; the email draft can be copied and sent by the person. The app sends
     nothing.

## Stack recommendation

FastAPI + Jinja2 templates + HTMX, with `htmx.min.js` served from the app's own static folder.
The pages are server-rendered from the same Python process as the API, so the templates can
copy the prototype's HTML almost one to one and a student can explain the whole UI without a
second language or a Node build. FastAPI and Jinja2 are already in `requirements.lock`; Jinja2
would become a direct dependency of the `api` extra and the `ui` extra with `streamlit` would be
removed. Streamlit is rejected because it reruns the whole script per click and gives no
control over the two-pane evidence layout; a React app is rejected for the Node build and the
second language.

How the prototype maps to HTMX: tabs, "Ask assistant" and the three decisions are `hx-get` or
`hx-post` requests that swap one panel; the language toggle sets a cookie and reloads; the
correction form is checked on the server (the live sum check stays as a few lines of inline
script). Marking evidence is client-side only.

## Open points for the owner (STOP)

1. Stack: approve FastAPI + Jinja2 + HTMX, or name another.
2. API gaps against SPEC 3.12, which the screens need: a list endpoint for the inbox
   (`GET /invoices`), a reject endpoint (`POST /proposals/{id}/reject`; the status exists in the
   table), and the page image for PDF and scan invoices (`GET /invoices/{id}/pages/{n}`,
   rendered with pypdfium2, already a dependency). My recommendation is to add all three in A6b
   and update SPEC 3.12 then.
3. Evidence on the page: the prototype draws the marker on an HTML page. On a real page image the
   marker needs the quote's position, from pdfplumber word positions (PDF) or tesseract word
   boxes (scan). Neither is checked yet. My recommendation: try it in A6b and, where the quote is
   not found, show the quote beside the page without a box.
4. Explanation language: the assistant explains in English (A5 prompt `review_en.txt`); the
   German UI labels it "Erklärung (englisch)". The vendor email is German. My recommendation:
   keep this until A5 live shows how well the chosen model writes German.
5. IBAN confirmation: the prototype only gates the button. My recommendation: store it as a
   `corrections` row (`field = 'iban_confirmed'`), so the audit trail shows who confirmed it.
6. Template: if you have a layout or template you want instead, A6b uses it with the same
   screens and strings.

## Owner's answers (2026-12-04)

1. FastAPI + Jinja2 + HTMX, approved. The owner asked for a UI with motion; it comes from CSS
   transitions, the View Transitions API and htmx swap classes in static files (SPEC 3.14 allows
   no inline script or style). React was considered and not taken: it adds a Node build, an npm
   supply chain outside the A9 scans, a JSON API with token CSRF and more code to defend.
2. All three endpoints are added in A6b-1; SPEC 3.12 is updated then.
3. As recommended: try word positions in A6b-2, show the quote beside the page where none is found.
4. As recommended: English explanation, German vendor email.
5. As recommended: a `corrections` row with `field = 'iban_confirmed'`. With a changed IBAN the
   assistant drafts no vendor email (SPEC 3.7), so the person confirms by a known channel.
6. No template; the prototype is the design.

SPEC 3.14 overrides the brief on login and users (part of the UI) and inline script (none);
confirmed by the owner.

## Design artifact (unit U, 2026-12-15)

The design source for A6b-2 (SPEC 3.12): a private Design canvas, "Rechnungseingang UI design",
https://claude.ai/artifact/H1QxUVLqL1Np5TS3EkzooK (version `1797336648-8bb4` at publication).
It replaces the A6a prototype for look and motion; `strings.js` stays the string list and
`data.js` the sample data. Each artboard can be played and commented on, and has a dark switch.

| Artboard | Shows | Works in the prototype |
|---|---|---|
| Eingang | the band with navigation, signed-in user and sign-out; filter; the inbox table | filter, German/English, upload running the four steps and adding a row |
| Rechnung RE-2026-0412 | page drawn as paper beside the fields in three groups, lines; Checks tab with verdict, failed check, account probability against 0.90, PO match, KoSIT, passed checks folded | tabs, click a field to move the marker to its quote |
| Prüfliste | queue of four cases; reasons with the engine message, IBAN comparison, proposal with citations and email draft, vendor history | ask the assistant (loading state), cite toggles, copy, Approve with the IBAN gate, Correct with the sum check in cents, Reject, next case |
| Anmeldung und Zustände | login, empty queue, upload refused, processing, assistant timeout, clerk without the approver role, error with request id, session expired | login error message |

Depth comes from three layers: the green band as ground, the white sheet raised over it, and
the invoice page and confirmations above that. Motion uses transform and opacity, 140 to 420 ms,
and is off under `prefers-reduced-motion`; the list is in the canvas note "Motion and depth".
All styling sits in one stylesheet of classes (uploaded to the canvas), the shape A6b-2 needs
under the CSP of SPEC 3.14 item 3; A6b-2 moves the few layout styles of the artboards into it.

Open points for the owner (STOP of unit U):
1. Colours: the green band, lime for evidence and booked, coral for review and errors.
2. Type: Inter and Inter Tight, served from the app's static folder (OFL); system fonts instead
   would save two files.
3. Screens added beyond the A6a prototype for SPEC 3.14: login, sign-out, role and session
   states, request id on errors.
4. The language toggle works on the inbox only, to show the English length; the other
   artboards are German. The longest-string check is part of the A6b-2 gate.

Approval: pending.

## Not in this UI

Login and users, editing vendor master data, sending email, monitoring (Grafana, A7) and
retraining (A7). None of these is in SPEC 3.12.
