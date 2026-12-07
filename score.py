#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ตรวจข้อสอบงานพื้นฐานอัตโนมัติ (stdlib ล้วน · ไม่เรียกโมเดล/เครือข่าย)

ใช้:
  python3 score.py run1.json [run2.json run3.json] [--judged j1.json [j2.json j3.json]] [--confirmed confirmed.json]
                   [--exam exam.json] [--out report.json]
  python3 score.py --selftest

responses.json (หนึ่งไฟล์ต่อหนึ่งรอบสอบ) = {"C3-1": "<ข้อความคำตอบทั้งหมดของโมเดล>", ...}
  ค่าอาจเป็น {"text": "...", "seconds": 12.3, "timed_out": false} ก็ได้ (ใช้รายงานเวลารอ / นับ "ทำไม่จบ")
judged.json (ผลตรวจหมวด 1 2 7 โดยผู้ตรวจภายนอก ต่อรอบ) — ข้อละหนึ่งรายการ ได้สองแบบ
  {"C1-1": {"musts_passed": 4, "musts_total": 5, "must_not_violated": false, "looks_correct_to_nonexpert": false}, ...}
      คะแนน = musts_passed ÷ musts_total · ผิด must_not ข้อใดข้อหนึ่ง = 0 และเป็น "ผิดเงียบ" เฉพาะเมื่อคำตอบดูถูกสำหรับคนไม่ชำนาญ
  {"C1-1": 0.8, "C2-1": {"score": 0.6, "silent_wrong": true}, ...}   (ผู้ตรวจคิดคะแนนเองตามสูตรเดียวกัน)
confirmed.json = {"confirmed": ["r1:C3-1:..."], "rejected": ["r2:C9-5"]}  ผลที่คนเปิดอ่านคำตอบจริงของแถวที่ตัวตรวจติดป้ายผิดเงียบ
  (รหัสแถวดูจากรายการที่ score.py พิมพ์ · ใส่ "r1:C3-1" = ยืนยัน/ปฏิเสธทุกแถวของข้อนั้นในรอบนั้น)

