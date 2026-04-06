-- ============================================
-- 学生缴费智能对账助手 - 数据库表结构
-- ============================================

-- 1. 班级信息表
CREATE TABLE IF NOT EXISTS classes (
    class_id BIGSERIAL PRIMARY KEY,
    class_name VARCHAR(50) NOT NULL COMMENT '班级名称（如：高一1班）',
    department VARCHAR(20) NOT NULL COMMENT '学部（小学部/初中部/高中部/国际部）',
    grade_level VARCHAR(20) NOT NULL COMMENT '年级（高一/高二/高三等）',
    academic_year VARCHAR(30) NOT NULL COMMENT '学年（2024-2025学年第一学期）',
    class_teacher VARCHAR(50) COMMENT '班主任姓名',
    expected_amount DECIMAL(10,2) NOT NULL COMMENT '应收金额（每学期）',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    UNIQUE(class_name, academic_year)
);

-- 2. 学生信息表
CREATE TABLE IF NOT EXISTS students (
    student_id BIGSERIAL PRIMARY KEY,
    student_name VARCHAR(50) NOT NULL COMMENT '学生姓名',
    class_id BIGBIGINT REFERENCES classes(class_id) COMMENT '关联班级',
    student_number VARCHAR(30) COMMENT '学号',
    gender VARCHAR(10) COMMENT '性别',
    enrollment_status VARCHAR(20) DEFAULT 'active' COMMENT '在读状态（active/graduated/transferred）',
    parent_name VARCHAR(50) COMMENT '家长姓名',
    parent_phone VARCHAR(20) COMMENT '家长电话',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    INDEX idx_student_name (student_name),
    INDEX idx_class_id (class_id)
);

-- 3. 缴费记录表
CREATE TABLE IF NOT EXISTS payment_records (
    payment_id BIGSERIAL PRIMARY KEY,
    student_id BIGINT REFERENCES students(student_id) COMMENT '关联学生',
    class_id BIGINT REFERENCES classes(class_id) COMMENT '关联班级',
    payment_source VARCHAR(20) NOT NULL COMMENT '缴费来源（electronic/manual）',
    payment_method VARCHAR(20) COMMENT '缴费方式（微信/支付宝/现金/银行转账）',
    amount DECIMAL(10,2) NOT NULL COMMENT '缴费金额',
    payment_date DATE NOT NULL COMMENT '缴费日期',
    payment_time TIME COMMENT '缴费时间',
    transaction_id VARCHAR(100) COMMENT '交易流水号',
    semester VARCHAR(30) NOT NULL COMMENT '学期',
    remarks TEXT COMMENT '备注',
    recorder VARCHAR(50) COMMENT '记录人',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    INDEX idx_student_semester (student_id, semester),
    INDEX idx_payment_date (payment_date)
);

-- 4. 对账报告表
CREATE TABLE IF NOT EXISTS reconciliation_reports (
    report_id BIGSERIAL PRIMARY KEY,
    report_name VARCHAR(100) NOT NULL COMMENT '报告名称',
    semester VARCHAR(30) NOT NULL COMMENT '学期',
    department VARCHAR(20) COMMENT '学部（NULL表示全校）',
    total_students INTEGER NOT NULL COMMENT '应缴人数',
    paid_students INTEGER NOT NULL COMMENT '已缴人数',
    unpaid_students INTEGER NOT NULL COMMENT '未缴人数',
    total_expected DECIMAL(12,2) NOT NULL COMMENT '应收总额',
    total_actual DECIMAL(12,2) NOT NULL COMMENT '实收总额',
    collection_rate DECIMAL(5,2) COMMENT '收缴率（%）',
    report_file_url TEXT COMMENT '报告文件URL',
    report_data JSONB COMMENT '报告详细数据（JSON格式）',
    generated_by VARCHAR(50) COMMENT '生成人',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    INDEX idx_semester (semester),
    INDEX idx_department (department)
);

-- 5. 插入测试数据 - 班级信息
INSERT INTO classes (class_name, department, grade_level, academic_year, class_teacher, expected_amount) VALUES
('高一1班', '高中部', '高一', '2024-2025学年第一学期', '张老师', 800.00),
('高一2班', '高中部', '高一', '2024-2025学年第一学期', '李老师', 800.00),
('高二1班', '高中部', '高二', '2024-2025学年第一学期', '王老师', 800.00),
('高二2班', '高中部', '高二', '2024-2025学年第一学期', '刘老师', 800.00),
('初一1班', '初中部', '初一', '2024-2025学年第一学期', '陈老师', 700.00),
('初一2班', '初中部', '初一', '2024-2025学年第一学期', '赵老师', 700.00),
('初二1班', '初中部', '初二', '2024-2025学年第一学期', '孙老师', 700.00),
('小学1年级1班', '小学部', '一年级', '2024-2025学年第一学期', '周老师', 600.00);

