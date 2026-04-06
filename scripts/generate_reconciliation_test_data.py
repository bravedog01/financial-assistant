"""
生成对账测试数据
- 银行流水（对账基准）
- 学生花名册
- 待对账记录（支付宝/系统/POS）
"""
import pandas as pd
import random
import json
from datetime import datetime, timedelta
import os

# 学生姓名库
FIRST_NAMES = ['张', '王', '李', '赵', '刘', '陈', '杨', '黄', '周', '吴', 
               '徐', '孙', '马', '朱', '胡', '郭', '何', '高', '林', '罗']
LAST_NAMES = ['伟', '芳', '娜', '敏', '静', '丽', '强', '磊', '军', '洋',
              '勇', '艳', '杰', '涛', '明', '超', '秀英', '华', '慧', '建',
              '文', '玲', '浩', '鑫', '宇', '轩', '子', '思', '雨', '梦']

GRADES = ['一年级', '二年级', '三年级', '四年级', '五年级', '六年级',
          '初一', '初二', '初三', '高一', '高二', '高三']

CLASSES = ['1班', '2班', '3班', '4班', '5班', '6班']

# 学费标准（按年级）
TUITION_FEES = {
    '一年级': 12800, '二年级': 12800, '三年级': 12800,
    '四年级': 10800, '五年级': 10800, '六年级': 10800,
    '初一': 15800, '初二': 15800, '初三': 15800,
    '高一': 18800, '高二': 18800, '高三': 18800
}


def generate_student_name():
    """生成随机学生姓名"""
    return random.choice(FIRST_NAMES) + random.choice(LAST_NAMES) + random.choice(['', random.choice(LAST_NAMES)])


def generate_bank_statements(num_records=200):
    """
    生成银行流水测试数据
    备注格式：年级+班级+学生姓名+学费/住宿费等
    """
    print(f"\n📊 生成银行流水数据 ({num_records}条)")
    
    data = []
    base_date = datetime(2025, 9, 1)
    
    # 生成一部分完全匹配的记录
    matched_count = int(num_records * 0.7)  # 70%可以匹配
    
    for i in range(num_records):
        grade = random.choice(GRADES)
        class_name = random.choice(CLASSES)
        student_name = generate_student_name()
        
        # 交易时间
        days_offset = random.randint(0, 30)
        hours = random.randint(8, 18)
        minutes = random.randint(0, 59)
        transaction_date = base_date + timedelta(days=days_offset, hours=hours, minutes=minutes)
        
        # 金额（基于学费标准，有随机波动）
        base_fee = TUITION_FEES.get(grade, 10000)
        fee_type = random.choice(['学费', '住宿费', '伙食费', '教材费'])
        
        if fee_type == '学费':
            amount = base_fee
        elif fee_type == '住宿费':
            amount = 3000 + random.randint(-200, 200)
        elif fee_type == '伙食费':
            amount = 2500 + random.randint(-100, 100)
        else:
            amount = random.randint(500, 2000)
        
        # 银行流水号
        transaction_id = f"JS{transaction_date.strftime('%Y%m%d')}{random.randint(100000, 999999)}"
        
        # 备注格式（核心：识别学生）
        remark_formats = [
            f"{grade}{class_name}{student_name}{fee_type}",
            f"{student_name} {grade}{class_name} {fee_type}",
            f"{grade}{class_name} {student_name} {fee_type}",
            f"盐外 {student_name} {fee_type}",
            f"{student_name}{fee_type}",
            f"{grade} {student_name} {fee_type}缴费",
        ]
        remark = random.choice(remark_formats)
        
        # 付款人（家长姓名）
        counterparty_name = f"{student_name[0]}{'某' if len(student_name) > 1 else ''}家长"
        
        data.append({
            'transaction_id': transaction_id,
            'transaction_date': transaction_date,
            'amount': amount,
            'counterparty_name': counterparty_name,
            'remark': remark,
            'bank_name': '江苏银行',
            'academic_year': '2025-2026',
            'semester': '秋'
        })
    
    df = pd.DataFrame(data)
    
    # 保存Excel
    output_path = 'assets/test_bank_statements.xlsx'
    df.to_excel(output_path, index=False, sheet_name='银行流水')
    print(f"✅ 银行流水已保存: {output_path}")
    
    return df


