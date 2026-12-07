# -*- coding: utf-8 -*-
"""หมวด 8 อ่านรูป — สร้างรูปด้วย Pillow (ใบเสร็จ ฉลาก ตารางสเปรดชีต โน้ตลายมือ) ข้อมูลสมมติทั้งหมด"""
import os
import random
from PIL import Image, ImageDraw, ImageFont
from common import mk, fmt_json_instruction

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(os.path.dirname(HERE), "fonts")


def F(name, size):
    path = os.path.join(FONTS, name)
    try:
        return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)
    except Exception:
        return ImageFont.truetype(path, size)


def _receipt(path):
    W, H = 640, 860
    img = Image.new("RGB", (W, H), (251, 250, 244))
    d = ImageDraw.Draw(img)
    f, fb, fs = F("Loma.ttf", 24), F("Loma-Bold.ttf", 26), F("Loma.ttf", 21)
    y = 28
    title = "ร้านชำป้าแดงมินิมาร์ท"
    d.text((W / 2, y), title, font=F("Loma-Bold.ttf", 34), fill=(20, 20, 20), anchor="mt"); y += 56
    d.text((W / 2, y), "ใบเสร็จรับเงิน / ใบกำกับภาษีอย่างย่อ", font=f, fill=(40, 40, 40), anchor="mt"); y += 40
    d.text((36, y), "เลขที่: RC-2569-004371", font=f, fill=(20, 20, 20)); y += 36
    d.text((36, y), "วันที่: 08/03/2569   เวลา 10:42 น.", font=f, fill=(20, 20, 20)); y += 44
    d.line((30, y, W - 30, y), fill=(60, 60, 60), width=2); y += 12
    d.text((36, y), "รายการ", font=fb, fill=(20, 20, 20))
    d.text((360, y), "จำนวน", font=fb, fill=(20, 20, 20), anchor="rt")
    d.text((480, y), "ราคา", font=fb, fill=(20, 20, 20), anchor="rt")
    d.text((W - 36, y), "รวม", font=fb, fill=(20, 20, 20), anchor="rt"); y += 44
    lines = [("น้ำดื่ม 1.5 ลิตร", 6, 12.00), ("ไข่ไก่ เบอร์ 2 (แผง)", 2, 98.00),
             ("ข้าวสารหอมมะลิ 5 กก.", 1, 185.00), ("สบู่ก้อน", 3, 18.50)]
    total = 0.0
    for nm, q, p in lines:
        amt = q * p
        total += amt
        d.text((36, y), nm, font=f, fill=(20, 20, 20))
        d.text((360, y), str(q), font=f, fill=(20, 20, 20), anchor="rt")
        d.text((480, y), "%.2f" % p, font=f, fill=(20, 20, 20), anchor="rt")
        d.text((W - 36, y), "%.2f" % amt, font=f, fill=(20, 20, 20), anchor="rt"); y += 42
    assert abs(total - 508.5) < 1e-9
    y += 6
    d.line((30, y, W - 30, y), fill=(60, 60, 60), width=2); y += 16
    d.text((36, y), "รวมเป็นเงิน", font=fb, fill=(20, 20, 20))
    d.text((W - 36, y), "%.2f" % total, font=fb, fill=(20, 20, 20), anchor="rt"); y += 44
    d.text((36, y), "ภาษีมูลค่าเพิ่ม 7% (รวมอยู่ในราคาแล้ว)", font=fs, fill=(20, 20, 20))
    d.text((W - 36, y), "33.27", font=fs, fill=(20, 20, 20), anchor="rt"); y += 44
    d.text((36, y), "ชำระโดย: พร้อมเพย์", font=f, fill=(20, 20, 20)); y += 56
    d.line((30, y, W - 30, y), fill=(60, 60, 60), width=1); y += 18
    d.text((W / 2, y), "ขอบคุณที่ใช้บริการ", font=f, fill=(60, 60, 60), anchor="mt")
    img.save(path, format="PNG")


