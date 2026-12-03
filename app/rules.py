"""The DIA (Deutsches Internationales Abitur) rules of the Deutsche Schule Bratislava, Abitur 2028.

Pure functions, no I/O: app/grades.py feeds them, tests/test_rules.py pins them.

Sources: "Informationen zur Qualifikationsphase der Oberstufe" (A. Bockholt), the summary PDF
(Sept 2026), the class's "DIA Abitur Infoapp" and what the teachers said in class (Nov 2026):
  - 11 subjects x 4 half-years = 44 results, 36 of them count (E I).
  - Slowakisch is one of the 11: it counts in the 36 like any subject, and it can be the foreign
    language that must count all 4 half-years. It is never a DIA exam: its own Maturita is a sixth
    exam that every student sits, and it adds 0 to the DIA (shown, never counted).
  - Musik/Kunst is one subject (ku). Sport is no exam subject (Ordnung section 5).
  - Wirtschaft is offered as an oral exam (4 or 5). Ethik only as exam 4 or 5, and only where the
    BLASchA approved it for the school: allowed here with a caution.
  - A 00 in any half-year of an exam subject means no admission to the exams.
"""
import math
import re

TERMS = ("11.I", "11.II", "12.I", "12.II")

# group: de, ma, fs (foreign language), nw (science), gw (social science), ku (music/art), sp
# field: the Aufgabenfeld I / II / III
SUBJECTS = [
    {"key": "de", "name": "Deutsch", "group": "de", "field": "I",
     "edupage": ["Nemecký jazyk", "Deutsch", "Nemecký jazyk a literatúra"]},
    {"key": "ma", "name": "Mathematik", "group": "ma", "field": "III", "edupage": ["Mathematik", "Matematika"]},
    {"key": "en", "name": "Englisch", "group": "fs", "field": "I", "edupage": ["Anglický jazyk", "Englisch", "English"]},
    {"key": "sk", "name": "Slowakisch", "group": "fs", "field": None, "noExam": True,
     "edupage": ["Slowakische Sprache und Literatur", "Slovenský jazyk a literatúra", "Slowakisch", "Slovakisch"]},
    {"key": "bi", "name": "Biologie", "group": "nw", "field": "III", "edupage": ["Biologie", "Biológia"]},
    {"key": "ph", "name": "Physik", "group": "nw", "field": "III", "edupage": ["Physik", "Fyzika"]},
    {"key": "ge", "name": "Geschichte", "group": "gw", "field": "II", "edupage": ["Geschichte", "Dejepis"]},
    {"key": "wi", "name": "Wirtschaft", "group": "gw", "field": "II", "oralOnly": True, "edupage": ["Wirtschaft", "Ekonomika"]},
    {"key": "et", "name": "Ethik", "group": "gw", "field": None, "lateExamOnly": True, "edupage": ["Etická výchova", "Ethik"]},
    {"key": "ku", "name": "Musik/Kunst", "group": "ku", "field": "I",
     "edupage": ["Výtvarná výchova", "Kunst", "Musik", "Hudobná výchova", "Darstellendes Spiel"]},
    {"key": "sp", "name": "Sport", "group": "sp", "field": None, "noExam": True,
     "edupage": ["Sport", "Telesná a športová výchova", "Telesná výchova"]},
]
BY_KEY = {s["key"]: s for s in SUBJECTS}
KEYS = [s["key"] for s in SUBJECTS]


def subject_for_edupage_name(name):
    n = str(name or "").strip().lower()
    for s in SUBJECTS:
        if any(e.lower() == n for e in s["edupage"]):
            return s["key"]
    for s in SUBJECTS:
        if any(e.lower() in n for e in s["edupage"]):
            return s["key"]
    return None


# ---- single values -----------------------------------------------------------------

def round_half_up(x):
    """"ab n,5 wird aufgerundet" (Python's round() rounds half to even)."""
    return math.floor(x + 0.5)


# old 1-6 scale (with + and -) to 0-15 points, as in the presentation's table
GRADE_TO_POINTS = {
    "1+": 15, "1": 14, "1-": 13, "2+": 12, "2": 11, "2-": 10, "3+": 9, "3": 8, "3-": 7,
    "4+": 6, "4": 5, "4-": 4, "5+": 3, "5": 2, "5-": 1, "6": 0,
}


def points_of(raw, scale="p15"):
    """A grade's value in points, or None. scale: p15 (default), g6 (old 1-6 scale), sk5 (Slovak 1-5,
    not convertible), ignore."""
    if raw is None:
        return None
    s = str(raw).strip().replace(",", ".")
    if scale in ("ignore", "sk5"):
        return None
    if scale == "g6":
        return GRADE_TO_POINTS.get(s)
    if not re.fullmatch(r"\d+(\.\d+)?", s):
        return None
    v = float(s)
    if not 0 <= v <= 15:
        return None
    return int(v) if v.is_integer() else v


# ---- half-year estimate ------------------------------------------------------------

