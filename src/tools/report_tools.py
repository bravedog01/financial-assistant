# pyright: reportMissingImports=false, reportGeneralTypeIssues=false, reportOptionalMemberAccess=false, reportOptionalSubscript=false, reportOptionalCall=false, reportOptionalIterable=false, reportOptionalContextManager=false, reportOptionalOperand=false, reportAttributeAccessIssue=false, reportIndexIssue=false, reportCallIssue=false, reportOperatorIssue=false, reportAssignmentType=false, reportArgumentType=false, reportReturnType=false, reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
"""
报表生成工具
用于生成各类财务报表
"""
from langchain.tools import tool, ToolRuntime
from typing import Optional, Dict, Any, List
from storage.database.supabase_client import get_supabase_client
from postgrest.exceptions import APIError
from cozeloop.decorator import observe
from datetime import datetime
from coze_coding_dev_sdk import DocumentGenerationClient


@tool
@observe
def generate_budget_report(
    department: Optional[str] = None,
    fiscal_year: Optional[int] = None,
    runtime: ToolRuntime = None
) -> str:
    """
    生成预算执行报表
    
    Args:
        department: 部门名称（可选，不填则生成全校报表）
        fiscal_year: 财年（可选，默认当前年份）
    
    Returns:
        报表下载链接
    """
    try:
        client = get_supabase_client()
        
        # 确定财年
        if fiscal_year is None:
            fiscal_year = datetime.now().year
        
        # 查询预算数据
        query = client.table('budgets').select('*').eq('fiscal_year', fiscal_year)
        if department:
            query = query.eq('department', department)
        
        response = query.order('department').execute()
        
        if not response.data:
            return f"未找到{fiscal_year}财年的预算数据"
        
        # 计算统计数据
        total_budget = 0
        total_used = 0
        department_stats = {}
        
        for record in response.data:
            budget_amount = float(record['budget_amount'])
            used_amount = float(record['used_amount'])
            
            total_budget += budget_amount
            total_used += used_amount
            
            dept = record['department']
            if dept not in department_stats:
                department_stats[dept] = {
                    'budget': 0,
                    'used': 0,
                    'categories': []
                }
            
            department_stats[dept]['budget'] += budget_amount
            department_stats[dept]['used'] += used_amount
            department_stats[dept]['categories'].append({
                'name': record['category'],
                'budget': budget_amount,
                'used': used_amount,
                'rate': (used_amount / budget_amount * 100) if budget_amount > 0 else 0
            })
        
        # 生成Markdown报表
        report_lines = [
            f"# {fiscal_year}财年预算执行报表",
            "",
            f"**生成时间**：{datetime.now().strftime('%Y年%m月%d日 %H:%M')}",
            "",
            "## 一、总体概况",
            "",
            f"- 预算总额：¥{total_budget:,.2f}",
            f"- 已使用金额：¥{total_used:,.2f}",
            f"- 剩余金额：¥{total_budget - total_used:,.2f}",
            f"- 整体执行率：{(total_used / total_budget * 100) if total_budget > 0 else 0:.1f}%",
            "",
            "## 二、部门预算执行情况",
            ""
        ]
        
        for dept, stats in sorted(department_stats.items()):
            rate = (stats['used'] / stats['budget'] * 100) if stats['budget'] > 0 else 0
            status = "✅" if rate < 80 else ("⚠️" if rate < 100 else "🔴")
            
            report_lines.append(f"### {status} {dept}")
            report_lines.append("")
            report_lines.append(f"- 预算金额：¥{stats['budget']:,.2f}")
            report_lines.append(f"- 已使用：¥{stats['used']:,.2f}")
            report_lines.append(f"- 执行率：{rate:.1f}%")
            report_lines.append("")
            report_lines.append("**分类明细**")
            report_lines.append("")
            report_lines.append("| 类别 | 预算金额 | 已使用 | 执行率 |")
            report_lines.append("|------|----------|--------|--------|")
            
            for cat in stats['categories']:
                report_lines.append(
                    f"| {cat['name']} | ¥{cat['budget']:,.2f} | ¥{cat['used']:,.2f} | {cat['rate']:.1f}% |"
                )
            
            report_lines.append("")
        
        # 生成PDF
        doc_client = DocumentGenerationClient()
        markdown_content = "\n".join(report_lines)
        
        title = f"budget_report_{fiscal_year}"
        if department:
            title += f"_{department}"
        
        url = doc_client.create_pdf_from_markdown(markdown_content, title)
        
        result = f"✅ 预算报表生成成功\n\n"
        result += f"**报表信息**\n"
        result += f"- 财年：{fiscal_year}年\n"
        result += f"- 部门：{department if department else '全校'}\n"
        result += f"- 预算总额：¥{total_budget:,.2f}\n"
        result += f"- 已使用：¥{total_used:,.2f}\n"
        result += f"- 执行率：{(total_used / total_budget * 100) if total_budget > 0 else 0:.1f}%\n\n"
        result += f"📥 **下载链接**：{url}\n\n"
        result += f"⚠️ 链接有效期：24小时"
        
        return result
        
    except APIError as e:
        return f"生成预算报表失败: {e.message}"
    except Exception as e:
        return f"生成预算报表时发生错误: {str(e)}"


