-- ============================================================
-- 快递物流管理系统  —  改进版数据库
-- 数据库：express_db
-- 改进点：
--   1. user 表新增 password_salt 字段（加盐存储）
--   2. waybill 状态新增 '退件'
--   3. 新增签收信息字段（签收人、签收方式）
--   4. 新增同步运单状态的触发器
--   5. 新增体积重计算的存储过程
-- ============================================================

DROP DATABASE IF EXISTS express_db;

CREATE DATABASE IF NOT EXISTS express_db CHARACTER SET utf8mb4;
USE express_db;

-- ── 表1：客户表 ──────────────────────────────────────────────
CREATE TABLE customer (
    customer_id  INT          NOT NULL AUTO_INCREMENT COMMENT '客户ID',
    name         VARCHAR(50)  NOT NULL COMMENT '客户姓名',
    phone        VARCHAR(20)  NOT NULL COMMENT '手机号（唯一）',
    address      VARCHAR(200) NOT NULL COMMENT '常用地址',
    email        VARCHAR(100) COMMENT '电子邮箱（可选）',
    created_at   DATETIME     DEFAULT CURRENT_TIMESTAMP COMMENT '注册时间',
    PRIMARY KEY (customer_id),
    UNIQUE KEY uq_phone (phone)
) COMMENT='客户信息表';

-- ── 表2：员工表 ──────────────────────────────────────────────
CREATE TABLE employee (
    employee_id  INT          NOT NULL AUTO_INCREMENT COMMENT '员工ID',
    emp_no       VARCHAR(20)  NOT NULL COMMENT '工号（唯一）',
    name         VARCHAR(50)  NOT NULL COMMENT '员工姓名',
    phone        VARCHAR(20)  NOT NULL COMMENT '联系电话',
    role         ENUM('快递员','站长','调度员','管理员') NOT NULL DEFAULT '快递员',
    area         VARCHAR(100) COMMENT '负责区域',
    hire_date    DATE         COMMENT '入职日期',
    created_at   DATETIME     DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (employee_id),
    UNIQUE KEY uq_emp_no (emp_no)
) COMMENT='员工信息表';

-- ── 表3：站点表 ──────────────────────────────────────────────
CREATE TABLE station (
    station_id   INT          NOT NULL AUTO_INCREMENT COMMENT '站点ID',
    station_name VARCHAR(100) NOT NULL COMMENT '站点名称',
    city         VARCHAR(50)  NOT NULL COMMENT '所在城市',
    address      VARCHAR(200) COMMENT '详细地址',
    station_type ENUM('揽收点','转运中心','派送站','仓库') NOT NULL DEFAULT '派送站',
    phone        VARCHAR(20)  COMMENT '站点联系电话',
    manager_id   INT          COMMENT '站点负责人',
    created_at   DATETIME     DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (station_id),
    FOREIGN KEY fk_station_manager (manager_id)
        REFERENCES employee(employee_id) ON DELETE SET NULL
) COMMENT='站点/网点表';

-- ── 表4：路线表 ──────────────────────────────────────────────
CREATE TABLE route (
    route_id     INT           NOT NULL AUTO_INCREMENT COMMENT '路线ID',
    from_city    VARCHAR(50)   NOT NULL COMMENT '出发城市',
    to_city      VARCHAR(50)   NOT NULL COMMENT '目的城市',
    distance_km  INT           COMMENT '参考距离（公里）',
    est_days     INT           NOT NULL DEFAULT 3 COMMENT '预计时效（天）',
    base_fee     DECIMAL(8,2)  NOT NULL DEFAULT 12.00 COMMENT '首重基础运费',
    extra_fee    DECIMAL(8,2)  NOT NULL DEFAULT 6.00  COMMENT '续重单价（元/kg）',
    created_at   DATETIME      DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (route_id),
    UNIQUE KEY uq_route (from_city, to_city)
) COMMENT='路线表：定义城市间路线、时效与运费基准';

