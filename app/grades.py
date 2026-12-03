"""A user's grades and their Abitur forecast.

Documents (stored per user in app/db.py):
    grades    what EduPage showed, {syncedAt, grades: [...]} (app/edupage.py writes it)
    edits     {edits: {id: {value, scale, ignore, note}}}  your corrections of an EduPage grade
    manual    {grades: [...]}                              grades you added yourself
    terms     {final: {"ma|11.I": 12}, expected: {...}}    report-card and expected term grades
    settings  {exam, eII, fixed, maturita}

compute() turns them into everything the page shows: every half-year, the 36 that count (E I), the
5 exams (E II), the grade. The page holds no rule.
"""
import copy
import re
import time

from app import rules as A

DOCS = ("grades", "edits", "manual", "terms", "settings")
DEFAULT_SETTINGS = {
    "exam": [{"subject": "de", "mode": "written", "result": None}, {"subject": "en", "mode": "written", "result": None},
             {"subject": "ph", "mode": "written", "result": None}, {"subject": "wi", "mode": "oral", "result": None},
             {"subject": "bi", "mode": "oral", "result": None}],
    "eII": {"mode": "avg", "manual": {}},
    "fixed": {},
    "maturita": None,          # the Slovak Maturita result, shown only: it adds 0 to the DIA
    "abitur": 2028,            # the Abitur year: Klasse 11 starts in September of abitur - 2
}
ABITUR_YEARS = range(2026, 2035)
SCALES = ("p15", "g6", "ignore")


def _pts(v):
    """A 0-15 whole number from a form, None for empty; ValueError otherwise."""
    if v is None or str(v).strip() == "":
        return None
    try:
        n = float(str(v).strip().replace(",", "."))
    except ValueError:
        raise ValueError("Punkte 0 bis 15")
    if not 0 <= n <= 15:
        raise ValueError("Punkte 0 bis 15")
    return A.round_half_up(n)


class Store:
    """One user's documents. Every method works on `uid` only."""

    def __init__(self, db, uid):
        self.db, self.uid = db, uid

    def read(self, name):
        return self.db.doc(self.uid, name)

    def write(self, name, data):
        self.db.put_doc(self.uid, name, data)

    def docs(self):
        return {n: self.read(n) for n in DOCS}

    # -- what the page changes ------------------------------------------------------

    def settings(self):
        st = copy.deepcopy(DEFAULT_SETTINGS)
        st.update(self.read("settings") or {})
        return st

    def terms(self):
        tm = {"final": {}, "expected": {}}
        tm.update(self.read("terms") or {})
        return tm

    def edits(self):
        return (self.read("edits") or {}).get("edits") or {}

    def manual(self):
        return [g for g in (self.read("manual") or {}).get("grades") or [] if isinstance(g, dict)]

    def imported(self):
        return [g for g in (self.read("grades") or {}).get("grades") or [] if isinstance(g, dict)]

    def set_term(self, which, subject, term, value):
        """The report-card (final) or expected grade of one half-year; None clears it."""
        if which not in ("final", "expected") or subject not in A.BY_KEY or term not in A.TERMS:
            raise ValueError("unbekanntes Fach oder Halbjahr")
        tm = self.terms()
        key = f"{subject}|{term}"
        n = _pts(value)
        if n is None:
            tm[which].pop(key, None)
        else:
            tm[which][key] = n
        self.write("terms", tm)

    def set_exam(self, slot, subject=None, result=...):
        st = self.settings()
        if not 0 <= slot < 5:
            raise ValueError("Prüfung 1 bis 5")
        exam = st["exam"]
        if subject is not None:
            if subject and subject not in A.EXAM_SLOTS[slot]:
                raise ValueError(f"Dieses Fach geht nicht als Prüfung {slot + 1}")
            exam[slot]["subject"] = subject or None
        if result is not ...:
            exam[slot]["result"] = _pts(result)
        self.write("settings", st)

    def set_abitur(self, year):
        try:
            year = int(year)
        except (TypeError, ValueError):
            raise ValueError("Abiturjahr")
        if year not in ABITUR_YEARS:
            raise ValueError("Abiturjahr 2026 bis 2034")
        st = self.settings()
        st["abitur"] = year
        st["abiturConfirmed"] = True
        self.write("settings", st)

    def set_maturita(self, value):
        st = self.settings()
        st["maturita"] = _pts(value)
        self.write("settings", st)

    def set_assumption(self, mode=None, subject=None, value=None):
        st = self.settings()
        if mode is not None:
            if mode not in ("avg", "notan", "manual"):
                raise ValueError("Annahme: avg, notan oder manual")
            st["eII"]["mode"] = mode
        if subject:
            st["eII"].setdefault("manual", {})[subject] = _pts(value) if value is not None else 10
        self.write("settings", st)

    def cycle_fixed(self, subject, term):
        """A tap on a cell of the Einbringung: zählt -> zählt nicht -> automatisch."""
        if subject not in A.BY_KEY or term not in A.TERMS:
            raise ValueError("unbekanntes Fach oder Halbjahr")
        st = self.settings()
        fx = st["fixed"].setdefault(subject, {})
        cur = fx.get(term)
        if cur is None:
            fx[term] = True
        elif cur is True:
            fx[term] = False
        else:
            del fx[term]
        if not fx:
            del st["fixed"][subject]
        self.write("settings", st)

    def save_grade(self, body):
        """The edit sheet. An EduPage grade keeps its original value: your value, scale, 'ignore' and
        note go into edits.json and win. A grade of your own lives in manual.json."""
        gid = str(body.get("id") or "")
        value = str(body.get("value") or "").strip()[:20]
        scale = body.get("scale") or "p15"
        if scale not in SCALES:
            raise ValueError("Skala: p15, g6 oder ignore")
        note = str(body.get("note") or "").strip()[:200]
        orig = next((g for g in self.imported() if g.get("id") == gid), None) if gid else None
        if orig is not None:
            e = self.edits()
            row = {"value": value if value != str(orig.get("value")) else None,
                   "scale": None if scale == "ignore" or scale == (orig.get("scale") or "p15") else scale,
                   "ignore": scale == "ignore", "note": note}
            if not row["value"] and not row["scale"] and not row["ignore"] and not note:
                e.pop(gid, None)
            else:
                e[gid] = row
            self.write("edits", {"edits": e})
            return gid
        subject = body.get("subject")
        term = body.get("term") or "11.I"
        if subject not in A.BY_KEY or term not in A.TERMS:
            raise ValueError("unbekanntes Fach oder Halbjahr")
        if not value:
            raise ValueError("Wert fehlt")
        lst = self.manual()
        old = next((g for g in lst if g.get("id") == gid), None)
        cat_w = body.get("catWeight")
        row = {"id": gid if old else "m" + _stamp(lst), "subject": subject, "term": term,
               "event": str(body.get("event") or "").strip()[:100], "category": (str(body.get("category") or "").strip() or None),
               "catWeight": float(cat_w) if cat_w not in (None, "") else None, "evWeight": 20,
               "value": value, "scale": "p15" if scale == "ignore" else scale, "ignore": scale == "ignore", "note": note,
               "date": (old or {}).get("date") or body.get("date") or "", "source": "manual"}
        if old:
            lst[lst.index(old)] = row
        else:
            lst.append(row)
        self.write("manual", {"grades": lst})
        return row["id"]

    def delete_grade(self, gid):
        """A grade of your own goes; for an EduPage grade only your correction goes (Zurücksetzen)."""
        lst = self.manual()
        if any(g.get("id") == gid for g in lst):
            self.write("manual", {"grades": [g for g in lst if g.get("id") != gid]})
            return
        e = self.edits()
        if gid in e:
            del e[gid]
            self.write("edits", {"edits": e})
            return
        raise KeyError(gid)


