# -*- coding: utf-8 -*-
"""ตัวประเมินสูตร Excel ชุดย่อย (stdlib ล้วน) ใช้ตรวจหมวด 9

รองรับ: ตัวเลข ข้อความ "..." TRUE/FALSE อ้างอิงเซลล์ (A1 / $A$1) ช่วง (A1:B9) ช่วงทั้งคอลัมน์ (A:A / C:C / $A:$B) ตัวดำเนินการ + - * / ^ & = <> < > <= >= % และวงเล็บ
ฟังก์ชัน (ชื่ออังกฤษ ตัวคั่นเครื่องหมายจุลภาค): SUM AVERAGE MIN MAX COUNT COUNTA COUNTIF COUNTIFS SUMIF SUMIFS IF IFERROR AND OR NOT
  ROUND ROUNDUP ROUNDDOWN ABS INT VLOOKUP LEN LEFT RIGHT MID UPPER LOWER TRIM CONCATENATE ISNUMBER ISBLANK
ฟังก์ชันอื่นถือว่าไม่รองรับ (UnsupportedFunction) — พรอมต์ของข้อสอบบอกรายการที่ใช้ได้ไว้ล่วงหน้า
เครื่องหมาย ; ที่ใช้คั่นอาร์กิวเมนต์ (ตามภาษาท้องถิ่น) ถูกแปลงเป็น , ให้อัตโนมัติ
"""
import re
from decimal import Decimal, ROUND_HALF_UP, ROUND_UP, ROUND_DOWN

SUPPORTED = {"SUM", "AVERAGE", "MIN", "MAX", "COUNT", "COUNTA", "COUNTIF", "COUNTIFS", "SUMIF", "SUMIFS", "IF", "IFERROR",
             "AND", "OR", "NOT", "ROUND", "ROUNDUP", "ROUNDDOWN", "ABS", "INT", "VLOOKUP", "LEN", "LEFT", "RIGHT", "MID",
             "UPPER", "LOWER", "TRIM", "CONCATENATE", "ISNUMBER", "ISBLANK"}


class XlError(Exception):
    pass


class UnsupportedFunction(XlError):
    pass


class Rng:
    def __init__(self, rows):
        self.rows = rows

    def flat(self):
        return [v for r in self.rows for v in r]


_TOK = re.compile(r"""
    (?P<ws>\s+)
  | (?P<str>"(?:[^"]|"")*")
  | (?P<func>[A-Za-z_][A-Za-z0-9_.]*(?=\())
  | (?P<range>\$?[A-Za-z]{1,3}\$?\d+:\$?[A-Za-z]{1,3}\$?\d+)
  | (?P<colrange>\$?[A-Za-z]{1,3}:\$?[A-Za-z]{1,3}(?![A-Za-z0-9(]))
  | (?P<cell>\$?[A-Za-z]{1,3}\$?\d+)
  | (?P<num>\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+)
  | (?P<bool>TRUE|FALSE|true|false)
  | (?P<op><=|>=|<>|[-+*/^&=<>(),%])
""", re.X)


def tokenize(s):
    pos, out = 0, []
    # แปลง ; ที่อยู่นอกข้อความเป็น ,
    buf, inq = [], False
    for ch in s:
        if ch == '"':
            inq = not inq
        buf.append("," if (ch == ";" and not inq) else ch)
    s = "".join(buf)
    while pos < len(s):
        m = _TOK.match(s, pos)
        if not m:
            raise XlError("อ่านสูตรไม่ได้ที่ตำแหน่ง %d: %r" % (pos, s[pos:pos + 12]))
        pos = m.end()
        k = m.lastgroup
        if k == "ws":
            continue
        out.append((k, m.group(k)))
    return out


