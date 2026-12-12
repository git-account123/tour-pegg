# TourPeg — MVP Tourism Dispatcher Web App

**Delivery:** Workpeg peg, implemented in Python with the Workpeg UI SDK and Workpeg business tables.

## 1. Product purpose

TourPeg coordinates the people and information involved in running a tour. A manager publishes tour information and a timetable, assigns a guide and a driver, and monitors reservations. Visitors need to discover tours and buy tickets. Guides need the tour brief and visitor headcount/details relevant to their work. Drivers need their assigned trip schedule, meeting point and passenger headcount.

The target MVP has four role-specific portals in one shared Workpeg business:
manager, tour guide, driver and visitor. Each person signs in to Workpeg with
their own account, and the Workpeg tables are the shared source of truth.
Visitors are Workpeg guest accounts, not anonymous users. An unauthenticated
is_public storefront and online payment are separate future integrations.

## 2. User roles and permissions

| Role | Main capabilities | Information boundary |
|---|---|---|
| Manager | Create/edit tours, assign guide and driver, view bookings, record/confirm payments, view all schedules | Full operational access for their business |
| Visitor | Browse the is_public tour catalogue and submit a pending booking request | Public tour information; requests are write-only and are not confirmed bookings |
| Tour guide | View tours assigned by Workpeg account email, passenger totals and add notes | The UI filters to assigned tours; the current tours table permission still lets business staff read all tour rows |
| Driver | View assigned tour schedule and passenger totals | The UI filters to assigned tours; no visitor contact or payment details are shown |

### Workpeg accounts and portal access

- Use **one shared Workpeg business** so all four portals use the same tours
  and bookings.
- Each person has a separate Workpeg account and uses the Workpeg Scaffold
  sign-in; do not add a parallel PIN/password login.
- The manager is the Workpeg business owner who initializes and owns the demo
  tables. Guides and drivers are Workpeg members; the manager assigns each
  tour to their Workpeg account.
  Visitors are Workpeg guests.
- The signed-in Workpeg identity supplies the email used to look up a
  manager-maintained role mapping. Guides and drivers are assigned separately
  by the manager.
- Visitors can read the is_public catalogue and submit requests to a write-only
  table. They cannot read their request history in this demo.
- Role-specific screens are not a security boundary. The current schedule
  filters are UI-level only: Workpeg's `740` tours-table permission allows all
  business staff to read all tour rows. The manager-only booking table uses
  `700`, and visitor requests use `702` (owner read/write, guests write-only,
  business staff have no access). Verify table permissions in a Workpeg
  development business before using any real personal data.
- Separate browser profiles can demonstrate each account independently.

Workpeg's business membership and table permissions are not a substitute for row-level role filtering. Before production, verify that each staff role's table permissions and every page query enforce these boundaries. In particular, do not grant broad table read access to guests if the table contains visitor personal data.

## 3. Functional requirements

### Manager
- Create a tour with title, date, start time, meeting point, price, capacity, assigned guide and assigned driver.
- Prevent assigning the same guide or driver to overlapping tours. The current starter checks same-day clashes; this is intentionally conservative and should be upgraded to time/duration overlap checks when duration is captured.
- View bookings, seats sold/remaining and payment status.
- Confirm a payment only after checking the payment provider or verified receipt. A manual status toggle is not proof of payment.
- View all tours and assignments.

### Visitor
- Browse only published, bookable future tours and see description, duration, itinerary, inclusions/exclusions, meeting point, price, available seats and cancellation terms.
- Select ticket quantity and enter name, phone and email (email is recommended for sending confirmation).
- Receive a booking reference and ticket/QR code after the booking is safely created.
- Pay through a supported provider; handle success, failure, cancellation, duplicate callbacks and refunds.

### Tour guide
- View only assigned tours, with the date/time, meeting point, itinerary/brief and headcount.
- Access the minimum visitor list required to check in guests.
- Add operational notes (for example, a route change or accessibility arrangement).

### Driver
- View only assigned tours, with date/time, pickup point, destination/route, vehicle assignment and passenger headcount.
- Do not expose visitor phone numbers, payment records or other unnecessary personal data.

## 4. MVP scope and status

| Capability | In supplied project | Status / action |
|---|---|---|
| Workpeg Scaffold, business routing and navigation | Yes | Present |
| Tour creation and guide/driver assignment | Yes | Managers assign Workpeg account emails; same-day assignment clash check only |
| Staff booking entry | Yes | Manager-only table; capacity checked in UI, requires server-side atomic enforcement for concurrent requests |
| Payment status | Basic paid flag / manager confirmation | Manual tracking only; not payment gateway integration |
| Guide/driver schedule | Yes | Assigned-email filtering is UI-level only; all business staff can read the tours table |
| Guide notes | Yes | Present; the guide UI is limited, but the notes table permission is not role-specific |
| Visitor is_public tour catalogue | Yes | Workpeg guest portal reads the is_public catalogue |
| Visitor booking request | Partial | Guest submits a pending request to a `702` write-only table; it is not a reservation and does not change capacity |
| Visitor self-service checkout | No | Build a server-side reservation and booking API |
| Online payment | No | Integrate a provider available in the deployment country; verify webhooks server-side |
| Ticket QR/validation | No | Generate unique ticket token and add check-in workflow |
| Tour itinerary, duration, destination, inclusions | Not yet in current tour form/table | Add fields to a new schema or perform an explicitly approved migration; do not silently alter an existing business table |
| Notifications | No | Add email/SMS provider and consent/opt-out handling |
| Vehicle/driver assignment detail | Driver email only | Add vehicle, registration and pickup/route details |
| Reporting and audit log | No | Add sales/occupancy report and immutable event log |