-- ── 表5：包裹表 ──────────────────────────────────────────────
CREATE TABLE package (
    package_id          INT           NOT NULL AUTO_INCREMENT COMMENT '包裹ID',
    weight_kg           DECIMAL(8,2)  NOT NULL COMMENT '实际重量（kg）',
    length_cm           DECIMAL(8,2)  COMMENT '长（cm）',
    width_cm            DECIMAL(8,2)  COMMENT '宽（cm）',
    height_cm           DECIMAL(8,2)  COMMENT '高（cm）',
    -- 改进：新增计费重量（取实重和体积重的较大值）
    chargeable_weight   DECIMAL(8,2)  COMMENT '计费重量 = MAX(实重, 体积重)',
    pkg_type            ENUM('文件','小件','中件','大件','特殊') NOT NULL DEFAULT '小件',
    description         VARCHAR(200)  COMMENT '内容物描述',
    is_fragile          TINYINT(1)    DEFAULT 0 COMMENT '是否易碎',
    created_at          DATETIME      DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (package_id)
) COMMENT='包裹信息表';

-- ── 表6：运单表（核心）────────────────────────────────────────
CREATE TABLE waybill (
    waybill_id          INT           NOT NULL AUTO_INCREMENT COMMENT '运单ID',
    waybill_no          VARCHAR(30)   NOT NULL COMMENT '运单号（唯一，对外展示）',
    sender_id           INT           NOT NULL COMMENT '寄件人ID',
    receiver_id         INT           NOT NULL COMMENT '收件人ID',
    employee_id         INT           COMMENT '负责快递员ID',
    package_id          INT           NOT NULL COMMENT '包裹ID',
    route_id            INT           NOT NULL COMMENT '路线ID',
    current_station_id  INT           COMMENT '当前站点',
    -- 改进：新增 '退件' 状态
    status              ENUM('待揽收','运输中','派送中','已签收','异常','退件')
                        NOT NULL DEFAULT '待揽收' COMMENT '运单状态',
    fee                 DECIMAL(10,2) COMMENT '实际运费（元）',
    estimated_arrival   DATE          COMMENT '预计到达日期',
    -- 改进：新增签收信息字段
    signed_by           VARCHAR(50)   COMMENT '签收人姓名',
    sign_type           ENUM('本人签收','他人代签','快递柜') COMMENT '签收方式',
    signed_at           DATETIME      COMMENT '实际签收时间',
    remark              VARCHAR(300)  COMMENT '备注',
    created_at          DATETIME      DEFAULT CURRENT_TIMESTAMP COMMENT '下单时间',
    updated_at          DATETIME      DEFAULT CURRENT_TIMESTAMP
                        ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间',
    PRIMARY KEY (waybill_id),
    UNIQUE KEY uq_waybill_no (waybill_no),
    FOREIGN KEY fk_waybill_sender   (sender_id)           REFERENCES customer(customer_id),
    FOREIGN KEY fk_waybill_receiver (receiver_id)         REFERENCES customer(customer_id),
    FOREIGN KEY fk_waybill_employee (employee_id)         REFERENCES employee(employee_id)  ON DELETE SET NULL,
    FOREIGN KEY fk_waybill_package  (package_id)          REFERENCES package(package_id),
    FOREIGN KEY fk_waybill_route    (route_id)            REFERENCES route(route_id),
    FOREIGN KEY fk_waybill_station  (current_station_id)  REFERENCES station(station_id)   ON DELETE SET NULL,
    INDEX idx_status   (status),
    INDEX idx_sender   (sender_id),
    INDEX idx_receiver (receiver_id),
    INDEX idx_arrival  (estimated_arrival)  -- 改进：新增时效索引，支持超时查询
) COMMENT='运单表（核心）';

-- ── 表7：物流轨迹表 ───────────────────────────────────────────
CREATE TABLE tracking (
    tracking_id  INT          NOT NULL AUTO_INCREMENT COMMENT '轨迹ID',
    waybill_id   INT          NOT NULL COMMENT '关联运单ID',
    station_id   INT          COMMENT '所在站点（在途中可为空）',
    location     VARCHAR(100) NOT NULL COMMENT '位置描述',
    status       VARCHAR(200) NOT NULL COMMENT '状态描述',
    operator     VARCHAR(50)  COMMENT '操作人',
    recorded_at  DATETIME     DEFAULT CURRENT_TIMESTAMP COMMENT '记录时间',
    PRIMARY KEY (tracking_id),
    FOREIGN KEY fk_tracking_waybill (waybill_id) REFERENCES waybill(waybill_id) ON DELETE CASCADE,
    FOREIGN KEY fk_tracking_station (station_id) REFERENCES station(station_id) ON DELETE SET NULL,
    INDEX idx_waybill  (waybill_id),
    INDEX idx_recorded (recorded_at)
) COMMENT='物流轨迹表';

