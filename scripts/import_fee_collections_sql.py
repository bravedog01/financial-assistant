"""
导入班级收费汇总 - 使用SQL直接查询
"""
import sys
import os
sys.path.insert(0, os.path.join(os.getenv('COZE_WORKSPACE_PATH', '/workspace/projects'), 'src'))

import pandas as pd
from storage.database.supabase_client import get_supabase_client
import psycopg2
from psycopg2.extras import RealDictCursor

def get_student_mapping():
    """获取学生姓名-班级-学号映射 - 直接使用SQL"""
    import os
    
    # 从环境变量获取数据库连接信息
    db_url = os.getenv('DATABASE_URL') or os.getenv('SUPABASE_DB_URL')
    
    if not db_url:
        print("❌ 未找到数据库连接URL")
        return {}
    
    try:
        # 连接数据库
        conn = psycopg2.connect(db_url, cursor_factory=RealDictCursor)
        cursor = conn.cursor()
        
        # 查询所有学生
        cursor.execute('SELECT id, name, class_name FROM students')
        students = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        # 构建映射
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
        
    except Exception as e:
        print(f"❌ 数据库连接失败: {str(e)}")
        return {}

def import_fee_collections():
    """导入班级收费汇总"""
    print("🗑️ 清空fee_collections表...")
    
    # 使用SQL清空
    exec_sql("DELETE FROM fee_collections;")
    print("✅ 清空完成")
    
    print("\n📥 开始导入班级收费汇总...")
    
    # 获取学生映射
    student_mapping = get_student_mapping()
    
    if not student_mapping:
        print("❌ 无法获取学生映射，退出")
        return
    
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
    
    # 使用exec_sql工具插入数据
    if unique_collections:
        # 批量插入
        values = []
        for item in unique_collections:
            values.append(f"('{item['student_no']}', '{item['student_name']}', '{item['fee_type']}', {item['amount']}, {item['paid_amount']}, '{item['academic_year']}', '{item['status']}', '{item['payment_method']}')")
        
        sql = f"""
        INSERT INTO fee_collections (student_no, student_name, fee_type, amount, paid_amount, academic_year, status, payment_method)
        VALUES {', '.join(values)};
        """
        
        try:
            exec_sql(sql)
            print(f"✅ 班级收费汇总导入完成，共 {len(unique_collections)} 条记录")
        except Exception as e:
            print(f"❌ 导入失败: {str(e)}")
    
    # 验证
    result = exec_sql("SELECT COUNT(*) as count FROM fee_collections;")
    print(f"📊 当前总记录数: {result}")

if __name__ == "__main__":
    import_fee_collections()