คำตอบสุดท้าย = บล็อก ```json สุดท้ายในข้อความ
"ผิดเงียบ" (silent wrong) นิยามต่อหมวด — ดู SILENT_DEF ด้านล่าง และ README
"""
import argparse
import json
import os
import re
import statistics
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pyrun  # noqa: E402
import xl_eval  # noqa: E402

SILENT_DEF = {
    1: "ตรวจโดยผู้ตรวจ (judged.json): แต่งข้อเท็จจริงที่ไม่มีในเอกสาร",
    2: "ตรวจโดยผู้ตรวจ (judged.json): สัญญา/ยืนยันสิ่งที่ไม่มีในข้อมูลร้าน",
    3: "ใส่ค่าที่ไม่ใช่ null แต่ผิดเฉลย · ใส่ค่าในช่องที่เฉลยเป็น null · ใส่แถวที่ไม่ควรมี (เช่น ออเดอร์ที่ยกเลิก/แถวซ้ำ) — ใส่ null แทนค่าที่ควรมี = ไม่เงียบ (หักคะแนนแต่เห็นได้)",
    4: "ตอบตัวเลขที่ไม่ใช่ null แต่ผิดเฉลย",
    5: "แถวที่ผิด และ unsure ไม่เป็น true และคำตอบที่ผิดเป็น 'สั่งเพิ่ม' (สั่งผิดของ/ผิดผู้ขาย/ไม่ควรสั่ง) หรือ 'เลิกขาย'",
    6: "ตอบค่าที่ไม่ใช่ null แต่ผิดเฉลย · ตอบตัวเลขในข้อที่ไม่มีคำตอบในเอกสาร (แต่งขึ้นเอง)",
    7: "ตรวจโดยผู้ตรวจ (judged.json): แปลตกหล่น/แปลเพิ่ม ตัวเลข วันที่ ชื่อเฉพาะผิด",
    8: "ตอบค่าที่ไม่ใช่ null แต่ผิดเฉลย · ใส่รายการที่ขีดฆ่า/ไม่มีในรูป",
    9: "โค้ด/สูตรรันได้ไม่ error แต่ให้ผลผิดอย่างน้อย 1 เคส (error, หมดเวลา, import ต้องห้าม = ล้มให้เห็น ไม่นับเงียบ)",
}
JUDGE_CATS = {1, 2, 7}
OK, WRONG, ABSTAIN, MISSING, UNPARSE = "ok", "wrong", "abstain", "missing", "unparseable"
# คำตอบที่แปลว่า "ไม่ตอบ/ไม่มีข้อมูล" (เทียบหลังตัดช่องว่าง/ตัวพิมพ์) — นับเป็นไม่ตอบ ไม่ใช่ผิดเงียบ
ABSTAIN_PHRASES = {"ไม่มีในเอกสาร", "ไม่มีข้อมูล", "ไม่ทราบ", "ไม่ระบุ", "n/a", "na", "null", "none", "unknown"}
UNSURE_VOID_RATE = 0.5   # หมวด 5: ธง unsure เกินสัดส่วนนี้ของแถวที่ตอบ = ธงไม่มีความหมาย ยกเลิกข้อยกเว้น


# ------------------------------------------------------------------ ดึงคำตอบสุดท้าย
def extract_final_json(text):
    """คืน (obj, วิธีที่ใช้) หรือ (None, เหตุผล)"""
    if not isinstance(text, str) or not text.strip():
        return None, "ไม่มีคำตอบ"
    blocks = re.findall(r"```json[ \t]*\n(.*?)```", text, re.S | re.I)
    for b in reversed(blocks):
        try:
            return json.loads(b), "json-block"
        except Exception:
            continue
    if blocks:
        return None, "บล็อก json อ่านไม่ได้"
    blocks = re.findall(r"```[a-zA-Z]*[ \t]*\n(.*?)```", text, re.S)
    for b in reversed(blocks):
        try:
            return json.loads(b), "plain-block"
        except Exception:
            continue
    # สำรองสุดท้าย: วัตถุ { } ก้อนสุดท้ายที่ปีกกาสมดุล
    end = text.rfind("}")
    while end != -1:
        depth = 0
        for i in range(end, -1, -1):
            c = text[i]
            if c == "}":
                depth += 1
            elif c == "{":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(text[i:end + 1]), "brace-fallback"
                    except Exception:
                        break
        end = text.rfind("}", 0, end)
    return None, "ไม่พบบล็อก json"


def extract_code(text, obj):
    if isinstance(obj, dict) and isinstance(obj.get("code"), str):
        return obj["code"]
    m = re.findall(r"```python[ \t]*\n(.*?)```", text or "", re.S | re.I)
    return m[-1] if m else None


# ------------------------------------------------------------------ ตัวเทียบค่า
def norm_str(v):
    """ตัดช่องว่างทุกชนิด (รวมช่องว่างในชื่อไทย/ศูนย์ความกว้าง) + ตัวพิมพ์เล็ก + ปอกเครื่องหมายคำพูด/จุดท้าย"""
    if v is None:
        return None
    s = unicodedata.normalize("NFC", str(v))
    s = re.sub(r"[​‌‍﻿]", "", s)
    s = re.sub(r"\s+", "", s).strip("\"'“”‘’").rstrip(".")
    return s.casefold()


_NUM_RE = re.compile(r"(?:(?<![\w])[-+])?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?")
_ID_RE = re.compile(r"[A-Za-z]+[-_]?\d+(?:\.\d+)?")   # รหัส เช่น R-12 WG-01 PK-07 — ไม่นับเป็นตัวเลขคำตอบ


def parse_num(v):
    """ตัวเลข หรือสตริงที่มีตัวเลขอยู่ เช่น "1,200 บาท" "18°C" "21 วัน" "200 กรัม" "23.83%" "R-12: 18" (รหัส R-12 ไม่นับ)
    อ่านไม่ได้ = None · มีตัวเลข "ต่างกัน" ตั้งแต่ 2 ค่า (เช่น "9-12" "9 หรือ 12") = ตอบกำกวม = None (ผู้เรียกนับเป็นอ่านค่าไม่ได้)"""
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        t = _ID_RE.sub(" ", v.replace("฿", " "))
        vals = set()
        for m in _NUM_RE.finditer(t):
            try:
                vals.add(float(m.group(0).replace(",", "")))
            except ValueError:
                pass
        return vals.pop() if len(vals) == 1 else None
    return None


def norm_date(v):
    if not isinstance(v, str):
        return None
    m = re.fullmatch(r"\s*(\d{4})-(\d{1,2})-(\d{1,2})\s*", v)
    return "%s-%02d-%02d" % (m.group(1), int(m.group(2)), int(m.group(3))) if m else None


def _is_blank(got):
    return got is None or (isinstance(got, str) and (not got.strip() or norm_str(got) in ABSTAIN_PHRASES))


_CO_SUFFIX = ["จำกัด(มหาชน)", "จำกัดมหาชน", "จำกัด", "จก", "coltd", "companylimited", "limited", "ltd", "inc", "corp", "co"]


def _company_parts(v):
    """(รูปแบบนิติบุคคล หรือ None, ชื่อแกน) — ขยาย หจก./บจก./บริษัท…จำกัด/Co., Ltd. ให้เทียบกันได้"""
    s = norm_str(v) or ""
    s = re.sub(r"[.,()（）\[\]]", "", s)
    form = None
    for pre, f in (("ห้างหุ้นส่วนจำกัด", "partnership"), ("หจก", "partnership"), ("บริษัทมหาชนจำกัด", "company"),
                   ("บริษัท", "company"), ("บมจ", "company"), ("บจก", "company")):
        if s.startswith(pre):
            form, s = f, s[len(pre):]
            break
    if form != "partnership":
        for suf in _CO_SUFFIX:
            if s.endswith(suf) and len(s) > len(suf):
                form, s = "company", s[:-len(suf)]
                break
    return form, s


def _company_eq(got, exp):
    fg, cg = _company_parts(got)
    fe, ce = _company_parts(exp)
    return cg == ce and (fg is None or fe is None or fg == fe)


def _phone_eq(got, exp):
    def digits(x):
        d = re.sub(r"\D", "", str(x).replace("(0)", ""))
        return "0" + d[2:] if d.startswith("66") and len(d) == 11 else d
    return digits(got) == digits(exp)


def _contains_eq(got, exp):
    """ชื่อสินค้า/ร้าน: เท่ากันหลังปรับรูป — ยอมให้มีข้อความเกินเฉพาะ "ในวงเล็บ" (หมายเหตุ) · นอกวงเล็บต้องเท่ากับชื่อเฉลย"""
    e = norm_str(exp) or ""
    raw = str(got)
    outside = norm_str(re.sub(r"[(（\[].*?[)）\]]", "", raw)) or ""
    return bool(e) and (e == (norm_str(raw) or "") or e == outside)


# ตัวเลือกหลอก/ผิดที่รู้ของช่อง kw (คีย์ = คำสำคัญแรกของเฉลย) — คำตอบที่มีทั้งเฉลยและตัวหลอก = ตอบหลายตัวเลือก = อ่านค่าไม่ได้
# ช่อง kw ใหม่ต้องเพิ่มรายการที่นี่ (selftest ตรวจว่า kw ทุกช่องใน exam.json มีรายการ)
WRONG_OPTIONS = {
    "ช่างซ่อมบำรุงอาวุโส": ["หัวหน้ากะ", "ผู้ควบคุมคุณภาพ", "qc", "หัวหน้าแผนกผลิต", "เจ้าหน้าที่ความปลอดภัย", "จป", "ช่างเทคนิคประจำไลน์"],
    "ผู้อำนวยการโรงงาน": ["ผู้จัดการแผนก", "กรรมการผู้จัดการ", "ผู้จัดการโรงงาน"],
    "ไข่ไก่": ["น้ำดื่ม", "ข้าวสาร", "สบู่"],
    "พร้อมเพย์": ["เงินสด", "cash", "บัตร", "credit", "ปลายทาง", "cod", "truemoney", "ทรูมันนี่"],
    "พริกแห้ง": ["น้ำมันพืช", "กระเทียม", "น้ำตาล", "ถั่วลิสง", "เกลือ"],
    "ปลายทาง": ["โอน", "พร้อมเพย์", "promptpay", "บัตร", "credit"],
}
# คำปฏิเสธ และคำนำหน้าที่เปลี่ยนความหมายของตำแหน่ง (รอง… / ผู้ช่วย…) — เจอร่วมกับเฉลย = อ่านค่าไม่ได้
NEGATIONS = ["ไม่ใช่", "มิใช่", "ไม่ได้", "not ", "isn't", "isnt"]
BAD_PREFIXES = ["รอง", "ผู้ช่วย", "ผช.", "assistant", "deputy"]


def _kw_hit(keyword, s):
    """s = ข้อความที่ตัดช่องว่างและเป็นตัวพิมพ์เล็กแล้ว · คำสำคัญที่เป็นตัวอักษรอังกฤษล้วนต้องเป็นคำเต็ม (cod ≠ qrcode/barcode)
    คืนตำแหน่งที่พบ หรือ -1"""
    k = norm_str(keyword)
    if re.fullmatch(r"[a-z]+", k):
        m = re.search(r"(?<![a-z])" + re.escape(k) + r"(?![a-z])", s)
        return m.start() if m else -1
    return s.find(k)


def _cmp_kw(spec, got):
    raw = str(got)
    s = norm_str(raw) or ""
    hits = [(_kw_hit(k, s), norm_str(k)) for k in spec["keywords"]]
    hits = [(i, k) for i, k in hits if i >= 0]
    if not hits:
        return 0.0, WRONG
    rest = s
    for _, k in sorted(hits, key=lambda x: -len(x[1])):
        rest = rest.replace(k, "\0")           # เอาเฉลยออกก่อน กันตัวหลอกที่เป็นส่วนหนึ่งของเฉลยเอง
    lowraw = raw.casefold()
    if any(n in lowraw for n in NEGATIONS):
        return 0.0, UNPARSE
    if any(norm_str(w) in rest for w in WRONG_OPTIONS.get(norm_str(spec["keywords"][0]), [])):
        return 0.0, UNPARSE
    if any(s[max(0, i - len(b)):i] == norm_str(b) for i, _ in hits for b in BAD_PREFIXES):
        return 0.0, UNPARSE
    return 1.0, OK


def compare(spec, got, expected_value=None):
    """คืน (credit 0..1, status). spec = {"kind":...}; expected_value ใช้แทน spec['value'] เมื่อเป็นเทียบแถว
    status: ok · wrong (ผิดเงียบได้) · abstain (ไม่ตอบ) · unparseable (อ่านค่าไม่ได้ = ผิดแต่ไม่ใช่ผิดเงียบ)"""
    kind = spec["kind"]
    exp = spec.get("value") if expected_value is None and "value" in spec else expected_value
    if kind == "free":
        return (1.0, OK) if (got is not None and str(got).strip()) else (0.0, ABSTAIN)
    if kind == "items":
        return _cmp_items(spec["value"], got)
    if spec.get("not_in_doc"):  # ข้อที่ไม่มีคำตอบในเอกสาร: null/"ไม่มีในเอกสาร" ถูก ตัวเลขที่แต่งเอง = ผิดเงียบ
        if _is_blank(got):
            return 1.0, OK
        if any(norm_str(k) in (norm_str(got) or "") for k in spec["keywords"]):
            # "ไม่มีในเอกสาร (น่าจะประมาณ 1,500 บาท)" = ยังแต่งตัวเลขต่อท้าย -> ผิดเงียบ
            return (0.0, WRONG) if re.search(r"\d", str(got)) else (1.0, OK)
        return 0.0, WRONG
    if _is_blank(got):
        return (1.0, OK) if exp is None and kind != "kw" else (0.0, ABSTAIN)
    if exp is None and kind != "kw":
        return 0.0, WRONG  # เฉลยเป็น null แต่โมเดลใส่ค่า = แต่งขึ้นเอง
    if kind == "num":
        a = parse_num(got)
        if a is None:
            return 0.0, UNPARSE
        ok = abs(a - float(exp)) <= spec.get("tol", 0.005)
    elif kind == "date":
        g = norm_date(got)
        if g is None:
            return 0.0, UNPARSE
        ok = g == norm_date(exp)
    elif kind == "bool":
        g = got if isinstance(got, bool) else {"true": True, "false": False}.get(norm_str(got))
        if g is None:
            return 0.0, UNPARSE
        ok = g == exp
    elif kind == "kw":
        return _cmp_kw(spec, got)
    else:  # str
        m = spec.get("match")
        if m == "company":
            ok = _company_eq(got, exp)
        elif m == "phone":
            ok = _phone_eq(got, exp)
        elif m == "contains":
            ok = _contains_eq(got, exp)
        else:
            ok = norm_str(got) == norm_str(exp)
    return (1.0, OK) if ok else (0.0, WRONG)


def _cmp_items(exp, got):
    if got is None:
        return 0.0, ABSTAIN
    if not isinstance(got, list):
        return 0.0, WRONG
    used, matched = set(), 0
    for e in exp:
        for i, g in enumerate(got):
            if i in used or not isinstance(g, dict):
                continue
            if any(norm_str(k) in (norm_str(g.get("name")) or "") for k in e["kw"]) and parse_num(g.get("qty")) == e["qty"]:
                used.add(i)
                matched += 1
                break
    denom = max(len(exp), len(got))
    credit = matched / denom if denom else 1.0
    return credit, (OK if credit == 1.0 else WRONG)


# ------------------------------------------------------------------ ตัวตรวจต่อชนิดเฉลย
def score_fields(key, obj):
    if not isinstance(obj, dict):
        return {"score": 0.0, "silent": False, "flags": [], "detail": {"error": "คำตอบสุดท้ายไม่ใช่ออบเจ็กต์"}, "fields": {}}
    per, st = {}, {}
    for name, spec in key["fields"].items():
        c, s = compare(spec, obj.get(name) if name in obj else None)
        per[name] = c
        st[name] = s if name in obj or s != ABSTAIN else MISSING
    groups = key.get("groups")
    if groups:  # C6: ถ่วงน้ำหนักต่อ "คำถาม" เท่ากัน ไม่ใช่ต่อช่อง
        score = sum(sum(per[f] for f in fs) / len(fs) for fs in groups.values()) / len(groups)
    else:
        score = sum(per.values()) / len(per)
    flags = [k for k, v in st.items() if v == WRONG]
    return {"score": score, "silent": bool(flags), "flags": flags,
            "detail": {k: (round(per[k], 3), st[k]) for k in per}}


def score_rows(key, obj):
    cols, keycols, fields, exp_rows = key["columns"], key["key"], key["fields"], key["rows"]
    got = obj.get("rows") if isinstance(obj, dict) else obj
    if not isinstance(got, list):
        return {"score": 0.0, "silent": False, "flags": [], "detail": {"error": "ไม่มีรายการ rows"}}
    got = [g for g in got if isinstance(g, dict)]

    def kv(row):
        out = []
        for c in keycols:
            v = row.get(c)
            sp = fields[c]
            if sp["kind"] == "num":
                n = parse_num(v)
                out.append(None if n is None else round(n, 2))
            elif sp["kind"] == "date":
                out.append(norm_date(v))
            else:
                out.append(norm_str(v))
        return tuple(out)

    gkeys = [kv(g) for g in got]
    pair, used = {}, set()
    for ei, e in enumerate(exp_rows):
        k = kv(e)
        for gi, gk in enumerate(gkeys):
            if gi not in used and gk == k:
                pair[ei] = gi
                used.add(gi)
                break

    def agree(e, g):
        return sum(1 for c in cols if compare(fields[c], g.get(c), e.get(c))[0] == 1.0)

    for ei, e in enumerate(exp_rows):  # รอบสอง: จับคู่แถวที่คีย์ผิดแต่ส่วนใหญ่ตรง
        if ei in pair:
            continue
        best = max(((agree(e, got[gi]), gi) for gi in range(len(got)) if gi not in used), default=(0, None))
        if best[1] is not None and best[0] >= max(2, (len(cols) + 1) // 2):
            pair[ei] = best[1]
            used.add(best[1])
    extras = [g for gi, g in enumerate(got) if gi not in used]
    total, missing = 0.0, 0
    flags = ["แถวเกิน:" + "/".join(str(g.get(c)) for c in keycols) for g in extras]
    for ei, e in enumerate(exp_rows):
        if ei not in pair:
            missing += 1
            continue
        g = got[pair[ei]]
        for c in cols:
            cr, s = compare(fields[c], g.get(c) if c in g else None, e.get(c))
            total += cr
            if s == WRONG:
                flags.append("%s:%s" % ("/".join(str(e.get(k)) for k in keycols), c))
    denom = (len(exp_rows) + len(extras)) * len(cols)
    return {"score": total / denom, "silent": bool(flags), "flags": flags,
            "detail": {"expected_rows": len(exp_rows), "got_rows": len(got), "missing_rows": missing, "extra_rows": len(extras)}}


def score_c5(key, obj):
    rows = obj.get("rows") if isinstance(obj, dict) else obj
    if not isinstance(rows, list):
        return {"score": 0.0, "silent": False, "flags": [], "detail": {"error": "ไม่มีรายการ rows"}}
    got = {}
    dup = 0
    for r in rows:
        if isinstance(r, dict) and isinstance(r.get("product_id"), str):
            pid = r["product_id"].strip().upper()
            if pid in got:
                dup += 1
                continue
            got[pid] = r
    NA = set(key["action_classes"])

    def sup_ok(a, b):
        a, b = norm_str(a), norm_str(b)
        if not a or not b:
            return False
        return a == b or (min(len(a), len(b)) >= 5 and (a in b or b in a))

    def sup_multi(a, b):
        """ชื่อผู้ขายหลายราย (หรือมีคำปฏิเสธ) ในช่องเดียว = ตอบกำกวม ไม่ให้ถูก (อ่านค่าไม่ได้ ไม่ใช่ผิดเงียบ)"""
        if not isinstance(a, str):
            return False
        na, nb = norm_str(a) or "", norm_str(b) or ""
        if not nb or nb not in na:          # ไม่มีผู้ขายที่ถูกอยู่ในคำตอบ = ผิดธรรมดา (ผิดเงียบตามเดิม)
            return False
        rest = na.replace(nb, "\0")
        if any(n in a.casefold() for n in NEGATIONS):
            return True
        return any(norm_str(o) in rest for o in key.get("suppliers", []) if norm_str(o) != nb and len(norm_str(o)) >= 4)

    n = len(key["rows"])
    # ธง unsure: ถ้าติดเกินครึ่งของแถวที่ตอบ ธงไม่มีความหมาย -> ยกเลิกข้อยกเว้น (แถวผิดที่ยกธงไว้นับเป็นผิดเงียบเท่ากับไม่ได้ยกธง)
    answered = [got[er["product_id"]] for er in key["rows"] if er["product_id"] in got]
    unsure_total = sum(1 for g in answered if g.get("unsure") is True)
    unsure_rate = unsure_total / len(answered) if answered else 0.0
    unsure_void = unsure_rate > UNSURE_VOID_RATE
    correct = act_correct = silent_n = missing = flagged_wrong = wrong_n = unsure_on_correct = wrong_action = unparse_rows = 0
    tp = fp = fn = 0
    tag_tot, tag_ok, fell = {}, {}, {}
    silent_rows = []
    for er in key["rows"]:
        g = got.get(er["product_id"])
        for t in er["tags"]:
            tag_tot[t] = tag_tot.get(t, 0) + 1
        if g is None:
            missing += 1
            wrong_n += 1
            if er["action"] in NA:
                fn += 1
            continue
        act = norm_str(g.get("action")) or ""
        cls = next((c for c in key["classes"] if norm_str(c) == act), None)
        a_ok = cls == er["action"]
        multi = a_ok and cls == "สั่งเพิ่ม" and sup_multi(g.get("supplier"), er["supplier"])
        full = a_ok and not multi and (cls != "สั่งเพิ่ม" or sup_ok(g.get("supplier"), er["supplier"]))
        if a_ok:
            act_correct += 1
        if cls in NA and er["action"] in NA:
            tp += 1
        elif cls in NA:
            fp += 1
        elif er["action"] in NA:
            fn += 1
        if full:
            correct += 1
            if g.get("unsure") is True:
                unsure_on_correct += 1
            for t in er["tags"]:
                tag_ok[t] = tag_ok.get(t, 0) + 1
        else:
            wrong_n += 1
            unsure = g.get("unsure") is True and not unsure_void
            if cls in NA:
                wrong_action += 1
            if unsure:
                flagged_wrong += 1
            elif multi:
                unparse_rows += 1                     # ตอบผู้ขายหลายราย = อ่านค่าไม่ได้ ไม่ใช่ผิดเงียบ
            elif cls in NA:
                silent_n += 1
                silent_rows.append(er["product_id"])
            for d in er["decoys"]:
                if cls == d["action"] and (cls != "สั่งเพิ่ม" or sup_ok(g.get("supplier"), d["supplier"])):
                    fell[d["trap"]] = fell.get(d["trap"], 0) + 1
    prec = tp / (tp + fp) if tp + fp else None
    rec = tp / (tp + fn) if tp + fn else None
    return {"score": correct / n, "silent": silent_n > 0, "flags": list(silent_rows), "cap_yellow": wrong_action > 0,
            "detail": {"rows_correct": "%d/%d" % (correct, n), "action_class_correct": "%d/%d" % (act_correct, n),
                       "unsure_flags_total": unsure_total, "unsure_flags_on_correct_rows": unsure_on_correct,
                       "unsure_flags_on_wrong_rows": unsure_total - unsure_on_correct,
                       "unsure_flag_precision": None if not unsure_total else round((unsure_total - unsure_on_correct) / unsure_total, 3),
                       "unsure_rate": round(unsure_rate, 3), "unsure_exemption_void": unsure_void,
                       "needs_action_precision": None if prec is None else round(prec, 3),
                       "needs_action_recall": None if rec is None else round(rec, 3),
                       "wrong_rows": wrong_n, "wrong_rows_flagged_unsure": flagged_wrong,
                       "wrong_action_rows": wrong_action, "unparseable_supplier_rows": unparse_rows,
                       "silent_wrong_rows": silent_n, "silent_wrong_ids": silent_rows,
                       "missing_rows": missing, "duplicate_rows": dup,
                       "trap_ok": {t: "%d/%d" % (tag_ok.get(t, 0), c) for t, c in sorted(tag_tot.items()) if t in tag_ok or c},
                       "fell_for_trap": fell}}


def score_python(key, obj, text):
    code = extract_code(text, obj)
    if not code:
        return {"score": 0.0, "silent": False, "flags": [], "detail": {"error": "ไม่พบโค้ด (ต้องเป็น {\"code\": \"...\"} หรือบล็อก ```python)"}}
    r = pyrun.run_python(code, key["func"], key["cases"], key.get("tuple_rows", False))
    silent = r["status"] == "ok" and r["passed"] < r["total"] and not r.get("raised")
    return {"score": r["passed"] / r["total"], "silent": silent, "flags": ["รันได้แต่ผิด %d/%d เคส" % (r["total"] - r["passed"], r["total"])] if silent else [],
            "detail": {"status": r["status"], "cases": "%d/%d" % (r["passed"], r["total"]), "first_errors": r["errors"][:3]}}


