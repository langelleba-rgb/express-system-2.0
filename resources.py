"""
员工管理、站点管理、路线管理
"""
from db.connection import execute
from utils.helpers import (print_title, print_success, print_error, print_warn,
                            print_table, prompt, prompt_int, prompt_float,
                            confirm, choose)

# ══════════════════════════════════════════════
# 员工管理
# ══════════════════════════════════════════════
EMP_COLS = [
    ("ID","employee_id"),("工号","emp_no"),("姓名","name"),
    ("电话","phone"),("岗位","role"),("负责区域","area"),("入职日期","hire_date"),
]
EMP_ROLES = ["快递员", "站长", "调度员", "管理员"]


def list_employees():
    print_title("员工列表")
    rows = execute("SELECT * FROM employee ORDER BY employee_id", fetchall=True)
    print_table(rows, EMP_COLS)


def add_employee():
    print_title("新增员工")
    emp_no   = prompt("工号（如 EMP005）")
    name     = prompt("姓名")
    phone    = prompt("联系电话")
    print("  岗位：")
    role     = EMP_ROLES[choose(EMP_ROLES, "选择岗位")]
    area     = prompt("负责区域（如 北京朝阳区）", default="", required=False)
    hire_date= prompt("入职日期（YYYY-MM-DD）", default="", required=False)
    try:
        eid = execute(
            "INSERT INTO employee (emp_no,name,phone,role,area,hire_date) VALUES (%s,%s,%s,%s,%s,%s)",
            (emp_no, name, phone, role, area or None, hire_date or None), commit=True
        )
        print_success(f"员工添加成功，ID = {eid}")
    except Exception as e:
        print_error(f"添加失败：{e}")


def edit_employee():
    print_title("修改员工信息")
    eid = prompt("员工ID")
    row = execute("SELECT * FROM employee WHERE employee_id=%s", (eid,), fetchone=True)
    if not row:
        print_error("员工不存在")
        return
    print_table([row], EMP_COLS)
    name  = prompt("新姓名", default=row["name"])
    phone = prompt("新电话", default=row["phone"])
    print("  新岗位：")
    role  = EMP_ROLES[choose(EMP_ROLES, "选择岗位")]
    area  = prompt("新负责区域", default=row["area"] or "", required=False)
    if confirm("确认修改"):
        execute(
            "UPDATE employee SET name=%s,phone=%s,role=%s,area=%s WHERE employee_id=%s",
            (name, phone, role, area or None, eid), commit=True
        )
        print_success("修改成功")


def employee_workload():
    """快递员工作量统计"""
    print_title("快递员工作量统计")
    rows = execute(
        """
        SELECT e.emp_no 工号, e.name 姓名, e.area 负责区域,
               COUNT(w.waybill_id) 总单数,
               SUM(w.status='已签收') 已完成,
               SUM(w.status='异常') 异常单数,
               ROUND(SUM(w.status='已签收')/NULLIF(COUNT(w.waybill_id),0)*100,1) 完成率
        FROM employee e
        LEFT JOIN waybill w ON w.employee_id = e.employee_id
        GROUP BY e.employee_id
        ORDER BY 总单数 DESC
        """,
        fetchall=True
    )
    print_table(rows, [("工号","工号"),("姓名","姓名"),("负责区域","负责区域"),
                        ("总单数","总单数"),("已完成","已完成"),
                        ("异常单数","异常单数"),("完成率%","完成率")])


def employee_menu():
    OPTIONS = ["员工列表", "新增员工", "修改员工", "工作量统计", "返回"]
    ACTIONS = [list_employees, add_employee, edit_employee, employee_workload, None]
    while True:
        print_title("员工管理")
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


# ══════════════════════════════════════════════
# 站点管理
# ══════════════════════════════════════════════
STA_COLS = [
    ("ID","station_id"),("站点名","station_name"),("城市","city"),
    ("类型","station_type"),("电话","phone"),("负责人ID","manager_id"),
]
STA_TYPES = ["揽收点", "转运中心", "派送站", "仓库"]


def list_stations():
    print_title("站点列表")
    rows = execute(
        """SELECT s.*, e.name manager_name
           FROM station s LEFT JOIN employee e ON s.manager_id=e.employee_id
           ORDER BY s.station_id""",
        fetchall=True
    )
    print_table(rows, STA_COLS + [("负责人","manager_name")])


