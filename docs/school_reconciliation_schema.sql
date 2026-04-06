-- 学校财务对账系统数据库扩展（盐外专用版本）
-- 创建时间：2026-03-31

-- ============================================
-- 1. 花名册表（payment_roster）
-- ============================================

CREATE TABLE IF NOT EXISTS payment_roster (
    id BIGSERIAL PRIMARY KEY,
    
    -- 基本信息
    academic_year VARCHAR(20) NOT NULL,
    semester VARCHAR(10) NOT NULL,
    student_no VARCHAR(50),
    student_name VARCHAR(100) NOT NULL,
    grade VARCHAR(50),
    class_name VARCHAR(50),
    
    -- 应收金额（分项）
    tuition_receivable DECIMAL(10, 2) DEFAULT 0,
    materials_receivable DECIMAL(10, 2) DEFAULT 0,
    meal_receivable DECIMAL(10, 2) DEFAULT 0,
    accommodation_receivable DECIMAL(10, 2) DEFAULT 0,
    total_receivable DECIMAL(10, 2) DEFAULT 0,
    
    -- 实缴金额（分渠道）
    jiangsu_paid DECIMAL(10, 2) DEFAULT 0,  -- 江苏银行
    system_paid DECIMAL(10, 2) DEFAULT 0,   -- 云谷系统
    pos_paid DECIMAL(10, 2) DEFAULT 0,      -- POS刷卡
    cash_paid DECIMAL(10, 2) DEFAULT 0,     -- 现金
    nongshang_paid DECIMAL(10, 2) DEFAULT 0, -- 农商行
    total_paid DECIMAL(10, 2) DEFAULT 0,
    
    -- 对账结果
    balance DECIMAL(10, 2) DEFAULT 0,       -- 差额
    payment_status VARCHAR(20) DEFAULT '欠费', -- 已结清/欠费/超缴
    
    -- 学生分类与减免
    student_category VARCHAR(50) DEFAULT '一般学生',
    category_tags TEXT,                     -- JSON数组，存储多重身份
    discount_amount DECIMAL(10, 2) DEFAULT 0,
    adjusted_receivable DECIMAL(10, 2) DEFAULT 0,
    
    -- 特殊标记
    special_mark VARCHAR(100),              -- 东辰府购房、教工子女等
    
    -- 备注
    remarks TEXT,
    
    -- 时间戳
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    
    -- 唯一约束
    UNIQUE(academic_year, semester, student_name, class_name)
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_roster_year_semester ON payment_roster(academic_year, semester);
CREATE INDEX IF NOT EXISTS idx_roster_grade ON payment_roster(grade);
CREATE INDEX IF NOT EXISTS idx_roster_status ON payment_roster(payment_status);
CREATE INDEX IF NOT EXISTS idx_roster_category ON payment_roster(student_category);

-- 注释
COMMENT ON TABLE payment_roster IS '应收花名册表（支持秋/春/退费三学期）';
COMMENT ON COLUMN payment_roster.student_category IS '学生分类：教工子女、品学兼优、困难家庭、东辰府购房、一般学生';
COMMENT ON COLUMN payment_roster.discount_amount IS '减免金额（绝对金额，非百分比）';
COMMENT ON COLUMN payment_roster.adjusted_receivable IS '减免后应收金额 = total_receivable - discount_amount';


-- ============================================
-- 2. 匹配记录表（用于记录OCR匹配结果）
-- ============================================

CREATE TABLE IF NOT EXISTS ocr_match_records (
    id BIGSERIAL PRIMARY KEY,
    
    -- OCR识别信息
    ocr_amount DECIMAL(10, 2),
    ocr_time VARCHAR(50),
    transaction_id VARCHAR(100),
    payer_name VARCHAR(100),
    
    -- 匹配结果
    matched_student_id BIGINT REFERENCES payment_roster(id),
    matched_student_name VARCHAR(100),
    matched_class_name VARCHAR(50),
    
    -- 置信度信息
    confidence DECIMAL(3, 2),  -- 0.00-1.00
    match_level VARCHAR(20),   -- high/medium/low/none
    match_method VARCHAR(50),
    
    -- 处理状态
    process_status VARCHAR(20) DEFAULT 'pending', -- pending/confirmed/rejected
    processed_by VARCHAR(100),
    processed_at TIMESTAMPTZ,
    
    -- 元数据
    screenshot_url TEXT,
    remarks TEXT,
    
    -- 时间戳
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_ocr_match_confidence ON ocr_match_records(confidence);
CREATE INDEX IF NOT EXISTS idx_ocr_match_status ON ocr_match_records(process_status);

COMMENT ON TABLE ocr_match_records IS 'OCR识别匹配记录表';


-- ============================================
-- 3. 三账核对结果表
-- ============================================

CREATE TABLE IF NOT EXISTS reconciliation_results (
    id BIGSERIAL PRIMARY KEY,
    
    -- 基本信息
    academic_year VARCHAR(20) NOT NULL,
    semester VARCHAR(10) NOT NULL,
    student_name VARCHAR(100),
    class_name VARCHAR(50),
    
    -- 核对维度
    bank_amount DECIMAL(10, 2),      -- 银行流水金额
    system_amount DECIMAL(10, 2),    -- 系统记录金额
    manual_amount DECIMAL(10, 2),    -- 手工台账金额
    
    -- 核对结果
    reconciliation_status VARCHAR(50), -- 三账吻合/二账吻合_系统未同步/仅银行有记录/仅手工台账有记录
    discrepancy_details TEXT,         -- JSON格式的差异明细
    
    -- 处理建议
    suggested_action TEXT,
    
    -- 时间戳
    checked_at TIMESTAMPTZ DEFAULT NOW(),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_recon_status ON reconciliation_results(reconciliation_status);

COMMENT ON TABLE reconciliation_results IS '三账核对结果表';


-- ============================================
-- 4. 视图：欠费学生视图
-- ============================================

CREATE OR REPLACE VIEW unpaid_students_view AS
SELECT 
    academic_year,
    semester,
    grade,
    class_name,
    student_name,
    student_category,
    total_receivable,
    total_paid,
    balance,
    discount_amount,
    adjusted_receivable,
    payment_status
FROM payment_roster
WHERE balance > 0
ORDER BY grade, class_name, balance DESC;

COMMENT ON VIEW unpaid_students_view IS '欠费学生视图';


-- ============================================
-- 5. 视图：年级汇总视图
-- ============================================

CREATE OR REPLACE VIEW grade_summary_view AS
SELECT 
    academic_year,
    semester,
    grade,
    COUNT(*) as student_count,
    SUM(total_receivable) as total_receivable,
    SUM(total_paid) as total_paid,
    SUM(balance) as total_balance,
    SUM(discount_amount) as total_discount,
    COUNT(*) FILTER (WHERE payment_status = '已结清') as settled_count,
    COUNT(*) FILTER (WHERE payment_status = '欠费') as unpaid_count,
    COUNT(*) FILTER (WHERE payment_status = '超缴') as overpaid_count
FROM payment_roster
GROUP BY academic_year, semester, grade
ORDER BY grade;

COMMENT ON VIEW grade_summary_view IS '年级汇总视图';


-- ============================================
-- 6. 视图：学生分类统计视图
-- ============================================

CREATE OR REPLACE VIEW category_statistics_view AS
SELECT 
    academic_year,
    semester,
    student_category,
    COUNT(*) as student_count,
    SUM(discount_amount) as total_discount,
    AVG(discount_amount) as avg_discount
FROM payment_roster
GROUP BY academic_year, semester, student_category
ORDER BY student_count DESC;

COMMENT ON VIEW category_statistics_view IS '学生分类统计视图';


-- ============================================
-- 7. 触发器：自动更新updated_at
-- ============================================

CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_payment_roster_updated_at 
    BEFORE UPDATE ON payment_roster 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();


-- ============================================
-- 8. 测试数据验证
-- ============================================

-- 验证表创建
SELECT 
    table_name,
    (SELECT COUNT(*) FROM information_schema.columns WHERE table_name = t.table_name) as column_count
FROM information_schema.tables t
WHERE table_schema = 'public' 
AND table_name IN ('payment_roster', 'ocr_match_records', 'reconciliation_results')
ORDER BY table_name;

-- 验证视图创建
SELECT table_name 
FROM information_schema.views 
WHERE table_schema = 'public' 
AND table_name IN ('unpaid_students_view', 'grade_summary_view', 'category_statistics_view')
ORDER BY table_name;
