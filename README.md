# Campus Lost & Found Hub

![Campus lost and found frontend](assets/frontend.png)

**Current stage:** Milestone 3 — server-rendered frontend with FHNW sign-in.

The project uses the workflow, sketch and sample-data approach from the class
exercises, adapted to a campus lost-and-found service. Decisions made here are
the product contract for the next development phase.

## Project overview

Campus Lost & Found is a web application where students post items they have
**found** on campus, and students who are missing something can browse and
claim those posts. Today, lost items end up in scattered places: group chats,
notice boards and reception desks. Owners do not know where to look, and
finders do not have a clear handover process.

### Team and initial responsibilities

| Member | Initial responsibility | Next action |
|---|---|---|
| Fernando | Users and workflow | Describe the found-item and reclaim workflow |
| Bernardo | Sketches and interaction | Sketch the screens and feedback for that workflow |
| Ilir | Backend API, persistence and quality | Maintain the FastAPI item and claim endpoints, SQLModel database layer, SQLite/MySQL configuration, automated tests and schema documentation |
| Davide | Coordination and README | Keep decisions, questions and the milestone record together |

These are starting responsibilities, not permanent silos. The team reviews
each other's work and rotates roles so everyone understands the whole draft.

## 1. Analysis

### Scenario, users and goals

- **Situation:** A student finds a water bottle, student card or jacket in a
  lecture hall. The owner is searching for it but has no central place to
  check.
- **Finder:** Wants to report a found item quickly, review plausible claims,
  and arrange handover without exposing personal contact details publicly.
- **Seeker / owner:** Wants to search by keyword, category and location,
  inspect trustworthy public details, and submit a claim containing a hidden
  ownership detail.
- **Campus staff / moderator:** Not part of this milestone. Authentication,
  moderation and user management remain future work.

The success case is a finder posting an item, the rightful owner submitting
the one active claim, the finder accepting the handover by marking the item
returned, and the item leaving the default search results.

### User stories and first workflow

- As a **finder**, I want to report a found item with a title, category,
  description, location, date and contact, so its owner can recognise it.
  
- As a **seeker**, I want to search and filter found items by keyword,
  category and location, so I can quickly check whether mine is listed.
  
- As a **seeker**, I want to claim an item with a hidden detail, so the finder
  can judge whether I am the owner.
  
- As a **finder**, I want to review claims and mark the item as returned after
  handover.
  
- As a **user**, I want to log in with my @fhnw.ch email address and my password,
 so that only members of the campus community can use the Lost & Found Hub.

- As a **finder**, I want only me (the account that reported the item) to see the claims and proof, accept a claim, reopen the item or mark it returned, so that hidden ownership details stay private.

- As a **finder**, I want to open a review page for an item I reported and see every claim on it, so I can judge who the real owner is.

- As a **finder**, I want a confirmation step saying that accepting will reject all other pending claims, so I don't choose by accident.
- As an **admin**, I want exactly one admin account to exist in the database from the start, so that admin rights can't be obtained by registering.

| Step | User / role | Action | Information needed | Expected result or feedback |
|---|---|---|---|---|
| 1 | Finder | Reports a found item | Title, category, optional description, place, date, contact | Item is created as `open`; a reference is returned |
| 2 | Seeker | Browses or searches items | Keyword, category, location and optional status | Matching public items and a result count |
| 3 | Seeker | Opens an item and submits a claim | Name, contact, hidden proof detail | Pending claim is created; item remains `open` |
| 4 | Finder | Reviews the claims and accepts one | Claimant name, contact and proof | Accepted claim changes the item to `claimed`; siblings are rejected |
| 5 | Finder | Completes handover or reopens the item | Item reference | Status becomes `returned`, or returns to `open` |

Multiple pending claims may exist while an item is `open`. The finder accepts
one claim; that claim changes the item to `claimed` and all remaining pending
claims are rejected. Reopening a claimed item is represented by
`PATCH /items/{id}` with `{"status":"open"}` and rejects its accepted claim.

**Out of initial scope:** login, campus accounts, payments, rewards, chat,
automatic matching, notifications, photo upload, lost-item posts, deletion,
moderation and automatic expiration.

## 2. Design

### Screens and navigation

The existing [admin wireframe](assets/admin-view-wireframe.drawio.svg) is an
early exploration, not a normative scope definition. Its review-queue,
manage-users and report-approval controls are deferred with moderation. The
current design uses these screens:

| Screen | Main inputs | Main actions | Feedback | Supporting operation |
|---|---|---|---|---|
| Found items list | Search text, category, location, status | Search, filter, open item | Result count or no-results message | `GET /items` |
| Report found item | Title, category, optional description, location, date, contact | Submit | Reference, `open` status, validation errors | `POST /items` |
| Public item detail | Item reference | View, submit claim | Public details, claim form, claimed/returned notice | `GET /items/{id}`, `POST /items/{id}/claims` |
| Finder claim review | Item reference | Review and accept a claim, then reopen or return the item | Claim list and updated item status | `GET /items/{id}/claims`, `PATCH /items/{id}/claims/{claim_id}`, `PATCH /items/{id}` |
| Finder item management | Item reference | Mark returned | `returned` status and hidden default listing | `PATCH /items/{id}` |
| My found items (finder) | Uses the signed-in account | Open the review page of an item | Item status and number of pending claims | — |
| Confirm accept (finder) | Claim reference | Confirm or cancel | Warning that all other pending claims will be rejected | `PATCH /items/{id}/claims/{claim_id}` |

A polished or clickable prototype is not required for this milestone.

### Domain concepts and example data

The domain has two records:

- An **Item** is a found object with one current status and zero or more
  historical claims.
- A **Claim** is a seeker's ownership assertion and belongs to one item.
  Claims are retained as historical records with `pending`, `accepted`, or
  `rejected` status.

The category list is fixed because category filtering is part of the core
workflow. The canonical list is stored in
[`docs/examples/categories.json`](docs/examples/categories.json):
`bottle`, `keys`, `clothing`, `electronics`, `id_card`, `bag`, `other`.

The examples are fictional. [`found_item.json`](docs/examples/found_item.json)
shows the public item representation; the private finder contact is supplied
when reporting an item but is never returned publicly.
[`claim.json`](docs/examples/claim.json) shows a finder-only claim record.

#### Item state machine

| Current state | Next state | Trigger | Actor |
|---|---|---|---|---|---|
| `open` | `claimed` | Finder accepts a pending claim atomically | Finder |
| `claimed` | `open` | Finder reopens the item after reviewing the claim | Finder |
| `claimed` | `returned` | Handover is complete | Finder |
| `returned` | — | Terminal state | — |

#### Claim records

A claim is created as `pending` while its item is `open`. The finder accepts
one pending claim, which becomes `accepted` while sibling pending claims
become `rejected`. Reopening an item rejects its accepted claim. Claims are
retained as historical records.
![Finder claim review with pending claims](assets/claims-review-pending.png)
![Reopening rejects the accepted claim](assets/reopen-rejects-accepted.png)

#### Privacy boundary

| Endpoint / view | Seeker can see | Finder-only data |
|---|---|---|
| `GET /items` | Public item fields, excluding finder contact | Finder contact |
| `GET /items/{id}` | Public item fields and claim count, excluding finder contact | Finder contact |
| `POST /items` response | Public item fields only | Submitted finder contact |
| `POST /items/{id}/claims` response | Claim identifier, item identifier, claimant name/contact and timestamp; never proof | Proof description |
| `GET /items/{id}/claims` | Not a seeker view | All claims, including claimant contact and proof |

The finder must not put phone numbers, student numbers or other sensitive
details in public title, description or location fields. `id_card` is an
allowed category, but redaction and special handling for sensitive objects are
deferred until authentication and moderation are designed.

### Business rules and operations

- `title`, `category`, `location_found`, `date_found` and `finder_contact`
  are required when reporting an item; `description` is optional.
- `category` must be one of the seven values in `categories.json`.
- `date_found` must not be in the future.
- Item descriptions are limited to 1,000 characters.
- Claim input requires `claimant_name`, `claimant_contact` and a non-empty
  `proof_description` of at most 2,000 characters.
- An item can receive a claim only while `open`.
- Multiple claims are allowed while an item is `open`; the finder accepts one
  pending claim, atomically locking the item as `claimed` and rejecting
  remaining pending claims.
- Item PATCH permits only `claimed` to `open` or `returned`; `open` to
  `claimed` occurs only when the finder accepts a pending claim.
- Search text matches literal characters, and results are ordered newest first.
- Returned items are hidden from the default list, but may be requested with
  an explicit status filter.
- Reopening a claimed item retains its claim history and returns the item to
  `open`.
- No operation deletes items or claims in this milestone.

### Item operation contracts