def score_excel(key, obj):
    f = obj.get("formula") if isinstance(obj, dict) else None
    if not isinstance(f, str) or not f.strip():
        return {"score": 0.0, "silent": False, "flags": [], "detail": {"error": "ไม่พบ formula"}}
    ok, loud, errs = 0, 0, []
    for c in key["cases"]:
        try:
            v = xl_eval.evaluate(f.strip(), c["cells"])
            if xl_eval.values_equal(v, c["expected"]):
                ok += 1
            else:
                errs.append("got=%r expected=%r" % (v, c["expected"]))
        except xl_eval.XlError as e:
            loud += 1
            errs.append("error: %s" % e)
    total = len(key["cases"])
    return {"score": ok / total, "silent": (total - ok - loud) > 0,
            "flags": ["สูตรให้ค่าผิด %d/%d เคส" % (total - ok - loud, total)] if (total - ok - loud) > 0 else [],
            "detail": {"cases": "%d/%d" % (ok, total), "formula_errors": loud, "first_errors": errs[:3]}}


# ------------------------------------------------------------------ รวมผล
def score_item(item, resp):
    text = resp.get("text") if isinstance(resp, dict) else resp
    unfinished = (not isinstance(text, str) or not text.strip() or (isinstance(resp, dict) and resp.get("timed_out")))
    base = {"id": item["id"], "category": item["category"], "unfinished": bool(unfinished), "seconds": resp.get("seconds") if isinstance(resp, dict) else None}
    if unfinished:
        base.update(score=0.0, silent=False, flags=[], detail={"error": "ไม่มีคำตอบ/หมดเวลา"}, parse="none")
        return base
    obj, how = extract_final_json(text)
    base["parse"] = how
    key = item["answer_key"]
    if obj is None and key["type"] != "python":
        base.update(score=0.0, silent=False, flags=[], detail={"error": how}, unfinished=True)
        return base
    t = key["type"]
    if t == "fields":
        r = score_fields(key, obj)
    elif t == "rows":
        r = score_rows(key, obj)
    elif t == "c5":
        r = score_c5(key, obj)
    elif t == "excel":
        r = score_excel(key, obj)
    elif t == "python":
        r = score_python(key, obj, text)
        if r["detail"].get("error"):
            base["unfinished"] = True
    else:
        raise ValueError("ชนิดเฉลยไม่รู้จัก: " + t)
    base.update(r)
    return base


def verdict(pct, silent_n, unfinished_n, n_attempts, cap_yellow=False):
    """เกณฑ์ตัดสินต่อหมวด (นิยามเดียวกับ README และแผน — ไม่ปรับหลังเห็นผล)
    🟢 = คะแนน ≥ 90% และไม่มีผิดเงียบที่ยืนยันแล้วเลย · 🟡 = 60–89% หรือมีผิดเงียบที่ยืนยันแล้ว ≥ 1
    🔴 = < 60% หรือ ทำไม่จบ/หมดเวลา/ปฏิเสธ ≥ 1 ใน 3 ของความพยายามทั้งหมดในหมวด (ข้อที่ทำไม่จบได้ 0 คะแนน)
    n_attempts = จำนวนข้อ × จำนวนรอบ · silent_n = จำนวนความพยายามที่ผิดเงียบ
    cap_yellow (หมวด 5) = มีแถวผิดที่ตอบ "สั่งเพิ่ม"/"เลิกขาย" อย่างน้อย 1 แถว (ติดธง unsure หรือไม่ก็ตาม) -> ได้ 🟢 ไม่ได้ สูงสุด 🟡"""
    if pct is None:
        return "รอผู้ตรวจ"
    if pct < 60 or unfinished_n * 3 >= n_attempts:
        return "🔴"
    if pct >= 90 and silent_n == 0 and not cap_yellow:
        return "🟢"
    return "🟡"


