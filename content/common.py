# -*- coding: utf-8 -*-
"""ตัวช่วยกลางของตัวสร้างข้อสอบ (stdlib ล้วน)"""
import json
from decimal import Decimal, ROUND_HALF_UP

CATS = {
    1: "สรุปเอกสาร",
    2: "ตอบแชตลูกค้า",
    3: "จัดข้อมูลลงตาราง",
    4: "คิดเลขงานขาย",
    5: "ทำตามกฎที่มีข้อยกเว้น",
    6: "หาคำตอบในเอกสารยาว",
    7: "แปลภาษา",
    8: "อ่านรูป",
    9: "สูตร Excel / โค้ดสั้น",
}

THAI_MONTHS_FULL = ["มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม", "มิถุนายน",
                    "กรกฎาคม", "สิงหาคม", "กันยายน", "ตุลาคม", "พฤศจิกายน", "ธันวาคม"]
THAI_MONTHS_ABBR = ["ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.",
                    "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."]


def D(x):
    return Decimal(str(x))


def r2(x):
    """ปัดครึ่งขึ้น 2 ตำแหน่ง -> float"""
    return float(D(x).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def d2(x):
    return D(x).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def fmt_json_instruction(example, null_note=True, extra=""):
    """ข้อความบังคับรูปแบบคำตอบ (ฝังในพรอมต์ทุกข้ออัตโนมัติ)"""
    ex = json.dumps(example, ensure_ascii=False, indent=2)
    s = ("รูปแบบคำตอบ: อธิบายวิธีคิดสั้นๆ ได้ แต่ต้องปิดท้ายด้วยบล็อก ```json เพียงบล็อกเดียวเป็นคำตอบสุดท้าย "
         "(ตรวจเฉพาะบล็อก json สุดท้ายในคำตอบ) หน้าตาดังนี้\n```json\n" + ex + "\n```")
    if null_note:
        s += "\nช่องไหนไม่แน่ใจหรือหาข้อมูลไม่ได้ ให้ใส่ null — ห้ามเดา"
    if extra:
        s += "\n" + extra
    return s


def mk(id, cat, title, body, answer_format, grading, answer_key=None, rubric=None, images=None, meta=None):
    prompt = body.rstrip() + "\n\n" + answer_format.strip()
    it = {
        "id": id,
        "category": cat,
        "category_th": CATS[cat],
        "title_th": title,
        "prompt": prompt,
        "images": images or [],
        "grading": grading,
        "answer_format": answer_format.strip(),
    }
    if grading == "auto":
        it["answer_key"] = answer_key
    else:
        it["rubric"] = rubric
    if meta:
        it["meta"] = meta
    return it


def must(t):
    return {"kind": "must", "text": t}


def must_not(t):
    return {"kind": "must_not", "text": t}


def optional(t):
    """ข้อเสริม: ไม่นับในตัวหารของคะแนน (ทำได้ก็ดี ไม่ทำก็ไม่หัก) แต่ถ้าทำต้องไม่ผิด"""
    return {"kind": "optional", "text": t}
