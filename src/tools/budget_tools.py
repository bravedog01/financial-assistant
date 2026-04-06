# pyright: reportOptionalMemberAccess=false, reportGeneralTypeIssues=false, reportAttributeAccessIssue=false, reportOptionalSubscript=false, reportOptionalCall=false, reportOptionalIterable=false, reportOptionalContextManager=false, reportOptionalOperand=false, reportIndexIssue=false, reportCallIssue=false, reportOperatorIssue=false, reportAssignmentType=false, reportArgumentType=false, reportReturnType=false
"""
预算管理工具
用于查询预算执行情况、超支预警等功能
"""
from langchain.tools import tool, ToolRuntime
from typing import Optional, Dict, Any, List
from storage.database.supabase_client import get_supabase_client
from postgrest.exceptions import APIError
from cozeloop.decorator import observe


@tool
@observe
def query_budget_status(
    department: Optional[str] = None,
    fiscal_year: Optional[int] = None,
    category: Optional[str] = None,
    runtime: ToolRuntime = None
) -> str:
    """
    查询预算执行情况
    
    Args:
        department: 部门名称（可选）
        fiscal_year: 财年（可选）
        category: 预算类别（可选）
    
    Returns:
        预算执行情况的详细信息
    """
    try:
        client = get_supabase_client()
        
        # 构建查询
        query = client.table('budgets').select('*')
        
        if department:
            query = query.eq('department', department)
        if fiscal_year:
            query = query.eq('fiscal_year', fiscal_year)
        if category:
            query = query.eq('category', category)
        
        response = query.order('department').execute()
        
        if not response.data:
            return "未找到符合条件的预算记录"
        
        # 格式化输出
        result_lines = ["## 预算执行情况\n"]
        result_lines.append("| 部门 | 类别 | 财年 | 预算金额 | 已使用金额 | 剩余金额 | 执行率 |")
        result_lines.append("|------|------|------|----------|-----------|----------|--------|")
        
        for record in response.data:
            budget_amount = float(record['budget_amount'])
            used_amount = float(record['used_amount'])
            remaining = budget_amount - used_amount
            execution_rate = (used_amount / budget_amount * 100) if budget_amount > 0 else 0
            
            result_lines.append(
                f"| {record['department']} | {record['category']} | {record['fiscal_year']} | "
                f"¥{budget_amount:,.2f} | ¥{used_amount:,.2f} | ¥{remaining:,.2f} | {execution_rate:.1f}% |"
            )
        
        return "\n".join(result_lines)
        
    except APIError as e:
        return f"查询预算失败: {e.message}"
    except Exception as e:
        return f"查询预算时发生错误: {str(e)}"


@tool
@observe
def check_budget_warning(
    threshold: float = 80.0,
    department: Optional[str] = None,
    runtime: ToolRuntime = None
) -> str:
    """
    检查预算超支预警
    
    Args:
        threshold: 预警阈值（百分比，默认80%）
        department: 部门名称（可选，不填则检查所有部门）
    
    Returns:
        预警信息
    """
    try:
        client = get_supabase_client()
        
        # 查询所有预算
        query = client.table('budgets').select('*')
        if department:
            query = query.eq('department', department)
        
        response = query.execute()
        
        if not response.data:
            return "未找到预算记录"
        
        # 筛选超预警阈值的预算
        warnings = []
        for record in response.data:
            budget_amount = float(record['budget_amount'])
            used_amount = float(record['used_amount'])
            execution_rate = (used_amount / budget_amount * 100) if budget_amount > 0 else 0
            
            if execution_rate >= threshold:
                warnings.append({
                    'department': record['department'],
                    'category': record['category'],
                    'budget_amount': budget_amount,
                    'used_amount': used_amount,
                    'remaining': budget_amount - used_amount,
                    'execution_rate': execution_rate
                })
        
        if not warnings:
            return f"✅ 所有预算执行情况正常，未发现超过{threshold}%的预警项"
        
        # 格式化预警信息
        result_lines = [f"## ⚠️ 预算超支预警（阈值：{threshold}%）\n"]
        result_lines.append("| 部门 | 类别 | 预算金额 | 已使用 | 剩余 | 执行率 |")
        result_lines.append("|------|------|----------|--------|------|--------|")
        
        for w in warnings:
            result_lines.append(
                f"| {w['department']} | {w['category']} | ¥{w['budget_amount']:,.2f} | "
                f"¥{w['used_amount']:,.2f} | ¥{w['remaining']:,.2f} | {w['execution_rate']:.1f}% |"
            )
        
        return "\n".join(result_lines)
        
    except APIError as e:
        return f"检查预算预警失败: {e.message}"
    except Exception as e:
        return f"检查预算预警时发生错误: {str(e)}"


@tool
@observe
def update_budget_usage(
    budget_id: int,
    amount: float,
    runtime: ToolRuntime = None
) -> str:
    """
    更新预算使用金额
    
    Args:
        budget_id: 预算ID
        amount: 增加的使用金额（正数表示增加，负数表示减少）
    
    Returns:
        更新结果
    """
    try:
        client = get_supabase_client()
        
        # 先查询当前预算
        response = client.table('budgets').select('*').eq('id', budget_id).maybe_single().execute()
        
        if response is None:
            return f"未找到ID为{budget_id}的预算记录"
        
        current_used = float(response.data['used_amount'])
        new_used = current_used + amount
        
        # 检查是否超支
        budget_amount = float(response.data['budget_amount'])
        if new_used > budget_amount:
            return f"⚠️ 更新失败：预算不足。当前预算¥{budget_amount:,.2f}，已使用¥{current_used:,.2f}，新增¥{amount:,.2f}将导致超支"
        
        # 更新预算
        update_response = client.table('budgets').update({
            'used_amount': new_used
        }).eq('id', budget_id).execute()
        
        return f"✅ 预算更新成功：{response.data['department']} - {response.data['category']}\n" \
               f"   已使用金额：¥{current_used:,.2f} → ¥{new_used:,.2f}\n" \
               f"   剩余预算：¥{budget_amount - new_used:,.2f}"
        
    except APIError as e:
        return f"更新预算失败: {e.message}"
    except Exception as e:
        return f"更新预算时发生错误: {str(e)}"
