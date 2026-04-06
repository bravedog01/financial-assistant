# pyright: reportOptionalMemberAccess=false, reportGeneralTypeIssues=false, reportAttributeAccessIssue=false, reportOptionalSubscript=false, reportOptionalCall=false, reportOptionalIterable=false, reportOptionalContextManager=false, reportOptionalOperand=false, reportIndexIssue=false, reportCallIssue=false, reportOperatorIssue=false, reportAssignmentType=false, reportArgumentType=false, reportReturnType=false
"""
学生缴费对账工具集
支持班级收费汇总、银行流水对账、未缴费学生查询等功能
"""
from langchain.tools import tool, ToolRuntime
from typing import Optional, List, Dict, Any
from storage.database.supabase_client import get_supabase_client
from postgrest.exceptions import APIError
from cozeloop.decorator import observe
from coze_coding_utils.runtime_ctx.context import new_context
import pandas as pd
import json
import os
import tempfile
from datetime import datetime
from decimal import Decimal
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.chart import BarChart, PieChart, Reference


# ============================================
# 1. Excel/CSV 解析工具
# ============================================

@tool
@observe
def parse_class_payment_excel(
    file_path: str,
    runtime: ToolRuntime = None
) -> str:
    """
    解析班级收费汇总Excel文件
    
    Args:
        file_path: Excel文件路径（支持相对路径，如 assets/班级收费汇总.xlsx）
    
    Returns:
        解析结果摘要（JSON格式）
    """
    try:
        print(f"📁 开始解析班级收费汇总文件: {file_path}")
        
        # 处理相对路径
        if not os.path.isabs(file_path):
            workspace_path = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
            file_path = os.path.join(workspace_path, file_path)
        
        # 读取Excel文件
        df = pd.read_excel(file_path)
        
        print(f"✅ 读取到 {len(df)} 条缴费记录")
        
        # 统计分析
        total_students = df['姓名'].nunique()
        total_amount = df['交易金额合计'].sum() if '交易金额合计' in df.columns else 0
        paid_students = df[df['交易金额合计'] > 0]['姓名'].nunique() if '交易金额合计' in df.columns else 0
        
        # 按学部分组统计
        if '学部' in df.columns:
            dept_stats = df.groupby('学部').agg({
                '姓名': 'nunique',
                '交易金额合计': 'sum'
            }).to_dict()
        else:
            dept_stats = {}
        
        result = {
            "status": "success",
            "total_records": len(df),
            "total_students": total_students,
            "paid_students": paid_students,
            "unpaid_students": total_students - paid_students,
            "total_amount": float(total_amount),
            "columns": df.columns.tolist(),
            "sample_data": df.head(3).to_dict('records'),
            "department_stats": dept_stats
        }
        
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 解析失败: {str(e)}"
        print(error_msg)
        return error_msg


# ============================================
# 5. 人工缴费管理工具
# ============================================

