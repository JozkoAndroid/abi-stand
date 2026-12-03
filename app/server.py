"""The web app: one page (web/), a JSON API, the daily sync in the background.

    python -m app            serves on 127.0.0.1:8020 (see README for running it publicly)

Every /api route except signing in works on the signed-in account only: there is no parameter
that names another account, so nobody can read or change anybody else's grades.

Environment:
    ABI_DATA            folder for the database and the secret key (default ./data)
    ABI_SECRET_KEY      Fernet key for the stored EduPage passwords (default: <ABI_DATA>/secret.key)
    ABI_INSECURE_COOKIE 1 for plain-http testing on localhost; never on a public address
    ABI_TRUST_PROXY     1 when behind Cloudflare: the client address comes from CF-Connecting-IP
"""
import asyncio
import os
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response

from app import edupage as E
from app.db import DB
from app.grades import Store, compute
from app.sync import TZ, Daily, reparse, sign_in
from app.vault import Vault, new_token, token_hash

WEB = Path(__file__).resolve().parent.parent / "web"
COOKIE = "abi_session"
SESSION_DAYS = 180
SYNC_COOLDOWN_S = 120
STATIC = {"app.css": "text/css", "app.js": "text/javascript", "manifest.webmanifest": "application/manifest+json",
          "icon-192.png": "image/png", "icon-512.png": "image/png", "icon-512-maskable.png": "image/png"}
CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; "
       "base-uri 'none'; form-action 'self'; frame-ancestors 'none'; object-src 'none'")


class Limiter:
    """Sign-in attempts: per address and for the whole server. A public page that tries EduPage
    logins must not become a tool to test stolen passwords against EduPage."""

    def __init__(self, per_ip=(5, 600), total=(120, 3600)):
        self.per_ip, self.total = per_ip, total
        self.hits, self.all = defaultdict(deque), deque()

    def allow(self, ip, now=None):
        now = now or time.time()
        for q, (n, window) in ((self.hits[ip], self.per_ip), (self.all, self.total)):
            while q and now - q[0] > window:
                q.popleft()
            if len(q) >= n:
                return False
        self.hits[ip].append(now)
        self.all.append(now)
        return True


