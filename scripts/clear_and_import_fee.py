"""
清空并重新导入fee_collections数据
"""
import sys
import os
sys.path.insert(0, os.path.join(os.getenv('COZE_WORKSPACE_PATH', '/workspace/projects'), 'src'))

import pandas as pd
from storage.database.supabase_client import get_supabase_client
from supabase import create_client

def clear_and_import():
    """清空并重新导入"""
    print("🗑️ 清空fee_collections表...")
    
    # 使用Supabase客户端
    client = get_supabase_client()
    
    # 删除所有记录
    try:
        response = client.table('fee_collections').delete().neq('id', 0).execute()
        print("✅ 清空完成")
    except Exception as e:
        print(f"❌ 清空失败: {str(e)}")
        return
    
    print("\n📥 开始导入班级收费汇总...")
    
    # 读取Excel
    df = pd.read_excel('assets/demo_班级收费汇总.xlsx')
    print(f"📊 读取到 {len(df)} 条收费记录")
    
    # 转换数据
    collections = []
    for _, row in df.iterrows():
        collections.append({
            'student_no': str(row.get('学号', '')),
            'student_name': str(row.get('姓名', '')),
            'fee_type': 'tuition',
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
    
    # 验证
    response = client.table('fee_collections').select('id', count='exact').execute()
    count = response.count if hasattr(response, 'count') else len(response.data)
    print(f"📊 当前总记录数: {count}")

if __name__ == "__main__":
    clear_and_import()