@tool
@observe
def add_manual_payment_record(
    student_no: str,
    student_name: str,
    amount: float,
    payment_method: str,
    payment_date: str,
    fee_type: str = "tuition",
    class_name: Optional[str] = None,
    receiver: Optional[str] = None,
    receipt_no: Optional[str] = None,
    remarks: Optional[str] = None,
    academic_year: str = "2024-2025",
    runtime: ToolRuntime = None
) -> str:
    """
    添加单条人工缴费记录（自动检查重复并分析缴费情况）
    
    Args:
        student_no: 学号
        student_name: 学生姓名
        amount: 缴费金额
        payment_method: 缴费方式（cash/wechat/alipay/bank_transfer）
        payment_date: 缴费日期（格式：YYYY-MM-DD）
        fee_type: 费用类型（tuition/accommodation/meal/materials，默认tuition）
        class_name: 班级名称（可选）
        receiver: 收款人（可选）
        receipt_no: 收据号（可选）
        remarks: 备注（可选）
        academic_year: 学年（默认2024-2025）
    
    Returns:
        添加结果及缴费分析（JSON格式）
    """
    try:
        print(f"💰 添加人工缴费记录: {student_name} - ¥{amount}")
        
        client = get_supabase_client()
        
        # 1. 先检查是否存在重复缴费
        fee_standards = {
            'tuition': Decimal('5000'),
            'accommodation': Decimal('2800'),
            'meal': Decimal('2000'),
            'materials': Decimal('800')
        }
        
        # 查询已有缴费记录
        manual_payments = client.table('manual_payments').select('amount')\
            .eq('student_no', student_no)\
            .eq('fee_type', fee_type)\
            .eq('academic_year', academic_year)\
            .execute()
        
        fee_collections = client.table('fee_collections').select('paid_amount')\
            .eq('student_no', student_no)\
            .eq('fee_type', fee_type)\
            .eq('academic_year', academic_year)\
            .execute()
        
        # 计算已缴金额
        existing_paid = Decimal('0')
        if manual_payments.data:
            for record in manual_payments.data:
                existing_paid += Decimal(str(record['amount']))
        if fee_collections.data:
            for record in fee_collections.data:
                existing_paid += Decimal(str(record['paid_amount']))
        
        # 检查是否超额
        standard = fee_standards.get(fee_type, Decimal('0'))
        new_total = existing_paid + Decimal(str(amount))
        remaining = max(Decimal('0'), standard - existing_paid)
        
        # ⚠️ 重要：超额检查 - 阻止录入并提示用户确认
        if new_total > standard:
            # 查询其他未缴费用
            unpaid_items = []
            for ft, std_amt in fee_standards.items():
                if ft == fee_type:
                    continue  # 跳过当前费用类型
                
                mp = client.table('manual_payments').select('amount')\
                    .eq('student_no', student_no)\
                    .eq('fee_type', ft)\
                    .eq('academic_year', academic_year)\
                    .execute()
                fc = client.table('fee_collections').select('paid_amount')\
                    .eq('student_no', student_no)\
                    .eq('fee_type', ft)\
                    .eq('academic_year', academic_year)\
                    .execute()
                
                ft_paid = Decimal('0')
                if mp.data:
                    for r in mp.data:
                        ft_paid += Decimal(str(r['amount']))
                if fc.data:
                    for r in fc.data:
                        ft_paid += Decimal(str(r['paid_amount']))
                
                if ft_paid < std_amt:
                    fee_type_names = {
                        'tuition': '学费',
                        'accommodation': '住宿费',
                        'meal': '餐费',
                        'materials': '教材费'
                    }
                    unpaid_items.append(f"{fee_type_names[ft]}（还差{float(std_amt - ft_paid):.0f}元）")
            
            fee_type_names = {
                'tuition': '学费',
                'accommodation': '住宿费',
                'meal': '餐费',
                'materials': '教材费'
            }
            fee_type_name = fee_type_names.get(fee_type, fee_type)
            
            # 返回错误提示，阻止录入
            error_result = {
                "status": "error",
                "error_type": "overpayment",
                "message": f"❌ 缴费金额超出应缴金额，请确认信息是否正确",
                "details": {
                    "student_name": student_name,
                    "student_no": student_no,
                    "fee_type": fee_type_name,
                    "input_amount": float(amount),
                    "standard_amount": float(standard),
                    "already_paid": float(existing_paid),
                    "remaining_to_pay": float(remaining),
                    "overpaid_amount": float(new_total - standard)
                },
                "suggestions": [
                    f"该学生{fee_type_name}应缴{float(standard):.0f}元，已缴{float(existing_paid):.0f}元",
                    f"本次输入{float(amount):.0f}元，将导致超额{float(new_total - standard):.0f}元",
                    "请检查：",
                    "1. 是否缴费类型选错了？" + (f"该学生还有：{', '.join(unpaid_items)}未缴清" if unpaid_items else ""),
                    "2. 是否缴费金额输错了？",
                    "3. 是否为其他学生缴费？"
                ]
            }
            
            print(f"⚠️ 阻止超额缴费: {student_name} {fee_type_name} 已缴{existing_paid}元，本次{amount}元将超额")
            return json.dumps(error_result, ensure_ascii=False, indent=2)
        
        # 2. 构建记录数据
        record = {
            'student_no': student_no,
            'student_name': student_name,
            'amount': float(amount),
            'payment_method': payment_method,
            'payment_date': payment_date,
            'fee_type': fee_type,
            'academic_year': academic_year,
            'class_name': class_name,
            'receiver': receiver,
            'receipt_no': receipt_no,
            'remarks': remarks
        }
        
        # 3. 插入数据库
        response = client.table('manual_payments').insert(record).execute()
        
        # 4. 查询所有费用类型的缴费情况
        fee_type_names = {
            'tuition': '学费',
            'accommodation': '住宿费',
            'meal': '餐费',
            'materials': '教材费'
        }
        
        all_payments = {}
        for ft in fee_standards.keys():
            mp = client.table('manual_payments').select('amount')\
                .eq('student_no', student_no)\
                .eq('fee_type', ft)\
                .eq('academic_year', academic_year)\
                .execute()
            fc = client.table('fee_collections').select('paid_amount')\
                .eq('student_no', student_no)\
                .eq('fee_type', ft)\
                .eq('academic_year', academic_year)\
                .execute()
            
            total = Decimal('0')
            if mp.data:
                for r in mp.data:
                    total += Decimal(str(r['amount']))
            if fc.data:
                for r in fc.data:
                    total += Decimal(str(r['paid_amount']))
            all_payments[ft] = total
        
        # 5. 生成缴费分析
        payment_status = []
        unpaid_items = []
        
        for ft, std_amount in fee_standards.items():
            paid = all_payments[ft]
            status = '已缴清' if paid >= std_amount else ('部分缴纳' if paid > Decimal('0') else '未缴费')
            remaining = max(Decimal('0'), std_amount - paid)
            
            payment_status.append({
                'fee_type': ft,
                'fee_type_name': fee_type_names[ft],
                'standard_amount': float(std_amount),
                'paid_amount': float(paid),
                'remaining_amount': float(remaining),
                'status': status
            })
            
            if status in ['未缴费', '部分缴纳']:
                unpaid_items.append(f"{fee_type_names[ft]}还差{float(remaining):.2f}元")
        
        # 6. 构建结果
        result = {
            "status": "success",
            "message": "缴费记录已成功登记",
            "student_name": student_name,
            "student_no": student_no,
            "class_name": class_name,
            "amount": amount,
            "payment_method": payment_method,
            "payment_date": payment_date,
            "fee_type": fee_type,
            "receiver": receiver,
            "payment_info": {
                "fee_type_name": fee_type_names.get(fee_type, fee_type),
                "standard_amount": float(standard),
                "already_paid": float(existing_paid),
                "current_payment": float(amount),
                "total_paid": float(new_total),
                "remaining": float(remaining)
            },
            "payment_analysis": {
                "all_fee_status": payment_status,
                "has_unpaid": len(unpaid_items) > 0,
                "unpaid_details": unpaid_items,
                "suggestion": "该学生还有未缴清的费用：" + "；".join(unpaid_items) if unpaid_items else "该学生所有费用已缴清"
            }
        }
        
        print(f"✅ 缴费记录已添加: {student_name} - ¥{amount}")
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 添加失败: {str(e)}"
        print(error_msg)
        return error_msg


