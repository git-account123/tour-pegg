import secrets
from datetime import date, time

from . import auth
from .db import connect

PUBLIC = "id,title,date,time,meeting_point,price,capacity,status,cancel_reason,lat,lng"
SOLD = "(SELECT COALESCE(SUM(qty),0) FROM tickets WHERE tour_id=tours.id)"


def login(db, p):
    return auth.login(p["name"], p.get("pin", ""), db=db)


def session_info(db, p):
    # Returns role and landing route without exposing other users' data
    email, role = auth.require(p.get("token"), "manager", "guide", "driver", "visitor", db=db)
    redirects = {
        "manager": "/tours",
        "guide": "/schedule",
        "driver": "/schedule",
        "visitor": "/visitor",
    }
    return {
        "email": email,
        "role": role,
        "redirect": redirects[role],
        "roles": ["manager", "guide", "driver", "visitor"],
    }


def invite_member(db, p):
    manager, _ = auth.require(p.get("token"), "manager", db=db)
    target_email = str(p["email"]).strip().lower()
    target_role = str(p["role"]).strip().lower()
    if "@" not in target_email or target_role not in auth.INVITABLE_ROLES:
        raise ValueError("Provide a valid email and role (guide, driver, or visitor)")
    if target_email == manager:
        raise ValueError("Personal manager account is already active")
    db.execute(
        "INSERT INTO invites(email, role, invited_by, status) VALUES(?,?,?,'active') "
        "ON CONFLICT(email) DO UPDATE SET role=excluded.role, invited_by=excluded.invited_by, status='active'",
        (target_email, target_role, manager),
    )
    return {"email": target_email, "role": target_role, "status": "active"}


def list_invites(db, p):
    auth.require(p.get("token"), "manager", db=db)
    rows = db.execute(
        "SELECT email, role, invited_by, status, created_at FROM invites WHERE status='active' ORDER BY email"
    )
    return [dict(r) for r in rows]


def list_tours(db, p):
    auth.require(p.get("token"), "manager", "guide", "driver", "visitor", db=db)
    rows = db.execute(
        f"SELECT {PUBLIC}, capacity-{SOLD} AS seats_left FROM tours "
        "WHERE date>=? ORDER BY date,time",
        (date.today().isoformat(),),
    )
    return [dict(r) for r in rows]


def create_tour(db, p):
    manager, _ = auth.require(p.get("token"), "manager", db=db)
    day = date.fromisoformat(p["date"]).isoformat()
    start = time.fromisoformat(p["time"]).strftime("%H:%M")
    price, capacity = int(p["price"]), int(p["capacity"])
    guide, driver = p["guide"].strip().lower(), p["driver"].strip().lower()
    if price < 0 or capacity < 1:
        raise ValueError("Check price and capacity")
    known_users = auth.users(db)
    for role in ("guide", "driver"):
        account = guide if role == "guide" else driver
        if known_users.get(account, ("",))[0] != role:
            raise ValueError(f"Unknown {role}: {account}")
        if db.execute(
            f"SELECT 1 FROM tours WHERE date=? AND {role}=? AND status!='canceled'",
            (day, account),
        ).fetchone():
            raise ValueError(f"{account} is already booked on {day}")
    lat, lng = _pin(p)
    cur = db.execute(
        "INSERT INTO tours(title,date,time,meeting_point,price,capacity,guide,driver,lat,lng) "
        "VALUES(?,?,?,?,?,?,?,?,?,?)",
        (p["title"], day, start, p["meeting_point"], price, capacity, guide, driver, lat, lng),
    )
    when = f"{day} at {start}"
    _notify(db, guide, "guide", cur.lastrowid, p["title"], "assigned",
            f"You are the guide for {p['title']} on {when}. Meet at {p['meeting_point']}.", manager)
    _notify(db, driver, "driver", cur.lastrowid, p["title"], "assigned",
            f"You are the driver for {p['title']} on {when}. Pick-up at {p['meeting_point']}.", manager)
    return {"tour_id": cur.lastrowid}


def _pin(p):
    """Optional meeting-point coordinates; both or neither."""
    lat, lng = p.get("lat"), p.get("lng")
    if lat in (None, "") and lng in (None, ""):
        return None, None
    lat, lng = float(lat), float(lng)
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
        raise ValueError("Invalid coordinates")
    return lat, lng


def _notify(db, recipient, role, tour_id, tour_title, action, message, sent_by):
    if not recipient:
        return
    db.execute(
        "INSERT INTO notifications(recipient, role, tour_id, tour_title, action, message, sent_by) "
        "VALUES(?,?,?,?,?,?,?)",
        (recipient, role, tour_id, tour_title, action, message, sent_by),
    )


