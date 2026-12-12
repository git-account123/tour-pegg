"""My schedule: a guide's or driver's own tours, with notifications from the
manager, team notes, trip status updates and live location sharing. The
manager sees every tour and where its guide and driver are."""
from workpeg.ui import (
    App, State, Padding, Column, Row, Spacer, Container, Text, Button, Link, Modal,
    Wrap, Input, TextArea, biz_url, dates, geo, navigate, on_table_change,
    set_interval, set_title, store, toast, user, workpeg,
)

from components import (
    EmptyState, ErrorState, LoadingState, NotificationList, PageHeader,
)

LIMIT = 500
SHARE_EVERY_MS = 60000


class SchedulePage(App):
    role = State("")
    cards = State([])
    notes_table = State("")
    status_table = State("")
    notices_table = State("")
    live_table = State("")
    notices = State([])
    unread_ids = State([])
    unread_count = State(0)
    loaded_once = State(False)
    loading = State(True)
    error = State("")
    writing = State(False)
    busy = State(False)
    tour_id = State("")
    note = State("")
    # Live location sharing: the tour being shared, and the last fix.
    sharing_tour = State("")
    sharing_title = State("")
    last_fix = State("")
    locating = State(False)
    ticker = State(None)

    async def on_mount(self):
        store.page_title = "My schedule"
        set_title("My schedule")
        # Timers and listeners are registered before the first await.
        on_table_change(self.changed)
        self.ticker = set_interval(self.tick, SHARE_EVERY_MS)
        await self.load()

    async def changed(self, event):
        await self.load()

    async def resolve_role(self):
        """The signed-in account's portal role, from the manager's table."""
        me = user.email.lower()
        found = await workpeg.get_tables("staff_roles")
        if len(found) > 0:
            rows = await workpeg.get_rows(found[0]["uuid"], limit=LIMIT)
            if len(rows) == 0:
                return "manager"
            mine = next((r for r in rows
                         if (r["data"].get("account_email", "") or "").lower() == me),
                        None)
            if mine is not None:
                return mine["data"].get("role", "visitor") or "visitor"
            return "visitor"
        # Older businesses kept roles in a "team" table.
        team = await workpeg.get_tables("team")
        if len(team) > 0:
            members = await workpeg.get_rows(team[0]["uuid"], limit=LIMIT)
            mine = next((m for m in members
                         if (m["data"].get("email", "") or "").lower() == me),
                        None)
            if mine is not None:
                return mine["data"].get("role", "visitor") or "visitor"
        return "visitor"

    def stamp(self, row):
        created = row.get("created_at", "") or ""
        if created == "":
            return ""
        return dates.format(dates.to_epoch(created[:19], "UTC"), "medium")

    async def load(self):
        try:
            self.role = await self.resolve_role()
            store.role = self.role
            if self.role == "visitor":
                self.loading = False
                return
            me = user.email.lower()
            tours = []
            bookings = []
            notes = []
            found = await workpeg.get_tables("tours")
            if len(found) > 0:
                tours = await workpeg.get_rows(found[0]["uuid"], limit=LIMIT)
            found = await workpeg.get_tables("bookings")
            if len(found) > 0:
                bookings = await workpeg.get_rows(found[0]["uuid"], limit=LIMIT)
            found = await workpeg.get_tables("tour_locations")
            places = []
            if len(found) > 0:
                places = await workpeg.get_rows(found[0]["uuid"], limit=LIMIT)
            found = await workpeg.get_tables("live_locations")
            self.live_table = found[0]["uuid"] if len(found) > 0 else ""
            fixes = []
            if self.live_table != "":
                fixes = await workpeg.get_rows(self.live_table, limit=LIMIT)
            found = await workpeg.get_tables("tour_status")
            self.status_table = found[0]["uuid"] if len(found) > 0 else ""
            updates = []
            if self.status_table != "":
                updates = await workpeg.get_rows(self.status_table, limit=LIMIT)
            found = await workpeg.get_tables("tour_notes")
            self.notes_table = found[0]["uuid"] if len(found) > 0 else ""
            if self.notes_table != "":
                notes = await workpeg.get_rows(self.notes_table, limit=LIMIT)
            await self.load_notices(me)

            cards = []
            for t in tours:
                key = f"{t['id']}"
                guide_email = (t["data"].get("guide", "") or "").lower()
                driver_email = (t["data"].get("driver", "") or "").lower()
                is_guide = guide_email == me
                is_driver = driver_email == me
                everything = self.role == "manager"
                if is_guide or is_driver or everything:
                    heads = 0
                    guests = []
                    for b in bookings:
                        if b["data"].get("tour_id", "") == key:
                            heads += b["data"].get("seats", 0)
                            if is_guide or everything:
                                guests.append(f"{b['data']['name']} ({b['data'].get('seats', 0)})")
                    pin = next((p for p in places
                                if p["data"].get("tour_id", "") == key), None)
                    url = ""
                    coords = ""
                    landmark = ""
                    if pin is not None:
                        lat = float(pin["data"].get("lat", 0))
                        lng = float(pin["data"].get("lng", 0))
                        url = f"https://www.google.com/maps/search/?api=1&query={lat},{lng}"
                        coords = f"{lat}, {lng}"
                        landmark = pin["data"].get("note", "") or ""
                    # Rows come newest first, so the first match is the latest.
                    guide_fix = next((f for f in fixes
                                      if f["data"].get("tour_id", "") == key
                                      and (f["data"].get("email", "") or "").lower() == guide_email),
                                     None)
                    driver_fix = next((f for f in fixes
                                       if f["data"].get("tour_id", "") == key
                                       and (f["data"].get("email", "") or "").lower() == driver_email),
                                      None)
                    guide_live = ""
                    guide_map = ""
                    if guide_fix is not None and (everything or is_driver or is_guide):
                        glat = float(guide_fix["data"].get("lat", 0))
                        glng = float(guide_fix["data"].get("lng", 0))
                        guide_live = f"Guide last seen at {glat}, {glng} ({self.stamp(guide_fix)})"
                        guide_map = f"https://www.google.com/maps/search/?api=1&query={glat},{glng}"
                    driver_live = ""
                    driver_map = ""
                    if driver_fix is not None and (everything or is_guide or is_driver):
                        dlat = float(driver_fix["data"].get("lat", 0))
                        dlng = float(driver_fix["data"].get("lng", 0))
                        driver_live = f"Driver last seen at {dlat}, {dlng} ({self.stamp(driver_fix)})"
                        driver_map = f"https://www.google.com/maps/search/?api=1&query={dlat},{dlng}"
                    history = []
                    for u in updates:
                        if u["data"].get("tour_id", "") == key and len(history) < 5:
                            history.append(f"{u['data'].get('status', '')}: {u['data'].get('by', '')}, {self.stamp(u)}")
                    latest = history[0] if len(history) > 0 else ""
                    is_canceled = (t["data"].get("status", "active") or "active") == "canceled"
                    reason = (t["data"].get("cancel_reason", "") or "").strip()
                    cancel_banner = (
                        f"This tour has been canceled. Reason: {reason}"
                        if is_canceled and reason
                        else ("This tour has been canceled." if is_canceled else "")
                    )
                    cards.append({
                        "is_canceled": is_canceled,
                        "cancel_banner": cancel_banner,
                        "latest": latest,
                        "history": history,
                        "map": url,
                        "coords": coords,
                        "landmark": landmark,
                        "guide_live": guide_live,
                        "guide_map": guide_map,
                        "driver_live": driver_live,
                        "driver_map": driver_map,
                        "can_share": (is_guide or is_driver) and not is_canceled,
                        "id": key,
                        "title": t["data"]["title"],
                        "when": f"{t['data'].get('date', '')} at {t['data'].get('time', '')}",
                        "place": f"Meet at {t['data'].get('place', '')}",
                        "heads": f"{heads} passengers",
                        "guests": guests,
                        "notes": [f"{n['data'].get('author', '')}: {n['data']['note']}"
                                  for n in notes if n["data"].get("tour_id", "") == key],
                    })
            self.cards = cards
            self.error = ""
        except Exception as e:
            self.error = e.message
        self.loading = False

    async def load_notices(self, me):
        found = await workpeg.get_tables("staff_notifications")
        self.notices_table = found[0]["uuid"] if len(found) > 0 else ""
        if self.notices_table == "":
            self.notices = []
            self.unread_ids = []
            self.unread_count = 0
            return
        rows = await workpeg.get_rows(self.notices_table, limit=LIMIT)
        # The manager sees every notice that was sent; staff see their own.
        mine = [r for r in rows
                if self.role == "manager"
                or (r["data"].get("recipient", "") or "").lower() == me]
        items = []
        unread = []
        for r in mine:
            is_unread = not r["data"].get("read", False)
            if is_unread and self.role != "manager":
                unread.append(r["id"])
            if len(items) < 20:
                title = f"{r['data'].get('action', 'update')}: {r['data'].get('tour_title', '')}"
                if self.role == "manager":
                    title = f"To {r['data'].get('recipient', '')}, {title}"
                items.append({
                    "title": title,
                    "message": r["data"].get("message", "") or "",
                    "when": self.stamp(r),
                    "unread": is_unread,
                })
        previous = self.unread_count
        self.notices = items
        self.unread_ids = unread
        self.unread_count = len(unread)
        if self.loaded_once and self.unread_count > previous and len(items) > 0:
            toast(f"New notification: {items[0]['message']}", kind="info")
        self.loaded_once = True

    async def mark_all_read(self):
        if self.busy or self.notices_table == "" or len(self.unread_ids) == 0:
            return
        self.busy = True
        try:
            rows = await workpeg.get_rows(self.notices_table, limit=LIMIT)
            for r in rows:
                if r["id"] in self.unread_ids:
                    data = {}
                    for k in r["data"]:
                        data[k] = r["data"][k]
                    data["read"] = True
                    await workpeg.update_row(self.notices_table, r["id"], {"data": data})
            self.unread_count = 0
            await self.load()
        except Exception as e:
            toast(e.message, kind="danger")
        self.busy = False

    def go_home(self):
        navigate(biz_url("/"))

    async def set_up(self):
        if self.busy or self.role != "manager":
            return
        self.busy = True
        try:
            await workpeg.create_table({
                "name": "Tour notes",
                "namespace": "tour_notes",
                "permission": "760",
                "columns": [
                    {"id": "note", "name": "Note", "type": "text", "position": 1000, "required": True},
                    {"id": "tour_id", "name": "Tour ID", "type": "text", "position": 2000},
                    {"id": "author", "name": "Author", "type": "text", "position": 3000},
                ],
            })
        except Exception as e:
            toast(e.message, kind="danger")
        self.busy = False
        await self.load()

    async def set_up_status(self):
        if self.busy or self.role != "manager":
            return
        self.busy = True
        try:
            await workpeg.create_table({
                "name": "Tour status",
                "namespace": "tour_status",
                "permission": "760",
                "columns": [
                    {"id": "tour_id", "name": "Tour ID", "type": "text", "position": 1000, "required": True},
                    {"id": "status", "name": "Status", "type": "text", "position": 2000},
                    {"id": "by", "name": "By", "type": "text", "position": 3000},
                    {"id": "role", "name": "Role", "type": "text", "position": 4000},
                ],
            })
            toast("Status updates are set up", kind="success")
        except Exception as e:
            toast(e.message, kind="danger")
        self.busy = False
        await self.load()

    async def post_status(self, tour_id, label):
        if self.busy or self.status_table == "":
            return
        if self.role != "guide" and self.role != "driver":
            return
        self.busy = True
        try:
            rows = await workpeg.get_rows(self.status_table, limit=1)
            top = rows[0]["position"] if len(rows) > 0 else 0
            await workpeg.add_row(self.status_table, {
                "data": {"tour_id": tour_id, "status": label,
                         "by": user.name, "role": self.role},
                "position": top + 1000,
            })
            toast(f"Sent: {label}", kind="success")
            await self.load()
        except Exception as e:
            toast(e.message, kind="danger")
        self.busy = False

    # ------------------------------------------------------------------
    # Live location sharing (guide and driver)
    # ------------------------------------------------------------------

    def start_sharing(self, tour_id, tour_title):
        if self.role != "guide" and self.role != "driver":
            return
        if self.live_table == "":
            toast("Ask the manager to run Set up tables on Tours first.", kind="danger")
            return
        self.sharing_tour = tour_id
        self.sharing_title = tour_title
        self.last_fix = ""
        self.read_position()

    def stop_sharing(self):
        self.sharing_tour = ""
        self.sharing_title = ""
        toast("Stopped sharing your location", kind="info")

    def tick(self):
        if self.sharing_tour != "":
            self.read_position()

    def read_position(self):
        if self.locating:
            return
        self.locating = True
        geo.current(on_result=self.located, on_error=self.locate_failed)

    async def located(self, pos):
        self.locating = False
        if self.sharing_tour == "" or self.live_table == "":
            return
        try:
            rows = await workpeg.get_rows(self.live_table, limit=1)
            top = rows[0]["position"] if len(rows) > 0 else 0
            await workpeg.add_row(self.live_table, {
                "data": {"tour_id": self.sharing_tour,
                         "email": user.email.lower(), "name": user.name,
                         "role": self.role,
                         "lat": pos["latitude"], "lng": pos["longitude"],
                         "accuracy": int(pos["accuracy"])},
                "position": top + 1000,
            })
            self.last_fix = f"{pos['latitude']}, {pos['longitude']} (about {int(pos['accuracy'])} m)"
        except Exception as e:
            toast(e.message, kind="danger")

    def locate_failed(self, message):
        self.locating = False
        self.sharing_tour = ""
        self.sharing_title = ""
        toast(f"Location sharing stopped: {message}", kind="danger")

    # ------------------------------------------------------------------
    # Notes
    # ------------------------------------------------------------------

    def open_note(self, tour_id):
        self.tour_id = tour_id
        self.note = ""
        self.writing = True

    def close_note(self):
        self.writing = False

    def set_note(self, value):
        self.note = value

    async def save(self):
        if self.busy or self.note.strip() == "":
            return
        self.busy = True
        try:
            rows = await workpeg.get_rows(self.notes_table, limit=1)
            top = rows[0]["position"] if len(rows) > 0 else 0
            await workpeg.add_row(self.notes_table, {
                "data": {"note": self.note.strip(), "tour_id": self.tour_id,
                         "author": user.name},
                "position": top + 1000,
            })
            self.writing = False
            await self.load()
        except Exception as e:
            toast(e.message, kind="danger")
        self.busy = False

    def build(self):
        return Padding(
            Column(
                PageHeader("My schedule", "Your tours as guide or driver, with the manager's notifications. The manager sees every tour.",
                           Row(
                               Button("Set up notes", variant="outline-gray", on_click=self.set_up,
                                      visible=self.role == "manager" and not self.loading and self.notes_table == ""),
                               Button("Set up status updates", variant="outline-gray",
                                      on_click=self.set_up_status,
                                      visible=self.role == "manager" and not self.loading and self.status_table == ""),
                               gap=8,
                           )),
                self.sharing_bar(),
                self.notices_card(),
                self.body(),
                Modal(
                    Column(
                        Input(TextArea(value=self.note, on_change=self.set_note, rows=4),
                              label="Note"),
                        Row(Spacer(),
                            Button("Cancel", variant="outline-gray", on_click=self.close_note),
                            Button("Save note", on_click=self.save),
                            gap=8),
                        gap=16,
                    ),
                    open=self.writing, on_close=self.close_note, title="Add a note",
                ),
                gap=24,
            ),
            all=24,
        )

    def sharing_bar(self):
        if self.sharing_tour == "":
            return Text("", visible=False)
        else:
            return Container(
                Row(
                    Column(
                        Text(f"Sharing your location for {self.sharing_title}", weight="semibold"),
                        Text("Updated every minute while this page is open. The manager and your tour partner can see it.",
                             variant="muted"),
                        Text(f"Last position: {self.last_fix}", variant="caption",
                             visible=self.last_fix != ""),
                        gap=4,
                    ),
                    Spacer(),
                    Button("Stop sharing", variant="outline-gray", on_click=self.stop_sharing),
                    align="center", gap=16,
                ),
                variant="card", padding=16,
            )

    def notices_card(self):
        if self.loading or self.role == "visitor" or self.notices_table == "":
            return Text("", visible=False)
        elif self.role == "manager":
            return NotificationList("Notifications sent", self.notices, Text(""))
        else:
            return NotificationList(
                f"Notifications ({self.unread_count} new)",
                self.notices,
                Button("Mark all read", variant="outline-gray", size="sm",
                       on_click=self.mark_all_read),
            )

    def body(self):
        if self.loading:
            return LoadingState("Loading your schedule...")
        elif self.error != "":
            return ErrorState(self.error, Button("Try again", variant="outline-gray", on_click=self.load))
        elif self.role == "visitor":
            return EmptyState("lock", "No access",
                              "This page is for the manager, guides and drivers. Visitors use the Visitor portal.",
                              Button("Go to overview", variant="outline-gray", on_click=self.go_home))
        elif len(self.cards) == 0:
            return EmptyState("calendar", "No tours for you yet",
                              "Tours with your email as guide or driver show here.",
                              Button("Refresh", variant="outline-gray", on_click=self.load))
        else:
            return Column(
                *[Container(
                    Column(
                        Text(c["title"], weight="semibold"),
                        Text(c["cancel_banner"], tone="danger", weight="semibold", visible=c["is_canceled"]),
                        Text(c["when"]),
                        Text(c["place"]),
                        Text(c["landmark"], variant="muted", visible=c["landmark"] != ""),
                        Row(
                            Link("Open in Maps", href=c["map"], icon="map-pin", target="_blank",
                                 visible=c["map"] != ""),
                            Text(c["coords"], variant="caption", visible=c["coords"] != ""),
                            gap=8, align="center",
                        ),
                        Row(
                            Text(c["guide_live"], variant="caption", visible=c["guide_live"] != ""),
                            Link("Map", href=c["guide_map"], target="_blank", visible=c["guide_map"] != ""),
                            gap=8, align="center",
                        ),
                        Row(
                            Text(c["driver_live"], variant="caption", visible=c["driver_live"] != ""),
                            Link("Map", href=c["driver_map"], target="_blank", visible=c["driver_map"] != ""),
                            gap=8, align="center",
                        ),
                        Text(c["heads"], variant="muted"),
                        Text(f"Latest: {c['latest']}", weight="medium", visible=c["latest"] != ""),
                        Wrap(
                            Button("Share my location", variant="outline-gray", size="sm",
                                   icon="map-pin",
                                   visible=c["can_share"] and self.sharing_tour != c["id"],
                                   on_click=lambda: self.start_sharing(c["id"], c["title"])),
                            Button("On my way", variant="outline-gray", size="sm",
                                   visible=not c["is_canceled"] and self.role == "driver" and self.status_table != "",
                                   on_click=lambda: self.post_status(c["id"], "On my way")),
                            Button("Running late", variant="outline-gray", size="sm",
                                   visible=not c["is_canceled"] and self.role != "manager" and self.status_table != "",
                                   on_click=lambda: self.post_status(c["id"], "Running late")),
                            Button("Arrived at the meeting point", variant="outline-gray", size="sm",
                                   visible=not c["is_canceled"] and self.role != "manager" and self.status_table != "",
                                   on_click=lambda: self.post_status(c["id"], "Arrived at the meeting point")),
                            Button("Tour started", variant="outline-gray", size="sm",
                                   visible=not c["is_canceled"] and self.role == "guide" and self.status_table != "",
                                   on_click=lambda: self.post_status(c["id"], "Tour started")),
                            Button("Tour completed", variant="outline-gray", size="sm",
                                   visible=not c["is_canceled"] and self.role == "guide" and self.status_table != "",
                                   on_click=lambda: self.post_status(c["id"], "Tour completed")),
                            spacing=8,
                        ),
                        Column(*[Text(h, variant="caption") for h in c["history"]], gap=4),
                        Column(*[Text(g) for g in c["guests"]]),
                        Column(*[Text(n, variant="muted") for n in c["notes"]]),
                        Row(Button("Add note", variant="outline-gray", size="sm",
                                   visible=self.notes_table != "",
                                   on_click=lambda: self.open_note(c["id"]))),
                        gap=8,
                    ),
                    variant="card", padding=24,
                ) for c in self.cards],
                gap=16,
            )