def generate_student_roster(num_students=300):
    """生成学生花名册"""
    print(f"\n📋 生成学生花名册 ({num_students}人)")
    
    students = []
    used_names = set()
    
    # 确保每个年级班级都有学生
    for grade in GRADES:
        for class_name in CLASSES:
            # 每班4-8人
            class_size = random.randint(4, 8)
            for _ in range(class_size):
                student_name = generate_student_name()
                while student_name in used_names:
                    student_name = generate_student_name()
                used_names.add(student_name)
                
                student_no = f"2025{random.randint(1000, 9999)}"
                
                # 费用
                tuition = TUITION_FEES.get(grade, 10000)
                accommodation = random.choice([0, 3000])
                meal = random.choice([0, 2500])
                other = random.randint(0, 500)
                
                students.append({
                    'student_no': student_no,
                    'student_name': student_name,
                    'class_name': class_name,
                    'grade': grade,
                    'gender': random.choice(['男', '女']),
                    'tuition_fee': tuition,
                    'accommodation_fee': accommodation,
                    'meal_fee': meal,
                    'other_fee': other,
                    'total_fee': tuition + accommodation + meal + other,
                    'discount_type': random.choice(['无', '教工子女', '品学兼优', '困难家庭', '无']),
                    'discount_amount': random.choice([0, 3000, 2000, 5000]),
                    'academic_year': '2025-2026',
                    'semester': '秋'
                })
    
    df = pd.DataFrame(students[:num_students])
    
    output_path = 'assets/test_student_roster.xlsx'
    df.to_excel(output_path, index=False, sheet_name='学生花名册')
    print(f"✅ 学生花名册已保存: {output_path}")
    
    return df


