"""
公用工具函数
"""
import hashlib, secrets, os
from datetime import date, datetime
from decimal import Decimal

# ─────────────────────────────────────────────
# 密码工具（加盐 SHA-256，比原版更安全）
# ─────────────────────────────────────────────
SALT_LEN = 16   # 随机盐长度（hex 字符）

def hash_password(plain: str, salt: str = None) -> tuple[str, str]:
    """返回 (salt, hash)，salt 不传则自动生成"""
    if salt is None:
        salt = secrets.token_hex(SALT_LEN)
    h = hashlib.sha256((salt + plain).encode()).hexdigest()
    return salt, h

def verify_password(plain: str, salt: str, stored_hash: str) -> bool:
    _, h = hash_password(plain, salt)
    return h == stored_hash

# ─────────────────────────────────────────────
# 终端输出工具
# ─────────────────────────────────────────────
COLORS = {
    "red":    "\033[91m",
    "green":  "\033[92m",
    "yellow": "\033[93m",
    "blue":   "\033[94m",
    "cyan":   "\033[96m",
    "bold":   "\033[1m",
    "reset":  "\033[0m",
}

def color(text: str, c: str) -> str:
    return f"{COLORS.get(c, '')}{text}{COLORS['reset']}"

def print_title(title: str):
    w = 60
    print()
    print(color("═" * w, "cyan"))
    print(color(f"  {title}", "bold"))
    print(color("═" * w, "cyan"))

def print_success(msg: str):
    print(color(f"  ✓ {msg}", "green"))

def print_error(msg: str):
    print(color(f"  ✗ {msg}", "red"))

def print_warn(msg: str):
    print(color(f"  ! {msg}", "yellow"))

def print_info(msg: str):
    print(color(f"  → {msg}", "cyan"))

def clear():
    os.system("cls" if os.name == "nt" else "clear")

# ─────────────────────────────────────────────
# 表格打印
# ─────────────────────────────────────────────
def _str(v) -> str:
    if v is None:
        return "-"
    if isinstance(v, (date, datetime)):
        return str(v)
    if isinstance(v, Decimal):
        return f"{v:.2f}"
    return str(v)

def print_table(rows: list[dict], columns: list[tuple] = None):
    """
    columns: [(header, key), ...]  不传则用 dict 的 key
    """
    if not rows:
        print_warn("暂无数据")
        return
    if columns is None:
        keys = list(rows[0].keys())
        columns = [(k, k) for k in keys]

    # 计算列宽（中文占 2 格）
    def width(s: str) -> int:
        return sum(2 if ord(c) > 127 else 1 for c in s)

    def pad(s: str, w: int) -> str:
        return s + " " * (w - width(s))

    col_widths = []
    for header, key in columns:
        max_w = width(header)
        for row in rows:
            max_w = max(max_w, width(_str(row.get(key))))
        col_widths.append(max_w + 2)

    sep = "┼".join("─" * w for w in col_widths)
    header_line = "│".join(
        pad(f" {h} ", col_widths[i]) for i, (h, _) in enumerate(columns)
    )
    print(f"┌{'┬'.join('─'*w for w in col_widths)}┐")
    print(f"│{header_line}│")
    print(f"├{sep}┤")
    for row in rows:
        line = "│".join(
            pad(f" {_str(row.get(key))} ", col_widths[i])
            for i, (_, key) in enumerate(columns)
        )
        print(f"│{line}│")
    print(f"└{'┴'.join('─'*w for w in col_widths)}┘")

# ─────────────────────────────────────────────
# 输入辅助
# ─────────────────────────────────────────────
def prompt(msg: str, default=None, required=True) -> str:
    hint = f"[{default}]" if default is not None else ""
    while True:
        val = input(f"  {msg}{hint}: ").strip()
        if val == "" and default is not None:
            return str(default)
        if val == "" and required:
            print_warn("此项不能为空，请重新输入")
            continue
        return val

def prompt_int(msg: str, default=None, min_v=None, max_v=None) -> int:
    while True:
        raw = prompt(msg, default)
        try:
            v = int(raw)
            if min_v is not None and v < min_v:
                print_warn(f"请输入 ≥ {min_v} 的整数")
                continue
            if max_v is not None and v > max_v:
                print_warn(f"请输入 ≤ {max_v} 的整数")
                continue
            return v
        except ValueError:
            print_warn("请输入有效整数")

def prompt_float(msg: str, default=None) -> float:
    while True:
        raw = prompt(msg, default)
        try:
            return float(raw)
        except ValueError:
            print_warn("请输入有效数字")

def choose(options: list[str], msg: str = "请选择") -> int:
    """显示选项列表，返回选中的 index（0-based）"""
    for i, opt in enumerate(options, 1):
        print(f"  {color(str(i), 'cyan')}. {opt}")
    return prompt_int(msg, min_v=1, max_v=len(options)) - 1

def confirm(msg: str = "确认操作") -> bool:
    ans = prompt(f"{msg}？(y/n)", default="n", required=False)
    return ans.lower() in ("y", "yes")

# ─────────────────────────────────────────────
# 运费计算（抛重规则）
# ─────────────────────────────────────────────
def calc_fee(weight_kg: float, length_cm: float, width_cm: float,
             height_cm: float, base_fee: float, extra_fee: float) -> float:
    """
    计费重量 = max(实重, 体积重)
    体积重 = 长×宽×高 / 6000（单位 cm³→kg，国际通用系数）
    """
    volume_weight = (length_cm * width_cm * height_cm) / 6000 if all(
        [length_cm, width_cm, height_cm]) else 0
    charge_weight = max(weight_kg, volume_weight)
    if charge_weight <= 1:
        return round(base_fee, 2)
    return round(base_fee + (charge_weight - 1) * extra_fee, 2)

# ─────────────────────────────────────────────
# 运单号生成
# ─────────────────────────────────────────────
def gen_waybill_no() -> str:
    import random, time
    ts = int(time.time() * 1000) % 10**10
    rnd = random.randint(100, 999)
    return f"SF{ts}{rnd}"
