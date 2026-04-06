"""
导入班级收费汇总 - 使用SQL查询学生
"""
import sys
import os
sys.path.insert(0, os.path.join(os.getenv('COZE_WORKSPACE_PATH', '/workspace/projects'), 'src'))

import pandas as pd
from storage.database.supabase_client import get_supabase_client
from supabase import create_client

def get_student_mapping():
    """获取学生姓名-班级-学号映射 - 使用SQL"""
    client = get_supabase_client()
    
    # 使用RPC直接执行SQL
    response = client.rpc('execute_sql', {
        'query': 'SELECT id, name, class_name FROM students'
    }).execute()
    
    # 如果RPC不可用，使用分页查询
    if not response.data:
        print("⚠️ RPC不可用，使用分页查询...")
        students = []
        offset = 0
        limit = 1000
        while True:
            batch = client.table('students').select('id,name,class_name').range(offset, offset + limit - 1).execute()
            if not batch.data:
                break
            students.extend(batch.data)
            if len(batch.data) < limit:
                break
            offset += limit
    else:
        students = response.data
    
    # 构建映射: (姓名, 班级) -> 学号
    mapping = {}
    for student in students:
        key = (student['name'], student['class_name'])
        mapping[key] = student['id']
    
    print(f"📊 学生映射表: {len(mapping)} 条")
    
    # 验证
    test_key = ('赵伟', '一年级一班')
    if test_key in mapping:
        print(f"✅ 测试查找'赵伟': {mapping[test_key]}")
    else:
        print(f"❌ 测试查找'赵伟': 未找到")
    
    return mapping

def import_fee_collections():
    """导入班级收费汇总"""
    print("🗑️ 清空fee_collections表...")
    
    client = get_supabase_client()
    
    # 删除所有记录
    try:
        response = client.table('fee_collections').delete().neq('id', 0).execute()
        print("✅ 清空完成")
    except Exception as e:
        print(f"❌ 清空失败: {str(e)}")
        return
    
    print("\n📥 开始导入班级收费汇总...")
    
    # 获取学生映射
    student_mapping = get_student_mapping()
    
    # 读取Excel
    df = pd.read_excel('assets/demo_班级收费汇总.xlsx')
    print(f"📊 读取到 {len(df)} 条收费记录")
    
    # 转换数据
    collections = []
    unmatched = []
    
    for _, row in df.iterrows():
        name = str(row.get('姓名', ''))
        class_name = str(row.get('年级班级', ''))
        
        # 匹配学号
        key = (name, class_name)
        student_no = student_mapping.get(key)
        
        if not student_no:
            unmatched.append((name, class_name))
            continue
        
        # 检查是否已有该学生的记录（避免重复）
        amount = float(row.get('交易金额合计', 0))
        if amount > 0:
            collections.append({
                'student_no': student_no,
                'student_name': name,
                'fee_type': 'tuition',
                'amount': float(row.get('小计金额', 0)),
                'paid_amount': amount,
                'academic_year': '2024-2025',
                'status': 'paid',
                'payment_method': 'bank_transfer'
            })
    
    print(f"✅ 成功匹配: {len(collections)} 条")
    print(f"⚠️ 未匹配: {len(unmatched)} 条")
    
    if unmatched:
        print("\n未匹配的学生示例:")
        for name, class_name in unmatched[:5]:
            print(f"  - {name} ({class_name})")
    
    # 去重：同一学生在同一学年同一费用类型只保留一条
    seen = set()
    unique_collections = []
    for item in collections:
        key = (item['student_no'], item['academic_year'], item['fee_type'])
        if key not in seen:
            seen.add(key)
            unique_collections.append(item)
    
    print(f"\n📊 去重后记录数: {len(unique_collections)} 条")
    
    # 批量插入
    batch_size = 50
    inserted = 0
    for i in range(0, len(unique_collections), batch_size):
        batch = unique_collections[i:i+batch_size]
        try:
            response = client.table('fee_collections').insert(batch).execute()
            inserted += len(batch)
            print(f"✅ 已导入第 {i+1}-{i+len(batch)} 条记录")
        except Exception as e:
            print(f"❌ 导入失败: {str(e)}")
            continue
    
    print(f"\n✅ 班级收费汇总导入完成，共 {inserted} 条记录")
    
    # 验证
    response = client.table('fee_collections').select('id', count='exact').execute()
    count = response.count if hasattr(response, 'count') else len(response.data)
    print(f"📊 当前总记录数: {count}")

if __name__ == "__main__":
    import_fee_collections()
