#!/usr/bin/env python3
"""
生成对账测试数据文件
生成两种文件：
1. 银行流水文件（多银行）
2. 学生缴费对账表（汇总表）
"""
import pandas as pd
import random
from datetime import datetime, timedelta
import os

# 设置输出目录
OUTPUT_DIR = "assets"

# ============================================
# 基础数据配置
# ============================================

# 年级和班级配置
GRADES = ['一年级', '二年级', '三年级', '四年级', '五年级', '六年级', '初一', '初二', '初三']
CLASSES_PER_GRADE = 1  # 每个年级1个班
STUDENTS_PER_CLASS = 10  # 每班10人

# 费用类型和标准金额（按年级区分）
FEE_STANDARDS = {
    '一年级': {'学费': 10000, '教材': 500, '伙食': 2000, '住宿': 0},
    '二年级': {'学费': 10000, '教材': 500, '伙食': 2000, '住宿': 0},
    '三年级': {'学费': 10000, '教材': 600, '伙食': 2200, '住宿': 0},
    '四年级': {'学费': 10000, '教材': 600, '伙食': 2200, '住宿': 0},
    '五年级': {'学费': 10000, '教材': 700, '伙食': 2400, '住宿': 0},
    '六年级': {'学费': 10000, '教材': 700, '伙食': 2400, '住宿': 0},
    '初一': {'学费': 12000, '教材': 800, '伙食': 2600, '住宿': 2000},
    '初二': {'学费': 12000, '教材': 800, '伙食': 2600, '住宿': 2000},
    '初三': {'学费': 12000, '教材': 1000, '伙食': 2800, '住宿': 2000},
}

# 常见姓氏
SURNAMES = ['张', '王', '李', '刘', '陈', '杨', '黄', '赵', '吴', '周', 
            '徐', '孙', '马', '朱', '胡', '郭', '何', '林', '罗', '高',
            '郑', '梁', '谢', '宋', '唐', '许', '邓', '冯', '韩', '曹']

# 常见名字
GIVEN_NAMES = ['伟', '芳', '娜', '敏', '静', '丽', '强', '磊', '军', '洋',
               '勇', '艳', '杰', '涛', '明', '超', '秀', '霞', '平', '刚',
               '华', '飞', '鹏', '辉', '健', '波', '宇', '浩', '凯', '峰',
               '思', '雨', '欣', '怡', '婷', '萱', '睿', '博', '轩', '然',
               '晓明', '建国', '秀英', '玉兰', '志强', '海燕', '国强', '小红']


def generate_student_data():
    """生成学生基础数据和缴费情况"""
    students = []
    student_id = 10001
    
    for grade in GRADES:
        fee_std = FEE_STANDARDS[grade]
        for class_num in range(1, CLASSES_PER_GRADE + 1):
            class_name = f"{class_num}班"
            
            for _ in range(STUDENTS_PER_CLASS):
                # 生成学生姓名
                surname = random.choice(SURNAMES)
                given_name = random.choice(GIVEN_NAMES)
                if len(given_name) == 1 and random.random() > 0.5:
                    given_name += random.choice(GIVEN_NAMES)
                student_name = surname + given_name
                
                # 应缴金额（标准金额 + 小幅浮动）
                xuefei = fee_std['学费']
                jiaocai = fee_std['教材'] + random.randint(-50, 50)
                huoshi = fee_std['伙食'] + random.randint(-100, 100)
                zhusu = fee_std['住宿']
                
                # 初中可能有住宿费
                if grade in ['初一', '初二', '初三'] and random.random() > 0.3:
                    zhusu = fee_std['住宿']
                else:
                    zhusu = 0
                
                heji = xuefei + jiaocai + huoshi + zhusu
                
                # 生成缴费日期（9月1日-9月30日）
                base_date = datetime(2025, 9, 1)
                days_offset = random.randint(0, 29)
                payment_date = base_date + timedelta(days=days_offset)
                
                # 决定各渠道缴费金额（模拟真实情况）
                # 策略：随机分配到各渠道，但保证总额匹配或接近
                
                remaining = heji
                xitong = 0  # 云谷系统
                jiangsu = 0  # 江苏银行
                shuaka = 0   # 刷卡
                xianjin = 0  # 现金
                nongshang = 0  # 农商行
                
                # 随机选择主要缴费渠道
                main_channel = random.choices(
                    ['系统', '江苏银行', '刷卡', '现金', '农商行'],
                    weights=[0.35, 0.25, 0.15, 0.05, 0.20]
                )[0]
                
                # 部分学生可能通过多渠道缴费
                use_multi_channel = random.random() < 0.15
                
                if use_multi_channel:
                    # 多渠道缴费
                    channels = random.sample(['系统', '江苏银行', '刷卡', '现金', '农商行'], 2)
                    split_ratio = random.uniform(0.3, 0.7)
                    
                    for i, ch in enumerate(channels):
                        if i == 0:
                            amount = int(heji * split_ratio)
                        else:
                            amount = heji - int(heji * split_ratio)
                        
                        if ch == '系统':
                            xitong = amount
                        elif ch == '江苏银行':
                            jiangsu = amount
                        elif ch == '刷卡':
                            shuaka = amount
                        elif ch == '现金':
                            xianjin = amount
                        elif ch == '农商行':
                            nongshang = amount
                else:
                    # 单渠道缴费
                    if main_channel == '系统':
                        xitong = heji
                    elif main_channel == '江苏银行':
                        jiangsu = heji
                    elif main_channel == '刷卡':
                        shuaka = heji
                    elif main_channel == '现金':
                        xianjin = heji
                    elif main_channel == '农商行':
                        nongshang = heji
                
                # 模拟部分未缴清的情况（约5%）
                if random.random() < 0.05:
                    # 少缴
                    shortage = random.randint(100, 500)
                    if xitong > 0:
                        xitong = max(0, xitong - shortage)
                    elif jiangsu > 0:
                        jiangsu = max(0, jiangsu - shortage)
                    elif shuaka > 0:
                        shuaka = max(0, shuaka - shortage)
                
                # 模拟多缴的情况（约2%）
                if random.random() < 0.02:
                    extra = random.randint(50, 200)
                    if xitong > 0:
                        xitong += extra
                    elif jiangsu > 0:
                        jiangsu += extra
                
                students.append({
                    '日期': payment_date.strftime('%Y-%m-%d'),
                    '年级': grade,
                    '班级': class_name,
                    '姓名': student_name,
                    '学费': xuefei,
                    '教材': jiaocai,
                    '伙食': huoshi,
                    '住宿': zhusu,
                    '合计': heji,
                    '系统': xitong,
                    '江苏银行': jiangsu,
                    '刷卡': shuaka,
                    '现金': xianjin,
                    '农商行': nongshang,
                    '学号': f'S{student_id}'
                })
                student_id += 1
    
    return pd.DataFrame(students)


