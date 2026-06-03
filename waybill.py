"""
运单管理模块：创建运单、查询轨迹、状态流转、签收/异常处理
"""
from datetime import date, timedelta
from db.connection import execute
from utils.helpers import (print_title, print_success, print_error, print_warn,
                            print_table, prompt, prompt_float, confirm,
                            calc_fee, gen_waybill_no, choose)

# ── 状态流转规则 ──────────────────────────────────────────────
STATUS_FLOW = {
    "待揽收": ["运输中", "异常"],
    "运输中": ["派送中", "异常"],
    "派送中": ["已签收", "退件", "异常"],
    "异常":   ["运输中", "退件"],
    "已签收": [],   # 终态
    "退件":   [],   # 终态
}

STATUS_LABELS = ["待揽收", "运输中", "派送中", "已签收", "异常", "退件"]


def _pick_customer(role="寄件人") -> int | None:
    """按手机号查找或新建客户，返回 customer_id"""
    phone = prompt(f"{role}手机号")
    row = execute("SELECT customer_id, name FROM customer WHERE phone=%s",
                  (phone,), fetchone=True)
    if row:
        print(f"  → 找到客户：{row['name']} (ID={row['customer_id']})")
        return row["customer_id"]
    print_warn(f"未找到手机号 {phone} 对应的客户")
    if confirm("是否立即新建客户"):
        from modules.customer import add_customer
        add_customer()
        row = execute("SELECT customer_id FROM customer WHERE phone=%s",
                      (phone,), fetchone=True)
        return row["customer_id"] if row else None
    return None


def _pick_route() -> dict | None:
    """展示路线列表并选择"""
    routes = execute("SELECT * FROM route ORDER BY route_id", fetchall=True)
    if not routes:
        print_error("暂无路线，请先添加路线")
        return None
    print_table(routes, [
        ("ID","route_id"),("出发城市","from_city"),("目的城市","to_city"),
        ("距离km","distance_km"),("时效(天)","est_days"),
        ("首重费","base_fee"),("续重费","extra_fee"),
    ])
    rid = prompt("路线ID")
    row = execute("SELECT * FROM route WHERE route_id=%s", (rid,), fetchone=True)
    if not row:
        print_error("路线ID不存在")
    return row


def create_waybill():
    print_title("创建运单")

    sender_id = _pick_customer("寄件人")
    if not sender_id:
        return
    receiver_id = _pick_customer("收件人")
    if not receiver_id:
        return

    # 包裹信息
    print("\n  ── 包裹信息 ──")
    weight   = prompt_float("重量 (kg)")
    length   = prompt_float("长度 cm（不知输0）", default=0)
    width    = prompt_float("宽度 cm", default=0)
    height   = prompt_float("高度 cm", default=0)
    pkg_types = ["文件", "小件", "中件", "大件", "特殊"]
    print("  包裹类型：")
    pt_idx  = choose(pkg_types, "选择类型")
    pkg_type = pkg_types[pt_idx]
    desc     = prompt("内容物描述（可选）", default="", required=False)
    fragile  = confirm("是否易碎品")

    pkg_id = execute(
        """INSERT INTO package
           (weight_kg,length_cm,width_cm,height_cm,pkg_type,description,is_fragile)
           VALUES (%s,%s,%s,%s,%s,%s,%s)""",
        (weight, length or None, width or None, height or None,
         pkg_type, desc or None, int(fragile)), commit=True
    )

    # 路线选择
    print("\n  ── 路线选择 ──")
    route = _pick_route()
    if not route:
        return

    # 自动计算运费
    fee = calc_fee(weight, length, width, height,
                   float(route["base_fee"]), float(route["extra_fee"]))
    print(f"\n  → 计算运费：¥{fee}（实重 {weight}kg）")
    if length and width and height:
        vw = round(length * width * height / 6000, 3)
        print(f"     体积重：{vw}kg，计费重量取较大值")
    custom_fee = prompt(f"确认运费（修改则输入数字）", default=str(fee), required=False)
    fee = float(custom_fee) if custom_fee else fee

    # 支付方式
    pay_methods = ["现金", "微信", "支付宝", "月结", "到付"]
    print("\n  支付方式：")
    pay_idx    = choose(pay_methods, "选择支付方式")
    pay_method = pay_methods[pay_idx]

    # 生成运单
    waybill_no   = gen_waybill_no()
    est_arrival  = date.today() + timedelta(days=int(route["est_days"]))
    remark       = prompt("备注（可选）", default="", required=False)

    wid = execute(
        """INSERT INTO waybill
           (waybill_no,sender_id,receiver_id,package_id,route_id,
            status,fee,estimated_arrival,remark)
           VALUES (%s,%s,%s,%s,%s,'待揽收',%s,%s,%s)""",
        (waybill_no, sender_id, receiver_id, pkg_id,
         route["route_id"], fee, est_arrival, remark or None), commit=True
    )

    # 记录首条轨迹
    execute(
        """INSERT INTO tracking (waybill_id, location, status, operator)
           VALUES (%s, %s, '运单已创建，等待揽收', '系统')""",
        (wid, route["from_city"]), commit=True
    )

    # 记录支付
    pay_status = "已支付" if pay_method not in ("到付", "月结") else "待支付"
    execute(
        """INSERT INTO payment (waybill_id, amount, pay_method, pay_status, pay_time)
           VALUES (%s, %s, %s, %s, %s)""",
        (wid, fee, pay_method, pay_status,
         "NOW()" if pay_status == "已支付" else None), commit=True
    )

    print_success(f"运单创建成功！运单号：{waybill_no}")
    print(f"     运单ID：{wid}  |  预计到达：{est_arrival}  |  运费：¥{fee}")


