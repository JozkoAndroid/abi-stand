"""The DIA rules of the Deutsche Schule Bratislava (app/rules.py)."""
from app import rules as A


def everything(v):
    return {k: {t: v for t in A.TERMS} for k in A.KEYS}


EXAMS = ["de", "en", "ph", "wi", "bi"]


def test_points_and_the_grade_table():
    # the Infoapp's note(E) = floor((1020 - E) / 18) / 10, 1,0 from 823
    for e in range(300, 901):
        assert A.grade_from_points(e) == max(1.0, ((1020 - e) // 18) / 10)
    assert A.grade_from_points(299) is None
    assert A.points_for_grade(2.0) == 643 and A.points_for_grade(3.9) == 301
    assert A.round_half_up(10.5) == 11 and A.round_half_up(12.5) == 13
    assert A.points_of("12") == 12 and A.points_of("16") is None and A.points_of("2-", "g6") == 10


def test_slovak_counts_in_the_36_and_can_be_the_language_with_all_four():
    # 11 subjects x 4 = 44 half-years, 36 count; Slowakisch is one of the 11 (Nov 2026)
    vals = everything(6)
    vals["sk"] = {t: 15 for t in A.TERMS}
    ein = A.einbringung(vals, EXAMS)
    assert ein["counts"]["sk"] == 4 and len(ein["picked"]) == 36
    assert ein["sum"] == 4 * 15 + 32 * 6 and ein["eI"] == A.round_half_up(ein["sum"] * 10 / 9)


def test_slovak_alone_can_be_the_foreign_language_with_four():
    vals = everything(8)
    vals["en"] = {"11.I": 8, "11.II": 8, "12.I": None, "12.II": None}      # English only twice
    ein = A.einbringung(vals, ["de", "ma", "ph", "ge", "bi"])
    assert ein["counts"]["sk"] == 4


def test_slovak_and_sport_are_never_dia_exams_and_ethik_only_late_with_a_caution():
    assert not A.exam_slots_valid([{"subject": s} for s in ("de", "sk", "ph", "wi", "bi")])["ok"]
    assert "slot4_not_sp" in A.exam_slots_valid([{"subject": s} for s in ("de", "en", "ph", "sp", "ge")])["errors"]
    v = A.exam_slots_valid([{"subject": s} for s in ("de", "en", "ph", "ge", "et")])
    assert v["ok"] and v["cautions"] == ["et_needs_approval"]
    assert not A.exam_slots_valid([{"subject": s} for s in ("de", "en", "et", "ge", "bi")])["ok"]


def test_the_three_fields_and_wirtschaft_oral_only():
    assert A.exam_slots_valid([{"subject": s} for s in EXAMS])["ok"]
    bad = A.exam_slots_valid([{"subject": s} for s in ("de", "en", "wi", "ku", "et")])["errors"]
    assert "slot3_not_wi" in bad and "field_III" in bad


def test_a_00_in_an_exam_subject_means_no_admission():
    vals = everything(9)
    vals["ph"]["12.I"] = 0
    v = A.exam_slots_valid([{"subject": s} for s in EXAMS], vals)
    assert "zero_in_exam_ph" in v["errors"]


def test_keeping_the_conditions_beats_a_higher_sum():
    # eight 00s and more: the best sum would take them where the conditions forbid it
    vals = everything(4)
    for k in ("de", "ma", "en", "ph", "wi", "bi"):
        vals[k] = {t: 12 for t in A.TERMS}
    ein = A.einbringung(vals, EXAMS)
    assert ein["counts"]["sp"] <= 3 and all(n in (0, 2, 3, 4) for n in ein["counts"].values())
    assert ein["under"] == 36 - 24 and not ein["ok"]          # 12 under 05: honestly reported


def test_categories_weigh_and_uncategorized_grades_drop_out():
    est = A.estimate_term([
        {"points": 12, "evWeight": 20, "category": "Klausur", "catWeight": 50},
        {"points": 8, "evWeight": 20, "category": "SoMi", "catWeight": 50},
        {"points": 2, "evWeight": 20, "category": None, "catWeight": None},
    ])
    assert est["avg"] == 10 and est["points"] == 10 and est["uncategorized"] == 1


def test_exams_assume_notan_or_the_average():
    slots = [{"subject": s, "result": None} for s in EXAMS]
    assert A.e_ii(slots, {"mode": "notan"}, lambda k: 3)["eII"] == 200
    assert A.e_ii(slots, {"mode": "avg"}, lambda k: 12.5)["eII"] == 13 * 5 * 4
