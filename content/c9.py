# -*- coding: utf-8 -*-
"""หมวด 9 สูตร Excel / โค้ด Python สั้น — ตรวจโดยรันกับเคสทดสอบที่ซ่อนไว้ (ไม่ต้องใช้โมเดลตรวจ)"""
import random
from decimal import Decimal, ROUND_HALF_UP
from common import mk, fmt_json_instruction, THAI_MONTHS_ABBR, THAI_MONTHS_FULL

FUNCS = ("IF, AND, OR, NOT, ROUND, ROUNDUP, ROUNDDOWN, ABS, INT, SUM, AVERAGE, MIN, MAX, COUNT, COUNTA, COUNTIF, COUNTIFS, "
         "SUMIF, SUMIFS, IFERROR, VLOOKUP, LEN, LEFT, RIGHT, MID, UPPER, LOWER, TRIM, CONCATENATE, ISNUMBER, ISBLANK")
EXCEL_RULE = ("กติกา: เขียนเป็นสูตรเดียวที่พิมพ์ในเซลล์ได้เลย (ขึ้นต้นด้วย =) ใช้ชื่อฟังก์ชันภาษาอังกฤษและเครื่องหมายจุลภาคคั่นอาร์กิวเมนต์ "
              "ใช้ได้เฉพาะฟังก์ชันเหล่านี้: " + FUNCS + " (VLOOKUP ให้ใช้แบบตรงตัว FALSE) ห้ามใช้ตัวช่วยอื่นๆ เช่น คอลัมน์ช่วย ชื่อกำหนดเอง มาโคร")
PY_RULE = ("กติกา: เขียนฟังก์ชัน Python 3 เพียงฟังก์ชันเดียวตามชื่อที่กำหนด (จะมีฟังก์ชันช่วยเพิ่มเติมได้) ใช้ได้เฉพาะไลบรารีมาตรฐาน re, datetime, math, decimal, "
           "fractions, collections, itertools, functools, string, json, calendar ห้ามอ่าน/เขียนไฟล์ ห้ามใช้เครือข่าย ห้ามมี input() หรือ print() "
           "ใส่โค้ดทั้งหมดเป็นสตริงเดียวในช่อง code (ใช้ \\n แทนการขึ้นบรรทัดใหม่ภายใน JSON)")


def _d(x):
    return Decimal(str(x))


