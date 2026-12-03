"""Signing in with EduPage, and the daily sync.

Signing in IS the first sync: the server logs in to EduPage with what the student typed. If EduPage
accepts it, the account exists (its id is the school plus EduPage's own user id, so the same
student always lands in the same account, whatever they typed as username), the password is
stored encrypted for the daily sync, and the grades are there at once.

The daily sync runs once per day per account after SYNC_HOUR (school day over, Bratislava time),
one account after another with a pause between them, so EduPage sees an ordinary visitor and not a
flood. A refused password is never tried again: the account stops syncing until its student signs
in anew, so a changed password cannot lock their EduPage account.
"""
import asyncio
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from app import edupage as E
from app.grades import Store

log = logging.getLogger("abi")
TZ = ZoneInfo("Europe/Bratislava")
SYNC_HOUR = 16
PAUSE_S = 8                      # between two accounts in the daily run


def years_to_read(now):
    """The school year running now and the one before: covers Klasse 11 and 12 for everybody."""
    current = now.year if now.month >= 9 else now.year - 1
    return [current - 1, current]


def klasse11_of(store):
    """The school year whose September starts this student's Klasse 11 (Abitur year minus 2)."""
    return int(store.settings().get("abitur") or 2028) - 2


def reparse(store):
    """The grades again from the last EduPage answer: used when the student changes their Abitur
    year, so nothing has to be fetched for it."""
    raw = store.read("raw")
    if not raw:
        return 0
    pages = [(p["year"], p["period"], p["data"]) for p in raw.get("pages") or []]
    rows = E.parse(pages, raw.get("subjects") or {}, klasse11_of(store))
    old = store.read("grades") or {}
    store.write("grades", {**old, "grades": rows})
    return len(rows)


def _store_answer(db, uid, got, now):
    store = Store(db, uid)
    before = store.imported()
    rows = E.parse(got["pages"], got["subjects"], klasse11_of(store))
    if not rows and before:
        raise E.SyncError("EduPage hat diesmal keine einzige Note geschickt. Die bisherigen bleiben stehen.")
    store.write("raw", {"at": now.isoformat(timespec="seconds"), "subjects": got["subjects"],
                        "pages": [{"year": y, "period": p, "data": d} for y, p, d in got["pages"]]})
    store.write("grades", {"syncedAt": now.isoformat(timespec="seconds"), "grades": rows})
    return len(rows)


def sign_in(db, vault, username, password, subdomain="", fetcher=E.fetch, now=None):
    """-> uid. Raises SyncError with a sentence for the page."""
    now = now or datetime.now(TZ)
    username = str(username or "").strip()[:120]
    subdomain = "".join(c for c in str(subdomain or "").strip().lower().removesuffix(".edupage.org")
                        if c.isalnum() or c == "-")[:60]
    if not username or not password:
        raise E.SyncError("Benutzername und Passwort eingeben")
    got = fetcher(subdomain, username, str(password), years_to_read(now))
    uid = f"{got['subdomain']}:{got['userid']}"
    db.upsert_user(uid, subdomain=got["subdomain"], username=username, name=got["name"][:120],
                   password=vault.seal(str(password)), last_login=now.timestamp(), fail_streak=0)
    try:
        count = _store_answer(db, uid, got, now)
    except E.SyncError as e:
        db.upsert_user(uid, last_try=now.timestamp(), last_error=str(e))
        return uid
    db.upsert_user(uid, last_sync=now.timestamp(), last_try=now.timestamp(), last_error=None, grade_count=count)
    return uid


def sync_user(db, vault, uid, fetcher=E.fetch, now=None):
    """One account's sync with its stored login. -> number of grades; SyncError when it failed,
    in which case the grades stay as they were."""
    now = now or datetime.now(TZ)
    user = db.user(uid)
    if not user or not user.get("password"):
        raise E.SyncError("Der automatische Abruf ist aus. Melde dich neu an, um ihn einzuschalten.")
    db.upsert_user(uid, last_try=now.timestamp())
    password = vault.open(user["password"])
    try:
        if password is None:
            raise E.SyncError("Das gespeicherte Passwort lässt sich nicht mehr lesen. Bitte neu anmelden.", fatal=True)
        got = fetcher(user["subdomain"], user["username"], password, years_to_read(now))
        if f"{got['subdomain']}:{got['userid']}" != uid:
            raise E.SyncError("Dieser Login gehört inzwischen zu einem anderen EduPage-Konto. Bitte neu anmelden.", fatal=True)
        count = _store_answer(db, uid, got, now)
    except E.SyncError as e:
        fields = {"last_error": str(e), "fail_streak": (user.get("fail_streak") or 0) + 1}
        if e.fatal:
            fields["password"] = None            # never retry a refused password
        db.upsert_user(uid, **fields)
        raise
    db.upsert_user(uid, last_sync=now.timestamp(), last_error=None, grade_count=count, fail_streak=0)
    return count


class Daily:
    """The once-a-day run. `running` holds the accounts being synced right now (also by hand)."""

    def __init__(self, db, vault, fetcher=E.fetch, clock=lambda: datetime.now(TZ), pause=PAUSE_S):
        self.db, self.vault, self.fetcher, self.clock, self.pause = db, vault, fetcher, clock, pause
        self.running = set()

    def due(self, user, now):
        if not user.get("password") or now.hour < SYNC_HOUR:
            return False
        last = user.get("last_try")
        return last is None or datetime.fromtimestamp(last, TZ).date() != now.date()

    async def run(self, uid):
        if uid in self.running:
            raise E.SyncError("Der Abruf läuft schon.")
        self.running.add(uid)
        try:
            return await asyncio.to_thread(sync_user, self.db, self.vault, uid, self.fetcher, self.clock())
        finally:
            self.running.discard(uid)

    async def tick(self):
        now = self.clock()
        for user in self.db.users_with_password():
            if user["id"] in self.running or not self.due(user, now):
                continue
            try:
                n = await self.run(user["id"])
                log.info("sync %s: %s grades", user["id"], n)
            except E.SyncError as e:
                log.info("sync %s: %s", user["id"], e)
            except Exception:
                log.exception("sync %s", user["id"])
            await asyncio.sleep(self.pause)

    async def forever(self):
        while True:
            try:
                await self.tick()
            except Exception:
                log.exception("daily sync")
            await asyncio.sleep(60)
