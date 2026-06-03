"""
支付管理模块：查看支付记录、确认收款、发起退款、收入统计
"""
from db.connection import execute
from utils.helpers import (print_title, print_success, print_error, print_warn,
                            print_table, prompt, choose, confirm)

PAY_COLS = [
    ("ID","payment_id"),("运单号","waybill_no"),("金额(元)","amount"),
    ("支付方式","pay_method"),("状态","pay_status"),("支付时间","pay_time"),
    ("流水号","transaction_no"),("备注","remark"),
]


def list_payments():
    print_title("支付记录查询")
    kw = prompt("运单号或手机号（回车查全部）", default="", required=False)
    if kw:
        rows = execute(
            """
            SELECT p.*, w.waybill_no FROM payment p
            JOIN waybill w ON p.waybill_id = w.waybill_id
            JOIN customer c1 ON w.sender_id=c1.customer_id
            WHERE w.waybill_no LIKE %s OR c1.phone=%s
            ORDER BY p.created_at DESC LIMIT 30
            """,
            (f"%{kw}%", kw), fetchall=True
        )
    else:
        rows = execute(
            """SELECT p.*, w.waybill_no FROM payment p
               JOIN waybill w ON p.waybill_id=w.waybill_id
               ORDER BY p.created_at DESC LIMIT 30""",
            fetchall=True
        )
    print_table(rows, PAY_COLS)


def confirm_payment():
    """将待支付记录标记为已支付"""
    print_title("确认收款")
    kw = prompt("运单号")
    row = execute(
        """SELECT p.*, w.waybill_no FROM payment p
           JOIN waybill w ON p.waybill_id=w.waybill_id
           WHERE w.waybill_no=%s AND p.pay_status='待支付' AND p.amount>0
           LIMIT 1""",
        (kw,), fetchone=True
    )
    if not row:
        print_warn("未找到该运单的待支付记录")
        return
    print_table([row], PAY_COLS)

    methods = ["现金", "微信", "支付宝", "月结"]
    print("  实际收款方式：")
    pay_method = methods[choose(methods, "选择")]
    tx_no = prompt("第三方流水号（现金可留空）", default="", required=False)

    if confirm("确认标记为已支付"):
        execute(
            """UPDATE payment
               SET pay_status='已支付', pay_method=%s,
                   pay_time=NOW(), transaction_no=%s
               WHERE payment_id=%s""",
            (pay_method, tx_no or None, row["payment_id"]), commit=True
        )
        print_success(f"运单 {kw} 收款已确认，金额：¥{row['amount']}")


def refund():
    """对已支付运单发起退款"""
    print_title("退款处理")
    kw = prompt("运单号")
    w = execute(
        "SELECT waybill_id, waybill_no, fee, status FROM waybill WHERE waybill_no=%s",
        (kw,), fetchone=True
    )
    if not w:
        print_error("运单不存在")
        return

    paid = execute(
        "SELECT SUM(amount) AS total FROM payment WHERE waybill_id=%s AND pay_status='已支付'",
        (w["waybill_id"],), fetchone=True
    )
    already_refunded = execute(
        "SELECT ABS(SUM(amount)) AS total FROM payment WHERE waybill_id=%s AND pay_status='已退款'",
        (w["waybill_id"],), fetchone=True
    )
    refundable = float(paid["total"] or 0) - float(already_refunded["total"] or 0)

    if refundable <= 0:
        print_warn("该运单无可退金额")
        return

    print(f"  运单：{kw}  |  状态：{w['status']}  |  可退金额：¥{refundable:.2f}")
    amount_str = prompt(f"退款金额（最多 {refundable:.2f}）", default=str(refundable))
    amount = float(amount_str)
    if amount <= 0 or amount > refundable:
        print_error("退款金额不合法")
        return
    reason = prompt("退款原因")

    if confirm(f"确认退款 ¥{amount:.2f}"):
        execute(
            """INSERT INTO payment
               (waybill_id, amount, pay_method, pay_status, pay_time, remark)
               SELECT waybill_id, %s, pay_method, '已退款', NOW(), %s
               FROM payment WHERE waybill_id=%s AND pay_status='已支付' LIMIT 1""",
            (-amount, reason, w["waybill_id"]), commit=True
        )
        print_success(f"退款 ¥{amount:.2f} 已记录，原因：{reason}")


def income_stats():
    """收入统计报表"""
    print_title("收入统计")
    print("  统计周期：")
    period = ["本月", "本年", "全部"][choose(["本月", "本年", "全部"], "选择")]

    if period == "本月":
        where = "AND MONTH(pay_time)=MONTH(CURDATE()) AND YEAR(pay_time)=YEAR(CURDATE())"
    elif period == "本年":
        where = "AND YEAR(pay_time)=YEAR(CURDATE())"
    else:
        where = ""

    rows = execute(
        f"""
        SELECT pay_method 支付方式,
               COUNT(*) 笔数,
               SUM(amount) 总金额
        FROM payment
        WHERE pay_status='已支付' AND amount>0 {where}
        GROUP BY pay_method ORDER BY 总金额 DESC
        """,
        fetchall=True
    )
    print_table(rows, [("支付方式","支付方式"),("笔数","笔数"),("总金额(元)","总金额")])

    total = execute(
        f"""SELECT SUM(amount) total FROM payment
            WHERE pay_status='已支付' AND amount>0 {where}""",
        fetchone=True
    )
    refund_total = execute(
        f"""SELECT ABS(SUM(amount)) total FROM payment
            WHERE pay_status='已退款' {where}""",
        fetchone=True
    )
    print(f"\n  {period}总收入：¥{total['total'] or 0:.2f}")
    print(f"  {period}退款：  ¥{refund_total['total'] or 0:.2f}")
    net = float(total["total"] or 0) - float(refund_total["total"] or 0)
    print(f"  净收入：      ¥{net:.2f}")


def menu():
    OPTIONS = ["支付记录查询", "确认收款", "退款处理", "收入统计", "返回"]
    ACTIONS = [list_payments, confirm_payment, refund, income_stats, None]
    while True:
        print_title("支付管理")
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
