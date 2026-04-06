"""
创建测试数据脚本
模拟盐外学校2025-2026学年秋季学期的财务数据
"""
import pandas as pd
import random
from datetime import datetime, timedelta
import os

# 设置随机种子
random.seed(42)

# 常量定义
GRADES = ['一年级', '二年级', '三年级', '四年级', '五年级', '六年级', 
          '初一', '初二', '初三', '高一', '高二', '高三']

CLASSES_PER_GRADE = {
    '一年级': 6, '二年级': 6, '三年级': 6,
    '四年级': 6, '五年级': 6, '六年级': 6,
    '初一': 8, '初二': 8, '初三': 8,
    '高一': 6, '高二': 6, '高三': 6
}

# 姓氏和名字库
SURNAMES = ['王', '李', '张', '刘', '陈', '杨', '黄', '赵', '周', '吴', 
            '徐', '孙', '马', '朱', '胡', '郭', '何', '高', '林', '罗',
            '郑', '梁', '谢', '宋', '唐', '许', '韩', '冯', '邓', '曹']

GIRL_NAMES = ['雨婷', '思琪', '梓萱', '欣怡', '诗涵', '梦瑶', '语嫣', '紫萱', 
              '雨萱', '梓涵', '一诺', '若曦', '雅琪', '思颖', '梦琪', '佳怡',
              '雨晴', '思雨', '梦洁', '雅婷', '晓雯', '思琪', '诗雨', '梦瑶']

BOY_NAMES = ['浩然', '子轩', '梓睿', '浩宇', '俊杰', '明轩', '子墨', '宇轩',
             '梓豪', '浩轩', '铭轩', '子涵', '睿轩', '俊杰', '浩铭', '宇辰',
             '梓轩', '浩天', '明哲', '子豪', '睿杰', '皓轩', '铭宇', '子睿']

# 费用标准
FEE_STANDARDS = {
    '学费': {
        '小学': 8000,
        '初中': 12000,
        '高中': 15000
    },
    '教材': 800,
    '伙食': 2000,
    '住宿': {
        '小学': 2000,
        '初中': 2800,
        '高中': 3000
    }
}

# 学生分类比例
CATEGORY_RATIOS = {
    '一般学生': 0.85,
    '教工子女': 0.05,
    '品学兼优': 0.05,
    '困难家庭': 0.03,
    '东辰府购房': 0.02
}


def get_grade_type(grade):
    """获取年级类型"""
    if grade in ['一年级', '二年级', '三年级', '四年级', '五年级', '六年级']:
        return '小学'
    elif grade in ['初一', '初二', '初三']:
        return '初中'
    else:
        return '高中'


def generate_student_name():
    """生成随机学生姓名"""
    surname = random.choice(SURNAMES)
    if random.random() > 0.5:
        name = random.choice(GIRL_NAMES)
    else:
        name = random.choice(BOY_NAMES)
    return surname + name


def generate_payment_data(num_students=500):
    """生成缴费数据"""
    
    students = []
    student_id = 1
    
    for grade in GRADES:
        num_classes = CLASSES_PER_GRADE[grade]
        grade_type = get_grade_type(grade)
        
        # 每个班级的学生数（随机30-45人）
        students_per_class = random.randint(30, 45)
        
        for class_num in range(1, num_classes + 1):
            class_name = f"{class_num}班"
            
            for _ in range(students_per_class):
                # 确定学生分类
                rand = random.random()
                cumulative = 0
                category = '一般学生'
                
                for cat, ratio in CATEGORY_RATIOS.items():
                    cumulative += ratio
                    if rand < cumulative:
                        category = cat
                        break
                
                # 生成姓名
                name = generate_student_name()
                
                # 计算费用
                tuition = FEE_STANDARDS['学费'][grade_type]
                materials = FEE_STANDARDS['教材']
                meal = FEE_STANDARDS['伙食']
                accommodation = FEE_STANDARDS['住宿'][grade_type]
                
                # 住宿费（随机70%需要住宿）
                needs_accommodation = random.random() > 0.3
                if not needs_accommodation:
                    accommodation = 0
                
                total = tuition + materials + meal + accommodation
                
                # 生成实缴数据
                # 江苏银行（主要渠道）
                jiangsu = 0
                system = 0
                pos = 0
                cash = 0
                nongshang = 0
                
                # 模拟不同的缴费情况
                payment_scenario = random.random()
                
                if payment_scenario < 0.7:  # 70%正常缴费
                    # 随机选择主要缴费渠道
                    channel = random.random()
                    if channel < 0.6:  # 江苏银行
                        jiangsu = total
                    elif channel < 0.8:  # 系统
                        system = total
                    elif channel < 0.9:  # 刷卡
                        pos = total
                    else:  # 现金
                        cash = total
                        
                elif payment_scenario < 0.85:  # 15%部分缴费
                    paid_ratio = random.uniform(0.3, 0.8)
                    paid_amount = total * paid_ratio
                    # 四舍五入到百位
                    paid_amount = round(paid_amount / 100) * 100
                    
                    channel = random.random()
                    if channel < 0.6:
                        jiangsu = paid_amount
                    elif channel < 0.8:
                        system = paid_amount
                    elif channel < 0.9:
                        pos = paid_amount
                    else:
                        cash = paid_amount
                        
                elif payment_scenario < 0.95:  # 10%超额缴费（异常）
                    extra = random.randint(500, 3000)
                    jiangsu = total + extra
                    
                else:  # 5%多渠道缴费
                    split = random.random()
                    jiangsu = total * split
                    jiangsu = round(jiangsu / 100) * 100
                    remaining = total - jiangsu
                    if remaining > 0:
                        cash = remaining
                
                total_paid = jiangsu + system + pos + cash + nongshang
                balance = total - total_paid
                
                # 特殊标记
                special_mark = None
                if category == '东辰府购房':
                    special_mark = '东辰府购房'
                elif category != '一般学生':
                    special_mark = category
                
                students.append({
                    '日期': special_mark if special_mark else '',
                    '年级': grade,
                    '班级': class_name,
                    '姓名': name,
                    '学费': tuition,
                    '教材': materials,
                    '伙食': meal,
                    '住宿': accommodation,
                    '合计': total,
                    '江苏': jiangsu if jiangsu > 0 else None,
                    '系统': system if system > 0 else None,
                    '刷卡': pos if pos > 0 else None,
                    '现金': cash if cash > 0 else None,
                    '农商行': nongshang if nongshang > 0 else None,
                    '备注': category if category != '一般学生' else None
                })
                
                student_id += 1
    
    return pd.DataFrame(students)