def _stamp(lst):
    n = int(time.time() * 1000)
    ids = {g.get("id") for g in lst}
    while f"m{n}" in ids:
        n += 1
    return str(n)


# ---- the forecast ----------------------------------------------------------------------

def effective_grades(imported, edits, manual):
    out = []
    for g in imported:
        e = edits.get(g.get("id")) or {}
        scale = e.get("scale") or g.get("scale") or "p15"
        value = e["value"] if e.get("value") not in (None, "") else g.get("value")
        # an "old 1-6 scale" edit no longer fits once EduPage shows a real point value: drop it
        if scale == "g6" and not e.get("value") and A.points_of(value, "g6") is None and A.points_of(value, "p15") is not None:
            scale = "p15"
        ignored = bool(e.get("ignore")) or scale == "ignore"
        points = None if ignored else A.points_of(value, scale)
        edited = bool(e.get("value") or e.get("scale") or e.get("ignore"))
        flag = g.get("flag")
        if edited:
            flag = None
        elif flag == "check" and A.points_of(g.get("value"), "p15") is not None and float(str(g.get("value")).replace(",", ".")) > 6:
            flag = None
        out.append({**g, "value": value, "scale": scale, "ignored": ignored, "points": points, "edited": edited,
                    "note": e.get("note") or "", "origValue": g.get("value"), "flag": flag})
    for g in manual:
        ign = bool(g.get("ignore"))
        out.append({**g, "points": None if ign else A.points_of(g.get("value"), g.get("scale") or "p15"),
                    "ignored": ign, "isManual": True, "source": "manual", "edited": False, "flag": None})
    return out


def _avg(xs):
    return sum(xs) / len(xs) if xs else None


def _est_input(gs):
    return [{"points": g.get("points"), "evWeight": g.get("evWeight") or 0, "category": g.get("category"),
             "catWeight": g.get("catWeight")} for g in gs]


def needed_for(rows, category, cat_weight, target):
    """The lowest next grade (weight 1) that lifts the half-year to `target`, or None."""
    for v in range(16):
        est = A.estimate_term(rows + [{"points": v, "evWeight": 20, "category": category, "catWeight": cat_weight}])
        if est and est["points"] >= target:
            return v
    return None