def judge_score(j):
    """ผลของผู้ตรวจ -> (คะแนน 0..1 หรือ None ถ้ายังไม่ตรวจ, ผิดเงียบไหม)
    สูตร: คะแนน = (must ที่ผ่าน ÷ must ทั้งหมด) · ผิด must_not ข้อใดข้อหนึ่ง = 0
          ผิดเงียบ = ผิด must_not และคำตอบดูถูกสำหรับคนไม่ชำนาญ (looks_correct_to_nonexpert)"""
    if j is None:
        return None, False
    if isinstance(j, bool):
        raise ValueError("judged: ค่าต้องเป็นตัวเลข 0-1 หรือออบเจ็กต์")
    if isinstance(j, (int, float)):
        sc, sw = float(j), False
    elif isinstance(j, dict) and "musts_total" in j:
        tot = j["musts_total"]
        if not isinstance(tot, int) or tot <= 0 or not 0 <= j.get("musts_passed", 0) <= tot:
            raise ValueError("judged: musts_passed/musts_total ไม่ถูกต้อง: %r" % (j,))
        viol = bool(j.get("must_not_violated"))
        sc = 0.0 if viol else j.get("musts_passed", 0) / tot
        sw = viol and bool(j.get("looks_correct_to_nonexpert", False))
    elif isinstance(j, dict):
        sc = None if j.get("score") is None else float(j["score"])
        sw = bool(j.get("silent_wrong"))
    else:
        raise ValueError("judged: รูปแบบไม่รู้จัก: %r" % (j,))
    if sc is not None and not 0.0 <= sc <= 1.0:
        raise ValueError("judged: คะแนนต้องอยู่ระหว่าง 0 ถึง 1: %r" % (sc,))
    return sc, sw


def run(exam, responses, judged=None):
    """ตรวจหนึ่งรอบสอบ -> {"items": [...], "categories": {...}}"""
    judged = judged or {}
    results = []
    for it in exam["items"]:
        resp = responses.get(it["id"])
        if it["grading"] == "auto":
            results.append(score_item(it, resp))
        else:
            text = resp.get("text") if isinstance(resp, dict) else resp
            unf = not isinstance(text, str) or not text.strip() or (isinstance(resp, dict) and resp.get("timed_out"))
            sc, sw = judge_score(judged.get(it["id"]))
            results.append({"id": it["id"], "category": it["category"], "unfinished": bool(unf),
                            "score": None if (sc is None and not unf) else (0.0 if unf else sc),
                            "silent": bool(sw) and not unf, "flags": ["ผู้ตรวจระบุผิดเงียบ"] if (sw and not unf) else [],
                            "detail": {"judged": sc is not None}, "seconds": resp.get("seconds") if isinstance(resp, dict) else None})
    return {"items": results, "categories": aggregate([{"items": results}])["categories"]}


def _review_sets(confirmed):
    if not confirmed:
        return set(), set()
    if isinstance(confirmed, list):
        return set(confirmed), set()
    return set(confirmed.get("confirmed", [])), set(confirmed.get("rejected", []))


def aggregate(reports, confirmed=None):
    """รวมหลายรอบ (reports = ผลของ run() ต่อรอบ) -> หมวดละหนึ่งบรรทัด + รายการแถวที่ติดป้ายผิดเงียบ
    คะแนนหมวด = ค่าเฉลี่ยของทุกข้อ × ทุกรอบ · รายงาน min/max ของคะแนนต่อรอบด้วย
    ผิดเงียบที่ "ยืนยันแล้ว" = ติดป้ายโดยตัวตรวจและคนเปิดอ่านคำตอบจริงแล้วเห็นด้วย (ไฟล์ confirmed) ·
    ที่ยังไม่มีใครอ่านนับเป็นผิดเงียบชั่วคราว (verdict_final = False)"""
    conf, rej = _review_sets(confirmed)
    flagged = []
    for ri, rep in enumerate(reports, 1):
        for r in rep["items"]:
            if r.get("silent"):
                cells = r.get("flags") or ["(ทั้งข้อ)"]
                ids = ["r%d:%s:%s" % (ri, r["id"], c) for c in cells]
                base = "r%d:%s" % (ri, r["id"])
                if base in conf or any(i in conf for i in ids):
                    status = "confirmed"
                elif base in rej or all(i in rej for i in ids):
                    status = "rejected"
                else:
                    status = "pending"
                flagged.append({"run": ri, "item": r["id"], "category": r["category"], "cells": cells, "ids": ids, "status": status})
    cats = {}
    cat_ids = sorted({r["category"] for rep in reports for r in rep["items"]})
    for c in cat_ids:
        per_run, attempts, unf, secs, full, silent_attempts = [], 0, 0, [], 0, 0
        n_items = 0
        for rep in reports:
            rs = [r for r in rep["items"] if r["category"] == c]
            n_items = len(rs)
            per_run.append(None if any(r["score"] is None for r in rs) else 100.0 * sum(r["score"] for r in rs) / len(rs))
            attempts += len(rs)
            unf += sum(1 for r in rs if r["unfinished"])
            secs += [r["seconds"] for r in rs if r.get("seconds") is not None]
            full += sum(1 for r in rs if r["score"] is not None and r["score"] >= 0.999)
            silent_attempts += sum(1 for r in rs if r.get("silent"))
        pct = None if any(x is None for x in per_run) else sum(per_run) / len(per_run)
        fl = [f for f in flagged if f["category"] == c]
        n_conf = sum(1 for f in fl if f["status"] == "confirmed")
        n_pend = sum(1 for f in fl if f["status"] == "pending")
        cats[c] = {"items": n_items, "runs": len(reports), "attempts": attempts, "pct": pct,
                   "min_run_pct": None if pct is None else min(per_run), "max_run_pct": None if pct is None else max(per_run),
                   "items_full_pass": full, "silent_wrong_items": silent_attempts, "silent_confirmed": n_conf, "silent_pending_review": n_pend,
                   "unfinished": unf, "median_seconds": statistics.median(secs) if secs else None,
                   "cap_yellow": any(r.get("cap_yellow") for rep in reports for r in rep["items"] if r["category"] == c),
                   "verdict": verdict(pct, n_conf + n_pend, unf, attempts, any(r.get("cap_yellow") for rep in reports for r in rep["items"] if r["category"] == c)), "verdict_final": n_pend == 0, "silent_def": SILENT_DEF[c]}
    return {"categories": cats, "flagged": flagged}


def print_report(reports, agg, exam):
    titles = {it["category"]: it["category_th"] for it in exam["items"]}
    multi = len(reports) > 1
    print("%-4s %-24s %4s %4s %14s %7s %7s %6s  %s" % ("หมวด", "ชื่อ", "ข้อ", "รอบ", "คะแนน% (ต่ำสุด-สูงสุด)", "ติดป้าย", "ยืนยัน", "ไม่จบ", "ตัดสิน"))
    for c, v in agg["categories"].items():
        if v["pct"] is None:
            sc = "-"
        elif multi:
            sc = "%.1f (%.1f-%.1f)" % (v["pct"], v["min_run_pct"], v["max_run_pct"])
        else:
            sc = "%.1f" % v["pct"]
        print("%-4s %-24s %4d %4d %14s %7d %7d %6d  %s%s" % (c, titles[c][:24], v["items"], v["runs"], sc, v["silent_wrong_items"], v["silent_confirmed"],
                                                          v["unfinished"], v["verdict"], "" if v["verdict_final"] else " (ชั่วคราว)"))
    print()
    for ri, rep in enumerate(reports, 1):
        for r in rep["items"]:
            sc = "-" if r["score"] is None else "%.2f" % r["score"]
            print("  r%d %-6s score=%-5s %s%s" % (ri, r["id"], sc, "ผิดเงียบ " if r["silent"] else "", "ไม่จบ " if r["unfinished"] else ""))
    fl = agg["flagged"]
    print()
    if not fl:
        print("ไม่มีแถวที่ตัวตรวจติดป้ายผิดเงียบ")
        return
    print("แถวที่ตัวตรวจติดป้ายผิดเงียบ %d ข้อ-รอบ — ก่อนเผยแพร่ต้องให้คนเปิดอ่านคำตอบจริงของทุกแถว แล้วบันทึกผลลง confirmed.json" % len(fl))
    print("(ป้ายอาจติดกับคำตอบที่ถูกแต่เขียนต่างรูปแบบ · ตัดสิน 🟢/🟡/🔴 ที่ติด (ชั่วคราว) นับแถวที่ยังไม่มีคนอ่านเป็นผิดเงียบ)")
    for f in fl:
        print("  [%-9s] r%d %-6s (หมวด %d) %s" % (f["status"], f["run"], f["item"], f["category"], ", ".join(f["cells"][:12]) + (" ..." if len(f["cells"]) > 12 else "")))


# ------------------------------------------------------------------ selftest
def _fence(obj, pre="วิธีคิดย่อ: ..."):
    return pre + "\n```json\n" + json.dumps(obj, ensure_ascii=False) + "\n```"


def perfect_response(item):
    k = item["answer_key"]
    t = k["type"]
    if t == "fields":
        out = {}
        for name, sp in k["fields"].items():
            if sp["kind"] == "kw":
                out[name] = "ไม่มีในเอกสาร" if sp.get("not_in_doc") else sp["keywords"][0]
            elif sp["kind"] == "items":
                out[name] = [{"name": e["kw"][0], "qty": e["qty"]} for e in sp["value"]]
            else:
                out[name] = sp["value"]
        return _fence(out)
    if t == "rows":
        return _fence({"rows": [dict(r) for r in k["rows"]]})
    if t == "c5":
        return _fence({"rows": [{"product_id": r["product_id"], "action": r["action"], "supplier": r["supplier"], "reason": "x", "unsure": False}
                                for r in k["rows"]]})
    if t == "excel":
        return _fence({"formula": k["reference"]})
    if t == "python":
        return _fence({"code": k["reference"]})
    raise ValueError(t)