def generate_pending_records(bank_df, student_df):
    """
    生成待对账记录（三种来源）
    - 支付宝：部分匹配银行流水
    - 系统缴费：部分匹配银行流水
    - POS机：独立记录，不在银行流水中
    """
    print(f"\n💰 生成待对账记录")
    
    pending_records = []
    
    # 取部分学生生成记录
    students = student_df.to_dict('records')
    bank_records = bank_df.to_dict('records')
    
    # ========== 1. 支付宝记录 ==========
    alipay_count = 50
    print(f"  - 支付宝记录: {alipay_count}条")
    
    for i in range(alipay_count):
        student = random.choice(students)
        
        # 部分支付宝记录与银行流水匹配
        is_matched = random.random() < 0.6  # 60%能匹配
        
        if is_matched and bank_records:
            # 从银行流水中找一条匹配
            bank_record = random.choice(bank_records)
            amount = bank_record['amount']
        else:
            # 独立金额
            amount = random.randint(1000, 20000)
        
        # 支付宝交易号
        voucher_no = f"ALI{datetime.now().strftime('%Y%m%d')}{random.randint(100000000, 999999999)}"
        
        pending_records.append({
            'source_type': 'alipay',
            'source_type_name': '支付宝',
            'student_name': student['student_name'],
            'student_no': student.get('student_no', ''),
            'class_name': student['class_name'],
            'grade': student['grade'],
            'amount': amount,
            'payment_time': datetime(2025, 9, random.randint(1, 30), random.randint(8, 18)),
            'fee_type': random.choice(['学费', '住宿费', '伙食费']),
            'voucher_no': voucher_no,
            'voucher_url': f"https://example.com/alipay/{voucher_no}.jpg",
            'voucher_data': json.dumps({
                'trade_no': voucher_no,
                'buyer_account': f"138****{random.randint(1000, 9999)}",
                'seller_account': '盐外财务部'
            }),
            'status': 'pending',
            'academic_year': '2025-2026',
            'semester': '秋'
        })
    
    # ========== 2. 系统缴费记录 ==========
    system_count = 80
    print(f"  - 系统缴费记录: {system_count}条")
    
    for i in range(system_count):
        student = random.choice(students)
        
        # 部分与银行流水匹配
        is_matched = random.random() < 0.7  # 70%能匹配
        
        if is_matched and bank_records:
            bank_record = random.choice(bank_records)
            amount = bank_record['amount']
        else:
            amount = random.randint(1000, 20000)
        
        voucher_no = f"SYS{datetime.now().strftime('%Y%m%d')}{random.randint(100000, 999999)}"
        
        pending_records.append({
            'source_type': 'system',
            'source_type_name': '云谷系统',
            'student_name': student['student_name'],
            'student_no': student.get('student_no', ''),
            'class_name': student['class_name'],
            'grade': student['grade'],
            'amount': amount,
            'payment_time': datetime(2025, 9, random.randint(1, 30), random.randint(8, 18)),
            'fee_type': random.choice(['学费', '住宿费', '伙食费', '教材费']),
            'voucher_no': voucher_no,
            'voucher_url': '',
            'voucher_data': json.dumps({
                'order_no': voucher_no,
                'virtual_account': f"V{random.randint(100000, 999999)}",
                'payment_channel': '银行转账'
            }),
            'status': 'pending',
            'academic_year': '2025-2026',
            'semester': '秋'
        })
    
    # ========== 3. POS机记录 ==========
    pos_count = 30
    print(f"  - POS机记录: {pos_count}条")
    
    for i in range(pos_count):
        student = random.choice(students)
        amount = random.randint(1000, 20000)
        
        voucher_no = f"POS{datetime.now().strftime('%Y%m%d')}{random.randint(100000, 999999)}"
        
        pending_records.append({
            'source_type': 'pos',
            'source_type_name': 'POS刷卡',
            'student_name': student['student_name'],
            'student_no': student.get('student_no', ''),
            'class_name': student['class_name'],
            'grade': student['grade'],
            'amount': amount,
            'payment_time': datetime(2025, 9, random.randint(1, 30), random.randint(8, 18)),
            'fee_type': random.choice(['学费', '住宿费', '伙食费']),
            'voucher_no': voucher_no,
            'voucher_url': '',
            'voucher_data': json.dumps({
                'terminal_id': f"T{random.randint(1000, 9999)}",
                'merchant_no': f"M{random.randint(100000, 999999)}",
                'batch_no': random.randint(1, 100),
                'trace_no': random.randint(100000, 999999),
                'card_no': f"****{random.randint(1000, 9999)}"
            }),
            'status': 'pending',
            'academic_year': '2025-2026',
            'semester': '秋',
            'notes': 'POS机刷卡缴费，需核对小票'
        })
    
    # ========== 4. 现金记录 ==========
    cash_count = 20
    print(f"  - 现金记录: {cash_count}条")
    
    for i in range(cash_count):
        student = random.choice(students)
        amount = random.randint(500, 5000)
        
        voucher_no = f"CASH{datetime.now().strftime('%Y%m%d')}{random.randint(100000, 999999)}"
        
        pending_records.append({
            'source_type': 'cash',
            'source_type_name': '现金缴费',
            'student_name': student['student_name'],
            'student_no': student.get('student_no', ''),
            'class_name': student['class_name'],
            'grade': student['grade'],
            'amount': amount,
            'payment_time': datetime(2025, 9, random.randint(1, 30), random.randint(8, 18)),
            'fee_type': random.choice(['伙食费', '教材费', '其他费用']),
            'voucher_no': voucher_no,
            'voucher_url': '',
            'voucher_data': json.dumps({
                'receipt_no': voucher_no,
                'collector': random.choice(['财务室', '班主任', '后勤部'])
            }),
            'status': 'pending',
            'academic_year': '2025-2026',
            'semester': '秋',
            'notes': '现金缴费，已开具收据'
        })
    
    df = pd.DataFrame(pending_records)
    
    output_path = 'assets/test_pending_records.xlsx'
    df.to_excel(output_path, index=False, sheet_name='待对账记录')
    print(f"✅ 待对账记录已保存: {output_path}")
    
    return df


def main():
    print("=" * 60)
    print("生成对账测试数据")
    print("=" * 60)
    
    # 确保目录存在
    os.makedirs('assets', exist_ok=True)
    
    # 生成银行流水
    bank_df = generate_bank_statements(200)
    
    # 生成学生花名册
    student_df = generate_student_roster(300)
    
    # 生成待对账记录
    pending_df = generate_pending_records(bank_df, student_df)
    
    # 统计
    print("\n" + "=" * 60)
    print("生成数据统计")
    print("=" * 60)
    print(f"银行流水: {len(bank_df)} 条")
    print(f"学生花名册: {len(student_df)} 人")
    print(f"待对账记录: {len(pending_df)} 条")
    print("\n按来源分类:")
    for source, count in pending_df['source_type'].value_counts().items():
        print(f"  - {source}: {count} 条")
    
    print("\n✅ 测试数据生成完成！")
    print("\n文件位置:")
    print("  - assets/test_bank_statements.xlsx (银行流水)")
    print("  - assets/test_student_roster.xlsx (学生花名册)")
    print("  - assets/test_pending_records.xlsx (待对账记录)")


if __name__ == "__main__":
    main()
