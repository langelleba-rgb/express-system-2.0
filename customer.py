"""
客户管理模块：增删改查 + 寄件历史
"""
from db.connection import execute
from utils.helpers import (print_title, print_success, print_error,
                            print_table, prompt, confirm)

COLS = [
    ("ID",   "customer_id"),
    ("姓名", "name"),
    ("电话", "phone"),
    ("常用地址", "address"),
    ("邮箱", "email"),
    ("注册时间", "created_at"),
]


def list_customers():
    print_title("客户列表")
    kw = prompt("搜索姓名/电话（回车跳过）", default="", required=False)
    if kw:
        rows = execute(
            "SELECT * FROM customer WHERE name LIKE %s OR phone LIKE %s",
            (f"%{kw}%", f"%{kw}%"), fetchall=True
        )
    else:
        rows = execute("SELECT * FROM customer ORDER BY customer_id", fetchall=True)
    print_table(rows, COLS)


def add_customer():
    print_title("新增客户")
    name    = prompt("姓名")
    phone   = prompt("手机号")
    address = prompt("常用地址")
    email   = prompt("邮箱（可选）", default="", required=False)
    try:
        cid = execute(
            "INSERT INTO customer (name, phone, address, email) VALUES (%s,%s,%s,%s)",
            (name, phone, address, email or None), commit=True
        )
        print_success(f"客户添加成功，ID = {cid}")
    except Exception as e:
        if "Duplicate" in str(e):
            print_error("该手机号已注册")
        else:
            print_error(str(e))


def edit_customer():
    print_title("修改客户信息")
    cid = prompt("客户ID")
    row = execute("SELECT * FROM customer WHERE customer_id=%s", (cid,), fetchone=True)
    if not row:
        print_error("客户不存在")
        return
    print_table([row], COLS)
    name    = prompt("新姓名", default=row["name"])
    phone   = prompt("新手机号", default=row["phone"])
    address = prompt("新地址", default=row["address"])
    email   = prompt("新邮箱", default=row["email"] or "", required=False)
    if not confirm("确认修改"):
        return
    execute(
        "UPDATE customer SET name=%s,phone=%s,address=%s,email=%s WHERE customer_id=%s",
        (name, phone, address, email or None, cid), commit=True
    )
    print_success("修改成功")


def delete_customer():
    print_title("删除客户")
    cid = prompt("客户ID")
    row = execute("SELECT * FROM customer WHERE customer_id=%s", (cid,), fetchone=True)
    if not row:
        print_error("客户不存在")
        return
    print_table([row], COLS)
    # 检查是否有关联运单
    cnt = execute(
        "SELECT COUNT(*) as n FROM waybill WHERE sender_id=%s OR receiver_id=%s",
        (cid, cid), fetchone=True
    )["n"]
    if cnt > 0:
        print_error(f"该客户关联 {cnt} 条运单，无法删除")
        return
    if confirm("确认删除"):
        execute("DELETE FROM customer WHERE customer_id=%s", (cid,), commit=True)
        print_success("删除成功")


def customer_history():
    print_title("客户寄件历史")
    cid = prompt("客户ID")
    rows = execute(
        """
        SELECT w.waybill_no, c.name AS 收件人, r.from_city, r.to_city,
               w.status, w.fee, w.created_at
        FROM waybill w
        JOIN customer c ON w.receiver_id = c.customer_id
        JOIN route r ON w.route_id = r.route_id
        WHERE w.sender_id = %s
        ORDER BY w.created_at DESC LIMIT 20
        """,
        (cid,), fetchall=True
    )
    print_table(rows, [
        ("运单号","waybill_no"),("收件人","收件人"),
        ("出发","from_city"),("目的","to_city"),
        ("状态","status"),("运费","fee"),("下单时间","created_at"),
    ])


def menu():
    OPTIONS = ["查看客户列表", "新增客户", "修改客户信息",
               "删除客户", "客户寄件历史", "返回"]
    ACTIONS = [list_customers, add_customer, edit_customer,
               delete_customer, customer_history, None]
    while True:
        print_title("客户管理")
        for i, o in enumerate(OPTIONS, 1):
            print(f"  {i}. {o}")
        try:
            idx = int(input("  请选择: ").strip()) - 1
            if idx == len(OPTIONS) - 1:
                break
            if 0 <= idx < len(ACTIONS) - 1:
                ACTIONS[idx]()
        except (ValueError, KeyboardInterrupt):
            break
        input("\n  按 Enter 继续...")