| Operation | Input | Expected output | Possible errors |
|---|---|---|---|
| `POST /items` | Required title, category, location, date and finder contact; optional description | `201 Created` with an identifier and status `open`; finder contact omitted from response | `422` for missing/invalid fields |
| `GET /items` | Optional `q`, `category`, `location`, `status`, `limit` and `offset` | `200 OK` with public items ordered newest first, count, limit and offset | `422` for invalid filters or pagination |
| `GET /items/{id}` | Integer item identifier | `200 OK` with public item details and claim count | `404` if absent; `422` for invalid identifier |
| `PATCH /items/{id}` | `{"status":"open"}` or `{"status":"returned"}` | `200 OK` with updated public item | `404` if absent; `409` for an invalid transition; `422` if status is missing or malformed |

### Claim operation contracts

| Operation | Input | Expected output | Possible errors |
|---|---|---|---|
| `POST /items/{item_id}/claims` | Item id, claimant name, contact and proof description up to 2,000 characters | `201 Created`; pending claim and item remains `open` | `404` if item is absent; `409` if not open; `422` for invalid input |
| `GET /items/{item_id}/claims` | Item id; currently no authentication | `200 OK` with claims including proof | `404` if item is absent; authorization is a future requirement |
| `PATCH /items/{item_id}/claims/{claim_id}` | `{"status":"accepted"}` | `200 OK` with accepted claim; item becomes `claimed` and sibling claims are rejected | `404` if claim is absent or belongs to another item; `409` if the item is not open or the claim is not pending; `422` for invalid input |

The finder-only endpoint currently has no authentication and must not be used
beyond the course demo until finder/admin authorization is added.

### Inspiration from existing apps or APIs

No external lost-and-found service is being integrated or copied for this
milestone. The design is based on the class exercise workflow, adapted to
campus items, with a deliberately small fixed category list and explicit
privacy boundaries.

No external API integration is planned for this milestone.

## 3a. API contract (Milestone 2)

### Operation: Claim a found item

- **User goal:** A seeker claims an item they believe is theirs.
- **Record affected:** A pending claim is created; the item remains `open`
  until the finder accepts a claim.

**Request:** `POST /items/{item_id}/claims`

```json
{
  "claimant_name": "Alex Example",
  "claimant_contact": "alex@example.com",
  "proof_description": "The sticker shows a mountain and there is a dent near the lid."
}
```

**Success response — 201 Created**

```json
{
  "claimant_name": "Alex Example",
  "claimant_contact": "alex@example.com",
  "id": 1,
  "item_id": 12,
  "status": "pending",
  "created_at": "2026-11-08T15:01:49.191598Z"
}
```

The proof is accepted as input but is omitted from this public response.
![201 Created response](assets/claim-success-201.png)

**Failure response — 409 Conflict** (item is not `open`)

```json
{
  "detail": "Item 12 is already claimed and cannot accept new claims."
}
```
![409 Conflict response](assets/claim-conflict-409.png)

**Failure response — 422 Unprocessable Entity** (invalid claim input)

An empty `proof_description` is rejected before claim creation:

```json
{
  "claimant_name": "Alex Example",
  "claimant_contact": "alex@example.com",
  "proof_description": ""
}
```

![422 validation error response](assets/claim-validation-422.svg)

This case is covered by `test_claim_invalid_input_rejected` in
`tests/test_claims.py`.

### Operation: Accept a claim

**Request:** `PATCH /items/{item_id}/claims/{claim_id}`

```json
{"status": "accepted"}
```

**Success response — 200 OK**

The selected claim is returned with `"status": "accepted"`; other pending
claims for the item become `"rejected"`.
![200 Accepted claim response](assets/accept-success-200.png)

**Failure response — 409 Conflict** (item is not `open`)

```json
{
  "detail": "Item 12 is claimed and cannot accept a claim decision."
}
```

![409 Claim acceptance conflict](assets/accept-conflict-409.png)

When the claim is not pending:

```json
{
  "detail": "Claim 3 is already rejected and cannot be accepted."
}
```

**Failure response — 422 Unprocessable Entity** (invalid decision)

Only `{"status":"accepted"}` is valid:

```json
{"status": "rejected"}
```

![422 invalid claim decision](assets/accept-validation-422.png)

An absent claim, or a claim belonging to another item, returns `404 Not Found`:
![404 claim not found](assets/accept-not-found-404.png)

