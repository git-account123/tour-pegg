# Implementation notes and handover

## What this source package contains

- `ui/`: Python Workpeg UI peg with Scaffold and separate manager, visitor, guide and driver portal flows.
- `function/`: a SQLite-backed local API with PIN-based demo authentication. The local preview calls this service; the Workpeg UI does not. Server-side role checks limit guides to assigned tours and a minimal guest list, drivers to assigned tours and passenger counts, and visitors to their own bookings. It does not share Workpeg Tables storage. Demo PIN/HMAC authentication is development-only.
- `ui/preview.py`: the recommended demonstration for role-specific data visibility. It calls only the loopback SQLite API, not Workpeg SSO or Workpeg Tables.
- `function/tests/`: isolated tests for booking capacity, concurrent reservations and staff authorization. Tests use temporary SQLite databases, not `function/tours.db`.
- `AGENTS.md`: project-specific Workpeg SDK/compiler rules. Follow it before changing the UI.
- `PROJECT_SPEC.md`: complete product requirements, data model, workflows, gaps and acceptance criteria.

## Workpeg UI account model

The Workpeg UI uses one shared Workpeg business and separate Workpeg accounts:
the manager is the business owner who initializes and owns the tables, guides
and drivers are members assigned by their exact Workpeg email, and visitors
are guests. The Workpeg Scaffold supplies sign-in. This account model has not
been verified in a live Workpeg business. The local SQLite preview and its
PINs are a separate demo, not Workpeg authentication.

The UI now contains manager, guide, driver and visitor flows backed by
Workpeg Tables. The visitor flow submits a pending request, not a confirmed
reservation; it does not reserve capacity, take payment or show request
history to the visitor. The manager must confirm availability separately.
Roles are resolved from a manager-maintained table using the signed-in
Workpeg email. New demo tables use these permissions: `staff_roles` and
`tours` `740`, is_public catalogue and passenger totals `744`, visitor requests
`702` (guest write-only, staff inaccessible), and manager bookings `700`. The
`tour_notes` table uses `760`.

Important authorization limitation: the guide/driver schedule filters are
UI-level. `740` allows all business staff to read every tour row, so do not
put visitor contact data in `tours` and do not treat assigned-tour visibility
as server-enforced. The manager-only `bookings` table is separate; the
visitor request table is write-only to guests and inaccessible to other staff.
Verify these permissions and all four accounts in a Workpeg development business before
using real personal or operational data. No live Workpeg account has been
tested from this handover.

## Important findings from the supplied project

1. The original home page linked to `/customers`, but that route was not registered in `ui/main.py`; it was starter-template navigation rather than a TourPeg module. The home page has been replaced with links to the actual Tours, Bookings and My schedule routes.
2. The UI currently stores operational records in Workpeg business tables (`tours`, `bookings`, `tour_notes`).
3. The separate SQLite function prototype stores different records in `function/tours.db`; it is not the backend used by those UI pages. Choose one canonical data path before production. This project specification treats Workpeg tables as canonical for the staff peg.
4. The guest portal reads the is_public tour catalogue and submits pending visitor requests. These are not reservations or a is_public checkout; payment and visitor request history are not implemented.
5. Current payment handling is a manually updated paid flag, not verified payment processing.
6. Portal roles and tour assignments use the signed-in Workpeg email, with role mappings written by the manager. Assignment filtering is in the UI and is not server-enforced by row permissions.
7. Current schedule data model does not yet include a full itinerary, duration, destination, vehicle details, check-in, notification or audit log.

## Development commands

Run from the `tour-peg/` project directory in an environment with the matching Workpeg SDK/CLI installed:

```bash
workpeg ui build ui
workpeg doctor ui --offline
workpeg function test .
python -m unittest discover -s function/tests -p "test_*.py" -v
```

### Role-isolated SQLite preview (recommended for the role demonstration)

Start the local API in PowerShell from the project root:

```powershell
Set-Location .\function
$env:DEMO_MODE = "1"
$env:APP_SECRET = "local-development-secret"
python -m app.dev_server
```

In a second PowerShell terminal from the project root, start the UI preview:

```powershell
$env:PYTHONIOENCODING = "utf-8"
workpeg ui serve ui\preview.py --port 8080 --out "$env:TEMP\tour-peg-preview-dist"
```

Open `http://127.0.0.1:8080` in separate browser profiles. Demo accounts:

| Role | Account | PIN |
| --- | --- | --- |
| Manager | `manager@example.test` | `1111` |
| Guide | `guide@example.test` | `2222` |
| Driver | `driver@example.test` | `3333` |
| Visitor | `visitor@example.test` | `4444` |
| Second visitor | `other.visitor@example.test` | `5555` |

This preview uses a shared SQLite dataset with server-side role and ownership
checks. Visitors see the is_public tour catalogue and their own bookings, staff
see only their assigned schedules, and the manager can view all records. It
does not use Workpeg SSO or Workpeg Tables and is not production
authentication. Keep it on localhost and use fictional data only.

To run the Workpeg-connected development demonstration, the user must start
the Workpeg fake-cloud flow from this directory:

