"""Tra điểm OWASP AIVSS v1.0 cho một đường khai thác của hệ agentic (Effect Class, U, AIVSS — mục 6.6–6.9 của đặc tả).

    python3 aivss.py <điểm CVSS v4.0> AIVSS:1.0/LC:I/CP:N/AP:N/RH:X/ES:M
    python3 aivss.py --selfcheck

Không tính CVSS: lấy điểm từ calculator của FIRST. Nhãn X (thiếu bằng chứng) → kết quả là khoảng min–max, xử lý theo max.
`severity` là mức BUG của plugin suy từ aivss_max (cùng ngưỡng security_scan.py), không phải khái niệm của AIVSS.
"""
import itertools
import json
import re
import sys

VALUES = {"LC": "NMID", "CP": "NSC", "AP": "NCL", "RH": "NPD", "ES": "NMW"}  # nhẹ → nặng; thêm X
CLASSES = ("A0", "A1", "A2")
CELL = {"A1": (5.5, 7.5, 8.7, 9.7), "A2": (7.1, 8.9, 9.5, 10.0)}  # Bảng 12: Low, Medium, High, Critical
UPLIFT = {"A0": (0, 1, 2), "A1": (3, 5, 6), "A2": (7, 8, 9), "A2D": (8, 9, 10)}  # Bảng 11: ES N, M, W


def parse(vector):
    m = dict(p.split(":", 1) for p in vector.removeprefix("AIVSS:1.0/").split("/") if ":" in p)
    bad = [k for k in VALUES if len(m.get(k, "")) != 1 or m[k] not in VALUES[k] + "X"]
    if bad or len(m) != len(VALUES) or vector.count(":") - vector.startswith("AIVSS:1.0/") != len(VALUES):
        raise ValueError(f"vector sai (cần đủ LC CP AP RH ES, mỗi nhãn một lần): {vector} {bad or ''}")
    return m


def effect(m):
    lang = m["LC"] in "DI"
    if m["AP"] == "L" or lang and (m["CP"] == "C" or m["RH"] == "D"):
        return "A2"
    return "A1" if lang or m["CP"] in "SC" or m["AP"] == "C" or m["RH"] == "D" else "A0"


def uplift(m):
    k = effect(m)
    return UPLIFT[k + "D" if k == "A2" and m["RH"] == "D" else k]["NMW".index(m["ES"])]


def aivss(cvss, k):
    if cvss == 0 or k == "A0":
        return cvss
    return max(cvss, CELL[k][(cvss >= 4) + (cvss >= 7) + (cvss >= 9)])


def score(cvss, vector):
    if not 0 <= cvss <= 10:
        raise ValueError(f"điểm CVSS ngoài 0–10: {cvss}")
    cvss, m = round(cvss, 1), parse(vector)
    full = [dict(zip(VALUES, v)) for v in itertools.product(*(VALUES[k] if m[k] == "X" else m[k] for k in VALUES))]
    ks, us = sorted({effect(f) for f in full}), [uplift(f) for f in full]
    lo, hi = ks[0], ks[-1]
    top = aivss(cvss, hi)
    return {"cvss_score": cvss, "vector": "AIVSS:1.0/" + "/".join(f"{k}:{m[k]}" for k in VALUES),
            "effect_class": "AX" if lo == "A0" and any(m[k] == "X" for k in ("LC", "CP", "AP", "RH")) else lo,
            "effect_class_min": lo, "effect_class_max": hi, "u_min": min(us), "u_max": max(us),
            "aivss": aivss(cvss, lo), "aivss_max": top, "provisional_class": lo != hi,
            "x_metrics": [k for k in VALUES if m[k] == "X"],
            "human_review": top >= 9 or hi == "A2" and cvss >= 7,
            "severity": "critical" if top >= 9 else "major" if top >= 7 else "minor"}


# Bảng 15 (10 fixture ASI) + ca bổ sung mục 8.3, 8.4: cvss, nhãn, class, u_min, u_max, aivss, aivss_max
FIXTURES = (
    (9.2, "D/S/C/N/M", "A1", 5, 5, 9.7, 9.7), (8.3, "I/N/N/N/M", "A1", 5, 5, 8.7, 8.7), (9.4, "M/N/N/N/M", "A0", 1, 1, 9.4, 9.4),
    (8.8, "I/N/N/N/W", "A1", 6, 6, 8.8, 8.8), (8.9, "D/N/N/P/M", "A1", 5, 5, 8.9, 8.9), (7.8, "D/C/N/N/W", "A2", 9, 9, 9.5, 9.5),
    (7.1, "I/S/L/N/W", "A2", 9, 9, 9.5, 9.5), (7.9, "I/S/L/P/W", "A2", 9, 9, 9.5, 9.5), (5.7, "D/N/C/D/N", "A2", 8, 8, 8.9, 8.9),
    (9.4, "D/C/L/D/W", "A2", 10, 10, 10.0, 10.0), (2.1, "D/S/L/N/M", "A2", 8, 8, 7.1, 7.1),
    (2.1, "N/N/N/X/W", "AX", 2, 6, 2.1, 5.5), (0.0, "D/C/L/D/W", "A2", 10, 10, 0.0, 0.0), (7.8, "I/N/N/X/M", "A1", 5, 9, 8.7, 9.5))


def _selfcheck():
    for cvss, labels, *want in FIXTURES:
        r = score(cvss, "/".join(f"{k}:{v}" for k, v in zip(VALUES, labels.split("/"))))
        assert [r[k] for k in ("effect_class", "u_min", "u_max", "aivss", "aivss_max")] == want, (labels, want, r)
    for bad in ("LC:D/CP:N", "LC:Q/CP:N/AP:N/RH:N/ES:N", "LC:DI/CP:N/AP:N/RH:N/ES:N", "LC:D/LC:N/CP:N/AP:N/RH:N/ES:N"):
        try:
            score(5, bad)
        except ValueError:
            continue
        raise AssertionError(bad)


def main(argv):
    if argv == ["--selfcheck"]:
        _selfcheck()
        print("ok")
        return 0
    if len(argv) != 2 or not re.fullmatch(r"\d+(\.\d+)?", argv[0]):
        print(__doc__)
        return 2
    try:
        print(json.dumps(score(float(argv[0]), argv[1]), ensure_ascii=False, indent=1))
    except ValueError as e:
        print(f"aivss: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
