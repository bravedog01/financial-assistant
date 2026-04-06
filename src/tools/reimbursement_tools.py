# pyright: reportMissingImports=false, reportGeneralTypeIssues=false, reportOptionalMemberAccess=false, reportOptionalSubscript=false, reportOptionalCall=false, reportOptionalIterable=false, reportOptionalContextManager=false, reportOptionalOperand=false, reportAttributeAccessIssue=false, reportIndexIssue=false, reportCallIssue=false, reportOperatorIssue=false, reportAssignmentType=false, reportArgumentType=false, reportReturnType=false, reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
"""
报销管理工具
用于提交报销申请、审核报销、查询报销记录等功能
"""
from langchain.tools import tool, ToolRuntime
from typing import Optional, Dict, Any, List
from storage.database.supabase_client import get_supabase_client
from postgrest.exceptions import APIError
from cozeloop.decorator import observe
from datetime import datetime


@tool
@observe
def submit_reimbursement(
    applicant: str,
    department: str,
    amount: float,
    description: str,
    budget_id: Optional[int] = None,
    runtime: ToolRuntime = None
) -> str:
    """
    提交报销申请
    
    Args:
        applicant: 申请人姓名
        department: 所属部门
        amount: 报销金额
        description: 报销说明
        budget_id: 关联预算ID（可选）
    
    Returns:
        提交结果
    """
    try:
        client = get_supabase_client()
        
        # 如果指定了预算，先检查预算余额
        if budget_id:
            budget_response = client.table('budgets').select('*').eq('id', budget_id).maybe_single().execute()
            
            if budget_response is None:
                return f"❌ 提交失败：未找到ID为{budget_id}的预算记录"
            
            budget_data = budget_response.data
            budget_amount = float(budget_data['budget_amount'])
            used_amount = float(budget_data['used_amount'])
            remaining = budget_amount - used_amount
            
            if amount > remaining:
                return f"❌ 提交失败：预算不足\n" \
                       f"   预算：{budget_data['department']} - {budget_data['category']}\n" \
                       f"   剩余预算：¥{remaining:,.2f}，报销金额：¥{amount:,.2f}"
        
        # 插入报销记录
        reimbursement_data = {
            'applicant': applicant,
            'department': department,
            'amount': amount,
            'description': description,
            'status': 'pending'
        }
        
        if budget_id:
            reimbursement_data['budget_id'] = budget_id
        
        response = client.table('reimbursements').insert(reimbursement_data).execute()
        
        if response.data:
            record = response.data[0]
            result = f"✅ 报销申请提交成功\n" \
                     f"   申请编号：{record['id']}\n" \
                     f"   申请人：{applicant}\n" \
                     f"   部门：{department}\n" \
                     f"   金额：¥{amount:,.2f}\n" \
                     f"   说明：{description}\n" \
                     f"   状态：待审核"
            
            if budget_id:
                result += f"\n   关联预算：{budget_data['department']} - {budget_data['category']}"
            
            return result
        else:
            return "❌ 提交失败：数据库操作异常"
            
    except APIError as e:
        return f"提交报销申请失败: {e.message}"
    except Exception as e:
        return f"提交报销申请时发生错误: {str(e)}"


