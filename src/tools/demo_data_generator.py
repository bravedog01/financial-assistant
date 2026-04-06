# pyright: reportOptionalMemberAccess=false, reportGeneralTypeIssues=false, reportAttributeAccessIssue=false, reportOptionalSubscript=false, reportOptionalCall=false, reportOptionalIterable=false, reportOptionalContextManager=false, reportOptionalOperand=false, reportIndexIssue=false, reportCallIssue=false, reportOperatorIssue=false, reportAssignmentType=false, reportArgumentType=false, reportReturnType=false
"""
模拟数据生成工具
用于生成虚构的学生信息和缴费记录，保护隐私
"""
from langchain.tools import tool
from storage.database.supabase_client import get_supabase_client
from cozeloop.decorator import observe
import random
import string
import os
from datetime import datetime, timedelta
import json


# 虚构姓氏库
SURNAMES = [
    '李', '王', '张', '刘', '陈', '杨', '赵', '黄', '周', '吴',
    '徐', '孙', '胡', '朱', '高', '林', '何', '郭', '马', '罗',
    '梁', '宋', '郑', '谢', '韩', '唐', '冯', '于', '董', '萧',
    '程', '曹', '袁', '邓', '许', '傅', '沈', '曾', '彭', '吕'
]

# 虚构名字库（常用字组合）
NAME_CHARS = [
    '伟', '芳', '娜', '秀英', '敏', '静', '丽', '强', '磊', '军',
    '洋', '勇', '艳', '杰', '娟', '涛', '明', '超', '秀兰', '霞',
    '平', '刚', '桂英', '华', '建华', '建国', '建军', '建平', '建新',
    '子涵', '梓萱', '浩然', '欣怡', '一诺', '思涵', '雨涵', '欣妍',
    '子轩', '浩宇', '宇航', '宇轩', '梓豪', '梓睿', '子墨', '子睿',
    '梦琪', '雨萱', '可馨', '诗涵', '诗琪', '梦瑶', '雨婷', '欣悦'
]

# 年级列表
GRADES = [
    '一年级', '二年级', '三年级', '四年级', '五年级', '六年级',
    '初一', '初二', '初三',
    '高一', '高二', '高三'
]

# 班级序号
CLASS_NUMBERS = ['一班', '二班', '三班', '四班', '五班', '六班', '七班', '八班', '九班', '十班']

# 缴费类型
FEE_TYPES = ['学费', '住宿费', '餐费', '教材费', '校服费', '活动费', '保险费']

# 缴费方式
PAYMENT_METHODS = ['微信', '支付宝', '银行转账', '现金']


def generate_random_name():
    """生成随机中文姓名"""
    surname = random.choice(SURNAMES)
    name = random.choice(NAME_CHARS)
    return surname + name


def generate_student_id(grade_index, class_index, student_index):
    """生成学号：年份 + 年级 + 班级 + 序号"""
    year = datetime.now().year
    return f"{year}{grade_index:02d}{class_index:02d}{student_index:03d}"


def generate_transaction_id():
    """生成交易流水号"""
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    random_str = ''.join(random.choices(string.digits, k=6))
    return f"TXN{timestamp}{random_str}"