@tool
@observe
def batch_import_manual_payments(
    file_path: str,
    academic_year: str = "2024-2025",
    runtime: ToolRuntime = None
) -> str:
    """
    批量导入人工缴费记录（从Excel文件）
    
    Excel文件应包含以下列：
    - 学号 (student_no)
    - 姓名 (student_name)
    - 班级 (class_name)
    - 金额 (amount)
    - 缴费方式 (payment_method)
    - 缴费日期 (payment_date)
    - 费用类型 (fee_type)
    - 收款人 (receiver)
    - 收据号 (receipt_no)
    - 备注 (remarks)
    
    Args:
        file_path: Excel文件路径
        academic_year: 学年（默认2024-2025）
    
    Returns:
        导入结果（JSON格式）
    """
    try:
        print(f"📁 批量导入人工缴费记录: {file_path}")
        
        # 处理相对路径
        if not os.path.isabs(file_path):
            workspace_path = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
            file_path = os.path.join(workspace_path, file_path)
        
        # 读取Excel文件
        df = pd.read_excel(file_path)
        
        print(f"✅ 读取到 {len(df)} 条记录")
        
        # 标准化列名
        column_mapping = {
            '学号': 'student_no',
            '姓名': 'student_name',
            '班级': 'class_name',
            '班级名称': 'class_name',
            '金额': 'amount',
            '缴费金额': 'amount',
            '缴费方式': 'payment_method',
            '支付方式': 'payment_method',
            '缴费日期': 'payment_date',
            '日期': 'payment_date',
            '费用类型': 'fee_type',
            '收款人': 'receiver',
            '收据号': 'receipt_no',
            '备注': 'remarks',
            '说明': 'remarks'
        }
        
        df.rename(columns=column_mapping, inplace=True)
        
        # 准备数据
        records = []
        for _, row in df.iterrows():
            record = {
                'student_no': str(row.get('student_no', '')),
                'student_name': str(row.get('student_name', '')),
                'amount': float(row.get('amount', 0)),
                'payment_method': str(row.get('payment_method', 'cash')),
                'payment_date': str(row.get('payment_date', datetime.now().strftime('%Y-%m-%d'))),
                'fee_type': str(row.get('fee_type', 'tuition')),
                'academic_year': academic_year,
                'class_name': str(row.get('class_name')) if pd.notna(row.get('class_name')) else None,
                'receiver': str(row.get('receiver')) if pd.notna(row.get('receiver')) else None,
                'receipt_no': str(row.get('receipt_no')) if pd.notna(row.get('receipt_no')) else None,
                'remarks': str(row.get('remarks')) if pd.notna(row.get('remarks')) else None
            }
            
            # 验证必填字段
            if record['student_no'] and record['student_name'] and record['amount'] > 0:
                records.append(record)
        
        print(f"✅ 有效记录: {len(records)} 条")
        
        # 批量插入
        client = get_supabase_client()
        
        batch_size = 100
        total_inserted = 0
        errors = []
        
        for i in range(0, len(records), batch_size):
            batch = records[i:i+batch_size]
            try:
                response = client.table('manual_payments').insert(batch).execute()
                total_inserted += len(batch)
                print(f"已导入 {total_inserted}/{len(records)} 条记录")
            except Exception as e:
                errors.append(f"批次 {i//batch_size} 失败: {str(e)}")
        
        result = {
            "status": "success",
            "total_records": len(df),
            "valid_records": len(records),
            "inserted_records": total_inserted,
            "failed_batches": len(errors),
            "errors": errors[:5] if errors else []
        }
        
        print(f"✅ 批量导入完成: 成功 {total_inserted} 条")
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 批量导入失败: {str(e)}"
        print(error_msg)
        return error_msg


@tool
@observe
def query_manual_payments(
    student_no: Optional[str] = None,
    student_name: Optional[str] = None,
    academic_year: Optional[str] = None,
    payment_method: Optional[str] = None,
    runtime: ToolRuntime = None
) -> str:
    """
    查询人工缴费记录
    
    Args:
        student_no: 学号（可选）
        student_name: 学生姓名（模糊匹配，可选）
        academic_year: 学年（可选）
        payment_method: 缴费方式（可选）
    
    Returns:
        查询结果（JSON格式）
    """
    try:
        print(f"🔍 查询人工缴费记录...")
        
        client = get_supabase_client()
        
        # 构建查询
        query = client.table('manual_payments').select('*')
        
        if student_no:
            query = query.eq('student_no', student_no)
        if student_name:
            query = query.ilike('student_name', f'%{student_name}%')
        if academic_year:
            query = query.eq('academic_year', academic_year)
        if payment_method:
            query = query.eq('payment_method', payment_method)
        
        # 执行查询
        response = query.order('payment_date', desc=True).execute()
        
        records = response.data if response.data else []
        
        # 统计信息
        total_amount = sum(float(r['amount']) for r in records) if records else 0
        
        result = {
            "status": "success",
            "total": len(records),
            "total_amount": total_amount,
            "records": records
        }
        
        print(f"✅ 查询到 {len(records)} 条人工缴费记录，总金额 ¥{total_amount:,.2f}")
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 查询失败: {str(e)}"
        print(error_msg)
        return error_msg