def add_station():
    print_title("新增站点")
    name  = prompt("站点名称")
    city  = prompt("所在城市")
    addr  = prompt("详细地址", default="", required=False)
    print("  站点类型：")
    stype = STA_TYPES[choose(STA_TYPES, "选择类型")]
    phone = prompt("联系电话", default="", required=False)
    mid   = prompt("负责人员工ID（可选）", default="", required=False)
    try:
        sid = execute(
            "INSERT INTO station (station_name,city,address,station_type,phone,manager_id) VALUES (%s,%s,%s,%s,%s,%s)",
            (name, city, addr or None, stype, phone or None, mid or None), commit=True
        )
        print_success(f"站点添加成功，ID = {sid}")
    except Exception as e:
        print_error(f"添加失败：{e}")


def station_load():
    """各站点在途包裹数"""
    print_title("站点在途包裹统计")
    rows = execute(
        """
        SELECT s.station_name 站点, s.city 城市, s.station_type 类型,
               COUNT(w.waybill_id) 在途包裹数
        FROM station s
        LEFT JOIN waybill w ON w.current_station_id=s.station_id
          AND w.status IN ('待揽收','运输中','派送中')
        GROUP BY s.station_id ORDER BY 在途包裹数 DESC
        """,
        fetchall=True
    )
    print_table(rows, [("站点","站点"),("城市","城市"),("类型","类型"),("在途包裹数","在途包裹数")])


def station_menu():
    OPTIONS = ["站点列表", "新增站点", "站点在途统计", "返回"]
    ACTIONS = [list_stations, add_station, station_load, None]
    while True:
        print_title("站点管理")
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


# ══════════════════════════════════════════════
# 路线管理
# ══════════════════════════════════════════════
ROUTE_COLS = [
    ("ID","route_id"),("出发城市","from_city"),("目的城市","to_city"),
    ("距离km","distance_km"),("时效(天)","est_days"),
    ("首重费","base_fee"),("续重费","extra_fee"),
]


def list_routes():
    print_title("路线列表")
    rows = execute("SELECT * FROM route ORDER BY route_id", fetchall=True)
    print_table(rows, ROUTE_COLS)


def add_route():
    print_title("新增路线")
    from_city  = prompt("出发城市")
    to_city    = prompt("目的城市")
    distance   = prompt_int("参考距离 (km)", default=0)
    est_days   = prompt_int("预计时效 (天)", default=3, min_v=1)
    base_fee   = prompt_float("首重基础运费 (元)", default=12.0)
    extra_fee  = prompt_float("续重单价 (元/kg)", default=6.0)
    try:
        rid = execute(
            """INSERT INTO route
               (from_city,to_city,distance_km,est_days,base_fee,extra_fee)
               VALUES (%s,%s,%s,%s,%s,%s)""",
            (from_city, to_city, distance or None, est_days, base_fee, extra_fee),
            commit=True
        )
        print_success(f"路线添加成功，ID = {rid}")
    except Exception as e:
        if "Duplicate" in str(e):
            print_error("该起终点路线已存在")
        else:
            print_error(str(e))


def edit_route():
    print_title("修改路线")
    rid = prompt("路线ID")
    row = execute("SELECT * FROM route WHERE route_id=%s", (rid,), fetchone=True)
    if not row:
        print_error("路线不存在")
        return
    print_table([row], ROUTE_COLS)
    est_days  = prompt_int("新时效(天)", default=int(row["est_days"]), min_v=1)
    base_fee  = prompt_float("新首重费", default=float(row["base_fee"]))
    extra_fee = prompt_float("新续重费", default=float(row["extra_fee"]))
    if confirm("确认修改"):
        execute(
            "UPDATE route SET est_days=%s,base_fee=%s,extra_fee=%s WHERE route_id=%s",
            (est_days, base_fee, extra_fee, rid), commit=True
        )
        print_success("修改成功")


def route_menu():
    OPTIONS = ["路线列表", "新增路线", "修改路线", "返回"]
    ACTIONS = [list_routes, add_route, edit_route, None]
    while True:
        print_title("路线管理")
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