The item conflict is covered by
`test_accept_claim_on_claimed_item_returns_conflict`; the rejected-claim
conflict is covered by `test_accept_rejected_claim_returns_conflict`.
The invalid decision is covered by
`test_accept_rejected_status_returns_validation_error`, and the missing claim
is covered by `test_accept_unknown_claim_returns_not_found`.

### Responsibilities

| Layer | Responsibility | Location |
|---|---|---|
| API routes | Parse requests, call application functions and return response models | `app/routes/` |
| API schemas | Required fields, categories, emails, dates and privacy-safe responses | `app/schemas.py` |
| Business rules | State transitions, finder-driven claim acceptance and typed domain errors | `app/crud.py` |
| Error mapping | Convert domain errors to JSON HTTP errors in one place | `app/main.py` |
| Persistence | SQLModel engine, sessions, tables and sample-data setup | `app/database.py`, `app/models.py` |

### Endpoint status

| Operation | Method & path | Planned | Implemented | Tested | Test(s) |
|---|---|---|---|---|---|
| Report found item | `POST /items` | ✅ | ✅ | ✅ | `test_create_item_validates_category_date_and_required_fields`, `test_item_input_length_limits` |
| Browse/search items | `GET /items` | ✅ | ✅ | ✅ | `test_list_filters_pagination_and_hides_returned_items`, `test_list_pagination_is_deterministic_and_non_overlapping`, `test_search_matches_literal_wildcards` |
| View one item | `GET /items/{id}` | ✅ | ✅ | ✅ | `test_get_item_and_status_transition_errors` |
| Mark item as returned | `PATCH /items/{id}` | ✅ | ✅ | ✅ | `test_status_transitions_allow_reopen_and_return_once`, `test_get_item_and_status_transition_errors` |
| Claim an item | `POST /items/{id}/claims` | ✅ | ✅ | ✅ | `test_claim_open_item_succeeds`, `test_claim_invalid_input_rejected`, `test_claim_missing_item_returns_not_found` |
| Review claims | `GET /items/{id}/claims` | ✅ | ✅ | ✅ | `test_claims_detail_is_finder_only_view`, `test_list_claims_for_missing_item_returns_not_found` |
| Accept a claim | `PATCH /items/{id}/claims/{claim_id}` | ✅ | ✅ | ✅ | `test_accept_claim_updates_item_and_rejects_siblings`, `test_accept_claim_on_claimed_item_returns_conflict`, `test_accept_rejected_claim_returns_conflict`, `test_accept_rejected_status_returns_validation_error`, `test_accept_unknown_claim_returns_not_found` |

The [exported OpenAPI contract](docs/openapi.json) is regenerated with
`python3 scripts/export_openapi.py` and verified with `python3 -m pytest`.
The contract test fails if the exported specification and implementation
diverge. The implemented operations are available through FastAPI's
interactive docs and are covered by the SQLite tests. An optional MySQL suite
covers the core scenarios and concurrent claim acceptance.

### Known limitations (not part of Milestone 2)

- `PATCH /items/{id}`, `PATCH /items/{item_id}/claims/{claim_id}` and
  `GET /items/{id}/claims` are unauthenticated; finder authorization is planned
  before deployment.
- There is no claim rejection operation. Pending claims stay pending until the
  finder accepts one, and reopening an item rejects its accepted claim, so
  earlier claimants submit a new claim.
- There is no per-item claim limit; define claim-volume controls in a future
  milestone.
- There is no rate limiting; add operational protections before production use.
- Contact data is stored as plaintext; design secure account and data handling
  before a future release.
- `id_card` items are publicly listed; define redaction and moderation policy
  before production use.

## 3.Frontend (Milestone 3)

**Approach chosen: server-rendered HTML pages inside the same FastAPI app.**
Jinja2 templates in [`app/templates/`](app/templates/) are rendered by the
page routes in [`app/routes/pages.py`](app/routes/pages.py) and styled by
[`app/static/styles.css`](app/static/styles.css). There is no JavaScript
framework and no separate frontend server: search is a plain `GET` form,
reporting and claiming are plain `POST` forms, and every successful `POST`
ends with a redirect (`303`) that shows a one-line confirmation message.

**Why it fits this workflow.** The workflow is short and form-based: finders
fill in one form, seekers search a list and fill in one claim form. Nothing
needs live updates, drag-and-drop or client-side state. Server rendering keeps
one process to start (also in Codespaces), reuses the same Pydantic schemas
(`ItemCreate`, `ClaimCreate`) for validation, and keeps private data
(`finder_contact`, `proof_description`) on the server, because no template
ever receives or prints it.

