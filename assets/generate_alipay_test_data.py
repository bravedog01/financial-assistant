"""
支付宝缴费智能识别测试数据集

模拟用户上传的支付宝电子凭证，测试Agent的自动识别和匹配能力
"""
import pandas as pd
from datetime import datetime, timedelta
import random

# 生成模拟支付宝转账记录
def generate_alipay_records():
    """生成模拟的支付宝转账记录"""
    students = [
        {"姓名": "郭涛", "年级": "高一", "班级": "1班", "学部": "高中"},
        {"姓名": "许静", "年级": "二年级", "班级": "1班", "学部": "小学"},
        {"姓名": "李静", "年级": "高二", "班级": "1班", "学部": "高中"},
        {"姓名": "傅艳", "年级": "二年级", "班级": "1班", "学部": "小学"},
        {"姓名": "高志强", "年级": "高三", "班级": "4班", "学部": "高中"},
        {"姓名": "徐海燕", "年级": "高二", "班级": "1班", "学部": "高中"},
        {"姓名": "朱刚", "年级": "初二", "班级": "2班", "学部": "初中"},
        {"姓名": "赵桂英", "年级": "一年级", "班级": "4班", "学部": "小学"},
        {"姓名": "张博", "年级": "初三", "班级": "3班", "学部": "初中"},
        {"姓名": "萧秀英", "年级": "六年级", "班级": "2班", "学部": "小学"},
    ]
    
    records = []
    base_date = datetime(2025, 9, 10)
    
    for i, student in enumerate(students):
        # 生成1-2笔转账
        num_transfers = random.randint(1, 2)
        for j in range(num_transfers):
            trans_date = base_date + timedelta(days=i*2 + j*3)
            # 金额可能是全额或部分
            amount = random.choice([23000, 17700, 8300, 11500, 5750, 20000, 10000])
            
            record = {
                "交易单号": f"202509{str(1000000 + i*100 + j*10 + 1).zfill(10)}",
                "交易时间": trans_date.strftime("%Y-%m-%d %H:%M:%S"),
                "交易金额": amount,
                "支付渠道": "支付宝",
                "交易状态": "交易成功",
                "备注": f"{student['年级']}{student['班级']}{student['姓名']}学费",
            }
            records.append(record)
    
    return pd.DataFrame(records)

# 生成测试数据集
alipay_df = generate_alipay_records()

# 保存为Excel
output_path = "/workspace/projects/assets/支付宝缴费测试数据.xlsx"
alipay_df.to_excel(output_path, index=False)

print("✅ 支付宝缴费测试数据已生成")
print(f"📁 文件路径: {output_path}")
print(f"📊 记录数: {len(alipay_df)}")
print("\n数据预览:")
print(alipay_df.to_string())

# 同时生成一个包含"不规范备注"的测试集（测试Agent的模糊匹配能力）
def generate_messy_records():
    """生成备注不规范的转账记录（模拟人工录入可能出错的情况）"""
    students = [
        {"姓名": "王明", "年级": "高一", "班级": "2班"},
        {"姓名": "李华", "年级": "初二", "班级": "1班"},
        {"姓名": "张伟", "年级": "三年级", "班级": "3班"},
        {"姓名": "刘芳", "年级": "高二", "班级": "1班"},
        {"姓名": "陈军", "年级": "初一", "班级": "2班"},
    ]
    
    records = []
    base_date = datetime(2025, 9, 15)
    
    # 备注格式多变，模拟真实场景
    remark_templates = [
        "{name}学费",           # 王明学费
        "{grade}{class} {name}",  # 高一2班 王明
        "{name} 缴费",         # 王明 缴费
        "{grade} {name}",       # 高一 王明
        "学费{name}",           # 学费王明
        "{class}{name}",        # 2班王明
        "{name}的学费",         # 王明的学费
        "{name}2025秋",         # 王明2025秋
    ]
    
    for i, student in enumerate(students):
        trans_date = base_date + timedelta(days=i*2)
        amount = random.choice([23000, 17700, 8300, 11500])
        
        template = random.choice(remark_templates)
        remark = template.format(
            name=student['姓名'],
            grade=student['年级'],
            class_name=student['班级'],
            class_=student['班级']
        )
        
        record = {
            "交易单号": f"202509{str(2000000 + i*100 + 1).zfill(10)}",
            "交易时间": trans_date.strftime("%Y-%m-%d %H:%M:%S"),
            "交易金额": amount,
            "支付渠道": "支付宝",
            "交易状态": "交易成功",
            "备注": remark,
        }
        records.append(record)
    
    return pd.DataFrame(records)

messy_df = generate_messy_records()
messy_output = "/workspace/projects/assets/支付宝缴费不规范备注测试.xlsx"
messy_df.to_excel(messy_output, index=False)

print(f"\n✅ 不规范备注测试数据已生成")
print(f"📁 文件路径: {messy_output}")
print(f"📊 记录数: {len(messy_df)}")
print("\n数据预览（展示备注格式多样）:")
print(messy_df[['交易单号', '交易金额', '备注']].to_string())
