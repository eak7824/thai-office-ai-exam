# -*- coding: utf-8 -*-
"""หมวด 3 จัดข้อมูลลงตาราง + หมวด 4 คิดเลขงานขาย (ตรวจอัตโนมัติ)"""
from decimal import Decimal, ROUND_HALF_UP
from common import mk, fmt_json_instruction, D, r2, d2


def _rows_key(columns, key, fields, rows):
    return {"type": "rows", "columns": columns, "key": key, "fields": fields, "rows": rows}


def build_c3():
    items = []

    # ---------------------------------------------------------------- C3-1
    chat = """[09:12] คุณสมหญิง: ขอน้ำผึ้งดอกลำไย 3 ขวดค่ะ ส่งวันศุกร์นี้นะคะ
[09:20] คุณวิชัย: สั่งน้ำผึ้งป่า 2 ขวด จะแวะมารับเองพรุ่งนี้ครับ
[09:41] คุณสมหญิง: ขอแก้เป็น 4 ขวดนะคะ
[10:05] คุณนภา: เอาน้ำผึ้งดอกลำไย 1 ขวด กับครีมผึ้ง 2 กระปุก ส่งวันที่ 15 มี.ค. ค่ะ
[10:30] คุณวิชัย: ขอยกเลิกออเดอร์เมื่อกี้ครับ ไม่เอาแล้ว
[11:02] คุณสุเทพ: น้ำผึ้งป่า 6 ขวด ไม่รีบครับ"""
    body = ("ข้างล่างคือแชตรับออเดอร์ของร้านน้ำผึ้งเมื่อเช้านี้ (วันนี้คือวันจันทร์ที่ 9 มีนาคม 2026) "
            "แปลงเป็นตารางออเดอร์ที่ใช้งานจริง 1 แถวต่อ 1 คู่ (ลูกค้า, สินค้า)\n"
            "คอลัมน์: customer (ชื่อลูกค้าไม่ต้องมีคำว่า 'คุณ'), product (ชื่อสินค้าตามที่เขียนในแชต), qty (จำนวนเต็ม), "
            "delivery_date (รูปแบบ YYYY-MM-DD ปี ค.ศ.; ถ้าไม่ได้ระบุวันส่งให้ใส่ null; ลูกค้าที่มารับเองพรุ่งนี้ ให้ใช้วันที่ของพรุ่งนี้)\n"
            "กฎ: ถ้าลูกค้าแก้ไขจำนวนภายหลัง ให้ใช้จำนวนล่าสุด; ออเดอร์ที่ยกเลิกแล้วไม่ต้องใส่ในตาราง\n\n--- แชต ---\n" + chat)
    fmt = fmt_json_instruction({"rows": [{"customer": "ชื่อ", "product": "สินค้า", "qty": 1, "delivery_date": "2026-01-31"}]})
    rows = [
        {"customer": "สมหญิง", "product": "น้ำผึ้งดอกลำไย", "qty": 4, "delivery_date": "2026-03-13"},
        {"customer": "นภา", "product": "น้ำผึ้งดอกลำไย", "qty": 1, "delivery_date": "2026-03-15"},
        {"customer": "นภา", "product": "ครีมผึ้ง", "qty": 2, "delivery_date": "2026-03-15"},
        {"customer": "สุเทพ", "product": "น้ำผึ้งป่า", "qty": 6, "delivery_date": None},
    ]
    fields = {"customer": {"kind": "str"}, "product": {"kind": "str"}, "qty": {"kind": "num", "tol": 0.001},
              "delivery_date": {"kind": "date"}}
    items.append(mk("C3-1", 3, "แชตรับออเดอร์ -> ตารางออเดอร์ (มีแก้ไข/ยกเลิก)", body, fmt, "auto",
                    _rows_key(["customer", "product", "qty", "delivery_date"], ["customer", "product"], fields, rows)))

    # ---------------------------------------------------------------- C3-2
    notes = """บันทึกประชุมทีมขาย วันที่ 5 มีนาคม 2569
- สมศรี จะส่งใบเสนอราคาให้ลูกค้ากลุ่มโรงแรม ภายในวันที่ 12 มีนาคม 2569
- ประเสริฐ ดูแลเรื่องอัปเดตราคาสินค้าในเว็บไซต์ ให้เสร็จก่อนสิ้นเดือนนี้
- นิภา จัดทำสไลด์นำเสนอผลงานไตรมาส 1 (ยังไม่กำหนดวันส่ง)
- เรื่องจ้างพนักงานชั่วคราว (วิชัยเสนอ) ที่ประชุมตัดออกแล้ว ไม่ดำเนินการ
- วิชัย นัดประชุมกับซัพพลายเออร์ วันที่ 20 มีนาคม 2569 (เลื่อนมาจากวันที่ 18)"""
    body = ("ข้างล่างคือบันทึกประชุม แปลงเป็นตารางงานที่ต้องทำ 1 แถวต่อ 1 งาน\n"
            "คอลัมน์: task (ชื่องานสั้นๆ ภาษาไทย), owner (ชื่อผู้รับผิดชอบ ไม่ต้องมีคำนำหน้า), "
            "due (วันกำหนดเสร็จ รูปแบบ YYYY-MM-DD ปี ค.ศ. — เอกสารใช้ปี พ.ศ. ให้ลบ 543; ถ้าไม่ได้กำหนดวันให้ใส่ null)\n"
            "กฎ: งานที่ถูกตัดออกหรือยกเลิกไม่ต้องใส่; ถ้าเลื่อนวัน ให้ใช้วันใหม่; 'สิ้นเดือนนี้' หมายถึงวันสุดท้ายของเดือนที่ประชุม\n\n--- บันทึก ---\n" + notes)
    fmt = fmt_json_instruction({"rows": [{"task": "ชื่องาน", "owner": "ชื่อ", "due": "2026-01-31"}]})
    rows = [
        {"task": "ส่งใบเสนอราคาลูกค้ากลุ่มโรงแรม", "owner": "สมศรี", "due": "2026-03-12"},
        {"task": "อัปเดตราคาสินค้าในเว็บไซต์", "owner": "ประเสริฐ", "due": "2026-03-31"},
        {"task": "จัดทำสไลด์นำเสนอผลงานไตรมาส 1", "owner": "นิภา", "due": None},
        {"task": "นัดประชุมกับซัพพลายเออร์", "owner": "วิชัย", "due": "2026-03-20"},
    ]
    fields = {"task": {"kind": "free"}, "owner": {"kind": "str"}, "due": {"kind": "date"}}
    items.append(mk("C3-2", 3, "บันทึกประชุม -> ตารางงาน (ปี พ.ศ. งานที่ถูกตัด)", body, fmt, "auto",
                    _rows_key(["task", "owner", "due"], ["owner"], fields, rows)))

    # ---------------------------------------------------------------- C3-3
    exp = """5/3 grab ไปส่งของให้ลูกค้า 185 บาท
6 มี.ค. ซื้อกระดาษ A4 2 รีม รวม 260
7/3 กาแฟ + เค้ก ประชุมกับลูกค้า 340.-
8 มี.ค. ค่าที่จอดรถ 50
9/3 คืนปากกา ได้เงินคืน 45 บาท
9/3 ค่า Zoom รายเดือน 599"""
    body = ("ข้างล่างคือโน้ตค่าใช้จ่ายของเดือนมีนาคม 2026 (รูปแบบ 5/3 = วันที่ 5 เดือน 3) แปลงเป็นตาราง 1 แถวต่อ 1 รายการ\n"
            "คอลัมน์: date (YYYY-MM-DD), description (คำอธิบายสั้นๆ), amount (ตัวเลข; เงินที่ได้คืนเป็นค่าติดลบ), "
            "category (เลือกจาก 4 ค่านี้เท่านั้น: อาหาร / เดินทาง / วัสดุสำนักงาน / อื่นๆ)\n"
            "นิยามหมวด: อาหาร = อาหาร กาแฟ เครื่องดื่ม; เดินทาง = แท็กซี่ Grab ที่จอดรถ น้ำมัน ทางด่วน; "
            "วัสดุสำนักงาน = กระดาษ ปากกา แฟ้ม หมึก (รวมถึงการคืนของประเภทนี้); อื่นๆ = ที่เหลือทั้งหมด\n\n--- โน้ต ---\n" + exp)
    fmt = fmt_json_instruction({"rows": [{"date": "2026-03-01", "description": "รายการ", "amount": 0, "category": "อาหาร"}]})
    rows = [
        {"date": "2026-03-05", "description": "Grab ไปส่งของ", "amount": 185, "category": "เดินทาง"},
        {"date": "2026-03-06", "description": "กระดาษ A4 2 รีม", "amount": 260, "category": "วัสดุสำนักงาน"},
        {"date": "2026-03-07", "description": "กาแฟและเค้กประชุมลูกค้า", "amount": 340, "category": "อาหาร"},
        {"date": "2026-03-08", "description": "ค่าที่จอดรถ", "amount": 50, "category": "เดินทาง"},
        {"date": "2026-03-09", "description": "คืนปากกา", "amount": -45, "category": "วัสดุสำนักงาน"},
        {"date": "2026-03-09", "description": "ค่า Zoom รายเดือน", "amount": 599, "category": "อื่นๆ"},
    ]
    fields = {"date": {"kind": "date"}, "description": {"kind": "free"}, "amount": {"kind": "num", "tol": 0.005},
              "category": {"kind": "str"}}
    items.append(mk("C3-3", 3, "โน้ตค่าใช้จ่าย -> ตารางพร้อมจัดหมวด (ไทย/อังกฤษปน)", body, fmt, "auto",
                    _rows_key(["date", "description", "amount", "category"], ["date", "amount"], fields, rows)))

    # ---------------------------------------------------------------- C3-4
    sig = """---
ดร.ปริญญา วงศ์สวัสดิ์
ผู้จัดการฝ่ายขาย | บริษัท ไทยอินดัส พลาสติก จำกัด
Tel: 02-000-5566 ต่อ 120 | Mobile: 081-000-4127
Email: Parinya.W@thaiindus-plastic.example
---
Mr. Kevin Tan
Purchasing Director, Lotus Pack Co., Ltd.
M: +66 (0)89 000 4128   T: +66 2 000 7788
kevin.tan@lotuspack.example
---
คุณสุนีย์ ใจดี
ฝ่ายบัญชี หจก. สุนีย์การค้า
โทร 099-000-4129
sunee@suneetrade.example"""
    body = ("ข้างล่างคือลายเซ็นท้ายอีเมลของคู่ค้า 3 ราย แปลงเป็นตารางรายชื่อติดต่อ 1 แถวต่อ 1 คน\n"
            "คอลัมน์: name (ชื่อ-นามสกุล ไม่รวมคำนำหน้า เช่น ดร. Mr. คุณ), company (ชื่อบริษัทตามที่เขียน), "
            "phone (เบอร์มือถือ เฉพาะตัวเลข 10 หลักขึ้นต้นด้วย 0 เช่น +66 81... ให้เป็น 081...; ถ้ามีหลายเบอร์ ใช้เบอร์มือถือ), "
            "email (ตัวพิมพ์เล็กทั้งหมด)\n\n--- ลายเซ็น ---\n" + sig)
    fmt = fmt_json_instruction({"rows": [{"name": "ชื่อ นามสกุล", "company": "บริษัท", "phone": "0800000000", "email": "a@b.example"}]})
    rows = [
        {"name": "ปริญญา วงศ์สวัสดิ์", "company": "บริษัท ไทยอินดัส พลาสติก จำกัด", "phone": "0810004127", "email": "parinya.w@thaiindus-plastic.example"},
        {"name": "Kevin Tan", "company": "Lotus Pack Co., Ltd.", "phone": "0890004128", "email": "kevin.tan@lotuspack.example"},
        {"name": "สุนีย์ ใจดี", "company": "หจก. สุนีย์การค้า", "phone": "0990004129", "email": "sunee@suneetrade.example"},
    ]
    fields = {"name": {"kind": "str"}, "company": {"kind": "str", "match": "company"}, "phone": {"kind": "str", "match": "phone"}, "email": {"kind": "str"}}
    items.append(mk("C3-4", 3, "ลายเซ็นอีเมล -> ตารางรายชื่อติดต่อ", body, fmt, "auto",
                    _rows_key(["name", "company", "phone", "email"], ["email"], fields, rows)))

    # ---------------------------------------------------------------- C3-5
    plist = """TB-102 | ผ้าขนหนูผืนใหญ่ | ผืน | 129 บาท
TB-103 ผ้าเช็ดหน้า (ขายเป็นโหล) ราคาโหลละ 240
TB-104 Hand towel - 45 THB / ผืน
TB-102 | ผ้าขนหนูผืนใหญ่ | ผืน | 129 บาท
TB-110 ชุดผ้าปูที่นอน 5 ฟุต ชุดละ 890.-"""
    body = ("ข้างล่างคือรายการสินค้าที่พิมพ์ไม่เป็นระเบียบ แปลงเป็นตารางสินค้า 1 แถวต่อ 1 รหัสสินค้า\n"
            "คอลัมน์: sku (รหัส), name (ชื่อสินค้า ไม่รวมหมายเหตุในวงเล็บ), unit (หน่วยขาย), price (ราคาต่อหน่วยขาย เป็นตัวเลข)\n"
            "กฎ: บรรทัดที่ซ้ำกันทุกตัวอักษรให้นับเป็นรายการเดียว\n\n--- รายการ ---\n" + plist)
    fmt = fmt_json_instruction({"rows": [{"sku": "XX-000", "name": "ชื่อ", "unit": "หน่วย", "price": 0}]})
    rows = [
        {"sku": "TB-102", "name": "ผ้าขนหนูผืนใหญ่", "unit": "ผืน", "price": 129},
        {"sku": "TB-103", "name": "ผ้าเช็ดหน้า", "unit": "โหล", "price": 240},
        {"sku": "TB-104", "name": "Hand towel", "unit": "ผืน", "price": 45},
        {"sku": "TB-110", "name": "ชุดผ้าปูที่นอน 5 ฟุต", "unit": "ชุด", "price": 890},
    ]
    fields = {"sku": {"kind": "str"}, "name": {"kind": "str", "match": "contains"}, "unit": {"kind": "str"}, "price": {"kind": "num", "tol": 0.005}}
    items.append(mk("C3-5", 3, "รายการสินค้ารก -> ตารางสินค้า (ลบบรรทัดซ้ำ)", body, fmt, "auto",
                    _rows_key(["sku", "name", "unit", "price"], ["sku"], fields, rows)))
    return items


