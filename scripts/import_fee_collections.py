"""
导入班级收费汇总数据
"""
import sys
import os
sys.path.insert(0, os.path.join(os.getenv('COZE_WORKSPACE_PATH', '/workspace/projects'), 'src'))

import pandas as pd
from storage.database.supabase_client import get_supabase_client

def import_fee_collections():
    """导入班级收费汇总"""
    print("📥 开始导入班级收费汇总...")
    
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
    
    # 验证
    response = client.table('fee_collections').select('id', count='exact').execute()
    count = response.count if hasattr(response, 'count') else len(response.data)
    print(f"📊 当前总记录数: {count}")

if __name__ == "__main__":
    import_fee_collections()
