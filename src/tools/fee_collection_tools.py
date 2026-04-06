# pyright: reportOptionalMemberAccess=false, reportGeneralTypeIssues=false, reportAttributeAccessIssue=false, reportOptionalSubscript=false, reportOptionalCall=false, reportOptionalIterable=false, reportOptionalContextManager=false, reportOptionalOperand=false, reportIndexIssue=false, reportCallIssue=false, reportOperatorIssue=false, reportAssignmentType=false, reportArgumentType=false, reportReturnType=false
"""
收费管理工具
用于学费/住宿费管理、对账、欠费查询等功能
"""
from langchain.tools import tool, ToolRuntime
from typing import Optional, Dict, Any, List
from storage.database.supabase_client import get_supabase_client
from postgrest.exceptions import APIError
from cozeloop.decorator import observe
from datetime import datetime


@tool
@observe
def query_fee_status(
    student_no: Optional[str] = None,
    academic_year: Optional[str] = None,
    fee_type: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 20,
    runtime: ToolRuntime = None
) -> str:
    """
    查询收费状态
    
    Args:
        student_no: 学号（可选）
        academic_year: 学年（可选，如：2024-2025）
        fee_type: 费用类型（tuition/accommodation/other）
        status: 缴费状态（unpaid/partial/paid）
        limit: 返回记录数量限制（默认20条）
    
    Returns:
        收费状态信息
    """
    try:
        client = get_supabase_client()
        
        # 构建查询
        query = client.table('fee_collections').select('*')
        
        if student_no:
            query = query.eq('student_no', student_no)
        if academic_year:
            query = query.eq('academic_year', academic_year)
        if fee_type:
            query = query.eq('fee_type', fee_type)
        if status:
            query = query.eq('status', status)
        
        response = query.order('student_no').limit(limit).execute()
        
        if not response.data:
            return "未找到符合条件的收费记录"
        
        # 格式化输出
        result_lines = ["## 收费状态查询结果\n"]
        result_lines.append("| 学号 | 学生姓名 | 学年 | 费用类型 | 应收金额 | 已缴金额 | 欠费金额 | 状态 |")
        result_lines.append("|------|----------|------|----------|----------|----------|----------|------|")
        
        status_map = {
            'unpaid': '❌ 未缴',
            'partial': '⚠️ 部分缴纳',
            'paid': '✅ 已缴'
        }
        
        fee_type_map = {
            'tuition': '学费',
            'accommodation': '住宿费',
            'other': '其他'
        }
        
        total_receivable = 0
        total_paid = 0
        
        for record in response.data:
            amount = float(record['amount'])
            paid_amount = float(record['paid_amount'])
            arrear = amount - paid_amount
            
            total_receivable += amount
            total_paid += paid_amount
            
            result_lines.append(
                f"| {record['student_no']} | {record['student_name']} | {record['academic_year']} | "
                f"{fee_type_map.get(record['fee_type'], record['fee_type'])} | "
                f"¥{amount:,.2f} | ¥{paid_amount:,.2f} | ¥{arrear:,.2f} | "
                f"{status_map.get(record['status'], record['status'])} |"
            )
        
        # 添加汇总行
        result_lines.append(f"| **合计** | - | - | - | **¥{total_receivable:,.2f}** | "
                           f"**¥{total_paid:,.2f}** | **¥{total_receivable - total_paid:,.2f}** | - |")
        
        return "\n".join(result_lines)
        
    except APIError as e:
        return f"查询收费状态失败: {e.message}"
    except Exception as e:
        return f"查询收费状态时发生错误: {str(e)}"