@tool
@observe
def merge_all_payments(
    class_payment_file: str,
    academic_year: str = "2024-2025",
    output_format: str = "excel",
    runtime: ToolRuntime = None
) -> str:
    """
    合并电子支付和人工缴费，生成完整对账报告
    
    将班级收费汇总（电子支付）与人工缴费记录合并，
    生成包含所有缴费方式的完整对账报告。
    
    Args:
        class_payment_file: 班级收费汇总Excel文件路径
        academic_year: 学年（默认2024-2025）
        output_format: 输出格式（excel/json，默认excel）
    
    Returns:
        完整对账报告（文件路径或JSON）
    """
    try:
        print(f"🔄 合并电子支付和人工缴费记录...")
        
        # 处理相对路径
        if not os.path.isabs(class_payment_file):
            workspace_path = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
            class_payment_file = os.path.join(workspace_path, class_payment_file)
        
        # 1. 读取班级收费汇总（电子支付）
        df_class = pd.read_excel(class_payment_file)
        print(f"📊 班级收费汇总（电子支付）: {len(df_class)} 条记录")
        
        # 2. 查询人工缴费记录
        client = get_supabase_client()
        response = client.table('manual_payments').select('*').eq('academic_year', academic_year).execute()
        manual_records = response.data if response.data else []
        print(f"💰 人工缴费记录: {len(manual_records)} 条")
        
        # 3. 统计电子支付情况
        electronic_paid_students = set()
        electronic_unpaid_students = set()
        electronic_total = 0
        
        if '姓名' in df_class.columns and '交易金额合计' in df_class.columns:
            paid_df = df_class[df_class['交易金额合计'] > 0]
            unpaid_df = df_class[df_class['交易金额合计'].isna() | (df_class['交易金额合计'] == 0)]
            
            electronic_paid_students = set(paid_df['姓名'].dropna().unique())
            electronic_unpaid_students = set(unpaid_df['姓名'].dropna().unique())
            electronic_total = float(df_class['交易金额合计'].sum())
        
        # 4. 统计人工缴费情况
        manual_paid_students = set()
        manual_total = 0
        manual_by_method = {}
        
        for record in manual_records:
            manual_paid_students.add(record['student_name'])
            manual_total += float(record['amount'])
            
            method = record['payment_method']
            if method not in manual_by_method:
                manual_by_method[method] = 0
            manual_by_method[method] += float(record['amount'])
        
        # 5. 合并统计
        all_paid_students = electronic_paid_students | manual_paid_students
        actually_unpaid = electronic_unpaid_students - manual_paid_students
        
        # 6. 生成详细报告
        if output_format == "excel":
            # 创建Excel报告
            wb = Workbook()
            
            # Sheet 1: 总体统计
            ws1 = wb.active
            ws1.title = "总体统计"
            
            ws1['A1'] = "缴费对账汇总报告（电子支付 + 人工缴费）"
            ws1['A1'].font = Font(size=16, bold=True)
            ws1.merge_cells('A1:E1')
            
            ws1['A3'] = "一、电子支付统计"
            ws1['A3'].font = Font(size=14, bold=True)
            
            ws1['A4'] = "已缴费学生数"
            ws1['B4'] = len(electronic_paid_students)
            ws1['A5'] = "未缴费学生数"
            ws1['B5'] = len(electronic_unpaid_students)
            ws1['A6'] = "电子支付总金额"
            ws1['B6'] = f"¥{electronic_total:,.2f}"
            
            ws1['A8'] = "二、人工缴费统计"
            ws1['A8'].font = Font(size=14, bold=True)
            
            ws1['A9'] = "人工缴费学生数"
            ws1['B9'] = len(manual_paid_students)
            ws1['A10'] = "人工缴费总金额"
            ws1['B10'] = f"¥{manual_total:,.2f}"
            
            ws1['A12'] = "按缴费方式分布"
            ws1['A12'].font = Font(size=12, bold=True)
            
            row = 13
            for method, amount in manual_by_method.items():
                ws1[f'A{row}'] = method
                ws1[f'B{row}'] = f"¥{amount:,.2f}"
                row += 1
            
            ws1[f'A{row+1}'] = "三、合并统计"
            ws1[f'A{row+1}'].font = Font(size=14, bold=True)
            
            ws1[f'A{row+2}'] = "总缴费学生数"
            ws1[f'B{row+2}'] = len(all_paid_students)
            ws1[f'A{row+3}'] = "实际未缴费学生数"
            ws1[f'B{row+3}'] = len(actually_unpaid)
            ws1[f'A{row+4}'] = "缴费总金额"
            ws1[f'B{row+4}'] = f"¥{electronic_total + manual_total:,.2f}"
            
            # Sheet 2: 人工缴费明细
            if manual_records:
                ws2 = wb.create_sheet("人工缴费明细")
                
                headers = ['学号', '姓名', '班级', '金额', '缴费方式', '缴费日期', '费用类型', '收款人', '收据号', '备注']
                for col, header in enumerate(headers, start=1):
                    ws2.cell(row=1, column=col, value=header)
                    ws2.cell(row=1, column=col).font = Font(bold=True)
                
                for row, record in enumerate(manual_records, start=2):
                    ws2.cell(row=row, column=1, value=record.get('student_no'))
                    ws2.cell(row=row, column=2, value=record.get('student_name'))
                    ws2.cell(row=row, column=3, value=record.get('class_name'))
                    ws2.cell(row=row, column=4, value=f"¥{float(record.get('amount', 0)):,.2f}")
                    ws2.cell(row=row, column=5, value=record.get('payment_method'))
                    ws2.cell(row=row, column=6, value=record.get('payment_date'))
                    ws2.cell(row=row, column=7, value=record.get('fee_type'))
                    ws2.cell(row=row, column=8, value=record.get('receiver'))
                    ws2.cell(row=row, column=9, value=record.get('receipt_no'))
                    ws2.cell(row=row, column=10, value=record.get('remarks'))
            
            # Sheet 3: 实际未缴费学生名单
            if actually_unpaid:
                ws3 = wb.create_sheet("实际未缴费学生")
                
                ws3['A1'] = "实际未缴费学生名单（电子支付未缴费且无人工缴费记录）"
                ws3['A1'].font = Font(size=14, bold=True)
                ws3.merge_cells('A1:D1')
                
                ws3['A3'] = "序号"
                ws3['B3'] = "学生姓名"
                ws3['C3'] = "班级"
                ws3['D3'] = "状态"
                
                for col in ['A', 'B', 'C', 'D']:
                    ws3[f'{col}3'].font = Font(bold=True)
                
                row = 4
                for idx, name in enumerate(actually_unpaid, start=1):
                    # 查找班级信息
                    student_info = df_class[df_class['姓名'] == name]
                    class_name = student_info.iloc[0].get('年级班级', '') if len(student_info) > 0 else ''
                    
                    ws3[f'A{row}'] = idx
                    ws3[f'B{row}'] = name
                    ws3[f'C{row}'] = class_name
                    ws3[f'D{row}'] = "未缴费"
                    row += 1
            
            # 保存文件
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"/tmp/complete_payment_report_{timestamp}.xlsx"
            wb.save(output_file)
            
            print(f"✅ 完整对账报告已生成: {output_file}")
            
            result = {
                "status": "success",
                "report_file": output_file,
                "summary": {
                    "electronic": {
                        "paid_students": len(electronic_paid_students),
                        "unpaid_students": len(electronic_unpaid_students),
                        "total_amount": electronic_total
                    },
                    "manual": {
                        "paid_students": len(manual_paid_students),
                        "total_amount": manual_total,
                        "by_method": manual_by_method
                    },
                    "merged": {
                        "total_paid_students": len(all_paid_students),
                        "actually_unpaid_students": len(actually_unpaid),
                        "total_amount": electronic_total + manual_total
                    }
                }
            }
        else:
            result = {
                "status": "success",
                "summary": {
                    "electronic": {
                        "paid_students": len(electronic_paid_students),
                        "unpaid_students": len(electronic_unpaid_students),
                        "total_amount": electronic_total
                    },
                    "manual": {
                        "paid_students": len(manual_paid_students),
                        "total_amount": manual_total,
                        "by_method": manual_by_method
                    },
                    "merged": {
                        "total_paid_students": len(all_paid_students),
                        "actually_unpaid_students": len(actually_unpaid),
                        "total_amount": electronic_total + manual_total
                    }
                }
            }
        
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 合并失败: {str(e)}"
        print(error_msg)
        return error_msg


