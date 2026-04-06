# pyright: reportMissingImports=false, reportGeneralTypeIssues=false, reportOptionalMemberAccess=false, reportOptionalSubscript=false, reportOptionalCall=false, reportOptionalIterable=false, reportOptionalContextManager=false, reportOptionalOperand=false, reportAttributeAccessIssue=false, reportIndexIssue=false, reportCallIssue=false, reportOperatorIssue=false, reportAssignmentType=false, reportArgumentType=false, reportReturnType=false, reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
"""
完整对账报告生成工具
支持合并电子支付和人工缴费记录
"""
from langchain.tools import tool, ToolRuntime
from typing import Optional
from storage.database.supabase_client import get_supabase_client
from cozeloop.decorator import observe
from coze_coding_utils.runtime_ctx.context import new_context
from coze_coding_dev_sdk.s3 import S3SyncStorage
import pandas as pd
import json
import os
from datetime import datetime
from decimal import Decimal
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side


def upload_report_to_storage(file_path: str) -> str:
    """
    将报告文件上传到对象存储并返回下载链接
    
    Args:
        file_path: 本地文件路径
    
    Returns:
        下载链接（24小时有效）
    """
    try:
        # 初始化对象存储客户端
        storage = S3SyncStorage(
            endpoint_url=os.getenv("COZE_BUCKET_ENDPOINT_URL"),
            access_key="",
            secret_key="",
            bucket_name=os.getenv("COZE_BUCKET_NAME"),
            region="cn-beijing",
        )
        
        # 读取文件内容
        with open(file_path, 'rb') as f:
            file_content = f.read()
        
        # 生成文件名（保留原始文件名）
        original_filename = os.path.basename(file_path)
        
        # 上传文件
        file_key = storage.upload_file(
            file_content=file_content,
            file_name=f"reports/{original_filename}",
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        
        # 生成下载链接（24小时有效）
        download_url = storage.generate_presigned_url(
            key=file_key,
            expire_time=86400  # 24小时
        )
        
        print(f"✅ 报告已上传到对象存储")
        print(f"📥 下载链接: {download_url}")
        
        return download_url
        
    except Exception as e:
        print(f"⚠️ 上传失败: {str(e)}")
        # 上传失败时返回本地文件路径
        return f"file://{file_path}"


@tool
@observe
def generate_complete_reconciliation_report(
    electronic_payment_file: str,
    manual_payment_file: Optional[str] = None,
    academic_year: str = "2024-2025",
    runtime: ToolRuntime = None
) -> str:
    """
    生成完整对账报告，合并电子支付和人工缴费记录
    
    一站式完成：
    1. 读取班级收费汇总（电子支付）
    2. 导入人工缴费记录到数据库
    3. 合并统计生成完整对账报告
    
    支持文件格式：
    - Excel文件：.xlsx, .xls
    - CSV文件：.csv（UTF-8编码）
    
    Args:
        electronic_payment_file: 班级收费汇总文件路径（支持以下格式）：
            - 完整相对路径：assets/demo_班级收费汇总.xlsx
            - 仅文件名：demo_班级收费汇总.xlsx（自动在assets目录查找）
            - 绝对路径：/tmp/xxx.xlsx
            - CSV文件：班级缴费.csv
        manual_payment_file: 人工缴费记录文件路径（可选，格式同上）
        academic_year: 学年（默认2024-2025）
    
    Returns:
        完整对账报告信息（JSON格式）
    """
    def resolve_file_path(file_path: str) -> str:
        """智能解析文件路径，支持多种格式"""
        workspace_path_local = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
        
        # 1. 如果是绝对路径，直接返回
        if os.path.isabs(file_path):
            if os.path.exists(file_path):
                return file_path
            else:
                raise FileNotFoundError(f"文件不存在: {file_path}")
        
        # 2. 尝试多种可能的路径
        possible_paths = [
            file_path,  # 原始相对路径
            os.path.join(workspace_path_local, file_path),  # workspace + 相对路径
            os.path.join(workspace_path_local, "assets", file_path),  # workspace + assets + 文件名
            os.path.join("/tmp", file_path),  # /tmp 目录（上传文件可能在这里）
            os.path.join(workspace_path_local, "uploads", file_path),  # uploads 目录
        ]
        
        for path in possible_paths:
            if os.path.exists(path):
                print(f"✅ 找到文件: {path}")
                return path
        
        # 3. 如果都不存在，返回错误
        raise FileNotFoundError(
            f"文件不存在: {file_path}\n"
            f"尝试的路径:\n" + "\n".join([f"  - {p}" for p in possible_paths])
        )
    
    try:
        print(f"🔄 生成完整对账报告...")
        print(f"📊 电子支付文件: {electronic_payment_file}")
        if manual_payment_file:
            print(f"💰 人工缴费文件: {manual_payment_file}")
        
        # 解析文件路径
        workspace_path = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
        
        try:
            electronic_payment_file = resolve_file_path(electronic_payment_file)
        except FileNotFoundError as e:
            # 列出assets目录中的可用文件
            assets_dir = os.path.join(workspace_path, "assets")
            available_files = []
            if os.path.exists(assets_dir):
                for f in os.listdir(assets_dir):
                    if f.endswith(('.xlsx', '.xls', '.csv')):
                        available_files.append(f)
            
            available_hint = ""
            if available_files:
                available_hint = f"\n\n📁 可用的文件：\n" + "\n".join([f"  - {f}" for f in sorted(available_files)[:10]])
            
            return json.dumps({
                "status": "error",
                "message": f"❌ 电子支付文件读取失败\n\n{str(e)}{available_hint}\n\n💡 提示：您也可以让我生成测试文件，只需说：生成Excel格式的测试缴费文件"
            }, ensure_ascii=False, indent=2)
        
        if manual_payment_file:
            try:
                manual_payment_file = resolve_file_path(manual_payment_file)
            except FileNotFoundError as e:
                # 列出assets目录中的可用文件
                assets_dir = os.path.join(workspace_path, "assets")
                available_files = []
                if os.path.exists(assets_dir):
                    for f in os.listdir(assets_dir):
                        if f.endswith(('.xlsx', '.xls', '.csv')):
                            available_files.append(f)
                
                available_hint = ""
                if available_files:
                    available_hint = f"\n\n📁 可用的文件：\n" + "\n".join([f"  - {f}" for f in sorted(available_files)[:10]])
                
                return json.dumps({
                    "status": "error",
                    "message": f"❌ 人工缴费文件读取失败\n\n{str(e)}{available_hint}"
                }, ensure_ascii=False, indent=2)
        
        client = get_supabase_client()
        
        # ==========================================
        # 1. 读取电子支付记录
        # ==========================================
        print(f"\n📥 步骤1: 读取电子支付记录...")
        
        # 根据文件扩展名选择读取方式
        if electronic_payment_file.endswith('.csv'):
            df_electronic = pd.read_csv(electronic_payment_file, encoding='utf-8-sig')
        else:
            df_electronic = pd.read_excel(electronic_payment_file)
        
        print(f"✅ 读取到 {len(df_electronic)} 条电子支付记录")
        
        # 解析电子支付数据
        electronic_records = []
        electronic_by_student = {}
        electronic_total = Decimal('0')
        
        # 识别列名
        name_col = None
        amount_col = None
        class_col = None
        
        for col in df_electronic.columns:
            if '姓名' in str(col):
                name_col = col
            if '交易金额合计' in str(col) or '金额' in str(col):
                amount_col = col
            if '班级' in str(col) or '年级班级' in str(col):
                class_col = col
        
        print(f"📊 列名识别: 姓名={name_col}, 金额={amount_col}, 班级={class_col}")
        
        if name_col and amount_col:
            for _, row in df_electronic.iterrows():
                name = str(row[name_col]) if pd.notna(row[name_col]) else None
                amount = float(row[amount_col]) if pd.notna(row[amount_col]) else 0
                class_name = str(row[class_col]) if class_col and pd.notna(row[class_col]) else ''
                
                if name and amount > 0:
                    electronic_records.append({
                        'student_name': name,
                        'amount': amount,
                        'class_name': class_name,
                        'payment_method': 'bank_transfer',
                        'payment_type': '电子支付'
                    })
                    
                    if name not in electronic_by_student:
                        electronic_by_student[name] = {
                            'amount': Decimal('0'),
                            'class_name': class_name
                        }
                    electronic_by_student[name]['amount'] += Decimal(str(amount))
                    electronic_total += Decimal(str(amount))
        
        print(f"✅ 电子支付有效记录: {len(electronic_records)} 条，总金额 ¥{float(electronic_total):,.2f}")
        
        # ==========================================
        # 2. 导入人工缴费记录
        # ==========================================
        manual_records = []
        manual_by_student = {}
        manual_total = Decimal('0')
        imported_count = 0
        
        if manual_payment_file and os.path.exists(manual_payment_file):
            print(f"\n📥 步骤2: 导入人工缴费记录...")
            
            # 根据文件扩展名选择读取方式
            if manual_payment_file.endswith('.csv'):
                df_manual = pd.read_csv(manual_payment_file, encoding='utf-8-sig')
            else:
                df_manual = pd.read_excel(manual_payment_file)
            
            print(f"✅ 读取到 {len(df_manual)} 条人工缴费记录")
            
            # 解析人工缴费数据
            records_to_insert = []
            
            for _, row in df_manual.iterrows():
                record = {
                    'student_no': str(row.get('学号', '')) if pd.notna(row.get('学号')) else '',
                    'student_name': str(row.get('姓名', '')) if pd.notna(row.get('姓名')) else '',
                    'class_name': str(row.get('班级', '')) if pd.notna(row.get('班级')) else '',
                    'amount': float(row.get('金额', 0)) if pd.notna(row.get('金额')) else 0,
                    'payment_method': str(row.get('缴费方式', 'cash')) if pd.notna(row.get('缴费方式')) else 'cash',
                    'payment_date': str(row.get('缴费日期', datetime.now().strftime('%Y-%m-%d'))) if pd.notna(row.get('缴费日期')) else datetime.now().strftime('%Y-%m-%d'),
                    'fee_type': str(row.get('费用类型', 'tuition')) if pd.notna(row.get('费用类型')) else 'tuition',
                    'receiver': str(row.get('收款人', '')) if pd.notna(row.get('收款人')) else '',
                    'receipt_no': str(row.get('收据号', '')) if pd.notna(row.get('收据号')) else '',
                    'remarks': str(row.get('备注', '')) if pd.notna(row.get('备注')) else '',
                    'academic_year': academic_year
                }
                
                # 验证必填字段
                if record['student_name'] and record['amount'] > 0:
                    records_to_insert.append(record)
                    
                    manual_records.append({
                        'student_name': record['student_name'],
                        'amount': record['amount'],
                        'class_name': record['class_name'],
                        'payment_method': record['payment_method'],
                        'payment_type': '人工缴费'
                    })
                    
                    if record['student_name'] not in manual_by_student:
                        manual_by_student[record['student_name']] = {
                            'amount': Decimal('0'),
                            'class_name': record['class_name']
                        }
                    manual_by_student[record['student_name']]['amount'] += Decimal(str(record['amount']))
                    manual_total += Decimal(str(record['amount']))
            
            # 批量插入数据库
            if records_to_insert:
                batch_size = 100
                for i in range(0, len(records_to_insert), batch_size):
                    batch = records_to_insert[i:i+batch_size]
                    try:
                        response = client.table('manual_payments').insert(batch).execute()
                        imported_count += len(batch)
                    except Exception as e:
                        print(f"⚠️ 批次导入警告: {str(e)}")
                        continue
            
            print(f"✅ 人工缴费有效记录: {len(records_to_insert)} 条，成功导入: {imported_count} 条，总金额 ¥{float(manual_total):,.2f}")
        else:
            print(f"\n⚠️ 未提供人工缴费文件，仅统计电子支付")
            
            # 从数据库查询人工缴费记录
            print(f"📥 从数据库查询人工缴费记录...")
            response = client.table('manual_payments').select('*').eq('academic_year', academic_year).execute()
            existing_manual = response.data if response.data else []
            
            for record in existing_manual:
                name = record['student_name']
                amount = Decimal(str(record['amount']))
                
                manual_records.append({
                    'student_name': name,
                    'amount': float(amount),
                    'class_name': record.get('class_name', ''),
                    'payment_method': record.get('payment_method', 'cash'),
                    'payment_type': '人工缴费'
                })
                
                if name not in manual_by_student:
                    manual_by_student[name] = {
                        'amount': Decimal('0'),
                        'class_name': record.get('class_name', '')
                    }
                manual_by_student[name]['amount'] += amount
                manual_total += amount
            
            print(f"✅ 数据库中人工缴费记录: {len(existing_manual)} 条，总金额 ¥{float(manual_total):,.2f}")
        
        # ==========================================
        # 3. 合并统计
        # ==========================================
        print(f"\n📊 步骤3: 合并统计...")
        
        # 合并所有缴费学生
        all_paid_students = set(electronic_by_student.keys()) | set(manual_by_student.keys())
        
        # 识别仅电子支付、仅人工缴费、两种都有的学生
        electronic_only = set(electronic_by_student.keys()) - set(manual_by_student.keys())
        manual_only = set(manual_by_student.keys()) - set(electronic_by_student.keys())
        both_payment = set(electronic_by_student.keys()) & set(manual_by_student.keys())
        
        total_amount = electronic_total + manual_total
        
        print(f"✅ 统计完成:")
        print(f"   - 仅电子支付: {len(electronic_only)} 人")
        print(f"   - 仅人工缴费: {len(manual_only)} 人")
        print(f"   - 两种都有: {len(both_payment)} 人")
        print(f"   - 总缴费学生: {len(all_paid_students)} 人")
        print(f"   - 总金额: ¥{float(total_amount):,.2f}")
        
        # ==========================================
        # 4. 查询学生数据
        # ==========================================
        print(f"\n📊 步骤4: 查询学生数据...")
        
        # 查询学生总数和应缴总额
        try:
            students_response = client.table('students').select('student_no, student_name, class_name').eq('academic_year', academic_year).execute()
            total_students_count = len(students_response.data) if students_response and students_response.data else 0
            
            # 查询各班级学生数
            class_student_count = {}
            for student in (students_response.data if students_response and students_response.data else []):
                class_name = student.get('class_name', '未知班级')
                class_student_count[class_name] = class_student_count.get(class_name, 0) + 1
            
            print(f"✅ 查询到 {total_students_count} 名学生")
        except Exception as e:
            print(f"⚠️ 查询学生数据失败: {str(e)}")
            total_students_count = 0
            class_student_count = {}
            students_response = None
        
        # ==========================================
        # 5. 生成Excel报告
        # ==========================================
        print(f"\n📄 步骤5: 生成Excel报告...")
        
        wb = Workbook()
        
        # Sheet 1: 总体统计
        ws1 = wb.active
        ws1.title = "总体统计"
        
        # 标题
        ws1['A1'] = "完整缴费对账报告"
        ws1['A1'].font = Font(size=18, bold=True)
        ws1.merge_cells('A1:F1')
        
        ws1['A2'] = f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        ws1['A2'].font = Font(size=10, italic=True)
        
        # 电子支付统计
        ws1['A4'] = "一、电子支付统计"
        ws1['A4'].font = Font(size=14, bold=True)
        
        ws1['A5'] = "缴费学生数"
        ws1['B5'] = len(electronic_by_student)
        ws1['A6'] = "总金额"
        ws1['B6'] = f"¥{float(electronic_total):,.2f}"
        
        # 人工缴费统计
        ws1['A8'] = "二、人工缴费统计"
        ws1['A8'].font = Font(size=14, bold=True)
        
        ws1['A9'] = "缴费学生数"
        ws1['B9'] = len(manual_by_student)
        ws1['A10'] = "总金额"
        ws1['B10'] = f"¥{float(manual_total):,.2f}"
        
        if imported_count > 0:
            ws1['A11'] = "本次导入"
            ws1['B11'] = f"{imported_count} 条"
        
        # 合并统计
        ws1['A13'] = "三、合并统计"
        ws1['A13'].font = Font(size=14, bold=True)
        
        ws1['A14'] = "总缴费学生数"
        ws1['B14'] = len(all_paid_students)
        ws1['A15'] = "仅电子支付"
        ws1['B15'] = len(electronic_only)
        ws1['A16'] = "仅人工缴费"
        ws1['B16'] = len(manual_only)
        ws1['A17'] = "两种都有"
        ws1['B17'] = len(both_payment)
        ws1['A18'] = "缴费总金额"
        ws1['B18'] = f"¥{float(total_amount):,.2f}"
        
        # Sheet 2: 完整缴费明细
        ws2 = wb.create_sheet("班级汇总")
        
        # 按班级分组统计
        class_summary = {}
        for student_name in all_paid_students:
            electronic_amt = electronic_by_student.get(student_name, {}).get('amount', Decimal('0'))
            manual_amt = manual_by_student.get(student_name, {}).get('amount', Decimal('0'))
            class_name = electronic_by_student.get(student_name, {}).get('class_name') or manual_by_student.get(student_name, {}).get('class_name', '未知班级')
            
            if class_name not in class_summary:
                class_summary[class_name] = {
                    'total_students': 0,
                    'paid_students': 0,
                    'electronic_amount': Decimal('0'),
                    'manual_amount': Decimal('0'),
                    'electronic_count': 0,
                    'manual_count': 0
                }
            
            class_summary[class_name]['paid_students'] += 1
            class_summary[class_name]['electronic_amount'] += electronic_amt
            class_summary[class_name]['manual_amount'] += manual_amt
            if electronic_amt > 0:
                class_summary[class_name]['electronic_count'] += 1
            if manual_amt > 0:
                class_summary[class_name]['manual_count'] += 1
        
        # 从数据库补充班级学生总数
        # 如果数据库中没有学生信息，使用合理的假设（每班约40人）
        default_class_size = 40  # 默认班级人数
        
        for class_name, stats in class_summary.items():
            if class_name in class_student_count:
                stats['total_students'] = class_student_count[class_name]
            else:
                # 如果数据库中没有该班级的信息，使用默认班级人数
                # 但要确保不小于已缴费人数
                stats['total_students'] = max(stats['paid_students'], default_class_size)
        
        headers = ['序号', '班级', '班级人数', '已缴费人数', '缴费率', '电子支付金额', '人工缴费金额', '总金额', '电子支付人数', '人工缴费人数']
        for col, header in enumerate(headers, start=1):
            ws2.cell(row=1, column=col, value=header)
            ws2.cell(row=1, column=col).font = Font(bold=True)
        
        row_idx = 2
        for idx, (class_name, stats) in enumerate(sorted(class_summary.items()), start=1):
            payment_rate = (stats['paid_students'] / stats['total_students'] * 100) if stats['total_students'] > 0 else 100
            class_total_amount = stats['electronic_amount'] + stats['manual_amount']
            
            ws2.cell(row=row_idx, column=1, value=idx)
            ws2.cell(row=row_idx, column=2, value=class_name)
            ws2.cell(row=row_idx, column=3, value=stats['total_students'])
            ws2.cell(row=row_idx, column=4, value=stats['paid_students'])
            ws2.cell(row=row_idx, column=5, value=f"{payment_rate:.1f}%")
            ws2.cell(row=row_idx, column=6, value=f"¥{float(stats['electronic_amount']):,.2f}")
            ws2.cell(row=row_idx, column=7, value=f"¥{float(stats['manual_amount']):,.2f}")
            ws2.cell(row=row_idx, column=8, value=f"¥{float(class_total_amount):,.2f}")
            ws2.cell(row=row_idx, column=9, value=stats['electronic_count'])
            ws2.cell(row=row_idx, column=10, value=stats['manual_count'])
            row_idx += 1
        
        # Sheet 3: 所有学生缴费明细（包含未缴费学生）
        ws3 = wb.create_sheet("所有学生缴费明细")
        
        # 合并所有学生（包括未缴费的）
        all_students = set(all_paid_students)
        unpaid_students = set()
        
        # 从数据库获取所有学生
        if students_response and students_response.data:
            for student in students_response.data:
                student_name = student.get('student_name')
                if student_name and student_name not in all_students:
                    all_students.add(student_name)
                    unpaid_students.add(student_name)
        
        headers = ['序号', '学生姓名', '班级', '电子支付金额', '人工缴费金额', '总金额', '缴费方式', '缴费状态']
        for col, header in enumerate(headers, start=1):
            ws3.cell(row=1, column=col, value=header)
            ws3.cell(row=1, column=col).font = Font(bold=True)
        
        row_idx = 2
        for idx, student_name in enumerate(sorted(all_students), start=1):
            electronic_amt = electronic_by_student.get(student_name, {}).get('amount', Decimal('0'))
            manual_amt = manual_by_student.get(student_name, {}).get('amount', Decimal('0'))
            class_name = electronic_by_student.get(student_name, {}).get('class_name') or manual_by_student.get(student_name, {}).get('class_name', '')
            
            # 如果没有班级信息，尝试从数据库获取
            if not class_name and students_response and students_response.data:
                for student in students_response.data:
                    if student.get('student_name') == student_name:
                        class_name = student.get('class_name', '')
                        break
            
            # 判断缴费方式
            payment_methods = []
            if electronic_amt > 0:
                payment_methods.append('电子支付')
            if manual_amt > 0:
                payment_methods.append('人工缴费')
            
            # 判断缴费状态
            payment_status = '已缴费' if student_name not in unpaid_students else '未缴费'
            student_total_amount = electronic_amt + manual_amt
            
            ws3.cell(row=row_idx, column=1, value=idx)
            ws3.cell(row=row_idx, column=2, value=student_name)
            ws3.cell(row=row_idx, column=3, value=class_name)
            ws3.cell(row=row_idx, column=4, value=f"¥{float(electronic_amt):,.2f}" if electronic_amt > 0 else "¥0.00")
            ws3.cell(row=row_idx, column=5, value=f"¥{float(manual_amt):,.2f}" if manual_amt > 0 else "¥0.00")
            ws3.cell(row=row_idx, column=6, value=f"¥{float(student_total_amount):,.2f}")
            ws3.cell(row=row_idx, column=7, value=' + '.join(payment_methods) if payment_methods else '无')
            ws3.cell(row=row_idx, column=8, value=payment_status)
            
            # 未缴费学生标红
            if payment_status == '未缴费':
                for col in range(1, 9):
                    ws3.cell(row=row_idx, column=col).font = Font(color="FF0000")
            
            row_idx += 1
        
        # Sheet 4: 电子支付明细
        ws4 = wb.create_sheet("电子支付明细")
        
        headers = ['序号', '学生姓名', '班级', '金额', '支付类型']
        for col, header in enumerate(headers, start=1):
            ws4.cell(row=1, column=col, value=header)
            ws4.cell(row=1, column=col).font = Font(bold=True)
        
        for row_idx, record in enumerate(electronic_records, start=2):
            ws4.cell(row=row_idx, column=1, value=row_idx - 1)
            ws4.cell(row=row_idx, column=2, value=record['student_name'])
            ws4.cell(row=row_idx, column=3, value=record['class_name'])
            ws4.cell(row=row_idx, column=4, value=f"¥{record['amount']:,.2f}")
            ws4.cell(row=row_idx, column=5, value=record['payment_type'])
        
        # Sheet 5: 人工缴费明细
        if manual_records:
            ws5 = wb.create_sheet("人工缴费明细")
            
            headers = ['序号', '学生姓名', '班级', '金额', '缴费方式', '缴费类型']
            for col, header in enumerate(headers, start=1):
                ws5.cell(row=1, column=col, value=header)
                ws5.cell(row=1, column=col).font = Font(bold=True)
            
            for row_idx, record in enumerate(manual_records, start=2):
                ws5.cell(row=row_idx, column=1, value=row_idx - 1)
                ws5.cell(row=row_idx, column=2, value=record['student_name'])
                ws5.cell(row=row_idx, column=3, value=record['class_name'])
                ws5.cell(row=row_idx, column=4, value=f"¥{record['amount']:,.2f}")
                ws5.cell(row=row_idx, column=5, value=record['payment_method'])
                ws5.cell(row=row_idx, column=6, value=record['payment_type'])
        
        # Sheet 6: 未缴费学生清单
        if unpaid_students:
            ws6 = wb.create_sheet("未缴费学生清单")
            
            headers = ['序号', '学生姓名', '班级', '应缴金额', '已缴金额', '欠费金额']
            for col, header in enumerate(headers, start=1):
                ws6.cell(row=1, column=col, value=header)
                ws6.cell(row=1, column=col).font = Font(bold=True)
            
            # 标准应缴金额
            standard_amount = Decimal('10600')  # 学费5000 + 住宿费2800 + 餐费2000 + 教材费800
            
            row_idx = 2
            for idx, student_name in enumerate(sorted(unpaid_students), start=1):
                # 获取班级信息
                class_name = ''
                if students_response and students_response.data:
                    for student in students_response.data:
                        if student.get('student_name') == student_name:
                            class_name = student.get('class_name', '')
                            break
                
                ws6.cell(row=row_idx, column=1, value=idx)
                ws6.cell(row=row_idx, column=2, value=student_name)
                ws6.cell(row=row_idx, column=3, value=class_name)
                ws6.cell(row=row_idx, column=4, value=f"¥{float(standard_amount):,.2f}")
                ws6.cell(row=row_idx, column=5, value="¥0.00")
                ws6.cell(row=row_idx, column=6, value=f"¥{float(standard_amount):,.2f}")
                row_idx += 1
        
        # 保存文件
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = f"/tmp/complete_reconciliation_report_{timestamp}.xlsx"
        wb.save(output_file)
        
        print(f"✅ 完整对账报告已生成")
        
        # 上传到对象存储并获取下载链接
        print(f"\n📤 正在上传报告...")
        download_url = upload_report_to_storage(output_file)
        
        # ==========================================
        # 6. 数据分析
        # ==========================================
        print(f"\n📊 步骤6: 生成数据分析...")
        
        # 计算真实的学生总数和未缴费人数
        real_total_students = 0
        real_unpaid_count = 0
        
        if class_summary:
            real_total_students = sum([stats['total_students'] for stats in class_summary.values()])
            real_unpaid_count = real_total_students - len(all_paid_students)
        else:
            real_total_students = total_students_count if total_students_count > 0 else len(all_paid_students)
            real_unpaid_count = total_students_count - len(all_paid_students) if total_students_count > 0 else 0
        
        # 计算缴费率（基于班级汇总数据）
        if class_summary:
            # 从班级汇总中计算真实的缴费率
            total_students_in_classes = sum([stats['total_students'] for stats in class_summary.values()])
            total_paid_in_classes = sum([stats['paid_students'] for stats in class_summary.values()])
            payment_rate = (total_paid_in_classes / total_students_in_classes * 100) if total_students_in_classes > 0 else 0
        else:
            # 如果没有班级数据，使用数据库查询结果
            payment_rate = (len(all_paid_students) / total_students_count * 100) if total_students_count > 0 else 0
        
        # 按班级统计缴费情况
        class_payment_stats = {}
        for student_name, info in electronic_by_student.items():
            class_name = info.get('class_name', '未知班级')
            if class_name not in class_payment_stats:
                class_payment_stats[class_name] = {
                    'electronic_count': 0,
                    'electronic_amount': Decimal('0'),
                    'manual_count': 0,
                    'manual_amount': Decimal('0')
                }
            class_payment_stats[class_name]['electronic_count'] += 1
            class_payment_stats[class_name]['electronic_amount'] += info['amount']
        
        for student_name, info in manual_by_student.items():
            class_name = info.get('class_name', '未知班级')
            if class_name not in class_payment_stats:
                class_payment_stats[class_name] = {
                    'electronic_count': 0,
                    'electronic_amount': Decimal('0'),
                    'manual_count': 0,
                    'manual_amount': Decimal('0')
                }
            class_payment_stats[class_name]['manual_count'] += 1
            class_payment_stats[class_name]['manual_amount'] += info['amount']
        
        # 人工缴费占比
        manual_ratio = (manual_total / total_amount * 100) if total_amount > 0 else 0
        
        # 分析建议
        analysis_insights = []
        
        # 1. 缴费率分析
        if payment_rate < 80:
            analysis_insights.append({
                "type": "warning",
                "title": "缴费率偏低",
                "content": f"当前缴费率为{payment_rate:.1f}%，低于80%，建议加强催缴工作"
            })
        elif payment_rate < 95:
            analysis_insights.append({
                "type": "info",
                "title": "缴费率良好",
                "content": f"当前缴费率为{payment_rate:.1f}%，处于正常水平"
            })
        else:
            analysis_insights.append({
                "type": "success",
                "title": "缴费率优秀",
                "content": f"当前缴费率达到{payment_rate:.1f}%，缴费工作完成出色"
            })
        
        # 2. 人工缴费占比分析
        if manual_ratio > 30:
            analysis_insights.append({
                "type": "warning",
                "title": "人工缴费占比较高",
                "content": f"人工缴费占比{manual_ratio:.1f}%，建议推广电子支付以提高效率"
            })
        else:
            analysis_insights.append({
                "type": "info",
                "title": "缴费方式分布",
                "content": f"电子支付占比{(100-manual_ratio):.1f}%，人工缴费占比{manual_ratio:.1f}%，结构合理"
            })
        
        # 3. 班级缴费情况分析
        if class_summary:
            # 使用班级汇总数据计算真实的缴费率
            class_rates = []
            for class_name, stats in class_summary.items():
                rate = (stats['paid_students'] / stats['total_students'] * 100) if stats['total_students'] > 0 else 0
                class_rates.append({
                    'class_name': class_name,
                    'payment_rate': rate,
                    'paid_count': stats['paid_students'],
                    'total_amount': float(stats['electronic_amount'] + stats['manual_amount'])
                })
            
            class_rates.sort(key=lambda x: x['payment_rate'])
            
            if class_rates and class_rates[0]['payment_rate'] < 70:
                low_rate_classes = [c for c in class_rates if c['payment_rate'] < 70]
                class_names = [c['class_name'] for c in low_rate_classes if c['class_name']]
                if class_names:
                    analysis_insights.append({
                        "type": "warning",
                        "title": "部分班级缴费率偏低",
                        "content": f"以下班级缴费率低于70%：{', '.join(class_names)}，建议重点关注"
                    })
        
        # 4. 双渠道缴费学生分析
        if both_payment:
            analysis_insights.append({
                "type": "info",
                "title": "双渠道缴费学生",
                "content": f"有{len(both_payment)}名学生同时使用电子支付和人工缴费，请核实是否存在重复缴费"
            })
        
        # 5. 未缴费学生统计
        if real_total_students > 0 and real_unpaid_count > 0:
            analysis_insights.append({
                "type": "action",
                "title": "催缴建议",
                "content": f"还有{real_unpaid_count}名学生未缴费，建议生成催缴通知并跟踪催缴进度"
            })
        
        print(f"✅ 数据分析完成，生成{len(analysis_insights)}条分析建议")
        
        # ==========================================
        # 7. 返回结果
        # ==========================================
        result = {
            "status": "success",
            "download_url": download_url,
            "summary": {
                "electronic_payment": {
                    "student_count": len(electronic_by_student),
                    "total_amount": float(electronic_total),
                    "record_count": len(electronic_records)
                },
                "manual_payment": {
                    "student_count": len(manual_by_student),
                    "total_amount": float(manual_total),
                    "record_count": len(manual_records),
                    "imported_count": imported_count
                },
                "merged": {
                    "total_students": len(all_paid_students),
                    "electronic_only": len(electronic_only),
                    "manual_only": len(manual_only),
                    "both_payment": len(both_payment),
                    "total_amount": float(total_amount)
                },
                "payment_rate": round(payment_rate, 1),
                "total_students_count": real_total_students,
                "unpaid_count": real_unpaid_count
            },
            "analysis": analysis_insights,
            "class_statistics": class_rates[:10] if class_rates else []  # 返回前10个班级统计
        }
        
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 生成对账报告失败: {str(e)}"
        print(error_msg)
        import traceback
        traceback.print_exc()
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


@tool
@observe
def export_unpaid_students(
    grade: Optional[str] = None,
    academic_year: str = "2024-2025",
    runtime: ToolRuntime = None
) -> str:
    """
    从数据库导出未缴费学生清单
    
    直接从数据库查询学生信息和缴费记录，无需外部文件。
    支持按年级筛选，生成包含所有未缴费学生明细的Excel报告。
    
    Args:
        grade: 年级筛选（如"一年级"、"高二"等），不传则导出全部
        academic_year: 学年（默认2024-2025）
    
    Returns:
        未缴费学生清单报告信息（JSON格式，包含下载链接）
    """
    try:
        print(f"🔄 导出未缴费学生清单...")
        print(f"📊 筛选条件: 年级={grade or '全部'}, 学年={academic_year}")
        
        client = get_supabase_client()
        
        # ==========================================
        # 1. 查询所有学生
        # ==========================================
        print(f"\n📥 步骤1: 查询学生信息...")
        
        try:
            # 查询学生表
            students_query = client.table('students').select('*')
            
            # 如果指定了年级，进行筛选
            if grade:
                # 尝试从grade字段或class_name字段筛选
                students_query = students_query.or_(f'grade.eq.{grade},class_name.ilike.%{grade}%')
            
            students_response = students_query.execute()
            all_students = students_response.data if students_response and students_response.data else []
            
            print(f"✅ 查询到 {len(all_students)} 名学生")
            
            if not all_students:
                return json.dumps({
                    "status": "warning",
                    "message": f"未找到学生信息。请先导入学生数据。\n\n提示：可在【学生管理】中导入学生信息。"
                }, ensure_ascii=False, indent=2)
                
        except Exception as e:
            print(f"⚠️ 查询学生信息失败: {str(e)}")
            return json.dumps({
                "status": "error",
                "message": f"查询学生信息失败：{str(e)}"
            }, ensure_ascii=False, indent=2)
        
        # ==========================================
        # 2. 查询所有缴费记录
        # ==========================================
        print(f"\n💰 步骤2: 查询缴费记录...")
        
        paid_student_ids = set()
        paid_student_names = set()
        
        # 查询 manual_payments 表（包含所有缴费记录）
        try:
            manual_payments_response = client.table('manual_payments').select('student_no, student_name').execute()
            if manual_payments_response and manual_payments_response.data:
                for record in manual_payments_response.data:
                    if record.get('student_name'):
                        paid_student_names.add(record['student_name'])
                    if record.get('student_no'):
                        paid_student_ids.add(record['student_no'])
                print(f"  - manual_payments: {len(manual_payments_response.data)} 条记录")
                print(f"    已缴费学生ID示例: {list(paid_student_ids)[:5]}")
                print(f"    已缴费学生姓名示例: {list(paid_student_names)[:5]}")
        except Exception as e:
            print(f"  ⚠️ 查询manual_payments失败: {str(e)}")
        
        print(f"✅ 共找到 {len(paid_student_names)} 名已缴费学生")
        
        # ==========================================
        # 3. 筛选未缴费学生
        # ==========================================
        print(f"\n🔍 步骤3: 筛选未缴费学生...")
        
        unpaid_students = []
        for student in all_students:
            student_id = str(student.get('id', student.get('student_id', '')))
            student_name = student.get('name', student.get('student_name', ''))
            class_name = student.get('class_name', '')
            grade_level = student.get('grade', '')
            
            # 判断是否已缴费（通过ID或姓名）
            is_paid = (student_id in paid_student_ids) or (student_name in paid_student_names)
            
            if not is_paid:
                unpaid_students.append({
                    'student_id': student_id,
                    'student_name': student_name,
                    'class_name': class_name,
                    'grade': grade_level,
                    'gender': student.get('gender', ''),
                    'student_no': student.get('student_no', student.get('student_number', ''))
                })
        
        print(f"✅ 找到 {len(unpaid_students)} 名未缴费学生")
        
        # ==========================================
        # 4. 生成Excel报告
        # ==========================================
        print(f"\n📄 步骤4: 生成Excel报告...")
        
        # 创建临时文件
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        grade_suffix = f"_{grade}" if grade else "_全部年级"
        filename = f"未缴费学生清单{grade_suffix}_{timestamp}.xlsx"
        temp_file_path = f"/tmp/{filename}"
        
        wb = Workbook()
        
        # Sheet 1: 未缴费学生清单
        ws1 = wb.active
        ws1.title = "未缴费学生清单"
        
        # 标题
        ws1['A1'] = "未缴费学生清单"
        ws1['A1'].font = Font(size=16, bold=True)
        ws1.merge_cells('A1:F1')
        
        # 统计信息
        ws1['A2'] = f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        ws1['A2'].font = Font(size=10, italic=True)
        ws1['A3'] = f"筛选条件: {grade or '全部年级'} | 学年: {academic_year}"
        ws1['A3'].font = Font(size=10, italic=True)
        ws1['A4'] = f"未缴费学生数: {len(unpaid_students)} 人"
        ws1['A4'].font = Font(size=10, bold=True, color="FF0000")
        
        # 表头
        headers = ['序号', '学号', '姓名', '班级', '年级', '性别']
        for col_idx, header in enumerate(headers, start=1):
            cell = ws1.cell(row=6, column=col_idx)
            cell.value = header
            cell.font = Font(bold=True, size=11)
            cell.fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
            cell.font = Font(bold=True, size=11, color="FFFFFF")
            cell.alignment = Alignment(horizontal='center', vertical='center')
        
        # 数据行
        for row_idx, student in enumerate(unpaid_students, start=7):
            ws1.cell(row=row_idx, column=1).value = row_idx - 6  # 序号
            ws1.cell(row=row_idx, column=2).value = student['student_no']
            ws1.cell(row=row_idx, column=3).value = student['student_name']
            ws1.cell(row=row_idx, column=4).value = student['class_name']
            ws1.cell(row=row_idx, column=5).value = student['grade']
            ws1.cell(row=row_idx, column=6).value = student['gender']
        
        # 调整列宽
        ws1.column_dimensions['A'].width = 8
        ws1.column_dimensions['B'].width = 15
        ws1.column_dimensions['C'].width = 12
        ws1.column_dimensions['D'].width = 20
        ws1.column_dimensions['E'].width = 12
        ws1.column_dimensions['F'].width = 8
        
        # Sheet 2: 按班级统计
        ws2 = wb.create_sheet(title="班级统计")
        
        # 统计各班级未缴费人数
        class_stats = {}
        for student in unpaid_students:
            class_name = student['class_name'] or '未知班级'
            if class_name not in class_stats:
                class_stats[class_name] = {'count': 0, 'students': []}
            class_stats[class_name]['count'] += 1
            class_stats[class_name]['students'].append(student['student_name'])
        
        # 标题
        ws2['A1'] = "各班级未缴费统计"
        ws2['A1'].font = Font(size=16, bold=True)
        ws2.merge_cells('A1:C1')
        
        # 表头
        ws2['A3'] = "班级"
        ws2['B3'] = "未缴费人数"
        ws2['C3'] = "学生名单"
        for col in ['A', 'B', 'C']:
            ws2[f'{col}3'].font = Font(bold=True, size=11)
            ws2[f'{col}3'].fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
            ws2[f'{col}3'].font = Font(bold=True, size=11, color="FFFFFF")
        
        # 数据
        row_idx = 4
        for class_name, stats in sorted(class_stats.items()):
            ws2.cell(row=row_idx, column=1).value = class_name
            ws2.cell(row=row_idx, column=2).value = stats['count']
            ws2.cell(row=row_idx, column=3).value = ', '.join(stats['students'])
            row_idx += 1
        
        # 调整列宽
        ws2.column_dimensions['A'].width = 20
        ws2.column_dimensions['B'].width = 15
        ws2.column_dimensions['C'].width = 50
        
        # 保存文件
        wb.save(temp_file_path)
        print(f"✅ Excel报告已生成: {temp_file_path}")
        
        # ==========================================
        # 5. 上传到对象存储
        # ==========================================
        print(f"\n📤 步骤5: 上传到对象存储...")
        
        download_url = upload_report_to_storage(temp_file_path)
        
        # 清理临时文件
        try:
            os.remove(temp_file_path)
        except:
            pass
        
        # ==========================================
        # 6. 返回结果
        # ==========================================
        result = {
            "status": "success",
            "download_url": download_url,
            "summary": {
                "total_students": len(all_students),
                "paid_students": len(paid_student_names),
                "unpaid_students": len(unpaid_students),
                "payment_rate": round((len(paid_student_names) / len(all_students) * 100) if all_students else 0, 1),
                "grade_filter": grade,
                "academic_year": academic_year
            },
            "class_statistics": [
                {
                    "class_name": class_name,
                    "unpaid_count": stats['count']
                }
                for class_name, stats in sorted(class_stats.items())
            ]
        }
        
        print(f"\n✅ 导出完成！")
        print(f"📥 下载链接: {download_url}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 导出未缴费学生清单失败: {str(e)}"
        print(error_msg)
        import traceback
        traceback.print_exc()
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


@tool
@observe
def query_class_payment_status(
    class_name: str,
    academic_year: str = "2024-2025",
    runtime: ToolRuntime = None
) -> str:
    """
    查询指定班级的缴费情况（包含详细统计和学生名单）
    
    该工具会：
    1. 从学生表查询班级学生总数
    2. 从缴费记录表查询已缴费学生
    3. 计算缴费率和统计信息
    4. 列出已缴费和未缴费学生名单
    
    数据来源：
    - 学生信息：students 表
    - 缴费记录：manual_payments 表 + fee_collections 表（如有）
    
    Args:
        class_name: 班级名称（如"一年级三班"）
        academic_year: 学年（默认2024-2025）
    
    Returns:
        班级缴费情况（JSON格式）
    """
    try:
        print(f"🔍 查询班级缴费情况: {class_name}")
        
        client = get_supabase_client()
        
        # ==========================================
        # 1. 查询班级学生信息
        # ==========================================
        print(f"\n📋 步骤1: 查询班级学生信息...")
        
        students_response = client.table('students').select('*')\
            .ilike('class_name', f'%{class_name}%')\
            .execute()
        
        students = students_response.data if students_response and students_response.data else []
        students_by_id = {s['id']: s for s in students}
        students_by_name = {s['name']: s for s in students}
        
        print(f"✅ 班级学生总数: {len(students)}")
        
        # ==========================================
        # 2. 查询缴费记录
        # ==========================================
        print(f"\n💰 步骤2: 查询缴费记录...")
        
        # 查询 manual_payments 表
        manual_payments_response = client.table('manual_payments').select('*')\
            .ilike('class_name', f'%{class_name}%')\
            .eq('academic_year', academic_year)\
            .execute()
        
        manual_payments = manual_payments_response.data if manual_payments_response and manual_payments_response.data else []
        print(f"  - manual_payments: {len(manual_payments)} 条记录")
        
        # 查询 fee_collections 表（如果存在）
        fee_collections = []
        try:
            fee_response = client.table('fee_collections').select('*')\
                .ilike('class_name', f'%{class_name}%')\
                .eq('academic_year', academic_year)\
                .execute()
            fee_collections = fee_response.data if fee_response and fee_response.data else []
            print(f"  - fee_collections: {len(fee_collections)} 条记录")
        except Exception as e:
            print(f"  ⚠️ fee_collections表查询失败: {str(e)}")
        
        # ==========================================
        # 3. 统计已缴费学生
        # ==========================================
        print(f"\n📊 步骤3: 统计缴费情况...")
        
        paid_students = {}  # {student_no: {name, total_amount, payment_methods}}
        
        # 统计 manual_payments
        for record in manual_payments:
            student_no = record.get('student_no')
            student_name = record.get('student_name')
            amount = float(record.get('amount', 0))
            payment_method = record.get('payment_method', '人工缴费')
            
            if not student_no and not student_name:
                continue
            
            # 使用学号作为主键，如果没有学号则使用姓名
            key = student_no if student_no else student_name
            
            if key not in paid_students:
                paid_students[key] = {
                    'student_no': student_no,
                    'student_name': student_name,
                    'class_name': record.get('class_name', class_name),
                    'total_amount': 0,
                    'payment_methods': set(),
                    'fee_types': set()
                }
            
            paid_students[key]['total_amount'] += amount
            paid_students[key]['payment_methods'].add(payment_method)
            if record.get('fee_type'):
                paid_students[key]['fee_types'].add(record.get('fee_type'))
        
        # 统计 fee_collections
        for record in fee_collections:
            student_no = record.get('student_no')
            student_name = record.get('student_name')
            amount = float(record.get('paid_amount', 0))
            
            if not student_no and not student_name:
                continue
            
            key = student_no if student_no else student_name
            
            if key not in paid_students:
                paid_students[key] = {
                    'student_no': student_no,
                    'student_name': student_name,
                    'class_name': record.get('class_name', class_name),
                    'total_amount': 0,
                    'payment_methods': set(),
                    'fee_types': set()
                }
            
            paid_students[key]['total_amount'] += amount
            paid_students[key]['payment_methods'].add('电子支付')
            if record.get('fee_type'):
                paid_students[key]['fee_types'].add(record.get('fee_type'))
        
        # ==========================================
        # 4. 区分已缴费和未缴费学生
        # ==========================================
        print(f"\n📝 步骤4: 整理学生名单...")
        
        paid_student_list = []
        unpaid_student_list = []
        
        # 已缴费学生（从缴费记录中提取）
        for key, info in paid_students.items():
            # 检查学生是否在学生表中
            student_info = students_by_id.get(info['student_no']) or students_by_name.get(info['student_name'])
            
            paid_student_list.append({
                'student_no': info['student_no'] or (student_info.get('id') if student_info else ''),
                'student_name': info['student_name'],
                'class_name': info['class_name'],
                'total_amount': info['total_amount'],
                'payment_methods': list(info['payment_methods']),
                'in_student_table': student_info is not None
            })
        
        # 未缴费学生（学生表中有，但缴费记录中没有）
        paid_student_names = {info['student_name'] for info in paid_students.values()}
        paid_student_ids = {info['student_no'] for info in paid_students.values() if info['student_no']}
        
        for student in students:
            if student['id'] not in paid_student_ids and student['name'] not in paid_student_names:
                unpaid_student_list.append({
                    'student_no': student['id'],
                    'student_name': student['name'],
                    'class_name': student.get('class_name', class_name)
                })
        
        # ==========================================
        # 5. 计算统计数据
        # ==========================================
        total_students = len(students)
        paid_count = len(paid_student_list)
        unpaid_count = len(unpaid_student_list)
        payment_rate = (paid_count / total_students * 100) if total_students > 0 else 0
        total_amount = sum(info['total_amount'] for info in paid_student_list)
        
        print(f"✅ 统计完成:")
        print(f"  - 班级学生总数: {total_students}")
        print(f"  - 已缴费人数: {paid_count}")
        print(f"  - 未缴费人数: {unpaid_count}")
        print(f"  - 缴费率: {payment_rate:.1f}%")
        print(f"  - 总缴费金额: ¥{total_amount:,.2f}")
        
        # ==========================================
        # 6. 返回结果（优化：限制学生名单数量，避免Token超限）
        # ==========================================
        max_student_count = 20  # 每类最多返回20名学生
        
        result = {
            "status": "success",
            "class_name": class_name,
            "academic_year": academic_year,
            "summary": {
                "total_students": total_students,
                "paid_count": paid_count,
                "unpaid_count": unpaid_count,
                "payment_rate": round(payment_rate, 1),
                "total_amount": round(total_amount, 2)
            },
            "paid_students_sample": sorted(paid_student_list, key=lambda x: x['student_name'])[:max_student_count],
            "unpaid_students_sample": sorted(unpaid_student_list, key=lambda x: x['student_name'])[:max_student_count],
            "note": f"仅显示前{max_student_count}名学生样例，完整名单请调用 export_unpaid_students 导出Excel文件" if max(paid_count, unpaid_count) > max_student_count else "",
            "warnings": []
        }
        
        # 添加警告信息
        # 检查是否有学生在缴费记录中但不在学生表中
        external_students = [s for s in paid_student_list if not s.get('in_student_table')]
        if external_students:
            result["warnings"].append({
                "type": "data_inconsistency",
                "message": f"有{len(external_students)}名学生的缴费记录存在，但学生信息表中无对应记录",
                "students": [s['student_name'] for s in external_students]
            })
        
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 查询班级缴费情况失败: {str(e)}"
        print(error_msg)
        import traceback
        traceback.print_exc()
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)