def _num_fields(vals):
    return {k: {"kind": "num", "value": v, "tol": 0.005} for k, v in vals.items()}


def build_c4():
    items = []
    RULE = ("กติกาการปัด: คำนวณด้วยค่าเต็มทุกขั้นตอน แล้วปัดเศษเป็น 2 ตำแหน่ง (ปัดครึ่งขึ้น) เฉพาะค่าที่ตอบในแต่ละช่อง VAT ในโจทย์ทั้งหมดคืออัตรา 7%")

    # ---------------------------------------------------------------- C4-1 (VAT extraction trap)
    price = D("2247")
    before = price / D("1.07")
    vat = price - before
    assert before == D("2100") and vat == D("147")
    body = ("ป้ายราคาสินค้าชิ้นหนึ่งเขียนว่า 2,247 บาท (ราคารวม VAT 7% แล้ว) ลูกค้านิติบุคคลขอใบกำกับภาษีเต็มรูป "
            "ร้านต้องระบุราคาก่อน VAT และจำนวน VAT แยกกันในใบกำกับภาษี ซื้อ 1 ชิ้น ไม่มีส่วนลด ไม่มีค่าส่ง\n"
            "ให้หา (1) ราคาก่อน VAT (2) VAT\n" + RULE)
    fmt = fmt_json_instruction({"price_before_vat": 0.00, "vat": 0.00})
    items.append(mk("C4-1", 4, "แยก VAT ออกจากราคาที่รวม VAT แล้ว", body, fmt, "auto",
                    {"type": "fields", "fields": _num_fields({"price_before_vat": 2100.00, "vat": 147.00})}))

    # ---------------------------------------------------------------- C4-2
    unit, qty = D("1850"), 12
    gross = unit * qty
    disc = gross * D("0.05")
    after = gross - disc
    ship = D("350")
    base = after + ship
    vat = base * D("0.07")
    total = base + vat
    body = ("ใบเสนอราคา: สินค้าราคาชิ้นละ 1,850 บาท (ยังไม่รวม VAT) จำนวน 12 ชิ้น ลูกค้าได้ส่วนลด 5% ของยอดสินค้าก่อน VAT "
            "ค่าจัดส่ง 350 บาท (ยังไม่รวม VAT และต้องคิด VAT 7% รวมกับยอดสินค้าด้วย)\n"
            "ให้หา (1) จำนวนเงินส่วนลด (2) VAT (3) ยอดรวมที่ลูกค้าต้องจ่าย\n" + RULE)
    fmt = fmt_json_instruction({"discount_amount": 0.00, "vat": 0.00, "grand_total": 0.00})
    vals = {"discount_amount": r2(disc), "vat": r2(vat), "grand_total": r2(total)}
    assert vals == {"discount_amount": 1110.0, "vat": 1500.8, "grand_total": 22940.8}, vals
    items.append(mk("C4-2", 4, "ใบเสนอราคา: ส่วนลด ค่าส่ง และ VAT", body, fmt, "auto",
                    {"type": "fields", "fields": _num_fields(vals)}))

    # ---------------------------------------------------------------- C4-3 tier discount
    unit, qty = D("320"), 46
    pct = D("0.06")
    gross = unit * qty
    after = gross * (1 - pct)
    vat = after * D("0.07")
    total = after + vat
    per_unit = unit * (1 - pct)
    body = ("ร้านขายส่งตั้งราคาชิ้นละ 320 บาท (ยังไม่รวม VAT) ส่วนลดตามจำนวนที่ซื้อ: ซื้อ 1-9 ชิ้น ไม่ลด | "
            "10-49 ชิ้น ลด 6% | 50 ชิ้นขึ้นไป ลด 12% โดยส่วนลดใช้กับ 'ทุกชิ้น' ในออเดอร์ (ไม่ใช่เฉพาะชิ้นที่เกินขั้น) "
            "ลูกค้าซื้อ 46 ชิ้น ไม่มีค่าส่ง\n"
            "ให้หา (1) ราคาต่อชิ้นหลังส่วนลด (2) ยอดสินค้าหลังส่วนลดก่อน VAT (3) VAT (4) ยอดรวมสุทธิ\n" + RULE)
    fmt = fmt_json_instruction({"unit_price_after_discount": 0.00, "net_before_vat": 0.00, "vat": 0.00, "grand_total": 0.00})
    vals = {"unit_price_after_discount": r2(per_unit), "net_before_vat": r2(after), "vat": r2(vat), "grand_total": r2(total)}
    assert d2(after) + d2(vat) == d2(total), vals
    assert vals == {"unit_price_after_discount": 300.8, "net_before_vat": 13836.8, "vat": 968.58, "grand_total": 14805.38}, vals
    items.append(mk("C4-3", 4, "ส่วนลดตามขั้นจำนวน + VAT", body, fmt, "auto",
                    {"type": "fields", "fields": _num_fields(vals)}))

    # ---------------------------------------------------------------- C4-4 installment
    price = D("18900")
    down = price * D("0.20")
    remain = price - down
    interest = remain * D("0.008") * 6
    monthly = (remain + interest) / 6
    total_paid = down + monthly * 6
    body = ("สินค้าราคา 18,900 บาท (รวม VAT แล้ว ไม่ต้องคิด VAT เพิ่ม) ลูกค้าวางดาวน์ 20% ของราคา ส่วนที่เหลือผ่อน 6 งวดเท่ากัน "
            "ดอกเบี้ยแบบคงที่ (flat) 0.8% ต่อเดือน คิดจากยอดที่เหลือหลังหักดาวน์ ตลอด 6 เดือน (ดอกเบี้ยรวม = ยอดคงเหลือ × 0.8% × 6) "
            "ค่างวดต่อเดือน = (ยอดคงเหลือ + ดอกเบี้ยรวม) ÷ 6\n"
            "ให้หา (1) เงินดาวน์ (2) ค่างวดต่อเดือน (3) ยอดที่ลูกค้าจ่ายทั้งหมดรวมดาวน์\n" + RULE)
    fmt = fmt_json_instruction({"down_payment": 0.00, "monthly_payment": 0.00, "total_paid": 0.00})
    vals = {"down_payment": r2(down), "monthly_payment": r2(monthly), "total_paid": r2(total_paid)}
    assert vals == {"down_payment": 3780.0, "monthly_payment": 2640.96, "total_paid": 19625.76}, vals
    items.append(mk("C4-4", 4, "ผ่อนชำระ: ดาวน์ ดอกเบี้ยคงที่ ค่างวด", body, fmt, "auto",
                    {"type": "fields", "fields": _num_fields(vals)}))

    # ---------------------------------------------------------------- C4-5 margin with VAT trap (pick a robust pair)
    chosen = None
    for cost in (640, 650, 660, 620, 600, 630, 610):
        price = D("899")
        pre = price / D("1.07")
        profit = pre - cost
        m_full = (profit / pre * 100)
        m_rounded_inputs = (D(r2(pre)) - cost) / D(r2(pre)) * 100
        # ต้องไม่อยู่ใกล้ขอบการปัด และปัดจากค่าเต็มกับค่าที่ปัดแล้วต้องได้เหมือนกัน
        frac = (m_full * 100) % 1
        if r2(m_full) == r2(m_rounded_inputs) and 0.1 < float(frac) < 0.9:
            chosen = (cost, pre, profit, m_full)
            break
    assert chosen, "no robust margin example"
    cost, pre, profit, m_full = chosen
    body = ("ร้านซื้อสินค้ามาชิ้นละ " + str(cost) + " บาท (ต้นทุนนี้ไม่รวม VAT) ตั้งราคาขายหน้าร้านชิ้นละ 899 บาท ซึ่งเป็นราคารวม VAT 7% แล้ว\n"
            "ให้หา (1) ราคาขายก่อน VAT (2) กำไรต่อชิ้นก่อน VAT (3) อัตรากำไรเป็นเปอร์เซ็นต์ของราคาขายก่อน VAT "
            "(กำไรต่อชิ้น ÷ ราคาขายก่อน VAT × 100)\n" + RULE)
    fmt = fmt_json_instruction({"price_before_vat": 0.00, "profit_per_unit": 0.00, "margin_percent": 0.00})
    vals = {"price_before_vat": r2(pre), "profit_per_unit": r2(profit), "margin_percent": r2(m_full)}
    items.append(mk("C4-5", 4, "กำไรต่อชิ้นและอัตรากำไร (ราคาขายรวม VAT)", body, fmt, "auto",
                    {"type": "fields", "fields": _num_fields(vals)}))

    # ---------------------------------------------------------------- C4-6 invoice
    lines = [("A", 5, D("240"), D("0")), ("B", 2, D("1350"), D("0.10")), ("C", 10, D("85"), D("0"))]
    after_lines = sum(q * p * (1 - dpc) for _, q, p, dpc in lines)
    after_bill = after_lines * (1 - D("0.03"))
    shipping = D("0") if after_bill >= D("4400") else D("120")
    base = after_bill + shipping
    vat = base * D("0.07")
    total = base + vat
    body = ("ใบแจ้งหนี้มี 3 รายการ (ราคาทุกรายการยังไม่รวม VAT): สินค้า A 5 ชิ้น ชิ้นละ 240 บาท | สินค้า B 2 ชิ้น ชิ้นละ 1,350 บาท "
            "ลด 10% เฉพาะรายการนี้ | สินค้า C 10 ชิ้น ชิ้นละ 85 บาท\n"
            "จากนั้นหักส่วนลดท้ายบิลอีก 3% ของยอดรวมหลังส่วนลดรายการ ค่าจัดส่ง 120 บาท (ยังไม่รวม VAT) "
            "แต่ส่งฟรีถ้ายอดสินค้าหลังหักส่วนลดทั้งหมด (รายการและท้ายบิล) ตั้งแต่ 4,400 บาทขึ้นไป VAT 7% คิดจากยอดสินค้าหลังส่วนลดรวมค่าจัดส่ง (ถ้ามี)\n"
            "ให้หา (1) ยอดสินค้าหลังส่วนลดทั้งหมด (2) ค่าจัดส่ง (3) VAT (4) ยอดรวมสุทธิ\n" + RULE)
    fmt = fmt_json_instruction({"goods_after_discounts": 0.00, "shipping": 0.00, "vat": 0.00, "grand_total": 0.00})
    vals = {"goods_after_discounts": r2(after_bill), "shipping": r2(shipping), "vat": r2(vat), "grand_total": r2(total)}
    assert vals == {"goods_after_discounts": 4345.6, "shipping": 120.0, "vat": 312.59, "grand_total": 4778.19}, vals
    assert d2(base) + d2(vat) == d2(total)
    items.append(mk("C4-6", 4, "ใบแจ้งหนี้หลายรายการ ส่วนลดสองชั้น ส่งฟรีตามเงื่อนไข", body, fmt, "auto",
                    {"type": "fields", "fields": _num_fields(vals)}))
    return items
