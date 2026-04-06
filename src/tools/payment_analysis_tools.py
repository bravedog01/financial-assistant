# pyright: reportOptionalMemberAccess=false, reportGeneralTypeIssues=false, reportAttributeAccessIssue=false, reportOptionalSubscript=false, reportOptionalCall=false, reportOptionalIterable=false, reportOptionalContextManager=false, reportOptionalOperand=false, reportIndexIssue=false, reportCallIssue=false, reportOperatorIssue=false, reportAssignmentType=false, reportArgumentType=false, reportReturnType=false
"""
学生缴费情况分析工具
"""
from langchain.tools import tool, ToolRuntime
from typing import Optional
from storage.database.supabase_client import get_supabase_client
from cozeloop.decorator import observe
from coze_coding_utils.runtime_ctx.context import new_context
import json
from decimal import Decimal


@tool
@observe
def analyze_student_payment_status(
    student_no: str,
    academic_year: str = "2024-2025",
    runtime: ToolRuntime = None
) -> str:
    """
    分析学生缴费完整性，检查是否存在重复缴费或欠费情况
    
    Args:
        student_no: 学号
        academic_year: 学年（默认2024-2025）
    
    Returns:
        缴费分析结果（JSON格式）
    """
    try:
        print(f"🔍 分析学生缴费情况: 学号={student_no}, 学年={academic_year}")
        
        client = get_supabase_client()
        
        # 1. 查询学生基本信息
        student_info = client.table('students').select('*').eq('id', student_no).execute()
        if not student_info.data:
            return json.dumps({
                "status": "error",
                "message": f"未找到学号为 {student_no} 的学生信息"
            }, ensure_ascii=False, indent=2)
        
        student = student_info.data[0]
        student_name = student['name']
        class_name = student['class_name']
        
        # 2. 查询该学生的人工缴费记录
        manual_payments = client.table('manual_payments').select('*')\
            .eq('student_no', student_no)\
            .eq('academic_year', academic_year)\
            .execute()
        
        # 3. 查询该学生的电子缴费记录（fee_collections）
        fee_collections = client.table('fee_collections').select('*')\
            .eq('student_no', student_no)\
            .eq('academic_year', academic_year)\
            .execute()
        
        # 4. 汇总缴费情况
        # 定义费用类型及其标准金额
        fee_standards = {
            'tuition': {'name': '学费', 'amount': Decimal('5000')},
            'accommodation': {'name': '住宿费', 'amount': Decimal('2800')},
            'meal': {'name': '餐费', 'amount': Decimal('2000')},
            'materials': {'name': '教材费', 'amount': Decimal('800')}
        }
        
        # 统计各类费用的已缴金额
        paid_by_type = {}
        manual_records = []
        
        if manual_payments.data:
            for record in manual_payments.data:
                fee_type = record['fee_type']
                amount = Decimal(str(record['amount']))
                paid_by_type[fee_type] = paid_by_type.get(fee_type, Decimal('0')) + amount
                manual_records.append({
                    'fee_type': fee_type,
                    'fee_type_name': fee_standards.get(fee_type, {}).get('name', fee_type),
                    'amount': float(amount),
                    'payment_method': record['payment_method'],
                    'payment_date': record['payment_date'],
                    'receiver': record.get('receiver'),
                    'record_type': '人工缴费'
                })
        
        if fee_collections.data:
            for record in fee_collections.data:
                fee_type = record['fee_type']
                amount = Decimal(str(record['paid_amount']))
                paid_by_type[fee_type] = paid_by_type.get(fee_type, Decimal('0')) + amount
                manual_records.append({
                    'fee_type': fee_type,
                    'fee_type_name': fee_standards.get(fee_type, {}).get('name', fee_type),
                    'amount': float(amount),
                    'payment_method': record.get('payment_method', 'bank_transfer'),
                    'payment_time': record.get('payment_time'),
                    'record_type': '电子缴费'
                })
        
        # 5. 分析缴费完整性
        payment_analysis = []
        total_required = Decimal('0')
        total_paid = Decimal('0')
        
        for fee_type, standard in fee_standards.items():
            required = standard['amount']
            paid = paid_by_type.get(fee_type, Decimal('0'))
            status = '已缴清' if paid >= required else ('部分缴纳' if paid > Decimal('0') else '未缴费')
            
            payment_analysis.append({
                'fee_type': fee_type,
                'fee_type_name': standard['name'],
                'required_amount': float(required),
                'paid_amount': float(paid),
                'remaining_amount': float(max(Decimal('0'), required - paid)),
                'overpaid_amount': float(max(Decimal('0'), paid - required)),
                'status': status
            })
            
            total_required += required
            total_paid += paid
        
        # 6. 检查重复缴费
        duplicate_warnings = []
        for fee_type, paid in paid_by_type.items():
            standard = fee_standards.get(fee_type, {}).get('amount', Decimal('0'))
            if paid > standard:
                duplicate_warnings.append({
                    'fee_type': fee_type,
                    'fee_type_name': fee_standards.get(fee_type, {}).get('name', fee_type),
                    'overpaid_amount': float(paid - standard),
                    'message': f"该费用已超额缴纳 {float(paid - standard):.2f} 元，请核实是否存在重复缴费"
                })
        
        # 7. 生成结果
        result = {
            "status": "success",
            "student_info": {
                "student_no": student_no,
                "student_name": student_name,
                "class_name": class_name
            },
            "payment_summary": {
                "total_required": float(total_required),
                "total_paid": float(total_paid),
                "total_remaining": float(max(Decimal('0'), total_required - total_paid)),
                "completion_rate": float(total_paid / total_required * 100) if total_required > 0 else 0
            },
            "payment_details": payment_analysis,
            "payment_records": manual_records,
            "warnings": {
                "has_duplicate": len(duplicate_warnings) > 0,
                "duplicate_details": duplicate_warnings,
                "has_unpaid": total_paid < total_required
            },
            "suggestions": []
        }
        
        # 8. 生成建议
        if total_paid < total_required:
            unpaid_types = [item for item in payment_analysis if item['status'] == '未缴费']
            partial_types = [item for item in payment_analysis if item['status'] == '部分缴纳']
            
            if unpaid_types:
                result["suggestions"].append(f"该学生还有 {len(unpaid_types)} 项费用未缴纳：" + 
                    "、".join([f"{t['fee_type_name']}({t['required_amount']}元)" for t in unpaid_types]))
            
            if partial_types:
                result["suggestions"].append(f"该学生有 {len(partial_types)} 项费用部分缴纳：" +
                    "、".join([f"{t['fee_type_name']}还差{t['remaining_amount']}元" for t in partial_types]))
        
        if duplicate_warnings:
            result["suggestions"].append(f"⚠️ 发现重复缴费：{len(duplicate_warnings)} 项费用超额缴纳，请核实")
        
        print(f"✅ 分析完成: 总应缴{float(total_required):.2f}元, 已缴{float(total_paid):.2f}元, 完成率{float(total_paid/total_required*100):.1f}%")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 分析失败: {str(e)}"
        print(error_msg)
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