#### Why we moved from one JavaScript file to Jinja2 templates

1. **The app grew from one screen to many.** One list and one claim dialog fit
   in a single file. After Milestone 3 we also needed login, registration,
   report item, item detail, "My found items", claim review and an accept
   confirmation page. In a single file every screen would share one JavaScript
   `state` object and one growing script, so a change to one screen could break
   another. Separate templates keep each screen small and independent.

2. **Pages depend on who is signed in.** The header (Sign in / Register versus
   email, "My found items" and Sign out) and the finder-only review pages depend
   on the session. With Jinja2 the server checks `current_user` and
   `require_finder_or_admin` before it renders anything. A static HTML file is
   served to everyone, so every access rule would have to be rebuilt in
   JavaScript, which a user can bypass.

 3. **A shared layout and one stylesheet.** `base.html` holds the header, logo,
   navigation and message box once. `styles.css` is a single file that the
   browser caches, so a design change is made in one place instead of in every
   page.  

```mermaid
flowchart LR
    B[Browser] -- "HTML form / GET" --> P["Page routes<br/>app/routes/pages.py"]
    P -- "render" --> T["Jinja2 templates<br/>app/templates/"]
    P -- "function call" --> C["Business rules<br/>app/crud.py"]
    C --> D[("SQLite / MySQL<br/>campus_lost_found.db")]
    B2["Swagger /docs or other client"] -- "JSON" --> A["JSON API routes<br/>items.py, claims.py"]
    A -- "function call" --> C
```

**Sketch and current interface.**

- Flowchart: [admin wireframe](assets/admin-view-wireframe.drawio.svg)
  (three screens: all reported items, review queue, admin item detail).
- Current interface: the five templates in [`app/templates/`](app/templates/)
  (`base.html`, `items_list.html`, `report_item.html`, `item_detail.html`,
  `not_found.html`).

  
**What changed from the original sketch.**

| Sketch element | Current interface | Reason |
|---|---|---|
| Admin-only app ("Admin View", Review Queue, Manage Users) | Public seeker/finder pages, no login | Authentication and moderation are out of scope (see "Out of initial scope") |
| Screen 1: all items with search, Category / Location / Status filters | `/` (`items_list.html`) with search text, category, location and status filters, result count and paging | Kept; made to match `GET /items` filters |
| Screen 2: Review Queue with Approve / Reject *reports* | Removed | No report-approval step in the backend workflow |
| Screen 3: admin item detail with claims, proof, Approve/Reject Claim, Mark as Returned | `/items/{id}` shows public details and the claim form only | The backend only supports *accepting* a claim (no reject), and finder-only data must not be shown publicly |
| Free categories ("Bags", "Personal items") | Fixed seven-value category list from `app/config.py` | Category list fixed by the backend contract |
| Verification email `example@gmail.com` | Form accepts only addresses ending in `fhnw.ch` | Rule added to `app/schemas.py` (`_must_be_fhnw`) |


**Which parts are connected, simulated, incomplete or planned.**

| Part | Status | Detail |
|---|---|---|
| Browse / search / filter items (`/`) | Connected | Reads the real database through `crud.list_items` |
| Report a found item (`/report`) | Connected | Saves a real `Item` through `crud.create_item` |
| Item detail (`/items/{id}`) | Connected | Reads item and claim count through `crud.get_item_with_claim_count` |
| Submit a claim (form on item detail) | Connected | Saves a real pending `Claim` through `crud.create_claim` |
| Finder claim review, accept claim, reopen, mark returned | Incomplete | Backend endpoints exist and are tested, but there is **no screen** for them yet; use `/docs` |
| Authentication, finder authorisation | Planned | Unchanged from "Known limitations" |

#### Update: parts that are now complete

Since the table above was written, the two rows marked **Incomplete** and
**Planned** have been implemented. Only the first row ("Finder claim review...")
was fully missing a screen; authentication was planned. Both now work in the
browser.


### User guide

### **1. Prerequisites**
* Install Python 3.11+ and the dependencies:
```bash
   pip install -r requirements.txt
```

### **2. Start the server**
```bash
uvicorn app.main:app --reload
```

### **3. Open the app**
* Open the interactive API docs at http://127.0.0.1:8000/docs.



## 4. Project management

### Decisions, open questions and next steps