@tool
@observe
def parse_bank_transaction_excel(
    file_path: str,
    runtime: ToolRuntime = None
) -> str:
    """
    解析银行交易流水Excel文件
    
    Args:
        file_path: Excel文件路径（支持相对路径，如 assets/银行交易流水信息.xlsx）
    
    Returns:
        解析结果摘要（JSON格式）
    """
    try:
        print(f"📁 开始解析银行交易流水文件: {file_path}")
        
        # 处理相对路径
        if not os.path.isabs(file_path):
            workspace_path = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
            file_path = os.path.join(workspace_path, file_path)
        
        # 读取Excel文件
        df = pd.read_excel(file_path)
        
        print(f"✅ 读取到 {len(df)} 条交易记录")
        
        # 统计分析
        total_transactions = len(df)
        total_amount = df['交易金额'].sum() if '交易金额' in df.columns else 0
        
        # 已对账和未对账统计
        if '对账状态' in df.columns:
            reconciled = df[df['对账状态'] == '已对账'].shape[0]
            unreconciled = df[df['对账状态'] != '已对账'].shape[0]
        else:
            reconciled = 0
            unreconciled = total_transactions
        
        # 按银行分组统计
        if '银行名称' in df.columns:
            bank_stats = df.groupby('银行名称')['交易金额'].sum().to_dict()
        else:
            bank_stats = {}
        
        result = {
            "status": "success",
            "total_transactions": total_transactions,
            "total_amount": float(total_amount),
            "reconciled": reconciled,
            "unreconciled": unreconciled,
            "columns": df.columns.tolist(),
            "sample_data": df.head(3).to_dict('records'),
            "bank_stats": bank_stats
        }
        
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 解析失败: {str(e)}"
        print(error_msg)
        return error_msg


# ============================================
# 2. 数据库查询工具
# ============================================

@tool
@observe
def query_student_database(
    name: Optional[str] = None,
    class_name: Optional[str] = None,
    grade: Optional[str] = None,
    runtime: ToolRuntime = None
) -> str:
    """
    查询学生数据库
    
    Args:
        name: 学生姓名（模糊匹配，可选）
        class_name: 班级名称（可选）
        grade: 年级（可选）
    
    Returns:
        学生信息（JSON格式）
    """
    try:
        print(f"🔍 查询学生: 姓名={name}, 班级={class_name}, 年级={grade}")
        
        client = get_supabase_client()
        
        # 构建查询
        query = client.table('students').select('*')
        
        if name:
            query = query.ilike('name', f'%{name}%')
        if class_name:
            query = query.ilike('class_name', f'%{class_name}%')
        if grade:
            query = query.ilike('grade', f'%{grade}%')
        
        # 执行查询
        response = query.execute()
        
        students = response.data if response.data else []
        
        result = {
            "status": "success",
            "total": len(students),
            "students": students
        }
        
        print(f"✅ 查询到 {len(students)} 名学生")
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 查询失败: {str(e)}"
        print(error_msg)
        return error_msg


@tool
@observe
def query_unpaid_students(
    class_payment_file: str,
    runtime: ToolRuntime = None
) -> str:
    """
    查询未缴费学生列表
    
    Args:
        class_payment_file: 班级收费汇总Excel文件路径
    
    Returns:
        未缴费学生列表（JSON格式）
    """
    try:
        print(f"🔍 查询未缴费学生...")
        
        # 处理相对路径
        if not os.path.isabs(class_payment_file):
            workspace_path = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
            class_payment_file = os.path.join(workspace_path, class_payment_file)
        
        # 读取班级收费汇总
        df = pd.read_excel(class_payment_file)
        
        # 筛选未缴费学生
        if '交易金额合计' in df.columns:
            unpaid_df = df[df['交易金额合计'].isna() | (df['交易金额合计'] == 0)]
        else:
            unpaid_df = df
        
        # 按学部和班级分组
        result_data = []
        if '学部' in df.columns and '年级班级' in df.columns:
            grouped = unpaid_df.groupby(['学部', '年级班级'])
            
            for (dept, class_name), group in grouped:
                students = group['姓名'].tolist()
                result_data.append({
                    "学部": dept,
                    "班级": class_name,
                    "未缴费人数": len(students),
                    "学生列表": students
                })
        else:
            # 如果没有学部和班级信息，返回所有未缴费学生
            result_data = [{
                "未缴费人数": len(unpaid_df),
                "学生列表": unpaid_df['姓名'].tolist() if '姓名' in unpaid_df.columns else []
            }]
        
        result = {
            "status": "success",
            "total_unpaid": len(unpaid_df),
            "unpaid_by_class": result_data
        }
        
        print(f"✅ 找到 {len(unpaid_df)} 名未缴费学生")
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 查询失败: {str(e)}"
        print(error_msg)
        return error_msg


