# -*- coding: utf-8 -*-
"""API 명세 본문 열에서 요청 필드를 읽어 구체적인 요청 예시·위반 값을 만든다 (gen_test_cases.py 보조)."""
import re

TOKEN = re.compile(r"^([a-z][a-z0-9_]*)(\[\])?(\?)?\s*(\((.*)\))?$")


def split_top(s):
    out, depth, cur = [], 0, ""
    for ch in s:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur)
    return out


def parse_fields(body):
    """body 열 문자열 → [(name, optional, note, is_list)]"""
    head = body.split("→")[0].replace("`", "").replace("**", "").strip()
    fields = []
    for tok in split_top(head):
        tok = tok.strip()
        # '+ reason(필수)' 같은 접두 제거
        tok = tok.lstrip("+ ").strip()
        m = TOKEN.match(tok)
        if not m:
            continue
        name, lst, opt, _, note = m.group(1), bool(m.group(2)), bool(m.group(3)), m.group(4), m.group(5) or ""
        fields.append((name, opt, note, lst))
    return fields


def kind(name, note=""):
    n = name.lower()
    if n == "id" or n.endswith("_id") or n.endswith("_ids"):
        return "uuid"
    if n.endswith("_at") or n in ("sold_at", "paid_at"):
        return "datetime"
    if "year_month" in n:
        return "ym"
    if n.endswith("_date") or n.startswith("date") or n in ("period_from", "period_to", "log_date"):
        return "date"
    if re.search(r"(amount|price|cost|rate_amount)$", n):
        return "money"
    if re.search(r"(percent|_rate|_pct)$", n):
        return "percent"
    if re.search(r"(qty|quantity|_kg|hours|days|area_m2|_cm)$", n):
        return "qty"
    if "/" in note:
        return "enum"
    return "text"


def sample(name, note=""):
    k = kind(name, note)
    if k == "uuid":
        return "'<uuid>'"
    if k == "datetime":
        return "'2027-05-10T09:00:00+09:00'"
    if k == "ym":
        return "'2027-03'"
    if k == "date":
        return "'2027-05-10'"
    if k == "money":
        return "100000"
    if k == "percent":
        return "20.5"
    if k == "qty":
        return "100.0"
    if k == "enum":
        first = re.split(r"[/|]", re.sub(r"[^A-Za-z0-9_/|]", "", note.split("(")[0] if "(" in note else note))[0]
        return "'%s'" % (first or "VALUE")
    if name in ("reason", "note", "details", "memo", "change_reason"):
        return "'테스트 사유'"
    return "'테스트'"


def bad_value(name, note=""):
    k = kind(name, note)
    return {
        "uuid": "'not-a-uuid'", "datetime": "'2027-13-40T99:00'", "ym": "'2027-13'", "date": "'2027-13-40'",
        "money": "-1", "percent": "101", "qty": "-1 (또는 0)", "enum": "'__INVALID__'", "text": "'' (빈 문자열)",
    }[k]


def example_body(fields, limit=7):
    if not fields:
        return ""
    parts = ["%s: %s" % (n, sample(n, note)) for (n, opt, note, lst) in fields if not opt][:limit]
    return "{" + ", ".join(parts) + "}"


def valid_steps(fields, limit=4):
    req = [(n, note) for (n, opt, note, lst) in fields if not opt]
    if req:
        omit = ", ".join(n for n, _ in req[:limit])
        bad = "; ".join("%s=%s" % (n, bad_value(n, note)) for n, note in req[:limit])
        return "정상 본문 %s 에서 ① 필수 필드를 하나씩 제거(%s) ② 형식·범위 위반 값 대입(%s)" % (example_body(fields, limit), omit, bad)
    opts = [(n, note) for (n, opt, note, lst) in fields][:limit]
    if not opts:
        return None
    bad = "; ".join("%s=%s" % (n, bad_value(n, note)) for n, note in opts)
    return "선택 필드만 있는 본문에서 형식·범위 위반 값 대입(%s)" % bad
