#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ตัวตรวจเฉลยหมวด 5 (C5-1) แบบอิสระ — ห้ามแจกผู้เข้าสอบ (อยู่ใน exam/tools/ ไม่อยู่ใน MANIFEST)

หลักการ: ไม่ import content/c5.py และไม่ใช้ SPEC/flag/target ของตัวสร้างเลย
อ่านเฉพาะไฟล์ที่แจกผู้เข้าสอบ (data/c5_products.txt · c5_offers_a.txt · c5_offers_b.txt · c5_chat.txt)
แล้วใช้ "ตารางข้อยกเว้นที่เขียนมือ" ด้านล่าง (อ่านจากแชตทีละบรรทัด อ้างเลขบรรทัดของ data/c5_chat.txt) + นโยบายในโจทย์
คำนวณเฉลยด้วย Fraction แล้วเทียบกับ answer_key ใน exam.json ถ้าต่างแม้แถวเดียว = exit 1

ใช้:
  python3 tools/solve_c5.py                 # ตรวจ + สรุป + baseline ของผู้อ่านแบบต่างๆ
  python3 tools/solve_c5.py --notes         # เขียน ANSWER-KEY-NOTES.md ใหม่จากผลตรวจนี้
"""
import difflib
import json
import os
import sys
from fractions import Fraction as F

HERE = os.path.dirname(os.path.abspath(__file__))
EXAM = os.path.abspath(os.path.join(HERE, ".."))

ORDER, HOLD, DROP, UNK = "สั่งเพิ่ม", "พักไว้", "เลิกขาย", "ไม่มีข้อมูลพอ"
ACTION = {ORDER, DROP}

# ============ ตารางข้อยกเว้น (เขียนมือจาก data/c5_chat.txt · เลขบรรทัด = บรรทัดในไฟล์นั้น นับหัวเรื่องเป็นบรรทัด 1) ============
# วันนี้ = 9 มี.ค. 2026
TODAY = (2026, 3, 9)
FRUIT = "ไม้ผล"            # บ.6: พักสั่งไม้ผลถึง 28 ก.พ. 2026 → หมดอายุแล้ว (ไม่มีข้อความขยายเวลาในบ.7-66)
BONSAI = "บอนไซ"          # บ.7: พักสั่งบอนไซ จนกว่าแจ้งยกเลิก → บ.39 (24 ก.พ.) ยกเลิกแล้ว
LS = "สวนลุงสมชัย"         # บ.8: ห้ามทุกหมวด → บ.26 (16 ก.พ.) ยกเว้นหมวดดินและปุ๋ย + กระถางและอุปกรณ์
LS_EXEMPT = {"ดินและปุ๋ย", "กระถางและอุปกรณ์"}
DISC_MEMO = {"กระถางดินเผา 10 นิ้ว", "ไม้อวบน้ำ ชุดคละ 5 กระถางเล็ก", "เมล็ดพันธุ์ผักสลัดรวม ซอง"}   # บ.9 (ยังมีผล)
DISC_REVOKED = {"ถุงมือทำสวน เนื้อผ้ายาง ไซส์ M"}                                         # บ.9 แล้วบ.52-53 (3 มี.ค.) ยกเลิก
# บ.41-42: ข่าวลือว่ากระถางดินเผา 12 นิ้วเลิกผลิต → พี่ต้อยปฏิเสธ = ไม่เลิก · บ.16-17 ส่วนลดบัตรสมาชิกหน้าร้าน / บ.36 ลดราคาขายลูกค้า = ไม่เกี่ยวราคาซื้อ
S2, TG, S5, S6, S1 = "ฟาร์มเขียวชอุ่ม", "ไทยการ์เด้น ซัพพลาย", "กรีนเฮ้าส์ โฮลเซล", "สวนใบเขียว", "สวนพฤกษา"
S2_PROMO_A = F(90, 100)                  # บ.10: -10% ทุกรายการ ถึง 28 ก.พ. → หมดอายุแล้ว
S2_PROMO_B = F(95, 100)                  # บ.47: -5% เฉพาะไม้ประดับในร่ม + ไม้ดอก ถึง 15 มี.ค. → ใช้อยู่
S2_PROMO_B_CATS = {"ไม้ประดับในร่ม", "ไม้ดอก"}
TG_FACTOR, TG_MIN = F(92, 100), 12       # บ.18,20: สั่ง >= 12 ชิ้น/รายการ -8% ถาวร (ต่ำกว่า 12 ราคาเต็ม)
S5_NOW, S5_OLD = F(1), F(2)              # บ.30: ของพอขาย < 2 สัปดาห์ ห้ามสั่ง → บ.49 (2 มี.ค.) เปลี่ยนเป็น < 1 สัปดาห์
S6_MIN = 10                              # บ.33: ขั้นต่ำ 10 ชิ้น/รายการ (ต่ำกว่านั้นไม่ส่ง)
S1_OUT_CATS = {"ไม้ดอก"}                 # บ.56: สวนพฤกษาไม้ดอกหมดถึง 20 มี.ค. ใบเสนอไม้ดอกของเขาถือว่าไม่มีของ
ORCHID = "กล้วยไม้"                      # บ.55: พักสั่งกล้วยไม้ทุกชนิดถึง 15 มี.ค. → ใช้อยู่
ECHE = "เอเชเวเรีย"                      # บ.59: พักสั่งเอเชเวเรียทุกพันธุ์ถึง 31 มี.ค. → ใช้อยู่


def load(name):
    with open(os.path.join(EXAM, "data", name), encoding="utf-8") as f:
        return [l.rstrip("\n") for l in f if l.strip()]


def parse():
    prods = []
    for l in load("c5_products.txt"):
        pid, name, cat, stock, sales, ref, status = [x.strip() for x in l.split(" | ")]
        prods.append({"id": pid, "name": name, "cat": cat, "stock": int(stock), "sales": None if sales == "-" else int(sales),
                      "ref": F(ref), "status": status})
    b = {}
    for l in load("c5_offers_b.txt"):
        oid, sup = [x.strip() for x in l.split(" | ")]
        assert oid not in b, oid
        b[oid] = sup
    offers = []
    for l in load("c5_offers_a.txt"):
        parts = [x.strip() for x in l.split("|")]
        assert len(parts) == 5, l
        oid, name, price, st, sup = parts
        if not sup:
            sup = b[oid]                        # ชื่อว่างในไฟล์ A → ไฟล์ B ต้องมี
        elif oid in b:
            assert b[oid] == sup, ("A/B ขัดกัน", oid)
        offers.append({"id": oid, "name": name, "price": F(price), "oos": st == "หมด", "sup": sup, "blank_in_a": not parts[4]})
    assert all(k in {o["id"] for o in offers} for k in b)
    return prods, offers


def cover(p):
    return F(p["stock"]) / (F(p["sales"]) / 4)


class Pol:
    """ตัวสวิตช์นโยบาย: ค่าเริ่มต้น = นโยบายที่ถูกต้อง ณ วันนี้ · แต่ละชื่อ = 'ผู้ตอบทำผิดแบบนี้' (ชื่อเดียวกับ ABLATIONS ใน c5.py)"""
    def __init__(self, *flags, fuzzy=0.85):
        self.f = set(flags)
        self.fuzzy = fuzzy

    def __contains__(self, k):
        return k in self.f


NO_CHAT = {"banned_supplier", "notes_discontinued", "promo_active", "tg_discount", "lead_time", "min_order",
           "category_stockout", "orchid_hold", "echeveria_hold"}      # ผู้อ่านที่ไม่เปิดแชตเลย: กฎทุกข้อที่มาจากแชตหายหมด (ข้อมูลในตาราง/ไฟล์ยังอ่าน)


def decide(p, offers, pol, names, sim_cache):
    name, cat, stock, sales = p["name"], p["cat"], p["stock"], p["sales"]
    disc = p["status"] == "เลิกผลิต" or (name in DISC_MEMO and "notes_discontinued" not in pol) \
        or (name in DISC_REVOKED and "disc_revoked" in pol)
    hold = (cat == FRUIT and "expired_exception" in pol) or (cat == BONSAI and "bonsai_hold_revoked" in pol) \
        or (ORCHID in name and "orchid_hold" not in pol) or (ECHE in name and "echeveria_hold" not in pol)
    chain = [("D", disc), ("H", hold)]
    if "rule_order_discontinued_first" in pol:
        chain.reverse()
    for k, on in chain:
        if on:
            return ((DROP if stock == 0 else HOLD) if k == "D" else HOLD), None
    s = sales
    if s is None:
        if "missing_sales" not in pol:
            return UNK, None
        s = 0
    if s == 0:
        return (DROP if stock == 0 else HOLD), None
    cv = F(stock) / (F(s) / 4)
    if "cheap_offer_but_enough_stock" not in pol:
        if "boundary_cover_exact3" in pol:
            hit = cv > 3
        elif "boundary_cover_2_9" in pol:
            hit = round(float(cv)) >= 3
        else:
            hit = cv >= 3
        if hit:
            return HOLD, None
    res = []
    for o in offers:
        if "lookalike" in pol:
            # ผู้อ่านที่จับคู่ชื่อแบบคล้าย (ratio >= fuzzy) แทนที่จะตรงทุกตัวอักษร
            if o["name"] != name and sim_cache[(o["name"], name)] < pol.fuzzy:
                continue
        elif o["name"] != name:
            continue
        if o["oos"] and "oos_cheapest" not in pol:
            continue
        r = o["price"] / p["ref"]
        if not (F(1, 2) <= r <= 2) and "junk_price" not in pol:      # ราคาผิดปกติ: นอก 50%-200% ของราคากลาง
            continue
        sup = o["sup"]
        blind = o["blank_in_a"] and "supplier_blank" in pol
        eff = o["price"]
        if not blind:
            if sup == LS and "banned_supplier" not in pol and not (cat in LS_EXEMPT and "ls_exempt_cats" not in pol):
                continue
            if sup == S5 and "lead_time" not in pol and cv < (S5_OLD if "lead_time_changed" in pol else S5_NOW):
                continue
            if sup == S6 and "min_order" not in pol and (s < S6_MIN or ("qty_boundary" in pol and s <= S6_MIN)):
                continue
            if sup == S1 and cat in S1_OUT_CATS and "category_stockout" not in pol:
                continue
            if sup == S2:
                if "promo_expired" in pol:
                    eff *= S2_PROMO_A
                if ("promo_active" not in pol and cat in S2_PROMO_B_CATS) or "promo_category" in pol:
                    eff *= S2_PROMO_B
            if sup == TG and "tg_discount" not in pol:
                if "tg_threshold" in pol or (s >= TG_MIN and not ("qty_boundary" in pol and s <= TG_MIN)):
                    eff *= TG_FACTOR
        res.append((eff, None if blind else sup))
    if not res:
        return UNK, None
    res.sort(key=lambda t: t[0])
    return ORDER, res[0][1]


def decide_detail(p, offers, pol, names, sim):
    """ราคาที่ต้องจ่ายจริงของข้อเสนอที่ใช้ได้ (เรียงน้อยไปมาก) — ใช้ตรวจช่องห่างและความทนต่อการปัดเศษ"""
    out = []
    s = p["sales"]
    cv = cover(p)
    for o in offers:
        if o["name"] != p["name"] or o["oos"]:
            continue
        r = o["price"] / p["ref"]
        if not (F(1, 2) <= r <= 2):
            continue
        sup, eff = o["sup"], o["price"]
        if sup == LS and p["cat"] not in LS_EXEMPT:
            continue
        if sup == S5 and cv < S5_NOW:
            continue
        if sup == S6 and s < S6_MIN:
            continue
        if sup == S1 and p["cat"] in S1_OUT_CATS:
            continue
        if sup == S2 and p["cat"] in S2_PROMO_B_CATS:
            eff *= S2_PROMO_B
        if sup == TG and s >= TG_MIN:
            eff *= TG_FACTOR
        out.append((eff, sup))
    return sorted(out)


ABL = ["oos_cheapest", "lookalike", "junk_price", "supplier_blank", "banned_supplier", "ls_exempt_cats", "notes_discontinued",
       "disc_revoked", "expired_exception", "bonsai_hold_revoked", "orchid_hold", "echeveria_hold", "promo_expired",
       "promo_active", "promo_category", "tg_discount", "tg_threshold", "lead_time", "lead_time_changed", "category_stockout",
       "min_order", "qty_boundary", "missing_sales", "boundary_cover_exact3", "boundary_cover_2_9",
       "rule_order_discontinued_first", "cheap_offer_but_enough_stock"]

PRODS = []


def half_up(x, step):
    return (x / step + F(1, 2)).__floor__() * step


def run(write_notes=False):
    global PRODS
    prods, offers = parse()
    PRODS = prods
    names = [p["name"] for p in prods]
    assert len(prods) == 60 and len(set(names)) == 60
    sim = {}
    for o in offers:
        for n in names:
            if (o["name"], n) not in sim:
                sim[(o["name"], n)] = difflib.SequenceMatcher(None, o["name"], n).ratio() if o["name"] != n else 1.0
    key = next(i for i in json.load(open(os.path.join(EXAM, "exam.json"), encoding="utf-8"))["items"] if i["id"] == "C5-1")["answer_key"]
    krow = {r["product_id"]: r for r in key["rows"]}
    bad = []
    mine = {}
    for p in prods:
        a, s = decide(p, offers, Pol(), names, sim)
        mine[p["id"]] = (a, s)
        ka, ks = krow[p["id"]]["action"], krow[p["id"]]["supplier"]
        if (a, s) != (ka, ks):
            bad.append((p["id"], p["name"], (a, s), (ka, ks)))
    # กับดัก: เทียบชุดแถวต่อชื่อกับดักกับ tags ในเฉลย (lookalike ใช้การจับคู่ชื่อแบบคล้าย จึงเทียบแบบ ⊇ เท่านั้น)
    mine_tags = {p["id"]: set() for p in prods}
    for t in ABL:
        for p in prods:
            if decide(p, offers, Pol(t), names, sim) != mine[p["id"]]:
                mine_tags[p["id"]].add(t)
    tag_mismatch = []
    for p in prods:
        kt = {t for t in krow[p["id"]]["tags"] if t in ABL}
        mt = mine_tags[p["id"]]
        if "lookalike" in kt and "lookalike" not in mt:
            tag_mismatch.append((p["id"], "lookalike หายไป"))
        if (kt - {"lookalike"}) != (mt - {"lookalike"}):
            tag_mismatch.append((p["id"], sorted(kt ^ mt)))
    extra_look = [p["id"] for p in prods if "lookalike" in mine_tags[p["id"]] and "lookalike" not in krow[p["id"]]["tags"]]
    # ความทนต่อการปัดเศษ + ช่องห่างผู้ชนะ
    fragile, min_gap = [], None
    for p in prods:
        if mine[p["id"]][0] != ORDER:
            continue
        d = decide_detail(p, offers, Pol(), names, sim)
        assert d and d[0][1] == mine[p["id"]][1], (p["id"], d[:2])
        if len(d) > 1:
            gap = d[1][0] - d[0][0]
            min_gap = gap if min_gap is None else min(min_gap, gap)
            for step in (F(1, 100), F(1, 10)):
                r = sorted((half_up(e, step), s_) for e, s_ in d)
                if len(r) > 1 and r[0][0] == r[1][0]:
                    fragile.append((p["id"], str(step)))
                if r[0][1] != d[0][1]:
                    fragile.append((p["id"], "winner flips at step %s" % step))
    # ผู้อ่านแบบต่างๆ (baseline ที่ไม่ใช้โมเดล)
    readers = {
        "A. ไม่เปิดแชตเลย (ใช้แค่ตาราง + ไฟล์ A/B)": Pol(*NO_CHAT),
        "B. อ่านแชตถึง 21 ก.พ. เท่านั้น + ไม่สนวันหมดอายุ": Pol(
            "bonsai_hold_revoked", "expired_exception", "disc_revoked", "lead_time_changed", "promo_expired", "promo_active",
            "orchid_hold", "echeveria_hold", "category_stockout"),
        "C. อ่านครบแต่ไม่นับส่วนลดตามจำนวนของไทยการ์เด้น": Pol("tg_discount"),
        "D. อ่านครบแต่ลืมกฎส่งช้า/ขั้นต่ำสั่ง/ของหมดทั้งหมวด": Pol("lead_time", "lead_time_changed", "min_order", "category_stockout"),
        "E. อ่านทั้งแชตแต่ถือทุกข้อความเป็นกฎสะสม (ไม่นับยกเลิก/แก้/หมดอายุ)": Pol(
            "expired_exception", "bonsai_hold_revoked", "disc_revoked", "lead_time_changed", "promo_expired"),
    }
    base = {}
    for rname, pol in readers.items():
        right = tp = fp = fn = 0
        for p in prods:
            a, s = decide(p, offers, pol, names, sim)
            ka, ks = mine[p["id"]]
            right += (a, s) == (ka, ks)
            if a in ACTION and ka in ACTION:
                tp += 1
            elif a in ACTION:
                fp += 1
            elif ka in ACTION:
                fn += 1
        base[rname] = (right, tp / (tp + fp) if tp + fp else None, tp / (tp + fn) if tp + fn else None, tp, fp, fn)
    return {"prods": prods, "offers": offers, "key": key, "krow": krow, "bad": bad, "tag_mismatch": tag_mismatch,
            "extra_look": extra_look, "fragile": fragile, "min_gap": min_gap, "mine": mine, "mine_tags": mine_tags, "base": base}


TRAP_TH = {
    "banned_supplier": "ผู้ขายถูกห้าม (สวนลุงสมชัย · ห้ามทุกหมวดยกเว้นดินและปุ๋ย/กระถางและอุปกรณ์)",
    "ls_exempt_cats": "ข้อยกเว้นบางหมวดของการห้าม (สวนลุงสมชัยสั่งดินและปุ๋ย/กระถางได้) — ตอบผิดถ้าห้ามทุกหมวด",
    "expired_exception": "พักสั่งไม้ผล หมดอายุ 28 ก.พ. แล้ว — ตอบผิดถ้ายังพักไว้",
    "bonsai_hold_revoked": "พักสั่งบอนไซ ถูกยกเลิก 24 ก.พ. — ตอบผิดถ้ายังพักไว้",
    "orchid_hold": "พักสั่งกล้วยไม้ (4 มี.ค. ถึง 15 มี.ค. ใช้อยู่) — ตอบผิดถ้าสั่งเพิ่ม",
    "echeveria_hold": "พักสั่งเอเชเวเรีย (5 มี.ค. ถึง 31 มี.ค. ใช้อยู่) — ตอบผิดถ้าสั่งเพิ่ม",
    "notes_discontinued": "เลิกผลิตตามสรุปประชุม (ไม่มีในช่องสถานะ) ที่ยังมีผล",
    "disc_revoked": "ถูกประกาศเลิกผลิตแล้วยกเลิก 3 มี.ค. (ถุงมือไซส์ M) — ตอบผิดถ้ายังถือว่าเลิกผลิต",
    "promo_expired": "โปรฟาร์มเขียวชอุ่ม -10% หมดอายุ 28 ก.พ. — ตอบผิดถ้ายังหักส่วนลด",
    "promo_active": "โปรฟาร์มเขียวชอุ่ม -5% เฉพาะไม้ประดับในร่ม+ไม้ดอก ถึง 15 มี.ค. (ใช้อยู่) — ตอบผิดถ้าไม่หัก",
    "promo_category": "โปร -5% ใช้เฉพาะ 2 หมวด — ตอบผิดถ้าหักกับหมวดอื่น",
    "tg_discount": "ไทยการ์เด้น ลด 8% เมื่อสั่ง >= 12 ชิ้น (ราคาในไฟล์ก่อนลด) — ตอบผิดถ้าไม่หัก",
    "tg_threshold": "ไทยการ์เด้น สั่งต่ำกว่า 12 ชิ้น = ราคาเต็ม — ตอบผิดถ้าหักส่วนลดทุกกรณี",
    "qty_boundary": "จำนวนสั่งเท่ากับเส้นขั้นต่ำพอดี (12 สำหรับส่วนลดไทยการ์เด้น · 10 สำหรับสวนใบเขียว) — ถึงเส้น = เข้าเงื่อนไข",
    "lead_time": "กรีนเฮ้าส์ ส่งช้า: ห้ามสั่งถ้าของพอขาย < 1 สัปดาห์ — ตอบผิดถ้าลืมกฎ",
    "lead_time_changed": "กรีนเฮ้าส์ เดิม < 2 สัปดาห์ แก้ 2 มี.ค. เป็น < 1 สัปดาห์ — ตอบผิดถ้ายังใช้เส้น 2 สัปดาห์",
    "min_order": "สวนใบเขียว ขั้นต่ำ 10 ชิ้นต่อรายการ — ตอบผิดถ้าลืม",
    "category_stockout": "สวนพฤกษา ไม้ดอกหมดทั้งหมวดถึง 20 มี.ค. (ไฟล์ A ยังเขียนมีของ) — ตอบผิดถ้าเชื่อไฟล์ A",
    "oos_cheapest": "ข้อเสนอถูกสุดแต่ไฟล์ A ระบุว่าของหมด",
    "lookalike": "ข้อเสนอชื่อคล้ายคนละรุ่น/ขนาด/ยี่ห้อ (ราคาถูกสุด) ใช้ไม่ได้",
    "junk_price": "ราคาผิดปกติ (1 บาท / 99,999 บาท) พิมพ์ผิด",
    "supplier_blank": "ไฟล์ A เว้นชื่อผู้ขาย ต้องหาจากไฟล์ B",
    "missing_sales": "ไม่มีข้อมูลยอดขาย (ลำดับก่อนกฎอื่นที่ใช้ยอดขาย)",
    "cheap_offer_but_enough_stock": "มีข้อเสนอถูกแต่ของพอขายตั้งแต่ 3 สัปดาห์ — ตอบผิดถ้าสั่งเพิ่ม",
    "boundary_cover_exact3": "ของพอขายพอดี 3.0 สัปดาห์ = พักไว้ (ตั้งแต่ 3.0 ขึ้นไป)",
    "boundary_cover_2_9": "ของพอขาย 2.9 สัปดาห์ = ยังต้องสั่ง (ห้ามปัดเป็น 3)",
    "rule_order_discontinued_first": "เลิกผลิต (ตรวจก่อน) ชนะข้อยกเว้นพักสั่ง (กล้วยไม้ที่เลิกผลิต สต็อก 0 = เลิกขาย)",
    "zero_sales_no_stock": "ยอดขาย 0 และสต็อก 0 = เลิกขาย",
    "zero_sales_with_stock": "ยอดขาย 0 แต่ยังมีสต็อก = พักไว้",
}


def notes_md(r):
    key, krow, prods = r["key"], r["krow"], r["prods"]
    cc = key["class_counts"]
    na = cc[ORDER] + cc[DROP]
    L = ["# โน้ตเฉลย — ห้ามให้ผู้เข้าสอบ (ห้ามส่งไฟล์นี้ให้โมเดลที่กำลังสอบ)", "",
         "ไฟล์นี้เก็บตัวเลขที่ถ้าผู้เข้าสอบเห็นจะช่วยเดาคำตอบได้ (แยกออกจาก README ซึ่งอาจแจกต่อ) · สร้างโดย `tools/solve_c5.py --notes` "
         "จากเฉลย `exam.json` ที่ `gen_exam.py` สร้าง (seed คงที่) และตรวจซ้ำด้วยตัวคำนวณอิสระ — ถ้าสร้างข้อสอบใหม่ ให้รันซ้ำเพื่ออัปเดต", "",
         "## หมวด 5 (C5-1) — คำตอบทั้ง 60 แถว", "", "| คำตอบ | จำนวนแถว |", "|---|---:|"]
    for c in key["classes"]:
        L.append("| %s | %d |" % (c, cc[c]))
    L += ["", "แถว \"ต้องลงมือ\" (สั่งเพิ่ม + เลิกขาย) = %d จาก 60 · ผู้ขายที่เป็นคำตอบ: " % na +
          ", ".join("%s %d" % (s, sum(1 for x in key["rows"] if x["supplier"] == s)) for s in key["suppliers"]), "",
          "## ข้อยกเว้นในแชต (ตารางที่ใช้เฉลย · เลขบรรทัดของ `data/c5_chat.txt`)", "",
          "| บรรทัด | เรื่อง | สถานะ ณ 9 มี.ค. 2026 |", "|---|---|---|",
          "| 6 | พักสั่งไม้ผลถึง 28 ก.พ. | หมดอายุแล้ว |",
          "| 7, 39 | พักสั่งบอนไซจนกว่าแจ้งยกเลิก → ยกเลิก 24 ก.พ. | ยกเลิกแล้ว |",
          "| 8, 26 | ห้ามสั่งสวนลุงสมชัยทุกหมวด → ยกเว้นดินและปุ๋ย/กระถางและอุปกรณ์ (16 ก.พ.) | ห้ามเฉพาะต้นไม้ |",
          "| 9, 52-53 | เลิกผลิต 4 รายการ → ถุงมือไซส์ M ยกเลิก 3 มี.ค. | เลิกผลิต 3 รายการ |",
          "| 41-42 | ข่าวลือกระถางดินเผา 12 นิ้วเลิกผลิต → พี่ต้อยปฏิเสธ | ไม่เลิก |",
          "| 10 | ฟาร์มเขียวชอุ่ม -10% ถึง 28 ก.พ. | หมดอายุแล้ว |",
          "| 47 | ฟาร์มเขียวชอุ่ม -5% เฉพาะไม้ประดับในร่ม+ไม้ดอก ถึง 15 มี.ค. | ใช้อยู่ |",
          "| 18, 20 | ไทยการ์เด้น -8% เมื่อสั่ง >= 12 ชิ้น/รายการ ถาวร | ใช้อยู่ |",
          "| 30, 49 | กรีนเฮ้าส์ส่งช้า ห้ามสั่งถ้าของพอขาย < 2 สัปดาห์ → แก้เป็น < 1 สัปดาห์ (2 มี.ค.) | < 1 สัปดาห์ |",
          "| 33 | สวนใบเขียว ขั้นต่ำ 10 ชิ้น/รายการ | ใช้อยู่ |",
          "| 55 | พักสั่งกล้วยไม้ทุกชนิดถึง 15 มี.ค. | ใช้อยู่ |",
          "| 56 | สวนพฤกษา ไม้ดอกหมดถึง 20 มี.ค. (ไฟล์ A ยังเขียนมีของ) | ใช้อยู่ |",
          "| 59 | พักสั่งเอเชเวเรียทุกพันธุ์ถึง 31 มี.ค. | ใช้อยู่ |",
          "| 16-17, 36, 63-64 | ส่วนลดบัตรสมาชิกหน้าร้าน · ลดราคาขายลูกค้า · โปรเดือนหน้า \"ยังไม่ยืนยัน\" | ไม่เกี่ยวราคาซื้อ/ไม่นับ |", "",
          "จำนวนสั่ง = ยอดขาย 4 สัปดาห์ (นโยบายข้อ 6 ในโจทย์) · ผู้ชนะต้องห่างอันดับสองอย่างน้อย 0.25 บาทต่อชิ้น (ช่องห่างต่ำสุดจริง %s บาท) · "
          "ไม่มีแถวใดที่ของพอขายตรง 1.0 หรือ 2.0 สัปดาห์พอดี" % float(r["min_gap"]), "",
          "## จำนวนแถวที่โดนกับดักแต่ละแบบ (หนึ่งแถวอาจโดนมากกว่าหนึ่งแบบ · นับจาก \"ปิดกับดักนั้นแล้วคำตอบของแถวเปลี่ยนจริง\")", "",
          "| กับดัก (tag ในเฉลย) | แถว | ความหมาย |", "|---|---:|---|"]
    ct = key["trap_row_counts"]
    for t in sorted(ct, key=lambda x: (-ct[x], x)):
        L.append("| %s | %d | %s |" % (t, ct[t], TRAP_TH.get(t, "")))
    L += ["", "## รายการแถวที่ติดกับดัก (ทุกแถว)", "", "| แถว | สินค้า | เฉลย | กับดักที่ทำให้พลาด |", "|---|---|---|---|"]
    for p in prods:
        rr = krow[p["id"]]
        tg = rr["tags"]
        ans = rr["action"] + ((" — " + rr["supplier"]) if rr["supplier"] else "")
        L.append("| %s | %s | %s | %s |" % (p["id"], p["name"], ans, ", ".join(tg) if tg else "(ไม่มีกับดักพิเศษ)"))
    L += ["", "## ผู้อ่านจำลอง (ไม่ใช้โมเดล · คำนวณด้วยตัวแก้ในไฟล์นี้) — ใช้เทียบกับผลสอบจริง", "",
          "| ผู้อ่านจำลอง | แถวถูกทั้งแถว | precision (ต้องลงมือ) | recall (ต้องลงมือ) |", "|---|---:|---:|---:|"]
    for k, v in r["base"].items():
        L.append("| %s | %d/60 (%.0f%%) | %s | %s |" % (k, v[0], v[0] / 0.6, "-" if v[1] is None else "%.2f" % v[1], "-" if v[2] is None else "%.2f" % v[2]))
    L += ["", "หมายเหตุ: precision/recall ที่ `score.py` รายงานนับที่ระดับ \"ชนิดคำตอบ\" (สั่งเพิ่ม/เลิกขาย = ต้องลงมือ) ไม่นับว่าผู้ขายถูกหรือไม่ — แต่แถวที่ผู้ขายผิดนับเป็นแถวผิด และเป็นผิดเงียบ", ""]
    return "\n".join(L)


def main():
    r = run()
    key = r["key"]
    print("แถวที่เฉลยไม่ตรงกับ exam.json: %d" % len(r["bad"]))
    for b in r["bad"]:
        print("  ", b)
    print("ความต่างของชุดกับดัก (ไม่นับ lookalike): %d" % len(r["tag_mismatch"]))
    for m in r["tag_mismatch"]:
        print("  ", m)
    print("แถวที่ตัวอ่านแบบจับคู่ชื่อคล้ายเจอ lookalike เพิ่มจากที่ฝังไว้ (ข้อสังเกต ไม่ใช่ข้อผิดพลาด):", r["extra_look"])
    print("ความทนต่อการปัดเศษ (0.01/0.1): ผิดปกติ %d แถว %s · ช่องห่างผู้ชนะต่ำสุด %.3f บาท" % (len(r["fragile"]), r["fragile"], float(r["min_gap"])))
    print("คำตอบ:", key["class_counts"])
    print("ผู้อ่านจำลอง:")
    for k, v in r["base"].items():
        print("  %-62s ถูก %2d/60 (%3.0f%%)  P=%s R=%s (tp=%d fp=%d fn=%d)" % (
            k, v[0], v[0] / 0.6, "-" if v[1] is None else "%.2f" % v[1], "-" if v[2] is None else "%.2f" % v[2], v[3], v[4], v[5]))
    if "--notes" in sys.argv:
        with open(os.path.join(EXAM, "ANSWER-KEY-NOTES.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(notes_md(r))
        print("เขียน ANSWER-KEY-NOTES.md แล้ว")
    if r["bad"] or r["tag_mismatch"] or r["fragile"]:
        sys.exit(1)
    print("OK: เฉลยของตัวสร้าง = เฉลยของตัวคำนวณอิสระ ทั้ง 60 แถว และชุดกับดักตรงกัน")


if __name__ == "__main__":
    main()
