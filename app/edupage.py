"""EduPage over plain HTTPS: sign in, read the grades page, turn it into grade rows.

The sign-in is EduPage's own, through edupage-api (the maintained Python client: it follows
EduPage's login changes and finds the school's subdomain from the login alone). After it, the
grades page /znamky/ carries every grade of a school year as JSON inside
`.znamkyStudentViewer({...})`; parse() maps that to the rows app/grades.py works with.

Which half-year: the school year and period (P1 = I, P2 = II) of the request a grade came in;
when EduPage sends the whole year either way, the date decides (February to August = II).
"""
import json

from app import rules as A


class SyncError(Exception):
    """A sentence for the student, never a stack trace. `fatal`: the login itself was refused,
    so trying again with the same password is pointless (and could lock the account)."""

    def __init__(self, message, fatal=False):
        super().__init__(message)
        self.fatal = fatal


def fetch(subdomain, username, password, years):
    """Log in and read the grades page for each school year and period.

    -> {"subdomain", "userid", "name", "subjects": {id: name}, "pages": [(year, "P1"|"P2", data), ...]}
    `years` may be a function of the school year EduPage reports (for the first sign-in)."""
    try:
        from edupage_api import Edupage
        from edupage_api.exceptions import BadCredentialsException, CaptchaException
    except ImportError:
        raise SyncError("Auf dem Server fehlt edupage-api (pip install -r requirements.txt)")
    edu = Edupage(request_timeout=30)
    try:
        two_factor = edu.login(username, password, subdomain or "login1")
    except BadCredentialsException:
        raise SyncError("EduPage hat Benutzername oder Passwort abgelehnt", fatal=True)
    except CaptchaException:
        raise SyncError("EduPage will ein Captcha: einmal im Browser bei EduPage anmelden, dann nochmal")
    except Exception as e:                              # a network error, a changed login page
        raise SyncError(f"EduPage-Anmeldung ging nicht ({type(e).__name__})")
    if two_factor is not None:
        raise SyncError("Dein EduPage-Konto verlangt eine Zwei-Faktor-Bestätigung. Die kann ein Server nicht geben.", fatal=True)
    sub = edu.subdomain
    data = edu.data or {}
    userid = str(data.get("userid") or "")
    if not userid.startswith("Student"):
        _logout(edu)
        raise SyncError("Das ist kein Schülerkonto. Melde dich mit deinem eigenen EduPage-Login an.", fatal=True)
    students = (data.get("dbi") or {}).get("students") or {}
    me = students.get(userid.removeprefix("Student")) or {}
    name = " ".join(x for x in (me.get("firstname"), me.get("lastname")) if x) or username
    subjects = {}
    for sid, s in ((data.get("dbi") or {}).get("subjects") or {}).items():
        if isinstance(s, dict):
            subjects[str(sid)] = s.get("name") or s.get("short") or ""
    pages = []
    if callable(years):
        try:
            current = int(edu.get_school_year())
        except Exception:
            current = None
        years = years(current)
    try:
        for year in years:
            for period in ("P1", "P2"):
                url = f"https://{sub}.edupage.org/znamky/?what=studentviewer&znamky_yearid={year}&nadobdobie={period}"
                try:
                    html = edu.session.post(url).content.decode("utf-8", "replace")
                except Exception as e:
                    raise SyncError(f"EduPage-Notenseite nicht erreichbar ({type(e).__name__})")
                data = page_data(html)
                if data is None:
                    raise SyncError("EduPage hat die Notenseite anders geschickt als erwartet")
                pages.append((year, period, data))
    finally:
        _logout(edu)
    return {"subdomain": sub, "userid": userid, "name": name, "subjects": subjects, "pages": pages}


def _logout(edu):
    try:
        edu.logout()                                     # the EduPage session ends with the read
    except Exception:
        pass


def page_data(html):
    """The JSON in `.znamkyStudentViewer({...});` of the grades page, or None."""
    i = html.find(".znamkyStudentViewer(")
    if i < 0:
        return None
    try:
        data, _ = json.JSONDecoder().raw_decode(html[i + len(".znamkyStudentViewer("):].lstrip())
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


# ---- EduPage's JSON -> Abi-Stand's rows ---------------------------------------------------

def _num(v):
    try:
        return float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return None


