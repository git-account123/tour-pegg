"""Workpeg guest portal: browse tours, get directions to the meeting point,
read the manager's tour notices (changes and cancellations) and submit
booking requests."""
from workpeg.ui import (
    App, State, Padding, Column, Row, Text, Button, Table, TableHeader,
    TableRow, TableCell, Modal, Form, Field, TextInput, Select, Link, dates,
    on_table_change, set_title, store, toast, user, workpeg, required,
    min_value,
)

from components import (
    EmptyState, ErrorState, LoadingState, NotificationList, PageHeader,
    TourStatusTag,
)

LIMIT = 500


class VisitorPage(App):
    catalog_table = State("")
    requests_table = State("")
    tours = State([])
    options = State([])
    loading = State(True)
    error = State("")
    allowed = State(False)
    adding = State(False)
    busy = State(False)
    tour_id = State("")
    name = State("")
    phone = State("")
    seats = State("1")
    reference = State("")
    notices = State([])
    notice_count = State(-1)

    async def on_mount(self):
        store.page_title = "Visitor portal"
        set_title("Visitor portal")
        self.name = user.name
        on_table_change(self.changed)
        try:
            staff_tables = await workpeg.get_tables("staff_roles")
            self.allowed = len(staff_tables) == 0
            if self.allowed:
                await self.load()
            else:
                self.loading = False
        except Exception as e:
            self.error = e.message
            self.loading = False

    async def changed(self, event):
        if self.allowed:
            await self.load()

    async def load(self):
        try:
            found = await workpeg.get_tables("tour_catalog")
            self.catalog_table = found[0]["uuid"] if len(found) > 0 else ""
            if self.catalog_table == "":
                self.error = "Ask the manager to set up the visitor portal."
                self.loading = False
                return

            rows = await workpeg.get_rows(self.catalog_table, limit=LIMIT)
            pins = []
            found = await workpeg.get_tables("tour_locations")
            if len(found) > 0:
                pins = await workpeg.get_rows(found[0]["uuid"], limit=LIMIT)
            self.requests_table = ""
            tours = []
            for row in rows:
                data = row.get("data", {})
                if data.get("kind") == "config":
                    self.requests_table = data.get("requests_table", "")
                elif data.get("kind") == "tour":
                    source = data.get("source_tour_id", "") or ""
                    pin = next((p for p in pins
                                if p["data"].get("tour_id", "") == source), None)
                    directions = ""
                    if pin is not None and source != "":
                        lat = float(pin["data"].get("lat", 0))
                        lng = float(pin["data"].get("lng", 0))
                        # Maps starts the route from the visitor's own location.
                        directions = f"https://www.google.com/maps/dir/?api=1&destination={lat},{lng}"
                    status = data.get("status", "") or "active"
                    reason = data.get("cancel_reason", "") or ""
                    tours.append({
                        "id": row["id"],
                        "data": data,
                        "status": status,
                        "reason": f"Canceled: {reason}" if status == "canceled" and reason != "" else "",
                        "directions": directions,
                    })
            self.tours = tours
            await self.load_notices()

            self.options = [
                {
                    "value": str(row["id"]),
                    "label": (
                        f"{row['data'].get('title', 'Tour')} - "
                        f"{row['data'].get('date', '')} "
                        f"{row['data'].get('time', '')}"
                    ),
                }
                for row in self.tours
                if row["status"] != "canceled"
            ]
            self.error = ""
        except Exception as e:
            self.error = e.message
        self.loading = False

    async def load_notices(self):
        found = await workpeg.get_tables("visitor_notices")
        if len(found) == 0:
            self.notices = []
            return
        rows = await workpeg.get_rows(found[0]["uuid"], limit=20)
        items = []
        for r in rows:
            created = r.get("created_at", "") or ""
            when = ""
            if created != "":
                when = dates.format(dates.to_epoch(created[:19], "UTC"), "medium")
            items.append({
                "title": f"{r['data'].get('action', 'update')}: {r['data'].get('tour_title', '')}",
                "message": r["data"].get("message", "") or "",
                "when": when,
                "unread": False,
            })
        if self.notice_count >= 0 and len(items) > self.notice_count and len(items) > 0:
            toast(f"Tour update: {items[0]['message']}", kind="info")
        self.notice_count = len(items)
        self.notices = items

    def open_request(self):
        self.reference = ""
        self.tour_id = ""
        self.phone = ""
        self.seats = "1"
        self.adding = True

    def close_request(self):
        self.adding = False

    def set_tour(self, value):
        self.tour_id = value

    def set_name(self, value):
        self.name = value

    def set_phone(self, value):
        self.phone = value

    def set_seats(self, value):
        self.seats = value

    async def submit_request(self, values):
        if self.busy or not self.allowed:
            return
        if self.requests_table == "":
            toast("The manager has not configured booking requests yet.", kind="danger")
            return
        tour = next(
            (row for row in self.tours if str(row["id"]) == self.tour_id),
            None,
        )
        if tour is None:
            toast("Choose a tour.", kind="danger")
            return
        if tour["status"] == "canceled":
            toast("That tour has been canceled.", kind="danger")
            return

        self.busy = True
        try:
            row = await workpeg.add_row(self.requests_table, {
                "data": {
                    "tour_id": self.tour_id,
                    "tour_title": tour["data"].get("title", ""),
                    "visitor_name": values["name"].strip(),
                    "visitor_email": user.email,
                    "visitor_phone": values["phone"].strip(),
                    "seats": int(values["seats"]),
                    "status": "pending",
                },
                "position": 1000,
            })
            self.reference = str(row["id"])
            self.adding = False
        except Exception as e:
            toast(e.message, kind="danger")
        self.busy = False

    def build(self):
        return Padding(
            Column(
                PageHeader(
                    "Visitor portal",
                    "Browse is_public tours and send a booking request using your Workpeg guest account.",
                    Button(
                        "Request seats",
                        icon="plus",
                        on_click=self.open_request,
                        visible=self.allowed and len(self.tours) > 0,
                    ),
                ),
                Text(
                    "Requests are pending until the manager confirms availability. "
                    "This demo does not take payment.",
                    variant="muted",
                    visible=self.allowed,
                ),
                Text(
                    f"Your request reference is {self.reference}. "
                    "The manager will confirm it.",
                    tone="success",
                    visible=self.reference != "",
                ),
                self.notices_card(),
                self.body(),
                Modal(
                    self.request_form(),
                    open=self.adding,
                    on_close=self.close_request,
                    title="Request a booking",
                ),
                gap=24,
            ),
            all=24,
        )

    def notices_card(self):
        if not self.allowed or self.loading:
            return Text("", visible=False)
        else:
            return NotificationList("Tour updates from the manager",
                                    self.notices, Text(""))

    def body(self):
        if not self.allowed:
            return EmptyState(
                "users",
                "Visitor account required",
                "Sign in to this Workpeg business with the visitor guest account.",
            )
        elif self.loading:
            return LoadingState("Loading is_public tours...")
        elif self.error != "":
            return ErrorState(
                self.error,
                Button("Try again", variant="outline-gray", on_click=self.load),
            )
        elif len(self.tours) == 0:
            return EmptyState(
                "calendar",
                "No tours are published yet",
                "Ask the manager to publish a tour for visitors.",
            )
        else:
            return Table(
                TableHeader(
                    TableCell(title="Tour"),
                    TableCell(title="When"),
                    TableCell(title="Meeting point"),
                    TableCell(title="Price"),
                    TableCell(title="Capacity"),
                    TableCell(title="Status"),
                    TableCell(title="Directions"),
                ),
                *[
                    TableRow(
                        TableCell(Text(row["data"].get("title", ""))),
                        TableCell(Text(
                            f"{row['data'].get('date', '')} "
                            f"{row['data'].get('time', '')}"
                        )),
                        TableCell(Text(row["data"].get("meeting_point", ""))),
                        TableCell(Text(f"{row['data'].get('price', '')}")),
                        TableCell(Text(f"{row['data'].get('capacity', '')}")),
                        TableCell(Column(
                            TourStatusTag(row["status"]),
                            Text(row["reason"], variant="caption",
                                 visible=row["reason"] != ""),
                            gap=4,
                        )),
                        TableCell(Link("Get directions", href=row["directions"],
                                       icon="map-pin", target="_blank",
                                       visible=row["directions"] != "")),
                    )
                    for row in self.tours
                ],
                search="Search is_public tours",
                sortable=True,
            )

    def request_form(self):
        return Form(
            Select(
                options=self.options,
                value=self.tour_id,
                on_change=self.set_tour,
                label="Tour",
            ),
            Field(
                "name",
                TextInput(value=self.name, on_change=self.set_name),
                label="Your name",
                validators=[required],
            ),
            Field(
                "phone",
                TextInput(value=self.phone, on_change=self.set_phone),
                label="Phone",
                validators=[required],
            ),
            Field(
                "seats",
                TextInput(value=self.seats, on_change=self.set_seats, type="number"),
                label="Seats requested",
                validators=[required, min_value(1)],
            ),
            Row(
                Button("Cancel", variant="outline-gray", on_click=self.close_request),
                Button("Send request", kind="submit", disabled=self.busy),
                gap=8,
            ),
            on_submit=self.submit_request,
        )