@tool
@observe
def generate_demo_students(
    grades_count: int = 3,
    classes_per_grade: int = 4,
    students_per_class: int = 40,
    academic_year: str = "2024-2025"
) -> str:
    """
    生成模拟学生数据
    
    Args:
        grades_count: 年级数量（默认3个年级）
        classes_per_grade: 每年级班级数（默认4个班）
        students_per_class: 每班学生数（默认40人）
        academic_year: 学年（默认2024-2025）
    
    Returns:
        生成结果（JSON格式）
    """
    try:
        print(f"🔄 开始生成模拟学生数据...")
        print(f"📊 配置: {grades_count}个年级 × {classes_per_grade}个班 × {students_per_class}人/班")
        
        client = get_supabase_client()
        
        # 先清理旧数据
        try:
            print(f"\n🗑️ 清理旧数据...")
            client.table('students').delete().neq('id', '0').execute()
            print(f"✅ 学生表已清空")
        except Exception as e:
            print(f"⚠️ 清理失败（可能表为空）: {str(e)}")
        
        students_data = []
        total_students = grades_count * classes_per_grade * students_per_class
        
        print(f"\n📝 生成 {total_students} 名学生数据...")
        
        for grade_idx in range(grades_count):
            grade_name = GRADES[grade_idx]
            
            for class_idx in range(classes_per_grade):
                class_name = f"{grade_name}{CLASS_NUMBERS[class_idx]}"
                
                for student_idx in range(1, students_per_class + 1):
                    student_id = generate_student_id(grade_idx + 1, class_idx + 1, student_idx)
                    student_name = generate_random_name()
                    gender = random.choice(['男', '女'])
                    
                    students_data.append({
                        'id': student_id,
                        'name': student_name,
                        'class_name': class_name,
                        'grade': grade_name,
                        'gender': gender,
                        'age': random.randint(6, 18),
                        'contact': '',
                        'created_at': datetime.now().isoformat(),
                        'updated_at': datetime.now().isoformat()
                    })
        
        # 批量插入（Supabase 一次最多插入1000条）
        batch_size = 500
        inserted_count = 0
        
        for i in range(0, len(students_data), batch_size):
            batch = students_data[i:i + batch_size]
            try:
                response = client.table('students').insert(batch).execute()
                inserted_count += len(batch)
                print(f"  ✅ 已插入 {inserted_count}/{total_students} 条记录")
            except Exception as e:
                print(f"  ⚠️ 批次插入失败: {str(e)}")
        
        result = {
            "status": "success",
            "message": f"✅ 成功生成 {inserted_count} 名学生数据",
            "summary": {
                "total_students": inserted_count,
                "grades_count": grades_count,
                "classes_per_grade": classes_per_grade,
                "students_per_class": students_per_class,
                "academic_year": academic_year
            }
        }
        
        print(f"\n✅ 模拟学生数据生成完成！")
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 生成模拟学生数据失败: {str(e)}"
        print(error_msg)
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


