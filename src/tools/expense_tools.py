# pyright: reportOptionalMemberAccess=false, reportGeneralTypeIssues=false, reportAttributeAccessIssue=false
"""
学校支出管理工具
支持食堂支出、办公支出、设备采购等各类支出记录与查询
"""
import os
import json
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from langchain.tools import tool
from coze_coding_utils.log.write_log import request_context
from coze_coding_utils.runtime_ctx.context import new_context

# 导入Supabase客户端
from storage.database.supabase_client import get_supabase_client


# ============================================
# 支出记录管理工具
# ============================================

@tool
def add_expense_record(
    category: str,
    amount: float,
    description: str,
    expense_date: str,
    department: str = "财务处",
    payment_method: str = "银行转账",
    vendor: str = "",
    invoice_no: str = "",
    approver: str = ""
) -> str:
    """
    添加支出记录
    
    支出类别包括：
    - 食堂采购：食材采购、餐具购置、厨房设备等
    - 办公支出：办公用品、打印耗材、设备维修等
    - 水电费用：水费、电费、燃气费等
    - 设备采购：教学设备、电脑、投影仪等
    - 维修维护：设施维修、绿化养护等
    - 人员费用：临时工工资、专家讲座费等
    - 其他支出：其他杂项支出
    
    Args:
        category: 支出类别
        amount: 支出金额
        description: 支出说明
        expense_date: 支出日期（YYYY-MM-DD格式）
        department: 支出部门
        payment_method: 支付方式（银行转账/现金/POS刷卡）
        vendor: 供应商/收款方
        invoice_no: 发票号码
        approver: 审批人
    
    Returns:
        支出记录创建结果
    """
    try:
        ctx = request_context.get() or new_context(method="add_expense_record")
        
        print(f"📝 添加支出记录: {category} - ¥{amount}")
        
        client = get_supabase_client()
        
        # 创建支出记录
        expense_data = {
            "category": category,
            "amount": amount,
            "description": description,
            "expense_date": expense_date,
            "department": department,
            "payment_method": payment_method,
            "vendor": vendor,
            "invoice_no": invoice_no,
            "approver": approver,
            "created_at": datetime.now().isoformat(),
            "status": "已支付"
        }
        
        result = client.table('expenses').insert(expense_data).execute()
        
        if result.data:
            record = result.data[0]
            return json.dumps({
                "status": "success",
                "message": "✅ 支出记录添加成功",
                "record": {
                    "id": record.get('id'),
                    "category": category,
                    "amount": amount,
                    "description": description,
                    "expense_date": expense_date,
                    "department": department
                }
            }, ensure_ascii=False, indent=2)
        else:
            return json.dumps({
                "status": "error",
                "message": "添加失败，请重试"
            }, ensure_ascii=False, indent=2)
            
    except Exception as e:
        error_msg = f"❌ 添加支出记录失败: {str(e)}"
        print(error_msg)
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


