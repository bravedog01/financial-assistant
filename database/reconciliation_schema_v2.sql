-- 学校财务对账系统 - 数据库表结构
-- 设计理念：以银行流水为基准，多种缴费来源入库待对账，统一对账

-- ============================================
-- 1. 银行流水表（对账基准）
-- ============================================
CREATE TABLE IF NOT EXISTS bank_statements (
    id SERIAL PRIMARY KEY,
    
    -- 银行信息
    bank_name VARCHAR(50) NOT NULL DEFAULT '江苏银行',  -- 银行名称
    account_no VARCHAR(50),  -- 学校银行账号
    
    -- 交易信息
    transaction_id VARCHAR(100) UNIQUE,  -- 银行流水号
    transaction_date TIMESTAMP NOT NULL,  -- 交易时间
    amount DECIMAL(12, 2) NOT NULL,  -- 交易金额
    
    -- 对方信息
    counterparty_name VARCHAR(100),  -- 对方户名（付款人）
    counterparty_account VARCHAR(50),  -- 对方账号
    
    -- 备注信息（核心：用于识别学生）
    remark TEXT,  -- 银行备注原文
    extracted_student_name VARCHAR(50),  -- 从备注提取的学生姓名
    extracted_class_name VARCHAR(50),  -- 从备注提取的班级
    extracted_grade VARCHAR(20),  -- 从备注提取的年级
    
    -- 对账状态
    reconciliation_status VARCHAR(20) DEFAULT 'pending',  -- pending/matched/unmatched
    matched_record_id INTEGER,  -- 匹配的待对账记录ID
    
    -- 元数据
    academic_year VARCHAR(20) DEFAULT '2025-2026',
    semester VARCHAR(10) DEFAULT '秋',
    imported_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    imported_by VARCHAR(100),
    
    -- 备注
    notes TEXT
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_bank_statements_date ON bank_statements(transaction_date);
CREATE INDEX IF NOT EXISTS idx_bank_statements_amount ON bank_statements(amount);
CREATE INDEX IF NOT EXISTS idx_bank_statements_student ON bank_statements(extracted_student_name);
CREATE INDEX IF NOT EXISTS idx_bank_statements_status ON bank_statements(reconciliation_status);
CREATE INDEX IF NOT EXISTS idx_bank_statements_academic ON bank_statements(academic_year, semester);

COMMENT ON TABLE bank_statements IS '银行流水表 - 对账基准数据';

-- ============================================
-- 2. 待对账记录表（多来源缴费记录）
-- ============================================
CREATE TABLE IF NOT EXISTS pending_reconciliation (
    id SERIAL PRIMARY KEY,
    
    -- 来源类型（核心字段）
    source_type VARCHAR(20) NOT NULL,  -- alipay/system/pos/cash
    source_type_name VARCHAR(50),  -- 来源类型名称：支付宝/系统缴费/POS机/现金
    
    -- 学生信息
    student_name VARCHAR(50) NOT NULL,  -- 学生姓名
    student_no VARCHAR(50),  -- 学号
    class_name VARCHAR(50),  -- 班级
    grade VARCHAR(20),  -- 年级
    
    -- 缴费信息
    amount DECIMAL(12, 2) NOT NULL,  -- 缴费金额
    payment_time TIMESTAMP,  -- 缴费时间
    fee_type VARCHAR(50),  -- 费用类型：学费/住宿费/伙食费等
    
    -- 凭证信息
    voucher_no VARCHAR(100),  -- 凭证号/交易号
    voucher_url TEXT,  -- 凭证截图URL（支付宝截图等）
    voucher_data JSONB,  -- 凭证详细信息（JSON格式）
    
    -- 对账状态
    status VARCHAR(20) DEFAULT 'pending',  -- pending/matched/disputed/cancelled
    matched_bank_id INTEGER,  -- 匹配的银行流水ID
    match_confidence DECIMAL(5, 2),  -- 匹配置信度 0-1
    
    -- 关联信息
    operator_name VARCHAR(50),  -- 操作员
    verified_by VARCHAR(50),  -- 审核人
    
    -- 元数据
    academic_year VARCHAR(20) DEFAULT '2025-2026',
    semester VARCHAR(10) DEFAULT '秋',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- 备注
    notes TEXT
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_pending_source_type ON pending_reconciliation(source_type);
CREATE INDEX IF NOT EXISTS idx_pending_student ON pending_reconciliation(student_name);
CREATE INDEX IF NOT EXISTS idx_pending_amount ON pending_reconciliation(amount);
CREATE INDEX IF NOT EXISTS idx_pending_status ON pending_reconciliation(status);
CREATE INDEX IF NOT EXISTS idx_pending_voucher ON pending_reconciliation(voucher_no);
CREATE INDEX IF NOT EXISTS idx_pending_academic ON pending_reconciliation(academic_year, semester);

COMMENT ON TABLE pending_reconciliation IS '待对账记录表 - 多来源缴费记录';

-- ============================================
-- 3. 对账结果表
-- ============================================
CREATE TABLE IF NOT EXISTS reconciliation_results (
    id SERIAL PRIMARY KEY,
    
    -- 关联记录
    bank_statement_id INTEGER REFERENCES bank_statements(id),
    pending_record_id INTEGER REFERENCES pending_reconciliation(id),
    
    -- 学生信息
    student_name VARCHAR(50),
    class_name VARCHAR(50),
    grade VARCHAR(20),
    
    -- 金额对比
    bank_amount DECIMAL(12, 2),  -- 银行流水金额
    record_amount DECIMAL(12, 2),  -- 待对账记录金额
    difference_amount DECIMAL(12, 2),  -- 差异金额
    
    -- 匹配信息
    match_type VARCHAR(50),  -- exact_match/fuzzy_match/manual_match
    match_confidence DECIMAL(5, 2),  -- 匹配置信度
    match_fields JSONB,  -- 匹配字段详情
    
    -- 对账结果
    result_status VARCHAR(30),  -- matched/amount_mismatch/no_match/duplicate
    result_description TEXT,  -- 结果描述
    
    -- 处理信息
    action_required VARCHAR(50),  -- none/verify/adjust/report
    action_taken VARCHAR(50),  -- 已采取的处理
    processed_by VARCHAR(50),
    processed_at TIMESTAMP,
    
    -- 元数据
    academic_year VARCHAR(20),
    semester VARCHAR(10),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_result_bank_id ON reconciliation_results(bank_statement_id);
CREATE INDEX IF NOT EXISTS idx_result_pending_id ON reconciliation_results(pending_record_id);
CREATE INDEX IF NOT EXISTS idx_result_status ON reconciliation_results(result_status);
CREATE INDEX IF NOT EXISTS idx_result_student ON reconciliation_results(student_name);

COMMENT ON TABLE reconciliation_results IS '对账结果表 - 记录对账匹配详情';

-- ============================================
-- 4. 学生花名册表（辅助表）
-- ============================================
CREATE TABLE IF NOT EXISTS student_roster (
    id SERIAL PRIMARY KEY,
    student_no VARCHAR(50) UNIQUE,
    student_name VARCHAR(50) NOT NULL,
    class_name VARCHAR(50),
    grade VARCHAR(20),
    gender VARCHAR(10),
    
    -- 应缴信息
    tuition_fee DECIMAL(10, 2) DEFAULT 0,  -- 学费
    accommodation_fee DECIMAL(10, 2) DEFAULT 0,  -- 住宿费
    meal_fee DECIMAL(10, 2) DEFAULT 0,  -- 伙食费
    other_fee DECIMAL(10, 2) DEFAULT 0,  -- 其他费用
    total_fee DECIMAL(10, 2) DEFAULT 0,  -- 应缴总额
    
    -- 减免信息
    discount_type VARCHAR(50),  -- 减免类型
    discount_amount DECIMAL(10, 2) DEFAULT 0,  -- 减免金额
    
    -- 元数据
    academic_year VARCHAR(20) DEFAULT '2025-2026',
    semester VARCHAR(10) DEFAULT '秋',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_roster_student_no ON student_roster(student_no);
CREATE INDEX IF NOT EXISTS idx_roster_student_name ON student_roster(student_name);
CREATE INDEX IF NOT EXISTS idx_roster_class ON student_roster(class_name);

COMMENT ON TABLE student_roster IS '学生花名册 - 应缴费基准';