def generate_bank_transactions(students_df, num_transactions=100):
    """生成银行流水数据"""
    
    transactions = []
    
    # 选择部分学生生成银行流水
    sample_students = students_df[students_df['江苏'].notna()].sample(
        min(num_transactions, len(students_df[students_df['江苏'].notna()]))
    )
    
    for idx, student in sample_students.iterrows():
        amount = student['江苏']
        
        # 生成交易时间（开学前后1个月）
        base_date = datetime(2025, 9, 1)
        random_days = random.randint(-15, 30)
        random_hours = random.randint(8, 18)
        random_minutes = random.randint(0, 59)
        
        transaction_time = base_date + timedelta(days=random_days, 
                                                  hours=random_hours, 
                                                  minutes=random_minutes)
        
        # 生成交易流水号
        transaction_id = f"JS{transaction_time.strftime('%Y%m%d%H%M%S')}{random.randint(1000, 9999)}"
        
        transactions.append({
            'transaction_id': transaction_id,
            'transaction_date': transaction_time.strftime('%Y-%m-%d %H:%M:%S'),
            'amount': amount,
            'student_name': student['姓名'],
            'grade': student['年级'],
            'class_name': student['班级'],
            'channel': '江苏银行',
            'remark': f"{student['年级']}{student['班级']}{student['姓名']}学费"
        })
    
    return pd.DataFrame(transactions)


def main():
    """主函数"""
    print("📊 开始生成测试数据...")
    
    # 生成学生缴费数据
    print("生成学生花名册...")
    students_df = generate_payment_data(num_students=500)
    
    # 生成银行流水
    print("生成银行流水...")
    bank_df = generate_bank_transactions(students_df, num_transactions=100)
    
    # 保存到Excel
    output_dir = 'assets'
    os.makedirs(output_dir, exist_ok=True)
    
    # 保存花名册
    roster_path = os.path.join(output_dir, '测试花名册_2025秋季.xlsx')
    with pd.ExcelWriter(roster_path, engine='openpyxl') as writer:
        students_df.to_excel(writer, sheet_name='秋', index=False)
    
    # 保存银行流水
    bank_path = os.path.join(output_dir, '测试银行流水_2025秋季.xlsx')
    bank_df.to_excel(bank_path, index=False)
    
    print(f"\n✅ 测试数据生成完成！")
    print(f"\n📁 文件路径:")
    print(f"  - 花名册: {roster_path}")
    print(f"  - 银行流水: {bank_path}")
    
    # 统计信息
    print(f"\n📊 数据统计:")
    print(f"  - 学生总数: {len(students_df)}")
    print(f"  - 银行流水: {len(bank_df)}")
    print(f"  - 应收总额: ¥{students_df['合计'].sum():,.2f}")
    print(f"  - 实缴总额: ¥{students_df[['江苏', '系统', '刷卡', '现金']].sum().sum():,.2f}")
    
    # 欠费统计
    students_df['实缴合计'] = students_df[['江苏', '系统', '刷卡', '现金']].sum(axis=1)
    students_df['差额'] = students_df['合计'] - students_df['实缴合计']
    
    unpaid_count = len(students_df[students_df['差额'] > 0])
    overpaid_count = len(students_df[students_df['差额'] < 0])
    settled_count = len(students_df[students_df['差额'] == 0])
    
    print(f"\n💡 缴费状态:")
    print(f"  - 已结清: {settled_count}人")
    print(f"  - 欠费: {unpaid_count}人")
    print(f"  - 超缴: {overpaid_count}人")
    
    # 学生分类统计
    print(f"\n👥 学生分类:")
    category_counts = students_df['备注'].value_counts()
    print(f"  - 一般学生: {len(students_df) - category_counts.sum()}人")
    for cat, count in category_counts.items():
        print(f"  - {cat}: {count}人")
    
    return students_df, bank_df


if __name__ == '__main__':
    students_df, bank_df = main()
