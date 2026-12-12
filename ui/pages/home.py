"""Tour operations dashboard: links to the MVP's working modules."""
from workpeg.ui import (
    App, State, Padding, Column, Row, Container, Expanded, Text, Button, Icon,
    biz_url, navigate, set_title, store, user, workpeg,
)

from components import ErrorState, LoadingState

LIMIT = 500


class HomePage(App):
    portal_role = State("")
    loading = State(True)
    error = State("")

    async def on_mount(self):
        store.page_title = "Overview"
        set_title("Tour operations overview")
        try:
            found = await workpeg.get_tables("staff_roles")
            if len(found) > 0:
                table_id = found[0]["uuid"]
                rows = await workpeg.get_rows(table_id, limit=LIMIT)
                own_role = ""
                for row in rows:
                    data = row.get("data", {})
                    if (data.get("account_email", "") or "").lower() == user.email.lower():
                        own_role = data.get("role", "")
                if own_role == "manager":
                    self.portal_role = "manager"
                elif own_role in ("guide", "driver"):
                    self.portal_role = own_role
                elif len(rows) == 0:
                    self.portal_role = "manager_setup"
                else:
                    self.portal_role = "unassigned"
            else:
                is_public_tables = await workpeg.get_tables("tour_catalog")
                if len(is_public_tables) > 0:
                    self.portal_role = "guest"
                else:
                    self.portal_role = "manager_setup"
            self.error = ""
        except Exception as e:
            self.error = e.message
        self.loading = False

    def open_tours(self):
        navigate(biz_url("/tours"))

    def open_bookings(self):
        navigate(biz_url("/bookings"))

    def open_schedule(self):
        navigate(biz_url("/schedule"))

    def open_visitor(self):
        navigate(biz_url("/visitor"))

    def module(self, icon, title, detail, label, action):
        return Container(
            Row(
                Icon(icon, size=24),
                Expanded(Column(Text(title, weight="semibold"),
                               Text(detail, variant="muted"), gap=4)),
                Button(label, variant="outline-gray", icon="arrow-right",
                       icon_position="right", on_click=action),
                align="center", gap=16,
            ),
            variant="card", padding=24,
        )

    def manager_portal(self):
        return Padding(
            Column(
                Column(
                    Text(f"Welcome to {store.business}", variant="heading"),
                    Text(f"Signed in as {user.email} ({self.portal_role}).",
                         variant="muted"),
                    gap=4,
                ),
                self.module(
                    "calendar", "Manager portal",
                    "Create and publish tours for this Workpeg business.",
                    "Manage tours", self.open_tours,
                ),
                self.module(
                    "ticket", "Bookings",
                    "Review visitor requests and manage staff bookings.",
                    "Manage bookings", self.open_bookings,
                ),
                Container(
                    Column(
                        Text("Demo limitations", weight="semibold"),
                        Text(
                            "Visitor submissions are requests, not confirmed reservations. "
                            "Payments are not connected.",
                            variant="muted",
                        ),
                        gap=8,
                    ),
                    variant="card",
                    padding=24,
                ),
                gap=16,
            ),
            all=24,
        )

    def member_portal(self):
        return Padding(
            Column(
                Column(
                    Text(f"Welcome to {store.business}", variant="heading"),
                    Text(f"Signed in as {user.email}.", variant="muted"),
                    gap=4,
                ),
                self.module(
                    "calendar", "My schedule",
                    "Your Workpeg account is assigned to this staff role.",
                    "View my schedule", self.open_schedule,
                ),
                gap=16,
            ),
            all=24,
        )

    def guest_portal(self):
        return Padding(
            Column(
                Column(
                    Text(f"Welcome to {store.business}", variant="heading"),
                    Text(f"Signed in as {user.email} (visitor).", variant="muted"),
                    gap=4,
                ),
                self.module(
                    "ticket", "Visitor portal",
                    "Browse is_public tours and submit a booking request as a Workpeg guest.",
                    "Browse tours", self.open_visitor,
                ),
                Text(
                    "Requests are pending until the manager confirms availability. "
                    "This demo does not take payment.",
                    variant="muted",
                ),
                gap=16,
            ),
            all=24,
        )

    def unknown_portal(self):
        return Padding(
            Column(
                Text(f"Welcome to {store.business}", variant="heading"),
                Container(
                    Column(
                        Text("Workpeg business role unavailable", weight="semibold"),
                        Text(
                            "Ask the manager to assign this Workpeg account as a guide or driver.",
                            variant="muted",
                        ),
                        gap=8,
                    ),
                    variant="card",
                    padding=24,
                ),
                gap=16,
            ),
            all=24,
        )

    def build(self):
        if self.loading:
            return Padding(LoadingState("Checking your Workpeg portal..."), all=24)
        elif self.error != "":
            return Padding(
                ErrorState(
                    self.error,
                    Button("Try again", variant="outline-gray", on_click=self.on_mount),
                ),
                all=24,
            )
        elif self.portal_role in ("manager", "manager_setup"):
            return self.manager_portal()
        elif self.portal_role in ("guide", "driver"):
            return self.member_portal()
        elif self.portal_role == "guest":
            return self.guest_portal()
        else:
            return self.unknown_portal()