# ============================================
# 3. 对账工具
# ============================================

@tool
@observe
def reconcile_payments(
    class_payment_file: str,
    bank_transaction_file: str,
    runtime: ToolRuntime = None
) -> str:
    """
    对账：合并班级收费汇总和银行流水
    
    Args:
        class_payment_file: 班级收费汇总Excel文件路径
        bank_transaction_file: 银行交易流水Excel文件路径
    
    Returns:
        对账结果（JSON格式）
    """
    try:
        print(f"🔄 开始对账...")
        
        # 处理相对路径
        workspace_path = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
        if not os.path.isabs(class_payment_file):
            class_payment_file = os.path.join(workspace_path, class_payment_file)
        if not os.path.isabs(bank_transaction_file):
            bank_transaction_file = os.path.join(workspace_path, bank_transaction_file)
        
        # 读取两个文件
        df_class = pd.read_excel(class_payment_file)
        df_bank = pd.read_excel(bank_transaction_file)
        
        print(f"📊 班级收费汇总: {len(df_class)} 条记录")
        print(f"📊 银行交易流水: {len(df_bank)} 条记录")
        
        # 统计信息
        class_total = df_class['交易金额合计'].sum() if '交易金额合计' in df_class.columns else 0
        bank_total = df_bank['交易金额'].sum() if '交易金额' in df_bank.columns else 0
        
        # 匹配学生姓名
        matched_students = []
        unmatched_class = []
        unmatched_bank = []
        
        if '姓名' in df_class.columns and '学生姓名' in df_bank.columns:
            class_names = set(df_class['姓名'].dropna().unique())
            bank_names = set(df_bank['学生姓名'].dropna().unique())
            
            matched_names = class_names & bank_names
            unmatched_class_names = class_names - bank_names
            unmatched_bank_names = bank_names - class_names
            
            matched_students = list(matched_names)
            unmatched_class = list(unmatched_class_names)
            unmatched_bank = list(unmatched_bank_names)
        
        result = {
            "status": "success",
            "summary": {
                "班级收费汇总金额": float(class_total),
                "银行交易总金额": float(bank_total),
                "差额": float(class_total - bank_total),
                "匹配学生数": len(matched_students),
                "班级独有学生": len(unmatched_class),
                "银行独有学生": len(unmatched_bank)
            },
            "matched_students": matched_students[:20],  # 只返回前20个
            "unmatched_in_class": unmatched_class[:20],
            "unmatched_in_bank": unmatched_bank[:20]
        }
        
        print(f"✅ 对账完成")
        print(f"   匹配学生: {len(matched_students)} 名")
        print(f"   班级独有: {len(unmatched_class)} 名")
        print(f"   银行独有: {len(unmatched_bank)} 名")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 对账失败: {str(e)}"
        print(error_msg)
        return error_msg


# ============================================
# 4. 报告生成工具
# ============================================

@tool
@observe
def generate_payment_report(
    class_payment_file: str,
    bank_transaction_file: Optional[str] = None,
    output_format: str = "excel",
    runtime: ToolRuntime = None
) -> str:
    """
    生成缴费汇总报告
    
    Args:
        class_payment_file: 班级收费汇总Excel文件路径
        bank_transaction_file: 银行交易流水Excel文件路径（可选）
        output_format: 输出格式（excel/json，默认excel）
    
    Returns:
        报告文件路径或JSON结果
    """
    try:
        print(f"📊 生成缴费汇总报告...")
        
        # 处理相对路径
        workspace_path = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
        if not os.path.isabs(class_payment_file):
            class_payment_file = os.path.join(workspace_path, class_payment_file)
        if bank_transaction_file and not os.path.isabs(bank_transaction_file):
            bank_transaction_file = os.path.join(workspace_path, bank_transaction_file)
        
        # 读取班级收费汇总
        df_class = pd.read_excel(class_payment_file)
        
        # 读取银行流水（如果提供）
        df_bank = None
        if bank_transaction_file:
            df_bank = pd.read_excel(bank_transaction_file)
        
        # 统计分析
        total_students = df_class['姓名'].nunique() if '姓名' in df_class.columns else 0
        
        # 已缴费和未缴费统计
        if '交易金额合计' in df_class.columns:
            paid_df = df_class[df_class['交易金额合计'] > 0]
            unpaid_df = df_class[df_class['交易金额合计'].isna() | (df_class['交易金额合计'] == 0)]
            paid_students = paid_df['姓名'].nunique() if '姓名' in paid_df.columns else 0
            unpaid_students = unpaid_df['姓名'].nunique() if '姓名' in unpaid_df.columns else 0
            total_amount = float(df_class['交易金额合计'].sum())
        else:
            paid_students = 0
            unpaid_students = 0
            total_amount = 0
        
        # 按学部分组统计
        dept_stats = []
        if '学部' in df_class.columns and '交易金额合计' in df_class.columns:
            for dept, group in df_class.groupby('学部'):
                dept_total = group['交易金额合计'].sum()
                dept_paid = group[group['交易金额合计'] > 0]['姓名'].nunique()
                dept_unpaid = group[group['交易金额合计'].isna() | (group['交易金额合计'] == 0)]['姓名'].nunique()
                dept_stats.append({
                    "学部": dept,
                    "已缴费人数": dept_paid,
                    "未缴费人数": dept_unpaid,
                    "缴费金额": float(dept_total)
                })
        
        # 生成报告
        if output_format == "excel":
            # 创建Excel报告
            wb = Workbook()
            ws = wb.active
            ws.title = "缴费汇总报告"
            
            # 添加标题
            ws['A1'] = "缴费汇总报告"
            ws['A1'].font = Font(size=16, bold=True)
            ws.merge_cells('A1:D1')
            
            # 添加统计信息
            ws['A3'] = "统计摘要"
            ws['A3'].font = Font(size=14, bold=True)
            
            ws['A4'] = "学生总数"
            ws['B4'] = total_students
            ws['A5'] = "已缴费人数"
            ws['B5'] = paid_students
            ws['A6'] = "未缴费人数"
            ws['B6'] = unpaid_students
            ws['A7'] = "缴费总金额"
            ws['B7'] = f"¥{total_amount:,.2f}"
            
            # 按学部统计
            if dept_stats:
                ws['A9'] = "按学部分布"
                ws['A9'].font = Font(size=14, bold=True)
                
                headers = ["学部", "已缴费人数", "未缴费人数", "缴费金额"]
                for col, header in enumerate(headers, start=1):
                    ws.cell(row=10, column=col, value=header)
                    ws.cell(row=10, column=col).font = Font(bold=True)
                
                for row, stat in enumerate(dept_stats, start=11):
                    ws.cell(row=row, column=1, value=stat["学部"])
                    ws.cell(row=row, column=2, value=stat["已缴费人数"])
                    ws.cell(row=row, column=3, value=stat["未缴费人数"])
                    ws.cell(row=row, column=4, value=f"¥{stat['缴费金额']:,.2f}")
            
            # 保存文件
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"/tmp/payment_report_{timestamp}.xlsx"
            wb.save(output_file)
            
            print(f"✅ 报告已生成: {output_file}")
            
            result = {
                "status": "success",
                "report_file": output_file,
                "summary": {
                    "total_students": total_students,
                    "paid_students": paid_students,
                    "unpaid_students": unpaid_students,
                    "total_amount": total_amount,
                    "department_stats": dept_stats
                }
            }
        else:
            result = {
                "status": "success",
                "summary": {
                    "total_students": total_students,
                    "paid_students": paid_students,
                    "unpaid_students": unpaid_students,
                    "total_amount": total_amount,
                    "department_stats": dept_stats
                }
            }
        
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 生成报告失败: {str(e)}"
        print(error_msg)
        return error_msg