## 5. Recommended Workpeg data model

Create tables from an explicit manager-triggered setup/migration step. Never delete or change a table with existing business data without owner approval.

### `tours`
- `title` (text, required)
- `description` (text)
- `date` (text/date)
- `start_time` (text/time)
- `end_time` or `duration_minutes` (number)
- `meeting_point` (text, required)
- `destination` (text)
- `itinerary` (text)
- `price` (currency/number, integer minor units or agreed currency convention)
- `currency` (text; explicitly configure for deployment)
- `capacity` (number, required)
- `guide_email` (text)
- `driver_email` (text)
- `vehicle` (text)
- `status` (text: draft/published/cancelled/completed)
- `cancellation_policy` (text)

### `bookings`
- `booking_reference` (text, unique)
- `tour_id` (text/uuid)
- `visitor_name` (text)
- `visitor_phone` (text)
- `visitor_email` (text)
- `ticket_quantity` (number)
- `total_amount` (number/currency)
- `currency` (text)
- `booking_status` (text: pending/confirmed/cancelled/checked_in/refunded)
- `payment_status` (text: unpaid/pending/paid/failed/refunded)
- `payment_provider_reference` (text)
- `created_at` (datetime)

### `tour_notes`
- `tour_id`, `note`, `author`, `created_at`, `visibility` (team/manager)

### `ticket_checkins` (later MVP increment)
- `booking_reference`, `ticket_token`, `checked_in_at`, `checked_in_by`

### `audit_events` (production hardening)
- `actor`, `action`, `entity_type`, `entity_id`, `timestamp`, `metadata`

## 6. Core workflows

### Tour publishing
1. Manager creates a draft tour and supplies the operational details.
2. System validates capacity, price, dates and staff assignment conflicts.
3. Manager publishes the tour.
4. Published tour appears in the visitor catalogue.

### Booking and payment
1. Visitor selects a published tour and quantity.
2. Server rechecks tour status, date and remaining capacity.
3. Server creates a short-lived pending booking or reservation hold.
4. Visitor completes payment with the provider.
5. Server verifies the provider callback/webhook signature and amount, then marks the booking paid/confirmed exactly once.
6. System issues ticket reference/QR and sends confirmation.
7. Expired unpaid holds release capacity. Cancellation/refund follows the configured policy.

### Dispatch
1. Manager assigns guide and driver to the tour.
2. Guide sees the tour brief and permitted visitor information.
3. Driver sees pickup details and passenger count only.
4. Guide/manager can add notes; material changes should notify affected staff.

## 7. Critical technical requirements

- **Single source of truth:** the Workpeg tables should be the canonical store for the Workpeg staff app. The supplied `function/app` SQLite example is a separate local prototype and is not wired to the UI pages. Do not deploy it as if it were already the same database.
- **Capacity safety:** availability must be checked and reserved atomically on the server. A client-side read-then-write check can oversell when two visitors book concurrently.
- **Payments:** never trust a browser redirect or visitor-submitted `paid=true`. Verify provider webhooks server-side, validate amount/currency/reference, make processing idempotent and store provider transaction IDs.
- **Authentication:** use Workpeg's Scaffold sign-in for staff. Do not implement a parallel PIN login in the browser. The SQLite sample's demo credentials and HMAC token are development-only and must not be used as production authentication.
- **Authorization:** enforce role and assignment checks on every server-side operation, not only by hiding UI buttons. Keep drivers from reading guest personal data.
- **Privacy:** collect only necessary visitor information, restrict access, define retention/deletion rules and obtain consent for notifications.
- **Secrets:** keep API keys and webhook secrets in server-side environment configuration. Never put them in UI code or the Workpeg manifest.
- **Data migration:** table schema changes require a planned, backed-up migration and owner approval. Do not alter an existing table implicitly.
- **Time:** store tour date/time with a documented timezone policy. Display local tour time and handle daylight/timezone conversion consistently.

## 8. Acceptance criteria for the MVP

1. A manager can create a tour and assign one guide and one driver.
2. Invalid capacity/price/date values are rejected.
3. Staff can record a booking and the remaining seat count is correct.
4. A guide sees only tours assigned to their account and can add a note.
5. A driver sees only tours assigned to their account and sees passenger headcount, not visitor contact details.
6. Manager can inspect bookings and payment status.
7. Every data page has loading, empty/not-configured, error and no-access handling.
8. Concurrent booking tests prove that total confirmed/reserved tickets never exceed capacity.
9. Payment tests cover success, failure, duplicate webhook, wrong amount, refund and timeout.
10. A visitor cannot access another visitor's booking or staff-only data.
11. Manager, guide, driver and visitor each use a separate Workpeg account in
    the same business and see only their role-appropriate portal and data.

## 9. Explicit out-of-scope items for the first staff-peg release

- Dynamic pricing, coupons and multi-currency settlement.
- Multi-operator marketplace and cross-business booking.
- Complex route optimization / GPS tracking.
- Native mobile applications.
- Automated refunds unless the selected payment provider and policy are implemented.

## 10. Open decisions before is_public launch

- Which payment provider and merchant account will be used?
- Which currency and tax/receipt rules apply?
- Which is_public domain or Workpeg-supported is_public entry mechanism will host visitor discovery and checkout?
- Are guides/drivers Workpeg business members, and what exact table permissions can be assigned to them?
- What cancellation, no-show and refund policy applies?
- Are email, SMS or both required for ticket delivery?