def _notify_tour(db, tour, action, message, sent_by, staff=True):
    """Notify the tour's guide and driver and every visitor holding a ticket."""
    if staff:
        _notify(db, tour["guide"], "guide", tour["id"], tour["title"], action, message, sent_by)
        _notify(db, tour["driver"], "driver", tour["id"], tour["title"], action, message, sent_by)
    for row in db.execute(
        "SELECT DISTINCT visitor FROM tickets WHERE tour_id=? AND visitor!=''", (tour["id"],)
    ):
        _notify(db, row["visitor"], "visitor", tour["id"], tour["title"], action, message, sent_by)


def _tour(db, tour_id):
    tour = db.execute("SELECT * FROM tours WHERE id=?", (int(tour_id),)).fetchone()
    if not tour:
        raise ValueError("Tour not found")
    return tour


def update_tour(db, p):
    manager, _ = auth.require(p.get("token"), "manager", db=db)
    old = _tour(db, p["tour_id"])
    if old["status"] == "canceled":
        raise ValueError("A canceled tour cannot be edited")
    new = {
        "title": str(p.get("title", old["title"])).strip() or old["title"],
        "date": date.fromisoformat(p.get("date", old["date"])).isoformat(),
        "time": time.fromisoformat(p.get("time", old["time"])).strftime("%H:%M"),
        "meeting_point": str(p.get("meeting_point", old["meeting_point"])).strip() or old["meeting_point"],
        "price": int(p.get("price", old["price"])),
        "capacity": int(p.get("capacity", old["capacity"])),
        "guide": str(p.get("guide", old["guide"])).strip().lower(),
        "driver": str(p.get("driver", old["driver"])).strip().lower(),
    }
    if new["price"] < 0 or new["capacity"] < 1:
        raise ValueError("Check price and capacity")
    sold = db.execute(
        "SELECT COALESCE(SUM(qty),0) FROM tickets WHERE tour_id=?", (old["id"],)
    ).fetchone()[0]
    if new["capacity"] < sold:
        raise ValueError(f"{sold} seats are already sold; capacity cannot be lower")
    known_users = auth.users(db)
    for role in ("guide", "driver"):
        account = new[role]
        if known_users.get(account, ("",))[0] != role:
            raise ValueError(f"Unknown {role}: {account}")
        if db.execute(
            f"SELECT 1 FROM tours WHERE date=? AND {role}=? AND status!='canceled' AND id!=?",
            (new["date"], account, old["id"]),
        ).fetchone():
            raise ValueError(f"{account} is already booked on {new['date']}")
    lat, lng = (old["lat"], old["lng"])
    if "lat" in p or "lng" in p:
        lat, lng = _pin(p)

    labels = {"title": "name", "date": "date", "time": "start time",
              "meeting_point": "meeting point", "price": "price", "capacity": "capacity"}
    changes = [f"{labels[k]} changed from {old[k]} to {new[k]}" for k in labels if old[k] != new[k]]
    if (lat, lng) != (old["lat"], old["lng"]):
        changes.append("meeting point location was moved on the map")
    staff_changes = [f"{k} is now {new[k]}" for k in ("guide", "driver") if old[k] != new[k]]

    db.execute(
        "UPDATE tours SET title=?,date=?,time=?,meeting_point=?,price=?,capacity=?,"
        "guide=?,driver=?,lat=?,lng=? WHERE id=?",
        (new["title"], new["date"], new["time"], new["meeting_point"], new["price"],
         new["capacity"], new["guide"], new["driver"], lat, lng, old["id"]),
    )
    tour = _tour(db, old["id"])
    summary = "; ".join(changes + staff_changes) or "details were reviewed by the manager"
    message = f"{tour['title']} on {tour['date']} at {tour['time']} was updated: {summary}."
    _notify(db, tour["guide"], "guide", tour["id"], tour["title"], "updated", message, manager)
    _notify(db, tour["driver"], "driver", tour["id"], tour["title"], "updated", message, manager)
    for role in ("guide", "driver"):
        if old[role] and old[role] != tour[role]:
            _notify(db, old[role], role, tour["id"], tour["title"], "unassigned",
                    f"You are no longer the {role} for {tour['title']} on {tour['date']}.", manager)
    if changes:
        _notify_tour(db, tour, "updated",
                     f"{tour['title']} has changed: {'; '.join(changes)}.", manager, staff=False)
    return {"tour_id": tour["id"], "changes": changes + staff_changes}


