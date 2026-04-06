"""
生成符合实际银行流水格式的模拟数据
"""
import pandas as pd
import random
from datetime import datetime, timedelta

# 设置随机种子
random.seed(42)

# ============================================
# 1. 生成学生信息
# ============================================
departments = ['小学', '初中', '高中']
grades_by_dept = {
    '小学': ['一年级', '二年级', '三年级', '四年级', '五年级', '六年级'],
    '初中': ['初一', '初二', '初三'],
    '高中': ['高一', '高二', '高三']
}

# 学生姓名库
surnames = ['王', '李', '张', '刘', '陈', '杨', '赵', '黄', '周', '吴', '徐', '孙', '胡', '朱', '高', '林', '何', '郭', '马', '罗', '梁', '宋', '郑', '谢', '韩', '唐', '冯', '于', '董', '萧', '程', '曹', '袁', '邓', '许', '傅', '沈', '曾', '彭', '吕']
given_names = ['伟', '芳', '娜', '秀英', '敏', '静', '丽', '强', '磊', '军', '洋', '勇', '艳', '杰', '娟', '涛', '明', '超', '秀兰', '霞', '平', '刚', '桂英', '建华', '建国', '志强', '小红', '海燕', '志强', '博', '鑫', '欣', '晨', '宇', '浩', '琪', '萱', '怡', '萱']

# 收费项目及标准
fee_standards = {
    '小学': {
        '住宿费(应缴金额)': 3000, '住宿费(实付金额)': 3000,
        '伙食费(应缴金额)': 4500, '伙食费(实付金额)': 4500,
        '教材、教辅材料及社会实践活动费(应缴金额)': 800, '教材、教辅材料及社会实践活动费(实付金额)': 800,
        '学费(应缴金额)': 0, '学费(实付金额)': 0
    },
    '初中': {
        '住宿费(应缴金额)': 3500, '住宿费(实付金额)': 3500,
        '伙食费(应缴金额)': 5000, '伙食费(实付金额)': 5000,
        '教材、教辅材料及社会实践活动费（初中）(应缴金额)': 1200, '教材、教辅材料及社会实践活动费（初中）(实付金额)': 1200,
        '学费(应缴金额)': 8000, '学费(实付金额)': 8000
    },
    '高中': {
        '住宿费(应缴金额)': 4000, '住宿费(实付金额)': 4000,
        '伙食费(应缴金额)': 5500, '伙食费(实付金额)': 5500,
        '教材、教辅材料及社会实践活动费（初中）(应缴金额)': 1500, '教材、教辅材料及社会实践活动费（初中）(实付金额)': 1500,
        '学费(应缴金额)': 12000, '学费(实付金额)': 12000
    }
}

# 生成60个学生
students = []
student_no_base = 1240000
for i in range(60):
    dept = random.choice(departments)
    grade = random.choice(grades_by_dept[dept])
    class_num = random.randint(1, 4)
    surname = random.choice(surnames)
    given_name = random.choice(given_names)
    name = surname + given_name
    student_no = student_no_base + i + 1
    class_name = f"{class_num}班"
    
    students.append({
        'department': dept,
        'grade': grade,
        'class_name': class_name,
        'student_name': name,
        'student_no': str(student_no)
    })

print(f"生成 {len(students)} 个学生信息")

# ============================================
# 2. 生成银行流水数据
# ============================================
# 列名（按实际格式）
columns = [
    '银行名称', '对方户名', '对方账号', '流水号', '交易金额', '币种', '备注',
    '交易时间', '对账状态', '学部', '年级', '班级', '学生姓名', '学号',
    '住宿费(应缴金额)', '住宿费(实付金额)',
    '伙食费(应缴金额)', '伙食费(实付金额)',
    '教材、教辅材料及社会实践活动费(应缴金额)', '教材、教辅材料及社会实践活动费(实付金额)',
    '教材、教辅材料及社会实践活动费（初中）(应缴金额)', '教材、教辅材料及社会实践活动费（初中）(实付金额)',
    '学费(应缴金额)', '学费(实付金额)'
]

# 生成日期范围
start_date = datetime(2025, 8, 1)
end_date = datetime(2025, 10, 31)

def random_date():
    delta = end_date - start_date
    random_days = random.randint(0, delta.days)
    random_hour = random.randint(8, 21)
    random_minute = random.randint(0, 59)
    random_second = random.randint(0, 59)
    return start_date + timedelta(days=random_days, hours=random_hour, minutes=random_minute, seconds=random_second)

def generate_transaction_id():
    return f"c{random.randint(1,9):06d}{random.randint(1000000,9999999)}"

def generate_account():
    return ''.join([str(random.randint(0, 9)) for _ in range(16)])