| Question / decision | Current position | Next step / owner |
|---|---|---|
| Do users need an account? | Yes, for a future secure release; no login in this milestone | Design authentication before production use / Team |
| How much is public? | `finder_contact` and `proof_description` never appear in public responses; proof is exposed only by `GET /items/{id}/claims`, which currently has no authentication | Add finder/admin authorization before deployment / Team |
| How are sensitive items handled? | `id_card` is allowed, but special redaction and moderation are deferred | Define moderation policy / Team |
| Should automatic item expiry be supported? | Explicitly deferred to a later milestone | Revisit after the current workflow / Team |
| Should seekers post lost items? | Out of scope for now | Revisit after this workflow / Team |
| Should photos be supported? | Out of scope for now | Revisit after the first workflow / Team |

### Coaching notes

To be completed after the next coaching session on a date to be agreed by the
team; no coaching feedback has been recorded in this milestone.

### Contributions

| Contributor | Contribution |
|---|---|
| Fernando | User roles, found-item/reclaim workflow and frontend design & structure|
| Bernardo | Screen sketches, interaction flow, frontend documentation |
| Ilir | FastAPI item and claim endpoints, Pydantic request/response schemas, typed CRUD and domain errors, atomic claim handling, SQLModel persistence, SQLite/MySQL configuration, focused tests and database schema documentation |
| Davide | README structure, decisions and milestone coordination |

### Questions for the lecturer

1. Is the proposed future authentication approach appropriate for a campus
   deployment?
2. Is the planned finder authorization boundary sufficient for the next
   milestone?
3. Should special handling for `id_card` items be reviewed with campus staff?

## Getting started

1. Install Python 3.11+ and the dependencies:

   ```
   pip install -r requirements.txt
   ```

2. Start the development server:

   ```
   uvicorn app.main:app --reload
   ```

3. Open the interactive API docs at http://127.0.0.1:8000/docs.

4. Run the automated tests:

   ```
   python3 -m pytest
   ```

### Database

The application uses SQLModel with SQLite by default and stores data in
`campus_lost_found.db`. Set `DB_URL` to override the default database URL.
MySQL is supported with a URL such as
`mysql+pymysql://user:password@localhost:3306/campus_lost_found?charset=utf8mb4`;
the engine uses `pool_pre_ping=True` and `pool_recycle=3600`.

Create the MySQL database with:

```sql
CREATE DATABASE campus_lost_found CHARACTER SET utf8mb4;
```

The raw MySQL schema is documented in [`docs/schema.sql`](docs/schema.sql).
Tests run against SQLite by default. Set `TEST_MYSQL_URL` to run
`tests/test_mysql.py` against MySQL.

Sample data is seeded only when both `DEBUG` and `SEED_SAMPLE_DATA` are true,
and only when the item table is empty. `init_db()` uses `create_all()` for
this course project; Alembic migrations are the production-grade follow-up
for schema evolution.

### Milestone progress

| Milestone | Available evidence | Status / next step |
|---|---|---|
| 1 — Design draft | Analysis, workflow, sketches and example JSON | Complete |
| 2 — Contract and first implementation | API contract, item and claim operations, validation and tests | Complete for the listed implemented endpoints |
| Integration — later | Authentication, finder authorization and a connected workflow | Plan after the next coaching session |

The complete milestones, dates and assessment criteria are in the Moodle
assignment. This README records the team's decisions and design evidence;
commit counts do not measure individual effort.

## 5. References and acknowledgements

- Class exercises and the bar-ordering scenario, adapted to a campus
  lost-and-found workflow.
- FastAPI, Pydantic, SQLModel and MySQL documentation consulted for the API,
  validation and persistence concepts.
- The diagrams in `assets/` were created as course design artifacts. The admin
  wireframe remains an exploratory reference; deferred controls are not part
  of the current scope.


Link Video Presentation: https://fhnw365-my.sharepoint.com/personal/davide_pham_students_fhnw_ch/_layouts/15/stream.aspx?id=%2Fpersonal%2Fdavide%5Fpham%5Fstudents%5Ffhnw%5Fch%2FDocuments%2FFile%20di%20chat%20di%20Microsoft%20Teams%2FCampus%5FLost%5FFound%5FHub%5Fpresentation%5Fv2%2Emp4&referrer=StreamWebApp%2EWeb&referrerScenario=AddressBarCopied%2Eview%2E4c731744%2D5a81%2D40cb%2Dbcc1%2D8c7f6df1fbf5&ga=1
