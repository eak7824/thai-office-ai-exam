#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""สร้างข้อสอบ "งานพื้นฐานทั่วไป" ทั้งชุดแบบกำหนดผลได้ (seed คงที่) — รันซ้ำแล้วไฟล์ต้องเหมือนเดิมทุกไบต์
ใช้: python3 gen_exam.py   (stdlib + Pillow เท่านั้น ไม่เรียกโมเดล/เครือข่ายใด ๆ)
ผลลัพธ์: exam.json (มีเฉลย/เกณฑ์) · exam_public.json (ไม่มีเฉลย) · data/ · images/ · MANIFEST.sha256
"""
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "content"))
import c1_c2, c3_c4, c5, c6, c7, c8, c9  # noqa: E402

# รายการคำต้องห้ามอยู่นอกชุดที่แจก (ไม่ใส่ในซอร์สนี้ เพราะซอร์สนี้แจกไปด้วย) — ไม่มีไฟล์ = ข้ามการตรวจพร้อมเตือน
FORBIDDEN_FILE = os.path.join(HERE, "..", "internal", "forbidden_words.txt")


def load_forbidden():
    if not os.path.exists(FORBIDDEN_FILE):
        print("WARNING: ไม่พบรายการคำต้องห้าม (%s) — ข้ามการตรวจคำต้องห้าม" % os.path.relpath(FORBIDDEN_FILE, HERE), file=sys.stderr)
        return None
    words = []
    with open(FORBIDDEN_FILE, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if line.strip() and not line.lstrip().startswith("#"):
                words.append(line.lower())
    return words


def main():
    items, files = [], {}
    items += c1_c2.build()
    items += c3_c4.build_c3()
    items += c3_c4.build_c4()
    it5, f5 = c5.build()
    items += it5
    files.update(f5)
    it6, f6 = c6.build()
    items += it6
    files.update(f6)
    items += c7.build()
    items += c8.build(HERE)
    items += c9.build()
    items.sort(key=lambda x: (x["category"], x["id"]))

    ids = [i["id"] for i in items]
    assert len(ids) == len(set(ids)), "id ซ้ำ"
    for it in items:
        assert it["grading"] in ("auto", "judge")
        if it["grading"] == "auto":
            assert it.get("answer_key"), it["id"]
        else:
            r = it.get("rubric") or []
            assert 3 <= len(r) <= 8 and any(x["kind"] == "must_not" for x in r), ("rubric", it["id"])
        assert ("```json" in it["prompt"]) or it["grading"] == "judge", ("ไม่มีคำสั่งรูปแบบ", it["id"])
        if it["category"] == 8:
            assert it["images"] and all(os.path.exists(os.path.join(HERE, p)) for p in it["images"])

    exam = {"title": "ข้อสอบงานพื้นฐานทั่วไป (ภาษาไทย) v1", "generated_by": "gen_exam.py", "today_in_exam": "2026-03-09",
            "items": items}
    public = {"title": exam["title"], "items": [{k: v for k, v in it.items() if k not in ("answer_key", "rubric")} for it in items]}
    blob = json.dumps(exam, ensure_ascii=False, indent=1, sort_keys=True)
    low = blob.lower()
    forbidden = load_forbidden()
    for w in forbidden or []:
        assert w not in low, "พบคำต้องห้าม: " + w
    out = {"exam.json": blob + "\n", "exam_public.json": json.dumps(public, ensure_ascii=False, indent=1, sort_keys=True) + "\n"}
    out.update(files)
    for rel, txt in out.items():
        p = os.path.join(HERE, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(txt)

    # MANIFEST: แฮชของทุกไฟล์ที่สร้าง (รวมรูป)
    gen = sorted(list(out) + [os.path.join("images", n) for n in os.listdir(os.path.join(HERE, "images")) if n.endswith(".png")])
    lines = []
    for rel in gen:
        with open(os.path.join(HERE, rel), "rb") as f:
            lines.append("%s  %s" % (hashlib.sha256(f.read()).hexdigest(), rel))
    with open(os.path.join(HERE, "MANIFEST.sha256"), "w") as f:
        f.write("\n".join(lines) + "\n")

    # สรุป
    cnt = {}
    chars = 0
    for it in items:
        cnt[it["category"]] = cnt.get(it["category"], 0) + 1
        if it["category"] != 6:
            chars += len(it["prompt"])
    print("items=%d  by_category=%s" % (len(items), dict(sorted(cnt.items()))))
    print("prompt chars excluding C6: %d  (~%d-%d tokens, ประมาณ 1 โทเคน ≈ 1.5-2.5 อักษรไทย)" % (chars, chars // 2.5, chars // 1.5))
    c6c = [len(i["prompt"]) for i in items if i["category"] == 6]
    print("C6 prompt chars: %s" % c6c)


if __name__ == "__main__":
    main()