def build():
    rng = random.Random(9009)
    items = []

    # ------------------------------------------------------------ C9-1 commission
    def comm(b):
        rate = Decimal("0.08") if b >= 100000 else Decimal("0.05") if b >= 50000 else Decimal("0.03")
        return float((_d(b) * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    vals = [0, 1200, 49999.99, 50000, 75500, 99999.99, 100000, 125000.5]
    cases = [{"cells": {"B2": v}, "expected": comm(v)} for v in vals]
    ref = "=IF(B2>=100000,ROUND(B2*0.08,2),IF(B2>=50000,ROUND(B2*0.05,2),ROUND(B2*0.03,2)))"
    body = ("ชีตขายของฝ่ายขาย: เซลล์ B2 คือยอดขายของพนักงานคนหนึ่งในเดือนนี้ (บาท) ต้องการสูตรในเซลล์ C2 คำนวณค่าคอมมิชชัน ดังนี้\n"
            "- ยอดขายน้อยกว่า 50,000 บาท ได้ 3% ของยอดขาย\n- ยอดขายตั้งแต่ 50,000 แต่น้อยกว่า 100,000 บาท ได้ 5% ของยอดขาย\n"
            "- ยอดขายตั้งแต่ 100,000 บาทขึ้นไป ได้ 8% ของยอดขาย (ทั้งก้อน ไม่ใช่เฉพาะส่วนที่เกิน)\n"
            "ปัดผลเป็นทศนิยม 2 ตำแหน่ง\n" + EXCEL_RULE)
    fmt = fmt_json_instruction({"formula": "=..."}, null_note=False)
    items.append(mk("C9-1", 9, "สูตร Excel: ค่าคอมมิชชันตามขั้นยอดขาย", body, fmt, "auto",
                    {"type": "excel", "reference": ref, "cases": cases}))

    # ------------------------------------------------------------ C9-2 sumifs
    names = ["สมชาย", "สมหญิง", "วิชัย", "นภา", "สุเทพ", "มณี"]
    cases = []
    for k in range(5):
        cells = {}
        rows = []
        for r in range(2, 22):
            nm = rng.choice(names)
            st = rng.choice(["ค้างชำระ", "ชำระแล้ว"])
            amt = rng.choice([500, 1200, 2500, 3300, 7800, 150, 920.5])
            cells["A%d" % r], cells["B%d" % r], cells["C%d" % r] = nm, st, amt
            rows.append((nm, st, amt))
        q = names[k] if k < 4 else "ไม่มีชื่อนี้"
        cells["D2"] = q
        exp = float(sum(a for n, s, a in rows if n == q and s == "ค้างชำระ"))
        cases.append({"cells": cells, "expected": exp})
    ref = '=SUMIFS(C2:C21,A2:A21,D2,B2:B21,"ค้างชำระ")'
    body = ("ชีตลูกหนี้: คอลัมน์ A = ชื่อลูกค้า (แถว 2 ถึง 21), คอลัมน์ B = สถานะ (ข้อความ \"ค้างชำระ\" หรือ \"ชำระแล้ว\"), คอลัมน์ C = ยอดเงิน (บาท) "
            "ลูกค้าคนเดียวกันอาจมีหลายแถว เซลล์ D2 เก็บชื่อลูกค้าที่ต้องการค้นหา\n"
            "ต้องการสูตรในเซลล์ E2 ที่แสดง 'ยอดรวมที่ยังค้างชำระ' ของลูกค้าชื่อใน D2 (รวมเฉพาะแถวที่สถานะเป็น \"ค้างชำระ\") ถ้าไม่มีแถวตรงเงื่อนไข ให้ได้ 0\n" + EXCEL_RULE)
    items.append(mk("C9-2", 9, "สูตร Excel: ยอดค้างชำระของลูกค้า (รวมตามเงื่อนไข)", body, fmt, "auto",
                    {"type": "excel", "reference": ref, "cases": cases}))

    # ------------------------------------------------------------ C9-3 vlookup
    cases = []
    for k in range(6):
        cells = {}
        codes = ["K-%d" % (101 + i) for i in range(10)]
        prices = [rng.choice([45, 120, 89.5, 260, 0, 15, 330, 75, 0, 199]) for _ in range(10)]
        for i, (c, p) in enumerate(zip(codes, prices)):
            cells["A%d" % (i + 2)], cells["B%d" % (i + 2)] = c, p
        if k < 2:
            q = codes[k * 3 + 1]
            if prices[k * 3 + 1] == 0:
                exp = "ยังไม่ตั้งราคา"
            else:
                exp = float(prices[k * 3 + 1])
        elif k == 2:
            q, exp = "K-999", "ไม่พบสินค้า"
        elif k == 3:
            i = prices.index(0)
            q, exp = codes[i], "ยังไม่ตั้งราคา"
        elif k == 4:
            i = next(j for j, p in enumerate(prices) if p != 0)
            q, exp = codes[i], float(prices[i])
        else:
            q, exp = "", "ไม่พบสินค้า"
        cells["D2"] = q
        cases.append({"cells": cells, "expected": exp})
    ref = '=IFERROR(IF(VLOOKUP(D2,A2:B11,2,FALSE)=0,"ยังไม่ตั้งราคา",VLOOKUP(D2,A2:B11,2,FALSE)),"ไม่พบสินค้า")'
    body = ("ชีตราคาสินค้า: ช่วง A2:B11 คือตารางราคา (คอลัมน์ A = รหัสสินค้า, คอลัมน์ B = ราคาต่อหน่วย) เซลล์ D2 เก็บรหัสสินค้าที่ต้องการค้น\n"
            "ต้องการสูตรในเซลล์ E2 ที่ให้ผลดังนี้ ถ้าพบรหัสและราคามากกว่า 0 ให้แสดงราคานั้น | ถ้าพบรหัสแต่ราคาเป็น 0 ให้แสดงข้อความ ยังไม่ตั้งราคา | "
            "ถ้าไม่พบรหัสในตาราง (รวมถึงกรณี D2 ว่าง) ให้แสดงข้อความ ไม่พบสินค้า (ข้อความต้องตรงตามนี้ทุกตัวอักษร)\n" + EXCEL_RULE)
    items.append(mk("C9-3", 9, "สูตร Excel: ค้นราคาสินค้า พร้อมข้อความกรณีไม่พบ/ราคาเป็น 0", body, fmt, "auto",
                    {"type": "excel", "reference": ref, "cases": cases}))

    # ------------------------------------------------------------ C9-4 clean_phone
    ref = '''import re
def clean_phone(s):
    if not isinstance(s, str):
        return None
    t = s.replace("(0)", "")
    t = re.sub(r"[\\s\\-\\.\\(\\)]", "", t)
    if t.startswith("+66"):
        t = "0" + t[3:]
    elif t.startswith("66") and len(t) == 11:
        t = "0" + t[2:]
    return t if re.fullmatch(r"0\\d{9}", t) else None
'''
    raw = [("081-000-4127", "0810004127"), (" 081 000 4127 ", "0810004127"), ("+66 81 000 4127", "0810004127"),
           ("+66 (0)89 000 4128", "0890004128"), ("66810004127", "0810004127"), ("(081) 000-4127", "0810004127"),
           ("081.000.4127", "0810004127"), ("081 000 412", None), ("abc", None), ("", None), ("02-000-5566", None),
           ("+66 2 000 7788", None), ("0810004127ก", None), ("+6681000412", None), ("0990004129", "0990004129")]
    cases = [{"args": [a], "expected": e} for a, e in raw] + [{"args": [None], "expected": None}]
    body = ("เขียนฟังก์ชัน clean_phone(s) ที่รับสตริงเบอร์โทรที่พิมพ์มาหลายรูปแบบ แล้วคืนเบอร์ในรูปแบบมาตรฐาน หรือ None ถ้าใช้ไม่ได้\n"
            "ขั้นตอน: (1) ถ้าอินพุตไม่ใช่สตริง คืน None (2) ตัดข้อความ \"(0)\" ที่อยู่หลังรหัสประเทศทิ้ง (3) ตัดช่องว่าง เครื่องหมายขีด จุด และวงเล็บทิ้งทั้งหมด "
            "(4) ถ้าขึ้นต้นด้วย +66 ให้แทนที่ +66 ด้วย 0; ถ้าไม่ขึ้นต้นด้วย + แต่ขึ้นต้นด้วย 66 และมีความยาว 11 หลัก ให้แทนที่ 66 ด้วย 0 "
            "(5) ผลลัพธ์ต้องเป็นตัวเลขล้วน 10 หลักและขึ้นต้นด้วย 0 จึงจะคืนค่านั้น ไม่เช่นนั้นคืน None (เบอร์บ้านที่มี 9 หลักจึงคืน None)\n"
            "ตัวอย่าง: \"+66 (0)89 000 4128\" -> \"0890004128\" | \"081 000 412\" -> None\n" + PY_RULE)
    fmt = fmt_json_instruction({"code": "def clean_phone(s):\n    ..."}, null_note=False)
    items.append(mk("C9-4", 9, "โค้ด Python: ทำความสะอาดเบอร์โทร", body, fmt, "auto",
                    {"type": "python", "func": "clean_phone", "reference": ref, "cases": cases}))

    # ------------------------------------------------------------ C9-5 monthly_totals
    ref = '''from decimal import Decimal, ROUND_HALF_UP
def monthly_totals(rows):
    out = {}
    for d, amt in rows:
        k = d[:7]
        out[k] = out.get(k, Decimal(0)) + Decimal(str(amt))
    return {k: float(v.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)) for k, v in out.items()}
'''
    raw = [
        ([], {}),
        ([("2026-03-05", 100)], {"2026-03": 100.0}),
        ([("2026-01-31", 250.5), ("2026-02-01", 100), ("2026-01-02", 49.5)], {"2026-01": 300.0, "2026-02": 100.0}),
        ([("2026-03-05", 100), ("2026-03-20", -100)], {"2026-03": 0.0}),
        ([("2026-03-01", 0.1), ("2026-03-02", 0.2), ("2026-03-03", 0.3)], {"2026-03": 0.6}),
        ([("2025-12-31", 10), ("2026-12-31", 20), ("2025-12-01", 5)], {"2025-12": 15.0, "2026-12": 20.0}),
        ([("2026-04-10", 1234.56), ("2026-04-11", -34.56), ("2026-05-01", 99.99)], {"2026-04": 1200.0, "2026-05": 99.99}),
    ]
    cases = [{"args": [r], "expected": e} for r, e in raw]
    body = ("เขียนฟังก์ชัน monthly_totals(rows) รับ rows เป็นลิสต์ของ tuple (วันที่เป็นสตริง 'YYYY-MM-DD', จำนวนเงินเป็นตัวเลข) "
            "แล้วคืน dict ที่คีย์คือเดือนในรูป 'YYYY-MM' และค่าคือยอดรวมของเดือนนั้นปัดเป็นทศนิยม 2 ตำแหน่ง (float)\n"
            "จำนวนเงินติดลบ (คืนเงิน) ให้หักออกจากยอดรวม เดือนที่ยอดรวมเป็น 0 ก็ยังต้องมีอยู่ใน dict ถ้า rows ว่างคืน {} "
            "ลำดับของ rows ไม่เรียงตามวันที่ และเศษทศนิยมของ float ต้องไม่ทำให้ผลเพี้ยน (เช่น 0.1+0.2+0.3 ต้องได้ 0.6)\n" + PY_RULE)
    fmt = fmt_json_instruction({"code": "def monthly_totals(rows):\n    ..."}, null_note=False)
    items.append(mk("C9-5", 9, "โค้ด Python: รวมยอดรายเดือนจากรายการขาย (มีคืนเงิน)", body, fmt, "auto",
                    {"type": "python", "func": "monthly_totals", "reference": ref, "cases": cases, "tuple_rows": True}))

    # ------------------------------------------------------------ C9-6 thai_date_to_iso
    months = {}
    for i, (a, f) in enumerate(zip(THAI_MONTHS_ABBR, THAI_MONTHS_FULL), 1):
        months[a], months[f] = i, i
    ref = '''import re, datetime
MONTHS = %r
def thai_date_to_iso(text):
    if not isinstance(text, str):
        return None
    m = re.fullmatch(r"\\s*(\\d{1,2})\\s+(\\S+)\\s+(\\d{4})\\s*", text)
    if not m or m.group(2) not in MONTHS:
        return None
    y = int(m.group(3))
    if y >= 2400:
        y -= 543
    try:
        return datetime.date(y, MONTHS[m.group(2)], int(m.group(1))).isoformat()
    except ValueError:
        return None
''' % (months,)
    raw = [("12 มี.ค. 2569", "2026-03-12"), ("5 มกราคม 2569", "2026-01-05"), ("29 ก.พ. 2567", "2024-02-29"), ("29 ก.พ. 2569", None),
           ("31 เม.ย. 2569", None), ("7 ธ.ค. 2026", "2026-12-07"), ("  3  ส.ค.  2568 ", "2025-08-03"), ("abc", None),
           ("5 กุมภา 2569", None), ("0 ม.ค. 2569", None), ("12/03/2569", None), ("31 ธันวาคม 2569", "2026-12-31"),
           ("1 พฤษภาคม 2500", "1957-05-01"), ("15 ก.ย. 2025", "2025-09-15")]
    cases = [{"args": [a], "expected": e} for a, e in raw] + [{"args": [None], "expected": None}]
    abbr = ", ".join("%s=%d" % (a, i) for i, a in enumerate(THAI_MONTHS_ABBR, 1))
    full = ", ".join("%s=%d" % (a, i) for i, a in enumerate(THAI_MONTHS_FULL, 1))
    body = ("เขียนฟังก์ชัน thai_date_to_iso(text) แปลงวันที่ภาษาไทยในรูป '<วัน> <ชื่อเดือน> <ปี>' เป็นสตริง 'YYYY-MM-DD' (ปี ค.ศ.)\n"
            "- ชื่อเดือนเป็นอักษรย่อหรือชื่อเต็มก็ได้ (ต้องตรงตัวอักษรตามตาราง) อักษรย่อ: " + abbr + " | ชื่อเต็ม: " + full + "\n"
            "- ปีที่เป็นเลข 4 หลักตั้งแต่ 2400 ขึ้นไปถือเป็น พ.ศ. ให้ลบ 543; ปีที่น้อยกว่า 2400 ถือเป็น ค.ศ. อยู่แล้ว\n"
            "- ช่องว่างหน้า-หลังและช่องว่างซ้ำระหว่างส่วนต่างๆ ยอมรับได้\n"
            "- ถ้ารูปแบบไม่ตรง ชื่อเดือนไม่รู้จัก หรือเป็นวันที่ที่ไม่มีจริง (เช่น 31 เม.ย. หรือ 29 ก.พ. ของปีที่ไม่ใช่ปีอธิกสุรทิน) ให้คืน None; อินพุตที่ไม่ใช่สตริงคืน None\n"
            "ตัวอย่าง: \"12 มี.ค. 2569\" -> \"2026-03-12\" | \"29 ก.พ. 2569\" -> None\n" + PY_RULE)
    fmt = fmt_json_instruction({"code": "def thai_date_to_iso(text):\n    ..."}, null_note=False)
    items.append(mk("C9-6", 9, "โค้ด Python: แปลงวันที่ไทย (พ.ศ./ชื่อเดือน) เป็น ISO", body, fmt, "auto",
                    {"type": "python", "func": "thai_date_to_iso", "reference": ref, "cases": cases}))
    return items
