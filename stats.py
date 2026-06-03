"""
数据统计与报表模块
"""
from db.connection import execute
from utils.helpers import print_title, print_table, print_info, choose


def dashboard():
    """系统概览仪表板"""
    print_title("系统概览")

    # 运单状态汇总
    rows = execute(
        """SELECT status 状态, COUNT(*) 数量
           FROM waybill GROUP BY status
           ORDER BY FIELD(status,'待揽收','运输中','派送中','已签收','异常','退件')""",
        fetchall=True
    )
    print("\n  ── 运单状态分布 ──")
    print_table(rows, [("状态","状态"),("数量","数量")])

    # 本月收入
    income = execute(
        """SELECT SUM(amount) total FROM payment
           WHERE pay_status='已支付' AND amount>0
           AND MONTH(pay_time)=MONTH(CURDATE())
           AND YEAR(pay_time)=YEAR(CURDATE())""",
        fetchone=True
    )
    total_customers = execute("SELECT COUNT(*) n FROM customer", fetchone=True)
    total_employees = execute("SELECT COUNT(*) n FROM employee", fetchone=True)
    total_waybills  = execute("SELECT COUNT(*) n FROM waybill", fetchone=True)

    print(f"\n  ── 关键指标 ──")
    print(f"  客户总数：{total_customers['n']}  |  员工总数：{total_employees['n']}")
    print(f"  运单总数：{total_waybills['n']}  |  本月收入：¥{income['total'] or 0:.2f}")


def route_stats():
    """各路线运量统计"""
    print_title("路线运量统计")
    rows = execute(
        """
        SELECT CONCAT(r.from_city,'→',r.to_city) 路线,
               COUNT(w.waybill_id) 总运单,
               SUM(w.status='已签收') 已签收,
               ROUND(AVG(w.fee),2) 平均运费,
               SUM(w.fee) 总运费
        FROM route r
        LEFT JOIN waybill w ON w.route_id=r.route_id
        GROUP BY r.route_id ORDER BY 总运单 DESC
        """,
        fetchall=True
    )
    print_table(rows, [("路线","路线"),("总运单","总运单"),
                        ("已签收","已签收"),("平均运费","平均运费"),("总运费","总运费")])


def abnormal_report():
    """异常件报告"""
    print_title("异常件报告（近30天）")
    rows = execute(
        """
        SELECT w.waybill_no 运单号,
               c1.name 寄件人, c2.name 收件人,
               CONCAT(r.from_city,'→',r.to_city) 路线,
               w.fee 运费,
               t.status 最新状态描述,
               t.recorded_at 异常时间
        FROM waybill w
        JOIN customer c1 ON w.sender_id=c1.customer_id
        JOIN customer c2 ON w.receiver_id=c2.customer_id
        JOIN route r ON w.route_id=r.route_id
        LEFT JOIN tracking t ON t.waybill_id=w.waybill_id
          AND t.tracking_id=(
            SELECT MAX(tracking_id) FROM tracking t2
            WHERE t2.waybill_id=w.waybill_id
          )
        WHERE w.status IN ('异常','退件')
          AND w.created_at >= DATE_SUB(NOW(), INTERVAL 30 DAY)
        ORDER BY t.recorded_at DESC
        """,
        fetchall=True
    )
    print_table(rows, [
        ("运单号","运单号"),("寄件人","寄件人"),("收件人","收件人"),
        ("路线","路线"),("运费","运费"),
        ("最新状态","最新状态描述"),("异常时间","异常时间"),
    ])


def overdue_report():
    """超时未签收运单报告"""
    print_title("超时未签收运单（超过预计到达日期）")
    rows = execute(
        """
        SELECT w.waybill_no 运单号,
               c2.name 收件人, c2.phone 收件电话,
               CONCAT(r.from_city,'→',r.to_city) 路线,
               w.estimated_arrival 预计到达,
               DATEDIFF(CURDATE(), w.estimated_arrival) 超时天数,
               w.status 当前状态
        FROM waybill w
        JOIN customer c2 ON w.receiver_id=c2.customer_id
        JOIN route r ON w.route_id=r.route_id
        WHERE w.status NOT IN ('已签收','退件')
          AND w.estimated_arrival < CURDATE()
        ORDER BY 超时天数 DESC
        """,
        fetchall=True
    )
    if not rows:
        print_info("暂无超时未签收运单，物流畅通！")
    else:
        print_table(rows, [
            ("运单号","运单号"),("收件人","收件人"),("收件电话","收件电话"),
            ("路线","路线"),("预计到达","预计到达"),
            ("超时天数","超时天数"),("当前状态","当前状态"),
        ])


def menu():
    OPTIONS = ["系统概览", "路线运量统计", "异常件报告",
               "超时未签收报告", "返回"]
    ACTIONS = [dashboard, route_stats, abnormal_report, overdue_report, None]
    while True:
        print_title("数据统计与报表")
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
