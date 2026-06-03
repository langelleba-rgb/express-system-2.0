#!/usr/bin/env python3
"""
快递物流管理系统  —  主入口
运行方式：python main.py
依赖：pip install mysql-connector-python
"""
import sys
import os

# 确保模块路径正确
sys.path.insert(0, os.path.dirname(__file__))

from utils.helpers import print_title, print_error, print_warn, color, clear
from modules import auth, customer, waybill, resources, payment, stats

# ── 菜单定义（按角色过滤）────────────────────────────────────
MENU_ALL = [
    ("运单管理",   "waybill",   ["管理员", "快递员", "客户"]),
    ("客户管理",   "customer",  ["管理员", "快递员"]),
    ("员工管理",   "employee",  ["管理员"]),
    ("站点管理",   "station",   ["管理员"]),
    ("路线管理",   "route",     ["管理员"]),
    ("支付管理",   "payment",   ["管理员"]),
    ("统计报表",   "stats",     ["管理员"]),
    ("用户管理",   "users",     ["管理员"]),
    ("修改密码",   "pwd",       ["管理员", "快递员", "客户"]),
    ("退出系统",   "exit",      ["管理员", "快递员", "客户"]),
]

DISPATCH = {
    "waybill":  lambda u: waybill.menu(u),
    "customer": lambda u: customer.menu(),
    "employee": lambda u: resources.employee_menu(),
    "station":  lambda u: resources.station_menu(),
    "route":    lambda u: resources.route_menu(),
    "payment":  lambda u: payment.menu(),
    "stats":    lambda u: stats.menu(),
    "users":    lambda u: auth.admin_menu(),
    "pwd":      lambda u: auth.change_password(u),
    "exit":     None,
}


def main():
    clear()
    print(color("""
  ╔══════════════════════════════════════════════╗
  ║        快 递 物 流 管 理 系 统              ║
  ║              Express Logistics               ║
  ╚══════════════════════════════════════════════╝
    """, "cyan"))

    current_user = auth.login()
    if not current_user:
        sys.exit(1)

    role = current_user["role"]

    while True:
        clear()
        print_title(f"主菜单  [{current_user['username']}  |  {role}]")

        # 按角色过滤菜单
        visible = [(label, key) for label, key, allowed in MENU_ALL if role in allowed]

        for i, (label, _) in enumerate(visible, 1):
            if label == "退出系统":
                print(f"  {color(str(i), 'red')}. {label}")
            else:
                print(f"  {color(str(i), 'cyan')}. {label}")

        try:
            raw = input("\n  请选择功能: ").strip()
            idx = int(raw) - 1
            if idx < 0 or idx >= len(visible):
                print_warn("请输入有效编号")
                continue

            label, key = visible[idx]
            if key == "exit":
                print(color("\n  再见！\n", "yellow"))
                break

            action = DISPATCH.get(key)
            if action:
                clear()
                action(current_user)
            else:
                print_error("功能未实现")

        except ValueError:
            print_warn("请输入数字")
        except KeyboardInterrupt:
            print(color("\n\n  已退出系统\n", "yellow"))
            break
        except Exception as e:
            print_error(f"系统错误：{e}")
            input("  按 Enter 继续...")


if __name__ == "__main__":
    main()
