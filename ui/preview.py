"""Local SQLite-backed demo UI; separate from the authenticated Workpeg app."""
from workpeg.ui import (
    App, State, Padding, Column, Row, Spacer, Text, Button, Container,
    Table, TableHeader, TableRow, TableCell, Input, TextInput, TextArea, Select,
    Modal, Link, Tag, geo, http, set_interval, toast,
)

API_URL = "http://127.0.0.1:8765/api"


class PreviewPage(App):
    username = State("manager@example.test")
    pin = State("1111")
    token = State("")
    role = State("")
    tours = State([])
    schedule = State([])
    visitor_bookings = State([])
    tour_options = State([])
    booking_tour = State("")
    visitor_name = State("")
    visitor_phone = State("")
    ticket_quantity = State("1")
    tour_title = State("")
    tour_date = State("")
    tour_time = State("")
    meeting_point = State("")
    tour_price = State("2500")
    tour_capacity = State("12")
    guide = State("guide@example.test")
    driver = State("driver@example.test")
    busy = State(False)
    error = State("")
    message = State("")
    # Manager controls: edit, cancel and delete.
    edit_id = State("")
    cancel_id = State("")
    cancel_title = State("")
    cancel_reason = State("")
    delete_id = State("")
    delete_title = State("")
    pin_lat = State("")
    pin_lng = State("")
    # Notifications for the signed-in account.
    notifications = State([])
    unread = State(0)
    # Live location sharing.
    sharing_tour = State("")
    last_fix = State("")
    locating = State(False)
    ticker = State(None)

    async def on_mount(self):
        self.ticker = set_interval(self.tick, 60000)
        await self.load_data()

    def set_username(self, value):
        self.username = value

    def set_pin(self, value):
        self.pin = value

    def set_booking_tour(self, value):
        self.booking_tour = value

    def set_visitor_name(self, value):
        self.visitor_name = value

    def set_visitor_phone(self, value):
        self.visitor_phone = value

    def set_ticket_quantity(self, value):
        self.ticket_quantity = value

    def set_tour_title(self, value):
        self.tour_title = value

    def set_tour_date(self, value):
        self.tour_date = value

    def set_tour_time(self, value):
        self.tour_time = value

    def set_meeting_point(self, value):
        self.meeting_point = value

    def set_tour_price(self, value):
        self.tour_price = value

    def set_tour_capacity(self, value):
        self.tour_capacity = value

    def set_guide(self, value):
        self.guide = value

    def set_driver(self, value):
        self.driver = value

    def set_pin_lat(self, value):
        self.pin_lat = value

    def set_pin_lng(self, value):
        self.pin_lng = value

    def set_cancel_reason(self, value):
        self.cancel_reason = value

    async def login(self):
        if self.busy:
            return
        self.busy = True
        self.error = ""
        try:
            result = await http.post(API_URL, {
                "action": "login",
                "name": self.username,
                "pin": self.pin,
            })
            self.token = result["data"]["token"]
            self.role = result["data"]["role"]
            self.message = f"Signed in as {self.username} ({self.role})"
            await self.load_data()
        except Exception as e:
            self.error = e.message
        self.busy = False

    def logout(self):
        self.token = ""
        self.role = ""
        self.schedule = []
        self.visitor_bookings = []
        self.notifications = []
        self.unread = 0
        self.sharing_tour = ""
        self.message = "Signed out of the local demo"

    async def refresh(self):
        if self.busy:
            return
        self.busy = True
        await self.load_data()
        self.busy = False

    async def load_data(self):
        try:
            result = await http.post(API_URL, {"action": "list_tours"})
            self.tours = result["data"]
            self.tour_options = [
                {
                    "value": f"{tour['id']}",
                    "label": f"{tour['title']} - {tour['date']}",
                }
                for tour in self.tours
            ]
            if len(self.tour_options) > 0 and self.booking_tour == "":
                self.booking_tour = self.tour_options[0]["value"]
            if self.token != "":
                if self.role in ("manager", "guide", "driver"):
                    result = await http.post(
                        API_URL, {"action": "schedule"}, auth=self.token
                    )
                    tours = result["data"]
                    for tour in tours:
                        where = await http.post(
                            API_URL,
                            {"action": "get_tour_location", "tour_id": tour["id"]},
                            auth=self.token,
                        )
                        tour["live"] = [
                            f"{p['role']} {p['user_email']} at {p['lat']}, {p['lng']} ({p['updated_at']} UTC)"
                            for p in where["data"].get("staff", [])
                        ]
                        tour["map"] = (
                            f"https://www.google.com/maps/search/?api=1&query={tour['lat']},{tour['lng']}"
                            if tour.get("lat") is not None else ""
                        )
                    self.schedule = tours
                else:
                    self.schedule = []
                if self.role == "visitor":
                    result = await http.post(
                        API_URL, {"action": "list_my_bookings"}, auth=self.token
                    )
                    self.visitor_bookings = result["data"]
                else:
                    self.visitor_bookings = []
                result = await http.post(
                    API_URL, {"action": "list_notifications"}, auth=self.token
                )
                previous = self.unread
                self.notifications = result["data"]["items"]
                self.unread = result["data"]["unread"]
                if self.unread > previous and len(self.notifications) > 0:
                    toast(f"New notification: {self.notifications[0]['message']}", kind="info")
            self.error = ""
        except Exception as e:
            self.error = e.message

    async def create_tour(self):
        if self.busy:
            return
        self.busy = True
        self.error = ""
        try:
            if self.edit_id != "":
                result = await http.post(
                    API_URL,
                    {
                        "action": "update_tour",
                        "tour_id": self.edit_id,
                        "title": self.tour_title,
                        "date": self.tour_date,
                        "time": self.tour_time,
                        "meeting_point": self.meeting_point,
                        "price": self.tour_price,
                        "capacity": self.tour_capacity,
                        "guide": self.guide,
                        "driver": self.driver,
                        "lat": self.pin_lat,
                        "lng": self.pin_lng,
                    },
                    auth=self.token,
                )
                self.message = f"Tour {self.edit_id} updated; the guide, driver and visitors were notified"
                self.clear_form()
                await self.load_data()
                self.busy = False
                return
            result = await http.post(
                API_URL,
                {
                    "action": "create_tour",
                    "title": self.tour_title,
                    "date": self.tour_date,
                    "time": self.tour_time,
                    "meeting_point": self.meeting_point,
                    "price": self.tour_price,
                    "capacity": self.tour_capacity,
                    "guide": self.guide,
                    "driver": self.driver,
                    "lat": self.pin_lat,
                    "lng": self.pin_lng,
                },
                auth=self.token,
            )
            self.message = f"Tour {result['data']['tour_id']} created; the guide and driver were notified"
            self.clear_form()
            await self.load_data()
        except Exception as e:
            self.error = e.message
        self.busy = False

    def clear_form(self):
        self.edit_id = ""
        self.tour_title = ""
        self.tour_date = ""
        self.tour_time = ""
        self.meeting_point = ""
        self.pin_lat = ""
        self.pin_lng = ""

    def start_edit(self, tour):
        self.edit_id = f"{tour['id']}"
        self.tour_title = tour["title"]
        self.tour_date = tour["date"]
        self.tour_time = tour["time"]
        self.meeting_point = tour["meeting_point"]
        self.tour_price = f"{tour['price']}"
        self.tour_capacity = f"{tour['capacity']}"
        self.guide = tour["guide"]
        self.driver = tour["driver"]
        self.pin_lat = f"{tour['lat']}" if tour.get("lat") is not None else ""
        self.pin_lng = f"{tour['lng']}" if tour.get("lng") is not None else ""
        self.message = f"Editing {tour['title']}: change the form below and save"

    def open_cancel(self, tour):
        self.cancel_id = f"{tour['id']}"
        self.cancel_title = tour["title"]
        self.cancel_reason = ""

    def close_cancel(self):
        self.cancel_id = ""

    async def confirm_cancel(self):
        if self.busy or self.cancel_id == "":
            return
        self.busy = True
        try:
            await http.post(API_URL, {
                "action": "cancel_tour",
                "tour_id": self.cancel_id,
                "reason": self.cancel_reason,
            }, auth=self.token)
            self.message = f"{self.cancel_title} canceled; everyone involved was notified"
            self.cancel_id = ""
            await self.load_data()
        except Exception as e:
            toast(e.message, kind="danger")
        self.busy = False

    def open_delete(self, tour):
        self.delete_id = f"{tour['id']}"
        self.delete_title = tour["title"]

    def close_delete(self):
        self.delete_id = ""

    async def confirm_delete(self):
        if self.busy or self.delete_id == "":
            return
        self.busy = True
        try:
            await http.post(API_URL, {
                "action": "delete_tour",
                "tour_id": self.delete_id,
            }, auth=self.token)
            self.message = f"{self.delete_title} deleted; everyone involved was notified"
            self.delete_id = ""
            await self.load_data()
        except Exception as e:
            toast(e.message, kind="danger")
        self.busy = False

    async def mark_read(self):
        if self.busy:
            return
        self.busy = True
        try:
            await http.post(API_URL, {"action": "mark_notifications_read"},
                            auth=self.token)
            self.unread = 0
            await self.load_data()
        except Exception as e:
            toast(e.message, kind="danger")
        self.busy = False

    # Geolocation: pin the meeting point, or share a live position.
    def use_my_location(self):
        self.sharing_tour = ""
        self.locating = True
        geo.current(on_result=self.pinned, on_error=self.locate_failed)

    def pinned(self, pos):
        self.locating = False
        self.pin_lat = f"{pos['latitude']}"
        self.pin_lng = f"{pos['longitude']}"

    def start_sharing(self, tour_id):
        self.sharing_tour = f"{tour_id}"
        self.last_fix = ""
        self.locating = True
        geo.current(on_result=self.located, on_error=self.locate_failed)

    def stop_sharing(self):
        self.sharing_tour = ""

    def tick(self):
        if self.sharing_tour != "" and not self.locating:
            self.locating = True
            geo.current(on_result=self.located, on_error=self.locate_failed)

    async def located(self, pos):
        self.locating = False
        if self.sharing_tour == "":
            return
        try:
            await http.post(API_URL, {
                "action": "update_location",
                "tour_id": self.sharing_tour,
                "lat": pos["latitude"],
                "lng": pos["longitude"],
                "accuracy": pos["accuracy"],
            }, auth=self.token)
            self.last_fix = f"{pos['latitude']}, {pos['longitude']}"
        except Exception as e:
            self.sharing_tour = ""
            toast(e.message, kind="danger")

    def locate_failed(self, message):
        self.locating = False
        self.sharing_tour = ""
        toast(f"Could not read your location: {message}", kind="danger")

    async def reserve_ticket(self):
        if self.busy:
            return
        if self.booking_tour == "":
            self.error = "Create or select a tour first"
            return
        self.busy = True
        self.error = ""
        try:
            result = await http.post(API_URL, {
                "action": "buy_ticket",
                "tour_id": self.booking_tour,
                "qty": self.ticket_quantity,
                "name": self.visitor_name,
                "phone": self.visitor_phone,
            }, auth=self.token)
            self.message = (
                f"Reservation {result['data']['code']} saved; "
                f"total {result['data']['total']}"
            )
            self.visitor_name = ""
            self.visitor_phone = ""
            await self.load_data()
        except Exception as e:
            self.error = e.message
        self.busy = False

    def build(self):
        return Padding(
            Column(
                Column(
                    Text("TourPeg local demo", variant="title", heading=1),
                    Text(
                        "Sample SQLite data only - separate from Workpeg business data",
                        variant="muted",
                    ),
                    gap=8,
                ),
                Text(self.error, tone="danger", visible=self.error != ""),
                Text(self.message, tone="success", visible=self.message != ""),
                self.content(),
                gap=24,
            ),
            all=24,
        )

    def content(self):
        if self.token == "":
            return self.login_panel()
        else:
            return self.workspace()

    def login_panel(self):
        return Container(
            Column(
                Text("Sign in to the local demo", variant="heading"),
                Text(
                    "Demo accounts: manager@example.test / 1111, "
                    "guide@example.test / 2222, driver@example.test / 3333, "
                    "visitor@example.test / 4444",
                     variant="muted"),
                Input(TextInput(value=self.username, on_change=self.set_username),
                      label="Account email"),
                Input(TextInput(value=self.pin, on_change=self.set_pin,
                                type="password"),
                      label="PIN"),
                Button(
                    "Signing in..." if self.busy else "Sign in",
                    on_click=self.login,
                    disabled=self.busy,
                ),
                gap=16,
            ),
            variant="card",
            padding=24,
        )

    def workspace(self):
        if self.role == "manager":
            return Column(
                self.session_bar(),
                self.notifications_card(),
                self.manager_tours(),
                self.manager_tools(),
                self.schedule_cards(),
                Modal(self.cancel_panel(), open=self.cancel_id != "",
                      on_close=self.close_cancel, title="Cancel this tour?"),
                Modal(self.delete_panel(), open=self.delete_id != "",
                      on_close=self.close_delete, title="Delete this tour?"),
                gap=24,
            )
        elif self.role == "visitor":
            return Column(
                self.session_bar(),
                self.sharing_bar(),
                self.notifications_card(),
                self.tours_table(),
                self.booking_form(),
                self.visitor_bookings_view(),
                gap=24,
            )
        else:
            return Column(
                self.session_bar(),
                self.sharing_bar(),
                self.notifications_card(),
                self.schedule_cards(),
                gap=24,
            )

    def sharing_bar(self):
        return Container(
            Row(
                Text(f"Sharing your location for tour {self.sharing_tour}. Last: {self.last_fix}",
                     weight="medium"),
                Spacer(),
                Button("Stop sharing", variant="outline-gray", on_click=self.stop_sharing),
                align="center", gap=8,
            ),
            variant="card", padding=16, visible=self.sharing_tour != "",
        )

    def notifications_card(self):
        return Container(
            Column(
                Row(
                    Text(f"Notifications ({self.unread} new)", variant="heading"),
                    Spacer(),
                    Button("Mark all read", variant="outline-gray", size="sm",
                           on_click=self.mark_read, visible=self.role != "manager"),
                    align="center",
                ),
                Text("No notifications yet.", variant="muted",
                     visible=len(self.notifications) == 0),
                *[Column(
                    Text(f"{n['action']}: {n['tour_title']}", weight="medium"),
                    Text(n["message"]),
                    Text(f"{n['created_at']} UTC" + (f" to {n['recipient']}" if self.role == "manager" else ""),
                         variant="caption"),
                    gap=2,
                ) for n in self.notifications[:15]],
                gap=12,
            ),
            variant="card",
            padding=24,
        )

    def manager_tours(self):
        return Container(
            Column(
                Text("All tours", variant="heading"),
                Table(
                    TableHeader(
                        TableCell(title="Tour"),
                        TableCell(title="When"),
                        TableCell(title="Guide / driver"),
                        TableCell(title="Status"),
                        TableCell(title="Actions"),
                    ),
                    *[TableRow(
                        TableCell(Text(tour["title"], weight="medium")),
                        TableCell(Text(f"{tour['date']} {tour['time']}")),
                        TableCell(Text(f"{tour['guide']} / {tour['driver']}")),
                        TableCell(Text(tour["status"] if tour["cancel_reason"] == "" else f"{tour['status']}: {tour['cancel_reason']}")),
                        TableCell(Row(
                            Button("Edit", variant="outline-gray", size="sm",
                                   visible=tour["status"] != "canceled",
                                   on_click=lambda: self.start_edit(tour)),
                            Button("Cancel", variant="outline-gray", size="sm",
                                   visible=tour["status"] != "canceled",
                                   on_click=lambda: self.open_cancel(tour)),
                            Button("Delete", variant="outline-gray", size="sm",
                                   on_click=lambda: self.open_delete(tour)),
                            gap=4,
                        )),
                    ) for tour in self.schedule],
                ),
                gap=16,
            ),
            variant="card",
            padding=24,
        )

    def cancel_panel(self):
        return Column(
            Text(f"{self.cancel_title} will be marked canceled and its tickets too.",
                 variant="muted"),
            Input(TextArea(value=self.cancel_reason, on_change=self.set_cancel_reason,
                           rows=3),
                  label="Reason (sent to the guide, driver and visitors)"),
            Row(Spacer(),
                Button("Keep tour", variant="outline-gray", on_click=self.close_cancel),
                Button("Cancel tour", error=True, on_click=self.confirm_cancel),
                gap=8),
            gap=16,
        )

    def delete_panel(self):
        return Column(
            Text(f"{self.delete_title} and its tickets will be removed for good. Everyone involved is notified first. This cannot be undone.",
                 variant="muted"),
            Row(Spacer(),
                Button("Keep tour", variant="outline-gray", on_click=self.close_delete),
                Button("Delete tour", error=True, on_click=self.confirm_delete),
                gap=8),
            gap=16,
        )

    def session_bar(self):
        return Row(
            Text(f"Signed in as {self.username} ({self.role})",
                 weight="semibold"),
            Spacer(),
            Button("Refresh", variant="outline-gray", on_click=self.refresh,
                   disabled=self.busy),
            Button("Sign out", variant="outline-gray", on_click=self.logout),
            align="center",
            gap=8,
        )

    def tours_table(self):
        return Container(
            Column(
                Text("Bookable tours", variant="heading"),
                Table(
                    TableHeader(
                        TableCell(title="Tour"),
                        TableCell(title="When"),
                        TableCell(title="Meet at"),
                        TableCell(title="Price"),
                        TableCell(title="Seats left"),
                        TableCell(title="Status"),
                    ),
                    *[TableRow(
                        TableCell(Text(tour["title"], weight="medium")),
                        TableCell(Text(f"{tour['date']} {tour['time']}")),
                        TableCell(Text(tour["meeting_point"])),
                        TableCell(Text(f"{tour['price']}")),
                        TableCell(Text(f"{tour['seats_left']}")),
                        TableCell(Text(tour["status"] if tour["cancel_reason"] == "" else f"Canceled: {tour['cancel_reason']}")),
                    ) for tour in self.tours],
                ),
                gap=16,
            ),
            variant="card",
            padding=24,
        )

    def manager_tools(self):
        return Container(
            Column(
                Text("Edit tour" if self.edit_id != "" else "Create a tour", variant="heading"),
                Input(TextInput(value=self.tour_title,
                                on_change=self.set_tour_title),
                      label="Tour name"),
                Input(TextInput(value=self.tour_date,
                                on_change=self.set_tour_date,
                                placeholder="YYYY-MM-DD"),
                      label="Date"),
                Input(TextInput(value=self.tour_time,
                                on_change=self.set_tour_time,
                                placeholder="HH:MM"),
                      label="Start time"),
                Input(TextInput(value=self.meeting_point,
                                on_change=self.set_meeting_point),
                      label="Meeting point"),
                Row(
                    Input(TextInput(value=self.tour_price,
                                    on_change=self.set_tour_price,
                                    type="number"),
                          label="Price"),
                    Input(TextInput(value=self.tour_capacity,
                                    on_change=self.set_tour_capacity,
                                    type="number"),
                          label="Capacity"),
                    gap=16,
                ),
                Row(
                    Input(TextInput(value=self.guide, on_change=self.set_guide),
                          label="Guide account email"),
                    Input(TextInput(value=self.driver, on_change=self.set_driver),
                          label="Driver account email"),
                    gap=16,
                ),
                Row(
                    Input(TextInput(value=self.pin_lat, on_change=self.set_pin_lat),
                          label="Meeting point latitude (optional)"),
                    Input(TextInput(value=self.pin_lng, on_change=self.set_pin_lng),
                          label="Meeting point longitude (optional)"),
                    gap=16,
                ),
                Row(
                    Button("Use my current location", variant="outline-gray",
                           on_click=self.use_my_location),
                    Button("Save changes" if self.edit_id != "" else "Create tour",
                           on_click=self.create_tour, disabled=self.busy),
                    Button("Stop editing", variant="outline-gray",
                           on_click=self.clear_form, visible=self.edit_id != ""),
                    gap=8,
                ),
                gap=16,
            ),
            variant="card",
            padding=24,
        )

    def booking_form(self):
        if len(self.tours) == 0:
            return Text("Create a tour before making a demo reservation.",
                        variant="muted")
        else:
            return Container(
                Column(
                    Text("Reserve tickets", variant="heading"),
                    Select(options=self.tour_options, value=self.booking_tour,
                           on_change=self.set_booking_tour, label="Tour"),
                    Input(TextInput(value=self.visitor_name,
                                    on_change=self.set_visitor_name),
                          label="Visitor name"),
                    Input(TextInput(value=self.visitor_phone,
                                    on_change=self.set_visitor_phone),
                          label="Phone"),
                    Input(TextInput(value=self.ticket_quantity,
                                    on_change=self.set_ticket_quantity,
                                    type="number"),
                          label="Seats"),
                    Button("Reserve tickets", on_click=self.reserve_ticket,
                           disabled=self.busy),
                    gap=16,
                ),
                variant="card",
                padding=24,
            )

    def visitor_bookings_view(self):
        return Container(
            Column(
                Text("My bookings", variant="heading"),
                Text(
                    "Only bookings created by this account are returned by the server.",
                    variant="muted",
                ),
                Table(
                    TableHeader(
                        TableCell(title="Reference"),
                        TableCell(title="Tour"),
                        TableCell(title="When"),
                        TableCell(title="Seats"),
                        TableCell(title="Status"),
                        TableCell(title="Location"),
                    ),
                    *[TableRow(
                        TableCell(Text(row["code"], weight="medium")),
                        TableCell(Text(row["title"])),
                        TableCell(Text(f"{row['date']} {row['time']}")),
                        TableCell(Text(f"{row['qty']}")),
                        TableCell(Text(row["status"] if row["tour_status"] != "canceled" else f"Tour canceled: {row['cancel_reason']}")),
                        TableCell(Row(
                            Link("Directions",
                                 href=f"https://www.google.com/maps/dir/?api=1&destination={row['lat']},{row['lng']}",
                                 target="_blank", visible=row["lat"] is not None),
                            Button("Share my location", variant="outline-gray", size="sm",
                                   visible=row["tour_status"] != "canceled",
                                   on_click=lambda: self.start_sharing(row["tour_id"])),
                            gap=8,
                        )),
                    ) for row in self.visitor_bookings],
                ),
                Text(
                    "No bookings for this account yet.",
                    variant="muted",
                    visible=len(self.visitor_bookings) == 0,
                ),
                gap=16,
            ),
            variant="card",
            padding=24,
        )

    def schedule_cards(self):
        if len(self.schedule) == 0:
            return Container(
                Text("No tours are assigned to this account yet.",
                     variant="muted"),
                variant="card",
                padding=24,
            )
        else:
            return Column(
                Text("My schedule", variant="heading"),
                *[self.schedule_card(tour) for tour in self.schedule],
                gap=16,
            )

    def schedule_card(self, tour):
        if self.role == "driver":
            return Container(
                Column(
                    Text(tour["title"], weight="semibold"),
                    Text(f"{tour['date']} at {tour['time']}"),
                    Text(f"Meet at {tour['meeting_point']}"),
                    Text(f"{tour['passengers']} passengers", variant="muted"),
                    Text(
                        "Guest details are restricted for drivers.",
                        variant="muted",
                    ),
                    self.tour_extras(tour),
                    gap=8,
                ),
                variant="card",
                padding=24,
            )
        else:
            return Container(
                Column(
                    Text(tour["title"], weight="semibold"),
                    Text(f"{tour['date']} at {tour['time']}"),
                    Text(f"Meet at {tour['meeting_point']}"),
                    Text(f"{tour['passengers']} passengers", variant="muted"),
                    Column(*[
                        Text(f"{guest['code']} ({guest['qty']} seats, {guest['status']})")
                        for guest in tour.get("guests", [])
                    ]),
                    self.tour_extras(tour),
                    gap=8,
                ),
                variant="card",
                padding=24,
            )

    def tour_extras(self, tour):
        return Column(
            Text(f"Canceled: {tour['cancel_reason']}", tone="danger", weight="semibold",
                 visible=tour["status"] == "canceled"),
            Link("Meeting point in Maps", href=tour["map"], target="_blank",
                 visible=tour["map"] != ""),
            *[Text(line, variant="caption") for line in tour["live"]],
            Button("Share my location", variant="outline-gray", size="sm",
                   visible=self.role != "manager" and tour["status"] != "canceled"
                   and self.sharing_tour != f"{tour['id']}",
                   on_click=lambda: self.start_sharing(tour["id"])),
            gap=8,
        )