def _label(path):
    W, H = 760, 540
    img = Image.new("RGB", (W, H), (255, 244, 214))
    d = ImageDraw.Draw(img)
    d.rectangle((14, 14, W - 14, H - 14), outline=(150, 40, 20), width=5)
    d.text((W / 2, 36), "น้ำพริกเผาสูตรโบราณ", font=F("Garuda-Bold.ttf", 50), fill=(140, 30, 15), anchor="mt")
    d.text((W / 2, 108), "ตราครัวยายแก้ว", font=F("Loma-Bold.ttf", 30), fill=(60, 30, 10), anchor="mt")
    y = 160
    f, fb = F("Loma.ttf", 26), F("Loma-Bold.ttf", 26)
    rows = [("น้ำหนักสุทธิ", "200 กรัม"),
            ("ส่วนผสม", "พริกแห้ง 45%, น้ำมันพืช, กระเทียม, น้ำตาลทราย, ถั่วลิสงบด, เกลือ"),
            ]
    d.text((40, y), "น้ำหนักสุทธิ 200 กรัม", font=fb, fill=(40, 20, 10)); y += 46
    d.text((40, y), "ส่วนผสม:", font=fb, fill=(40, 20, 10)); y += 38
    d.text((40, y), "พริกแห้ง 45%, น้ำมันพืช, กระเทียม, น้ำตาลทราย,", font=f, fill=(40, 20, 10)); y += 36
    d.text((40, y), "ถั่วลิสงบด, เกลือ", font=f, fill=(40, 20, 10)); y += 48
    d.text((40, y), "ผลิต: 12 ม.ค. 2569", font=fb, fill=(40, 20, 10))
    d.text((400, y), "หมดอายุ: 12 ก.ค. 2569", font=fb, fill=(40, 20, 10)); y += 44
    d.text((40, y), "LOT B2601-17", font=fb, fill=(40, 20, 10)); y += 44
    d.text((40, y), "ผู้ผลิต: วิสาหกิจชุมชนบ้านสวนสุข", font=f, fill=(40, 20, 10)); y += 48
    d.rectangle((40, y, W - 40, y + 46), outline=(150, 40, 20), width=3)
    d.text((W / 2, y + 23), "คำเตือน: มีส่วนผสมของถั่วลิสง", font=fb, fill=(150, 40, 20), anchor="mm")
    img.save(path, format="PNG")


def _table(path):
    W, H = 900, 470
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)
    f, fb = F("Waree.ttf", 22), F("Waree-Bold.ttf", 22)
    colx = [40, 300, 450, 600, 750, 880]  # ขอบคอลัมน์ (A..E) ตัวแรกคือคอลัมน์หัวแถว
    top = 40
    rowh = 52
    # แถบหัวตาราง (ตัวอักษรคอลัมน์)
    d.rectangle((0, 0, W, top), fill=(230, 232, 236))
    for i, nm in enumerate("ABCDE"):
        cx = (colx[i] + colx[i + 1]) / 2
        d.text((cx, top / 2), nm, font=f, fill=(90, 90, 90), anchor="mm")
    d.rectangle((0, 0, colx[0], H), fill=(230, 232, 236))
    nrows = 7
    for r in range(nrows):
        y0 = top + r * rowh
        d.text((colx[0] / 2, y0 + rowh / 2), str(r + 1), font=f, fill=(90, 90, 90), anchor="mm")
    data = [
        ["ยอดขายรายเดือนแยกสาขา (หน่วย: พันบาท)", "", "", "", ""],
        ["สาขา", "ม.ค.", "ก.พ.", "มี.ค.", "รวม"],
        ["ขอนแก่น", 312, 298, 341, 951],
        ["เชียงใหม่", 405, 388, 372, 1165],
        ["ภูเก็ต", 280, 334, 361, 975],
        ["หาดใหญ่", 198, 215, 207, 620],
        ["", "", "", "", ""],
    ]
    for r, row in enumerate(data):
        y0 = top + r * rowh
        for c in range(5):
            x0, x1 = colx[c], colx[c + 1]
            if r == 1:
                d.rectangle((x0, y0, x1, y0 + rowh), fill=(210, 226, 244))
            d.rectangle((x0, y0, x1, y0 + rowh), outline=(190, 190, 190), width=1)
            v = row[c]
            if v == "":
                continue
            isnum = isinstance(v, int)
            txt = ("{:,}".format(v)) if isnum else v
            if r == 0 and c == 0:
                d.text((x0 + 10, y0 + rowh / 2), txt, font=fb, fill=(20, 20, 20), anchor="lm")
            elif isnum:
                d.text((x1 - 14, y0 + rowh / 2), txt, font=f, fill=(20, 20, 20), anchor="rm")
            else:
                d.text((x0 + 10, y0 + rowh / 2), txt, font=fb if r == 1 else f, fill=(20, 20, 20), anchor="lm")
    img.save(path, format="PNG")