@tool
@observe
def generate_demo_payments(
    payment_rate: float = 0.85,
    academic_year: str = "2024-2025",
    semester: str = "2024-2025学年第一学期"
) -> str:
    """
    生成模拟缴费记录
    
    Args:
        payment_rate: 缴费率（默认0.85，即85%的学生已缴费）
        academic_year: 学年
        semester: 学期
    
    Returns:
        生成结果（JSON格式）
    """
    try:
        print(f"🔄 开始生成模拟缴费记录...")
        print(f"📊 配置: 缴费率 {payment_rate * 100}%")
        
        client = get_supabase_client()
        
        # 查询所有学生
        students_response = client.table('students').select('id, name, class_name, grade').execute()
        
        if not students_response or not students_response.data:
            return json.dumps({
                "status": "error",
                "message": "未找到学生数据，请先生成学生数据"
            }, ensure_ascii=False, indent=2)
        
        students = students_response.data
        total_students = len(students)
        print(f"✅ 查询到 {total_students} 名学生")
        
        # 清理旧缴费记录
        try:
            print(f"\n🗑️ 清理旧缴费记录...")
            client.table('payment_records').delete().neq('payment_id', '0').execute()
            client.table('manual_payments').delete().neq('id', '0').execute()
            print(f"✅ 缴费记录已清空")
        except Exception as e:
            print(f"⚠️ 清理失败: {str(e)}")
        
        # 随机选择缴费学生
        paid_students = random.sample(students, int(total_students * payment_rate))
        
        manual_payments = []
        
        # 标准费用
        fee_standards = {
            '学费': 5000,
            '住宿费': 2800,
            '餐费': 2400,
            '教材费': 800,
            '校服费': 600,
            '活动费': 300,
            '保险费': 200
        }
        
        print(f"\n📝 生成 {len(paid_students)} 名学生的缴费记录...")
        
        electronic_count = 0
        manual_count = 0
        
        for idx, student in enumerate(paid_students, 1):
            student_id = student['id']
            student_name = student['name']
            class_name = student['class_name']
            
            # 每个学生缴纳1-4种费用
            fees_to_pay = random.sample(FEE_TYPES, random.randint(1, 4))
            
            for fee_type in fees_to_pay:
                base_amount = fee_standards[fee_type]
                # 随机浮动 ±10%
                amount = base_amount * (1 + random.uniform(-0.1, 0.1))
                
                # 随机缴费日期（最近3个月内）
                payment_date = (datetime.now() - timedelta(days=random.randint(0, 90))).strftime('%Y-%m-%d')
                
                # 70%电子支付，30%人工缴费
                if random.random() < 0.7:
                    # 电子支付记录 - 也存储在 manual_payments 表中，通过 payment_method 区分
                    manual_payments.append({
                        'student_no': student_id,
                        'student_name': student_name,
                        'class_name': class_name,
                        'fee_type': fee_type,
                        'amount': round(amount, 2),
                        'payment_date': payment_date,
                        'payment_method': random.choice(['微信', '支付宝', '银行转账']),
                        'academic_year': academic_year,
                        'receipt_no': generate_transaction_id(),  # 电子支付用交易流水号
                        'remarks': '电子支付'
                    })
                    electronic_count += 1
                else:
                    # 人工缴费记录
                    manual_payments.append({
                        'student_no': student_id,
                        'student_name': student_name,
                        'class_name': class_name,
                        'fee_type': fee_type,
                        'amount': round(amount, 2),
                        'payment_date': payment_date,
                        'payment_method': random.choice(['现金', '银行转账']),
                        'academic_year': academic_year,
                        'receipt_no': f"SK{datetime.now().year}{random.randint(10000, 99999)}",
                        'remarks': '人工缴费'
                    })
                    manual_count += 1
        
        # 批量插入缴费记录
        if manual_payments:
            batch_size = 500
            inserted_count = 0
            for i in range(0, len(manual_payments), batch_size):
                batch = manual_payments[i:i + batch_size]
                try:
                    response = client.table('manual_payments').insert(batch).execute()
                    inserted_count += len(batch)
                    print(f"  ✅ 已插入 {inserted_count}/{len(manual_payments)} 条记录")
                except Exception as e:
                    print(f"  ⚠️ 批次插入失败: {str(e)}")
                    import traceback
                    traceback.print_exc()
        
        total_amount = sum(r['amount'] for r in manual_payments)
        
        result = {
            "status": "success",
            "message": f"✅ 成功生成缴费记录",
            "summary": {
                "total_students": total_students,
                "paid_students": len(paid_students),
                "unpaid_students": total_students - len(paid_students),
                "payment_rate": f"{payment_rate * 100:.1f}%",
                "electronic_payments": electronic_count,
                "manual_payments": manual_count,
                "total_amount": f"¥{total_amount:,.2f}"
            }
        }
        
        print(f"\n✅ 模拟缴费记录生成完成！")
        print(f"   - 电子支付: {electronic_count} 笔")
        print(f"   - 人工缴费: {manual_count} 笔")
        print(f"   - 总金额: ¥{total_amount:,.2f}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 生成模拟缴费记录失败: {str(e)}"
        print(error_msg)
        import traceback
        traceback.print_exc()
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


@tool
@observe
def generate_demo_payment_files(
    students_count: int = 300,
    payment_rate: float = 0.85,
    academic_year: str = "2024-2025"
) -> str:
    """
    生成模拟缴费表格文件（用于对账测试）
    
    生成两个Excel文件：
    1. 班级收费汇总（电子支付记录）
    2. 人工缴费记录
    
    Args:
        students_count: 学生总数（默认300人）
        payment_rate: 电子支付缴费率（默认0.85）
        academic_year: 学年
    
    Returns:
        生成结果（JSON格式，包含文件下载链接）
    """
    try:
        print(f"🔄 开始生成模拟缴费表格文件...")
        print(f"📊 配置: {students_count}名学生，电子支付缴费率{payment_rate * 100}%")
        
        from openpyxl import Workbook
        from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
        
        # 生成学生数据
        grades = ['一年级', '二年级', '三年级', '四年级', '五年级', '六年级']
        class_numbers = ['一班', '二班', '三班', '四班']
        
        students = []
        for i in range(students_count):
            grade = grades[i % len(grades)]
            class_num = class_numbers[(i // len(grades)) % len(class_numbers)]
            class_name = f"{grade}{class_num}"
            
            students.append({
                'student_id': f"2024{i + 1:04d}",
                'name': generate_random_name(),
                'class_name': class_name,
                'grade': grade,
                'department': '小学部' if '年级' in grade else '中学部'
            })
        
        # ==========================================
        # 1. 生成班级收费汇总（电子支付）
        # ==========================================
        print(f"\n📄 生成班级收费汇总（电子支付）...")
        
        electronic_students = random.sample(students, int(students_count * payment_rate))
        
        wb1 = Workbook()
        ws1 = wb1.active
        ws1.title = "班级收费汇总"
        
        # 表头
        headers1 = ['序号', '学号', '姓名', '年级班级', '学部', '交易金额合计', '缴费日期', '交易流水号']
        for col_idx, header in enumerate(headers1, start=1):
            cell = ws1.cell(row=1, column=col_idx)
            cell.value = header
            cell.font = Font(bold=True, size=11, color="FFFFFF")
            cell.fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
            cell.alignment = Alignment(horizontal='center', vertical='center')
        
        # 数据行
        fee_standards = {'学费': 5000, '住宿费': 2800, '餐费': 2400}
        
        for row_idx, student in enumerate(electronic_students, start=2):
            # 随机费用类型
            fee_type = random.choice(list(fee_standards.keys()))
            base_amount = fee_standards[fee_type]
            amount = base_amount * (1 + random.uniform(-0.1, 0.1))
            
            payment_date = (datetime.now() - timedelta(days=random.randint(0, 90))).strftime('%Y-%m-%d')
            transaction_id = generate_transaction_id()
            
            ws1.cell(row=row_idx, column=1).value = row_idx - 1
            ws1.cell(row=row_idx, column=2).value = student['student_id']
            ws1.cell(row=row_idx, column=3).value = student['name']
            ws1.cell(row=row_idx, column=4).value = student['class_name']
            ws1.cell(row=row_idx, column=5).value = student['department']
            ws1.cell(row=row_idx, column=6).value = round(amount, 2)
            ws1.cell(row=row_idx, column=7).value = payment_date
            ws1.cell(row=row_idx, column=8).value = transaction_id
        
        # 调整列宽
        ws1.column_dimensions['A'].width = 8
        ws1.column_dimensions['B'].width = 15
        ws1.column_dimensions['C'].width = 12
        ws1.column_dimensions['D'].width = 15
        ws1.column_dimensions['E'].width = 12
        ws1.column_dimensions['F'].width = 15
        ws1.column_dimensions['G'].width = 15
        ws1.column_dimensions['H'].width = 25
        
        # 保存到临时目录
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        electronic_file = f"/tmp/班级收费汇总_电子支付_{timestamp}.xlsx"
        wb1.save(electronic_file)
        print(f"✅ 电子支付文件已生成: {electronic_file}")
        
        # ==========================================
        # 2. 生成人工缴费记录
        # ==========================================
        print(f"\n📄 生成人工缴费记录...")
        
        # 选择一部分学生进行人工缴费（可能是未电子支付的学生）
        manual_students_count = int(students_count * 0.15)  # 15%的学生使用人工缴费
        manual_students = random.sample(students, manual_students_count)
        
        wb2 = Workbook()
        ws2 = wb2.active
        ws2.title = "人工缴费记录"
        
        # 表头
        headers2 = ['序号', '学号', '姓名', '班级', '金额', '缴费方式', '缴费日期', '费用类型', '收款人', '收据号', '备注']
        for col_idx, header in enumerate(headers2, start=1):
            cell = ws2.cell(row=1, column=col_idx)
            cell.value = header
            cell.font = Font(bold=True, size=11, color="FFFFFF")
            cell.fill = PatternFill(start_color="70AD47", end_color="70AD47", fill_type="solid")
            cell.alignment = Alignment(horizontal='center', vertical='center')
        
        # 数据行
        receivers = ['张老师', '李老师', '王会计', '陈出纳']
        receipt_counter = 1000
        
        for row_idx, student in enumerate(manual_students, start=2):
            fee_type = random.choice(list(fee_standards.keys()))
            base_amount = fee_standards[fee_type]
            amount = base_amount * (1 + random.uniform(-0.1, 0.1))
            
            payment_date = (datetime.now() - timedelta(days=random.randint(0, 90))).strftime('%Y-%m-%d')
            payment_method = random.choice(['现金', '银行转账'])
            receiver = random.choice(receivers)
            receipt_no = f"SK{datetime.now().year}{receipt_counter:05d}"
            receipt_counter += 1
            
            ws2.cell(row=row_idx, column=1).value = row_idx - 1
            ws2.cell(row=row_idx, column=2).value = student['student_id']
            ws2.cell(row=row_idx, column=3).value = student['name']
            ws2.cell(row=row_idx, column=4).value = student['class_name']
            ws2.cell(row=row_idx, column=5).value = round(amount, 2)
            ws2.cell(row=row_idx, column=6).value = payment_method
            ws2.cell(row=row_idx, column=7).value = payment_date
            ws2.cell(row=row_idx, column=8).value = fee_type
            ws2.cell(row=row_idx, column=9).value = receiver
            ws2.cell(row=row_idx, column=10).value = receipt_no
            ws2.cell(row=row_idx, column=11).value = ''
        
        # 调整列宽
        ws2.column_dimensions['A'].width = 8
        ws2.column_dimensions['B'].width = 15
        ws2.column_dimensions['C'].width = 12
        ws2.column_dimensions['D'].width = 15
        ws2.column_dimensions['E'].width = 12
        ws2.column_dimensions['F'].width = 12
        ws2.column_dimensions['G'].width = 15
        ws2.column_dimensions['H'].width = 12
        ws2.column_dimensions['I'].width = 12
        ws2.column_dimensions['J'].width = 15
        ws2.column_dimensions['K'].width = 20
        
        # 保存
        manual_file = f"/tmp/人工缴费记录_{timestamp}.xlsx"
        wb2.save(manual_file)
        print(f"✅ 人工缴费文件已生成: {manual_file}")
        
        # ==========================================
        # 3. 上传到对象存储
        # ==========================================
        print(f"\n📤 上传文件到对象存储...")
        
        from coze_coding_dev_sdk.s3 import S3SyncStorage
        
        storage = S3SyncStorage(
            endpoint_url=os.getenv("COZE_BUCKET_ENDPOINT_URL"),
            access_key="",
            secret_key="",
            bucket_name=os.getenv("COZE_BUCKET_NAME"),
            region="cn-beijing",
        )
        
        # 上传电子支付文件
        with open(electronic_file, 'rb') as f:
            electronic_content = f.read()
        
        electronic_key = storage.upload_file(
            file_content=electronic_content,
            file_name=f"demo/班级收费汇总_电子支付_{timestamp}.xlsx",
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        electronic_url = storage.generate_presigned_url(key=electronic_key, expire_time=86400 * 7)  # 7天有效
        
        # 上传人工缴费文件
        with open(manual_file, 'rb') as f:
            manual_content = f.read()
        
        manual_key = storage.upload_file(
            file_content=manual_content,
            file_name=f"demo/人工缴费记录_{timestamp}.xlsx",
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        manual_url = storage.generate_presigned_url(key=manual_key, expire_time=86400 * 7)
        
        # 清理临时文件
        try:
            os.remove(electronic_file)
            os.remove(manual_file)
        except:
            pass
        
        # 计算统计信息
        electronic_total = sum([fee_standards.get(ws1.cell(row=i, column=8).value, 3000) for i in range(2, len(electronic_students) + 2)])
        manual_total = sum([fee_standards.get(ws2.cell(row=i, column=8).value, 3000) for i in range(2, len(manual_students) + 2)])
        
        result = {
            "status": "success",
            "message": "✅ 模拟缴费表格文件生成成功",
            "files": {
                "electronic_payment": {
                    "filename": f"班级收费汇总_电子支付_{timestamp}.xlsx",
                    "download_url": electronic_url,
                    "records_count": len(electronic_students),
                    "description": "电子支付缴费记录，包含学号、姓名、金额、交易流水号等"
                },
                "manual_payment": {
                    "filename": f"人工缴费记录_{timestamp}.xlsx",
                    "download_url": manual_url,
                    "records_count": len(manual_students),
                    "description": "人工缴费记录，包含学号、姓名、金额、缴费方式、收据号等"
                }
            },
            "summary": {
                "total_students": students_count,
                "electronic_payments": len(electronic_students),
                "manual_payments": len(manual_students),
                "payment_rate": f"{payment_rate * 100:.1f}%",
                "academic_year": academic_year
            },
            "usage": {
                "step1": "下载两个文件到本地",
                "step2": "对助手说：生成对账报告，电子支付文件是【班级收费汇总_电子支付_xxx.xlsx】，人工缴费文件是【人工缴费记录_xxx.xlsx】",
                "step3": "系统会自动合并两种缴费方式，生成完整对账报告"
            }
        }
        
        print(f"\n✅ 文件上传完成！")
        print(f"📥 电子支付文件下载链接: {electronic_url}")
        print(f"📥 人工缴费文件下载链接: {manual_url}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 生成模拟缴费表格失败: {str(e)}"
        print(error_msg)
        import traceback
        traceback.print_exc()
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


@tool
@observe
def clear_demo_data() -> str:
    """
    清理所有模拟数据
    
    Returns:
        清理结果（JSON格式）
    """
    try:
        print(f"🔄 开始清理模拟数据...")
        
        client = get_supabase_client()
        
        # 清理学生表
        try:
            client.table('students').delete().neq('id', '0').execute()
            print(f"✅ 学生表已清空")
        except Exception as e:
            print(f"⚠️ 学生表清理失败: {str(e)}")
        
        # 清理缴费记录表
        try:
            client.table('manual_payments').delete().neq('id', '0').execute()
            print(f"✅ 缴费记录表已清空")
        except Exception as e:
            print(f"⚠️ 缴费记录表清理失败: {str(e)}")
            print(f"⚠️ 人工缴费记录表清理失败: {str(e)}")
        
        result = {
            "status": "success",
            "message": "✅ 所有模拟数据已清理完成"
        }
        
        print(f"\n✅ 模拟数据清理完成！")
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 清理模拟数据失败: {str(e)}"
        print(error_msg)
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


@tool
@observe
def generate_demo_csv_files(
    students_count: int = 300,
    payment_rate: float = 0.85,
    academic_year: str = "2024-2025"
) -> str:
    """
    生成CSV格式的模拟缴费文件（用于对账测试）
    
    生成两个CSV文件：
    1. 班级收费汇总.csv（电子支付记录）
    2. 人工缴费记录.csv
    
    Args:
        students_count: 学生总数（默认300人）
        payment_rate: 电子支付缴费率（默认0.85）
        academic_year: 学年
    
    Returns:
        生成结果（JSON格式，包含文件下载链接）
    """
    try:
        print(f"🔄 开始生成CSV格式模拟缴费文件...")
        print(f"📊 配置: {students_count}名学生，电子支付缴费率{payment_rate * 100}%")
        
        import csv
        
        # 生成学生数据
        grades = ['一年级', '二年级', '三年级', '四年级', '五年级', '六年级']
        class_numbers = ['一班', '二班', '三班', '四班']
        
        students = []
        for i in range(students_count):
            grade = grades[i % len(grades)]
            class_num = class_numbers[(i // len(grades)) % len(class_numbers)]
            class_name = f"{grade}{class_num}"
            
            students.append({
                'student_id': f"2024{i + 1:04d}",
                'name': generate_random_name(),
                'class_name': class_name,
                'grade': grade,
                'department': '小学部' if '年级' in grade else '中学部'
            })
        
        # ==========================================
        # 1. 生成班级收费汇总CSV（电子支付）
        # ==========================================
        print(f"\n📄 生成班级收费汇总CSV（电子支付）...")
        
        electronic_students = random.sample(students, int(students_count * payment_rate))
        
        # 标准费用
        fee_standards = {'学费': 5000, '住宿费': 2800, '餐费': 2400}
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        electronic_file = f"/tmp/班级收费汇总_电子支付_{timestamp}.csv"
        
        with open(electronic_file, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            
            # 表头
            writer.writerow(['序号', '学号', '姓名', '年级班级', '学部', '交易金额合计', '缴费日期', '交易流水号'])
            
            # 数据行
            for row_idx, student in enumerate(electronic_students, start=1):
                fee_type = random.choice(list(fee_standards.keys()))
                base_amount = fee_standards[fee_type]
                amount = base_amount * (1 + random.uniform(-0.1, 0.1))
                
                payment_date = (datetime.now() - timedelta(days=random.randint(0, 90))).strftime('%Y-%m-%d')
                transaction_id = generate_transaction_id()
                
                writer.writerow([
                    row_idx,
                    student['student_id'],
                    student['name'],
                    student['class_name'],
                    student['department'],
                    round(amount, 2),
                    payment_date,
                    transaction_id
                ])
        
        print(f"✅ 电子支付CSV文件已生成: {electronic_file}")
        print(f"   - 记录数: {len(electronic_students)}")
        
        # ==========================================
        # 2. 生成人工缴费记录CSV
        # ==========================================
        print(f"\n📄 生成人工缴费记录CSV...")
        
        manual_students_count = int(students_count * 0.15)
        manual_students = random.sample(students, manual_students_count)
        
        manual_file = f"/tmp/人工缴费记录_{timestamp}.csv"
        
        receivers = ['张老师', '李老师', '王会计', '陈出纳']
        receipt_counter = 1000
        
        with open(manual_file, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            
            # 表头
            writer.writerow(['序号', '学号', '姓名', '班级', '金额', '缴费方式', '缴费日期', '费用类型', '收款人', '收据号', '备注'])
            
            # 数据行
            for row_idx, student in enumerate(manual_students, start=1):
                fee_type = random.choice(list(fee_standards.keys()))
                base_amount = fee_standards[fee_type]
                amount = base_amount * (1 + random.uniform(-0.1, 0.1))
                
                payment_date = (datetime.now() - timedelta(days=random.randint(0, 90))).strftime('%Y-%m-%d')
                payment_method = random.choice(['现金', '银行转账'])
                receiver = random.choice(receivers)
                receipt_no = f"SK{datetime.now().year}{receipt_counter:05d}"
                receipt_counter += 1
                
                writer.writerow([
                    row_idx,
                    student['student_id'],
                    student['name'],
                    student['class_name'],
                    round(amount, 2),
                    payment_method,
                    payment_date,
                    fee_type,
                    receiver,
                    receipt_no,
                    ''
                ])
        
        print(f"✅ 人工缴费CSV文件已生成: {manual_file}")
        print(f"   - 记录数: {len(manual_students)}")
        
        # ==========================================
        # 3. 上传到对象存储
        # ==========================================
        print(f"\n📤 上传文件到对象存储...")
        
        from coze_coding_dev_sdk.s3 import S3SyncStorage
        
        storage = S3SyncStorage(
            endpoint_url=os.getenv("COZE_BUCKET_ENDPOINT_URL"),
            access_key="",
            secret_key="",
            bucket_name=os.getenv("COZE_BUCKET_NAME"),
            region="cn-beijing",
        )
        
        # 上传电子支付CSV
        with open(electronic_file, 'rb') as f:
            electronic_content = f.read()
        
        electronic_key = storage.upload_file(
            file_content=electronic_content,
            file_name=f"demo/班级收费汇总_电子支付_{timestamp}.csv",
            content_type="text/csv"
        )
        electronic_url = storage.generate_presigned_url(key=electronic_key, expire_time=86400 * 7)
        
        # 上传人工缴费CSV
        with open(manual_file, 'rb') as f:
            manual_content = f.read()
        
        manual_key = storage.upload_file(
            file_content=manual_content,
            file_name=f"demo/人工缴费记录_{timestamp}.csv",
            content_type="text/csv"
        )
        manual_url = storage.generate_presigned_url(key=manual_key, expire_time=86400 * 7)
        
        # 清理临时文件
        try:
            os.remove(electronic_file)
            os.remove(manual_file)
        except:
            pass
        
        result = {
            "status": "success",
            "message": "✅ CSV格式模拟缴费文件生成成功",
            "files": {
                "electronic_payment": {
                    "filename": f"班级收费汇总_电子支付_{timestamp}.csv",
                    "download_url": electronic_url,
                    "records_count": len(electronic_students),
                    "description": "电子支付缴费记录CSV，包含学号、姓名、金额、交易流水号等"
                },
                "manual_payment": {
                    "filename": f"人工缴费记录_{timestamp}.csv",
                    "download_url": manual_url,
                    "records_count": len(manual_students),
                    "description": "人工缴费记录CSV，包含学号、姓名、金额、缴费方式、收据号等"
                }
            },
            "summary": {
                "total_students": students_count,
                "electronic_payments": len(electronic_students),
                "manual_payments": len(manual_students),
                "payment_rate": f"{payment_rate * 100:.1f}%",
                "academic_year": academic_year
            },
            "usage": {
                "step1": "下载两个CSV文件到本地",
                "step2": "对助手说：生成对账报告，电子支付文件是【班级收费汇总_电子支付_xxx.csv】，人工缴费文件是【人工缴费记录_xxx.csv】",
                "step3": "系统会自动合并两种缴费方式，生成完整对账报告"
            }
        }
        
        print(f"\n✅ CSV文件上传完成！")
        print(f"📥 电子支付CSV下载链接: {electronic_url}")
        print(f"📥 人工缴费CSV下载链接: {manual_url}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 生成CSV文件失败: {str(e)}"
        print(error_msg)
        import traceback
        traceback.print_exc()
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)