def estimate_term(grades):
    """grades: [{points, evWeight, category, catWeight}] -> {avg, points, n, categories, uncategorized}
    or None when nothing counts. With categories (the teacher's weighted groups) the grades without
    one do not count; inside a category each grade has its EduPage weight."""
    usable = [g for g in grades if isinstance(g.get("points"), (int, float)) and not isinstance(g.get("points"), bool)]
    if not usable:
        return None
    with_cat = [g for g in usable if g.get("category")]
    categories, uncategorized = [], 0
    if with_cat:
        cats = {}
        for g in with_cat:
            c = cats.setdefault(g["category"], {"name": g["category"], "weight": g.get("catWeight") or 0,
                                                "sum": 0.0, "w": 0.0, "n": 0})
            ew = g.get("evWeight") or 0
            ew = ew if ew > 0 else 1
            c["sum"] += g["points"] * ew
            c["w"] += ew
            c["n"] += 1
        num = den = 0.0
        for c in cats.values():
            c["avg"] = c["sum"] / c["w"]
            cw = c["weight"] if c["weight"] > 0 else 1
            num += c["avg"] * cw
            den += cw
            categories.append({"name": c["name"], "weight": c["weight"], "avg": c["avg"], "n": c["n"]})
        avg = num / den
        uncategorized = len(usable) - len(with_cat)
    else:
        num = den = 0.0
        for g in usable:
            ew = g.get("evWeight") or 0
            ew = ew if ew > 0 else 1
            num += g["points"] * ew
            den += ew
        avg = num / den
    return {"avg": avg, "points": round_half_up(avg), "n": len(usable), "categories": categories,
            "uncategorized": uncategorized}


# ---- the 36 half-year results (E I) --------------------------------------------------

def einbringung(values, exam_keys, fixed=None):
    """Which 36 half-year results count, the best valid choice.

    values: {subject: {term: points or None}}; exam_keys: the 5 exam subjects (all 4 terms count);
    fixed: {subject: {term: True (must count) | False (must not)}}.
    -> {picked, sum, eI, under, zeros, counts, checks, ok} or {error, options}."""
    fixed = fixed or {}
    exam = set(k for k in (exam_keys or []) if k)
    per = {}
    for k in KEYS:
        fx = fixed.get(k) or {}
        cells = []
        for t in TERMS:
            v = (values.get(k) or {}).get(t)
            if not isinstance(v, (int, float)) or fx.get(t) is False:
                continue
            cells.append({"subject": k, "term": t, "value": v, "force": fx.get(t) is True})
        cells.sort(key=lambda c: (not c["force"], -c["value"]))     # forced first, then the best
        per[k] = cells
    options = {}
    for k in KEYS:
        avail = len(per[k])
        if k in exam or k in ("de", "ma"):
            opts = [4] if avail >= 4 else []
        else:
            opts = [0] + list(range(2, min(3 if k == "sp" else 4, avail) + 1))
        forced = sum(1 for c in per[k] if c["force"])
        options[k] = [n for n in opts if forced <= n <= avail]
    prefix = {k: [0] for k in KEYS}                 # prefix[k][n] = sum of the best n
    for k in KEYS:
        for c in per[k]:
            prefix[k].append(prefix[k][-1] + c["value"])
    max_rest = [0] * (len(KEYS) + 1)
    for i in range(len(KEYS) - 1, -1, -1):
        max_rest[i] = max_rest[i + 1] + max(options[KEYS[i]] or [0])

    best = None
    counts = {}

    def rec(i, total):
        nonlocal best
        if total > 36 or total + max_rest[i] < 36:
            return
        if i == len(KEYS):
            n = lambda k: counts.get(k, 0)
            fs, nw, gw = n("en") + n("sk"), n("bi") + n("ph"), n("ge") + n("wi") + n("et")
            if fs < 4 or not (n("en") == 4 or n("sk") == 4):
                return
            if nw < 4 or gw < 4 or n("ge") < 2 or n("ku") < 2 or fs + nw < 12:
                return
            total_sum = sum(prefix[k][n(k)] for k in KEYS)
            picked = [c for k in KEYS for c in per[k][:n(k)]]
            under = sum(1 for c in picked if c["value"] < 5)
            zeros = sum(1 for c in picked if c["value"] == 0)
            # a selection that keeps the conditions (no 00, at most 7 under 05) beats a higher sum
            # that breaks them; then the highest sum; then the fewest Unterkurse
            rank = (zeros == 0 and under <= 7, total_sum, -under, -zeros)
            if best is None or rank > best["rank"]:
                best = {"picked": picked, "sum": total_sum, "under": under, "zeros": zeros, "counts": dict(counts), "rank": rank}
            return
        k = KEYS[i]
        for c in options[k]:
            counts[k] = c
            rec(i + 1, total + c)
        counts[k] = 0

    rec(0, 0)
    if best is None:
        return {"error": "no_valid_selection", "options": options}
    picked = [{"subject": c["subject"], "term": c["term"], "value": c["value"]} for c in best["picked"]]
    e1 = round_half_up(best["sum"] * 10 / 9)
    checks = [
        {"id": "no_zero", "ok": best["zeros"] == 0, "value": best["zeros"]},
        {"id": "max_7_under", "ok": best["under"] <= 7, "value": best["under"]},
        {"id": "sum_180", "ok": best["sum"] >= 180, "value": best["sum"]},
    ]
    return {"picked": picked, "sum": best["sum"], "eI": e1, "under": best["under"], "zeros": best["zeros"],
            "counts": {k: best["counts"].get(k, 0) for k in KEYS}, "checks": checks,
            "ok": all(c["ok"] for c in checks)}