def generate_bank_statements(students_df):
    """生成银行流水文件（江苏银行 + 农商行）"""
    bank_records = []
    transaction_id_base = 10000000
    
    # 江苏银行流水
    jiangsu_students = students_df[students_df['江苏银行'] > 0]
    for _, row in jiangsu_students.iterrows():
        amount = row['江苏银行']
        
        # 生成交易时间
        base_date = datetime.strptime(row['日期'], '%Y-%m-%d')
        hours = random.randint(8, 17)
        minutes = random.randint(0, 59)
        trans_date = base_date.replace(hour=hours, minute=minutes)
        
        # 生成备注
        remark = f"{row['年级']}{row['班级']}{row['姓名']}学费"
        if random.random() < 0.3:
            remark = random.choice([
                remark,
                f"{row['姓名']} {row['年级']}{row['班级']} 学费",
                f"盐外 {row['姓名']} 缴费",
                remark + "缴费"
            ])
        
        bank_records.append({
            '交易日期': trans_date.strftime('%Y-%m-%d %H:%M:%S'),
            '银行': '江苏银行',
            '交易流水号': f'JS{trans_date.strftime("%Y%m%d")}{transaction_id_base % 100000:06d}',
            '收入金额': amount,
            '对方户名': f"{row['姓名'][0]}某家长",
            '摘要': remark,
            '备注': remark,
            '学生姓名': row['姓名'],
            '年级': row['年级'],
            '班级': row['班级'],
            '学年': '2025-2026',
            '学期': '秋'
        })
        transaction_id_base += 1
    
    # 农商行流水
    nongshang_students = students_df[students_df['农商行'] > 0]
    for _, row in nongshang_students.iterrows():
        amount = row['农商行']
        
        base_date = datetime.strptime(row['日期'], '%Y-%m-%d')
        hours = random.randint(8, 17)
        minutes = random.randint(0, 59)
        trans_date = base_date.replace(hour=hours, minute=minutes)
        
        remark = f"{row['年级']}{row['班级']}{row['姓名']}学费"
        
        bank_records.append({
            '交易日期': trans_date.strftime('%Y-%m-%d %H:%M:%S'),
            '银行': '农商行',
            '交易流水号': f'NS{trans_date.strftime("%Y%m%d")}{transaction_id_base % 100000:06d}',
            '收入金额': amount,
            '对方户名': f"{row['姓名'][0]}某家长",
            '摘要': remark,
            '备注': remark,
            '学生姓名': row['姓名'],
            '年级': row['年级'],
            '班级': row['班级'],
            '学年': '2025-2026',
            '学期': '秋'
        })
        transaction_id_base += 1
    
    # 添加一些无法识别的流水（备注不规范）
    for _ in range(30):
        days_offset = random.randint(0, 29)
        trans_date = datetime(2025, 9, 1) + timedelta(days=days_offset)
        amount = random.choice([2000, 5000, 8000, 10000, 12000, 15000])
        
        bank_records.append({
            '交易日期': trans_date.strftime('%Y-%m-%d %H:%M:%S'),
            '银行': random.choice(['江苏银行', '农商行']),
            '交易流水号': f'{random.choice(["JS", "NS"])}{trans_date.strftime("%Y%m%d")}{transaction_id_base % 100000:06d}',
            '收入金额': amount,
            '对方户名': '缴费家长',
            '摘要': random.choice(['学费', '秋季缴费', '盐外缴费', '孩子学费', '缴费', '']),
            '备注': random.choice(['学费', '秋季缴费', '盐外缴费', '孩子学费', '缴费', '']),
            '学生姓名': '',
            '年级': '',
            '班级': '',
            '学年': '2025-2026',
            '学期': '秋'
        })
        transaction_id_base += 1
    
    df = pd.DataFrame(bank_records)
    df = df.sort_values('交易日期').reset_index(drop=True)
    return df