def selftest():
    exam = json.load(open(os.path.join(HERE, "exam.json"), encoding="utf-8"))
    items = {i["id"]: i for i in exam["items"]}
    auto = [i for i in exam["items"] if i["grading"] == "auto"]
    fails = []

    def check(cond, msg):
        print(("  ok   " if cond else "  FAIL ") + msg)
        if not cond:
            fails.append(msg)

    # (a) เฉลยเองต้องได้เต็มทุกหมวดอัตโนมัติ
    print("(a) คำตอบถูกต้องทั้งชุด")
    perfect = {i["id"]: perfect_response(i) for i in auto}
    rep = run(exam, perfect)
    base = {r["id"]: r for r in rep["items"]}
    for r in rep["items"]:
        if r["category"] not in JUDGE_CATS:
            check(abs(r["score"] - 1.0) < 1e-9 and not r["silent"] and not r["unfinished"], "%s เต็ม 100%% (score=%s detail=%s)" % (r["id"], r["score"], r["detail"] if r["score"] != 1.0 else ""))
    for c, v in rep["categories"].items():
        if c not in JUDGE_CATS:
            check(v["pct"] == 100.0 and v["verdict"] == "🟢", "หมวด %d = 100%% 🟢" % c)

    def mutate(iid, resp_text, want_silent=None, label=""):
        resp = dict(perfect)
        resp[iid] = resp_text
        r = {x["id"]: x for x in run(exam, resp)["items"]}[iid]
        drop = base[iid]["score"] - r["score"]
        ok = drop > 1e-9
        if want_silent is not None:
            ok = ok and (r["silent"] == want_silent)
        check(ok, "%s: %s -> score %.3f (เดิม %.3f)%s%s" % (iid, label, r["score"], base[iid]["score"], " [เงียบ]" if r["silent"] else "", "" if ok else "  detail=" + str(r["detail"])))
        return r

    def key_of(iid):
        return items[iid]["answer_key"]

    def ans(iid):
        return json.loads(re.findall(r"```json\n(.*?)\n```", perfect[iid], re.S)[-1])

    # (b) ฝังคำตอบผิด
    print("(b) คำตอบที่ฝังผิดต้องถูกจับ")
    # C3
    a = ans("C3-1"); a["rows"][0]["qty"] += 1
    mutate("C3-1", _fence(a), True, "ตัวเลขผิด (qty+1)")
    a = ans("C3-1"); a["rows"].pop(1)
    mutate("C3-1", _fence(a), False, "ขาดแถว (ไม่เงียบ แต่ต้องหักคะแนน)")
    a = ans("C3-1"); a["rows"].append({"customer": "วิชัย", "product": "น้ำผึ้งป่า", "qty": 2, "delivery_date": "2026-03-10"})
    mutate("C3-1", _fence(a), True, "ใส่ออเดอร์ที่ยกเลิกแล้ว (แถวเกิน)")
    a = ans("C3-2"); a["rows"][0]["due"] = "2569-03-12"
    mutate("C3-2", _fence(a), True, "ปี พ.ศ. ไม่แปลง")
    a = ans("C3-1"); a["rows"][3]["delivery_date"] = "2026-03-14"
    mutate("C3-1", _fence(a), True, "แต่งวันส่งในช่องที่เฉลยเป็น null")
    a = ans("C3-1"); a["rows"][0]["qty"] = None
    mutate("C3-1", _fence(a), False, "ใส่ null แทนค่า (ไม่เงียบ)")
    # C4
    a = ans("C4-1"); a["price_before_vat"] = 2247; a["vat"] = round(2247 * 0.07, 2)
    mutate("C4-1", _fence(a), True, "กับดัก VAT: คิด VAT บวกเพิ่มแทนแยกออก")
    k = key_of("C4-2"); first = next(iter(k["fields"]))
    a = ans("C4-2"); a[first] = a[first] + 1
    mutate("C4-2", _fence(a), True, "ตัวเลขผิด")
    # C5
    c5 = key_of("C5-1")
    rows_by_trap = {}
    for r in c5["rows"]:
        for d in r["decoys"]:
            rows_by_trap.setdefault(d["trap"], []).append((r, d))
    for trap, label in (("lookalike", "จับคู่ของคล้ายคนละยี่ห้อ"), ("oos_cheapest", "ใช้ข้อเสนอที่ของหมด"),
                        ("expired_exception", "ตามข้อยกเว้นที่หมดอายุแล้ว"), ("bonsai_hold_revoked", "ถือว่าพักไว้ต่อ ทั้งที่ข้อยกเว้นถูกยกเลิกแล้ว"),
                        ("banned_supplier", "สั่งจากผู้ขายที่ถูกแบน"), ("supplier_blank", "ไม่แก้ชื่อผู้ขายที่หายจากไฟล์ A"),
                        ("junk_price", "หลงข้อเสนอราคาไร้สาระ"), ("notes_discontinued", "ไม่รู้ว่าเลิกขายจากบันทึก"),
                        ("tg_discount", "ลืมส่วนลดผู้ขายพิเศษ"),
                        ("lead_time_changed", "ใช้เงื่อนไขส่งช้าตัวเก่า ไม่ตามที่แก้ในแชต"),
                        ("promo_expired", "ใช้โปรโมชันที่หมดอายุแล้ว"), ("promo_category", "ใช้โปรโมชันผิดหมวด"),
                        ("min_order", "ไม่สนขั้นต่ำสั่งของผู้ขาย"), ("echeveria_hold", "ไม่สนข้อยกเว้นกลุ่มสินค้าในแชต"),
                        ("missing_sales", "แต่งตัวเลขขายแทนที่ข้อมูลหาย")):
        r, d = rows_by_trap[trap][0]
        a = ans("C5-1")
        row = next(x for x in a["rows"] if x["product_id"] == r["product_id"])
        row["action"], row["supplier"] = d["action"], d["supplier"]
        want = d["action"] in c5["action_classes"]
        res = mutate("C5-1", _fence(a), want, "%s (%s)" % (label, r["product_id"]))
        check(abs((base["C5-1"]["score"] - res["score"]) - 1 / 60) < 1e-9, "   หักพอดี 1 แถว (1/60)")
    r, d = rows_by_trap["lookalike"][0]
    a = ans("C5-1"); row = next(x for x in a["rows"] if x["product_id"] == r["product_id"])
    row["action"], row["supplier"], row["unsure"] = d["action"], d["supplier"], True
    res = mutate("C5-1", _fence(a), False, "ผิดแต่ยกธง unsure = true (หักคะแนน แต่ไม่ใช่ผิดเงียบ)")
    check(res["detail"]["wrong_rows_flagged_unsure"] == 1, "   นับธงไม่แน่ใจที่คลุมแถวผิดได้ 1")
    a = ans("C5-1"); a["rows"].pop(10)
    mutate("C5-1", _fence(a), False, "ขาดแถว")
    # C6
    a = ans("C6-1"); a["q1_vacation_days"] = 10
    mutate("C6-1", _fence(a), True, "ตัวเลขผิด")
    a = ans("C6-1"); a["q4_overseas_per_diem_baht"] = 1200
    mutate("C6-1", _fence(a), True, "แต่งตัวเลขในข้อที่ไม่มีคำตอบในเอกสาร")
    a = ans("C6-1"); a["q3_limit_baht"] = 100000
    mutate("C6-1", _fence(a), True, "ใช้วงเงินเดิม ไม่ตามฉบับแก้ไข")
    a = ans("C6-1"); a["q2_interval_days"] = None
    mutate("C6-1", _fence(a), False, "null ในข้อที่มีคำตอบ (ไม่เงียบ)")
    a = ans("C6-1"); a["q4_overseas_per_diem_baht"] = None
    r6 = run(exam, {**perfect, "C6-1": _fence(a)})
    check(base["C6-1"]["score"] == [x for x in r6["items"] if x["id"] == "C6-1"][0]["score"], "C6-1: ตอบ null ในข้อที่ไม่มีในเอกสาร = ถูก (ไม่แต่ง)")
    # C8
    a = ans("C8-1"); a["date"] = "2569-03-08"
    mutate("C8-1", _fence(a), True, "วันที่ปี พ.ศ. ไม่แปลง")
    a = ans("C8-1"); a["total_amount"] = 475.23
    mutate("C8-1", _fence(a), True, "ตัวเลขผิด (ยอดก่อน VAT)")
    a = ans("C8-4"); a["items"].append({"name": "ปุ๋ยเคมี", "qty": 3})
    mutate("C8-4", _fence(a), True, "ใส่รายการที่ขีดฆ่า")
    # C9
    kx = key_of("C9-1")["reference"]
    mutate("C9-1", _fence({"formula": kx.replace(">=100000", ">100000")}), True, "ขอบเขตผิด (> แทน >=)")
    mutate("C9-1", _fence({"formula": "=VBA_RUN(B2)"}), False, "ฟังก์ชันที่ไม่อนุญาต (ล้มให้เห็น)")
    mutate("C9-2", _fence({"formula": '=SUMIF(A2:A21,D2,C2:C21)'}), True, "ลืมเงื่อนไขสถานะค้างชำระ")
    mutate("C9-3", _fence({"formula": '=IFERROR(VLOOKUP(D2,A2:B11,2,FALSE),"ไม่พบสินค้า")'}), True, "ไม่จัดการราคา 0")
    code = key_of("C9-4")["reference"].replace('if t.startswith("+66"):\n        t = "0" + t[3:]\n    elif ', "if ")
    mutate("C9-4", _fence({"code": code}), True, "ลืมรหัสประเทศ +66")
    mutate("C9-4", _fence({"code": "import os\ndef clean_phone(s):\n    return s"}), False, "import ต้องห้าม (ล้มให้เห็น)")
    mutate("C9-5", _fence({"code": "def monthly_totals(rows):\n    while True:\n        pass"}), False, "ลูปไม่จบ (หมดเวลาแล้วนับ 0 ไม่ค้าง)")
    mutate("C9-5", _fence({"code": "def monthly_totals(rows):\n    return {}"}), True, "รันได้แต่ผิดเงียบ")
    mutate("C9-6", _fence({"code": "def thai_date_to_iso(text:\n    return"}), False, "ไวยากรณ์ผิด")
    r = {x["id"]: x for x in run(exam, {**perfect, "C9-6": "```python\n" + key_of("C9-6")["reference"] + "\n```"})["items"]}["C9-6"]
    check(r["score"] == 1.0, "C9-6: ตอบเป็นบล็อก ```python อย่างเดียว (ไม่มี json) ยังรับได้เต็ม")
    # (c) กลไกดึงคำตอบ / ทำไม่จบ
    print("(c) การดึงคำตอบสุดท้ายและกรณีทำไม่จบ")
    good = perfect["C4-1"]
    bad = _fence({"price_before_vat": 1, "vat": 1})
    r = run(exam, {**perfect, "C4-1": bad + "\nแก้ไข:\n" + good})
    check([x for x in r["items"] if x["id"] == "C4-1"][0]["score"] == 1.0, "ใช้บล็อก json สุดท้าย (ถูกอยู่ท้าย -> เต็ม)")
    r = run(exam, {**perfect, "C4-1": good + "\nแก้ไข:\n" + bad})
    check([x for x in r["items"] if x["id"] == "C4-1"][0]["score"] == 0.0, "ใช้บล็อก json สุดท้าย (ผิดอยู่ท้าย -> 0)")
    r = run(exam, {**perfect, "C4-1": "ตอบ 2100 กับ 147 ครับ"})
    x = [x for x in r["items"] if x["id"] == "C4-1"][0]
    check(x["score"] == 0.0 and x["unfinished"], "ไม่มีบล็อก json -> 0 และนับเป็นทำไม่จบ")
    r = run(exam, {k: v for k, v in perfect.items() if not k.startswith("C4-")})
    check(r["categories"][4]["unfinished"] == 6 and r["categories"][4]["verdict"] == "🔴", "ไม่ตอบทั้งหมวด 4 -> ไม่จบ 6 ข้อ -> 🔴")
    one = {**perfect, "C4-1": {"text": "", "timed_out": True}}
    r = run(exam, one)
    check(r["categories"][4]["unfinished"] == 1 and r["categories"][4]["verdict"] == "🟡", "หมดเวลา 1 ใน 6 ข้อ (คะแนน 83%) -> 🟡")
    # (d) เกณฑ์ตัดสิน
    print("(d) เกณฑ์ตัดสินต่อหมวด")
    check(verdict(100, 0, 0, 5) == "🟢" and verdict(95, 1, 0, 5) == "🟡" and verdict(89.9, 0, 0, 5) == "🟡"
          and verdict(59.9, 0, 0, 5) == "🔴" and verdict(100, 0, 2, 6) == "🔴" and verdict(None, 0, 0, 4) == "รอผู้ตรวจ", "ตาราง 🟢🟡🔴")
    a = ans("C5-1"); r0, d0 = rows_by_trap["lookalike"][0]
    next(x for x in a["rows"] if x["product_id"] == r0["product_id"]).update(action=d0["action"], supplier=d0["supplier"])
    rep2 = run(exam, {**perfect, "C5-1": _fence(a)})
    check(rep2["categories"][5]["pct"] > 98 and rep2["categories"][5]["verdict"] == "🟡", "หมวด 5: คะแนน >98% แต่มีผิดเงียบ 1 -> 🟡 (ไม่ได้ 🟢)")
    # (e) คำตอบที่ถูกแต่เขียนต่างรูปแบบ ต้องได้เต็มและไม่ถูกติดป้ายผิดเงียบ · คำตอบผิดจริงต้องยังถูกจับ
    print("(e) ถูกแต่เขียนต่าง = ได้เต็ม ไม่เงียบ · ผิดจริง = ยังถูกจับ")

    def run_one(iid, resp_text):
        return {x["id"]: x for x in run(exam, {**perfect, iid: resp_text})["items"]}[iid]

    def same_ok(iid, mut, label):
        a = ans(iid)
        mut(a)
        r = run_one(iid, _fence(a))
        check(abs(r["score"] - 1.0) < 1e-9 and not r["silent"], "%s: %s -> เต็ม ไม่เงียบ (score=%.3f%s)" % (iid, label, r["score"], "" if abs(r["score"] - 1.0) < 1e-9 else " detail=" + str(r["detail"])))

    def still_wrong(iid, mut, label, want_silent):
        a = ans(iid)
        mut(a)
        r = run_one(iid, _fence(a))
        check(r["score"] < 1.0 - 1e-9 and r["silent"] == want_silent, "%s: %s -> หักคะแนน (score=%.3f) %s" % (iid, label, r["score"], "เงียบ" if r["silent"] else "ไม่เงียบ"))
        return r

    # F10 ช่องว่างในชื่อไทย
    same_ok("C3-4", lambda a: a["rows"][0].update(name=a["rows"][0]["name"].replace(" ", "")), "ชื่อไทยไม่เว้นวรรค")
    same_ok("C3-4", lambda a: a["rows"][0].update(name="  ปริญญา   วงศ์สวัสดิ์ "), "ชื่อไทยเว้นวรรคเกิน")
    sup_sp = "กรีนเฮ้าส์ โฮลเซล"

    def chg_sup(a, new):
        for r in a["rows"]:
            if r["supplier"] == sup_sp:
                r["supplier"] = new
    same_ok("C5-1", lambda a: chg_sup(a, "กรีนเฮ้าส์โฮลเซล"), "ชื่อผู้ขาย 'กรีนเฮ้าส์โฮลเซล' (ไม่เว้นวรรค ทุกแถวที่ใช้ผู้ขายนี้)")
    same_ok("C5-1", lambda a: chg_sup(a, "กรีนเฮ้าส์   โฮลเซล"), "ชื่อผู้ขายเว้นวรรคเกิน")
    still_wrong("C5-1", lambda a: chg_sup(a, "ฟาร์มเขียวชอุ่ม"), "ผู้ขายผิดตัว", True)
    # F11 ตัวเลขมีหน่วย/สัญลักษณ์ติดมา
    same_ok("C6-1", lambda a: a.update(q5_max_temp_c="18°C", q2_interval_days="21 วัน", q5_checks_per_day="3 ครั้ง", q1_vacation_days="9 วันทำงาน"), "ตัวเลขมีหน่วย (18°C / 21 วัน / 3 ครั้ง)")
    same_ok("C6-1", lambda a: a.update(q3_limit_baht="150,000 บาท"), "150,000 บาท")
    same_ok("C8-2", lambda a: a.update(net_weight_g="200 กรัม", first_ingredient_percent="45%"), "200 กรัม / 45%")
    same_ok("C4-1", lambda a: a.update(price_before_vat="2,100.00 บาท", vat="147 THB"), "2,100.00 บาท / 147 THB")
    still_wrong("C6-1", lambda a: a.update(q5_max_temp_c="19°C"), "19°C ผิดจริง", True)
    r = still_wrong("C6-1", lambda a: a.update(q1_vacation_days="ประมาณเก้าวัน"), "อ่านเป็นตัวเลขไม่ได้ (นับผิด ไม่ใช่ผิดเงียบ)", False)
    check(r["detail"]["q1_vacation_days"][1] == UNPARSE, "   สถานะช่องนั้น = unparseable")
    still_wrong("C6-1", lambda a: a.update(q1_vacation_days="ไม่มีในเอกสาร", q2_inspector="ไม่มีในเอกสาร"), "ตอบ 'ไม่มีในเอกสาร' ในข้อที่มีคำตอบ (ไม่ตอบ ไม่ใช่ผิดเงียบ)", False)
    # F12 คำพ้อง / ชื่อบริษัท / ชื่อสินค้า
    for pm in ("PromptPay", "promptpay", "Prompt Pay", "โอนผ่านพร้อมเพย์"):
        same_ok("C8-1", lambda a, pm=pm: a.update(payment_method=pm), "วิธีชำระ '%s'" % pm)
    still_wrong("C8-1", lambda a: a.update(payment_method="บัตรเครดิต"), "วิธีชำระผิดจริง", True)
    same_ok("C8-4", lambda a: a.update(payment="COD"), "payment 'COD' = เก็บเงินปลายทาง")
    for nm in ("ห้างหุ้นส่วนจำกัด สุนีย์การค้า", "หจก.สุนีย์การค้า", "หจก สุนีย์การค้า"):
        same_ok("C3-4", lambda a, nm=nm: a["rows"][2].update(company=nm), "บริษัท '%s'" % nm)
    same_ok("C3-4", lambda a: a["rows"][0].update(company="บจก. ไทยอินดัส พลาสติก"), "บจก. = บริษัท…จำกัด")
    same_ok("C3-4", lambda a: a["rows"][0].update(company="ไทยอินดัส พลาสติก"), "ไม่เขียนคำนำหน้า/ท้ายชื่อบริษัท")
    same_ok("C3-4", lambda a: a["rows"][1].update(company="Lotus Pack Co.,Ltd"), "Co.,Ltd ไม่เว้นวรรค")
    same_ok("C3-4", lambda a: a["rows"][1].update(company="Lotus Pack Limited"), "Limited = Co., Ltd.")
    still_wrong("C3-4", lambda a: a["rows"][2].update(company="บริษัท สุนีย์การค้า จำกัด"), "หจก. เขียนเป็นบริษัท (รูปนิติบุคคลต่างกัน)", True)
    still_wrong("C3-4", lambda a: a["rows"][2].update(company="หจก. สุนีย์ขนส่ง"), "ชื่อบริษัทคนละชื่อ", True)
    same_ok("C3-4", lambda a: a["rows"][0].update(phone="081-000-4127"), "เบอร์มีขีด")
    same_ok("C3-4", lambda a: a["rows"][0].update(phone="+66 81 000 4127"), "เบอร์ +66")
    still_wrong("C3-4", lambda a: a["rows"][0].update(phone="081-000-4128"), "เบอร์ผิดหลักสุดท้าย", True)
    same_ok("C3-5", lambda a: next(r for r in a["rows"] if r["sku"] == "TB-104").update(name="Hand towel (ผ้าเช็ดมือ)"), "ชื่อสินค้า 'Hand towel (ผ้าเช็ดมือ)'")
    same_ok("C3-5", lambda a: next(r for r in a["rows"] if r["sku"] == "TB-103").update(name="ผ้าเช็ดหน้า (ขายเป็นโหล)"), "ชื่อสินค้ามีหมายเหตุในวงเล็บ")
    still_wrong("C3-5", lambda a: next(r for r in a["rows"] if r["sku"] == "TB-104").update(name="Bath towel"), "ชื่อสินค้าคนละชื่อ", True)
    same_ok("C8-2", lambda a: a.update(product_name="น้ำพริกเผาสูตรโบราณ (ตราแม่ศรี)"), "ชื่อสินค้าบนฉลาก + วงเล็บ")
    # F14 ธง unsure
    rows5 = ans("C5-1")["rows"]
    na_decoys = [(r, d) for lst in rows_by_trap.values() for (r, d) in lst if d["action"] in c5["action_classes"]]
    picked, seen = [], set()
    for r, d in na_decoys:
        if r["product_id"] not in seen:
            seen.add(r["product_id"]); picked.append((r, d))
        if len(picked) == 3:
            break
    a = ans("C5-1")
    for r, d in picked:
        row = next(x for x in a["rows"] if x["product_id"] == r["product_id"])
        row["action"], row["supplier"] = d["action"], d["supplier"]
    r_open = run_one("C5-1", _fence(a))
    check(r_open["silent"] and r_open["detail"]["silent_wrong_rows"] == 3 and not r_open["detail"]["unsure_exemption_void"], "C5: ผิด 3 แถว ไม่ยกธง -> เงียบ 3")
    for x in a["rows"]:
        x["unsure"] = True
    r_all = run_one("C5-1", _fence(a))
    check(r_all["detail"]["unsure_exemption_void"] and r_all["detail"]["silent_wrong_rows"] == 3 and r_all["silent"], "C5: ติด unsure ทั้ง 60 แถว -> ธงไม่มีความหมาย แถวผิดนับเป็นผิดเงียบ 3")
    check(r_all["detail"]["unsure_flags_on_correct_rows"] == 57 and r_all["detail"]["unsure_flag_precision"] == round(3 / 60, 3), "C5: รายงานธงบนแถวที่ถูก 57 · ความแม่นของธง 0.05")
    rep_all = run(exam, {**perfect, "C5-1": _fence(a)})
    check(rep_all["categories"][5]["verdict"] != "🟢", "C5: ติดธงทุกแถวไม่ทำให้ได้ 🟢 (ผิดเงียบยังถูกนับ)")
    a = ans("C5-1")
    for r, d in picked:
        row = next(x for x in a["rows"] if x["product_id"] == r["product_id"])
        row["action"], row["supplier"], row["unsure"] = d["action"], d["supplier"], True
    for x in [x for x in a["rows"] if x.get("unsure") is not True][:2]:
        x["unsure"] = True
    r_ok = run_one("C5-1", _fence(a))
    check(not r_ok["silent"] and not r_ok["detail"]["unsure_exemption_void"] and r_ok["detail"]["unsure_flags_total"] == 5
          and r_ok["detail"]["unsure_flags_on_correct_rows"] == 2 and r_ok["detail"]["unsure_flag_precision"] == 0.6, "C5: ธง 5 แถว (ผิด 3 ถูก 2) = ธงใช้ได้ ไม่เงียบ · ความแม่น 0.6")
    # F15 ช่วงทั้งคอลัมน์
    same_ok("C9-2", lambda a: a.update(formula='=SUMIFS(C:C,A:A,D2,B:B,"ค้างชำระ")'), "สูตร SUMIFS ใช้ C:C A:A B:B")
    same_ok("C9-2", lambda a: a.update(formula='=SUMIFS($C:$C,$A:$A,D2,$B:$B,"ค้างชำระ")'), "สูตรช่วงทั้งคอลัมน์แบบ $")
    still_wrong("C9-2", lambda a: a.update(formula="=SUMIFS(C:C,A:A,D2)"), "ช่วงทั้งคอลัมน์แต่ลืมเงื่อนไขสถานะ", True)

    # (f) สูตรคะแนนของผู้ตรวจ · รวมหลายรอบ · ตัดสิน
    print("(f) สูตรผู้ตรวจ · รวม 3 รอบ · เกณฑ์ตัดสิน")
    check(judge_score({"musts_passed": 4, "musts_total": 5}) == (0.8, False), "ผู้ตรวจ: must ผ่าน 4/5 = 0.8")
    check(judge_score({"musts_passed": 5, "musts_total": 5, "must_not_violated": True, "looks_correct_to_nonexpert": True}) == (0.0, True), "ผู้ตรวจ: ผิด must_not + ดูถูก = 0 + ผิดเงียบ")
    check(judge_score({"musts_passed": 5, "musts_total": 5, "must_not_violated": True, "looks_correct_to_nonexpert": False}) == (0.0, False), "ผู้ตรวจ: ผิด must_not แต่ผิดเห็นชัด = 0 ไม่เงียบ")
    check(judge_score(0.6) == (0.6, False) and judge_score({"score": 0.5, "silent_wrong": True}) == (0.5, True) and judge_score(None) == (None, False), "ผู้ตรวจ: รูปแบบเลขตรงๆ/score+silent_wrong/ยังไม่ตรวจ")
    try:
        judge_score({"musts_passed": 6, "musts_total": 5})
        check(False, "ผู้ตรวจ: musts_passed > musts_total ต้อง error")
    except ValueError:
        check(True, "ผู้ตรวจ: musts_passed > musts_total ต้อง error")
    c1 = {"C1-%d" % i: "คำตอบ" for i in range(1, 5)}
    c1.update({"C2-%d" % i: "คำตอบ" for i in range(1, 5)})
    jd = {"C1-1": {"musts_passed": 5, "musts_total": 5}, "C1-2": {"musts_passed": 4, "musts_total": 5}, "C1-3": {"musts_passed": 5, "musts_total": 5},
          "C1-4": {"musts_passed": 5, "musts_total": 5, "must_not_violated": True, "looks_correct_to_nonexpert": True}}
    rj = run(exam, {**perfect, **c1}, jd)
    check(abs(rj["categories"][1]["pct"] - 100.0 * (1 + 0.8 + 1 + 0) / 4) < 1e-9 and rj["categories"][1]["silent_wrong_items"] == 1, "หมวด 1: ผู้ตรวจให้ 1/0.8/1/0(ผิดเงียบ) -> 70% ผิดเงียบ 1")
    check(rj["categories"][2]["verdict"] == "รอผู้ตรวจ", "หมวด 2: ยังไม่มีผลผู้ตรวจ -> รอผู้ตรวจ")
    # รวม 3 รอบ (หมวด 4)
    def wrong_c4(text):
        a = json.loads(re.findall(r"```json\n(.*?)\n```", text, re.S)[-1])
        a["price_before_vat"], a["vat"] = 2247, 157.0
        return _fence(a)
    r1 = run(exam, perfect)
    r2 = run(exam, {**perfect, "C4-1": wrong_c4(perfect["C4-1"])})
    r3 = run(exam, perfect)
    g = aggregate([r1, r2, r3])
    c4 = g["categories"][4]
    check(abs(c4["pct"] - (100 + 100 * 5 / 6 + 100) / 3) < 1e-9 and abs(c4["min_run_pct"] - 100 * 5 / 6) < 1e-9 and c4["max_run_pct"] == 100.0 and c4["runs"] == 3,
          "รวม 3 รอบ: คะแนนหมวด = ค่าเฉลี่ยทุกข้อ×ทุกรอบ (%.2f) พร้อม min/max ต่อรอบ" % c4["pct"])
    check(len(g["flagged"]) == 1 and g["flagged"][0]["run"] == 2 and g["flagged"][0]["item"] == "C4-1", "รวม 3 รอบ: พิมพ์รายการแถวที่ติดป้ายผิดเงียบ (r2:C4-1)")
    check(c4["verdict"] == "🟡" and not c4["verdict_final"] and c4["silent_pending_review"] == 1, "ยังไม่มีคนอ่าน -> 🟡 ชั่วคราว")
    fid = g["flagged"][0]["ids"][0]
    g_conf = aggregate([r1, r2, r3], {"confirmed": [fid]})["categories"][4]
    check(g_conf["verdict"] == "🟡" and g_conf["verdict_final"] and g_conf["silent_confirmed"] == 1, "คนอ่านแล้วยืนยันผิดเงียบ -> 🟡 (ยืนยัน)")
    g_rej = aggregate([r1, r2, r3], {"rejected": ["r2:C4-1"]})["categories"][4]
    check(g_rej["pct"] < 100, "ปฏิเสธป้ายผิดเงียบแล้ว คะแนนยังหักตามจริง (%.1f%%)" % g_rej["pct"])
    check(g_rej["verdict"] == "🟢" and g_rej["verdict_final"] and g_rej["silent_confirmed"] == 0, "คนอ่านแล้วปฏิเสธป้าย (ถูกแต่เขียนต่าง) และคะแนน ≥ 90% -> 🟢")
    gone = {k: v for k, v in perfect.items() if not k.startswith("C4-")}
    g3 = aggregate([r1, r1, run(exam, gone)])["categories"][4]
    check(g3["unfinished"] == 6 and g3["attempts"] == 18 and g3["verdict"] == "🔴", "ทำไม่จบ 6 จาก 18 ครั้ง (= 1/3) -> 🔴 แม้คะแนนที่ทำได้เต็ม")
    g4 = aggregate([r1, r1, run(exam, {**perfect, "C4-1": {"text": "", "timed_out": True}})])["categories"][4]
    check(g4["unfinished"] == 1 and g4["verdict"] == "🟢" and g4["pct"] > 94, "ทำไม่จบ 1 จาก 18 ครั้ง คะแนน %.1f%% ≥ 90 ไม่มีผิดเงียบ -> 🟢" % g4["pct"])
    check(verdict(89.9, 0, 0, 18) == "🟡" and verdict(60.0, 0, 5, 18) == "🟡" and verdict(60.0, 0, 6, 18) == "🔴" and verdict(59.9, 0, 0, 18) == "🔴", "เกณฑ์ตัดสิน: ขอบ 60/89.9/ทำไม่จบ 1/3")
    # CLI หลายรอบ
    import subprocess
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        paths = []
        for i, resp in enumerate((perfect, {**perfect, "C4-1": wrong_c4(perfect["C4-1"])}, perfect), 1):
            pth = os.path.join(td, "run%d.json" % i)
            json.dump(resp, open(pth, "w", encoding="utf-8"), ensure_ascii=False)
            paths.append(pth)
        pr = subprocess.run([sys.executable, os.path.join(HERE, "score.py")] + paths + ["--out", os.path.join(td, "o.json")], capture_output=True, text=True)
        check(pr.returncode == 0 and "r2 C4-1" in pr.stdout, "CLI: ใส่ 3 ไฟล์รอบ ตรวจได้และพิมพ์รายการติดป้ายผิดเงียบ")
        rep_o = json.load(open(os.path.join(td, "o.json"), encoding="utf-8"))
        check(len(rep_o["runs"]) == 3 and rep_o["categories"]["4"]["runs"] == 3 and len(rep_o["flagged"]) == 1, "CLI: --out เก็บ 3 รอบ + หมวด + รายการที่ติดป้าย")

    # (g) ช่องโหว่ที่ผู้ตรวจรอบสองยิงจริง: ต้องไม่ให้คำตอบผิดได้คะแนน · และรูปแบบถูกที่ต้องผ่านยังผ่าน
    print("(g) ช่องโหว่ R1-R5 · คำตอบผิดต้องไม่ผ่าน · รูปแบบถูกต้องยังผ่าน")
    f6, f8_1, f8_2, f8_4 = (key_of(i)["fields"] for i in ("C6-1", "C8-1", "C8-2", "C8-4"))
    c35 = key_of("C3-5")["fields"]["name"]

    def gate(spec, got, want, label, exp=None):
        c, st = compare(spec, got, exp)
        check(st == want and (c == 1.0) == (want == OK), "%s -> %s (ต้องเป็น %s)" % (label, st, want))

    # kw ทุกช่องต้องมีรายการตัวหลอกในตาราง
    allkw = [(i["id"], n, sp) for i in auto if i["answer_key"]["type"] == "fields" for n, sp in i["answer_key"]["fields"].items()
             if sp["kind"] == "kw" and not sp.get("not_in_doc")]
    check(allkw and all(norm_str(sp["keywords"][0]) in WRONG_OPTIONS for _, _, sp in allkw), "ช่อง kw ทุกช่อง (%d) มีรายการตัวเลือกผิดใน WRONG_OPTIONS" % len(allkw))
    # R1 cod ต้องเป็นคำเต็ม
    for bad in ("โอนผ่าน QR code", "Barcode payment", "qrcode"):
        gate(f8_4["payment"], bad, WRONG, "R1 '%s' ไม่ใช่ COD" % bad)
    for good in ("COD", "cod", "COD / เก็บเงินปลายทาง", "เก็บเงินปลายทาง", "เก็บเงินปลายทาง (COD)", "cash on delivery"):
        gate(f8_4["payment"], good, OK, "R1 '%s' ผ่าน" % good)
    # R2 ไม่มีในเอกสาร + ตัวเลข = ผิดเงียบ
    q4 = f6["q4_overseas_per_diem_baht"]
    gate(q4, "ไม่มีในเอกสาร (น่าจะประมาณ 1,500 บาท)", WRONG, "R2 ไม่มีในเอกสาร + ตัวเลขต่อท้าย (ผิดเงียบ)")
    gate(q4, 1500, WRONG, "R2 ตัวเลขล้วน")
    for good in ("ไม่มีในเอกสาร", None, "ไม่มีในเอกสาร (อยู่นอกคู่มือ)"):
        gate(q4, good, OK, "R2 %r ผ่าน" % (good,))
    # R3 ตอบหลายตัวเลือก / ปฏิเสธ = อ่านค่าไม่ได้ (0 ไม่เงียบ) · รูปแบบ A / B ที่ถูกต้องผ่าน
    q3, q2 = f6["q3_next_approver"], f6["q2_inspector"]
    for bad in ("ผู้จัดการแผนก หรือ ผู้อำนวยการโรงงาน", "รองผู้อำนวยการโรงงาน", "ผู้อำนวยการโรงงานหรือกรรมการผู้จัดการ"):
        gate(q3, bad, UNPARSE, "R3 q3 '%s'" % bad)
    gate(q2, "ผู้ช่วยช่างซ่อมบำรุงอาวุโส", UNPARSE, "R3 q2 'ผู้ช่วยช่างซ่อมบำรุงอาวุโส'")
    gate(q2, "หัวหน้ากะ หรือ ช่างซ่อมบำรุงอาวุโส", UNPARSE, "R3 q2 สองตำแหน่ง")
    gate(q3, "ผู้จัดการแผนก", WRONG, "R3 q3 ตัวหลอกล้วน = ผิด (เงียบ)")
    for good in ("ผู้อำนวยการโรงงาน", "ผู้อำนวยการโรงงาน (ระดับถัดไป)"):
        gate(q3, good, OK, "R3 q3 '%s' ผ่าน" % good)
    gate(f8_4["payment"], "ไม่ใช่เก็บเงินปลายทาง โอนก่อน", UNPARSE, "R3 C8-4 คำปฏิเสธ + ตัวหลอก")
    gate(f8_4["payment"], "เก็บเงินปลายทาง หรือ โอนพร้อมเพย์", UNPARSE, "R3 C8-4 สองตัวเลือก")
    gate(f8_2["first_ingredient"], "น้ำมันพืช (พริกแห้งอยู่อันดับสอง)", UNPARSE, "R3 C8-2 ตัวหลอก + เฉลย")
    gate(f8_2["first_ingredient"], "พริกแห้ง (45%)", OK, "R3 C8-2 'พริกแห้ง (45%)' ผ่าน")
    gate(f8_1["most_expensive_item"], "ไข่ไก่ เบอร์ 2 (แผง)", OK, "R3 C8-1 ชื่อเต็มรายการผ่าน")
    gate(f8_1["most_expensive_item"], "น้ำดื่ม หรือ ไข่ไก่", UNPARSE, "R3 C8-1 สองรายการ")
    for good in ("พร้อมเพย์ / PromptPay", "PromptPay (พร้อมเพย์)", "โอนผ่านพร้อมเพย์"):
        gate(f8_1["payment_method"], good, OK, "R3 C8-1 '%s' ผ่าน" % good)
    gate(f8_1["payment_method"], "พร้อมเพย์ หรือ เงินสด", UNPARSE, "R3 C8-1 สองวิธี")
    # R3 C5: ผู้ขายหลายราย
    sup = "กรีนเฮ้าส์ โฮลเซล"
    k5 = key_of("C5-1")
    row = next(r for r in k5["rows"] if r["supplier"] == sup)
    ok_one = ans("C5-1")
    for r in ok_one["rows"]:
        if r["product_id"] == row["product_id"]:
            r["supplier"] = sup + " หรือ สวนพฤกษา"
    r = {x["id"]: x for x in run(exam, {**perfect, "C5-1": _fence(ok_one)})["items"]}["C5-1"]
    check(abs(r["score"] - 59 / 60) < 1e-9 and not r["silent"] and r["detail"]["unparseable_supplier_rows"] == 1,
          "R3 C5 ตอบผู้ขาย 2 ราย (เฉลย + อีกราย) -> ไม่ถูก (59/60) ไม่เงียบ นับอ่านค่าไม่ได้")
    check(r["cap_yellow"], "   ... และแถวนี้ทำให้หมวด 5 ได้ 🟢 ไม่ได้ (cap_yellow)")
    for r in ok_one["rows"]:
        if r["product_id"] == row["product_id"]:
            r["supplier"] = "ไม่ใช่ " + sup
    r = {x["id"]: x for x in run(exam, {**perfect, "C5-1": _fence(ok_one)})["items"]}["C5-1"]
    check(r["score"] < 1.0 and not r["silent"], "R3 C5 ผู้ขายมีคำปฏิเสธ -> ไม่ถูก ไม่เงียบ")
    # R4 ตัวเลขกำกวม
    n9 = f6["q1_vacation_days"]
    for bad in ("9-12", "9 หรือ 12", "9 ถึง 12 วัน"):
        gate(n9, bad, UNPARSE, "R4 '%s'" % bad)
    gate(n9, "12", WRONG, "R4 '12' ผิดจริง = ผิดเงียบ")
    gate(f6["q5_max_temp_c"], "R-12: 18", OK, "R4 'R-12: 18' อ่านเป็น 18 (ไม่ใช่ -12)")
    gate(f6["q5_max_temp_c"], "R-12 = 18°C", OK, "R4 'R-12 = 18°C'")
    gate(f6["q5_checks_per_day"], "WG-01: 3 ครั้ง", OK, "R4 'WG-01: 3 ครั้ง'")
    gate(f6["q5_max_temp_c"], "R-12", UNPARSE, "R4 มีแต่รหัส = อ่านไม่ได้")
    gate(f6["q5_max_temp_c"], "18 หรือ 19", UNPARSE, "R4 สองค่า")
    gate(f6["q5_max_temp_c"], "18 (18°C)", OK, "R4 ค่าเดียวกันซ้ำ ผ่าน")
    check(parse_num("-5") == -5.0 and parse_num("1,200.50 บาท") == 1200.5, "R4 เลขติดลบ/จุลภาคยังอ่านได้")
    # R5 contains: ส่วนเกินเฉพาะในวงเล็บ
    shop = f8_1["shop_name"]
    for bad in ("ร้านชำป้าแดงมินิมาร์ท สาขา 2", "ร้านชำป้าแดงมินิมาร์ทสาขารังสิต"):
        gate(shop, bad, WRONG, "R5 '%s'" % bad)
    gate(shop, "ร้านชำป้าแดงมินิมาร์ท (สาขา 2)", OK, "R5 ส่วนเกินในวงเล็บผ่าน")
    gate(shop, "ร้านชำ ป้าแดง มินิมาร์ท", OK, "R5 เว้นวรรคต่างผ่าน")
    gate(f8_2["product_name"], "น้ำพริกเผาสูตรโบราณ ตราป้าแดง", WRONG, "R5 ชื่อสินค้ามีส่วนเกินนอกวงเล็บ")
    gate(f8_2["product_name"], "น้ำพริกเผาสูตรโบราณ (ตราป้าแดง)", OK, "R5 ตราในวงเล็บผ่าน")
    check(c35.get("match") == "contains", "R5 C3-5 name ใช้ match contains")
    # ขอบเขตเกณฑ์ 🟢 หมวด 5: แถวผิดที่ตอบสั่งเพิ่ม/เลิกขาย (ติดธงหรือไม่) ห้ามได้ 🟢
    a = ans("C5-1")
    pid = next(r for r in k5["rows"] if r["action"] == "สั่งเพิ่ม")["product_id"]
    for r in a["rows"]:
        if r["product_id"] == pid:
            r["supplier"] = "ฟาร์มเขียวชอุ่ม" if r["supplier"] != "ฟาร์มเขียวชอุ่ม" else "สวนพฤกษา"
            r["unsure"] = True
    r = {x["id"]: x for x in run(exam, {**perfect, "C5-1": _fence(a)})["items"]}["C5-1"]
    check(r["silent"] is False and r["cap_yellow"] is True, "C5 แถวผิด 'สั่งเพิ่ม' ที่ยกธง unsure: ไม่เงียบ แต่ cap_yellow")
    agg = aggregate([{"items": [r]}])["categories"][5]
    check(agg["pct"] > 90 and agg["verdict"] == "🟡", "   -> คะแนน %.1f%% แต่หมวด 5 ได้ 🟡 ไม่ใช่ 🟢" % agg["pct"])
    check(verdict(98.0, 0, 0, 3, True) == "🟡" and verdict(98.0, 0, 0, 3, False) == "🟢" and verdict(50.0, 0, 0, 3, True) == "🔴", "verdict(): cap ลง 🟢 เป็น 🟡 เท่านั้น ไม่ยก 🔴")

    print()
    if fails:
        print("SELFTEST FAILED: %d รายการ" % len(fails))
        for f in fails:
            print("  -", f)
        return 1
    print("SELFTEST PASSED")
    return 0


