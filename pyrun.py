# -*- coding: utf-8 -*-
"""รันโค้ด Python สั้นๆ ที่โมเดลเขียนกับเคสทดสอบที่ซ่อนไว้ (stdlib ล้วน)

ข้อควรรู้: นี่คือ "รั้วกันพลาด" ไม่ใช่ sandbox ระดับความปลอดภัยเต็มรูปแบบ
  - ตรวจ AST ก่อนรัน: ห้าม import นอกรายการอนุญาต, ห้ามเรียก open/exec/eval/compile/__import__/input, ห้ามเข้าถึงแอตทริบิวต์ที่ขึ้นต้นด้วย __
  - รันเป็นโปรเซสแยก (python -I) ในโฟลเดอร์ชั่วคราวว่าง, env ว่าง, จำกัด CPU/หน่วยความจำ/ขนาดไฟล์, หมดเวลารวม และหมดเวลาต่อเคส
  - ถ้าจะรันโค้ดจากแหล่งที่ไม่น่าไว้ใจจริงจัง ให้รันทั้งสคริปต์ในคอนเทนเนอร์/VM ที่ปิดเครือข่าย
"""
import ast
import json
import os
import resource
import subprocess
import sys
import tempfile

SAFE_IMPORTS = {"re", "datetime", "math", "decimal", "fractions", "collections", "itertools", "functools", "string",
                "json", "typing", "statistics", "calendar", "operator", "dataclasses"}
BAD_CALLS = {"open", "exec", "eval", "compile", "__import__", "input", "breakpoint", "globals", "locals", "vars", "getattr", "setattr", "delattr"}

HARNESS = r'''
import sys, json, signal, io
payload = json.loads(sys.stdin.read())
real_out = sys.stdout
sys.stdout = io.StringIO()
def eq(e, g):
    if e is None or g is None:
        return e is None and g is None
    if isinstance(e, bool) or isinstance(g, bool):
        return e is g
    if isinstance(e, (int, float)) and isinstance(g, (int, float)):
        return abs(e - g) <= 0.005
    if isinstance(e, dict):
        return isinstance(g, dict) and set(e) == set(g) and all(eq(e[k], g[k]) for k in e)
    if isinstance(e, (list, tuple)):
        return isinstance(g, (list, tuple)) and len(e) == len(g) and all(eq(a, b) for a, b in zip(e, g))
    return e == g
class TO(Exception): pass
def h(*a): raise TO()
signal.signal(signal.SIGALRM, h)
ns = {"__name__": "candidate"}
res = {"status": "ok", "results": [], "errors": []}
try:
    signal.alarm(3)
    exec(compile(payload["code"], "<candidate>", "exec"), ns)
    signal.alarm(0)
    fn = ns[payload["func"]]
except BaseException as e:
    res = {"status": "error", "results": [False] * len(payload["cases"]), "errors": ["load: %s: %s" % (type(e).__name__, str(e)[:200])]}
    fn = None
if fn is not None:
    for c in payload["cases"]:
        args = c["args"]
        if payload.get("tuple_rows"):
            args = [[tuple(r) for r in a] if isinstance(a, list) else a for a in args]
        try:
            signal.alarm(2)
            got = fn(*args)
            signal.alarm(0)
            res["results"].append(bool(eq(c["expected"], got)))
            if not res["results"][-1]:
                res["errors"].append("args=%r expected=%r got=%r" % (c["args"], c["expected"], got))
        except BaseException as e:
            signal.alarm(0)
            res["results"].append(False)
            res["errors"].append("args=%r raised %s: %s" % (c["args"], type(e).__name__, str(e)[:100]))
            res["raised"] = True
sys.stdout = real_out
print(json.dumps(res, ensure_ascii=False))
'''


def static_check(code):
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return "SyntaxError: %s" % e
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name.split(".")[0] not in SAFE_IMPORTS:
                    return "import ไม่อนุญาต: " + a.name
        elif isinstance(n, ast.ImportFrom):
            if (n.module or "").split(".")[0] not in SAFE_IMPORTS or n.level:
                return "import ไม่อนุญาต: " + str(n.module)
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in BAD_CALLS:
            return "เรียกฟังก์ชันไม่อนุญาต: " + n.func.id
        elif isinstance(n, ast.Attribute) and n.attr.startswith("__"):
            return "เข้าถึง attribute ไม่อนุญาต: " + n.attr
    return None


def _limits():
    resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))


def run_python(code, func, cases, tuple_rows=False, timeout=15):
    """คืน {"status": ok|error|rejected|timeout, "passed": n, "total": m, "results": [...], "errors": [...]}"""
    total = len(cases)
    bad = static_check(code)
    if bad:
        return {"status": "rejected", "passed": 0, "total": total, "results": [False] * total, "errors": [bad]}
    with tempfile.TemporaryDirectory() as td:
        hp = os.path.join(td, "harness.py")
        with open(hp, "w", encoding="utf-8") as f:
            f.write(HARNESS)
        payload = json.dumps({"code": code, "func": func, "cases": cases, "tuple_rows": tuple_rows}, ensure_ascii=False)
        try:
            p = subprocess.run([sys.executable, "-I", hp], input=payload, capture_output=True, text=True, timeout=timeout,
                               cwd=td, env={}, preexec_fn=_limits)
        except subprocess.TimeoutExpired:
            return {"status": "timeout", "passed": 0, "total": total, "results": [False] * total, "errors": ["timeout"]}
    try:
        r = json.loads(p.stdout.strip().splitlines()[-1])
    except Exception:
        return {"status": "error", "passed": 0, "total": total, "results": [False] * total,
                "errors": ["harness: " + (p.stderr or p.stdout)[-200:]]}
    r["passed"] = sum(1 for x in r["results"] if x)
    r["total"] = total
    return r