@tool
@observe
def generate_fee_collection_report(
    academic_year: Optional[str] = None,
    fee_type: Optional[str] = None,
    runtime: ToolRuntime = None
) -> str:
    """
    生成收费统计报表
    
    Args:
        academic_year: 学年（可选，如：2024-2025）
        fee_type: 费用类型（可选）
    
    Returns:
        报表下载链接
    """
    try:
        client = get_supabase_client()
        
        # 查询收费数据
        query = client.table('fee_collections').select('*')
        
        if academic_year:
            query = query.eq('academic_year', academic_year)
        if fee_type:
            query = query.eq('fee_type', fee_type)
        
        response = query.execute()
        
        if not response.data:
            return "未找到符合条件的收费数据"
        
        # 统计数据
        total_receivable = 0
        total_paid = 0
        student_count = len(set([r['student_no'] for r in response.data]))
        
        fee_type_stats = {}
        status_stats = {'unpaid': 0, 'partial': 0, 'paid': 0}
        
        for record in response.data:
            amount = float(record['amount'])
            paid_amount = float(record['paid_amount'])
            
            total_receivable += amount
            total_paid += paid_amount
            status_stats[record['status']] += 1
            
            ft = record['fee_type']
            if ft not in fee_type_stats:
                fee_type_stats[ft] = {
                    'receivable': 0,
                    'paid': 0,
                    'count': 0
                }
            
            fee_type_stats[ft]['receivable'] += amount
            fee_type_stats[ft]['paid'] += paid_amount
            fee_type_stats[ft]['count'] += 1
        
        # 生成报表
        report_lines = [
            "# 收费统计报表",
            "",
            f"**生成时间**：{datetime.now().strftime('%Y年%m月%d日 %H:%M')}",
            f"**统计学年**：{academic_year if academic_year else '全部'}",
            "",
            "## 一、总体概况",
            "",
            f"- 学生人数：{student_count}人",
            f"- 应收总额：¥{total_receivable:,.2f}",
            f"- 已收总额：¥{total_paid:,.2f}",
            f"- 欠费总额：¥{total_receivable - total_paid:,.2f}",
            f"- 收缴率：{(total_paid / total_receivable * 100) if total_receivable > 0 else 0:.1f}%",
            "",
            "## 二、缴费状态统计",
            "",
            "| 状态 | 人数 | 占比 |",
            "|------|------|------|"
        ]
        
        status_map = {'unpaid': '未缴', 'partial': '部分缴纳', 'paid': '已缴'}
        
        for status, count in status_stats.items():
            rate = (count / len(response.data) * 100) if response.data else 0
            report_lines.append(f"| {status_map[status]} | {count} | {rate:.1f}% |")
        
        report_lines.append("")
        report_lines.append("## 三、分类收费统计")
        report_lines.append("")
        report_lines.append("| 费用类型 | 人数 | 应收金额 | 已收金额 | 欠费金额 | 收缴率 |")
        report_lines.append("|----------|------|----------|----------|----------|--------|")
        
        fee_type_map = {'tuition': '学费', 'accommodation': '住宿费', 'other': '其他'}
        
        for ft, stats in fee_type_stats.items():
            arrear = stats['receivable'] - stats['paid']
            rate = (stats['paid'] / stats['receivable'] * 100) if stats['receivable'] > 0 else 0
            report_lines.append(
                f"| {fee_type_map.get(ft, ft)} | {stats['count']} | "
                f"¥{stats['receivable']:,.2f} | ¥{stats['paid']:,.2f} | "
                f"¥{arrear:,.2f} | {rate:.1f}% |"
            )
        
        # 生成PDF
        doc_client = DocumentGenerationClient()
        markdown_content = "\n".join(report_lines)
        
        title = "fee_collection_report"
        if academic_year:
            title += f"_{academic_year.replace('-', '_')}"
        
        url = doc_client.create_pdf_from_markdown(markdown_content, title)
        
        result = f"✅ 收费报表生成成功\n\n"
        result += f"**报表信息**\n"
        result += f"- 学年：{academic_year if academic_year else '全部'}\n"
        result += f"- 学生人数：{student_count}人\n"
        result += f"- 应收总额：¥{total_receivable:,.2f}\n"
        result += f"- 已收总额：¥{total_paid:,.2f}\n"
        result += f"- 收缴率：{(total_paid / total_receivable * 100) if total_receivable > 0 else 0:.1f}%\n\n"
        result += f"📥 **下载链接**：{url}\n\n"
        result += f"⚠️ 链接有效期：24小时"
        
        return result
        
    except APIError as e:
        return f"生成收费报表失败: {e.message}"
    except Exception as e:
        return f"生成收费报表时发生错误: {str(e)}"


