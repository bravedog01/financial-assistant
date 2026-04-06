"""
导入Demo数据到数据库
"""
import sys
import os
sys.path.insert(0, os.path.join(os.getenv('COZE_WORKSPACE_PATH', '/workspace/projects'), 'src'))

import json
import pandas as pd
from storage.database.supabase_client import get_supabase_client

def import_students():
    """导入学生信息"""
    print("📥 开始导入学生信息...")
    
    client = get_supabase_client()
    
    # 读取SQL文件并解析INSERT语句
    with open('assets/demo_students_information.sql', 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 解析INSERT语句
    import re
    pattern = r"INSERT INTO `students` VALUES \('(\d+)', '([^']+)', '([^']*)', '([^']+)', '([^']+)', '([^']+)', (\d+), '([^']*)', '([^']+)', '([^']+)'\);"
    matches = re.findall(pattern, content)
    
    students = []
    for match in matches:
        students.append({
            'id': match[0],
            'name': match[1],
            'avatar': match[2] if match[2] else None,
            'class_name': match[3],
            'grade': match[4],
            'gender': match[5],
            'age': int(match[6]) if match[6] else None,
            'contact': match[7] if match[7] else None
        })
    
    print(f"📊 解析到 {len(students)} 条学生记录")
    
    # 批量插入
    batch_size = 50
    for i in range(0, len(students), batch_size):
        batch = students[i:i+batch_size]
        try:
            response = client.table('students').insert(batch).execute()
            print(f"✅ 已导入第 {i+1}-{i+len(batch)} 条记录")
        except Exception as e:
            print(f"❌ 导入失败: {str(e)}")
            continue
    
    print(f"✅ 学生信息导入完成，共 {len(students)} 条记录")

def import_fee_collections():
    """导入班级收费汇总"""
    print("\n📥 开始导入班级收费汇总...")
    
    client = get_supabase_client()
    
    # 读取Excel
    df = pd.read_excel('assets/demo_班级收费汇总.xlsx')
    print(f"📊 读取到 {len(df)} 条收费记录")
    
    # 转换数据
    collections = []
    for _, row in df.iterrows():
        collections.append({
            'student_no': str(row.get('学号', '')),
            'student_name': str(row.get('姓名', '')),
            'fee_type': 'tuition',  # 默认为学费
            'amount': float(row.get('应收金额', 0)),
            'paid_amount': float(row.get('交易金额合计', 0)),
            'academic_year': '2024-2025',
            'status': 'paid' if row.get('交易金额合计', 0) >= row.get('应收金额', 0) else 'partial',
            'payment_method': 'bank_transfer'
        })
    
    # 批量插入
    batch_size = 50
    inserted = 0
    for i in range(0, len(collections), batch_size):
        batch = collections[i:i+batch_size]
        try:
            response = client.table('fee_collections').insert(batch).execute()
            inserted += len(batch)
            print(f"✅ 已导入第 {i+1}-{i+len(batch)} 条记录")
        except Exception as e:
            print(f"❌ 导入失败: {str(e)}")
            continue
    
    print(f"✅ 班级收费汇总导入完成，共 {inserted} 条记录")

def import_bank_statements():
    """导入银行流水"""
    print("\n📥 开始导入银行流水...")
    
    client = get_supabase_client()
    
    # 读取Excel
    df = pd.read_excel('assets/demo_银行交易流水信息.xlsx')
    print(f"📊 读取到 {len(df)} 条银行流水记录")
    
    # 转换数据
    statements = []
    for _, row in df.iterrows():
        statements.append({
            'transaction_date': row.get('交易时间'),
            'amount': float(row.get('交易金额', 0)),
            'transaction_type': 'income',
            'counterparty_name': str(row.get('对方户名', '')),
            'counterparty_account': str(row.get('对方账号', '')),
            'description': str(row.get('交易摘要', '')),
            'reference_no': str(row.get('参考编号', '')),
            'is_reconciled': False
        })
    
    # 批量插入
    batch_size = 50
    inserted = 0
    for i in range(0, len(statements), batch_size):
        batch = statements[i:i+batch_size]
        try:
            response = client.table('bank_statements').insert(batch).execute()
            inserted += len(batch)
            print(f"✅ 已导入第 {i+1}-{i+len(batch)} 条记录")
        except Exception as e:
            print(f"❌ 导入失败: {str(e)}")
            continue
    
    print(f"✅ 银行流水导入完成，共 {inserted} 条记录")

def import_manual_payments():
    """导入人工缴费记录"""
    print("\n📥 开始导入人工缴费记录...")
    
    client = get_supabase_client()
    
    # 读取Excel
    df = pd.read_excel('assets/demo_人工缴费记录.xlsx')
    print(f"📊 读取到 {len(df)} 条人工缴费记录")
    
    # 转换数据
    payments = []
    for _, row in df.iterrows():
        payments.append({
            'student_no': str(row.get('学号', '')),
            'student_name': str(row.get('姓名', '')),
            'class_name': str(row.get('班级', '')),
            'fee_type': str(row.get('费用类型', 'tuition')),
            'amount': float(row.get('金额', 0)),
            'payment_method': str(row.get('缴费方式', 'cash')),
            'payment_date': row.get('缴费日期'),
            'receiver': str(row.get('收款人', '')),
            'receipt_no': str(row.get('收据号', '')),
            'remarks': str(row.get('备注', '')),
            'academic_year': '2024-2025'
        })
    
    # 批量插入
    batch_size = 50
    inserted = 0
    for i in range(0, len(payments), batch_size):
        batch = payments[i:i+batch_size]
        try:
            response = client.table('manual_payments').insert(batch).execute()
            inserted += len(batch)
            print(f"✅ 已导入第 {i+1}-{i+len(batch)} 条记录")
        except Exception as e:
            print(f"❌ 导入失败: {str(e)}")
            continue
    
    print(f"✅ 人工缴费记录导入完成，共 {inserted} 条记录")

def verify_data():
    """验证数据导入情况"""
    print("\n🔍 验证数据导入情况...")
    
    client = get_supabase_client()
    
    # 查询各表记录数
    tables = ['students', 'fee_collections', 'bank_statements', 'manual_payments']
    
    for table in tables:
        try:
            response = client.table(table).select('id', count='exact').execute()
            count = response.count if hasattr(response, 'count') else len(response.data)
            print(f"✅ {table}: {count} 条记录")
        except Exception as e:
            print(f"❌ {table}: 查询失败 - {str(e)}")

if __name__ == "__main__":
    print("=" * 60)
    print("开始导入Demo数据")
    print("=" * 60)
    
    # 导入数据
    import_students()
    import_fee_collections()
    import_bank_statements()
    import_manual_payments()
    
    # 验证
    verify_data()
    
    print("\n" + "=" * 60)
    print("✅ Demo数据导入完成")
    print("=" * 60)
