"""The web app with a stand-in EduPage: signing in, each account's own grades, the daily sync."""
import asyncio
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app import edupage as E
from app.server import create_app
from app.sync import TZ, Daily, sync_user

EVENTS = {
    "1": {"p_meno": "Klausur Nr. 1", "PredmetID": "11", "p_vaha": "20", "p_typ_udalosti": "1", "priemer": "9.4"},
    "2": {"p_meno": "Úvaha", "PredmetID": "12", "p_vaha": "20", "p_typ_udalosti": "1"},
}
SUBJECTS = {"11": "Mathematik", "12": "Slovenský jazyk a literatúra"}


def page(rows):
    return {"vsetkyZnamky": rows, "vsetkyUdalosti": {"edupage": EVENTS}}


class FakeEdupage:
    """Two students, jana and tomas; a password list the test can change."""

    def __init__(self):
        self.passwords = {"jana@example.org": "pw-jana", "tomas": "pw-tomas"}
        self.ids = {"jana@example.org": "Student101", "tomas": "Student202"}
        self.calls = []
        self.grades = {"jana@example.org": [{"znamkaid": "1", "udalostid": "1", "data": "12", "datum": "2026-10-02 08:00:00"},
                                            {"znamkaid": "2", "udalostid": "2", "data": "13", "datum": "2026-10-09 08:00:00"}],
                       "tomas": [{"znamkaid": "3", "udalostid": "1", "data": "7", "datum": "2026-10-02 08:00:00"}]}

    def __call__(self, subdomain, username, password, years):
        self.calls.append((subdomain, username, password))
        if self.passwords.get(username) != password:
            raise E.SyncError("EduPage hat Benutzername oder Passwort abgelehnt", fatal=True)
        return {"subdomain": "dsba", "userid": self.ids[username], "name": username.split("@")[0].title(),
                "subjects": SUBJECTS, "pages": [(2026, "P1", page(self.grades[username]))]}


NOW = datetime(2026, 12, 3, 17, 0, tzinfo=TZ)


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("ABI_INSECURE_COOKIE", "1")
    fake = FakeEdupage()
    app = create_app(tmp_path, fetcher=fake, clock=lambda: NOW, run_daily=False)
    return app, fake


def client(app):
    return TestClient(app, base_url="http://testserver")


def login(c, user, pw):
    return c.post("/api/session", json={"username": user, "password": pw})


def test_signing_in_with_edupage_creates_the_account_and_reads_the_grades(env):
    app, fake = env
    c = client(app)
    assert c.get("/api/me").status_code == 401
    r = login(c, "jana@example.org", "pw-jana")
    assert r.status_code == 200
    s = r.json()
    assert s["account"]["name"] == "Jana" and s["account"]["syncOn"] and s["account"]["count"] == 2
    assert s["cells"]["ma|11.I"]["value"] == 12
    assert s["cells"]["sk|11.I"]["value"] == 13                       # Slovak counts, in points
    assert "pw-jana" not in (app.state.db.user("dsba:Student101")["password"] or "")
    assert c.get("/api/me").json()["account"]["school"] == "dsba"


def test_a_wrong_password_creates_nothing(env):
    app, _ = env
    r = login(client(app), "jana@example.org", "nope")
    assert r.status_code == 401 and "abgelehnt" in r.json()["detail"]
    assert app.state.db.user("dsba:Student101") is None


def test_every_account_sees_and_changes_only_its_own(env):
    app, _ = env
    jana, tomas = client(app), client(app)
    login(jana, "jana@example.org", "pw-jana")
    login(tomas, "tomas", "pw-tomas")
    assert tomas.get("/api/me").json()["cells"]["ma|11.I"]["value"] == 7
    assert tomas.delete("/api/grade/e1").status_code == 404           # jana's grade id
    tomas.put("/api/term", json={"which": "final", "subject": "ma", "term": "11.I", "value": 3})
    assert jana.get("/api/me").json()["cells"]["ma|11.I"]["value"] == 12