class Parser:
    def __init__(self, toks):
        self.t, self.i = toks, 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else (None, None)

    def eat(self, kind=None, val=None):
        k, v = self.peek()
        if k is None or (kind and k != kind) or (val and v != val):
            raise XlError("ไวยากรณ์สูตรผิดใกล้ %r" % (v,))
        self.i += 1
        return k, v

    def parse(self):
        n = self.comparison()
        if self.i != len(self.t):
            raise XlError("มีข้อความเกินท้ายสูตร: %r" % (self.t[self.i][1],))
        return n

    def _binloop(self, sub, ops):
        n = sub()
        while True:
            k, v = self.peek()
            if k == "op" and v in ops:
                self.i += 1
                n = ("bin", v, n, sub())
            else:
                return n

    def comparison(self):
        return self._binloop(self.concat, {"=", "<>", "<", ">", "<=", ">="})

    def concat(self):
        return self._binloop(self.additive, {"&"})

    def additive(self):
        return self._binloop(self.term, {"+", "-"})

    def term(self):
        return self._binloop(self.power, {"*", "/"})

    def power(self):
        return self._binloop(self.unary, {"^"})

    def unary(self):
        k, v = self.peek()
        if k == "op" and v in ("-", "+"):
            self.i += 1
            return ("un", v, self.unary())
        return self.postfix()

    def postfix(self):
        n = self.primary()
        while self.peek() == ("op", "%"):
            self.i += 1
            n = ("pct", n)
        return n

    def primary(self):
        k, v = self.peek()
        if k == "num":
            self.i += 1
            return ("num", float(v))
        if k == "str":
            self.i += 1
            return ("str", v[1:-1].replace('""', '"'))
        if k == "bool":
            self.i += 1
            return ("bool", v.upper() == "TRUE")
        if k == "cell":
            self.i += 1
            return ("cell", v.replace("$", "").upper())
        if k == "range":
            self.i += 1
            a, b = v.replace("$", "").upper().split(":")
            return ("range", a, b)
        if k == "colrange":
            self.i += 1
            a, b = v.replace("$", "").upper().split(":")
            return ("colrange", a, b)
        if k == "func":
            self.i += 1
            self.eat("op", "(")
            args = []
            if self.peek() == ("op", ")"):
                self.i += 1
            else:
                while True:
                    args.append(self.comparison())
                    if self.peek() == ("op", ","):
                        self.i += 1
                        continue
                    self.eat("op", ")")
                    break
            return ("call", v.upper(), args)
        if (k, v) == ("op", "("):
            self.i += 1
            n = self.comparison()
            self.eat("op", ")")
            return n
        raise XlError("ไวยากรณ์สูตรผิดใกล้ %r" % (v,))


def _col2n(c):
    n = 0
    for ch in c:
        n = n * 26 + (ord(ch) - 64)
    return n


def _n2col(n):
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _split(ref):
    m = re.match(r"^([A-Z]+)(\d+)$", ref)
    return _col2n(m.group(1)), int(m.group(2))


def to_num(v):
    if v is None:
        return 0.0
    if isinstance(v, bool):
        return 1.0 if v else 0.0
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        try:
            return float(v.strip())
        except ValueError:
            raise XlError("#VALUE!")
    raise XlError("#VALUE!")


def to_str(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, float):
        return ("%d" % v) if v == int(v) else repr(v)
    return str(v)


def _cmp(a, b):
    if a is None:
        a = "" if isinstance(b, str) else 0.0
    if b is None:
        b = "" if isinstance(a, str) else 0.0
    an = isinstance(a, (int, float)) and not isinstance(a, bool)
    bn = isinstance(b, (int, float)) and not isinstance(b, bool)
    if an and bn:
        return (a > b) - (a < b)
    if isinstance(a, bool) or isinstance(b, bool):
        a, b = (1 if a is True else 0 if a is False else a), (1 if b is True else 0 if b is False else b)
        return (a > b) - (a < b)
    if an != bn:   # ข้อความถือว่ามากกว่าตัวเลข
        return 1 if bn else -1
    a, b = str(a).lower(), str(b).lower()
    return (a > b) - (a < b)


def _round(x, digits, mode):
    q = Decimal(1).scaleb(-int(digits))
    d = Decimal(repr(float(x)))
    return float(d.quantize(q, rounding=mode)) if int(digits) >= 0 else float(
        (d / Decimal(10) ** (-int(digits))).quantize(Decimal(1), rounding=mode) * Decimal(10) ** (-int(digits)))


def _crit(c):
    """แปลงเกณฑ์ของ COUNTIF/SUMIF เป็นฟังก์ชัน"""
    if isinstance(c, str):
        m = re.match(r"^(<=|>=|<>|<|>|=)(.*)$", c)
        op, val = (m.group(1), m.group(2)) if m else ("=", c)
        try:
            target = float(val)
        except ValueError:
            target = val
    else:
        op, target = "=", c

    def wild(pattern):
        return re.compile("^" + re.escape(pattern).replace(r"\*", ".*").replace(r"\?", ".") + "$", re.I)

    def f(v):
        if isinstance(target, str):
            if v is None or isinstance(v, (int, float)):
                return op == "<>" if v is not None or target != "" else op != "<>"
            hit = bool(wild(target).match(str(v))) if ("*" in target or "?" in target) else str(v).lower() == target.lower()
            return hit if op == "=" else (not hit if op == "<>" else False)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            r = _cmp(float(v), target)
            return {"=": r == 0, "<>": r != 0, "<": r < 0, ">": r > 0, "<=": r <= 0, ">=": r >= 0}[op]
        return op == "<>"
    return f