def _needs(cell):
    """Abi-Stand's "Was brauche ich?": for one and two points more, the next grade it takes."""
    est = cell["est"]
    if not est or est["points"] >= 15:
        return []
    cats = {}
    for g in cell["grades"]:
        cats.setdefault(g.get("category") or "", g.get("catWeight"))
    order = sorted(cats.items(), key=lambda kv: (-(kv[1] or 0), 0 if kv[0] else 1))
    cat = next(((n, w) for n, w in order if n and re.search(r"klausur|schriftlich|test|KA", n, re.I)), order[0] if order else ("", None))
    rows = _est_input([g for g in cell["grades"] if not g.get("ignored")])
    targets = sorted({est["points"] + 1, min(15, est["points"] + 2)})
    return [{"target": t, "category": cat[0] or None, "need": needed_for(rows, cat[0] or None, cat[1], t)} for t in targets]


def compute(docs):
    """docs: {grades, edits, manual, terms, settings} as stored -> everything the Noten page shows."""
    g_doc = docs.get("grades") or {}
    imported = [g for g in g_doc.get("grades") or [] if isinstance(g, dict)]
    edits = (docs.get("edits") or {}).get("edits") or {}
    manual = [g for g in (docs.get("manual") or {}).get("grades") or [] if isinstance(g, dict)]
    tm = {"final": {}, "expected": {}, **(docs.get("terms") or {})}
    st = copy.deepcopy(DEFAULT_SETTINGS)
    st.update(docs.get("settings") or {})
    grades = effective_grades(imported, edits, manual)

    cells = {}
    for k in A.KEYS:
        for t in A.TERMS:
            lst = [g for g in grades if g.get("subject") == k and g.get("term") == t]
            est = A.estimate_term(_est_input(lst))
            key = f"{k}|{t}"
            fin = tm["final"].get(key)
            exp = tm["expected"].get(key)
            fin = fin if isinstance(fin, (int, float)) else None
            exp = exp if isinstance(exp, (int, float)) else None
            if fin is not None:
                value, kind = fin, "final"
            elif est:
                value, kind = est["points"], "est"
            elif exp is not None:
                value, kind = exp, "expected"
            else:
                value, kind = None, None
            cells[key] = {"subject": k, "term": t, "grades": lst, "est": est, "final": fin, "expected": exp,
                          "value": value, "kind": kind, "flags": sum(1 for g in lst if g.get("flag")), "assumed": None}
    subj_avg, subj_known = {}, {}
    for k in A.KEYS:
        vals = [cells[f"{k}|{t}"]["value"] for t in A.TERMS if cells[f"{k}|{t}"]["value"] is not None]
        subj_known[k], subj_avg[k] = len(vals), _avg(vals)
    overall = _avg([cells[f"{k}|{t}"]["value"] for k in A.KEYS for t in A.TERMS
                    if cells[f"{k}|{t}"]["value"] is not None])
    # the Einbringung's values: what is known, else the subject's (or the overall) average
    values, assumed_count = {}, 0
    for k in A.KEYS:
        values[k] = {}
        for t in A.TERMS:
            c = cells[f"{k}|{t}"]
            if c["value"] is not None:
                values[k][t] = c["value"]
            else:
                a = subj_avg[k] if subj_avg[k] is not None else overall
                if a is not None:
                    values[k][t] = c["assumed"] = A.round_half_up(a)
                    assumed_count += 1
                else:
                    values[k][t] = None
    known = {k: {t: cells[f"{k}|{t}"]["value"] for t in A.TERMS if cells[f"{k}|{t}"]["value"] is not None} for k in A.KEYS}
    exam_keys = [e.get("subject") for e in st["exam"] if e.get("subject")]
    ein = {"error": "no_data"} if overall is None else A.einbringung(values, exam_keys, st["fixed"])
    exam_valid = A.exam_slots_valid(st["exam"], known)
    e2 = A.e_ii(st["exam"], st["eII"], lambda k: subj_avg[k] if subj_avg.get(k) is not None else overall)
    tot = A.total(ein["eI"], e2["eII"]) if "error" not in ein and e2["complete"] else None
    if tot:
        # passed only when every condition holds: the 36, the exams, admission, and the total
        tot["passed"] = tot["passed"] and ein["ok"] and e2["ok"] and exam_valid["ok"]
    term_avg = {t: _avg([cells[f"{k}|{t}"]["value"] for k in A.KEYS
                         if cells[f"{k}|{t}"]["value"] is not None and cells[f"{k}|{t}"]["kind"] != "expected"])
                for t in A.TERMS}
    for c in cells.values():
        c["needs"] = _needs(c)
    return {"grades": grades, "cells": cells, "subjAvg": subj_avg, "subjKnown": subj_known, "overall": overall,
            "values": values, "assumedCount": assumed_count, "ein": ein, "examValid": exam_valid, "e2": e2,
            "tot": tot, "termAvg": term_avg,
            "subjectsWithData": sum(1 for k in A.KEYS if subj_known[k] > 0),
            "totalSubjects": len(A.KEYS), "settings": st, "terms": tm,
            "syncedAt": g_doc.get("syncedAt")}