def test_signing_in_again_lands_in_the_same_account(env):
    app, _ = env
    c = client(app)
    login(c, "jana@example.org", "pw-jana")
    c.put("/api/term", json={"which": "expected", "subject": "ph", "term": "12.II", "value": 11})
    c.delete("/api/session")
    assert c.get("/api/me").status_code == 401
    assert login(c, "jana@example.org", "pw-jana").json()["terms"]["expected"]["ph|12.II"] == 11


def test_a_refused_password_is_never_tried_again(env):
    app, fake = env
    c = client(app)
    login(c, "jana@example.org", "pw-jana")
    fake.passwords["jana@example.org"] = "changed"
    with pytest.raises(E.SyncError):
        sync_user(app.state.db, app.state.daily.vault, "dsba:Student101", fake, NOW)
    user = app.state.db.user("dsba:Student101")
    assert user["password"] is None and "abgelehnt" in user["last_error"]
    assert c.get("/api/me").json()["cells"]["ma|11.I"]["value"] == 12          # grades stay
    n = len(fake.calls)
    asyncio.run(app.state.daily.tick())
    assert len(fake.calls) == n


def test_the_daily_sync_runs_once_a_day_after_school(env, tmp_path):
    app, fake = env
    login(client(app), "jana@example.org", "pw-jana")
    clock = {"now": datetime(2026, 12, 4, 15, 0, tzinfo=TZ)}
    daily = Daily(app.state.db, app.state.daily.vault, fake, clock=lambda: clock["now"], pause=0)
    n = len(fake.calls)
    asyncio.run(daily.tick())
    assert len(fake.calls) == n                                # 15:00: school is not over
    clock["now"] = datetime(2026, 12, 4, 16, 30, tzinfo=TZ)
    asyncio.run(daily.tick())
    asyncio.run(daily.tick())
    assert len(fake.calls) == n + 1


def test_an_empty_answer_keeps_the_grades(env):
    app, fake = env
    c = client(app)
    login(c, "jana@example.org", "pw-jana")
    fake.grades["jana@example.org"] = []
    with pytest.raises(E.SyncError):
        sync_user(app.state.db, app.state.daily.vault, "dsba:Student101", fake, NOW)
    assert c.get("/api/me").json()["account"]["count"] == 2
    assert app.state.db.user("dsba:Student101")["password"]              # not fatal: keeps syncing


def test_changes_from_another_site_are_refused(env):
    app, _ = env
    c = client(app)
    login(c, "jana@example.org", "pw-jana")
    r = c.post("/api/sync/off", json={}, headers={"origin": "https://evil.example"})
    assert r.status_code == 403
    r = c.post("/api/sync/off", content="x=1", headers={"content-type": "application/x-www-form-urlencoded"})
    assert r.status_code == 415


def test_sign_in_attempts_are_limited(env):
    app, _ = env
    c = client(app)
    codes = [login(c, "jana@example.org", "wrong").status_code for _ in range(6)]
    assert codes[:5] == [401] * 5 and codes[5] == 429


def test_deleting_the_account_removes_everything(env):
    app, _ = env
    c = client(app)
    login(c, "jana@example.org", "pw-jana")
    assert c.delete("/api/account").status_code == 204
    assert app.state.db.user("dsba:Student101") is None and app.state.db.docs("dsba:Student101") == {}
    assert c.get("/api/me").status_code == 401


def test_the_abitur_year_moves_the_half_years_without_a_new_sync(env):
    app, fake = env
    c = client(app)
    login(c, "jana@example.org", "pw-jana")
    n = len(fake.calls)
    s = c.put("/api/abitur", json={"year": 2027}).json()                 # Klasse 11 was 2025/26
    assert s["cells"]["ma|12.I"]["value"] == 12 and s["cells"]["ma|11.I"]["value"] is None
    assert len(fake.calls) == n


def test_the_page_and_security_headers(env):
    app, _ = env
    r = client(app).get("/")
    assert r.status_code == 200 and "default-src 'self'" in r.headers["content-security-policy"]
    assert client(app).get("/app.js").status_code == 200 and client(app).get("/secret.key").status_code == 404