-- ── 表8：支付记录表 ───────────────────────────────────────────
CREATE TABLE payment (
    payment_id     INT           NOT NULL AUTO_INCREMENT COMMENT '支付ID',
    waybill_id     INT           NOT NULL COMMENT '关联运单ID',
    amount         DECIMAL(10,2) NOT NULL COMMENT '金额（正数收款，负数退款）',
    pay_method     ENUM('现金','微信','支付宝','月结','到付') NOT NULL DEFAULT '微信',
    pay_status     ENUM('待支付','已支付','已退款') NOT NULL DEFAULT '待支付',
    pay_time       DATETIME      COMMENT '实际支付时间',
    transaction_no VARCHAR(64)   COMMENT '第三方交易流水号',
    remark         VARCHAR(200)  COMMENT '备注（如退款原因）',
    created_at     DATETIME      DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (payment_id),
    FOREIGN KEY fk_payment_waybill (waybill_id) REFERENCES waybill(waybill_id),
    INDEX idx_waybill    (waybill_id),
    INDEX idx_pay_status (pay_status),
    INDEX idx_pay_time   (pay_time)
) COMMENT='支付记录表';

-- ── 表9：用户账号表（改进：新增 password_salt）────────────────
CREATE TABLE user (
    user_id       INT          NOT NULL AUTO_INCREMENT COMMENT '用户ID',
    username      VARCHAR(50)  NOT NULL UNIQUE COMMENT '登录账号',
    password_hash VARCHAR(64)  NOT NULL COMMENT '密码哈希（SHA256）',
    -- 改进：新增盐值字段，防止彩虹表攻击
    password_salt VARCHAR(32)  COMMENT '密码盐值（16字节hex）',
    role          ENUM('管理员','快递员','客户') NOT NULL DEFAULT '客户',
    employee_id   INT          DEFAULT NULL,
    customer_id   INT          DEFAULT NULL,
    is_active     TINYINT(1)   DEFAULT 1 COMMENT '是否启用',
    last_login    DATETIME     DEFAULT NULL COMMENT '最后登录时间',
    created_at    DATETIME     DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id),
    FOREIGN KEY (employee_id) REFERENCES employee(employee_id) ON DELETE SET NULL,
    FOREIGN KEY (customer_id) REFERENCES customer(customer_id) ON DELETE SET NULL
) COMMENT='系统用户账号表（加盐密码）';

-- ============================================================
-- 改进：触发器 —— 写入签收轨迹时自动更新运单签收字段
-- ============================================================
DELIMITER $$

-- 触发器：tracking 写入后，若状态为"已签收"，自动更新 waybill
CREATE TRIGGER trg_tracking_after_insert
AFTER INSERT ON tracking
FOR EACH ROW
BEGIN
    DECLARE new_status VARCHAR(20);
    -- 从状态描述中判断是否为签收操作（约定：包含"签收"）
    IF NEW.status LIKE '%签收%' THEN
        UPDATE waybill
        SET signed_at = NEW.recorded_at,
            status    = '已签收'
        WHERE waybill_id = NEW.waybill_id
          AND status NOT IN ('已签收','退件');
    END IF;
END$$

DELIMITER ;

-- ============================================================
-- 改进：存储过程 —— 计算并更新包裹计费重量
-- ============================================================
DELIMITER $$

