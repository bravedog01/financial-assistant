-- 应收花名册表
CREATE TABLE IF NOT EXISTS receivables (
    id BIGSERIAL PRIMARY KEY,
    student_no VARCHAR(50) NOT NULL REFERENCES students(id),
    student_name VARCHAR(100) NOT NULL,
    class_name VARCHAR(100) NOT NULL,
    fee_type VARCHAR(50) NOT NULL,  -- 学费、住宿费、餐费、教材费等
    standard_amount DECIMAL(10, 2) NOT NULL,  -- 标准应收金额
    reduction_amount DECIMAL(10, 2) DEFAULT 0,  -- 减免金额
    actual_amount DECIMAL(10, 2) NOT NULL,  -- 实际应收金额 = standard - reduction
    reduction_reason TEXT,  -- 减免原因
    reduction_type VARCHAR(50),  -- 减免类型：贫困生、特长生、教职工子女等
    academic_year VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    
    UNIQUE(student_no, fee_type, academic_year)
);

-- 为转账记录添加截图URL字段
ALTER TABLE manual_payments 
ADD COLUMN IF NOT EXISTS screenshot_url TEXT,  -- 转账截图URL
ADD COLUMN IF NOT EXISTS matched_method VARCHAR(50),  -- 匹配方式：auto/manual
ADD COLUMN IF NOT EXISTS confidence_score DECIMAL(3, 2);  -- 匹配置信度

-- 未匹配转账记录视图
CREATE OR REPLACE VIEW unmatched_transfers AS
SELECT 
    mp.*,
    s.name as suggested_student_name,
    s.class_name as suggested_class
FROM manual_payments mp
LEFT JOIN students s ON mp.student_no = s.id
WHERE mp.student_no IS NULL 
   OR mp.matched_method = 'manual'
ORDER BY mp.payment_date DESC;

-- 索引优化
CREATE INDEX IF NOT EXISTS idx_receivables_student_no ON receivables(student_no);
CREATE INDEX IF NOT EXISTS idx_receivables_class_name ON receivables(class_name);
CREATE INDEX IF NOT EXISTS idx_receivables_academic_year ON receivables(academic_year);
CREATE INDEX IF NOT EXISTS idx_manual_payments_matched_method ON manual_payments(matched_method);

-- 注释
COMMENT ON TABLE receivables IS '应收花名册表，包含标准收费和减免信息';
COMMENT ON COLUMN receivables.standard_amount IS '标准应收金额（不含减免）';
COMMENT ON COLUMN receivables.reduction_amount IS '减免金额';
COMMENT ON COLUMN receivables.actual_amount IS '实际应收金额 = 标准金额 - 减免金额';
COMMENT ON COLUMN manual_payments.screenshot_url IS '转账截图URL（用于OCR识别）';
COMMENT ON COLUMN manual_payments.matched_method IS '匹配方式：auto(自动匹配) / manual(人工确认)';
COMMENT ON COLUMN manual_payments.confidence_score IS '匹配置信度（0-1），越高表示越可信';
