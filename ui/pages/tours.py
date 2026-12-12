"""Tours: the owner schedules them, edits, cancels or deletes them, and every
change is sent as a notification to the guide, the driver and the visitors.
Guides and drivers read their tours on My schedule."""
from workpeg.ui import (
    App, State, Padding, Column, Row, Spacer, Text, Button, Table,
    TableHeader, TableRow, TableCell, Modal, Form, Field, TextInput, TextArea,
    Input, DateInput, TimeInput, Select, on_table_change, set_title, store,
    toast, user, workpeg, geo, required, email, min_value,
)

from components import (
    EmptyState, ErrorState, LoadingState, PageHeader, TourStatusTag,
)

TABLE_NAMESPACE = "tours"
LIMIT = 500
PAGE = 100


class ToursPage(App):
    table = State("")
    roles_table = State("")
    catalog_table = State("")
    counts_table = State("")
    requests_table = State("")
    notices_table = State("")
    visitor_notices_table = State("")
    places_table = State("")
    live_table = State("")
    needs_upgrade = State(False)
    rows = State([])
    shown = State([])
    row_limit = State(PAGE)
    more = State(False)
    mine = State(False)
    loading = State(True)
    error = State("")
    busy = State(False)
    is_manager = State(False)
    adding = State(False)
    assigning_staff = State(False)
    title = State("")
    day = State(None)
    start = State(None)
    place = State("")
    price = State("")
    capacity = State("")
    guide = State("")
    driver = State("")
    staff_email = State("")
    staff_role = State("guide")
    # Meeting-point pin, typed in or read from this device's GPS.
    pin_lat = State("")
    pin_lng = State("")
    pin_note = State("")
    locating = State(False)
    # Edit, cancel and delete: the tour being acted on.
    editing = State(False)
    canceling = State(False)
    deleting = State(False)
    target_id = State("")
    target_title = State("")
    target_sold = State(0)
    cancel_reason = State("")

    async def on_mount(self):
        store.page_title = "Tours"
        set_title("Tours")
        on_table_change(self.changed)
        try:
            await self.resolve_manager()
        except Exception as e:
            self.error = e.message
            self.loading = False
            return
        await self.load()

    async def changed(self, event):
        try:
            await self.resolve_manager()
        except Exception as e:
            self.error = e.message
            self.loading = False
            return
        await self.load()

    async def resolve_manager(self):
        found = await workpeg.get_tables("staff_roles")
        if len(found) > 0:
            self.roles_table = found[0]["uuid"]
            rows = await workpeg.get_rows(self.roles_table, limit=LIMIT)
            manager_registered = any(
                (row.get("data", {}).get("account_email", "") or "").lower()
                == user.email.lower()
                and row.get("data", {}).get("role", "") == "manager"
                for row in rows
            )
            if manager_registered:
                self.is_manager = True
            elif len(rows) == 0:
                self.is_manager = True
            else:
                self.is_manager = False
            return

        found = await workpeg.get_tables(TABLE_NAMESPACE)
        if len(found) > 0:
            self.is_manager = True
            return

        is_is_public_tables = await workpeg.get_tables("tour_catalog")
        self.is_manager = len(is_is_public_tables) == 0

    async def load(self):
        try:
            if not self.is_manager:
                self.loading = False
                return
            if self.table == "":
                tables = await workpeg.get_tables(TABLE_NAMESPACE)
                self.table = tables[0]["uuid"] if len(tables) > 0 else ""
            found = await workpeg.get_tables("tour_catalog")
            self.catalog_table = found[0]["uuid"] if len(found) > 0 else ""
            found = await workpeg.get_tables("tour_counts")
            self.counts_table = found[0]["uuid"] if len(found) > 0 else ""
            found = await workpeg.get_tables("visitor_requests")
            self.requests_table = found[0]["uuid"] if len(found) > 0 else ""
            found = await workpeg.get_tables("staff_notifications")
            self.notices_table = found[0]["uuid"] if len(found) > 0 else ""
            found = await workpeg.get_tables("visitor_notices")
            self.visitor_notices_table = found[0]["uuid"] if len(found) > 0 else ""
            found = await workpeg.get_tables("tour_locations")
            self.places_table = found[0]["uuid"] if len(found) > 0 else ""
            found = await workpeg.get_tables("live_locations")
            self.live_table = found[0]["uuid"] if len(found) > 0 else ""
            if self.table != "":
                info = await workpeg.get_table(self.table)
                columns = info.get("columns", []) or []
                self.needs_upgrade = not any(
                    c.get("id", "") == "status" for c in columns
                )
                self.rows = await workpeg.get_rows(self.table, limit=self.row_limit)
                self.more = len(self.rows) == self.row_limit
                self.apply_filter()
            self.error = ""
        except Exception as e:
            self.error = e.message
        self.loading = False

    async def retry(self):
        self.loading = True
        await self.load()

    async def show_more(self):
        self.row_limit += PAGE
        self.loading = True
        await self.load()

    def apply_filter(self):
        me = user.email.lower()
        self.shown = [r for r in self.rows
                      if not self.mine
                      or (r["data"].get("guide", "") or "").lower() == me
                      or (r["data"].get("driver", "") or "").lower() == me]

    def toggle_mine(self):
        self.mine = not self.mine
        self.apply_filter()

    def filter_button(self):
        if self.mine:
            return Button("Show all tours", variant="outline-gray",
                          on_click=self.toggle_mine)
        else:
            return Button("Show only my tours", variant="outline-gray",
                          on_click=self.toggle_mine)

    # ------------------------------------------------------------------
    # Set-up: every table the manager, staff and visitor portals use.
    # ------------------------------------------------------------------

    async def set_up(self):
        if self.busy:
            return
        if not self.is_manager:
            toast("Sign in with the Workpeg owner or admin account.", kind="danger")
            return
        self.busy = True
        try:
            self.roles_table = await self.ensure_table(
                "staff_roles",
                "Tour staff roles",
                "740",
                [
                    {"id": "account_email", "name": "Workpeg account email", "type": "text", "position": 1000},
                    {"id": "role", "name": "Portal role", "type": "text", "position": 2000},
                ],
            )
            if self.roles_table == "":
                self.busy = False
                return
            role_rows = await workpeg.get_rows(self.roles_table, limit=LIMIT)
            manager_registered = any(
                (row.get("data", {}).get("account_email", "") or "").lower()
                == user.email.lower()
                and row.get("data", {}).get("role", "") == "manager"
                for row in role_rows
            )
            if not manager_registered:
                await workpeg.add_row(self.roles_table, {
                    "data": {"account_email": user.email.lower(), "role": "manager"},
                    "position": 1000,
                })
            self.table = await self.ensure_table(
                TABLE_NAMESPACE,
                "Tours",
                "740",
                [
                    {"id": "title", "name": "Tour", "type": "text", "position": 1000, "required": True},
                    {"id": "date", "name": "Date", "type": "text", "position": 2000},
                    {"id": "time", "name": "Time", "type": "text", "position": 3000},
                    {"id": "place", "name": "Meeting point", "type": "text", "position": 4000},
                    {"id": "price", "name": "Price", "type": "number", "position": 5000},
                    {"id": "capacity", "name": "Seats", "type": "number", "position": 6000},
                    {"id": "guide", "name": "Guide", "type": "text", "position": 7000},
                    {"id": "driver", "name": "Driver", "type": "text", "position": 8000},
                    {"id": "status", "name": "Status", "type": "text", "position": 9000},
                    {"id": "cancel_reason", "name": "Cancellation reason", "type": "text", "position": 10000},
                ],
            )
            if self.table == "":
                self.busy = False
                return
            self.catalog_table = await self.ensure_table(
                "tour_catalog",
                "Public tour catalogue",
                "744",
                [
                    {"id": "kind", "name": "Record type", "type": "text", "position": 1000},
                    {"id": "title", "name": "Tour", "type": "text", "position": 2000},
                    {"id": "date", "name": "Date", "type": "text", "position": 3000},
                    {"id": "time", "name": "Time", "type": "text", "position": 4000},
                    {"id": "meeting_point", "name": "Meeting point", "type": "text", "position": 5000},
                    {"id": "price", "name": "Price", "type": "number", "position": 6000},
                    {"id": "capacity", "name": "Capacity", "type": "number", "position": 7000},
                    {"id": "source_tour_id", "name": "Source tour", "type": "text", "position": 8000},
                    {"id": "requests_table", "name": "Requests table", "type": "text", "position": 9000},
                    {"id": "status", "name": "Status", "type": "text", "position": 10000},
                    {"id": "cancel_reason", "name": "Cancellation reason", "type": "text", "position": 11000},
                ],
            )
            if self.catalog_table == "":
                self.busy = False
                return
            self.counts_table = await self.ensure_table(
                "tour_counts",
                "Tour passenger totals",
                "744",
                [
                    {"id": "tour_id", "name": "Tour ID", "type": "text", "position": 1000},
                    {"id": "seats_sold", "name": "Passengers", "type": "number", "position": 2000},
                ],
            )
            if self.counts_table == "":
                self.busy = False
                return
            self.requests_table = await self.ensure_table(
                "visitor_requests",
                "Visitor booking requests",
                "702",
                [
                    {"id": "tour_id", "name": "Tour ID", "type": "text", "position": 1000},
                    {"id": "tour_title", "name": "Tour", "type": "text", "position": 2000},
                    {"id": "visitor_name", "name": "Visitor", "type": "text", "position": 3000},
                    {"id": "visitor_email", "name": "Email", "type": "text", "position": 4000},
                    {"id": "visitor_phone", "name": "Phone", "type": "text", "position": 5000},
                    {"id": "seats", "name": "Seats", "type": "number", "position": 6000},
                    {"id": "status", "name": "Status", "type": "text", "position": 7000},
                ],
            )
            if self.requests_table == "":
                self.busy = False
                return
            # Staff notifications: one row per guide or driver per change.
            # 760 so a guide or driver can mark their own notices as read.
            self.notices_table = await self.ensure_table(
                "staff_notifications",
                "Staff notifications",
                "760",
                [
                    {"id": "recipient", "name": "Recipient email", "type": "text", "position": 1000, "required": True},
                    {"id": "role", "name": "Recipient role", "type": "text", "position": 2000},
                    {"id": "tour_id", "name": "Tour ID", "type": "text", "position": 3000},
                    {"id": "tour_title", "name": "Tour", "type": "text", "position": 4000},
                    {"id": "action", "name": "Action", "type": "text", "position": 5000},
                    {"id": "message", "name": "Message", "type": "text", "position": 6000},
                    {"id": "by", "name": "Sent by", "type": "text", "position": 7000},
                    {"id": "read", "name": "Read", "type": "boolean", "position": 8000},
                ],
            )
            # Visitor notices: is_public tour news only, never a visitor's
            # name, email or phone, because every guest can read it.
            self.visitor_notices_table = await self.ensure_table(
                "visitor_notices",
                "Visitor tour notices",
                "744",
                [
                    {"id": "tour_id", "name": "Tour ID", "type": "text", "position": 1000, "required": True},
                    {"id": "tour_title", "name": "Tour", "type": "text", "position": 2000},
                    {"id": "action", "name": "Action", "type": "text", "position": 3000},
                    {"id": "message", "name": "Message", "type": "text", "position": 4000},
                ],
            )
            # Meeting-point pins: is_public, so visitors get directions too.
            self.places_table = await self.ensure_table(
                "tour_locations",
                "Tour meeting points",
                "744",
                [
                    {"id": "tour_id", "name": "Tour ID", "type": "text", "position": 1000, "required": True},
                    {"id": "lat", "name": "Latitude", "type": "number", "position": 2000},
                    {"id": "lng", "name": "Longitude", "type": "number", "position": 3000},
                    {"id": "note", "name": "Landmark", "type": "text", "position": 4000},
                ],
            )
            # Live positions shared by the guide and driver during a tour.
            # Staff only: guests cannot read where staff are.
            self.live_table = await self.ensure_table(
                "live_locations",
                "Live staff locations",
                "760",
                [
                    {"id": "tour_id", "name": "Tour ID", "type": "text", "position": 1000, "required": True},
                    {"id": "email", "name": "Account email", "type": "text", "position": 2000},
                    {"id": "name", "name": "Name", "type": "text", "position": 3000},
                    {"id": "role", "name": "Role", "type": "text", "position": 4000},
                    {"id": "lat", "name": "Latitude", "type": "number", "position": 5000},
                    {"id": "lng", "name": "Longitude", "type": "number", "position": 6000},
                    {"id": "accuracy", "name": "Accuracy (m)", "type": "number", "position": 7000},
                ],
            )
            # Tables made before tours could be canceled lack these columns.
            await self.ensure_column(self.table, "status", "Status", 9000)
            await self.ensure_column(self.table, "cancel_reason", "Cancellation reason", 10000)
            await self.ensure_column(self.catalog_table, "status", "Status", 10000)
            await self.ensure_column(self.catalog_table, "cancel_reason", "Cancellation reason", 11000)
            catalog_rows = await workpeg.get_rows(self.catalog_table, limit=LIMIT)
            has_request_config = any(
                row.get("data", {}).get("kind") == "config"
                for row in catalog_rows
            )
            if not has_request_config:
                await workpeg.add_row(self.catalog_table, {
                    "data": {
                        "kind": "config",
                        "requests_table": self.requests_table,
                    },
                    "position": 1000,
                })
            toast("Tables are ready", kind="success")
        except Exception as e:
            toast(e.message, kind="danger")
        self.busy = False
        await self.load()

    async def ensure_table(self, namespace, name, permission, columns):
        found = await workpeg.get_tables(namespace)
        if len(found) > 0:
            return found[0]["uuid"]
        try:
            made = await workpeg.create_table({
                "name": name,
                "namespace": namespace,
                "permission": permission,
                "columns": columns,
            })
            return made["uuid"]
        except Exception as e:
            found = await workpeg.get_tables(namespace)
            if len(found) > 0:
                return found[0]["uuid"]
            toast(e.message, kind="danger")
            return ""

    async def ensure_column(self, uuid, column_id, label, position):
        """Add one text column to a table that already exists.

        The whole column list is sent back, so this is safe whether the
        server merges or replaces the list."""
        if uuid == "":
            return
        info = await workpeg.get_table(uuid)
        columns = info.get("columns", []) or []
        if any(c.get("id", "") == column_id for c in columns):
            return
        updated = [c for c in columns]
        updated.append({"id": column_id, "name": label, "type": "text",
                        "position": position})
        await workpeg.update_table(uuid, {"columns": updated})

    # ------------------------------------------------------------------
    # Staff accounts
    # ------------------------------------------------------------------

    def open_add(self):
        self.title = ""
        self.day = None
        self.start = None
        self.place = ""
        self.price = ""
        self.capacity = ""
        self.guide = ""
        self.driver = ""
        self.pin_lat = ""
        self.pin_lng = ""
        self.pin_note = ""
        self.adding = True

    def open_assign_staff(self):
        self.staff_email = ""
        self.staff_role = "guide"
        self.assigning_staff = True

    def close_assign_staff(self):
        self.assigning_staff = False

    def set_staff_email(self, value):
        self.staff_email = value

    def set_staff_role(self, value):
        self.staff_role = value

    async def assign_staff(self, values):
        if self.busy or not self.is_manager or self.roles_table == "":
            return
        account_email = values["email"].strip().lower()
        if self.staff_role not in ("guide", "driver"):
            toast("Choose guide or driver.", kind="danger")
            return
        self.busy = True
        try:
            rows = await workpeg.get_rows(self.roles_table, limit=LIMIT)
            if any(
                (row.get("data", {}).get("account_email", "") or "").lower()
                == account_email
                for row in rows
            ):
                toast("That Workpeg account already has a portal role.", kind="danger")
            else:
                top = rows[0]["position"] if len(rows) > 0 else 0
                await workpeg.add_row(self.roles_table, {
                    "data": {
                        "account_email": account_email,
                        "role": self.staff_role,
                    },
                    "position": top + 1000,
                })
                self.assigning_staff = False
                toast("Workpeg account assigned.", kind="success")
        except Exception as e:
            toast(e.message, kind="danger")
        self.busy = False

    def close_add(self):
        self.adding = False

    def set_title_text(self, value):
        self.title = value

    def set_day(self, value):
        self.day = value

    def set_start(self, value):
        self.start = value

    def set_place(self, value):
        self.place = value

    def set_price(self, value):
        self.price = value

    def set_capacity(self, value):
        self.capacity = value

    def set_guide(self, value):
        self.guide = value

    def set_driver(self, value):
        self.driver = value

    def set_pin_lat(self, value):
        self.pin_lat = value

    def set_pin_lng(self, value):
        self.pin_lng = value

    def set_pin_note(self, value):
        self.pin_note = value

    def set_cancel_reason(self, value):
        self.cancel_reason = value

    # ------------------------------------------------------------------
    # Geolocation: pin the meeting point where the manager stands.
    # ------------------------------------------------------------------

    def use_my_location(self):
        if self.locating:
            return
        self.locating = True
        geo.current(on_result=self.located, on_error=self.locate_failed)

    def located(self, pos):
        self.pin_lat = f"{pos['latitude']}"
        self.pin_lng = f"{pos['longitude']}"
        self.locating = False
        toast(f"Meeting point pinned (about {int(pos['accuracy'])} m accuracy)",
              kind="success")

    def locate_failed(self, message):
        self.locating = False
        toast(f"Could not read your location: {message}", kind="danger")

    def pin_state(self):
        """'' when no pin was given, 'ok' when it is valid, 'bad' otherwise."""
        if self.pin_lat.strip() == "" and self.pin_lng.strip() == "":
            return ""
        lat = float(self.pin_lat)
        lng = float(self.pin_lng)
        if lat >= -90 and lat <= 90 and lng >= -180 and lng <= 180:
            return "ok"
        return "bad"

    async def save_pin(self, tour_id):
        """Create, move or remove the meeting-point pin of one tour."""
        if self.places_table == "":
            return
        rows = await workpeg.get_rows(self.places_table, limit=LIMIT)
        existing = next((p for p in rows
                         if p["data"].get("tour_id", "") == tour_id), None)
        state = self.pin_state()
        if state == "":
            if existing is not None:
                await workpeg.delete_row(self.places_table, existing["id"])
            return
        data = {"tour_id": tour_id, "lat": float(self.pin_lat),
                "lng": float(self.pin_lng), "note": self.pin_note.strip()}
        if existing is not None:
            await workpeg.update_row(self.places_table, existing["id"],
                                     {"data": data})
        else:
            top = rows[0]["position"] if len(rows) > 0 else 0
            await workpeg.add_row(self.places_table, {
                "data": data, "position": top + 1000,
            })

    # ------------------------------------------------------------------
    # Notifications
    # ------------------------------------------------------------------

    async def notify_staff(self, recipient, role, tour_id, tour_title, action, message):
        if self.notices_table == "" or recipient == "":
            return
        rows = await workpeg.get_rows(self.notices_table, limit=1)
        top = rows[0]["position"] if len(rows) > 0 else 0
        await workpeg.add_row(self.notices_table, {
            "data": {"recipient": recipient, "role": role,
                     "tour_id": tour_id, "tour_title": tour_title,
                     "action": action, "message": message,
                     "by": user.name, "read": False},
            "position": top + 1000,
        })

    async def notify_visitors(self, tour_id, tour_title, action, message):
        if self.visitor_notices_table == "":
            return
        rows = await workpeg.get_rows(self.visitor_notices_table, limit=1)
        top = rows[0]["position"] if len(rows) > 0 else 0
        await workpeg.add_row(self.visitor_notices_table, {
            "data": {"tour_id": tour_id, "tour_title": tour_title,
                     "action": action, "message": message},
            "position": top + 1000,
        })

    def notifications_ready(self):
        return self.notices_table != "" and self.visitor_notices_table != ""

    # ------------------------------------------------------------------
    # Create
    # ------------------------------------------------------------------

    async def staff_ok(self, guide, driver):
        role_rows = await workpeg.get_rows(self.roles_table, limit=LIMIT)
        guide_is_guide = any(
            (row.get("data", {}).get("account_email", "") or "").lower() == guide
            and row.get("data", {}).get("role", "") == "guide"
            for row in role_rows
        )
        driver_is_driver = any(
            (row.get("data", {}).get("account_email", "") or "").lower() == driver
            and row.get("data", {}).get("role", "") == "driver"
            for row in role_rows
        )
        return guide_is_guide and driver_is_driver

    async def save(self, values):
        if self.busy or not self.is_manager or self.table == "":
            return
        if self.catalog_table == "" or self.counts_table == "":
            toast("Set up the visitor portal before adding tours.", kind="danger")
            return
        if not self.day or not self.start:
            toast("Choose a date and a time", kind="danger")
            return
        if self.pin_state() == "bad":
            toast("Latitude must be -90 to 90 and longitude -180 to 180.", kind="danger")
            return
        self.busy = True
        tour_saved = False
        try:
            rows = await workpeg.get_rows(self.table, limit=LIMIT)
            guide = values["guide"].strip().lower()
            driver = values["driver"].strip().lower()
            staff_valid = await self.staff_ok(guide, driver)
            if not staff_valid:
                toast("Assign the guide and driver Workpeg accounts before creating a tour.", kind="danger")
                self.busy = False
                return
            clash = any(r["data"].get("date", "") == self.day
                        and (r["data"].get("status", "") or "") != "canceled"
                        and (r["data"].get("guide", "") == guide
                             or r["data"].get("driver", "") == driver)
                        for r in rows)
            if clash:
                toast("That guide or driver already has a tour that day", kind="danger")
            else:
                top = rows[0]["position"] if len(rows) > 0 else 0
                tour = await workpeg.add_row(self.table, {
                    "data": {"title": values["title"], "date": self.day,
                             "time": self.start, "place": values["place"],
                             "price": int(values["price"]),
                             "capacity": int(values["capacity"]),
                             "guide": guide, "driver": driver,
                             "status": "active", "cancel_reason": ""},
                    "position": top + 1000,
                })
                tour_saved = True
                tour_id = str(tour["id"])
                await workpeg.add_row(self.counts_table, {
                    "data": {"tour_id": tour_id, "seats_sold": 0},
                    "position": top + 3000,
                })
                await workpeg.add_row(self.catalog_table, {
                    "data": {
                        "kind": "tour",
                        "title": values["title"],
                        "date": self.day,
                        "time": self.start,
                        "meeting_point": values["place"],
                        "price": int(values["price"]),
                        "capacity": int(values["capacity"]),
                        "source_tour_id": tour_id,
                        "status": "active",
                        "cancel_reason": "",
                    },
                    "position": top + 2000,
                })
                await self.save_pin(tour_id)
                when = f"{self.day} at {self.start}"
                await self.notify_staff(
                    guide, "guide", tour_id, values["title"], "assigned",
                    f"You are the guide for {values['title']} on {when}. "
                    f"Meet at {values['place']}.")
                await self.notify_staff(
                    driver, "driver", tour_id, values["title"], "assigned",
                    f"You are the driver for {values['title']} on {when}. "
                    f"Pick-up at {values['place']}.")
                self.adding = False
                self.title = ""
                toast("Tour added and the guide and driver were notified", kind="success")
                await self.load()
        except Exception as e:
            if tour_saved:
                toast(
                    "The tour was saved, but its passenger total, visitor listing "
                    "or notifications could not be created. Check Tours before "
                    "retrying: " + e.message,
                    kind="danger",
                )
            else:
                toast(e.message, kind="danger")
        self.busy = False

    # ------------------------------------------------------------------
    # Edit
    # ------------------------------------------------------------------

    async def open_edit(self, row_id):
        if self.busy or not self.is_manager:
            return
        row = next((r for r in self.rows if f"{r['id']}" == f"{row_id}"), None)
        if row is None:
            toast("That tour is no longer here. Refresh and try again.", kind="danger")
            return
        self.target_id = f"{row_id}"
        self.target_title = row["data"]["title"]
        self.title = row["data"]["title"]
        self.day = row["data"].get("date", "") or None
        self.start = row["data"].get("time", "") or None
        self.place = row["data"].get("place", "") or ""
        self.price = f"{row['data'].get('price', '')}"
        self.capacity = f"{row['data'].get('capacity', '')}"
        self.guide = row["data"].get("guide", "") or ""
        self.driver = row["data"].get("driver", "") or ""
        self.pin_lat = ""
        self.pin_lng = ""
        self.pin_note = ""
        self.editing = True
        try:
            if self.places_table != "":
                pins = await workpeg.get_rows(self.places_table, limit=LIMIT)
                pin = next((p for p in pins
                            if p["data"].get("tour_id", "") == self.target_id), None)
                if pin is not None:
                    self.pin_lat = f"{pin['data'].get('lat', '')}"
                    self.pin_lng = f"{pin['data'].get('lng', '')}"
                    self.pin_note = pin["data"].get("note", "") or ""
        except Exception as e:
            toast(e.message, kind="warning")

    def close_edit(self):
        self.editing = False

    async def seats_sold(self, tour_id):
        if self.counts_table == "":
            return 0
        counts = await workpeg.get_rows(self.counts_table, limit=LIMIT)
        row = next((c for c in counts
                    if c["data"].get("tour_id", "") == tour_id), None)
        if row is None:
            return 0
        return row["data"].get("seats_sold", 0) or 0

    async def save_edit(self, values):
        if self.busy or not self.is_manager or self.table == "" or self.target_id == "":
            return
        if not self.day or not self.start:
            toast("Choose a date and a time", kind="danger")
            return
        if self.pin_state() == "bad":
            toast("Latitude must be -90 to 90 and longitude -180 to 180.", kind="danger")
            return
        self.busy = True
        try:
            rows = await workpeg.get_rows(self.table, limit=LIMIT)
            row = next((r for r in rows if f"{r['id']}" == self.target_id), None)
            if row is None:
                toast("That tour was deleted by someone else.", kind="danger")
                self.editing = False
                self.busy = False
                await self.load()
                return
            old = row["data"]
            guide = values["guide"].strip().lower()
            driver = values["driver"].strip().lower()
            capacity = int(values["capacity"])
            staff_valid = await self.staff_ok(guide, driver)
            if not staff_valid:
                toast("The guide and driver must be assigned Workpeg accounts.", kind="danger")
                self.busy = False
                return
            clash = any(f"{r['id']}" != self.target_id
                        and r["data"].get("date", "") == self.day
                        and (r["data"].get("status", "") or "") != "canceled"
                        and (r["data"].get("guide", "") == guide
                             or r["data"].get("driver", "") == driver)
                        for r in rows)
            if clash:
                toast("That guide or driver already has a tour that day", kind="danger")
                self.busy = False
                return
            sold = await self.seats_sold(self.target_id)
            if capacity < sold:
                toast(f"{sold} seats are already sold; capacity cannot be lower.", kind="danger")
                self.busy = False
                return

            # data is replaced whole: copy every column, then change ours.
            data = {}
            for k in old:
                data[k] = old[k]
            data["title"] = values["title"]
            data["date"] = self.day
            data["time"] = self.start
            data["place"] = values["place"]
            data["price"] = int(values["price"])
            data["capacity"] = capacity
            data["guide"] = guide
            data["driver"] = driver

            changes = []
            if (old.get("title", "") or "") != data["title"]:
                changes.append(f"name is now {data['title']}")
            if (old.get("date", "") or "") != data["date"]:
                changes.append(f"date moved from {old.get('date', '')} to {data['date']}")
            if (old.get("time", "") or "") != data["time"]:
                changes.append(f"start time moved from {old.get('time', '')} to {data['time']}")
            if (old.get("place", "") or "") != data["place"]:
                changes.append(f"meeting point is now {data['place']}")
            if old.get("price", 0) != data["price"]:
                changes.append(f"price is now {data['price']}")
            if old.get("capacity", 0) != data["capacity"]:
                changes.append(f"capacity is now {data['capacity']} seats")
            staff_changes = []
            if (old.get("guide", "") or "") != guide:
                staff_changes.append(f"guide is now {guide}")
            if (old.get("driver", "") or "") != driver:
                staff_changes.append(f"driver is now {driver}")

            await workpeg.update_row(self.table, row["id"], {"data": data})

            if self.catalog_table != "":
                catalog = await workpeg.get_rows(self.catalog_table, limit=LIMIT)
                listing = next((c for c in catalog
                                if c["data"].get("kind", "") == "tour"
                                and c["data"].get("source_tour_id", "") == self.target_id),
                               None)
                if listing is not None:
                    is_public = {}
                    for k in listing["data"]:
                        is_public[k] = listing["data"][k]
                    is_public["title"] = data["title"]
                    is_public["date"] = data["date"]
                    is_public["time"] = data["time"]
                    is_public["meeting_point"] = data["place"]
                    is_public["price"] = data["price"]
                    is_public["capacity"] = data["capacity"]
                    await workpeg.update_row(self.catalog_table, listing["id"],
                                             {"data": is_public})
            await self.save_pin(self.target_id)

            summary = "; ".join(changes + staff_changes)
            if summary == "":
                summary = "details were reviewed by the manager"
            message = f"{data['title']} on {data['date']} at {data['time']} was updated: {summary}."
            await self.notify_staff(guide, "guide", self.target_id, data["title"], "updated", message)
            await self.notify_staff(driver, "driver", self.target_id, data["title"], "updated", message)
            old_guide = (old.get("guide", "") or "").lower()
            old_driver = (old.get("driver", "") or "").lower()
            if old_guide != "" and old_guide != guide:
                await self.notify_staff(
                    old_guide, "guide", self.target_id, data["title"], "unassigned",
                    f"You are no longer the guide for {data['title']} on {data['date']}.")
            if old_driver != "" and old_driver != driver:
                await self.notify_staff(
                    old_driver, "driver", self.target_id, data["title"], "unassigned",
                    f"You are no longer the driver for {data['title']} on {data['date']}.")
            if len(changes) > 0:
                await self.notify_visitors(
                    self.target_id, data["title"], "updated",
                    f"{data['title']} has changed: {'; '.join(changes)}.")
            self.editing = False
            toast("Tour updated and everyone involved was notified", kind="success")
            await self.load()
        except Exception as e:
            toast(e.message, kind="danger")
        self.busy = False

    # ------------------------------------------------------------------
    # Cancel
    # ------------------------------------------------------------------

    def open_cancel(self, row_id, tour_title):
        self.target_id = f"{row_id}"
        self.target_title = tour_title
        self.cancel_reason = ""
        self.canceling = True

    def close_cancel(self):
        self.canceling = False

    async def fresh_row(self):
        rows = await workpeg.get_rows(self.table, limit=LIMIT)
        return next((r for r in rows if f"{r['id']}" == self.target_id), None)

    async def confirm_cancel(self):
        if self.busy or not self.is_manager or self.target_id == "":
            return
        reason = self.cancel_reason.strip()
        if reason == "":
            toast("Give a reason; the guide, driver and visitors will see it.", kind="danger")
            return
        if self.needs_upgrade:
            toast("Run Set up tables once so tours can store their status.", kind="danger")
            return
        self.busy = True
        try:
            row = await self.fresh_row()
            if row is None:
                toast("That tour is no longer here.", kind="danger")
                self.canceling = False
                self.deleting = False
                self.busy = False
                await self.load()
                return
            data = {}
            for k in row["data"]:
                data[k] = row["data"][k]
            data["status"] = "canceled"
            data["cancel_reason"] = reason
            await workpeg.update_row(self.table, row["id"], {"data": data})

            if self.catalog_table != "":
                catalog = await workpeg.get_rows(self.catalog_table, limit=LIMIT)
                listing = next((c for c in catalog
                                if c["data"].get("kind", "") == "tour"
                                and c["data"].get("source_tour_id", "") == self.target_id),
                               None)
                if listing is not None:
                    is_public = {}
                    for k in listing["data"]:
                        is_public[k] = listing["data"][k]
                    is_public["status"] = "canceled"
                    is_public["cancel_reason"] = reason
                    await workpeg.update_row(self.catalog_table, listing["id"],
                                             {"data": is_public})

            # Pending visitor requests for this tour can no longer be met.
            if self.requests_table != "":
                requests = await workpeg.get_rows(self.requests_table, limit=LIMIT)
                for q in requests:
                    if q["data"].get("tour_id", "") == self.target_id:
                        changed = {}
                        for k in q["data"]:
                            changed[k] = q["data"][k]
                        changed["status"] = "canceled"
                        await workpeg.update_row(self.requests_table, q["id"],
                                                 {"data": changed})

            when = f"{data.get('date', '')} at {data.get('time', '')}"
            message = f"{data['title']} on {when} has been canceled. Reason: {reason}"
            await self.notify_staff((data.get("guide", "") or "").lower(), "guide",
                                    self.target_id, data["title"], "canceled", message)
            await self.notify_staff((data.get("driver", "") or "").lower(), "driver",
                                    self.target_id, data["title"], "canceled", message)
            await self.notify_visitors(self.target_id, data["title"], "canceled", message)
            self.canceling = False
            toast("Tour canceled and everyone involved was notified", kind="success")
            await self.load()
        except Exception as e:
            toast(e.message, kind="danger")
        self.busy = False

    # ------------------------------------------------------------------
    # Delete
    # ------------------------------------------------------------------

    async def open_delete(self, row_id, tour_title):
        self.target_id = f"{row_id}"
        self.target_title = tour_title
        self.target_sold = 0
        self.deleting = True
        try:
            self.target_sold = await self.seats_sold(self.target_id)
        except Exception as e:
            toast(e.message, kind="warning")

    def close_delete(self):
        self.deleting = False

    async def confirm_delete(self):
        if self.busy or not self.is_manager or self.target_id == "":
            return
        self.busy = True
        try:
            row = await self.fresh_row()
            if row is None:
                toast("That tour is no longer here.", kind="danger")
                self.canceling = False
                self.deleting = False
                self.busy = False
                await self.load()
                return
            data = row["data"]
            await workpeg.delete_row(self.table, row["id"])
            if self.catalog_table != "":
                catalog = await workpeg.get_rows(self.catalog_table, limit=LIMIT)
                for c in catalog:
                    if c["data"].get("kind", "") == "tour" and c["data"].get("source_tour_id", "") == self.target_id:
                        await workpeg.delete_row(self.catalog_table, c["id"])
            if self.counts_table != "":
                counts = await workpeg.get_rows(self.counts_table, limit=LIMIT)
                for c in counts:
                    if c["data"].get("tour_id", "") == self.target_id:
                        await workpeg.delete_row(self.counts_table, c["id"])
            if self.places_table != "":
                pins = await workpeg.get_rows(self.places_table, limit=LIMIT)
                for p in pins:
                    if p["data"].get("tour_id", "") == self.target_id:
                        await workpeg.delete_row(self.places_table, p["id"])
            when = f"{data.get('date', '')} at {data.get('time', '')}"
            message = f"{data['title']} on {when} has been removed from the schedule."
            await self.notify_staff((data.get("guide", "") or "").lower(), "guide",
                                    self.target_id, data["title"], "deleted", message)
            await self.notify_staff((data.get("driver", "") or "").lower(), "driver",
                                    self.target_id, data["title"], "deleted", message)
            await self.notify_visitors(self.target_id, data["title"], "deleted", message)
            self.deleting = False
            toast("Tour deleted and everyone involved was notified", kind="success")
            await self.load()
        except Exception as e:
            toast(e.message, kind="danger")
        self.busy = False

    # ------------------------------------------------------------------
    # Page
    # ------------------------------------------------------------------

    def build(self):
        return Padding(
            Column(
                PageHeader(
                    "Tours",
                    "Schedule, edit, cancel or delete trips. The guide, driver and visitors are notified of every change.",
                    Row(
                        Button(
                            "New tour",
                            icon="plus",
                            on_click=self.open_add,
                            visible=self.is_manager and self.table != "",
                        ),
                        Button(
                            "Assign staff",
                            variant="outline-gray",
                            on_click=self.open_assign_staff,
                            visible=self.is_manager and self.roles_table != "",
                        ),
                        Button(
                            "Set up tables",
                            variant="outline-gray",
                            on_click=self.set_up,
                            visible=self.is_manager and (
                                self.table == ""
                                or self.catalog_table == ""
                                or self.counts_table == ""
                                or self.requests_table == ""
                                or self.notices_table == ""
                                or self.visitor_notices_table == ""
                                or self.places_table == ""
                                or self.live_table == ""
                                or self.needs_upgrade
                            ),
                        ),
                        gap=8,
                    ),
                ),
                Text(
                    "Run Set up tables once to turn on notifications, cancellation and locations.",
                    tone="warning",
                    visible=self.is_manager and self.table != "" and (
                        self.needs_upgrade or self.notices_table == ""
                        or self.places_table == ""
                    ),
                ),
                self.body(),
                Modal(self.add_form(), open=self.adding,
                      on_close=self.close_add, title="New tour"),
                Modal(self.edit_form(), open=self.editing,
                      on_close=self.close_edit, title="Edit tour"),
                Modal(self.cancel_panel(), open=self.canceling,
                      on_close=self.close_cancel, title="Cancel this tour?"),
                Modal(self.delete_panel(), open=self.deleting,
                      on_close=self.close_delete, title="Delete this tour?"),
                Modal(
                    self.staff_form(),
                    open=self.assigning_staff,
                    on_close=self.close_assign_staff,
                    title="Assign a Workpeg account",
                ),
                gap=24,
            ),
            all=24,
        )

    def body(self):
        if not self.is_manager:
            return EmptyState(
                "lock",
                "Manager portal only",
                "Sign in with the Workpeg owner or admin account to manage tours.",
                Text(""),
            )
        elif self.loading:
            return LoadingState("Loading tours...")
        elif self.error != "":
            return ErrorState(self.error, Button("Try again", variant="outline-gray", on_click=self.retry))
        elif self.table == "":
            return EmptyState("calendar", "No tour list here yet",
                              "It is not set up, or you cannot see it.",
                              Button("Set up tours", on_click=self.set_up))
        else:
            return Column(
                Row(self.filter_button()),
                Table(
                    TableHeader(
                        TableCell(title="Tour"), TableCell(title="When"),
                        TableCell(title="Meet at"), TableCell(title="Capacity"),
                        TableCell(title="Guide"), TableCell(title="Driver"),
                        TableCell(title="Status"), TableCell(title="Actions"),
                    ),
                    *[TableRow(
                        TableCell(Text(r["data"]["title"], weight="medium")),
                        TableCell(Text(f"{r['data'].get('date', '')} {r['data'].get('time', '')}")),
                        TableCell(Text(r["data"].get("place", ""))),
                        TableCell(Text(f"{r['data'].get('capacity', '')}")),
                        TableCell(Text(r["data"].get("guide", ""))),
                        TableCell(Text(r["data"].get("driver", ""))),
                        TableCell(TourStatusTag(r["data"].get("status", "") or "active")),
                        TableCell(Row(
                            Button("Edit", variant="outline-gray", size="sm",
                                   icon="pencil",
                                   visible=(r["data"].get("status", "") or "") != "canceled",
                                   on_click=lambda: self.open_edit(r["id"])),
                            Button("Cancel", variant="outline-gray", size="sm",
                                   visible=(r["data"].get("status", "") or "") != "canceled",
                                   on_click=lambda: self.open_cancel(r["id"], r["data"]["title"])),
                            Button("", icon="trash", aria_label="Delete tour",
                                   variant="ghost-gray", size="sm",
                                   on_click=lambda: self.open_delete(r["id"], r["data"]["title"])),
                            gap=4, align="center",
                        )),
                    ) for r in self.shown],
                    search="Search tours",
                    sortable=True,
                    footer=self.footer(),
                ),
                gap=16,
            )

    def footer(self):
        if self.more:
            return Row(
                Text(f"Showing the first {len(self.rows)} tours",
                     variant="caption"),
                Spacer(),
                Button("Show more", variant="outline-gray", size="sm",
                       on_click=self.show_more),
                align="center",
            )
        else:
            return Text(f"{len(self.rows)} tours", variant="caption")

    def location_fields(self):
        return Column(
            Text("Meeting point on the map (optional)", weight="medium"),
            Text("Guides, drivers and visitors get a map link and directions to this spot.",
                 variant="muted"),
            Row(
                Input(TextInput(value=self.pin_lat, on_change=self.set_pin_lat,
                                placeholder="-1.9441"),
                      label="Latitude"),
                Input(TextInput(value=self.pin_lng, on_change=self.set_pin_lng,
                                placeholder="30.0619"),
                      label="Longitude"),
                gap=16,
            ),
            Input(TextInput(value=self.pin_note, on_change=self.set_pin_note,
                            placeholder="By the main gate"),
                  label="Landmark"),
            Row(self.locate_button()),
            gap=8,
        )

    def locate_button(self):
        if self.locating:
            return Button("Reading your location...", variant="outline-gray",
                          icon="map-pin", disabled=True)
        else:
            return Button("Use my current location", variant="outline-gray",
                          icon="map-pin", on_click=self.use_my_location)

    def add_form(self):
        return Form(
            Field("title", TextInput(value=self.title, on_change=self.set_title_text),
                  label="Tour name", validators=[required]),
            DateInput(value=self.day, on_change=self.set_day, label="Date"),
            TimeInput(value=self.start, on_change=self.set_start, label="Start time"),
            Text("A guide or driver can currently be assigned to only one tour per day; start times are not compared.",
                 variant="muted"),
            Field("place", TextInput(value=self.place, on_change=self.set_place),
                  label="Meeting point", validators=[required]),
            self.location_fields(),
            Field("price", TextInput(value=self.price, on_change=self.set_price, type="number"),
                  label="Price", validators=[required, min_value(0)]),
            Field("capacity", TextInput(value=self.capacity, on_change=self.set_capacity, type="number"),
                  label="Seats", validators=[required, min_value(1)]),
            Field("guide", TextInput(value=self.guide, on_change=self.set_guide, type="email"),
                  label="Guide email", validators=[required, email]),
            Field("driver", TextInput(value=self.driver, on_change=self.set_driver, type="email"),
                  label="Driver email", validators=[required, email]),
            Row(Spacer(),
                Button("Close", variant="outline-gray", on_click=self.close_add),
                Button("Save tour", kind="submit"),
                gap=8),
            on_submit=self.save,
        )

    def edit_form(self):
        return Form(
            Field("title", TextInput(value=self.title, on_change=self.set_title_text),
                  label="Tour name", validators=[required]),
            DateInput(value=self.day, on_change=self.set_day, label="Date"),
            TimeInput(value=self.start, on_change=self.set_start, label="Start time"),
            Field("place", TextInput(value=self.place, on_change=self.set_place),
                  label="Meeting point", validators=[required]),
            self.location_fields(),
            Field("price", TextInput(value=self.price, on_change=self.set_price, type="number"),
                  label="Price", validators=[required, min_value(0)]),
            Field("capacity", TextInput(value=self.capacity, on_change=self.set_capacity, type="number"),
                  label="Seats", validators=[required, min_value(1)]),
            Field("guide", TextInput(value=self.guide, on_change=self.set_guide, type="email"),
                  label="Guide email", validators=[required, email]),
            Field("driver", TextInput(value=self.driver, on_change=self.set_driver, type="email"),
                  label="Driver email", validators=[required, email]),
            Text("Saving notifies the guide and driver. Visitors are told when the name, date, time, place, price or capacity changes.",
                 variant="muted"),
            Row(Spacer(),
                Button("Close", variant="outline-gray", on_click=self.close_edit),
                Button("Save changes", kind="submit"),
                gap=8),
            on_submit=self.save_edit,
        )

    def cancel_panel(self):
        return Column(
            Text(f"{self.target_title} stays in the list, marked canceled. Pending visitor requests are marked canceled too.",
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
            Text(f"{self.target_title} will be removed for good, with its is_public listing, passenger total and map pin. This cannot be undone.",
                 variant="muted"),
            Text(f"{self.target_sold} seats are sold on this tour. Consider canceling it instead, so visitors keep a record. Its bookings stay on the Bookings page.",
                 tone="warning", visible=self.target_sold > 0),
            Row(Spacer(),
                Button("Keep tour", variant="outline-gray", on_click=self.close_delete),
                Button("Delete tour", error=True, on_click=self.confirm_delete),
                gap=8),
            gap=16,
        )

    def staff_form(self):
        return Form(
            Field(
                "email",
                TextInput(value=self.staff_email, on_change=self.set_staff_email,
                          type="email"),
                label="Workpeg account email",
                validators=[required, email],
            ),
            Select(
                options=[
                    {"value": "guide", "label": "Tour guide"},
                    {"value": "driver", "label": "Driver"},
                ],
                value=self.staff_role,
                on_change=self.set_staff_role,
                label="Portal role",
            ),
            Row(
                Spacer(),
                Button("Cancel", variant="outline-gray",
                       on_click=self.close_assign_staff),
                Button("Assign account", kind="submit"),
                gap=8,
            ),
            on_submit=self.assign_staff,
        )