def query_waybill():
    print_title("运单查询")
    kw = prompt("输入运单号或寄/收件人手机号")
    rows = execute(
        """
        SELECT w.waybill_no, c1.name AS 寄件人, c1.phone AS 寄件电话,
               c2.name AS 收件人, c2.phone AS 收件电话,
               CONCAT(r.from_city,'→',r.to_city) AS 路线,
               w.status AS 状态,
               IFNULL(s.station_name,'在途中') AS 当前站点,
               w.fee AS 运费, w.estimated_arrival AS 预计到达,
               w.created_at AS 下单时间
        FROM waybill w
        JOIN customer c1 ON w.sender_id = c1.customer_id
        JOIN customer c2 ON w.receiver_id = c2.customer_id
        JOIN route r ON w.route_id = r.route_id
        LEFT JOIN station s ON w.current_station_id = s.station_id
        WHERE w.waybill_no LIKE %s
           OR c1.phone = %s OR c2.phone = %s
        ORDER BY w.created_at DESC LIMIT 20
        """,
        (f"%{kw}%", kw, kw), fetchall=True
    )
    print_table(rows, [
        ("运单号","waybill_no"),("寄件人","寄件人"),("收件人","收件人"),
        ("路线","路线"),("状态","状态"),("当前站点","当前站点"),
        ("运费","运费"),("预计到达","预计到达"),
    ])


def track_waybill():
    print_title("物流轨迹查询")
    kw = prompt("运单号")
    w = execute("SELECT waybill_id, waybill_no, status FROM waybill WHERE waybill_no=%s",
                (kw,), fetchone=True)
    if not w:
        print_error("运单不存在")
        return
    print(f"\n  运单 {w['waybill_no']}  当前状态：【{w['status']}】\n")
    rows = execute(
        """
        SELECT t.recorded_at AS 时间,
               IFNULL(s.station_name, t.location) AS 地点,
               t.status AS 状态描述, t.operator AS 操作人
        FROM tracking t
        LEFT JOIN station s ON t.station_id = s.station_id
        WHERE t.waybill_id = %s
        ORDER BY t.recorded_at ASC
        """,
        (w["waybill_id"],), fetchall=True
    )
    print_table(rows, [("时间","时间"),("地点","地点"),
                        ("状态描述","状态描述"),("操作人","操作人")])