def calculate_summary(students_df):
    """计算汇总统计"""
    summary = {
        '学生总数': len(students_df),
        '应缴学费总额': students_df['学费'].sum(),
        '应缴教材总额': students_df['教材'].sum(),
        '应缴伙食总额': students_df['伙食'].sum(),
        '应缴住宿总额': students_df['住宿'].sum(),
        '应缴合计总额': students_df['合计'].sum(),
        '系统缴费总额': students_df['系统'].sum(),
        '江苏银行总额': students_df['江苏银行'].sum(),
        '刷卡总额': students_df['刷卡'].sum(),
        '现金总额': students_df['现金'].sum(),
        '农商行总额': students_df['农商行'].sum(),
    }
    summary['已缴总额'] = summary['系统缴费总额'] + summary['江苏银行总额'] + \
                          summary['刷卡总额'] + summary['现金总额'] + summary['农商行总额']
    summary['差额'] = summary['应缴合计总额'] - summary['已缴总额']
    return summary


def main():
    """主函数"""
    print("=" * 70)
    print("生成对账测试数据文件")
    print("=" * 70)
    
    # 确保输出目录存在
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    # 1. 生成学生缴费数据
    print("\n📊 生成学生缴费对账表...")
    students_df = generate_student_data()
    
    # 2. 生成银行流水
    print("🏦 生成银行流水文件...")
    bank_df = generate_bank_statements(students_df)
    
    # 3. 保存文件
    students_file = os.path.join(OUTPUT_DIR, '学生缴费对账表.xlsx')
    bank_file = os.path.join(OUTPUT_DIR, '银行流水_2025秋季.xlsx')
    
    students_df.to_excel(students_file, index=False)
    bank_df.to_excel(bank_file, index=False)
    
    print(f"   ✅ 学生缴费对账表: {students_file}")
    print(f"   ✅ 银行流水文件: {bank_file}")
    
    # 4. 计算汇总
    summary = calculate_summary(students_df)
    
    # 5. 输出统计
    print("\n" + "=" * 70)
    print("📊 数据统计汇总")
    print("=" * 70)
    
    print(f"""
【学生信息】
  学生总数: {summary['学生总数']:,} 人

【应缴费用】
  学费总额: ¥{summary['应缴学费总额']:,.0f}
  教材总额: ¥{summary['应缴教材总额']:,.0f}
  伙食总额: ¥{summary['应缴伙食总额']:,.0f}
  住宿总额: ¥{summary['应缴住宿总额']:,.0f}
  ─────────────────────
  应缴合计: ¥{summary['应缴合计总额']:,.0f}

【各渠道缴费】
  云谷系统: ¥{summary['系统缴费总额']:,.0f}
  江苏银行: ¥{summary['江苏银行总额']:,.0f}
  农商行:   ¥{summary['农商行总额']:,.0f}
  刷卡POS: ¥{summary['刷卡总额']:,.0f}
  现金:     ¥{summary['现金总额']:,.0f}
  ─────────────────────
  已缴合计: ¥{summary['已缴总额']:,.0f}
  
【对账差额】
  差额: ¥{summary['差额']:,.0f} ({'多缴' if summary['差额'] < 0 else '少缴' if summary['差额'] > 0 else '平衡'})

【银行流水统计】
  江苏银行流水: {len(bank_df[bank_df['银行'] == '江苏银行']):,} 笔
  农商行流水:   {len(bank_df[bank_df['银行'] == '农商行']):,} 笔
  无法识别流水: {len(bank_df[bank_df['学生姓名'] == '']):,} 笔
""")
    
    # 6. 显示表格样例
    print("=" * 70)
    print("📋 学生缴费对账表样例（前10行）")
    print("=" * 70)
    display_cols = ['日期', '年级', '班级', '姓名', '学费', '教材', '伙食', '住宿', '合计', '系统', '江苏银行', '刷卡', '现金', '农商行']
    print(students_df[display_cols].head(10).to_string(index=False))
    
    print("\n" + "=" * 70)
    print("📋 银行流水样例（前10行）")
    print("=" * 70)
    print(bank_df[['交易日期', '银行', '收入金额', '对方户名', '备注']].head(10).to_string(index=False))
    
    return students_df, bank_df


if __name__ == '__main__':
    main()
