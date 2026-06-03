"""
数据库连接管理模块
使用连接池，避免频繁创建/销毁连接
"""
import mysql.connector
from mysql.connector import pooling
import os

# ── 连接配置（可通过环境变量覆盖）──
DB_CONFIG = {
    "host":     os.getenv("DB_HOST", "localhost"),
    "port":     int(os.getenv("DB_PORT", 3306)),
    "user":     os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_NAME", "express_db"),
    "charset":  "utf8mb4",
    "autocommit": False,
}

_pool = None

def get_pool():
    global _pool
    if _pool is None:
        _pool = pooling.MySQLConnectionPool(
            pool_name="express_pool",
            pool_size=5,
            **DB_CONFIG
        )
    return _pool

def get_conn():
    """获取一个数据库连接（用完后需手动 close 归还连接池）"""
    return get_pool().get_connection()

def execute(sql: str, params=None, fetchone=False, fetchall=False, commit=False):
    """
    通用执行器：
      - fetchone=True  → 返回单行 dict
      - fetchall=True  → 返回 list[dict]
      - commit=True    → 提交事务（INSERT/UPDATE/DELETE）
      - 否则返回 lastrowid（INSERT）或 rowcount（UPDATE/DELETE）
    """
    conn = get_conn()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params or ())
        if fetchone:
            result = cur.fetchone()
        elif fetchall:
            result = cur.fetchall()
        elif commit:
            conn.commit()
            result = cur.lastrowid if cur.lastrowid else cur.rowcount
        else:
            result = cur.rowcount
        return result
    except Exception:
        if commit:
            conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()