@tool
@observe
def generate_reimbursement_report(
    department: Optional[str] = None,
    status: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    runtime: ToolRuntime = None
) -> str:
    """
    生成报销统计报表
    
    Args:
        department: 部门名称（可选）
        status: 报销状态（可选）
        start_date: 开始日期（可选，YYYY-MM-DD格式）
        end_date: 结束日期（可选，YYYY-MM-DD格式）
    
    Returns:
        报表下载链接
    """
    try:
        client = get_supabase_client()
        
        # 构建查询
        query = client.table('reimbursements').select('*')
        
        if department:
            query = query.eq('department', department)
        if status:
            query = query.eq('status', status)
        
        response = query.order('created_at', desc=True).execute()
        
        if not response.data:
            return "未找到符合条件的报销数据"
        
        # 统计数据
        total_amount = 0
        approved_amount = 0
        pending_amount = 0
        
        status_stats = {}
        department_stats = {}
        
        for record in response.data:
            amount = float(record['amount'])
            total_amount += amount
            
            st = record['status']
            if st not in status_stats:
                status_stats[st] = {'count': 0, 'amount': 0}
            status_stats[st]['count'] += 1
            status_stats[st]['amount'] += amount
            
            if st == 'approved':
                approved_amount += amount
            elif st == 'pending':
                pending_amount += amount
            
            dept = record['department']
            if dept not in department_stats:
                department_stats[dept] = {'count': 0, 'amount': 0}
            department_stats[dept]['count'] += 1
            department_stats[dept]['amount'] += amount
        
        # 生成报表
        report_lines = [
            "# 报销统计报表",
            "",
            f"**生成时间**：{datetime.now().strftime('%Y年%m月%d日 %H:%M')}",
            "",
            "## 一、总体概况",
            "",
            f"- 报销申请总数：{len(response.data)}笔",
            f"- 申请总金额：¥{total_amount:,.2f}",
            f"- 已批准金额：¥{approved_amount:,.2f}",
            f"- 待审批金额：¥{pending_amount:,.2f}",
            "",
            "## 二、状态统计",
            "",
            "| 状态 | 笔数 | 金额 | 占比 |",
            "|------|------|------|------|"
        ]
        
        status_map = {
            'pending': '待审核',
            'approved': '已批准',
            'rejected': '已拒绝',
            'paid': '已支付'
        }
        
        for st, stats in status_stats.items():
            rate = (stats['amount'] / total_amount * 100) if total_amount > 0 else 0
            report_lines.append(
                f"| {status_map.get(st, st)} | {stats['count']} | "
                f"¥{stats['amount']:,.2f} | {rate:.1f}% |"
            )
        
        report_lines.append("")
        report_lines.append("## 三、部门报销统计")
        report_lines.append("")
        report_lines.append("| 部门 | 笔数 | 金额 | 占比 |")
        report_lines.append("|------|------|------|------|")
        
        for dept, stats in sorted(department_stats.items(), key=lambda x: x[1]['amount'], reverse=True):
            rate = (stats['amount'] / total_amount * 100) if total_amount > 0 else 0
            report_lines.append(
                f"| {dept} | {stats['count']} | ¥{stats['amount']:,.2f} | {rate:.1f}% |"
            )
        
        # 生成PDF
        doc_client = DocumentGenerationClient()
        markdown_content = "\n".join(report_lines)
        
        title = "reimbursement_report"
        if department:
            title += f"_{department}"
        
        url = doc_client.create_pdf_from_markdown(markdown_content, title)
        
        result = f"✅ 报销报表生成成功\n\n"
        result += f"**报表信息**\n"
        result += f"- 报销总数：{len(response.data)}笔\n"
        result += f"- 申请总额：¥{total_amount:,.2f}\n"
        result += f"- 已批准：¥{approved_amount:,.2f}\n\n"
        result += f"📥 **下载链接**：{url}\n\n"
        result += f"⚠️ 链接有效期：24小时"
        
        return result
        
    except APIError as e:
        return f"生成报销报表失败: {e.message}"
    except Exception as e:
        return f"生成报销报表时发生错误: {str(e)}"