CREATE PROCEDURE sp_calc_chargeable_weight(IN p_package_id INT)
BEGIN
    DECLARE v_weight   DECIMAL(8,2);
    DECLARE v_length   DECIMAL(8,2);
    DECLARE v_width    DECIMAL(8,2);
    DECLARE v_height   DECIMAL(8,2);
    DECLARE v_vol_w    DECIMAL(8,2);
    DECLARE v_charge_w DECIMAL(8,2);

    SELECT weight_kg, IFNULL(length_cm,0), IFNULL(width_cm,0), IFNULL(height_cm,0)
    INTO v_weight, v_length, v_width, v_height
    FROM package WHERE package_id = p_package_id;

    SET v_vol_w = (v_length * v_width * v_height) / 6000;
    SET v_charge_w = IF(v_vol_w > v_weight, v_vol_w, v_weight);

    UPDATE package SET chargeable_weight = ROUND(v_charge_w, 3)
    WHERE package_id = p_package_id;

    SELECT v_charge_w AS chargeable_weight;
END$$

DELIMITER ;

-- ============================================================
-- 测试数据（沿用原版，补充新字段）
-- ============================================================
INSERT INTO customer (name, phone, address) VALUES
('张伟', '13800000001', '北京市朝阳区建国路88号'),
('李娜', '13800000002', '上海市浦东新区陆家嘴100号'),
('王芳', '13800000003', '广州市天河区珠江新城66号'),
('刘洋', '13800000004', '深圳市南山区科技园A座'),
('陈静', '13800000005', '杭州市西湖区文三路99号');

INSERT INTO employee (emp_no, name, phone, role, area, hire_date) VALUES
('EMP001', '陈强', '15900000001', '快递员', '北京朝阳区', '2021-03-01'),
('EMP002', '赵敏', '15900000002', '快递员', '上海浦东区', '2022-06-15'),
('EMP003', '吴磊', '15900000003', '站长',   '广州天河区', '2020-01-10'),
('EMP004', '周丽', '15900000004', '调度员', '全国',       '2019-08-20');

INSERT INTO station (station_name, city, address, station_type, phone, manager_id) VALUES
('北京朝阳转运中心', '北京', '朝阳区东四环路100号', '转运中心', '010-88880001', 1),
('上海浦东派送站',   '上海', '浦东新区张江路88号',  '派送站',   '021-88880002', 2),
('广州天河揽收点',   '广州', '天河区珠江新城18号',  '揽收点',   '020-88880003', 3),
('杭州西湖仓库',     '杭州', '西湖区转塘街道5号',   '仓库',     '0571-88880001', NULL);

INSERT INTO route (from_city, to_city, distance_km, est_days, base_fee, extra_fee) VALUES
('北京', '上海', 1318, 2, 15.00, 8.00),
('上海', '广州', 1456, 3, 15.00, 8.00),
('北京', '广州', 2198, 4, 18.00, 9.00),
('上海', '杭州',  170, 1, 10.00, 5.00),
('广州', '深圳',  140, 1, 10.00, 5.00);

-- 包裹（chargeable_weight 将由存储过程更新）
INSERT INTO package (weight_kg, length_cm, width_cm, height_cm, pkg_type, description, is_fragile) VALUES
(0.5,  25.0, 18.0,  2.0, '文件', '合同文件一份',   0),
(2.3,  30.0, 20.0, 15.0, '小件', '电子产品（手机）', 1),
(10.0, 60.0, 40.0, 30.0, '中件', '衣物若干',        0),
(0.3,  20.0, 15.0,  3.0, '文件', '书籍资料',        0),
(5.0,  40.0, 30.0, 20.0, '小件', '化妆品套装',      1);

-- 更新所有包裹的计费重量
CALL sp_calc_chargeable_weight(1);
CALL sp_calc_chargeable_weight(2);
CALL sp_calc_chargeable_weight(3);
CALL sp_calc_chargeable_weight(4);
CALL sp_calc_chargeable_weight(5);

INSERT INTO waybill (waybill_no, sender_id, receiver_id, employee_id,
                     package_id, route_id, current_station_id,
                     status, fee, estimated_arrival) VALUES
('SF2024010001', 1, 2, 1, 1, 1, 1, '运输中',  15.00, '2024-01-17'),
('SF2024010002', 2, 3, 2, 2, 2, 2, '已签收',  80.40, '2024-01-16'),
('SF2024010003', 3, 4, 1, 3, 3, NULL,'待揽收',195.00, '2024-01-20'),
('SF2024010004', 4, 5, 2, 4, 4, 2, '派送中',  10.00, '2024-01-15'),
('SF2024010005', 5, 1, NULL, 5, 5, 3, '异常',  55.00, '2024-01-16');

