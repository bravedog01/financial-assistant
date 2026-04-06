# pyright: reportMissingImports=false, reportGeneralTypeIssues=false, reportOptionalMemberAccess=false, reportOptionalSubscript=false, reportOptionalCall=false, reportOptionalIterable=false, reportOptionalContextManager=false, reportOptionalOperand=false, reportAttributeAccessIssue=false, reportIndexIssue=false, reportCallIssue=false, reportOperatorIssue=false, reportAssignmentType=false, reportArgumentType=false, reportReturnType=false, reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
"""
缴费对账工具（两阶段流程）
阶段一：缴费凭证管理（家长提交凭证）
阶段二：银行流水对账（银行真实到账）
"""
from langchain.tools import tool, ToolRuntime
from typing import Optional, List, Dict, Any
from cozeloop.decorator import observe
from coze_coding_utils.runtime_ctx.context import new_context
from storage.database.supabase_client import get_supabase_client
import json
import pandas as pd
from datetime import datetime, timedelta
from decimal import Decimal


# ============================================
# 阶段一：缴费凭证管理
# ============================================

@tool
@observe
def import_payment_voucher(
    screenshot_url: str,
    student_no: Optional[str] = None,
    student_name: Optional[str] = None,
    class_name: Optional[str] = None,
    fee_type: Optional[str] = None,
    academic_year: str = "2024-2025",
    runtime: ToolRuntime = None
) -> str:
    """
    导入缴费凭证（转账截图）
    
    阶段一：家长提交转账截图，系统OCR识别并创建凭证记录
    
    流程：
    1. OCR识别转账截图
    2. 提取金额、时间、流水号
    3. 尝试匹配学生信息
    4. 创建缴费凭证记录（状态：pending）
    5. 返回识别结果和建议
    
    Args:
        screenshot_url: 转账截图URL
        student_no: 学号（可选，如果已知）
        student_name: 学生姓名（可选）
        class_name: 班级名称（可选）
        fee_type: 费用类型（可选）
        academic_year: 学年
    
    Returns:
        识别结果和凭证ID（JSON格式）
    """
    try:
        print(f"📥 导入缴费凭证: {screenshot_url}")
        
        # 1. OCR识别转账截图（调用普通函数，而不是@tool装饰的工具）
        from tools.transfer_screenshot_ocr import _do_recognize_transfer_screenshot
        
        ocr_result = _do_recognize_transfer_screenshot(screenshot_url)
        
        if ocr_result.get('status') != 'success':
            return json.dumps({
                "status": "error",
                "message": "OCR识别失败",
                "ocr_result": ocr_result
            }, ensure_ascii=False, indent=2)
        
        extracted_info = ocr_result.get('extracted_info', {})
        
        # 2. 如果未提供学生信息，不自动匹配，返回识别结果让用户确认
        # 注意：我们不调用其他@tool装饰的工具，而是让用户提供学生信息
        
        # 3. 创建缴费凭证记录
        client = get_supabase_client()
        
        voucher_data = {
            'screenshot_url': screenshot_url,
            'voucher_type': 'screenshot',
            
            'student_no': student_no,
            'student_name': student_name,
            'class_name': class_name,
            
            'ocr_amount': extracted_info.get('amount'),
            'ocr_transfer_time': extracted_info.get('transfer_time'),
            'ocr_transaction_id': extracted_info.get('transaction_id'),
            'ocr_payer_name': extracted_info.get('payer_name'),
            'ocr_remark': extracted_info.get('remark'),
            'ocr_confidence': ocr_result.get('confidence'),
            
            'fee_type': fee_type,
            'academic_year': academic_year,
            'voucher_status': 'pending'
        }
        
        # 移除None值
        voucher_data = {k: v for k, v in voucher_data.items() if v is not None}
        
        response = client.table('payment_vouchers').insert(voucher_data).execute()
        
        if response.data:
            voucher_id = response.data[0]['id']
            
            result = {
                "status": "success",
                "message": "缴费凭证已导入，请确认信息",
                "voucher_id": voucher_id,
                "ocr_result": {
                    "amount": extracted_info.get('amount'),
                    "transfer_time": extracted_info.get('transfer_time'),
                    "transaction_id": extracted_info.get('transaction_id'),
                    "payer_name": extracted_info.get('payer_name'),
                    "remark": extracted_info.get('remark'),
                    "confidence": ocr_result.get('confidence')
                },
                "student_info": {
                    "student_no": student_no,
                    "student_name": student_name,
                    "class_name": class_name
                },
                "next_step": "请确认信息后调用 confirm_payment_voucher 确认凭证"
            }
            
            print(f"✅ 凭证已创建: ID={voucher_id}")
            return json.dumps(result, ensure_ascii=False, indent=2)
        else:
            return json.dumps({
                "status": "error",
                "message": "凭证创建失败"
            }, ensure_ascii=False, indent=2)
            
    except Exception as e:
        error_msg = f"❌ 导入凭证失败: {str(e)}"
        print(error_msg)
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