# 生成非学生交易（学校账户流水）
non_student_transactions = [
    {'对方户名': '苏银理财启源现金4号A理财产品赎回到账', '备注': '苏银理财赎回', '交易金额': random.choice([3073168.90, 134.89, 500000.00, 1200000.00])},
    {'对方户名': '一码付待清算归集户', '备注': '商户收款', '交易金额': random.choice([0.05, 0.10, 100.00, 500.00])},
    {'对方户名': '无电子账户待清算内部户', '备注': '[费0元]', '交易金额': random.choice([0.03, 0.05, 0.10])},
    {'对方户名': '江苏粮中金酒业有限公司', '备注': '采购', '交易金额': random.choice([61800.00, 35000.00, 85000.00])},
    {'对方户名': '高军', '备注': '转账', '交易金额': random.choice([0.09, 100.00, 500.00])},
    {'对方户名': '教师工资户', '备注': '发放工资', '交易金额': random.choice([350000.00, 420000.00, 380000.00])},
    {'对方户名': '设备采购户', '备注': '设备采购', '交易金额': random.choice([50000.00, 80000.00, 120000.00])},
    {'对方户名': '教育局拨款', '备注': '政府拨款', '交易金额': random.choice([500000.00, 800000.00, 1000000.00])},
]

# 存储所有交易
all_transactions = []

# 添加非学生交易
for _ in range(15):
    trans = random.choice(non_student_transactions)
    all_transactions.append({
        '银行名称': '江苏银行',
        '对方户名': trans['对方户名'],
        '对方账号': generate_account(),
        '流水号': generate_transaction_id(),
        '交易金额': trans['交易金额'],
        '币种': '人民币',
        '备注': trans['备注'],
        '交易时间': random_date().strftime('%Y-%m-%d %H:%M:%S'),
        '对账状态': '待对账',
        '学部': '', '年级': '', '班级': '', '学生姓名': '', '学号': '',
        '住宿费(应缴金额)': 0, '住宿费(实付金额)': 0,
        '伙食费(应缴金额)': 0, '伙食费(实付金额)': 0,
        '教材、教辅材料及社会实践活动费(应缴金额)': 0, '教材、教辅材料及社会实践活动费(实付金额)': 0,
        '教材、教辅材料及社会实践活动费（初中）(应缴金额)': 0, '教材、教辅材料及社会实践活动费（初中）(实付金额)': 0,
        '学费(应缴金额)': 0, '学费(实付金额)': 0
    })

# 添加学生缴费交易
bank_records = []  # 银行流水记录
payment_records = []  # 缴费记录（用于对账表）

# 费用项列名
fee_cols = [
    '住宿费(应缴金额)', '住宿费(实付金额)',
    '伙食费(应缴金额)', '伙食费(实付金额)',
    '教材、教辅材料及社会实践活动费(应缴金额)', '教材、教辅材料及社会实践活动费(实付金额)',
    '教材、教辅材料及社会实践活动费（初中）(应缴金额)', '教材、教辅材料及社会实践活动费（初中）(实付金额)',
    '学费(应缴金额)', '学费(实付金额)'
]

for student in students:
    dept = student['department']
    grade = student['grade']
    name = student['student_name']
    student_no = student['student_no']
    class_name = student['class_name']
    
    # 获取该学部的收费标准
    std = fee_standards[dept]
    
    # 计算应缴总额
    total_should = sum(std.get(col, 0) for col in fee_cols if '应缴金额' in col)
    
    # 随机决定缴费状态
    payment_status = random.choice(['已缴清', '部分缴费', '未缴费', '奖学金减免'])
    
    if payment_status == '已缴清':
        # 全额缴费
        total_actual = total_should
        scholarship = 0
        status = '自动对账成功'
    elif payment_status == '部分缴费':
        # 部分缴费
        scholarship = 0
        ratio = random.choice([0.3, 0.5, 0.7, 0.8])
        total_actual = int(total_should * ratio)
        status = random.choice(['待对账', '自动对账成功'])
    elif payment_status == '奖学金减免':
        # 奖学金减免后缴费
        scholarship = random.choice([1000, 2000, 3000, 5000])
        actual_should = total_should - scholarship
        total_actual = actual_should  # 减免后再缴费
        status = '待对账'
    else:  # 未缴费
        total_actual = 0
        scholarship = 0
        status = '待对账'
    
    # 构建缴费记录（用于银行流水）
    trans_date = random_date()
    bank_record = {
        '银行名称': '江苏银行',
        '对方户名': '支付宝/微信/银行',
        '对方账号': generate_account(),
        '流水号': generate_transaction_id(),
        '交易金额': total_actual if total_actual > 0 else 0,
        '币种': '人民币',
        '备注': f'{grade}{class_name} {name} 缴费' if total_actual > 0 else '',
        '交易时间': trans_date.strftime('%Y-%m-%d %H:%M:%S'),
        '对账状态': status,
        '学部': dept, '年级': grade, '班级': class_name, '学生姓名': name, '学号': student_no,
    }
    
    # 填充费用项
    for col in fee_cols:
        bank_record[col] = std.get(col, 0)
    
    # 实际付款金额分配到各项（按比例）
    if total_should > 0 and total_actual > 0:
        ratio = total_actual / total_should
        for col in fee_cols:
            if '应缴金额' in col:
                actual_col = col.replace('应缴金额', '实付金额')
                should = bank_record.get(col, 0)
                bank_record[actual_col] = round(should * ratio, 2)
    
    # 如果未缴费，全部实付设为0
    if total_actual == 0:
        for col in fee_cols:
            if '实付金额' in col:
                bank_record[col] = 0
    
    bank_records.append(bank_record)
    
    # 记录缴费状态（用于生成对账表）
    payment_records.append({
        'department': dept,
        'grade': grade,
        'class_name': class_name,
        'student_name': name,
        'student_no': student_no,
        'total_should': total_should,
        'scholarship': scholarship,
        'total_actual_need': total_should - scholarship,
        'total_actual_paid': total_actual,
        'unpaid': max(0, total_should - scholarship - total_actual),
        'status': payment_status
    })