def create_app(data_dir=None, fetcher=E.fetch, clock=None, run_daily=True):
    data = Path(data_dir or os.environ.get("ABI_DATA", "data"))
    db, vault = DB(data / "abi.sqlite3"), Vault(data)
    daily = Daily(db, vault, fetcher, **({"clock": clock} if clock else {}))
    limiter = Limiter()
    secure = os.environ.get("ABI_INSECURE_COOKIE") != "1"
    trust_proxy = os.environ.get("ABI_TRUST_PROXY") == "1"

    @asynccontextmanager
    async def lifespan(_app):
        task = asyncio.create_task(daily.forever()) if run_daily else None
        try:
            yield
        finally:
            if task:
                task.cancel()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.db, app.state.daily, app.state.limiter = db, daily, limiter

    @app.middleware("http")
    async def guard(request: Request, call_next):
        # a change must come from this site's own page (JSON body, same origin): no form on another
        # site can sign anybody out, sync, or delete an account
        if request.method not in ("GET", "HEAD") and request.url.path.startswith("/api/"):
            origin = request.headers.get("origin")
            host = request.headers.get("host", "")
            if origin and origin.split("://", 1)[-1] != host:
                return JSONResponse({"detail": "Fremde Herkunft"}, status_code=403)
            if request.method != "DELETE" and "application/json" not in request.headers.get("content-type", ""):
                return JSONResponse({"detail": "JSON erwartet"}, status_code=415)
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = CSP
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    def client_ip(request):
        if trust_proxy and request.headers.get("cf-connecting-ip"):
            return request.headers["cf-connecting-ip"]
        return request.client.host if request.client else "?"

    def me(request):
        token = request.cookies.get(COOKIE)
        uid = db.session_user(token_hash(token), SESSION_DAYS * 86400) if token else None
        if not uid or not db.user(uid):
            raise HTTPException(401, "Nicht angemeldet")
        return uid

    def state(uid):
        store = Store(db, uid)
        out = compute(store.docs())
        user = db.user(uid)
        out["account"] = {
            "name": user["name"], "username": user["username"], "school": user["subdomain"],
            "syncOn": bool(user["password"]), "running": uid in daily.running,
            "lastSync": _iso(user["last_sync"]), "lastTry": _iso(user["last_try"]),
            "lastError": user["last_error"], "count": user["grade_count"],
        }
        return out

    def change(request, fn):
        uid = me(request)
        try:
            fn(Store(db, uid))
        except KeyError:
            raise HTTPException(404, "Diese Note gibt es nicht")
        except (ValueError, TypeError) as e:
            raise HTTPException(400, str(e))
        return state(uid)

    # -- the page ---------------------------------------------------------------------
    @app.get("/")
    async def index():
        return FileResponse(WEB / "index.html", media_type="text/html", headers={"Cache-Control": "no-cache"})

    @app.get("/healthz")
    async def healthz():
        return {"ok": True}

    @app.get("/{name}")
    async def static(name: str):
        if name not in STATIC or not (WEB / name).exists():
            raise HTTPException(404)
        return FileResponse(WEB / name, media_type=STATIC[name], headers={"Cache-Control": "no-cache"})

    # -- signing in and out -----------------------------------------------------------
    @app.post("/api/session")
    async def login(request: Request, body: dict = None):
        b = body or {}
        if not limiter.allow(client_ip(request)):
            raise HTTPException(429, "Zu viele Anmeldeversuche. Bitte in ein paar Minuten nochmal.")
        try:
            uid = await asyncio.to_thread(sign_in, db, vault, b.get("username"), b.get("password"),
                                          b.get("school"), fetcher, (clock or (lambda: datetime.now(TZ)))())
        except E.SyncError as e:
            raise HTTPException(401 if e.fatal else 502, str(e))
        token = new_token()
        db.add_session(token_hash(token), uid)
        response = JSONResponse(state(uid))
        response.set_cookie(COOKIE, token, max_age=SESSION_DAYS * 86400, httponly=True, secure=secure,
                            samesite="lax", path="/")
        return response

    @app.delete("/api/session")
    async def logout(request: Request):
        token = request.cookies.get(COOKIE)
        if token:
            db.drop_session(token_hash(token))
        response = Response(status_code=204)
        response.delete_cookie(COOKIE, path="/")
        return response

    @app.get("/api/me")
    async def me_state(request: Request):
        return state(me(request))

    # -- grades and settings ------------------------------------------------------------
    @app.post("/api/grade")
    async def grade_save(request: Request, body: dict = None):
        return change(request, lambda g: g.save_grade(body or {}))

    @app.delete("/api/grade/{gid}")
    async def grade_delete(request: Request, gid: str):
        return change(request, lambda g: g.delete_grade(gid))

    @app.put("/api/term")
    async def term(request: Request, body: dict = None):
        b = body or {}
        return change(request, lambda g: g.set_term(b.get("which"), b.get("subject"), b.get("term"), b.get("value")))

    @app.put("/api/exam")
    async def exam(request: Request, body: dict = None):
        b = body or {}
        return change(request, lambda g: g.set_exam(int(b.get("slot", -1)), b.get("subject") if "subject" in b else None,
                                                    b["result"] if "result" in b else ...))

    @app.put("/api/assumption")
    async def assumption(request: Request, body: dict = None):
        b = body or {}
        return change(request, lambda g: g.set_assumption(b.get("mode"), b.get("subject"), b.get("value")))

    @app.post("/api/fixed")
    async def fixed(request: Request, body: dict = None):
        b = body or {}
        return change(request, lambda g: g.cycle_fixed(b.get("subject"), b.get("term")))

    @app.put("/api/maturita")
    async def maturita(request: Request, body: dict = None):
        return change(request, lambda g: g.set_maturita((body or {}).get("value")))

    @app.put("/api/abitur")
    async def abitur(request: Request, body: dict = None):
        def apply(g):
            g.set_abitur((body or {}).get("year"))
            reparse(g)
        return change(request, apply)

    # -- EduPage sync and the account -------------------------------------------------------
    @app.post("/api/sync")
    async def sync_now(request: Request):
        uid = me(request)
        last = db.user(uid).get("last_try")
        if last and time.time() - last < SYNC_COOLDOWN_S:
            raise HTTPException(429, "Gerade erst abgerufen. In zwei Minuten geht es wieder.")
        try:
            await daily.run(uid)
        except E.SyncError as e:
            out = state(uid)
            out["error"] = str(e)
            return JSONResponse(out, status_code=409)
        return state(uid)

    @app.post("/api/sync/off")
    async def sync_off(request: Request):
        uid = me(request)
        db.upsert_user(uid, password=None)
        return state(uid)

    @app.get("/api/export")
    async def export(request: Request):
        uid = me(request)
        docs = {k: v for k, v in Store(db, uid).docs().items()}
        return JSONResponse({"exportedAt": datetime.now(TZ).isoformat(timespec="seconds"), "account": uid, "docs": docs},
                            headers={"Content-Disposition": 'attachment; filename="abi-stand-sicherung.json"'})

    @app.delete("/api/account")
    async def delete_account(request: Request):
        uid = me(request)
        db.delete_user(uid)
        response = Response(status_code=204)
        response.delete_cookie(COOKIE, path="/")
        return response

    return app


def _iso(ts):
    return datetime.fromtimestamp(ts, TZ).isoformat(timespec="seconds") if ts else None
