# 快递物流管理系统

> 大学课程设计 · Python + MySQL 命令行版本

## 项目结构

```
express-system/
├── main.py                   # 主入口（运行此文件）
├── express_db_improved.sql   # 改进版数据库（含触发器、存储过程）
├── db/
│   └── connection.py         # 数据库连接池
├── modules/
│   ├── auth.py               # 用户认证（登录/注册/权限）
│   ├── customer.py           # 客户管理
│   ├── waybill.py            # 运单管理（核心）
│   ├── resources.py          # 员工 / 站点 / 路线管理
│   ├── payment.py            # 支付管理
│   └── stats.py              # 统计报表
└── utils/
    └── helpers.py            # 工具函数（格式输出、运费计算等）
```

## 快速开始

### 1. 安装依赖

```bash
pip install mysql-connector-python
```

### 2. 初始化数据库

```bash
mysql -u root -p < express_db_improved.sql
```

### 3. 配置数据库连接

默认连接本机 root 用户，可通过环境变量修改：

```bash
export DB_HOST=localhost
export DB_USER=root
export DB_PASSWORD=你的密码
export DB_NAME=express_db
```

### 4. 运行系统

```bash
python main.py
```

默认账号（密码均为 `123456`）：

| 用户名    | 角色   |
|-----------|--------|
| admin     | 管理员 |
| emp001    | 快递员 |
| customer1 | 客户   |

---

## 功能模块

| 模块     | 管理员 | 快递员 | 客户 |
|----------|:------:|:------:|:----:|
| 运单管理 | ✅     | ✅     | ✅   |
| 客户管理 | ✅     | ✅     |      |
| 员工管理 | ✅     |        |      |
| 站点管理 | ✅     |        |      |
| 路线管理 | ✅     |        |      |
| 支付管理 | ✅     |        |      |
| 统计报表 | ✅     |        |      |
| 用户管理 | ✅     |        |      |

---

## 相较原版的改进

### 数据库层

| 改进点 | 说明 |
|--------|------|
| 密码加盐 | `user` 表新增 `password_salt`，防彩虹表攻击 |
| 退件状态 | `waybill.status` 新增 `退件`，支持完整异常流程 |
| 签收信息 | 新增 `signed_by` / `sign_type` / `signed_at` 字段 |
| 计费重量 | `package.chargeable_weight` = MAX(实重, 体积重) |
| 时效索引 | `waybill.estimated_arrival` 加索引，支持超时查询 |
| 触发器   | 轨迹写入自动同步运单签收状态 |
| 存储过程 | `sp_calc_chargeable_weight()` 计算并更新计费重量 |

### 应用层

- **运费计算**：自动计算体积重，取较大值作为计费重量
- **状态流转检查**：不允许跳跃状态，防止数据错误
- **签收记录**：签收时记录签收人和方式（本人/代签/快递柜）
- **退款流程**：支持部分退款，防止超额退款
- **角色权限**：菜单按角色动态显示，客户只能查询
- **超时报警**：报表模块展示超时未签收运单
- **连接池**：使用 `MySQLConnectionPool` 提升并发性能

---

## ER 图（简化）

```
customer ──< waybill >── customer
              │
              ├── package
              ├── route
              ├── employee
              ├── station
              │
              ├──< tracking
              └──< payment

user ──── employee
user ──── customer
station ── employee (manager)
```