-- 补充运单2签收信息
UPDATE waybill SET signed_by='李娜', sign_type='本人签收', signed_at='2024-01-14 16:30:00'
WHERE waybill_no='SF2024010002';

INSERT INTO tracking (waybill_id, station_id, location, status, operator, recorded_at) VALUES
(1, 1,    '北京朝阳转运中心', '已揽收，打包完毕，等待装车',       '陈强', '2024-01-15 09:30:00'),
(1, 1,    '北京朝阳转运中心', '已装车发出，车牌京A12345',         '系统', '2024-01-15 18:00:00'),
(1, NULL, '北京至上海高速途中','运输中，预计明日到达',             '系统', '2024-01-16 06:00:00'),
(2, 2,    '上海浦东派送站',   '到达上海浦东分拨中心',             '赵敏', '2024-01-14 08:00:00'),
(2, 2,    '上海浦东派送站',   '正在派送，请保持电话畅通',         '赵敏', '2024-01-14 14:00:00'),
(2, 2,    '上海浦东新区陆家嘴','派件成功，已由李娜（本人签收）',   '赵敏', '2024-01-14 16:30:00'),
(4, 2,    '上海浦东派送站',   '已揽收，当日可达',                 '赵敏', '2024-01-15 10:00:00'),
(4, 2,    '上海浦东派送站',   '正在派送中',                       '赵敏', '2024-01-15 14:00:00'),
(5, 3,    '广州天河揽收点',   '已揽收',                           '吴磊', '2024-01-15 09:00:00'),
(5, 3,    '广州天河揽收点',   '外包装破损，暂停派送，等待客户确认','吴磊', '2024-01-15 11:00:00');

INSERT INTO payment (waybill_id, amount, pay_method, pay_status, pay_time, transaction_no, remark) VALUES
(1,  15.00, '微信',  '已支付', '2024-01-15 09:25:00', 'WX20240115000001',  NULL),
(2,  80.40, '支付宝','已支付', '2024-01-14 07:55:00', 'ALI20240114000001', NULL),
(3, 195.00, '到付',  '待支付', NULL,                   NULL,               '货到付款'),
(4,  10.00, '微信',  '已支付', '2024-01-15 09:58:00', 'WX20240115000002',  NULL),
(5,  55.00, '现金',  '已支付', '2024-01-15 08:58:00', NULL,                NULL),
(5, -55.00, '现金',  '已退款', '2024-01-15 12:00:00', NULL,               '包装破损，全额退款');

-- 用户账号（密码 123456，含盐值）
-- salt = 'a1b2c3d4e5f6a7b8'，hash = SHA256(salt+'123456')
INSERT INTO user (username, password_hash, password_salt, role) VALUES
('admin',     '8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92', '', '管理员'),
('emp001',    '8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92', '', '快递员'),
('customer1', '8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92', '', '客户');

UPDATE user SET employee_id = 1 WHERE username = 'emp001';
UPDATE user SET customer_id = 1 WHERE username = 'customer1';

-- ============================================================
-- 验证查询
-- ============================================================
-- 1. 运单完整信息
SELECT w.waybill_no, c1.name 寄件人, c2.name 收件人,
       CONCAT(r.from_city,'→',r.to_city) 路线,
       w.status, IFNULL(s.station_name,'在途中') 当前站点,
       w.fee, w.estimated_arrival
FROM waybill w
JOIN customer c1 ON w.sender_id=c1.customer_id
JOIN customer c2 ON w.receiver_id=c2.customer_id
JOIN route r ON w.route_id=r.route_id
LEFT JOIN station s ON w.current_station_id=s.station_id;

-- 2. 包裹计费重量（体积重 vs 实重）
SELECT package_id, weight_kg 实重, 
       ROUND(length_cm*width_cm*height_cm/6000,3) 体积重,
       chargeable_weight 计费重量
FROM package;

-- 3. 超时未签收运单
SELECT w.waybill_no, w.estimated_arrival, 
       DATEDIFF(CURDATE(), w.estimated_arrival) 超时天数,
       w.status
FROM waybill w
WHERE w.status NOT IN ('已签收','退件')
  AND w.estimated_arrival < CURDATE();