def cancel_tour(db, p):
    manager, _ = auth.require(p.get("token"), "manager", db=db)
    tour = _tour(db, p["tour_id"])
    reason = str(p.get("reason", "")).strip()
    if not reason:
        raise ValueError("Give a reason; the guide, driver and visitors will see it")
    if tour["status"] == "canceled":
        raise ValueError("That tour is already canceled")
    db.execute("UPDATE tours SET status='canceled', cancel_reason=? WHERE id=?", (reason, tour["id"]))
    db.execute("UPDATE tickets SET status='canceled' WHERE tour_id=?", (tour["id"],))
    _notify_tour(db, tour, "canceled",
                 f"{tour['title']} on {tour['date']} at {tour['time']} has been canceled. Reason: {reason}",
                 manager)
    return {"tour_id": tour["id"], "status": "canceled"}


def delete_tour(db, p):
    manager, _ = auth.require(p.get("token"), "manager", db=db)
    tour = _tour(db, p["tour_id"])
    # Tell everyone before the tickets that name the visitors are removed.
    _notify_tour(db, tour, "deleted",
                 f"{tour['title']} on {tour['date']} at {tour['time']} has been removed from the schedule.",
                 manager)
    db.execute("DELETE FROM tickets WHERE tour_id=?", (tour["id"],))
    db.execute("DELETE FROM locations WHERE tour_id=?", (tour["id"],))
    db.execute("DELETE FROM tours WHERE id=?", (tour["id"],))
    return {"tour_id": tour["id"], "deleted": True}


def list_notifications(db, p):
    email, role = auth.require(p.get("token"), "manager", "guide", "driver", "visitor", db=db)
    if role == "manager":
        # The manager sees the log of what was sent.
        rows = db.execute(
            "SELECT id, recipient, role, tour_id, tour_title, action, message, read, created_at "
            "FROM notifications ORDER BY id DESC LIMIT 50"
        )
    else:
        rows = db.execute(
            "SELECT id, tour_id, tour_title, action, message, read, created_at "
            "FROM notifications WHERE recipient=? ORDER BY id DESC LIMIT 50",
            (email,),
        )
    items = [dict(r) for r in rows]
    unread = sum(1 for r in items if not r["read"]) if role != "manager" else 0
    return {"items": items, "unread": unread}


def mark_notifications_read(db, p):
    email, _ = auth.require(p.get("token"), "guide", "driver", "visitor", db=db)
    cur = db.execute("UPDATE notifications SET read=1 WHERE recipient=? AND read=0", (email,))
    return {"marked": cur.rowcount}


def buy_ticket(db, p):
    visitor, _ = auth.require(p.get("token"), "visitor", db=db)
    qty = int(p["qty"])
    if qty < 1 or not p["name"].strip() or not p["phone"].strip():
        raise ValueError("Name, phone and a positive quantity are required")
    tour = db.execute(
        f"SELECT price, capacity-{SOLD} AS left FROM tours "
        "WHERE id=? AND date>=? AND status!='canceled'",
        (int(p["tour_id"]), date.today().isoformat()),
    ).fetchone()
    if not tour or tour["left"] < qty:
        raise ValueError("Tour unavailable or not enough seats")
    code = secrets.token_hex(4).upper()
    db.execute(
        "INSERT INTO tickets(code,tour_id,name,phone,qty,visitor) VALUES(?,?,?,?,?,?)",
        (code, int(p["tour_id"]), p["name"], p["phone"], qty, visitor),
    )
    return {"code": code, "total": qty * tour["price"], "status": "reserved"}


def list_my_bookings(db, p):
    # Strictly isolated to the calling visitor; manager/guide/driver cannot call this
    visitor, _ = auth.require(p.get("token"), "visitor", db=db)
    rows = db.execute(
        "SELECT tickets.code, tickets.name, tickets.phone, tickets.qty, "
        "tickets.status, tours.id AS tour_id, tours.title, tours.date, "
        "tours.time, tours.meeting_point, tours.price, tours.status AS tour_status, "
        "tours.cancel_reason, tours.lat, tours.lng "
        "FROM tickets JOIN tours ON tours.id=tickets.tour_id "
        "WHERE tickets.visitor=? ORDER BY tours.date,tours.time,tickets.code",
        (visitor,),
    )
    return [dict(row) for row in rows]


def confirm_payment(db, p):
    auth.require(p.get("token"), "manager", db=db)
    cur = db.execute("UPDATE tickets SET status='paid' WHERE code=?", (p["code"],))
    if not cur.rowcount:
        raise ValueError("Ticket not found")
    return {"status": "paid"}


def schedule(db, p):
    name, role = auth.require(p.get("token"), "manager", "guide", "driver", db=db)
    where, args = ("1=1", ()) if role == "manager" else (f"{role}=?", (name,))
    tours = [
        dict(r)
        for r in db.execute(f"SELECT *, {SOLD} AS passengers FROM tours WHERE {where} ORDER BY date,time", args)
    ]
    # Individual visitor PII is never returned to guide or driver; manager sees operational roster
    if role == "manager":
        for t in tours:
            t["guests"] = [
                dict(r)
                for r in db.execute("SELECT code,qty,status FROM tickets WHERE tour_id=?", (t["id"],))
            ]
    return tours