@tool
@observe
def check_duplicate_payment(
    student_no: str,
    fee_type: str,
    amount: float,
    academic_year: str = "2024-2025",
    runtime: ToolRuntime = None
) -> str:
    """
    检查是否存在重复缴费
    
    Args:
        student_no: 学号
        fee_type: 费用类型
        amount: 本次缴费金额
        academic_year: 学年
    
    Returns:
        检查结果（JSON格式）
    """
    try:
        print(f"🔍 检查重复缴费: 学号={student_no}, 费用类型={fee_type}, 金额={amount}")
        
        client = get_supabase_client()
        
        # 查询该学生该费用类型的已有缴费记录
        manual_payments = client.table('manual_payments').select('*')\
            .eq('student_no', student_no)\
            .eq('fee_type', fee_type)\
            .eq('academic_year', academic_year)\
            .execute()
        
        fee_collections = client.table('fee_collections').select('*')\
            .eq('student_no', student_no)\
            .eq('fee_type', fee_type)\
            .eq('academic_year', academic_year)\
            .execute()
        
        # 计算已缴金额
        total_paid = Decimal('0')
        existing_records = []
        
        if manual_payments.data:
            for record in manual_payments.data:
                total_paid += Decimal(str(record['amount']))
                existing_records.append({
                    'amount': float(record['amount']),
                    'payment_method': record['payment_method'],
                    'payment_date': record['payment_date'],
                    'record_type': '人工缴费'
                })
        
        if fee_collections.data:
            for record in fee_collections.data:
                total_paid += Decimal(str(record['paid_amount']))
                existing_records.append({
                    'amount': float(record['paid_amount']),
                    'payment_method': record.get('payment_method', 'bank_transfer'),
                    'payment_time': record.get('payment_time'),
                    'record_type': '电子缴费'
                })
        
        # 费用标准
        fee_standards = {
            'tuition': Decimal('5000'),
            'accommodation': Decimal('2800'),
            'meal': Decimal('2000'),
            'materials': Decimal('800')
        }
        
        standard = fee_standards.get(fee_type, Decimal('0'))
        new_total = total_paid + Decimal(str(amount))
        
        result = {
            "status": "success",
            "student_no": student_no,
            "fee_type": fee_type,
            "current_payment": amount,
            "existing_paid": float(total_paid),
            "total_after_payment": float(new_total),
            "standard_amount": float(standard),
            "is_duplicate": new_total > standard,
            "overpaid_amount": float(max(Decimal('0'), new_total - standard)),
            "existing_records": existing_records,
            "warning": None
        }
        
        if new_total > standard:
            result["warning"] = f"⚠️ 该费用标准金额为{float(standard):.2f}元，本次缴费后总额将达到{float(new_total):.2f}元，超额{float(new_total - standard):.2f}元，可能存在重复缴费"
        
        print(f"✅ 检查完成: 已缴{float(total_paid):.2f}元, 本次{amount:.2f}元, 标准{float(standard):.2f}元")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 检查失败: {str(e)}"
        print(error_msg)
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)