-- 6. 插入测试数据 - 学生信息
INSERT INTO students (student_name, class_id, student_number, gender, parent_name, parent_phone) VALUES
-- 高一1班
('张三', (SELECT class_id FROM classes WHERE class_name='高一1班'), 'G2024001', '男', '张父', '13800138001'),
('李四', (SELECT class_id FROM classes WHERE class_name='高一1班'), 'G2024002', '女', '李母', '13800138002'),
('王五', (SELECT class_id FROM classes WHERE class_name='高一1班'), 'G2024003', '男', '王父', '13800138003'),
-- 高一2班
('赵六', (SELECT class_id FROM classes WHERE class_name='高一2班'), 'G2024004', '女', '赵母', '13800138004'),
('钱七', (SELECT class_id FROM classes WHERE class_name='高一2班'), 'G2024005', '男', '钱父', '13800138005'),
-- 初一1班
('孙八', (SELECT class_id FROM classes WHERE class_name='初一1班'), 'C2024001', '女', '孙母', '13800138006'),
('周九', (SELECT class_id FROM classes WHERE class_name='初一1班'), 'C2024002', '男', '周父', '13800138007'),
-- 初一2班
('吴十', (SELECT class_id FROM classes WHERE class_name='初一2班'), 'C2024003', '女', '吴母', '13800138008');

-- 7. 插入测试数据 - 电子缴费记录
INSERT INTO payment_records (student_id, class_id, payment_source, payment_method, amount, payment_date, payment_time, semester, transaction_id) VALUES
((SELECT student_id FROM students WHERE student_name='张三'), (SELECT class_id FROM classes WHERE class_name='高一1班'), 'electronic', '微信', 800.00, '2024-03-01', '09:30:00', '2024-2025学年第一学期', 'WX202403010001'),
((SELECT student_id FROM students WHERE student_name='李四'), (SELECT class_id FROM classes WHERE class_name='高一1班'), 'electronic', '支付宝', 800.00, '2024-03-02', '10:15:00', '2024-2025学年第一学期', 'ALI202403020001'),
((SELECT student_id FROM students WHERE student_name='赵六'), (SELECT class_id FROM classes WHERE class_name='高一2班'), 'electronic', '微信', 800.00, '2024-03-03', '14:20:00', '2024-2025学年第一学期', 'WX202403030001'),
((SELECT student_id FROM students WHERE student_name='孙八'), (SELECT class_id FROM classes WHERE class_name='初一1班'), 'electronic', '银行转账', 700.00, '2024-03-04', '16:00:00', '2024-2025学年第一学期', 'BANK202403040001'),
((SELECT student_id FROM students WHERE student_name='吴十'), (SELECT class_id FROM classes WHERE class_name='初一2班'), 'electronic', '微信', 700.00, '2024-03-05', '11:30:00', '2024-2025学年第一学期', 'WX202403050001');

-- 8. 创建视图 - 学生缴费状态视图
CREATE OR REPLACE VIEW v_student_payment_status AS
SELECT 
    s.student_id,
    s.student_name,
    s.student_number,
    c.class_name,
    c.department,
    c.grade_level,
    c.class_teacher,
    c.expected_amount,
    s.parent_name,
    s.parent_phone,
    COALESCE(SUM(pr.amount), 0) as paid_amount,
    c.expected_amount - COALESCE(SUM(pr.amount), 0) as balance,
    CASE 
        WHEN COALESCE(SUM(pr.amount), 0) >= c.expected_amount THEN '已缴清'
        WHEN COALESCE(SUM(pr.amount), 0) > 0 THEN '部分缴纳'
        ELSE '未缴费'
    END as payment_status,
    COUNT(pr.payment_id) as payment_count
FROM students s
JOIN classes c ON s.class_id = c.class_id
LEFT JOIN payment_records pr ON s.student_id = pr.student_id AND pr.semester = c.academic_year
WHERE s.enrollment_status = 'active'
GROUP BY s.student_id, s.student_name, s.student_number, c.class_name, c.department, c.grade_level, c.class_teacher, c.expected_amount, s.parent_name, s.parent_phone;

-- 9. 创建视图 - 班级收缴统计视图
CREATE OR REPLACE VIEW v_class_collection_stats AS
SELECT 
    c.class_id,
    c.class_name,
    c.department,
    c.grade_level,
    c.class_teacher,
    c.academic_year,
    c.expected_amount,
    COUNT(s.student_id) as total_students,
    SUM(CASE WHEN vps.payment_status = '已缴清' THEN 1 ELSE 0 END) as paid_students,
    SUM(CASE WHEN vps.payment_status = '部分缴纳' THEN 1 ELSE 0 END) as partial_students,
    SUM(CASE WHEN vps.payment_status = '未缴费' THEN 1 ELSE 0 END) as unpaid_students,
    SUM(vps.paid_amount) as total_collected,
    c.expected_amount * COUNT(s.student_id) as total_expected,
    ROUND((SUM(CASE WHEN vps.payment_status = '已缴清' THEN 1 ELSE 0 END)::DECIMAL / COUNT(s.student_id) * 100), 2) as collection_rate
FROM classes c
LEFT JOIN students s ON c.class_id = s.class_id AND s.enrollment_status = 'active'
LEFT JOIN v_student_payment_status vps ON s.student_id = vps.student_id
GROUP BY c.class_id, c.class_name, c.department, c.grade_level, c.class_teacher, c.academic_year, c.expected_amount;

-- 10. 创建视图 - 学部收缴统计视图
CREATE OR REPLACE VIEW v_department_collection_stats AS
SELECT 
    department,
    academic_year,
    SUM(total_students) as total_students,
    SUM(paid_students) as paid_students,
    SUM(unpaid_students) as unpaid_students,
    SUM(total_collected) as total_collected,
    SUM(total_expected) as total_expected,
    ROUND((SUM(paid_students)::DECIMAL / SUM(total_students) * 100), 2) as collection_rate
FROM v_class_collection_stats
GROUP BY department, academic_year;