# ---- exam subjects (E II) ------------------------------------------------------------

# which subjects each of the 5 exams allows (the school's presentation and the Infoapp)
EXAM_SLOTS = (
    ("de",),
    ("ma", "en"),
    ("ma", "en", "bi", "ph", "ge"),
    ("de", "ma", "en", "bi", "ph", "ge", "wi", "et", "ku"),
    ("de", "ma", "en", "bi", "ph", "ge", "wi", "et", "ku"),
)
EXAM_MODES = ("written", "written", "written", "oral", "presentation")


def exam_slots_valid(slots, values=None):
    """slots: [{subject, result}] x5. values: {subject: {term: points}} for the admission rule
    (a 00 in any half-year of an exam subject). -> {ok, errors, cautions, fields}"""
    errs, cautions = [], []
    s = list(slots) + [None] * (5 - len(slots))
    keys = [x.get("subject") for x in s[:5] if x and x.get("subject")]
    if len(set(keys)) != len(keys):
        errs.append("duplicate_subject")
    for i in range(5):
        k = s[i] and s[i].get("subject")
        if not k:
            if i == 0:
                errs.append("slot1_de")
            continue
        if k not in BY_KEY:
            errs.append("unknown_subject")
        elif k not in EXAM_SLOTS[i]:
            errs.append(f"slot{i + 1}_not_{k}")
        elif BY_KEY[k].get("lateExamOnly"):
            cautions.append("et_needs_approval")
        if values and k in BY_KEY and any(v == 0 for v in (values.get(k) or {}).values()):
            errs.append("zero_in_exam_" + k)
    fields = []
    for k in keys:
        f = BY_KEY.get(k, {}).get("field")
        if f and f not in fields:
            fields.append(f)
    if len(keys) == 5:
        errs += ["field_" + f for f in ("I", "II", "III") if f not in fields]
    return {"ok": not errs, "errors": errs, "cautions": cautions, "fields": fields}


def e_ii(slots, assumption, avg_of):
    """The 5 exams x 4. An exam without a result is assumed: 'notan' = 10, 'manual' = the slider,
    'avg' = the subject's average so far."""
    rows = []
    for i, s in enumerate(slots):
        if not s or not s.get("subject"):
            rows.append({"slot": i + 1, "subject": None, "value": None, "assumed": False})
            continue
        if isinstance(s.get("result"), (int, float)):
            rows.append({"slot": i + 1, "subject": s["subject"], "value": s["result"], "assumed": False})
            continue
        mode = (assumption or {}).get("mode")
        if mode == "notan":
            v = 10
        elif mode == "manual":
            m = ((assumption or {}).get("manual") or {}).get(s["subject"])
            v = m if isinstance(m, (int, float)) else 10
        else:
            a = avg_of(s["subject"])
            v = round_half_up(a) if isinstance(a, (int, float)) else None
        rows.append({"slot": i + 1, "subject": s["subject"], "value": v, "assumed": True})
    vals = [r["value"] for r in rows if isinstance(r["value"], (int, float))]
    total = sum(vals)
    good = [r for r in rows if isinstance(r["value"], (int, float)) and r["value"] >= 5]
    core_good = any(r["subject"] in ("de", "ma", "en") for r in good)
    checks = [
        {"id": "three_of_five", "ok": len(good) >= 3 and core_good, "value": len(good)},
        {"id": "sum_25", "ok": total >= 25, "value": total},
    ]
    return {"rows": rows, "sum": total, "eII": total * 4, "complete": len(vals) == 5, "checks": checks,
            "ok": all(c["ok"] for c in checks)}


# ---- total ---------------------------------------------------------------------------

def grade_from_points(e):
    """823 = 1,0, every 18 points a tenth, 300 = 4,0, below: not passed (None)."""
    if e < 300:
        return None
    if e == 300:
        return 4.0
    if e >= 823:
        return 1.0
    return round(10 + math.ceil((823 - e) / 18)) / 10


def points_for_grade(grade):
    """The fewest total points for a grade: 2,0 -> 643, 3,9 -> 301."""
    if grade <= 1.0:
        return 823
    if grade >= 4.0:
        return 300
    return 823 - round((grade - 1.0) * 10) * 18


def total(e1, e2):
    e = e1 + e2
    grade = grade_from_points(e)
    nxt = round((grade - 0.1) * 10) / 10 if grade and grade > 1.0 else None
    return {"E": e, "grade": grade, "passed": e >= 300 and e1 >= 200 and e2 >= 100, "next": nxt,
            "missingForNext": points_for_grade(nxt) - e if nxt else 0,
            "checks": [{"id": "eI_200", "ok": e1 >= 200, "value": e1},
                       {"id": "eII_100", "ok": e2 >= 100, "value": e2},
                       {"id": "E_300", "ok": e >= 300, "value": e}]}