def add_note(db, p):
    name, role = auth.require(p.get("token"), "manager", "guide", db=db)
    cur = db.execute(
        "UPDATE tours SET notes=? WHERE id=? AND (guide=? OR ?='manager')",
        (p["note"], int(p["tour_id"]), name, role),
    )
    if not cur.rowcount:
        raise ValueError("That tour is not assigned to you")
    return {"saved": True}


def update_location(db, p):
    email, role = auth.require(p.get("token"), "guide", "driver", "visitor", db=db)
    tour_id = int(p["tour_id"])
    lat = float(p["lat"])
    lng = float(p["lng"])
    accuracy = float(p.get("accuracy", 0.0) or 0.0)
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
        raise ValueError("Invalid coordinates")
    if _tour(db, tour_id)["status"] == "canceled":
        raise ValueError("That tour has been canceled")

    if role in ("guide", "driver"):
        assigned = db.execute(
            f"SELECT 1 FROM tours WHERE id=? AND {role}=?",
            (tour_id, email),
        ).fetchone()
        if not assigned:
            raise ValueError("Tour not assigned to your account")
    elif role == "visitor":
        booked = db.execute(
            "SELECT 1 FROM tickets WHERE tour_id=? AND visitor=?",
            (tour_id, email),
        ).fetchone()
        if not booked:
            raise ValueError("No booking found for your account on this tour")

    db.execute(
        "INSERT INTO locations(tour_id, user_email, role, lat, lng, accuracy) VALUES(?,?,?,?,?,?)",
        (tour_id, email, role, lat, lng, accuracy),
    )
    return {"tour_id": tour_id, "lat": lat, "lng": lng, "status": "updated"}


def get_tour_location(db, p):
    email, role = auth.require(p.get("token"), "manager", "guide", "driver", "visitor", db=db)
    tour_id = int(p["tour_id"])

    if role == "visitor":
        # Visitors only see their own latest location ping
        row = db.execute(
            "SELECT lat, lng, accuracy, updated_at FROM locations "
            "WHERE tour_id=? AND user_email=? ORDER BY id DESC LIMIT 1",
            (tour_id, email),
        ).fetchone()
        return {"tour_id": tour_id, "my_location": dict(row) if row else None}

    if role in ("guide", "driver"):
        assigned = db.execute(
            f"SELECT 1 FROM tours WHERE id=? AND {role}=?",
            (tour_id, email),
        ).fetchone()
        if not assigned:
            raise ValueError("Tour not assigned to your account")
        # Guide and driver see their own and their partner's latest position.
        return {"tour_id": tour_id, "staff": _latest_staff_positions(db, tour_id)}

    # Manager sees the latest position of the tour's guide and driver, and
    # only a count of visitor check-ins (no visitor trails).
    row = db.execute(
        "SELECT COUNT(*) AS ping_count, MAX(updated_at) AS last_update FROM locations "
        "WHERE tour_id=? AND role='visitor'",
        (tour_id,),
    ).fetchone()
    return {
        "tour_id": tour_id,
        "staff": _latest_staff_positions(db, tour_id),
        "visitor_checkins": dict(row) if row else {"ping_count": 0, "last_update": None},
    }


def _latest_staff_positions(db, tour_id):
    rows = db.execute(
        "SELECT l.user_email, l.role, l.lat, l.lng, l.accuracy, l.updated_at FROM locations l "
        "JOIN (SELECT user_email, MAX(id) AS id FROM locations "
        "      WHERE tour_id=? AND role IN ('guide','driver') GROUP BY user_email) last "
        "ON last.id=l.id",
        (tour_id,),
    )
    return [dict(r) for r in rows]


ACTIONS = {
    f.__name__: f
    for f in (
        login,
        session_info,
        invite_member,
        list_invites,
        list_tours,
        create_tour,
        update_tour,
        cancel_tour,
        delete_tour,
        list_notifications,
        mark_notifications_read,
        buy_ticket,
        list_my_bookings,
        confirm_payment,
        schedule,
        add_note,
        update_location,
        get_tour_location,
    )
}


def main(context, payload):
    action = ACTIONS.get(payload.get("action"))
    if not action:
        return {"ok": False, "error": "Unknown action"}
    db = connect()
    try:
        db.execute("BEGIN IMMEDIATE")  # one writer at a time, so no overselling
        data = action(db, payload)
        db.execute("COMMIT")
        return {"ok": True, "data": data}
    except KeyError as e:
        return {"ok": False, "error": f"Missing field: {e.args[0]}"}
    except (ValueError, TypeError) as e:
        return {"ok": False, "error": str(e)}
    finally:
        db.close()  # an uncommitted transaction is rolled back