class Evaluator:
    def __init__(self, cells):
        self.cells = {k.upper(): v for k, v in cells.items()}

    def cell(self, ref):
        return self.cells.get(ref)

    def rng(self, a, b):
        c1, r1 = _split(a)
        c2, r2 = _split(b)
        return Rng([[self.cell(_n2col(c) + str(r)) for c in range(min(c1, c2), max(c1, c2) + 1)]
                    for r in range(min(r1, r2), max(r1, r2) + 1)])

    def colrng(self, a, b):
        """ช่วงทั้งคอลัมน์ (เช่น C:C) = แถว 1 ถึงแถวสุดท้ายที่มีข้อมูลในเซลล์ทดสอบ"""
        last = max((_split(k)[1] for k in self.cells), default=1)
        return self.rng(a + "1", b + str(last))

    def ev(self, n):
        t = n[0]
        if t in ("num", "str", "bool"):
            return n[1]
        if t == "colrange":
            return self.colrng(n[1], n[2])
        if t == "cell":
            return self.cell(n[1])
        if t == "range":
            return self.rng(n[1], n[2])
        if t == "un":
            v = to_num(self.scalar(n[2]))
            return -v if n[1] == "-" else v
        if t == "pct":
            return to_num(self.scalar(n[1])) / 100.0
        if t == "bin":
            op = n[1]
            a, b = self.scalar(n[2]), self.scalar(n[3])
            if op == "&":
                return to_str(a) + to_str(b)
            if op in ("=", "<>", "<", ">", "<=", ">="):
                r = _cmp(a, b)
                return {"=": r == 0, "<>": r != 0, "<": r < 0, ">": r > 0, "<=": r <= 0, ">=": r >= 0}[op]
            x, y = to_num(a), to_num(b)
            if op == "+":
                return x + y
            if op == "-":
                return x - y
            if op == "*":
                return x * y
            if op == "/":
                if y == 0:
                    raise XlError("#DIV/0!")
                return x / y
            if op == "^":
                return x ** y
        if t == "call":
            return self.call(n[1], n[2])
        raise XlError("node?")

    def scalar(self, n):
        v = self.ev(n)
        if isinstance(v, Rng):
            if len(v.rows) == 1 and len(v.rows[0]) == 1:
                return v.rows[0][0]
            raise XlError("#VALUE!")
        return v

    def nums(self, args):
        out = []
        for a in args:
            v = self.ev(a)
            if isinstance(v, Rng):
                out += [float(x) for x in v.flat() if isinstance(x, (int, float)) and not isinstance(x, bool)]
            else:
                out.append(to_num(v))
        return out

    def call(self, name, args):
        if name not in SUPPORTED:
            raise UnsupportedFunction(name)
        A = args
        if name == "IF":
            cond = self.scalar(A[0])
            c = cond if isinstance(cond, bool) else bool(to_num(cond))
            if c:
                return self.scalar(A[1]) if len(A) > 1 else True
            return self.scalar(A[2]) if len(A) > 2 else False
        if name == "IFERROR":
            try:
                v = self.scalar(A[0])
                return v
            except XlError as e:
                if isinstance(e, UnsupportedFunction):
                    raise
                return self.scalar(A[1])
        if name == "AND":
            return all(bool(to_num(x)) if not isinstance(x, bool) else x for x in [self.scalar(a) for a in A])
        if name == "OR":
            return any(bool(to_num(x)) if not isinstance(x, bool) else x for x in [self.scalar(a) for a in A])
        if name == "NOT":
            v = self.scalar(A[0])
            return not (v if isinstance(v, bool) else bool(to_num(v)))
        if name == "SUM":
            return sum(self.nums(A))
        if name == "AVERAGE":
            xs = self.nums(A)
            if not xs:
                raise XlError("#DIV/0!")
            return sum(xs) / len(xs)
        if name == "MIN":
            xs = self.nums(A)
            return min(xs) if xs else 0.0
        if name == "MAX":
            xs = self.nums(A)
            return max(xs) if xs else 0.0
        if name == "COUNT":
            return float(len(self.nums(A)))
        if name == "COUNTA":
            n = 0
            for a in A:
                v = self.ev(a)
                n += sum(1 for x in v.flat() if x not in (None, "")) if isinstance(v, Rng) else 1
            return float(n)
        if name in ("COUNTIF", "SUMIF"):
            r = self.ev(A[0])
            f = _crit(self.scalar(A[1]))
            if name == "COUNTIF":
                return float(sum(1 for v in r.flat() if f(v)))
            sr = self.ev(A[2]) if len(A) > 2 else r
            return float(sum(float(s) for v, s in zip(r.flat(), sr.flat()) if f(v) and isinstance(s, (int, float)) and not isinstance(s, bool)))
        if name == "COUNTIFS":
            pairs = [(self.ev(A[i]).flat(), _crit(self.scalar(A[i + 1]))) for i in range(0, len(A), 2)]
            n = len(pairs[0][0])
            return float(sum(1 for k in range(n) if all(f(r[k]) for r, f in pairs)))
        if name == "SUMIFS":
            sr = self.ev(A[0]).flat()
            pairs = [(self.ev(A[i]).flat(), _crit(self.scalar(A[i + 1]))) for i in range(1, len(A), 2)]
            return float(sum(float(sr[k]) for k in range(len(sr))
                             if all(f(r[k]) for r, f in pairs) and isinstance(sr[k], (int, float)) and not isinstance(sr[k], bool)))
        if name in ("ROUND", "ROUNDUP", "ROUNDDOWN"):
            mode = {"ROUND": ROUND_HALF_UP, "ROUNDUP": ROUND_UP, "ROUNDDOWN": ROUND_DOWN}[name]
            return _round(to_num(self.scalar(A[0])), to_num(self.scalar(A[1])), mode)
        if name == "ABS":
            return abs(to_num(self.scalar(A[0])))
        if name == "INT":
            import math
            return float(math.floor(to_num(self.scalar(A[0]))))
        if name == "VLOOKUP":
            key = self.scalar(A[0])
            tbl = self.ev(A[1])
            col = int(to_num(self.scalar(A[2])))
            exact = len(A) > 3 and not bool(to_num(self.scalar(A[3])) if not isinstance(self.scalar(A[3]), bool) else self.scalar(A[3]))
            if not exact:
                raise XlError("ข้อสอบนี้ให้ใช้ VLOOKUP แบบตรงตัว (อาร์กิวเมนต์ที่ 4 = FALSE)")
            for row in tbl.rows:
                if row[0] is not None and _cmp(row[0], key) == 0:
                    if col < 1 or col > len(row):
                        raise XlError("#REF!")
                    return row[col - 1]
            raise XlError("#N/A")
        if name == "LEN":
            return float(len(to_str(self.scalar(A[0]))))
        if name == "LEFT":
            return to_str(self.scalar(A[0]))[:int(to_num(self.scalar(A[1]))) if len(A) > 1 else 1]
        if name == "RIGHT":
            k = int(to_num(self.scalar(A[1]))) if len(A) > 1 else 1
            return to_str(self.scalar(A[0]))[-k:] if k else ""
        if name == "MID":
            s = to_str(self.scalar(A[0]))
            st = int(to_num(self.scalar(A[1])))
            ln = int(to_num(self.scalar(A[2])))
            return s[st - 1:st - 1 + ln]
        if name == "UPPER":
            return to_str(self.scalar(A[0])).upper()
        if name == "LOWER":
            return to_str(self.scalar(A[0])).lower()
        if name == "TRIM":
            return " ".join(to_str(self.scalar(A[0])).split())
        if name == "CONCATENATE":
            return "".join(to_str(self.scalar(a)) for a in A)
        if name == "ISNUMBER":
            v = self.scalar(A[0])
            return isinstance(v, (int, float)) and not isinstance(v, bool)
        if name == "ISBLANK":
            return self.scalar(A[0]) is None
        raise UnsupportedFunction(name)


def evaluate(formula, cells):
    f = formula.strip()
    if f.startswith("="):
        f = f[1:]
    ast = Parser(tokenize(f)).parse()
    v = Evaluator(cells).ev(ast)
    if isinstance(v, Rng):
        v = v.rows[0][0] if len(v.rows) == 1 and len(v.rows[0]) == 1 else None
    return v


def values_equal(a, b, tol=0.005):
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= tol
    if a is None or b is None:
        return a == b
    return str(a).strip() == str(b).strip()


if __name__ == "__main__":
    c = {"B2": 75500, "A1": "ค้างชำระ", "A2": "ชำระแล้ว", "C1": 10, "C2": 5}
    print(evaluate('=IF(B2>=100000,B2*8%,IF(B2>=50000,ROUND(B2*0.05,2),B2*0.03))', c))
    print(evaluate('=SUMIF(A1:A2,"ค้างชำระ",C1:C2)', c))
    print(evaluate('=IFERROR(VLOOKUP("x",A1:C2,2,FALSE),"ไม่พบ")', c))