@tool
@observe
def reconcile_fees(
    student_no: str,
    fee_type: str,
    academic_year: str,
    paid_amount: float,
    payment_method: str,
    runtime: ToolRuntime = None
) -> str:
    """
    学费/住宿费对账（记录缴费）
    
    Args:
        student_no: 学号
        fee_type: 费用类型（tuition/accommodation/other）
        academic_year: 学年（如：2024-2025）
        paid_amount: 本次缴纳金额
        payment_method: 缴费方式（如：银行转账、现金、微信等）
    
    Returns:
        对账结果
    """
    try:
        client = get_supabase_client()
        
        # 查询收费记录
        response = client.table('fee_collections').select('*') \
            .eq('student_no', student_no) \
            .eq('fee_type', fee_type) \
            .eq('academic_year', academic_year) \
            .maybe_single().execute()
        
        if response is None:
            return f"❌ 未找到学号 {student_no} 在 {academic_year} 学年的{fee_type}收费记录"
        
        record = response.data
        current_paid = float(record['paid_amount'])
        receivable = float(record['amount'])
        
        # 计算新的已缴金额
        new_paid_amount = current_paid + paid_amount
        
        # 判断缴费状态
        if new_paid_amount >= receivable:
            new_status = 'paid'
        elif new_paid_amount > 0:
            new_status = 'partial'
        else:
            new_status = 'unpaid'
        
        # 更新记录
        update_data = {
            'paid_amount': new_paid_amount,
            'status': new_status,
            'payment_method': payment_method,
            'payment_time': datetime.now().isoformat()
        }
        
        update_response = client.table('fee_collections').update(update_data) \
            .eq('id', record['id']).execute()
        
        # 如果还有欠费，更新欠费表
        arrear_amount = receivable - new_paid_amount
        if arrear_amount > 0:
            # 检查是否已有欠费记录
            arrear_response = client.table('fee_arrears').select('*') \
                .eq('student_no', student_no) \
                .eq('fee_type', fee_type) \
                .eq('academic_year', academic_year) \
                .maybe_single().execute()
            
            if arrear_response is None:
                # 创建欠费记录
                client.table('fee_arrears').insert({
                    'student_no': student_no,
                    'student_name': record['student_name'],
                    'fee_type': fee_type,
                    'arrear_amount': arrear_amount,
                    'academic_year': academic_year,
                    'status': 'active'
                }).execute()
            else:
                # 更新欠费金额
                client.table('fee_arrears').update({
                    'arrear_amount': arrear_amount,
                    'status': 'active' if arrear_amount > 0 else 'resolved'
                }).eq('id', arrear_response.data['id']).execute()
        else:
            # 如果已缴清，标记欠费记录为已解决
            client.table('fee_arrears').update({
                'status': 'resolved'
            }).eq('student_no', student_no).eq('fee_type', fee_type).eq('academic_year', academic_year).execute()
        
        # 格式化返回结果
        result = "✅ 缴费对账成功\n\n"
        result += f"**学生信息**\n"
        result += f"- 学号：{student_no}\n"
        result += f"- 姓名：{record['student_name']}\n"
        result += f"- 学年：{academic_year}\n"
        result += f"- 费用类型：{fee_type}\n\n"
        
        result += f"**缴费详情**\n"
        result += f"- 应收金额：¥{receivable:,.2f}\n"
        result += f"- 本次缴纳：¥{paid_amount:,.2f}\n"
        result += f"- 累计已缴：¥{new_paid_amount:,.2f}\n"
        result += f"- 剩余欠费：¥{arrear_amount:,.2f}\n"
        result += f"- 缴费方式：{payment_method}\n"
        result += f"- 缴费状态：{new_status}\n"
        
        return result
        
    except APIError as e:
        return f"缴费对账失败: {e.message}"
    except Exception as e:
        return f"缴费对账时发生错误: {str(e)}"


