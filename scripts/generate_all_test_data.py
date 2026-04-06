"""
测试数据生成脚本
生成花名册、银行流水、支出记录等测试数据
"""
import os
import sys
import random
from datetime import datetime, timedelta
import json

# 添加项目路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from storage.database.supabase_client import get_supabase_client


def generate_student_roster():
    """生成学生花名册测试数据"""
    print("📝 生成学生花名册数据...")
    
    client = get_supabase_client()
    
    # 清空现有数据
    client.table('payment_roster').delete().neq('id', 0).execute()
    
    # 年级和班级配置
    grades = ['一年级', '二年级', '三年级', '四年级', '五年级', '六年级', '七年级', '八年级', '九年级']
    classes_per_grade = 4
    
    # 学费标准
    tuition_standard = {
        '一年级': 8000, '二年级': 8000, '三年级': 8000,
        '四年级': 8500, '五年级': 8500, '六年级': 8500,
        '七年级': 10000, '八年级': 10000, '九年级': 10000
    }
    
    # 姓氏和名字库
    surnames = ['张', '李', '王', '刘', '陈', '杨', '黄', '赵', '周', '吴', '徐', '孙', '马', '朱', '胡', '郭', '何', '林', '高', '罗']
    given_names = ['伟', '芳', '娜', '敏', '静', '丽', '强', '磊', '洋', '艳', '勇', '军', '杰', '娟', '涛', '明', '超', '秀英', '华', '慧']
    
    records = []
    student_no = 2025001
    
    for grade in grades:
        for class_num in range(1, classes_per_grade + 1):
            class_name = f"{grade}{class_num}班"
            
            # 每班35-45人
            students_count = random.randint(35, 45)
            
            for _ in range(students_count):
                # 基本信息
                surname = random.choice(surnames)
                given_name = random.choice(given_names)
                student_name = f"{surname}{given_name}"
                
                # 应收金额
                tuition = tuition_standard[grade]
                textbook = random.randint(300, 500)
                meal = random.randint(1500, 2000)
                accommodation = random.choice([0, 2000])  # 部分学生住宿
                
                total_receivable = tuition + textbook + meal + accommodation
                
                # 实缴金额（模拟不同缴费情况）
                # 情况1: 已全额缴纳
                # 情况2: 部分缴纳
                # 情况3: 未缴纳
                
                payment_status = random.choices(
                    ['full', 'partial', 'none'],
                    weights=[0.7, 0.2, 0.1]
                )[0]
                
                if payment_status == 'full':
                    # 已全额缴纳，随机分配渠道
                    jiangsu = random.choice([total_receivable, total_receivable * random.randint(3, 5) // 5])
                    system = total_receivable - jiangsu
                    pos = 0
                    cash = 0
                elif payment_status == 'partial':
                    # 部分缴纳
                    paid_amount = int(total_receivable * random.randint(2, 5) / 10)
                    jiangsu = random.choice([paid_amount, 0])
                    system = paid_amount - jiangsu if jiangsu > 0 else paid_amount
                    pos = 0
                    cash = 0
                else:
                    # 未缴纳
                    jiangsu = 0
                    system = 0
                    pos = 0
                    cash = 0
                
                # 特殊标记（教工子女、东辰府购房等）
                special_mark = random.choices(
                    ['', '教工子女', '东辰府购房'],
                    weights=[0.9, 0.07, 0.03]
                )[0]
                
                # 减免金额
                discount = 0
                if special_mark == '教工子女':
                    discount = 3000
                elif special_mark == '东辰府购房':
                    discount = 2000
                
                total_paid = jiangsu + system + pos + cash
                balance = total_receivable - discount - total_paid
                
                record = {
                    'student_no': f"S{student_no}",
                    'student_name': student_name,
                    'grade': grade,
                    'class_name': class_name,
                    'tuition_receivable': tuition,
                    'materials_receivable': textbook,
                    'meal_receivable': meal,
                    'accommodation_receivable': accommodation,
                    'total_receivable': total_receivable,
                    'jiangsu_paid': jiangsu,
                    'system_paid': system,
                    'pos_paid': pos,
                    'cash_paid': cash,
                    'total_paid': total_paid,
                    'discount_amount': discount,
                    'balance': balance,
                    'special_mark': special_mark,
                    'academic_year': '2025-2026',
                    'semester': '秋',
                    'payment_status': '已结清' if balance <= 0 else '欠费' if balance > 0 else '超缴'
                }
                
                records.append(record)
                student_no += 1
    
    # 批量插入
    batch_size = 100
    for i in range(0, len(records), batch_size):
        batch = records[i:i+batch_size]
        client.table('payment_roster').insert(batch).execute()
        print(f"  已插入 {i+len(batch)}/{len(records)} 条记录")
    
    print(f"✅ 花名册生成完成，共 {len(records)} 名学生")
    return len(records)


def generate_bank_transactions():
    """生成银行流水测试数据"""
    print("\n💰 生成银行流水数据...")
    
    client = get_supabase_client()
    
    # 清空现有数据
    client.table('bank_transactions').delete().neq('id', 0).execute()
    
    # 获取花名册中学生姓名
    roster = client.table('payment_roster').select('student_name, total_paid').execute()
    students = [(s['student_name'], s['total_paid']) for s in roster.data if s['total_paid'] > 0]
    
    records = []
    transaction_id = 1000001
    
    # 生成近30天的银行流水
    base_date = datetime.now()
    
    for student_name, amount in students:
        if amount <= 0:
            continue
        
        # 随机生成1-3条流水记录
        flow_count = random.randint(1, 2)
        remaining = amount
        
        for i in range(flow_count):
            # 随机日期（最近30天内）
            days_ago = random.randint(1, 30)
            trans_date = (base_date - timedelta(days=days_ago)).strftime('%Y-%m-%d')
            
            # 随机金额
            if i == flow_count - 1:
                flow_amount = remaining
            else:
                flow_amount = round(remaining * random.uniform(0.3, 0.7), 2)
                remaining -= flow_amount
            
            # 银行类型
            bank_type = random.choice(['江苏银行', '农商行'])
            
            record = {
                'transaction_id': f"T{transaction_id}",
                'transaction_date': trans_date,
                'amount': flow_amount,
                'counterparty_name': student_name,
                'counterparty_bank': bank_type,
                'summary': f"学费缴纳 - {student_name}",
                'academic_year': '2025-2026',
                'match_status': '待匹配'
            }
            
            records.append(record)
            transaction_id += 1
    
    # 批量插入
    batch_size = 100
    for i in range(0, len(records), batch_size):
        batch = records[i:i+batch_size]
        client.table('bank_transactions').insert(batch).execute()
        print(f"  已插入 {i+len(batch)}/{len(records)} 条记录")
    
    print(f"✅ 银行流水生成完成，共 {len(records)} 条记录")
    return len(records)


def generate_expenses():
    """生成支出记录测试数据"""
    print("\n💵 生成支出记录数据...")
    
    client = get_supabase_client()
    
    # 清空现有数据
    client.table('expenses').delete().neq('id', 0).execute()
    
    # 支出类别和对应的供应商
    categories = {
        '食堂采购': ['天天鲜蔬菜批发', '众品肉类供应商', '粮油批发中心', '水产批发市场'],
        '办公支出': ['办公用品超市', '文具批发店', '打印耗材专店'],
        '水电费用': ['自来水公司', '供电局', '燃气公司'],
        '设备采购': ['教学设备公司', '电脑城', '办公家具店'],
        '维修维护': ['物业维修队', '空调维修中心', '水电维修部'],
        '人员费用': ['劳务公司', '保洁公司'],
        '教学支出': ['教材书店', '实验器材店', '体育用品店'],
        '其他支出': ['杂项支出']
    }
    
    # 支出部门
    departments = ['财务处', '总务处', '教务处', '食堂', '后勤部', '办公室']
    
    # 支付方式
    payment_methods = ['银行转账', '现金', 'POS刷卡']
    
    # 审批人
    approvers = ['王主任', '李处长', '张校长', '陈主任']
    
    records = []
    
    # 生成近60天的支出记录
    base_date = datetime.now()
    
    for days_ago in range(60):
        expense_date = (base_date - timedelta(days=days_ago)).strftime('%Y-%m-%d')
        
        # 每天3-8笔支出
        daily_expenses = random.randint(3, 8)
        
        for _ in range(daily_expenses):
            category = random.choice(list(categories.keys()))
            vendor = random.choice(categories[category])
            
            # 根据类别设置金额范围
            if category == '食堂采购':
                amount = random.randint(2000, 15000)
            elif category == '设备采购':
                amount = random.randint(5000, 50000)
            elif category == '水电费用':
                amount = random.randint(5000, 20000)
            elif category == '人员费用':
                amount = random.randint(3000, 10000)
            else:
                amount = random.randint(500, 5000)
            
            # 生成描述
            descriptions = {
                '食堂采购': ['食材采购', '粮油采购', '蔬菜采购', '肉类采购', '调料采购'],
                '办公支出': ['办公用品采购', '打印耗材采购', '文具采购', '纸张采购'],
                '水电费用': ['电费缴纳', '水费缴纳', '燃气费缴纳'],
                '设备采购': ['教学设备采购', '办公设备采购', '电脑采购', '投影仪采购'],
                '维修维护': ['设备维修', '设施维修', '空调维修', '水电维修'],
                '人员费用': ['临时工工资', '保洁费', '专家讲座费'],
                '教学支出': ['教材采购', '实验器材采购', '体育器材采购'],
                '其他支出': ['其他杂项支出']
            }
            
            description = random.choice(descriptions[category])
            
            record = {
                'category': category,
                'amount': amount,
                'description': description,
                'expense_date': expense_date,
                'department': random.choice(departments),
                'payment_method': random.choice(payment_methods),
                'vendor': vendor,
                'invoice_no': f"INV{random.randint(100000, 999999)}",
                'approver': random.choice(approvers),
                'status': '已支付'
            }
            
            records.append(record)
    
    # 批量插入
    batch_size = 100
    for i in range(0, len(records), batch_size):
        batch = records[i:i+batch_size]
        client.table('expenses').insert(batch).execute()
        print(f"  已插入 {i+len(batch)}/{len(records)} 条记录")
    
    print(f"✅ 支出记录生成完成，共 {len(records)} 条记录")
    
    # 统计信息
    total_amount = sum(r['amount'] for r in records)
    print(f"   总支出金额: ¥{total_amount:,.2f}")
    
    return len(records)


def main():
    """主函数"""
    print("=" * 60)
    print("🔄 开始生成测试数据...")
    print("=" * 60)
    
    try:
        # 1. 生成花名册
        roster_count = generate_student_roster()
        
        # 2. 生成银行流水
        bank_count = generate_bank_transactions()
        
        # 3. 生成支出记录
        expense_count = generate_expenses()
        
        print("\n" + "=" * 60)
        print("✅ 测试数据生成完成！")
        print("=" * 60)
        print(f"  - 花名册: {roster_count} 名学生")
        print(f"  - 银行流水: {bank_count} 条记录")
        print(f"  - 支出记录: {expense_count} 条记录")
        print("=" * 60)
        
        return {
            'status': 'success',
            'roster_count': roster_count,
            'bank_count': bank_count,
            'expense_count': expense_count
        }
        
    except Exception as e:
        print(f"\n❌ 错误: {str(e)}")
        import traceback
        traceback.print_exc()
        return {
            'status': 'error',
            'message': str(e)
        }


if __name__ == "__main__":
    result = main()
    print(json.dumps(result, ensure_ascii=False, indent=2))
