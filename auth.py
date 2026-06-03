"""
用户认证与账号管理模块
支持：登录/注册/修改密码/用户管理（仅管理员）
密码存储：salt + SHA256(salt+password)，比原版更安全
"""
import getpass
from db.connection import execute
from utils.helpers import (print_title, print_success, print_error, print_warn,
                            print_table, prompt, confirm, choose,
                            hash_password, verify_password)

USER_COLS = [
    ("ID","user_id"),("用户名","username"),("角色","role"),
    ("关联员工","employee_id"),("关联客户","customer_id"),
    ("启用","is_active"),("最后登录","last_login"),
]


def login() -> dict | None:
    """登录，返回 user 行 dict 或 None"""
    print_title("快递物流管理系统  —  登录")
    for _ in range(3):
        username = input("  用户名: ").strip()
        password = getpass.getpass("  密  码: ")
        row = execute(
            "SELECT * FROM user WHERE username=%s AND is_active=1",
            (username,), fetchone=True
        )
        if not row:
            print_error("用户名不存在或账号已停用")
            continue

        # 兼容旧版（无盐纯SHA256）和新版（有盐）
        salt = row.get("password_salt") or ""
        if salt:
            ok = verify_password(password, salt, row["password_hash"])
        else:
            import hashlib
            ok = (hashlib.sha256(password.encode()).hexdigest() == row["password_hash"])

        if ok:
            execute("UPDATE user SET last_login=NOW() WHERE user_id=%s",
                    (row["user_id"],), commit=True)
            print_success(f"欢迎回来，{username}！角色：{row['role']}")
            return row
        else:
            print_error("密码错误")

    print_error("登录失败次数过多，请重试")
    return None


def change_password(current_user: dict):
    print_title("修改密码")
    old_pwd = getpass.getpass("  旧密码: ")
    salt = current_user.get("password_salt") or ""
    if salt:
        ok = verify_password(old_pwd, salt, current_user["password_hash"])
    else:
        import hashlib
        ok = (hashlib.sha256(old_pwd.encode()).hexdigest() == current_user["password_hash"])

    if not ok:
        print_error("旧密码错误")
        return

    new_pwd = getpass.getpass("  新密码: ")
    new_pwd2 = getpass.getpass("  确认新密码: ")
    if new_pwd != new_pwd2:
        print_error("两次输入不一致")
        return
    if len(new_pwd) < 6:
        print_error("密码长度至少 6 位")
        return

    new_salt, new_hash = hash_password(new_pwd)
    execute(
        "UPDATE user SET password_hash=%s, password_salt=%s WHERE user_id=%s",
        (new_hash, new_salt, current_user["user_id"]), commit=True
    )
    print_success("密码修改成功，下次登录请使用新密码")


# ── 管理员专用 ──────────────────────────────────────────────

def list_users():
    print_title("用户列表")
    rows = execute("SELECT * FROM user ORDER BY user_id", fetchall=True)
    print_table(rows, USER_COLS)


def add_user():
    print_title("新增用户")
    username = prompt("用户名")
    if execute("SELECT user_id FROM user WHERE username=%s", (username,), fetchone=True):
        print_error("用户名已存在")
        return
    roles = ["管理员", "快递员", "客户"]
    print("  角色：")
    role = roles[choose(roles, "选择角色")]
    password = getpass.getpass("  初始密码: ")
    if len(password) < 6:
        print_error("密码至少 6 位")
        return
    salt, hashed = hash_password(password)

    emp_id = cus_id = None
    if role == "快递员":
        emp_id = prompt("关联员工ID（可选）", default="", required=False) or None
    elif role == "客户":
        cus_id = prompt("关联客户ID（可选）", default="", required=False) or None

    uid = execute(
        """INSERT INTO user
           (username, password_hash, password_salt, role, employee_id, customer_id)
           VALUES (%s,%s,%s,%s,%s,%s)""",
        (username, hashed, salt, role, emp_id, cus_id), commit=True
    )
    print_success(f"用户 {username} 创建成功，ID = {uid}")


def toggle_user():
    """启用/停用用户"""
    print_title("启用/停用用户")
    uid = prompt("用户ID")
    row = execute("SELECT * FROM user WHERE user_id=%s", (uid,), fetchone=True)
    if not row:
        print_error("用户不存在")
        return
    new_state = 0 if row["is_active"] else 1
    action = "启用" if new_state else "停用"
    if confirm(f"确认{action}用户 {row['username']}"):
        execute("UPDATE user SET is_active=%s WHERE user_id=%s",
                (new_state, uid), commit=True)
        print_success(f"用户已{action}")


def reset_password():
    """管理员重置用户密码"""
    print_title("重置用户密码")
    uid = prompt("用户ID")
    row = execute("SELECT * FROM user WHERE user_id=%s", (uid,), fetchone=True)
    if not row:
        print_error("用户不存在")
        return
    new_pwd = getpass.getpass(f"  为 {row['username']} 设置新密码: ")
    if len(new_pwd) < 6:
        print_error("密码至少 6 位")
        return
    salt, hashed = hash_password(new_pwd)
    if confirm("确认重置"):
        execute("UPDATE user SET password_hash=%s, password_salt=%s WHERE user_id=%s",
                (hashed, salt, uid), commit=True)
        print_success("密码已重置")


def admin_menu():
    OPTIONS = ["用户列表", "新增用户", "启用/停用用户", "重置密码", "返回"]
    ACTIONS = [list_users, add_user, toggle_user, reset_password, None]
    while True:
        print_title("用户管理（管理员）")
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