def update_status(operator: str = "系统"):
    """更新运单状态（带状态流转检查）"""
    print_title("更新运单状态")
    kw = prompt("运单号")
    w = execute(
        """SELECT w.*, s.station_name
           FROM waybill w
           LEFT JOIN station s ON w.current_station_id = s.station_id
           WHERE w.waybill_no = %s""",
        (kw,), fetchone=True
    )
    if not w:
        print_error("运单不存在")
        return

    cur_status = w["status"]
    next_statuses = STATUS_FLOW.get(cur_status, [])
    if not next_statuses:
        print_warn(f"运单已处于终态【{cur_status}】，无法继续流转")
        return

    print(f"\n  当前状态：【{cur_status}】")
    print("  可流转至：")
    idx = choose(next_statuses, "选择新状态")
    new_status = next_statuses[idx]

    # 获取当前站点
    stations = execute("SELECT station_id, station_name, city FROM station", fetchall=True)
    location_desc = ""
    station_id = None

    if new_status not in ("已签收", "退件"):
        print("\n  选择当前站点（可回车跳过）：")
        print_table(stations, [("ID","station_id"),("站点","station_name"),("城市","city")])
        sid = prompt("站点ID（在途则回车跳过）", default="", required=False)
        if sid:
            s = execute("SELECT * FROM station WHERE station_id=%s", (sid,), fetchone=True)
            if s:
                station_id = s["station_id"]
                location_desc = s["station_name"]
    else:
        # 签收：记录签收人
        signer = prompt("签收人姓名（本人/代签人姓名）")
        sign_type = choose(["本人签收", "他人代签", "快递柜"], "签收方式")
        sign_labels = ["本人签收", "他人代签", "快递柜"]
        location_desc = f"已由{signer}（{sign_labels[sign_type]}）签收"

    remark = prompt("状态备注（可选）", default="", required=False)
    track_status = remark if remark else f"状态更新为：{new_status}"

    if not confirm(f"确认将运单更新为【{new_status}】"):
        return

    # 更新运单状态
    execute(
        "UPDATE waybill SET status=%s, current_station_id=%s WHERE waybill_no=%s",
        (new_status, station_id, kw), commit=True
    )

    # 写入轨迹
    execute(
        """INSERT INTO tracking (waybill_id, station_id, location, status, operator)
           VALUES (%s, %s, %s, %s, %s)""",
        (w["waybill_id"], station_id,
         location_desc or (w.get("station_name") or ""),
         track_status, operator), commit=True
    )

    # 退件处理：新建反向运单备注
    if new_status == "退件":
        print_warn("退件运单已记录，请前往支付模块处理退款")

    print_success(f"运单 {kw} 状态已更新：{cur_status} → {new_status}")


def list_waybills_by_status():
    print_title("按状态筛选运单")
    print("  状态选项：")
    idx = choose(STATUS_LABELS + ["全部"], "选择状态")
    chosen = STATUS_LABELS[idx] if idx < len(STATUS_LABELS) else None

    if chosen:
        rows = execute(
            """SELECT w.waybill_no, c1.name 寄件人, c2.name 收件人,
                      CONCAT(r.from_city,'→',r.to_city) 路线,
                      w.status 状态, w.fee 运费, w.estimated_arrival 预计到达
               FROM waybill w
               JOIN customer c1 ON w.sender_id=c1.customer_id
               JOIN customer c2 ON w.receiver_id=c2.customer_id
               JOIN route r ON w.route_id=r.route_id
               WHERE w.status=%s ORDER BY w.created_at DESC LIMIT 50""",
            (chosen,), fetchall=True
        )
    else:
        rows = execute(
            """SELECT w.waybill_no, c1.name 寄件人, c2.name 收件人,
                      CONCAT(r.from_city,'→',r.to_city) 路线,
                      w.status 状态, w.fee 运费, w.estimated_arrival 预计到达
               FROM waybill w
               JOIN customer c1 ON w.sender_id=c1.customer_id
               JOIN customer c2 ON w.receiver_id=c2.customer_id
               JOIN route r ON w.route_id=r.route_id
               ORDER BY w.created_at DESC LIMIT 50""",
            fetchall=True
        )
    print_table(rows, [
        ("运单号","waybill_no"),("寄件人","寄件人"),("收件人","收件人"),
        ("路线","路线"),("状态","状态"),("运费","运费"),("预计到达","预计到达"),
    ])


def menu(current_user: dict):
    OPTIONS = ["创建运单", "运单查询", "物流轨迹查询",
               "更新运单状态", "按状态筛选运单", "返回"]
    while True:
        print_title("运单管理")
        for i, o in enumerate(OPTIONS, 1):
            print(f"  {i}. {o}")
        try:
            idx = int(input("  请选择: ").strip()) - 1
            if idx == len(OPTIONS) - 1:
                break
            actions = [
                create_waybill, query_waybill, track_waybill,
                lambda: update_status(current_user.get("username", "系统")),
                list_waybills_by_status,
            ]
            if 0 <= idx < len(actions):
                actions[idx]()
        except (ValueError, KeyboardInterrupt):
            break
        input("\n  按 Enter 继续...")