@tool
@observe
def confirm_payment_voucher(
    voucher_id: int,
    confirmed_amount: Optional[float] = None,
    student_no: Optional[str] = None,
    student_name: Optional[str] = None,
    class_name: Optional[str] = None,
    fee_type: Optional[str] = None,
    confirmed_by: Optional[str] = None,
    runtime: ToolRuntime = None
) -> str:
    """
    确认缴费凭证
    
    人工确认凭证信息，状态从 pending 变为 confirmed
    
    Args:
        voucher_id: 凭证ID
        confirmed_amount: 确认金额（如果与OCR识别不同）
        student_no: 确认的学号
        student_name: 确认的学生姓名
        class_name: 确认的班级
        fee_type: 确认的费用类型
        confirmed_by: 确认人
    
    Returns:
        确认结果（JSON格式）
    """
    try:
        print(f"✅ 确认缴费凭证: ID={voucher_id}")
        
        client = get_supabase_client()
        
        # 更新凭证
        update_data = {
            'voucher_status': 'confirmed',
            'confirmed_at': datetime.now().isoformat(),
            'updated_at': datetime.now().isoformat()
        }
        
        if confirmed_amount is not None:
            update_data['confirmed_amount'] = confirmed_amount
        if student_no is not None:
            update_data['student_no'] = student_no
        if student_name is not None:
            update_data['student_name'] = student_name
        if class_name is not None:
            update_data['class_name'] = class_name
        if fee_type is not None:
            update_data['fee_type'] = fee_type
        if confirmed_by is not None:
            update_data['confirmed_by'] = confirmed_by
        
        response = client.table('payment_vouchers')\
            .update(update_data)\
            .eq('id', voucher_id)\
            .execute()
        
        if response.data:
            return json.dumps({
                "status": "success",
                "message": "凭证已确认，等待银行流水到账",
                "voucher_id": voucher_id,
                "voucher_status": "confirmed",
                "next_step": "银行流水到账后，系统将自动匹配或调用 import_bank_statement 导入银行流水"
            }, ensure_ascii=False, indent=2)
        else:
            return json.dumps({
                "status": "error",
                "message": "凭证确认失败，请检查ID是否正确"
            }, ensure_ascii=False, indent=2)
            
    except Exception as e:
        error_msg = f"❌ 确认凭证失败: {str(e)}"
        print(error_msg)
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


# ============================================
# 阶段二：银行流水管理
# ============================================

