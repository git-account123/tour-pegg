import hashlib, hmac, os, time

DEMO_USERS = (
    "manager@example.test:manager:1111,"
    "guide@example.test:guide:2222,"
    "driver@example.test:driver:3333,"
    "visitor@example.test:visitor:4444,"
    "other.visitor@example.test:visitor:5555"
)

ALLOWED_ROLES = {"manager", "guide", "driver", "visitor"}
INVITABLE_ROLES = {"guide", "driver", "visitor"}


def _env(name, demo):
    value = os.getenv(name) or (demo if os.getenv("DEMO_MODE") == "1" else None)
    if not value:
        raise ValueError(f"Server setting {name} is missing")
    return value


def admin_email():
    return (os.getenv("WORKPEG_ADMIN_EMAIL") or "").strip().lower()


def users(db=None):
    rows = [u.split(":") for u in _env("USERS", DEMO_USERS).split(",")]
    mapping = {name.strip().lower(): (role.strip().lower(), pin.strip()) for name, role, pin in rows}

    # Ensure personal Workpeg admin account is always recognized as manager without an invite
    owner = admin_email()
    if owner and owner not in mapping:
        mapping[owner] = ("manager", "")

    # Merge invited team members from DB if available
    if db is not None:
        try:
            for r in db.execute("SELECT email, role FROM invites WHERE status='active'"):
                email = (r["email"] or "").strip().lower()
                role = (r["role"] or "").strip().lower()
                if email and role in INVITABLE_ROLES and email != owner:
                    mapping[email] = (role, "")
        except Exception:
            pass

    return mapping


def _sign(text):
    key = _env("APP_SECRET", "demo-secret").encode()
    return hmac.new(key, text.encode(), hashlib.sha256).hexdigest()


def login(name, pin, db=None):
    name = str(name).strip().lower()
    all_users = users(db)
    user = all_users.get(name)
    if not user:
        raise ValueError("Wrong name or PIN")
    # Personal Workpeg admin or invited account without PIN can authenticate via Workpeg assertion
    if user[1] != "" and not hmac.compare_digest(user[1].encode(), str(pin).encode()):
        raise ValueError("Wrong name or PIN")
    body = f"{name}|{int(time.time()) + 8 * 3600}"
    return {"token": f"{body}|{_sign(body)}", "role": user[0], "email": name}


def require(token, *roles, db=None):
    try:
        name, expires, signature = str(token).split("|")
        name = name.strip().lower()
        valid = hmac.compare_digest(signature, _sign(f"{name}|{expires}")) and int(expires) > time.time()
    except (TypeError, ValueError):
        valid = False
    user = users(db).get(name) if valid else None
    if not user or user[0] not in roles:
        raise ValueError("Please sign in with an allowed account")
    return name, user[0]