# 合并所有交易
all_transactions.extend(bank_records)

# 按日期排序
all_transactions.sort(key=lambda x: x['交易时间'])

# 创建DataFrame
df_bank = pd.DataFrame(all_transactions, columns=columns)

# 保存银行流水
bank_file = '/workspace/projects/assets/银行流水_实际格式.xlsx'
df_bank.to_excel(bank_file, index=False)
print(f"✅ 银行流水已保存: {bank_file}")
print(f"   总记录数: {len(df_bank)}")
print(f"   学生缴费记录: {len(bank_records)}")
print(f"   非学生交易: {len(all_transactions) - len(bank_records)}")

# ============================================
# 3. 生成学生收费对账表
# ============================================

# 直接构建对账表DataFrame
payment_data = []
for rec in payment_records:
    row = {
        '学部': rec['department'],
        '年级': rec['grade'],
        '班级': rec['class_name'],
        '学生姓名': rec['student_name'],
        '学号': rec['student_no'],
        '应缴合计': rec['total_should'],
        '奖学金减免': rec['scholarship'],
        '实际应缴': rec['total_actual_need'],
    }
    
    # 各渠道缴费金额
    total_paid = rec['total_actual_paid']
    if total_paid > 0:
        row['系统'] = round(total_paid * random.uniform(0.3, 0.6), 2)
        row['支付宝'] = round(total_paid * random.uniform(0.2, 0.5), 2)
        row['江苏银行'] = round(total_paid * random.uniform(0.1, 0.3), 2)
        row['农商行'] = 0 if total_paid < 1000 else round(random.uniform(0, 500), 2)
        row['刷卡'] = round(random.uniform(0, 200), 2) if random.random() > 0.7 else 0
        row['现金'] = round(random.uniform(0, 100), 2) if random.random() > 0.8 else 0
    else:
        row['系统'] = 0
        row['支付宝'] = 0
        row['江苏银行'] = 0
        row['农商行'] = 0
        row['刷卡'] = 0
        row['现金'] = 0
    
    row['已缴合计'] = total_paid
    row['欠费'] = rec['unpaid']
    row['缴费状态'] = rec['status']
    
    payment_data.append(row)

df_payment = pd.DataFrame(payment_data)

# 保存缴费对账表
payment_file = '/workspace/projects/assets/学生缴费对账表_实际格式.xlsx'
df_payment.to_excel(payment_file, index=False)
print(f"\n✅ 学生缴费对账表已保存: {payment_file}")
print(f"   学生总数: {len(df_payment)}")
print(f"   应缴总额: {df_payment['应缴合计'].sum():.2f}")
print(f"   奖学金减免总额: {df_payment['奖学金减免'].sum():.2f}")
print(f"   已缴总额: {df_payment['已缴合计'].sum():.2f}")
print(f"   欠费总额: {df_payment['欠费'].sum():.2f}")

# ============================================
# 4. 统计摘要
# ============================================
print("\n" + "="*50)
print("📊 数据生成完成")
print("="*50)
print(f"银行流水文件: {bank_file}")
print(f"缴费对账表文件: {payment_file}")
print(f"\n缴费状态分布:")
print(df_payment['缴费状态'].value_counts())