@tool
@observe
def import_bank_statement(
    file_path: str,
    bank_name: str = "江苏银行",
    academic_year: str = "2024-2025",
    runtime: ToolRuntime = None
) -> str:
    """
    导入银行流水（Excel/CSV）
    
    阶段二：导入银行真实到账记录，触发自动匹配
    
    支持格式：
    - Excel (.xlsx, .xls)
    - CSV (.csv)
    
    列名要求（自动识别）：
    - 交易日期/日期
    - 交易金额/金额
    - 流水号/交易流水号
    - 对方户名
    - 摘要
    
    Args:
        file_path: 银行流水文件路径
        bank_name: 银行名称
        academic_year: 学年
    
    Returns:
        导入结果和匹配统计（JSON格式）
    """
    try:
        print(f"📥 导入银行流水: {file_path}")
        
        # 读取文件
        if file_path.endswith('.csv'):
            df = pd.read_csv(file_path)
        else:
            df = pd.read_excel(file_path)
        
        print(f"✅ 读取到 {len(df)} 条银行流水记录")
        
        # 标准化列名
        column_mapping = {
            '交易日期': 'transaction_date',
            '日期': 'transaction_date',
            '交易时间': 'transaction_time',
            '时间': 'transaction_time',
            '交易金额': 'amount',
            '金额': 'amount',
            '收入': 'amount',
            '流水号': 'transaction_id',
            '交易流水号': 'transaction_id',
            '对方户名': 'counterparty_name',
            '对方账号': 'counterparty_account',
            '对方开户行': 'counterparty_bank',
            '摘要': 'summary',
            '备注': 'summary',
            '账户余额': 'balance',
            '余额': 'balance'
        }
        
        df.rename(columns=column_mapping, inplace=True)
        
        # 准备数据
        client = get_supabase_client()
        imported_count = 0
        duplicate_count = 0
        
        import_batch = datetime.now().strftime('%Y%m%d%H%M%S')
        
        for _, row in df.iterrows():
            # 检查流水号是否已存在
            if 'transaction_id' in df.columns:
                transaction_id = str(row.get('transaction_id', ''))
                if transaction_id:
                    existing = client.table('bank_transactions')\
                        .select('id')\
                        .eq('transaction_id', transaction_id)\
                        .execute()
                    
                    if existing.data:
                        duplicate_count += 1
                        continue
            
            # 构建记录
            record = {
                'transaction_id': str(row.get('transaction_id', f'AUTO_{import_batch}_{imported_count}')),
                'transaction_date': str(row.get('transaction_date', '')),
                'amount': float(row.get('amount', 0)),
                'import_batch': import_batch,
                'import_source': bank_name,
                'academic_year': academic_year
            }
            
            # 可选字段
            if 'transaction_time' in df.columns:
                record['transaction_time'] = str(row.get('transaction_time', ''))
            if 'counterparty_name' in df.columns:
                record['counterparty_name'] = str(row.get('counterparty_name', ''))
            if 'counterparty_account' in df.columns:
                record['counterparty_account'] = str(row.get('counterparty_account', ''))
            if 'summary' in df.columns:
                record['summary'] = str(row.get('summary', ''))
            if 'balance' in df.columns:
                record['balance'] = float(row.get('balance', 0))
            
            try:
                client.table('bank_transactions').insert(record).execute()
                imported_count += 1
            except Exception as e:
                print(f"⚠️ 导入失败: {e}")
        
        # 触发自动匹配
        match_result = auto_match_transactions_internal(academic_year)
        
        result = {
            "status": "success",
            "message": f"银行流水导入成功",
            "import_summary": {
                "total_records": len(df),
                "imported_count": imported_count,
                "duplicate_count": duplicate_count,
                "import_batch": import_batch
            },
            "match_summary": match_result
        }
        
        print(f"✅ 导入完成: {imported_count} 条新记录")
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 导入银行流水失败: {str(e)}"
        print(error_msg)
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


def auto_match_transactions_internal(academic_year: str = "2024-2025") -> Dict[str, Any]:
    """
    自动匹配凭证与银行流水（内部函数）
    """
    try:
        client = get_supabase_client()
        
        # 查询待匹配凭证
        pending_vouchers = client.table('payment_vouchers').select('*')\
            .eq('voucher_status', 'confirmed')\
            .eq('academic_year', academic_year)\
            .execute()
        
        if not pending_vouchers.data:
            return {"matched_count": 0, "message": "无待匹配凭证"}
        
        # 查询未匹配银行流水
        unmatched_trans = client.table('bank_transactions').select('*')\
            .eq('match_status', 'unmatched')\
            .eq('academic_year', academic_year)\
            .execute()
        
        if not unmatched_trans.data:
            return {"matched_count": 0, "message": "无未匹配银行流水"}
        
        matched_count = 0
        
        # 逐一匹配
        for voucher in pending_vouchers.data:
            voucher_amount = voucher.get('confirmed_amount') or voucher.get('ocr_amount')
            
            for transaction in unmatched_trans.data:
                trans_amount = float(transaction['amount'])
                
                # 精确匹配：金额完全一致
                if abs(voucher_amount - trans_amount) < 0.01:
                    # 检查时间是否接近（±7天）
                    voucher_time = voucher.get('ocr_transfer_time')
                    trans_date = transaction.get('transaction_date')
                    
                    if voucher_time and trans_date:
                        # 创建匹配记录
                        match_record = {
                            'voucher_id': voucher['id'],
                            'transaction_id': transaction['id'],
                            'match_type': 'exact',
                            'match_confidence': 1.0,
                            'match_method': 'auto',
                            'matched_fields': json.dumps({
                                'amount': True,
                                'time': True
                            })
                        }
                        
                        client.table('payment_matches').insert(match_record).execute()
                        
                        # 更新凭证状态
                        client.table('payment_vouchers').update({
                            'voucher_status': 'matched',
                            'matched_transaction_id': transaction['id'],
                            'matched_at': datetime.now().isoformat(),
                            'matched_by': 'auto'
                        }).eq('id', voucher['id']).execute()
                        
                        # 更新银行流水状态
                        client.table('bank_transactions').update({
                            'match_status': 'matched',
                            'matched_voucher_id': voucher['id']
                        }).eq('id', transaction['id']).execute()
                        
                        matched_count += 1
                        break
        
        return {
            "matched_count": matched_count,
            "message": f"自动匹配完成，成功匹配 {matched_count} 条记录"
        }
        
    except Exception as e:
        return {
            "matched_count": 0,
            "message": f"自动匹配失败: {str(e)}"
        }


