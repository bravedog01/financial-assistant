-- ============================================
-- 缴费对账流程重设计 - 数据库扩展
-- ============================================

-- 1. 缴费凭证表
CREATE TABLE IF NOT EXISTS payment_vouchers (
    id BIGSERIAL PRIMARY KEY,
    
    -- 学生信息
    student_no VARCHAR(50),
    student_name VARCHAR(100),
    class_name VARCHAR(100),
    
    -- 凭证信息
    voucher_type VARCHAR(50) NOT NULL,  -- bank_direct/pos/transfer/screenshot
    screenshot_url TEXT,
    
    -- OCR识别结果
    ocr_amount DECIMAL(10, 2),
    ocr_transfer_time TIMESTAMPTZ,
    ocr_transaction_id VARCHAR(100),
    ocr_payer_name VARCHAR(100),
    ocr_remark TEXT,
    ocr_confidence DECIMAL(3, 2),
    
    -- 人工确认信息
    confirmed_amount DECIMAL(10, 2),
    confirmed_by VARCHAR(100),
    confirmed_at TIMESTAMPTZ,
    
    -- 状态管理
    voucher_status VARCHAR(50) DEFAULT 'pending',  -- pending/confirmed/matched/cancelled
    
    -- 匹配信息
    matched_transaction_id BIGINT,
    matched_at TIMESTAMPTZ,
    matched_by VARCHAR(50),
    
    -- 元数据
    academic_year VARCHAR(20),
    fee_type VARCHAR(50),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    remarks TEXT
);

-- 2. 银行流水表
CREATE TABLE IF NOT EXISTS bank_transactions (
    id BIGSERIAL PRIMARY KEY,
    
    -- 银行流水信息
    transaction_id VARCHAR(100) NOT NULL UNIQUE,
    account_number VARCHAR(50),
    account_name VARCHAR(200),
    
    -- 交易信息
    transaction_type VARCHAR(50),
    amount DECIMAL(10, 2) NOT NULL,
    balance DECIMAL(10, 2),
    
    -- 时间信息
    transaction_date DATE NOT NULL,
    transaction_time TIME,
    value_date DATE,
    
    -- 对方信息
    counterparty_account VARCHAR(50),
    counterparty_name VARCHAR(200),
    counterparty_bank VARCHAR(200),
    
    -- 摘要信息
    summary TEXT,
    reference_no VARCHAR(100),
    
    -- 匹配状态
    match_status VARCHAR(50) DEFAULT 'unmatched',
    matched_voucher_id BIGINT,
    
    -- 导入信息
    import_batch VARCHAR(50),
    import_source VARCHAR(50),
    academic_year VARCHAR(20),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 3. 匹配记录表
CREATE TABLE IF NOT EXISTS payment_matches (
    id BIGSERIAL PRIMARY KEY,
    
    -- 匹配关系
    voucher_id BIGINT NOT NULL REFERENCES payment_vouchers(id),
    transaction_id BIGINT NOT NULL REFERENCES bank_transactions(id),
    
    -- 匹配信息
    match_type VARCHAR(50) NOT NULL,  -- exact/fuzzy/manual
    match_confidence DECIMAL(3, 2),
    match_method VARCHAR(50),
    
    -- 匹配依据
    matched_fields JSONB,
    
    -- 差异信息
    amount_diff DECIMAL(10, 2),
    time_diff INTERVAL,
    
    -- 确认信息
    confirmed_by VARCHAR(100),
    confirmed_at TIMESTAMPTZ,
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    remarks TEXT,
    
    UNIQUE(voucher_id, transaction_id)
);

-- 索引优化
CREATE INDEX IF NOT EXISTS idx_payment_vouchers_student_no ON payment_vouchers(student_no);
CREATE INDEX IF NOT EXISTS idx_payment_vouchers_status ON payment_vouchers(voucher_status);
CREATE INDEX IF NOT EXISTS idx_payment_vouchers_ocr_transaction_id ON payment_vouchers(ocr_transaction_id);

CREATE INDEX IF NOT EXISTS idx_bank_transactions_date ON bank_transactions(transaction_date);
CREATE INDEX IF NOT EXISTS idx_bank_transactions_amount ON bank_transactions(amount);
CREATE INDEX IF NOT EXISTS idx_bank_transactions_status ON bank_transactions(match_status);
CREATE INDEX IF NOT EXISTS idx_bank_transactions_id ON bank_transactions(transaction_id);

CREATE INDEX IF NOT EXISTS idx_payment_matches_voucher_id ON payment_matches(voucher_id);
CREATE INDEX IF NOT EXISTS idx_payment_matches_transaction_id ON payment_matches(transaction_id);

-- 视图：待匹配凭证
CREATE OR REPLACE VIEW pending_vouchers AS
SELECT 
    pv.*,
    s.name as student_name_db,
    s.class_name as class_name_db
FROM payment_vouchers pv
LEFT JOIN students s ON pv.student_no = s.id
WHERE pv.voucher_status IN ('pending', 'confirmed')
ORDER BY pv.created_at DESC;

-- 视图：未匹配银行流水
CREATE OR REPLACE VIEW unmatched_transactions AS
SELECT *
FROM bank_transactions
WHERE match_status = 'unmatched'
ORDER BY transaction_date DESC, transaction_time DESC;

-- 视图：匹配结果
CREATE OR REPLACE VIEW match_results AS
SELECT 
    pm.id,
    pv.student_name,
    pv.class_name,
    pv.ocr_amount as voucher_amount,
    bt.amount as bank_amount,
    pm.amount_diff,
    pv.ocr_transfer_time as voucher_time,
    bt.transaction_date as bank_date,
    pm.time_diff,
    pm.match_type,
    pm.match_confidence,
    pm.match_method,
    pm.created_at as matched_at
FROM payment_matches pm
JOIN payment_vouchers pv ON pm.voucher_id = pv.id
JOIN bank_transactions bt ON pm.transaction_id = bt.id
ORDER BY pm.created_at DESC;

-- 注释
COMMENT ON TABLE payment_vouchers IS '缴费凭证表：存储家长提交的缴费凭证（转账截图等），标记待到账';
COMMENT ON TABLE bank_transactions IS '银行流水表：存储银行真实到账记录，作为对账的权威数据源';
COMMENT ON TABLE payment_matches IS '匹配记录表：记录缴费凭证与银行流水的匹配关系';

COMMENT ON COLUMN payment_vouchers.voucher_status IS 'pending:待确认, confirmed:已确认待到账, matched:已匹配已到账, cancelled:已取消';
COMMENT ON COLUMN payment_vouchers.voucher_type IS 'bank_direct:江苏银行直缴, pos:POS机, transfer:转账, screenshot:转账截图';
COMMENT ON COLUMN bank_transactions.match_status IS 'unmatched:未匹配, matched:已匹配, exception:异常';