@tool
@observe
def query_arrears(
    student_no: Optional[str] = None,
    academic_year: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 20,
    runtime: ToolRuntime = None
) -> str:
    """
    查询欠费情况
    
    Args:
        student_no: 学号（可选）
        academic_year: 学年（可选）
        status: 欠费状态（active/resolved/waived）
        limit: 返回记录数量限制（默认20条）
    
    Returns:
        欠费记录列表
    """
    try:
        client = get_supabase_client()
        
        # 构建查询
        query = client.table('fee_arrears').select('*')
        
        if student_no:
            query = query.eq('student_no', student_no)
        if academic_year:
            query = query.eq('academic_year', academic_year)
        if status:
            query = query.eq('status', status)
        else:
            # 默认只查询活跃欠费
            query = query.eq('status', 'active')
        
        response = query.order('arrear_amount', desc=True).limit(limit).execute()
        
        if not response.data:
            return "✅ 未发现欠费记录"
        
        # 格式化输出
        result_lines = ["## 欠费记录查询结果\n"]
        result_lines.append("| 学号 | 学生姓名 | 学年 | 费用类型 | 欠费金额 | 催缴次数 | 最近催缴时间 | 状态 |")
        result_lines.append("|------|----------|------|----------|----------|----------|-------------|------|")
        
        status_map = {
            'active': '⚠️ 欠费中',
            'resolved': '✅ 已缴清',
            'waived': '📝 已减免'
        }
        
        total_arrear = 0
        student_count = len(set([r['student_no'] for r in response.data]))
        
        for record in response.data:
            arrear_amount = float(record['arrear_amount'])
            total_arrear += arrear_amount
            
            last_contact = record.get('last_contact_date')
            last_contact_str = datetime.fromisoformat(last_contact.replace('Z', '+00:00')).strftime('%Y-%m-%d') if last_contact else '未催缴'
            
            result_lines.append(
                f"| {record['student_no']} | {record['student_name']} | {record['academic_year']} | "
                f"{record['fee_type']} | ¥{arrear_amount:,.2f} | {record['contact_count']}次 | "
                f"{last_contact_str} | {status_map.get(record['status'], record['status'])} |"
            )
        
        # 添加汇总
        result_lines.append(f"\n**汇总统计**")
        result_lines.append(f"- 欠费学生数：{student_count}人")
        result_lines.append(f"- 欠费总金额：¥{total_arrear:,.2f}")
        
        return "\n".join(result_lines)
        
    except APIError as e:
        return f"查询欠费记录失败: {e.message}"
    except Exception as e:
        return f"查询欠费记录时发生错误: {str(e)}"


@tool
@observe
def record_arrear_contact(
    student_no: str,
    fee_type: str,
    academic_year: str,
    contact_method: str,
    note: Optional[str] = None,
    runtime: ToolRuntime = None
) -> str:
    """
    记录欠费催缴情况
    
    Args:
        student_no: 学号
        fee_type: 费用类型
        academic_year: 学年
        contact_method: 催缴方式（如：电话、短信、邮件等）
        note: 备注（可选）
    
    Returns:
        记录结果
    """
    try:
        client = get_supabase_client()
        
        # 查询欠费记录
        response = client.table('fee_arrears').select('*') \
            .eq('student_no', student_no) \
            .eq('fee_type', fee_type) \
            .eq('academic_year', academic_year) \
            .eq('status', 'active') \
            .maybe_single().execute()
        
        if response is None:
            return f"❌ 未找到学号 {student_no} 的活跃欠费记录"
        
        record = response.data
        
        # 更新催缴次数和时间
        update_data = {
            'contact_count': record['contact_count'] + 1,
            'last_contact_date': datetime.now().isoformat()
        }
        
        update_response = client.table('fee_arrears').update(update_data) \
            .eq('id', record['id']).execute()
        
        result = "✅ 催缴记录已更新\n\n"
        result += f"**学生信息**\n"
        result += f"- 学号：{student_no}\n"
        result += f"- 姓名：{record['student_name']}\n"
        result += f"- 欠费金额：¥{float(record['arrear_amount']):,.2f}\n\n"
        result += f"**催缴记录**\n"
        result += f"- 催缴方式：{contact_method}\n"
        result += f"- 累计催缴：{record['contact_count'] + 1}次\n"
        result += f"- 最近催缴：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        
        if note:
            result += f"- 备注：{note}\n"
        
        return result
        
    except APIError as e:
        return f"记录催缴情况失败: {e.message}"
    except Exception as e:
        return f"记录催缴情况时发生错误: {str(e)}"