@tool
@observe
def approve_reimbursement(
    reimbursement_id: int,
    action: str,
    reviewer: str,
    comment: Optional[str] = None,
    runtime: ToolRuntime = None
) -> str:
    """
    审核报销申请
    
    Args:
        reimbursement_id: 报销ID
        action: 审核动作（approve/reject）
        reviewer: 审核人姓名
        comment: 审核意见（可选）
    
    Returns:
        审核结果
    """
    try:
        client = get_supabase_client()
        
        # 查询报销记录
        response = client.table('reimbursements').select('*, budgets(*)').eq('id', reimbursement_id).maybe_single().execute()
        
        if response is None:
            return f"❌ 未找到ID为{reimbursement_id}的报销记录"
        
        record = response.data
        
        if record['status'] != 'pending':
            return f"❌ 该报销申请已被处理，当前状态：{record['status']}"
        
        # 更新报销状态
        status_map = {
            'approve': 'approved',
            'reject': 'rejected'
        }
        
        if action not in status_map:
            return f"❌ 无效的审核动作：{action}，请使用 'approve' 或 'reject'"
        
        new_status = status_map[action]
        
        update_data = {
            'status': new_status,
            'reviewer': reviewer,
            'review_comment': comment,
            'reviewed_at': datetime.now().isoformat()
        }
        
        update_response = client.table('reimbursements').update(update_data).eq('id', reimbursement_id).execute()
        
        # 如果批准且有关联预算，更新预算使用金额
        if action == 'approve' and record.get('budget_id'):
            budget_id = record['budget_id']
            amount = float(record['amount'])
            
            # 更新预算使用金额
            budget_update = client.table('budgets').update({
                'used_amount': client.rpc('add_budget_usage', {
                    'budget_id': budget_id,
                    'amount': amount
                })
            }).eq('id', budget_id).execute()
        
        action_text = "批准" if action == 'approve' else "拒绝"
        result = f"✅ 报销申请已{action_text}\n" \
                 f"   申请编号：{reimbursement_id}\n" \
                 f"   申请人：{record['applicant']}\n" \
                 f"   金额：¥{float(record['amount']):,.2f}\n" \
                 f"   审核人：{reviewer}"
        
        if comment:
            result += f"\n   审核意见：{comment}"
        
        if action == 'approve' and record.get('budget_id'):
            budget_data = record.get('budgets')
            if budget_data:
                result += f"\n   已关联预算：{budget_data['department']} - {budget_data['category']}"
        
        return result
        
    except APIError as e:
        return f"审核报销申请失败: {e.message}"
    except Exception as e:
        return f"审核报销申请时发生错误: {str(e)}"


@tool
@observe
def query_reimbursements(
    status: Optional[str] = None,
    department: Optional[str] = None,
    applicant: Optional[str] = None,
    limit: int = 20,
    runtime: ToolRuntime = None
) -> str:
    """
    查询报销记录
    
    Args:
        status: 状态过滤（pending/approved/rejected/paid）
        department: 部门过滤
        applicant: 申请人过滤
        limit: 返回记录数量限制（默认20条）
    
    Returns:
        报销记录列表
    """
    try:
        client = get_supabase_client()
        
        # 构建查询
        query = client.table('reimbursements').select('*')
        
        if status:
            query = query.eq('status', status)
        if department:
            query = query.eq('department', department)
        if applicant:
            query = query.eq('applicant', applicant)
        
        response = query.order('created_at', desc=True).limit(limit).execute()
        
        if not response.data:
            return "未找到符合条件的报销记录"
        
        # 格式化输出
        result_lines = ["## 报销记录查询结果\n"]
        result_lines.append("| 编号 | 申请人 | 部门 | 金额 | 状态 | 提交时间 | 说明 |")
        result_lines.append("|------|--------|------|------|------|----------|------|")
        
        status_map = {
            'pending': '待审核',
            'approved': '已批准',
            'rejected': '已拒绝',
            'paid': '已支付'
        }
        
        for record in response.data:
            created_at = datetime.fromisoformat(record['created_at'].replace('Z', '+00:00'))
            status_text = status_map.get(record['status'], record['status'])
            
            result_lines.append(
                f"| {record['id']} | {record['applicant']} | {record['department']} | "
                f"¥{float(record['amount']):,.2f} | {status_text} | "
                f"{created_at.strftime('%Y-%m-%d %H:%M')} | {record['description'][:20]}... |"
            )
        
        return "\n".join(result_lines)
        
    except APIError as e:
        return f"查询报销记录失败: {e.message}"
    except Exception as e:
        return f"查询报销记录时发生错误: {str(e)}"