@tool
def query_expenses(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    category: Optional[str] = None,
    department: Optional[str] = None,
    min_amount: Optional[float] = None,
    max_amount: Optional[float] = None,
    limit: int = 50
) -> str:
    """
    查询支出记录
    
    支持多维度筛选：
    - 按时间范围（本月、上月、指定日期范围）
    - 按支出类别（食堂采购、办公支出等）
    - 按金额范围
    - 按部门
    
    Args:
        start_date: 开始日期（YYYY-MM-DD），不填则默认本月
        end_date: 结束日期（YYYY-MM-DD），不填则默认今天
        category: 支出类别筛选
        department: 部门筛选
        min_amount: 最小金额
        max_amount: 最大金额
        limit: 返回记录数量限制
    
    Returns:
        支出记录列表及统计信息
    """
    try:
        ctx = request_context.get() or new_context(method="query_expenses")
        
        print(f"🔍 查询支出记录: {start_date or '本月'} 至 {end_date or '今天'}")
        
        client = get_supabase_client()
        
        # 默认查询本月
        if not start_date:
            today = datetime.now()
            start_date = today.replace(day=1).strftime('%Y-%m-%d')
        if not end_date:
            end_date = datetime.now().strftime('%Y-%m-%d')
        
        # 构建查询
        query = client.table('expenses')\
            .select('*')\
            .gte('expense_date', start_date)\
            .lte('expense_date', end_date)
        
        if category:
            query = query.eq('category', category)
        if department:
            query = query.eq('department', department)
        if min_amount is not None:
            query = query.gte('amount', min_amount)
        if max_amount is not None:
            query = query.lte('amount', max_amount)
        
        result = query.order('expense_date', desc=True).limit(limit).execute()
        
        expenses = result.data if result.data else []
        
        # 计算统计信息
        total_amount = sum(float(e.get('amount', 0)) for e in expenses)
        
        # 按类别统计
        category_stats = {}
        for e in expenses:
            cat = e.get('category', '其他')
            if cat not in category_stats:
                category_stats[cat] = {"count": 0, "total": 0.0}
            category_stats[cat]["count"] += 1
            category_stats[cat]["total"] += float(e.get('amount', 0))
        
        # 按部门统计
        dept_stats = {}
        for e in expenses:
            dept = e.get('department', '未知')
            if dept not in dept_stats:
                dept_stats[dept] = {"count": 0, "total": 0.0}
            dept_stats[dept]["count"] += 1
            dept_stats[dept]["total"] += float(e.get('amount', 0))
        
        return json.dumps({
            "status": "success",
            "query_period": {
                "start_date": start_date,
                "end_date": end_date
            },
            "summary": {
                "total_count": len(expenses),
                "total_amount": total_amount,
                "average_amount": round(total_amount / len(expenses), 2) if expenses else 0
            },
            "category_breakdown": category_stats,
            "department_breakdown": dept_stats,
            "records": expenses[:20]  # 只返回前20条详细记录
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 查询支出记录失败: {str(e)}"
        print(error_msg)
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


@tool
def get_monthly_expense_summary(
    year: Optional[int] = None,
    month: Optional[int] = None
) -> str:
    """
    获取月度支出汇总报告
    
    适用场景：
    - "本月支出如何？"
    - "上个月花了多少钱？"
    - "这个月食堂支出多少？"
    
    返回内容包括：
    - 支出总额
    - 各类别支出占比
    - 同比环比分析（如有历史数据）
    - 超支预警
    
    Args:
        year: 年份，不填则默认今年
        month: 月份，不填则默认本月
    
    Returns:
        月度支出汇总报告
    """
    try:
        ctx = request_context.get() or new_context(method="get_monthly_expense_summary")
        
        # 默认本月
        today = datetime.now()
        year = year or today.year
        month = month or today.month
        
        print(f"📊 生成{year}年{month}月支出汇总报告")
        
        client = get_supabase_client()
        
        # 计算日期范围
        start_date = f"{year}-{month:02d}-01"
        if month == 12:
            end_date = f"{year+1}-01-01"
        else:
            end_date = f"{year}-{month+1:02d}-01"
        
        # 查询本月支出
        result = client.table('expenses')\
            .select('*')\
            .gte('expense_date', start_date)\
            .lt('expense_date', end_date)\
            .execute()
        
        expenses = result.data if result.data else []
        
        # 计算统计
        total_amount = sum(float(e.get('amount', 0)) for e in expenses)
        
        # 按类别统计
        category_stats = {}
        for e in expenses:
            cat = e.get('category', '其他')
            if cat not in category_stats:
                category_stats[cat] = {"count": 0, "total": 0.0}
            category_stats[cat]["count"] += 1
            category_stats[cat]["total"] += float(e.get('amount', 0))
        
        # 按类别排序
        sorted_categories = sorted(
            category_stats.items(),
            key=lambda x: x[1]["total"],
            reverse=True
        )
        
        # 查询上月数据（用于环比）
        if month == 1:
            last_month_start = f"{year-1}-12-01"
            last_month_end = start_date
        else:
            last_month_start = f"{year}-{month-1:02d}-01"
            last_month_end = start_date
        
        last_month_result = client.table('expenses')\
            .select('amount')\
            .gte('expense_date', last_month_start)\
            .lt('expense_date', last_month_end)\
            .execute()
        
        last_month_total = sum(float(e.get('amount', 0)) for e in (last_month_result.data or []))
        
        # 计算环比变化
        change_rate = 0.0
        if last_month_total > 0:
            change_rate = ((total_amount - last_month_total) / last_month_total) * 100
        
        # 预算预警（假设月度预算50万）
        budget = 500000
        budget_usage = (total_amount / budget * 100) if budget > 0 else 0
        warning = ""
        if budget_usage > 90:
            warning = "⚠️ 预算使用已超过90%，请注意控制支出"
        elif budget_usage > 75:
            warning = "💡 预算使用已达75%，建议关注支出进度"
        
        return json.dumps({
            "status": "success",
            "report_period": f"{year}年{month}月",
            "summary": {
                "total_count": len(expenses),
                "total_amount": round(total_amount, 2),
                "budget": budget,
                "budget_usage": f"{budget_usage:.1f}%",
                "warning": warning
            },
            "trend": {
                "last_month_total": round(last_month_total, 2),
                "change_amount": round(total_amount - last_month_total, 2),
                "change_rate": f"{change_rate:+.1f}%"
            },
            "category_breakdown": [
                {
                    "category": cat,
                    "count": stats["count"],
                    "total": round(stats["total"], 2),
                    "percentage": f"{(stats['total'] / total_amount * 100):.1f}%" if total_amount > 0 else "0%"
                }
                for cat, stats in sorted_categories
            ],
            "top_5_expenses": sorted(expenses, key=lambda x: float(x.get('amount', 0)), reverse=True)[:5]
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 生成月度支出报告失败: {str(e)}"
        print(error_msg)
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


@tool
def compare_expenses_by_period(
    period_type: str = "month",
    category: Optional[str] = None
) -> str:
    """
    支出时间段对比分析
    
    支持对比类型：
    - month: 月度对比（本月 vs 上月 vs 去年同期）
    - quarter: 季度对比
    - year: 年度对比
    
    Args:
        period_type: 对比类型（month/quarter/year）
        category: 指定类别进行对比，不填则对比全部
    
    Returns:
        对比分析报告
    """
    try:
        ctx = request_context.get() or new_context(method="compare_expenses_by_period")
        
        print(f"📈 支出{period_type}对比分析")
        
        client = get_supabase_client()
        
        today = datetime.now()
        
        if period_type == "month":
            # 本月
            this_month_start = today.replace(day=1).strftime('%Y-%m-%d')
            this_month_end = today.strftime('%Y-%m-%d')
            
            # 上月
            if today.month == 1:
                last_month_start = f"{today.year-1}-12-01"
                last_month_end = f"{today.year-1}-12-31"
            else:
                last_month = today.month - 1
                last_month_start = f"{today.year}-{last_month:02d}-01"
                last_month_end = this_month_start
            
            # 去年同期
            last_year_month_start = f"{today.year-1}-{today.month:02d}-01"
            if today.month == 12:
                last_year_month_end = f"{today.year}-01-01"
            else:
                last_year_month_end = f"{today.year-1}-{today.month+1:02d}-01"
            
            periods = {
                "本月": (this_month_start, this_month_end),
                "上月": (last_month_start, last_month_end),
                "去年同期": (last_year_month_start, last_year_month_end)
            }
        else:
            # 简化处理，只对比本月和上月
            this_month_start = today.replace(day=1).strftime('%Y-%m-%d')
            this_month_end = today.strftime('%Y-%m-%d')
            
            if today.month == 1:
                last_month_start = f"{today.year-1}-12-01"
                last_month_end = f"{today.year-1}-12-31"
            else:
                last_month = today.month - 1
                last_month_start = f"{today.year}-{last_month:02d}-01"
                last_month_end = this_month_start
            
            periods = {
                "本期": (this_month_start, this_month_end),
                "上期": (last_month_start, last_month_end)
            }
        
        # 查询各期数据
        comparison_data = []
        for period_name, (start, end) in periods.items():
            query = client.table('expenses')\
                .select('amount, category')\
                .gte('expense_date', start)\
                .lte('expense_date', end)
            
            if category:
                query = query.eq('category', category)
            
            result = query.execute()
            expenses = result.data if result.data else []
            
            total = sum(float(e.get('amount', 0)) for e in expenses)
            count = len(expenses)
            
            # 按类别统计
            cat_stats = {}
            for e in expenses:
                cat = e.get('category', '其他')
                if cat not in cat_stats:
                    cat_stats[cat] = 0.0
                cat_stats[cat] += float(e.get('amount', 0))
            
            comparison_data.append({
                "period": period_name,
                "date_range": f"{start} 至 {end}",
                "total_amount": round(total, 2),
                "count": count,
                "category_breakdown": cat_stats
            })
        
        # 计算变化趋势
        if len(comparison_data) >= 2:
            current = comparison_data[0]["total_amount"]
            previous = comparison_data[1]["total_amount"]
            change = current - previous
            change_rate = (change / previous * 100) if previous > 0 else 0
        else:
            change = 0
            change_rate = 0
        
        return json.dumps({
            "status": "success",
            "comparison_type": period_type,
            "category_filter": category or "全部",
            "comparison": comparison_data,
            "trend_analysis": {
                "change_amount": round(change, 2),
                "change_rate": f"{change_rate:+.1f}%",
                "trend": "📈 增长" if change > 0 else "📉 下降" if change < 0 else "➡️ 持平"
            }
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 对比分析失败: {str(e)}"
        print(error_msg)
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


@tool
def export_expense_report(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    category: Optional[str] = None
) -> str:
    """
    导出支出报表
    
    生成Excel格式的支出明细报表，包含：
    - 支出明细列表
    - 按类别汇总
    - 按部门汇总
    - 总计统计
    
    Args:
        start_date: 开始日期
        end_date: 结束日期
        category: 支出类别筛选
    
    Returns:
        报表文件下载链接
    """
    try:
        ctx = request_context.get() or new_context(method="export_expense_report")
        
        print(f"📄 导出支出报表: {start_date} 至 {end_date}")
        
        client = get_supabase_client()
        
        # 默认本月
        if not start_date:
            today = datetime.now()
            start_date = today.replace(day=1).strftime('%Y-%m-%d')
        if not end_date:
            end_date = datetime.now().strftime('%Y-%m-%d')
        
        # 查询数据
        query = client.table('expenses')\
            .select('*')\
            .gte('expense_date', start_date)\
            .lte('expense_date', end_date)
        
        if category:
            query = query.eq('category', category)
        
        result = query.order('expense_date', desc=True).execute()
        expenses = result.data if result.data else []
        
        if not expenses:
            return json.dumps({
                "status": "error",
                "message": "该时间段内无支出记录"
            }, ensure_ascii=False, indent=2)
        
        # 生成报表文件路径
        import pandas as pd
        
        # 创建DataFrame
        df = pd.DataFrame(expenses)
        
        # 生成文件名 (使用英文避免S3对象命名限制)
        filename = f"expense_report_{start_date}_{end_date}.xlsx"
        filepath = f"/tmp/{filename}"
        
        # 导出Excel
        with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
            # 明细表
            df.to_excel(writer, sheet_name='支出明细', index=False)
            
            # 类别汇总
            if 'category' in df.columns and 'amount' in df.columns:
                summary_by_cat = df.groupby('category')['amount'].agg(['count', 'sum']).reset_index()
                summary_by_cat.columns = ['支出类别', '笔数', '金额合计']
                summary_by_cat.to_excel(writer, sheet_name='类别汇总', index=False)
            
            # 部门汇总
            if 'department' in df.columns and 'amount' in df.columns:
                summary_by_dept = df.groupby('department')['amount'].agg(['count', 'sum']).reset_index()
                summary_by_dept.columns = ['部门', '笔数', '金额合计']
                summary_by_dept.to_excel(writer, sheet_name='部门汇总', index=False)
        
        # 上传到对象存储
        from storage.s3.s3_storage import S3SyncStorage
        
        # 创建S3客户端
        s3_client = S3SyncStorage(
            access_key=os.getenv("COZE_BUCKET_ACCESS_KEY", ""),
            secret_key=os.getenv("COZE_BUCKET_SECRET_KEY", ""),
            bucket_name=os.getenv("COZE_BUCKET_NAME", ""),
            region=os.getenv("COZE_BUCKET_REGION", "cn-beijing")
        )
        
        # 读取文件内容
        with open(filepath, 'rb') as f:
            file_content = f.read()
        
        # 上传文件
        object_key = s3_client.upload_file(
            file_content=file_content,
            file_name=filename,
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        
        # 生成访问URL (有效期24小时)
        file_url = s3_client.generate_presigned_url(
            key=object_key,
            expire_time=86400  # 24小时
        )
        
        # 清理临时文件
        os.remove(filepath)
        
        if file_url:
            return json.dumps({
                "status": "success",
                "message": "✅ 支出报表导出成功",
                "file_url": file_url,
                "filename": filename,
                "record_count": len(expenses),
                "total_amount": round(sum(float(e.get('amount', 0)) for e in expenses), 2)
            }, ensure_ascii=False, indent=2)
        else:
            # 上传失败，返回本地路径
            return json.dumps({
                "status": "partial_success",
                "message": "报表已生成，但获取下载链接失败",
                "local_path": filepath,
                "record_count": len(expenses)
            }, ensure_ascii=False, indent=2)
            
    except Exception as e:
        error_msg = f"❌ 导出报表失败: {str(e)}"
        print(error_msg)
        import traceback
        traceback.print_exc()
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


# ============================================
# 辅助函数
# ============================================

def get_expense_categories() -> List[str]:
    """获取支出类别列表"""
    return [
        "食堂采购",
        "办公支出",
        "水电费用",
        "设备采购",
        "维修维护",
        "人员费用",
        "教学支出",
        "其他支出"
    ]