```powershell
workpeg ui serve ui --fake-cloud
```

Do not run this command on the user's behalf. It requires the user's approval,
a Workpeg-approved developer business/account, `mkcert`, and local port 443.
Use a development-only account; fake-cloud uses the signed-in person's real
Workpeg access, even though its development tables are separated from normal
business tables. Sign in with the manager account first and initialize the
tables from Tours. Then assign guide and driver accounts by their Workpeg
emails, create a tour, and use separate browser profiles to demonstrate each
account. Add the visitor as a guest in the same business. The source/build
checks do not validate actual account permissions or a live sign-in.

For the loopback-only SQLite API demo, run from `function/` in PowerShell:

```powershell
$env:DEMO_MODE = "1"
$env:APP_SECRET = "local-development-secret"
python -m app.dev_server
```

It listens on `127.0.0.1:8765` and uses `function/dev-tours.db` by default,
not the supplied `function/tours.db`. An empty demo database is seeded with
fictional tour and booking data. Demo sign-ins are `manager@example.test` /
`1111`, `guide@example.test` / `2222`, `driver@example.test` / `3333`,
`visitor@example.test` / `4444`, and `other.visitor@example.test` / `5555`.
This PIN authentication is for local development only, not production
authentication.

After starting the local API, run the unauthenticated sample UI from the
project root in PowerShell:

```powershell
$env:PYTHONIOENCODING = "utf-8"
workpeg ui serve ui\preview.py --port 8080 --out "$env:TEMP\tour-peg-preview-dist"
```

Open `http://127.0.0.1:8080`. The preview calls only the loopback SQLite API;
it does not bypass authentication on the Workpeg staff routes or contact a
Workpeg business API. The regular staff UI is not connected to this API.

## Before production

- Decide and document the canonical backend. Do not run SQLite and Workpeg tables as if they were synchronized.
- Enforce guide/driver assignment access with server-side or row-level permissions; current page filtering is not a security boundary.
- Implement server-side visitor reservations with atomic capacity enforcement and visitor-owned request/booking access.
- Implement server-side atomic capacity reservation and payment-provider webhook verification.
- Verify role-specific table permissions and row-level filtering in a real development business.
- Add migrations only with owner approval and backups.
- Add automated tests for capacity, permissions, payment idempotency and ticket issuance.

## Manager tour controls, notifications and geolocation (Dec 2026)

### Workpeg UI (canonical)

- **Tours page (manager only):** every row now has **Edit**, **Cancel** and
  **Delete**. Edit re-checks staff roles, same-day clashes (ignoring
  canceled tours) and refuses a capacity below the seats already sold; it
  updates the tour row and its is_public catalogue listing. Cancel asks for a
  reason, marks the tour and its catalogue listing `canceled`, and marks the
  tour's pending visitor requests `canceled`. Delete asks for confirmation,
  warns when seats are sold, and removes the tour, its listing, passenger
  total and map pin (bookings stay on the Bookings page).
- **Notifications:** every create, edit, cancel and delete writes
  - one `staff_notifications` row (`760`) per guide and driver involved
    (old and new staff on reassignment). Guides and drivers see them on
    **My schedule**, get a toast when a new one arrives, and can mark them
    read; the manager sees the log of everything sent.
  - one `visitor_notices` row (`744`) per change visitors care about
    (name, date, time, place, price, capacity, cancellation, deletion).
    Shown on the **Visitor portal**. It holds tour news only, never visitor
    personal data, because every guest can read it.
- **Geolocation (Workpeg `geo` API, no JavaScript):**
  - The manager can pin a tour's meeting point with
    **Use my current location** (or type latitude and longitude). Pins live
    in `tour_locations` (`744`). Staff get an Open in Maps link, visitors a
    Get directions link.
  - Guides and drivers can **Share my location** for a tour from My
    schedule. The position is read when they start, then every 60 seconds
    while the page stays open, and written to `live_locations` (`760`,
    staff only). The manager sees both the guide and the driver; each of
    them sees the other. Sharing stops if the browser refuses location access.
- **Set-up:** the manager presses **Set up tables** once on Tours. It
  creates the new tables and adds the `status` and `cancel_reason` columns to
  an existing `tours` and `tour_catalog` table with `update_table`, sending
  the full column list back.
- My schedule now reads portal roles from `staff_roles` (the table Tours
  writes) and falls back to the older `team` table.

### SQLite API and preview

New actions: `update_tour`, `cancel_tour`, `delete_tour`,
`list_notifications`, `mark_notifications_read`. `create_tour` and
`update_tour` accept optional `lat`/`lng`. Notifications go to the guide,
the driver and every visitor holding a ticket. `get_tour_location` now
returns the latest guide and driver positions to the manager and to that
tour's staff. The preview UI has the same edit, cancel, delete,
notification and location controls.

### Not verified

None of this was built or run (`workpeg ui build`, the tests and a live
Workpeg business were not used). The parts most worth checking first:
`update_table` adding columns to existing tables, the `geo.current`
permission prompt on HTTPS, and lambdas with arguments inside table rows.