@tool
@observe
def generate_collection_notice(
    student_name: str,
    class_payment_file: str,
    runtime: ToolRuntime = None
) -> str:
    """
    生成催缴通知
    
    Args:
        student_name: 学生姓名
        class_payment_file: 班级收费汇总Excel文件路径
    
    Returns:
        催缴通知文本
    """
    try:
        print(f"📝 生成催缴通知: {student_name}")
        
        # 处理相对路径
        if not os.path.isabs(class_payment_file):
            workspace_path = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
            class_payment_file = os.path.join(workspace_path, class_payment_file)
        
        # 读取班级收费汇总
        df = pd.read_excel(class_payment_file)
        
        # 查找学生信息
        student_df = df[df['姓名'] == student_name]
        
        if len(student_df) == 0:
            return f"❌ 未找到学生: {student_name}"
        
        # 获取学生信息
        student_info = student_df.iloc[0]
        
        # 计算应缴金额
        fee_items = []
        total_due = 0
        
        if '学费' in df.columns and pd.notna(student_info.get('学费')):
            fee = float(student_info['学费'])
            if fee > 0:
                fee_items.append(f"学费: ¥{fee:,.2f}")
                total_due += fee
        
        if '住宿费' in df.columns and pd.notna(student_info.get('住宿费')):
            fee = float(student_info['住宿费'])
            if fee > 0:
                fee_items.append(f"住宿费: ¥{fee:,.2f}")
                total_due += fee
        
        if '伙食费' in df.columns and pd.notna(student_info.get('伙食费')):
            fee = float(student_info['伙食费'])
            if fee > 0:
                fee_items.append(f"伙食费: ¥{fee:,.2f}")
                total_due += fee
        
        if '教材、教辅材料及社会实践活动费' in df.columns and pd.notna(student_info.get('教材、教辅材料及社会实践活动费')):
            fee = float(student_info['教材、教辅材料及社会实践活动费'])
            if fee > 0:
                fee_items.append(f"教材、教辅材料及社会实践活动费: ¥{fee:,.2f}")
                total_due += fee
        
        # 生成通知
        notice = f"""
========================================
        缴费催缴通知
========================================

尊敬的家长：

您好！

根据学校财务系统记录，您的孩子 {student_name}（{student_info.get('年级班级', '')}）本学期费用尚未缴纳完毕。

【学生信息】
学生姓名：{student_name}
所在班级：{student_info.get('年级班级', '未录入')}
学部：{student_info.get('学部', '未录入')}

【应缴费用明细】
{chr(10).join(fee_items)}

【合计应缴】¥{total_due:,.2f}

【缴费方式】
1. 线上缴费：登录学校缴费系统，扫描二维码支付
2. 银行转账：江苏银行 XXX支行
   账号：XXXXXXXXXXXXX
   户名：XXX学校
3. 现场缴费：学校财务处（工作时间：周一至周五 8:00-17:00）

【温馨提示】
请于本学期第X周前完成缴费，逾期将影响学生正常注册。

如有疑问，请联系学校财务处：
电话：XXX-XXXXXXXX
邮箱：finance@school.edu.cn

感谢您的配合！

学校财务处
{datetime.now().strftime('%Y年%m月%d日')}

========================================
"""
        
        print(f"✅ 催缴通知已生成")
        return notice.strip()
        
    except Exception as e:
        error_msg = f"❌ 生成催缴通知失败: {str(e)}"
        print(error_msg)
        return error_msg


# ============================================
# 学号更新工具
# ============================================