def _categories(data):
    """Teacher-made weighted categories (Klausuren 50 %, SoMi 50 % ...): {id: (name, weight)}.
    EduPage names this table differently across versions, so every top-level table whose name
    says "kategor" is read."""
    out = {}
    for key, table in data.items():
        if "kategor" not in key.lower():
            continue
        rows = table.items() if isinstance(table, dict) else enumerate(table if isinstance(table, list) else [])
        for cid, c in rows:
            if not isinstance(c, dict):
                continue
            cid = str(c.get("KategoriaID") or c.get("kategoriaid") or c.get("id") or cid)
            name = c.get("p_meno") or c.get("meno") or c.get("nazov") or c.get("name")
            weight = next((_num(c[k]) for k in ("p_vaha", "vaha", "percento", "weight", "p_percento") if c.get(k) is not None), None)
            if name:
                out[cid] = (str(name).strip(), weight)
    return out


def _event_category(details, cats):
    for k in ("p_kategoria", "kategoriaid", "KategoriaID", "kategoria_id", "p_kategoriaid"):
        v = details.get(k)
        if v not in (None, "", "0"):
            v = str(v)
            if v in cats:
                return cats[v]
            return (v, None) if not v.isdigit() else (None, None)
    return (None, None)


def term_of(year, period, klasse11):
    """'11.I' ... '12.II', or None outside the Qualifikationsphase."""
    grade = {klasse11: "11", klasse11 + 1: "12"}.get(year)
    if not grade:
        return None
    half = "II" if period == "P2" else "I"
    return f"{grade}.{half}"


def _half_by_date(date):
    try:
        m = int(str(date)[5:7])
    except ValueError:
        return None
    return "P2" if 2 <= m <= 8 else "P1"


def parse(pages, subjects, klasse11):
    """pages: [(year, period, data)] -> Abi-Stand rows, one per grade:
    {id, subject, term, value, scale, evWeight, category, catWeight, date, event, classAvg, flag, edupageSubject}"""
    seen = {}            # grade id -> (year, set of periods it came in, the grade, event details, cats)
    for year, period, data in pages:
        events = ((data.get("vsetkyUdalosti") or {}).get("edupage")) or {}
        cats = _categories(data)
        for z in data.get("vsetkyZnamky") or []:
            if not isinstance(z, dict) or not z.get("udalostid"):
                continue
            gid = str(z.get("znamkaid") or z.get("ZnamkaID") or f"{z['udalostid']}-{z.get('datum')}")
            details = events.get(str(z["udalostid"])) or {}
            row = seen.setdefault(gid, {"year": year, "periods": set(), "z": z, "d": details, "cats": cats})
            row["periods"].add(period)
    out = []
    for gid, r in seen.items():
        z, d = r["z"], r["d"]
        sid = str(d.get("PredmetID") or z.get("predmetid") or "")
        if not sid or sid == "vsetky":
            continue
        name = subjects.get(sid) or d.get("predmet_meno") or ""
        key = A.subject_for_edupage_name(name)
        if not key:
            continue
        date = str(z.get("datum") or d.get("p_datum") or "")[:10]
        period = next(iter(r["periods"])) if len(r["periods"]) == 1 else (_half_by_date(date) or "P1")
        term = term_of(r["year"], period, klasse11)
        if not term:
            continue
        raw = str(z.get("data") or "").strip()
        value = raw.split(" (", 1)[0].strip()
        kind = str(d.get("p_typ_udalosti") or "1")
        ev_weight = _num(d.get("p_vaha")) if kind != "2" else 20      # type 2: p_vaha is the maximum
        cat, cat_w = _event_category(d, r["cats"])
        scale = A.BY_KEY[key].get("scale") or "p15"
        flag = None
        if kind in ("2", "3"):
            flag = "scale"                       # points out of a maximum, or percent: not 0-15
        elif scale == "p15" and A.points_of(value, "p15") is None:
            flag = "scale"
        out.append({"id": "e" + gid, "subject": key, "term": term, "value": value, "scale": scale,
                    "evWeight": ev_weight if ev_weight is not None else 20, "category": cat, "catWeight": cat_w,
                    "date": date, "event": str(d.get("p_meno") or "").strip()[:120],
                    "classAvg": _num(d.get("priemer")), "flag": flag, "edupageSubject": name})
    out.sort(key=lambda g: (g["date"], g["id"]))
    return out


# ---- one sync ---------------------------------------------------------------------------

def school_years(klasse11, today):
    """The school years of Klasse 11 and 12 that have begun (one begins on 1 September)."""
    current = today.year if today.month >= 9 else today.year - 1
    return [y for y in (klasse11, klasse11 + 1) if y <= current]