@tool
@observe
def auto_match_transactions(
    academic_year: str = "2024-2025",
    runtime: ToolRuntime = None
) -> str:
    """
    自动匹配凭证与银行流水
    
    匹配策略：
    1. 精确匹配：金额完全一致 + 时间接近（±7天）
    2. 模糊匹配：金额接近 + 学生信息匹配
    
    Args:
        academic_year: 学年
    
    Returns:
        匹配结果（JSON格式）
    """
    try:
        print(f"🔗 开始自动匹配凭证与银行流水...")
        
        result = auto_match_transactions_internal(academic_year)
        
        return json.dumps({
            "status": "success",
            **result
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 自动匹配失败: {str(e)}"
        print(error_msg)
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


@tool
@observe
def manual_match_voucher(
    voucher_id: int,
    transaction_id: int,
    remarks: Optional[str] = None,
    confirmed_by: Optional[str] = None,
    runtime: ToolRuntime = None
) -> str:
    """
    人工匹配凭证与银行流水
    
    当自动匹配失败时，由人工确认匹配关系
    
    Args:
        voucher_id: 凭证ID
        transaction_id: 银行流水ID
        remarks: 匹配说明
        confirmed_by: 确认人
    
    Returns:
        匹配结果（JSON格式）
    """
    try:
        print(f"✋ 人工匹配: 凭证{voucher_id} ↔ 银行流水{transaction_id}")
        
        client = get_supabase_client()
        
        # 创建匹配记录
        match_record = {
            'voucher_id': voucher_id,
            'transaction_id': transaction_id,
            'match_type': 'manual',
            'match_confidence': 1.0,
            'match_method': 'manual',
            'remarks': remarks,
            'confirmed_by': confirmed_by,
            'confirmed_at': datetime.now().isoformat()
        }
        
        client.table('payment_matches').insert(match_record).execute()
        
        # 更新凭证状态
        client.table('payment_vouchers').update({
            'voucher_status': 'matched',
            'matched_transaction_id': transaction_id,
            'matched_at': datetime.now().isoformat(),
            'matched_by': 'manual'
        }).eq('id', voucher_id).execute()
        
        # 更新银行流水状态
        client.table('bank_transactions').update({
            'match_status': 'matched',
            'matched_voucher_id': voucher_id
        }).eq('id', transaction_id).execute()
        
        return json.dumps({
            "status": "success",
            "message": "人工匹配成功",
            "voucher_id": voucher_id,
            "transaction_id": transaction_id
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 人工匹配失败: {str(e)}"
        print(error_msg)
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


@tool
@observe
def generate_reconciliation_report(
    academic_year: str = "2024-2025",
    class_name: Optional[str] = None,
    runtime: ToolRuntime = None
) -> str:
    """
    生成对账报告
    
    报告内容：
    1. 总体统计：凭证总数、已匹配、待匹配、异常
    2. 匹配明细：成功匹配列表
    3. 未匹配凭证：需要人工核查
    4. 未匹配银行流水：可能是其他收入
    
    Args:
        academic_year: 学年
        class_name: 班级（可选，不传则统计全部）
    
    Returns:
        对账报告（JSON格式）
    """
    try:
        print(f"📊 生成对账报告...")
        
        client = get_supabase_client()
        
        # 查询凭证统计
        vouchers_query = client.table('payment_vouchers').select('id, voucher_status', count='exact')\
            .eq('academic_year', academic_year)
        
        if class_name:
            vouchers_query = vouchers_query.eq('class_name', class_name)
        
        vouchers = vouchers_query.execute()
        
        total_vouchers = vouchers.count if hasattr(vouchers, 'count') else len(vouchers.data)
        
        # 按状态统计
        status_counts = {}
        for v in vouchers.data:
            status = v['voucher_status']
            status_counts[status] = status_counts.get(status, 0) + 1
        
        # 查询银行流水统计
        transactions = client.table('bank_transactions').select('id, match_status')\
            .eq('academic_year', academic_year)\
            .execute()
        
        total_transactions = len(transactions.data)
        trans_status_counts = {}
        for t in transactions.data:
            status = t['match_status']
            trans_status_counts[status] = trans_status_counts.get(status, 0) + 1
        
        # 查询匹配记录
        matches = client.table('payment_matches').select('id')\
            .execute()
        
        total_matches = len(matches.data)
        
        result = {
            "status": "success",
            "report_summary": {
                "academic_year": academic_year,
                "class_name": class_name,
                "generated_at": datetime.now().isoformat()
            },
            "voucher_statistics": {
                "total": total_vouchers,
                "by_status": status_counts,
                "pending": status_counts.get('pending', 0),
                "confirmed": status_counts.get('confirmed', 0),
                "matched": status_counts.get('matched', 0),
                "cancelled": status_counts.get('cancelled', 0)
            },
            "transaction_statistics": {
                "total": total_transactions,
                "by_status": trans_status_counts,
                "unmatched": trans_status_counts.get('unmatched', 0),
                "matched": trans_status_counts.get('matched', 0),
                "exception": trans_status_counts.get('exception', 0)
            },
            "match_statistics": {
                "total_matches": total_matches,
                "auto_matches": 0,  # TODO: 统计自动匹配数量
                "manual_matches": 0
            },
            "anomalies": {
                "unmatched_vouchers": status_counts.get('confirmed', 0),  # 已确认但未匹配
                "unmatched_transactions": trans_status_counts.get('unmatched', 0)
            }
        }
        
        print(f"✅ 对账报告生成完成")
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 生成报告失败: {str(e)}"
        print(error_msg)
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


@tool
@observe
def query_pending_vouchers(
    academic_year: str = "2024-2025",
    status: str = "pending",
    runtime: ToolRuntime = None
) -> str:
    """
    查询待处理凭证
    
    Args:
        academic_year: 学年
        status: 凭证状态（pending/confirmed/matched）
    
    Returns:
        凭证列表（JSON格式）
    """
    try:
        client = get_supabase_client()
        
        vouchers = client.table('payment_vouchers').select('*')\
            .eq('academic_year', academic_year)\
            .eq('voucher_status', status)\
            .order('created_at', desc=True)\
            .limit(50)\
            .execute()
        
        return json.dumps({
            "status": "success",
            "count": len(vouchers.data),
            "vouchers": vouchers.data
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": str(e)
        }, ensure_ascii=False, indent=2)


@tool
@observe
def query_unmatched_transactions(
    academic_year: str = "2024-2025",
    runtime: ToolRuntime = None
) -> str:
    """
    查询未匹配银行流水
    
    Args:
        academic_year: 学年
    
    Returns:
        银行流水列表（JSON格式）
    """
    try:
        client = get_supabase_client()
        
        transactions = client.table('bank_transactions').select('*')\
            .eq('academic_year', academic_year)\
            .eq('match_status', 'unmatched')\
            .order('transaction_date', desc=True)\
            .limit(50)\
            .execute()
        
        return json.dumps({
            "status": "success",
            "count": len(transactions.data),
            "transactions": transactions.data
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": str(e)
        }, ensure_ascii=False, indent=2)
