"""
重新导入学生数据（使用upsert）
"""
import sys
import os
sys.path.insert(0, os.path.join(os.getenv('COZE_WORKSPACE_PATH', '/workspace/projects'), 'src'))

import re
from storage.database.supabase_client import get_supabase_client

def import_students():
    """导入学生信息"""
    print("📥 开始导入学生信息...")
    
    client = get_supabase_client()
    
    # 读取SQL文件并解析INSERT语句
    with open('assets/demo_students_information.sql', 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 解析INSERT语句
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
    
    # 使用upsert插入（如果存在则更新）
    batch_size = 50
    inserted = 0
    for i in range(0, len(students), batch_size):
        batch = students[i:i+batch_size]
        try:
            # 使用upsert，on_conflict指定id字段
            response = client.table('students').upsert(
                batch,
                on_conflict='id'
            ).execute()
            inserted += len(batch)
            print(f"✅ 已导入第 {i+1}-{i+len(batch)} 条记录")
        except Exception as e:
            print(f"❌ 导入失败: {str(e)}")
            # 打印详细信息
            print(f"Batch: {batch[:2]}")
            continue
    
    print(f"✅ 学生信息导入完成，共 {inserted} 条记录")
    
    # 验证
    response = client.table('students').select('id', count='exact').eq('name', '赵伟').execute()
    count = response.count if hasattr(response, 'count') else len(response.data)
    print(f"📊 赵伟记录数: {count}")

if __name__ == "__main__":
    import_students()