@tool
@observe
def update_payment_student_numbers(
    class_name: str,
    add_missing_students: bool = True,
    academic_year: str = "2024-2025",
    runtime: ToolRuntime = None
) -> str:
    """
    批量更新缴费记录的学号，确保与学生表一致
    
    该工具会：
    1. 查询班级学生信息和缴费记录
    2. 根据姓名匹配，更新缴费记录中的学号
    3. 可选：将不在学生表中的缴费学生添加到学生表
    
    Args:
        class_name: 班级名称（如"一年级三班"）
        add_missing_students: 是否将不在学生表中的缴费学生添加到学生表（默认True）
        academic_year: 学年（默认2024-2025）
    
    Returns:
        更新结果（JSON格式）
    """
    try:
        print(f"🔄 开始更新学号: {class_name}")
        
        client = get_supabase_client()
        
        # ==========================================
        # 1. 查询学生表中的学生
        # ==========================================
        print(f"\n📋 步骤1: 查询学生表...")
        
        students_response = client.table('students').select('id, name, class_name, grade')\
            .ilike('class_name', f'%{class_name}%')\
            .execute()
        
        students = students_response.data if students_response and students_response.data else []
        student_map = {s['name']: s for s in students}
        
        print(f"✅ 学生表中找到 {len(students)} 名学生")
        
        # ==========================================
        # 2. 查询缴费记录
        # ==========================================
        print(f"\n💰 步骤2: 查询缴费记录...")
        
        payments_response = client.table('manual_payments').select('id, student_no, student_name, class_name')\
            .ilike('class_name', f'%{class_name}%')\
            .eq('academic_year', academic_year)\
            .execute()
        
        payments = payments_response.data if payments_response and payments_response.data else []
        print(f"✅ 找到 {len(payments)} 条缴费记录")
        
        # ==========================================
        # 3. 分析需要更新的记录
        # ==========================================
        print(f"\n🔍 步骤3: 分析需要更新的记录...")
        
        to_update = []  # 需要更新学号的记录
        missing_students = []  # 不在学生表中的学生
        
        # 按学生姓名分组
        payment_by_name = {}
        for p in payments:
            name = p['student_name']
            if name not in payment_by_name:
                payment_by_name[name] = []
            payment_by_name[name].append(p)
        
        for name, records in payment_by_name.items():
            if name in student_map:
                # 学生在学生表中，检查学号是否一致
                student = student_map[name]
                correct_no = student['id']
                
                for r in records:
                    if r['student_no'] != correct_no:
                        to_update.append({
                            'payment_id': r['id'],
                            'student_name': name,
                            'old_no': r['student_no'],
                            'new_no': correct_no
                        })
            else:
                # 学生不在学生表中
                missing_students.append({
                    'student_name': name,
                    'student_no': records[0]['student_no'],
                    'class_name': records[0]['class_name'],
                    'record_count': len(records)
                })
        
        print(f"  - 需要更新学号: {len(to_update)} 条")
        print(f"  - 不在学生表中: {len(missing_students)} 人")
        
        # ==========================================
        # 4. 更新学号
        # ==========================================
        print(f"\n✏️ 步骤4: 更新学号...")
        
        updated_count = 0
        update_errors = []
        
        for item in to_update:
            try:
                client.table('manual_payments')\
                    .update({'student_no': item['new_no']})\
                    .eq('id', item['payment_id'])\
                    .execute()
                updated_count += 1
                print(f"  ✓ {item['student_name']}: {item['old_no']} -> {item['new_no']}")
            except Exception as e:
                update_errors.append({
                    'student_name': item['student_name'],
                    'error': str(e)
                })
                print(f"  ✗ {item['student_name']}: 更新失败 - {str(e)}")
        
        print(f"✅ 成功更新 {updated_count} 条记录")
        
        # ==========================================
        # 5. 添加缺失的学生（可选）
        # ==========================================
        added_count = 0
        add_errors = []
        
        if add_missing_students and missing_students:
            print(f"\n➕ 步骤5: 添加缺失的学生到学生表...")
            
            # 获取年级信息
            grade = class_name.replace('班', '').replace('一', '一').replace('二', '二').replace('三', '三')\
                              .replace('四', '四').replace('五', '五').replace('六', '六')
            
            # 获取当前最大学号
            max_id_response = client.table('students').select('id').order('id', desc=True).limit(1).execute()
            max_id = int(max_id_response.data[0]['id']) if max_id_response.data else 20260100000
            
            for student in missing_students:
                try:
                    # 生成新学号
                    max_id += 1
                    new_id = str(max_id)
                    
                    # 添加到学生表
                    client.table('students').insert({
                        'id': new_id,
                        'name': student['student_name'],
                        'class_name': student['class_name'],
                        'grade': grade,
                        'gender': '未知',
                        'age': None
                    }).execute()
                    
                    # 更新缴费记录中的学号
                    client.table('manual_payments')\
                        .update({'student_no': new_id})\
                        .eq('student_name', student['student_name'])\
                        .eq('academic_year', academic_year)\
                        .execute()
                    
                    added_count += 1
                    print(f"  ✓ 添加 {student['student_name']} (学号: {new_id})")
                    
                except Exception as e:
                    add_errors.append({
                        'student_name': student['student_name'],
                        'error': str(e)
                    })
                    print(f"  ✗ 添加 {student['student_name']} 失败: {str(e)}")
            
            print(f"✅ 成功添加 {added_count} 名学生")
        
        # ==========================================
        # 6. 返回结果
        # ==========================================
        result = {
            "status": "success",
            "class_name": class_name,
            "academic_year": academic_year,
            "summary": {
                "total_students_in_table": len(students),
                "total_payment_records": len(payments),
                "records_updated": updated_count,
                "students_added": added_count
            },
            "details": {
                "updated_records": [
                    {
                        "student_name": item['student_name'],
                        "old_no": item['old_no'],
                        "new_no": item['new_no']
                    }
                    for item in to_update[:10]  # 最多显示10条
                ],
                "missing_students_handled": [
                    {
                        "student_name": s['student_name'],
                        "record_count": s['record_count']
                    }
                    for s in missing_students[:10]
                ]
            },
            "errors": {
                "update_errors": update_errors,
                "add_errors": add_errors
            }
        }
        
        if update_errors or add_errors:
            result["status"] = "partial_success"
        
        print(f"\n✅ 学号更新完成！")
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 更新学号失败: {str(e)}"
        print(error_msg)
        import traceback
        traceback.print_exc()
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)