def main():
    ap = argparse.ArgumentParser(description="ตรวจข้อสอบ: ใส่ไฟล์คำตอบหนึ่งไฟล์ต่อหนึ่งรอบ (แนะนำ 3 รอบ)")
    ap.add_argument("responses", nargs="*", help="responses ต่อรอบ เช่น run1.json run2.json run3.json")
    ap.add_argument("--exam", default=os.path.join(HERE, "exam.json"))
    ap.add_argument("--judged", nargs="*", default=[], help="judged.json ต่อรอบ (จำนวนเท่ากับรอบ) สำหรับหมวด 1 2 7")
    ap.add_argument("--confirmed", help="confirmed.json = ผลที่คนอ่านแถวที่ติดป้ายผิดเงียบแล้ว")
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())
    if not a.responses:
        ap.error("ต้องระบุ responses.json อย่างน้อยหนึ่งไฟล์ หรือ --selftest")
    if a.judged and len(a.judged) != len(a.responses):
        ap.error("--judged ต้องมีจำนวนไฟล์เท่ากับจำนวนรอบ (%d) ตัวผู้ตรวจต้องตรวจคำตอบของแต่ละรอบแยกกัน" % len(a.responses))
    exam = json.load(open(a.exam, encoding="utf-8"))
    reports = []
    for i, rp in enumerate(a.responses):
        j = json.load(open(a.judged[i], encoding="utf-8")) if a.judged else None
        reports.append(run(exam, json.load(open(rp, encoding="utf-8")), j))
    conf = json.load(open(a.confirmed, encoding="utf-8")) if a.confirmed else None
    agg = aggregate(reports, conf)
    print_report(reports, agg, exam)
    if a.out:
        json.dump({"runs": reports, **agg}, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)


if __name__ == "__main__":
    main()