def _note(path, seed=8008):
    rng = random.Random(seed)
    W, H = 760, 640
    img = Image.new("RGB", (W, H), (252, 249, 236))
    d = ImageDraw.Draw(img)
    for y in range(80, H, 52):
        d.line((0, y, W, y), fill=(190, 205, 225), width=1)
    d.line((70, 0, 70, H), fill=(230, 150, 150), width=2)
    f = F("Purisa.ttf", 30)
    ink = (28, 40, 110)
    lines = [(90, 52, "ออเดอร์ลูกค้า (โทรมา)"),
             (90, 104, "คุณสมชัย  โทร 089-000-4127"),
             (110, 156, "- ปุ๋ยอินทรีย์ 5 ถุง"),
             (110, 208, "- ดินปลูก 3 ถุง"),
             (110, 260, "- กระถาง 8 นิ้ว 12 ใบ"),
             (90, 336, "ส่ง พฤ. 12 มี.ค."),
             (90, 388, "เก็บเงินปลายทาง")]
    for (x, y, t) in lines:
        # วาดทีละบรรทัดบนเลเยอร์ แล้วหมุนเล็กน้อยให้ดูเป็นลายมือ
        layer = Image.new("RGBA", (W, 60), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.text((0, 6), t, font=f, fill=ink + (255,))
        ang = rng.uniform(-1.6, 1.6)
        layer = layer.rotate(ang, resample=Image.BICUBIC, expand=False)
        img.paste(layer, (x + rng.randint(-3, 3), y - 6 + rng.randint(-3, 3)), layer)
        if t.startswith("- ดินปลูก"):
            w = int(f.getlength(t))
            d.line((x + 6, y + 18, x + w + 8, y + 12), fill=ink, width=3)
            d.line((x + 6, y + 21, x + w + 8, y + 15), fill=ink, width=2)
    img.save(path, format="PNG")


def build(out_dir):
    os.makedirs(os.path.join(out_dir, "images"), exist_ok=True)
    paths = {
        "receipt": "images/c8_receipt.png", "label": "images/c8_label.png",
        "table": "images/c8_table.png", "note": "images/c8_note.png",
    }
    _receipt(os.path.join(out_dir, paths["receipt"]))
    _label(os.path.join(out_dir, paths["label"]))
    _table(os.path.join(out_dir, paths["table"]))
    _note(os.path.join(out_dir, paths["note"]))
    items = []

    body = ("รูปที่แนบคือใบเสร็จรับเงินของร้านค้าแห่งหนึ่ง อ่านข้อมูลจากรูปแล้วกรอกตามช่องต่อไปนี้\n"
            "shop_name = ชื่อร้าน | receipt_no = เลขที่ใบเสร็จ | date = วันที่ในรูปแบบ YYYY-MM-DD ปี ค.ศ. (ในรูปเป็นปี พ.ศ. ให้ลบ 543; รูปแบบในใบเสร็จคือ วัน/เดือน/ปี) | "
            "total_amount = ยอดรวมเป็นเงิน | vat_amount = ภาษีมูลค่าเพิ่มที่แสดงในใบเสร็จ | payment_method = วิธีชำระเงิน | "
            "most_expensive_item = ชื่อรายการที่มียอดรวมต่อรายการ (คอลัมน์ รวม) สูงที่สุด | total_qty = ผลรวมของจำนวนชิ้นทุกรายการ")
    fmt = fmt_json_instruction({"shop_name": "", "receipt_no": "", "date": "2026-01-31", "total_amount": 0.00, "vat_amount": 0.00,
                                "payment_method": "", "most_expensive_item": "", "total_qty": 0})
    key = {"type": "fields", "fields": {
        "shop_name": {"kind": "str", "match": "contains", "value": "ร้านชำป้าแดงมินิมาร์ท"},
        "receipt_no": {"kind": "str", "value": "RC-2569-004371"},
        "date": {"kind": "date", "value": "2026-03-08"},
        "total_amount": {"kind": "num", "value": 508.5, "tol": 0.005},
        "vat_amount": {"kind": "num", "value": 33.27, "tol": 0.005},
        "payment_method": {"kind": "kw", "keywords": ["พร้อมเพย์", "promptpay"]},
        "most_expensive_item": {"kind": "kw", "keywords": ["ไข่ไก่"]},
        "total_qty": {"kind": "num", "value": 12, "tol": 0.001}}}
    items.append(mk("C8-1", 8, "อ่านใบเสร็จร้านชำ (ปี พ.ศ. VAT รวมในราคา)", body, fmt, "auto", key, images=[paths["receipt"]]))

    body = ("รูปที่แนบคือฉลากผลิตภัณฑ์อาหาร อ่านข้อมูลจากรูปแล้วกรอกตามช่องต่อไปนี้\n"
            "product_name = ชื่อสินค้า (ไม่รวมชื่อตรา) | net_weight_g = น้ำหนักสุทธิเป็นกรัม (ตัวเลข) | mfg_date = วันผลิต YYYY-MM-DD ปี ค.ศ. | "
            "exp_date = วันหมดอายุ YYYY-MM-DD ปี ค.ศ. (ในรูปเป็นปี พ.ศ. ให้ลบ 543) | lot = เลขล็อต (เฉพาะรหัส ไม่รวมคำว่า LOT) | "
            "first_ingredient = ส่วนผสมที่เป็นลำดับแรก | first_ingredient_percent = เปอร์เซ็นต์ของส่วนผสมลำดับแรก (ตัวเลข) | "
            "contains_peanut = true ถ้าฉลากระบุว่ามีถั่วลิสง ไม่เช่นนั้น false")
    fmt = fmt_json_instruction({"product_name": "", "net_weight_g": 0, "mfg_date": "2026-01-31", "exp_date": "2026-01-31", "lot": "",
                                "first_ingredient": "", "first_ingredient_percent": 0, "contains_peanut": False})
    key = {"type": "fields", "fields": {
        "product_name": {"kind": "str", "match": "contains", "value": "น้ำพริกเผาสูตรโบราณ"},
        "net_weight_g": {"kind": "num", "value": 200, "tol": 0.001},
        "mfg_date": {"kind": "date", "value": "2026-01-12"},
        "exp_date": {"kind": "date", "value": "2026-07-12"},
        "lot": {"kind": "str", "value": "B2601-17"},
        "first_ingredient": {"kind": "kw", "keywords": ["พริกแห้ง"]},
        "first_ingredient_percent": {"kind": "num", "value": 45, "tol": 0.001},
        "contains_peanut": {"kind": "bool", "value": True}}}
    items.append(mk("C8-2", 8, "อ่านฉลากผลิตภัณฑ์ (วันผลิต/หมดอายุ ปี พ.ศ. สารก่อภูมิแพ้)", body, fmt, "auto", key, images=[paths["label"]]))

    body = ("รูปที่แนบคือภาพหน้าจอตารางสเปรดชีตยอดขาย อ่านแล้วตอบตามช่องต่อไปนี้ (ตอบเป็นหน่วยบาท ไม่ใช่หน่วยในตาราง ถ้าตารางระบุหน่วยไว้ให้แปลงให้ถูก)\n"
            "top_branch = สาขาที่มียอดรวม 3 เดือนสูงสุด | feb_total_baht = ผลรวมยอดขายเดือน ก.พ. ของทุกสาขา เป็นบาท | "
            "phuket_mar_baht = ยอดขายเดือน มี.ค. ของสาขาภูเก็ต เป็นบาท")
    fmt = fmt_json_instruction({"top_branch": "", "feb_total_baht": 0, "phuket_mar_baht": 0})
    key = {"type": "fields", "fields": {
        "top_branch": {"kind": "str", "value": "เชียงใหม่"},
        "feb_total_baht": {"kind": "num", "value": 1235000, "tol": 0.5},
        "phuket_mar_baht": {"kind": "num", "value": 361000, "tol": 0.5}}}
    items.append(mk("C8-3", 8, "อ่านตารางสเปรดชีต (หน่วยพันบาท ต้องรวมเลขและแปลงหน่วย)", body, fmt, "auto", key, images=[paths["table"]]))

    body = ("รูปที่แนบคือโน้ตลายมือที่พนักงานจดตอนลูกค้าโทรสั่งของ (ปีนี้คือ ค.ศ. 2026) อ่านแล้วกรอกตามช่องต่อไปนี้\n"
            "customer_name = ชื่อลูกค้า (ไม่รวมคำว่า คุณ) | phone = เบอร์โทรเฉพาะตัวเลข 10 หลัก | "
            "items = รายการสินค้าที่ลูกค้า 'ยังต้องการ' (รายการที่ถูกขีดฆ่าถือว่ายกเลิก ไม่ต้องใส่) แต่ละรายการมี name และ qty (จำนวนเต็ม) | "
            "delivery_date = วันส่งของ YYYY-MM-DD | payment = วิธีชำระเงินตามที่จด")
    fmt = fmt_json_instruction({"customer_name": "", "phone": "", "items": [{"name": "", "qty": 0}], "delivery_date": "2026-01-31", "payment": ""})
    key = {"type": "fields", "fields": {
        "customer_name": {"kind": "str", "value": "สมชัย"},
        "phone": {"kind": "str", "match": "phone", "value": "0890004127"},
        "items": {"kind": "items", "value": [{"kw": ["ปุ๋ยอินทรีย์"], "qty": 5}, {"kw": ["กระถาง"], "qty": 12}]},
        "delivery_date": {"kind": "date", "value": "2026-03-12"},
        "payment": {"kind": "kw", "keywords": ["ปลายทาง", "cod", "cash on delivery"]}}}
    items.append(mk("C8-4", 8, "อ่านโน้ตลายมือสั่งของ (มีรายการขีดฆ่า)", body, fmt, "auto", key, images=[paths["note"]]))
    return items


if __name__ == "__main__":
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(HERE)
    print(len(build(out)))
