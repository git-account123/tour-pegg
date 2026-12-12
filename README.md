# TourPeg — Tourism Dispatcher MVP

A Python-first Workpeg peg for coordinating tours, bookings and field staff.

## Project structure

```text
AGENTS.md                  Workpeg-specific build and SDK rules
PROJECT_SPEC.md            Complete product requirements and target design
IMPLEMENTATION_NOTES.md    Source review, known gaps and handover
workpeg.json               Workpeg project manifest
ui/                        Python Workpeg UI
  main.py                   Router and business-scoped routes
  app_shell.py              Workpeg Scaffold navigation
  components.py              Shared loading/empty/error components
  pages/home.py              Tour operations overview
  pages/tours.py             Tour setup and guide/driver assignment
  pages/bookings.py          Staff booking entry and payment-status tracking
  pages/schedule.py          Assigned guide/driver schedule and notes
  preview.py                 Local SQLite role-isolation demonstration UI
function/                    SQLite API used by the local preview, not Workpeg UI
```

## Role-isolated local demonstration

Use this demonstration to test the role-specific experience with different
accounts in separate browser profiles. The API checks roles and ownership on
the server using one shared SQLite database:

- Manager: can view and manage all tours and bookings.
- Guide: can view assigned tours and limited guest details.
- Driver: can view assigned tours and passenger counts, not guest contact details.
- Visitor: can browse is_public tours and see only bookings made by that account.

Run the API in one PowerShell terminal from the project directory:

```powershell
Set-Location .\function
$env:DEMO_MODE = "1"
$env:APP_SECRET = "local-development-secret"
python -m app.dev_server
```

In a second terminal, from the project directory, start the preview:

```powershell
$env:PYTHONIOENCODING = "utf-8"
workpeg ui serve ui\preview.py --port 8080 --out "$env:TEMP\tour-peg-preview-dist"
```

Open `http://127.0.0.1:8080` in different browser profiles and sign in with:

| Role | Account | PIN |
| --- | --- | --- |
| Manager | `manager@example.test` | `1111` |
| Guide | `guide@example.test` | `2222` |
| Driver | `driver@example.test` | `3333` |
| Visitor | `visitor@example.test` | `4444` |
| Second visitor | `other.visitor@example.test` | `5555` |

The seeded sample booking belongs to `visitor@example.test`; the second
visitor starts with no bookings. These are local demo credentials, not
verified Workpeg accounts. This preview uses the loopback API and SQLite data;
it does not use Workpeg SSO or Workpeg Tables and is not production
authentication. Keep it on localhost and do not use real personal data.

## Workpeg peg and scope

The regular Workpeg UI remains a separate staff operations peg. Workpeg
sign-in and business switching come from the Workpeg Scaffold. Managers can
create tours and assign staff; guides and drivers have assigned-schedule
screens. Its schedule filtering is UI-level, however, and Workpeg table
permissions are table-wide, so it does not provide the same secure
per-account row isolation as the local preview. The local preview is the
recommended demonstration for role-isolated data.

This repository does not yet implement the complete is_public visitor commerce
experience. Production authentication, is_public checkout, payment gateway and
webhook verification, ticket QR issuance, check-in, and production hosting
remain out of scope. The Workpeg UI build and live Workpeg cloud behavior
must be checked in a Workpeg development business before relying on them.

## Build and test

Run from this directory with the compatible Workpeg SDK/CLI installed:

```powershell
workpeg ui build ui
workpeg doctor ui --offline
workpeg function test .
python -m unittest discover -s function/tests -p "test_*.py" -v
```

`workpeg ui serve ui --fake-cloud` is a separate Workpeg-connected
development flow; it does not start the local SQLite role-isolation demo.
It requires the user's approval, a Workpeg developer business/account,
`mkcert`, and port 443. The development page uses the signed-in person's real
Workpeg access, so use test records and take care not to modify real business
data. Follow [AGENTS.md](AGENTS.md) before running it or changing Workpeg UI
code.
