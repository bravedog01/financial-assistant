# pyright: reportOptionalMemberAccess=false, reportGeneralTypeIssues=false, reportAttributeAccessIssue=false, reportOptionalSubscript=false, reportOptionalCall=false, reportOptionalIterable=false, reportOptionalContextManager=false, reportOptionalOperand=false, reportIndexIssue=false, reportCallIssue=false, reportOperatorIssue=false, reportAssignmentType=false, reportArgumentType=false, reportReturnType=false
"""
演示专用工具集
功能1：支付宝截图识别录入
功能2：收支分析报表
功能3：对账+催缴+飞书通知
"""
from langchain.tools import tool
from typing import Optional, Dict, Any, List
import json
import re
import os
import pandas as pd
from datetime import datetime, timedelta
from storage.database.supabase_client import get_supabase_client
from storage.s3.s3_storage import S3SyncStorage
from coze_coding_utils.runtime_ctx.context import new_context
from coze_coding_utils.log.write_log import request_context


# ============================================
# 工具1：支付宝截图识别 + 录入
# ============================================

@tool
def recognize_alipay_screenshot(
    image_url: str,
    academic_year: str = "2025-2026",
    semester: str = "秋"
) -> str:
    """
    识别支付宝转账截图并录入系统
    
    功能：
    1. 使用多模态模型识别截图中的关键信息
    2. 自动提取：交易单号、时间、金额、备注
    3. 尝试从备注中识别学生姓名、年级、班级
    4. 录入到 pending_reconciliation 表，支付渠道=支付宝
    5. 支持追溯查询
    
    Args:
        image_url: 支付宝截图URL
        academic_year: 学年
        semester: 学期
    
    Returns:
        识别结果和录入状态
    """
    try:
        ctx = request_context.get() or new_context(method="recognize_alipay_screenshot")
        
        print(f"🔍 识别支付宝截图: {image_url}")
        
        # 使用多模态模型识别
        try:
            from coze_coding_dev_sdk import LLMClient
            client = LLMClient(ctx=ctx)
            
            prompt = """分析这张支付宝转账截图，提取以下信息并以JSON格式输出：

{
    "amount": 5000.00,           # 转账金额（数字）
    "transfer_time": "2025-09-15 14:30:00",  # 转账时间
    "transaction_id": "2025091500000001",   # 交易单号
    "payer_name": "张三",        # 转账人姓名（如有）
    "remark": "初一1班李四学费",  # 备注信息
    "fee_type": "学费"          # 费用类型（学费/住宿费/伙食费/教材费等）
}

注意：
- 如果没有识别到某项信息，设为 null
- remark中通常包含学生姓名、年级班级信息
- 转账金额必须是数字格式"""
            
            messages = [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": image_url}}
            ]
            
            response = client.invoke(
                messages=messages,
                model="doubao-seed-1-6-vision-250815",
                temperature=0.1
            )
            
            content = response.content
            if isinstance(content, list):
                text_parts = [item.get("text", "") for item in content if isinstance(item, dict)]
                content = " ".join(text_parts)
            
            # 解析JSON
            content = re.sub(r'```json\s*', '', content)
            content = re.sub(r'```\s*', '', content)
            extracted = json.loads(content.strip())
            
        except Exception as e:
            print(f"⚠️ 识别失败，使用模拟数据: {e}")
            # 如果识别失败，返回错误提示
            return json.dumps({
                "status": "error",
                "message": f"截图识别失败: {str(e)}",
                "suggestion": "请确保截图清晰，包含支付宝转账信息"
            }, ensure_ascii=False, indent=2)
        
        # 从备注中提取学生信息
        remark = extracted.get('remark', '') or ''
        student_info = _extract_student_from_remark(remark)
        
        # 录入数据库
        client = get_supabase_client()
        
        # 生成凭证号
        voucher_no = extracted.get('transaction_id') or f"ALI{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        record = {
            'source_type': 'alipay',
            'source_type_name': '支付宝',
            'student_name': student_info.get('student_name', ''),
            'grade': student_info.get('grade', ''),
            'class_name': student_info.get('class_name', ''),
            'amount': extracted.get('amount', 0),
            'payment_time': extracted.get('transfer_time') or datetime.now().isoformat(),
            'fee_type': extracted.get('fee_type', '学费'),
            'voucher_no': voucher_no,
            'voucher_url': image_url,
            'voucher_data': json.dumps({
                'transaction_id': extracted.get('transaction_id'),
                'payer_name': extracted.get('payer_name'),
                'original_remark': remark,
                'recognized_at': datetime.now().isoformat()
            }),
            'status': 'pending',
            'academic_year': academic_year,
            'semester': semester,
            'notes': f"支付宝截图识别录入，识别置信度：{extracted.get('confidence', 'N/A')}"
        }
        
        result = client.table('pending_reconciliation').insert(record).execute()
        
        if result.data:
            record_id = result.data[0]['id']
            
            # 返回结果
            return json.dumps({
                "status": "success",
                "message": "支付宝转账已识别并录入系统",
                "record_id": record_id,
                "voucher_no": voucher_no,
                "recognized_info": {
                    "amount": extracted.get('amount'),
                    "transfer_time": extracted.get('transfer_time'),
                    "transaction_id": extracted.get('transaction_id'),
                    "payer_name": extracted.get('payer_name'),
                    "remark": remark
                },
                "student_info": student_info,
                "payment_channel": "支付宝",
                "追溯方式": f"使用交易单号 {voucher_no} 可查询此记录"
            }, ensure_ascii=False, indent=2)
        else:
            return json.dumps({
                "status": "error",
                "message": "录入数据库失败"
            }, ensure_ascii=False, indent=2)
            
    except Exception as e:
        import traceback
        traceback.print_exc()
        return json.dumps({
            "status": "error",
            "message": f"处理失败: {str(e)}"
        }, ensure_ascii=False, indent=2)


def _extract_student_from_remark(remark: str) -> Dict[str, str]:
    """从支付宝备注中提取学生信息"""
    result = {'student_name': '', 'grade': '', 'class_name': ''}
    
    if not remark:
        return result
    
    # 年级列表
    grades = ['一年级', '二年级', '三年级', '四年级', '五年级', '六年级',
              '初一', '初二', '初三', '高一', '高二', '高三']
    
    # 提取年级
    for g in grades:
        if g in remark:
            result['grade'] = g
            break
    
    # 提取班级（格式：1班、2班等）
    class_match = re.search(r'(\d+班)', remark)
    if class_match:
        result['class_name'] = class_match.group(1)
    
    # 清理并提取姓名
    clean = remark
    for keyword in grades + ['班', '学费', '住宿费', '伙食费', '教材费', '缴费', '盐外']:
        clean = clean.replace(keyword, '')
    
    name_match = re.search(r'([\u4e00-\u9fa5]{2,4})', clean)
    if name_match:
        result['student_name'] = name_match.group(1)
    
    return result


@tool
def query_alipay_records(
    student_name: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = 50
) -> str:
    """
    查询支付宝缴费记录（支持追溯）
    
    Args:
        student_name: 学生姓名（可选）
        start_date: 开始日期（可选，格式：YYYY-MM-DD）
        end_date: 结束日期（可选，格式：YYYY-MM-DD）
        limit: 返回数量限制
    
    Returns:
        支付宝缴费记录列表
    """
    try:
        ctx = request_context.get() or new_context(method="query_alipay_records")
        client = get_supabase_client()
        
        query = client.table('pending_reconciliation')\
            .select('*')\
            .eq('source_type', 'alipay')\
            .order('payment_time', desc=True)\
            .limit(limit)
        
        if student_name:
            query = query.ilike('student_name', f'%{student_name}%')
        
        result = query.execute()
        records = result.data if result.data else []
        
        # 统计
        total_amount = sum(float(r.get('amount', 0)) for r in records)
        
        return json.dumps({
            "status": "success",
            "total_count": len(records),
            "total_amount": total_amount,
            "records": [{
                "record_id": r['id'],
                "student_name": r.get('student_name', ''),
                "grade": r.get('grade', ''),
                "class_name": r.get('class_name', ''),
                "amount": r.get('amount'),
                "payment_time": r.get('payment_time'),
                "voucher_no": r.get('voucher_no'),
                "status": r.get('status'),
                "notes": r.get('notes', '')
            } for r in records[:20]]
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"查询失败: {str(e)}"
        }, ensure_ascii=False, indent=2)


# ============================================
# 工具2：收支分析报表
# ============================================

@tool
def analyze_income_expense(
    academic_year: str = "2025-2026",
    month: Optional[str] = None
) -> str:
    """
    分析银行流水，收入支出统计报表（基于数据库数据）
    
    功能：
    1. 从数据库查询银行流水和支出记录
    2. 按月统计收入支出
    3. 收入来源分析（学费、政府拨款、培训收入等）
    4. 支出去向分析（教师工资、设备采购等）
    5. 生成可视化报表数据
    
    Args:
        academic_year: 学年，默认为 2025-2026
        month: 指定月份（可选，格式：YYYY-MM，不填则分析整个学期）
    
    Returns:
        收支分析报告
    """
    try:
        ctx = request_context.get() or new_context(method="analyze_income_expense")
        
        # 连接数据库
        supabase = get_supabase_client()
        
        print(f"📊 分析收支情况: 学年={academic_year}, 月份={month or '全部'}")
        
        # 解析月份范围
        if month:
            year, mon = month.split('-')
            start_date = f"{year}-{mon}-01"
            # 计算月末
            if mon == "12":
                end_date = f"{int(year)+1}-01-01"
            else:
                end_date = f"{year}-{int(mon)+1:02d}-01"
        else:
            # 默认分析整个学期
            start_date = "2025-09-01"
            end_date = "2026-08-31"
        
        # ========== 查询支出数据 ==========
        expense_query = supabase.table("expenses").select("*").gte("expense_date", start_date)
        if month:
            expense_query = expense_query.lt("expense_date", end_date)
        expense_result = expense_query.execute()
        
        expenses = expense_result.data if expense_result.data else []
        
        # ========== 查询缴费收入数据 ==========
        # payment_roster 没有 payment_date 字段，只按学年统计
        payment_result = supabase.table("payment_roster").select("*").eq("academic_year", academic_year).execute()
        payments = payment_result.data if payment_result.data else []
        
        # ========== 查询人工缴费记录 ==========
        # manual_payments 有 payment_date 字段，可以按月份筛选
        manual_query = supabase.table("manual_payments").select("*").eq("academic_year", academic_year)
        if month:
            manual_query = manual_query.gte("payment_date", start_date).lt("payment_date", end_date)
        manual_result = manual_query.execute()
        manual_payments = manual_result.data if manual_result.data else []
        
        # ========== 计算收入总额 ==========
        # 从 payment_roster 中计算实际缴费金额
        income_by_source = {}
        total_income = 0.0
        income_count = 0
        
        # 渠道名称映射
        channel_names = {
            'jiangsu_paid': '江苏银行',
            'system_paid': '系统缴费',
            'pos_paid': 'POS机',
            'cash_paid': '现金',
            'nongshang_paid': '农商行'
        }
        
        for p in payments:
            # 计算各种渠道的缴费总额
            paid = 0.0
            # 各渠道已缴金额（需要转换为浮点数）
            for col in ['jiangsu_paid', 'system_paid', 'pos_paid', 'cash_paid', 'nongshang_paid']:
                val = p.get(col)
                if val:
                    try:
                        amount = float(str(val).replace(',', ''))
                        paid += amount
                        if amount > 0:
                            channel_name = channel_names.get(col, col)
                            income_by_source[channel_name] = income_by_source.get(channel_name, 0) + amount
                    except:
                        pass
            if paid > 0:
                total_income += paid
                income_count += 1
        
        # 从 manual_payments 中计算收入
        for mp in manual_payments:
            amount = mp.get('amount')
            if amount:
                try:
                    amt = float(str(amount).replace(',', ''))
                    total_income += amt
                    income_count += 1
                    source = mp.get('payment_method', '人工缴费')
                    income_by_source[source] = income_by_source.get(source, 0) + amt
                except:
                    pass
        
        # ========== 计算支出总额 ==========
        expense_by_category = {}
        total_expense = 0.0
        expense_count = 0
        
        for e in expenses:
            amount = e.get('amount')
            if amount:
                try:
                    amt = float(str(amount).replace(',', ''))
                    total_expense += amt
                    expense_count += 1
                    # 按支出类别统计
                    category = e.get('category', '其他')
                    expense_by_category[category] = expense_by_category.get(category, 0) + amt
                except:
                    pass
        
        # 计算净收支
        net = total_income - total_expense
        
        # 获取月份统计
        monthly_data = {}
        
        # ========== 构建报告 ==========
        report = {
            "status": "success",
            "academic_year": academic_year,
            "analysis_period": month or "2025-2026学年",
            "summary": {
                "总收入": round(total_income, 2),
                "总支出": round(total_expense, 2),
                "净收支": round(net, 2),
                "收入笔数": income_count,
                "支出笔数": expense_count
            },
            "income_analysis": {
                "总收入": round(total_income, 2),
                "收入笔数": income_count,
                "收入来源分布": {k: round(v, 2) for k, v in income_by_source.items()} if income_by_source else {"暂无数据": 0}
            },
            "expense_analysis": {
                "总支出": round(total_expense, 2),
                "支出笔数": expense_count,
                "支出去向分布": {k: round(v, 2) for k, v in expense_by_category.items()} if expense_by_category else {"暂无数据": 0}
            },
            "database_info": {
                "支出记录数": len(expenses),
                "缴费记录数": len(payments),
                "人工缴费记录数": len(manual_payments)
            }
        }
        
        # 计算占比
        if total_income > 0:
            income_percentages = {k: round(v / total_income * 100, 1) for k, v in income_by_source.items()}
            report["income_analysis"]["收入来源占比"] = income_percentages
        
        if total_expense > 0:
            expense_percentages = {k: round(v / total_expense * 100, 1) for k, v in expense_by_category.items()}
            report["expense_analysis"]["支出去向占比"] = expense_percentages
        
        # 格式化输出
        output_lines = [
            "=" * 60,
            "📊 收支分析报告",
            "=" * 60,
            f"📅 分析周期：{report['analysis_period']}",
            f"📚 学年：{academic_year}",
            "",
            "【收支概览】",
            f"  💰 收入总额：{report['summary']['总收入']:,.2f} 元",
            f"  💸 支出总额：{report['summary']['总支出']:,.2f} 元",
            f"  📈 净收支：{report['summary']['净收支']:,.2f} 元",
            f"  📝 收入笔数：{report['summary']['收入笔数']} 笔",
            f"  📝 支出笔数：{report['summary']['支出笔数']} 笔",
            "",
            "【收入来源分析】",
        ]
        
        if income_by_source:
            for source, amount in sorted(income_by_source.items(), key=lambda x: x[1], reverse=True):
                pct = amount / total_income * 100 if total_income > 0 else 0
                output_lines.append(f"  • {source}：{amount:,.2f} 元 ({pct:.1f}%)")
        else:
            output_lines.append("  暂无收入数据")
        
        output_lines.extend([
            "",
            "【支出去向分析】",
        ])
        
        if expense_by_category:
            for category, amount in sorted(expense_by_category.items(), key=lambda x: x[1], reverse=True):
                pct = amount / total_expense * 100 if total_expense > 0 else 0
                output_lines.append(f"  • {category}：{amount:,.2f} 元 ({pct:.1f}%)")
        else:
            output_lines.append("  暂无支出数据")
        
        output_lines.extend([
            "",
            "【数据库统计】",
            f"  - 支出记录：{len(expenses)} 条",
            f"  - 缴费记录：{len(payments)} 条",
            f"  - 人工缴费：{len(manual_payments)} 条",
            "=" * 60,
        ])
        
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return "\n".join(output_lines)
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return json.dumps({
            "status": "error",
            "message": f"分析失败: {str(e)}"
        }, ensure_ascii=False, indent=2)


@tool
def add_expense_record(
    expense_type: str = None,
    amount: float = None,
    expense_date: str = None,
    description: str = None,
    category: str = "日常支出",
    operator: str = "财务人员",
    academic_year: str = None
) -> str:
    """
    添加支出记录
    
    支持文字输入直接录入
    
    ⚠️ 重要提示：如果缺少必要参数，会返回错误提示让您确认，而不是编造数据！
    
    必要参数（必须提供）：
    - expense_type: 支出类型（教师工资/办公费用/设备采购/维修费用/食堂采购/其他）
    - amount: 支出金额
    - academic_year: 学年（如：2025-2026）
    
    可选参数（有默认值）：
    - expense_date: 支出日期，默认为今天
    - description: 支出说明
    - category: 支出分类，默认为"日常支出"
    - operator: 操作员，默认为"财务人员"
    
    Args:
        expense_type: 支出类型
        amount: 支出金额
        expense_date: 支出日期（YYYY-MM-DD）
        description: 支出说明
        category: 支出分类
        operator: 操作员
        academic_year: 学年
    
    Returns:
        录入结果
    """
    try:
        # ========== 必填参数检查 ==========
        missing_params = []
        
        if not expense_type or expense_type.strip() == '':
            missing_params.append("支出类型")
        
        if amount is None or amount <= 0:
            missing_params.append("支出金额（必须大于0）")
        
        if not academic_year or academic_year.strip() == '':
            missing_params.append("学年")
        
        # 如果有缺失参数，返回明确的询问提示
        if missing_params:
            return json.dumps({
                "status": "error",
                "error_type": "missing_required_params",
                "message": "❌ 缺少必要参数，无法录入支出记录",
                "missing_params": missing_params,
                "required_params": ["支出类型", "支出金额", "学年"],
                "optional_params": ["支出日期(默认今天)", "支出说明", "支出分类(默认日常支出)"],
                "user_instruction": f"请提供以下信息：{', '.join(missing_params)}",
                "example": "例如：支出类型=食堂采购, 金额=2000, 学年=2025-2026"
            }, ensure_ascii=False, indent=2)
        
        # 设置默认值
        if not expense_date or expense_date.strip() == '':
            expense_date = datetime.now().strftime("%Y-%m-%d")
        
        if not description or description.strip() == '':
            description = ""
        
        ctx = request_context.get() or new_context(method="add_expense_record")
        client = get_supabase_client()
        
        record = {
            'expense_type': expense_type,
            'amount': amount,
            'expense_date': expense_date,
            'description': description,
            'category': category,
            'operator': operator,
            'academic_year': academic_year,
            'created_at': datetime.now().isoformat()
        }
        
        result = client.table('expenses').insert(record).execute()
        
        if result.data:
            return json.dumps({
                "status": "success",
                "message": "✅ 支出记录已成功录入",
                "record_id": result.data[0]['id'],
                "expense_type": expense_type,
                "amount": f"{amount:,.2f}",
                "expense_date": expense_date,
                "academic_year": academic_year,
                "description": description
            }, ensure_ascii=False, indent=2)
        else:
            return json.dumps({
                "status": "error",
                "message": "录入失败，请重试"
            }, ensure_ascii=False, indent=2)
            
    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"录入失败: {str(e)}",
            "hint": "如果数据库表结构有问题，请联系系统管理员"
        }, ensure_ascii=False, indent=2)


@tool
def import_expense_excel(
    file_path: str,
    academic_year: str = "2025-2026"
) -> str:
    """
    导入支出数据（Excel表格上传）
    
    支持格式：
    - 日期 | 支出类型 | 金额 | 说明
    - 日期 | 支出类型 | 分类 | 金额 | 说明
    
    Args:
        file_path: Excel文件路径
        academic_year: 学年
    
    Returns:
        导入结果
    """
    try:
        ctx = request_context.get() or new_context(method="import_expense_excel")
        client = get_supabase_client()
        
        df = pd.read_excel(file_path)
        
        success_count = 0
        error_count = 0
        
        # 尝试识别列名
        date_col = next((c for c in df.columns if '日期' in c or 'date' in c.lower()), None)
        amount_col = next((c for c in df.columns if '金额' in c or 'amount' in c.lower()), None)
        type_col = next((c for c in df.columns if '类型' in c or 'type' in c.lower()), None)
        desc_col = next((c for c in df.columns if '说明' in c or '描述' in c or 'desc' in c.lower()), None)
        
        for idx, row in df.iterrows():
            try:
                expense_date = str(row.get(date_col, datetime.now().date()))
                if pd.notna(row.get(date_col)) and hasattr(row.get(date_col), 'strftime'):
                    expense_date = row.get(date_col).strftime('%Y-%m-%d')
                
                record = {
                    'expense_type': str(row.get(type_col, '其他')),
                    'amount': float(row.get(amount_col, 0)),
                    'expense_date': expense_date,
                    'description': str(row.get(desc_col, '')),
                    'academic_year': academic_year,
                    'created_at': datetime.now().isoformat()
                }
                
                client.table('expenses').insert(record).execute()
                success_count += 1
                
            except Exception as e:
                error_count += 1
        
        return json.dumps({
            "status": "success",
            "message": "支出数据导入完成",
            "total": len(df),
            "success": success_count,
            "error": error_count
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"导入失败: {str(e)}"
        }, ensure_ascii=False, indent=2)


# ============================================
# 工具3：对账 + 催缴 + 飞书通知
# ============================================

@tool
def execute_reconciliation_v2(
    bank_file_path: str,
    payment_file_path: str = None,
    academic_year: str = "2025-2026",
    semester: str = "秋"
) -> str:
    """
    执行对账（支持实际银行流水格式）
    
    实际银行流水格式列：
    - 银行名称、对方户名、对方账号、流水号、交易金额、币种、备注、交易时间、对账状态
    - 学部、年级、班级、学生姓名、学号
    - 住宿费(应缴金额)、住宿费(实付金额)
    - 伙食费(应缴金额)、伙食费(实付金额)
    - 教材费(应缴金额)、教材费(实付金额)
    - 学费(应缴金额)、学费(实付金额)
    
    Args:
        bank_file_path: 银行流水文件路径
        payment_file_path: 缴费对账表文件路径（可选）
        academic_year: 学年
        semester: 学期
    
    Returns:
        对账结果统计
    """
    try:
        ctx = request_context.get() or new_context(method="execute_reconciliation_v2")
        
        print(f"🔄 开始对账...")
        
        # 读取银行流水
        bank_df = pd.read_excel(bank_file_path, header=0)
        print(f"   银行流水列: {bank_df.columns.tolist()}")
        
        # 费用项列名（实付）
        fee_actual_cols = [
            '住宿费(实付金额)', '伙食费(实付金额)',
            '教材、教辅材料及社会实践活动费(实付金额)',
            '教材、教辅材料及社会实践活动费（初中）(实付金额)',
            '学费(实付金额)'
        ]
        
        # 筛选学生缴费记录
        student_df = bank_df[
            (bank_df['学生姓名'].notna()) & 
            (bank_df['学生姓名'] != '') & 
            (bank_df['学生姓名'] != 'nan')
        ].copy()
        
        if len(student_df) == 0:
            return json.dumps({
                "status": "error",
                "message": "银行流水中没有找到学生缴费记录"
            }, ensure_ascii=False, indent=2)
        
        print(f"   找到 {len(student_df)} 条学生缴费记录")
        
        # 计算每个学生的实付总额
        def calc_total_paid(row):
            total = 0
            for col in fee_actual_cols:
                if col in row.index:
                    val = row.get(col, 0)
                    if pd.notna(val) and val > 0:
                        total += float(val)
            return total
        
        student_df['总已缴'] = student_df.apply(calc_total_paid, axis=1)
        student_df['姓名'] = student_df['学生姓名']
        student_df['年级'] = student_df['年级']
        student_df['班级'] = student_df['班级']
        student_df['学部'] = student_df['学部']
        
        # 按学生汇总（同名学生合并）
        merged = student_df.groupby('姓名').agg({
            '总已缴': 'sum',
            '年级': 'first',
            '班级': 'first',
            '学部': 'first'
        }).reset_index()
        
        # 如果有缴费对账表，读取并合并
        if payment_file_path and os.path.exists(payment_file_path):
            payment_df = pd.read_excel(payment_file_path, header=0)
            print(f"   缴费表列: {payment_df.columns.tolist()}")
            
            # 确保年级和班级列存在
            grade_col = None
            class_col = None
            for col in payment_df.columns:
                if col == '年级':
                    grade_col = '年级'
                elif col == '班级':
                    class_col = '班级'
            
            # 识别应缴合计列
            total_col = None
            for col in ['应缴合计', '应缴金额', '合计', '应缴']:
                if col in payment_df.columns:
                    total_col = col
                    break
            
            # 识别奖学金减免列
            discount_col = None
            for col in payment_df.columns:
                if '奖学金' in col or '减免' in col:
                    discount_col = col
                    break
            
            # 识别已缴列
            paid_col = None
            for col in payment_df.columns:
                if col in ['已缴合计', '已缴金额', '已缴']:
                    paid_col = col
                    break
            
            # 识别姓名列
            name_col = '姓名'
            for col in ['学生姓名', '姓名']:
                if col in payment_df.columns:
                    name_col = col
                    break
            
            if name_col in payment_df.columns:
                payment_df = payment_df.rename(columns={name_col: '姓名'})
            
            # 确保年级和班级列存在
            if '年级' not in payment_df.columns:
                payment_df['年级'] = ''
            if '班级' not in payment_df.columns:
                payment_df['班级'] = ''
            
            # 计算应缴和奖学金
            if total_col:
                payment_df['应缴合计'] = pd.to_numeric(payment_df[total_col], errors='coerce').fillna(0)
            else:
                payment_df['应缴合计'] = 0
            
            if discount_col:
                payment_df['奖学金减免'] = pd.to_numeric(payment_df[discount_col], errors='coerce').fillna(0)
            else:
                payment_df['奖学金减免'] = 0
            
            payment_df['实际应缴'] = payment_df['应缴合计'] - payment_df['奖学金减免']
            
            if paid_col:
                payment_df['表内已缴'] = pd.to_numeric(payment_df[paid_col], errors='coerce').fillna(0)
            else:
                payment_df['表内已缴'] = 0
            
            # 合并
            merge_cols = ['姓名', '应缴合计', '奖学金减免', '实际应缴', '表内已缴', '年级', '班级']
            available_cols = [col for col in merge_cols if col in payment_df.columns]
            merged = merged.merge(
                payment_df[available_cols],
                on='姓名',
                how='outer'
            )
            merged['总已缴'] = merged['总已缴'].fillna(0) + merged['表内已缴'].fillna(0)
        else:
            # 没有缴费表，使用银行流水中的应缴数据
            student_df['应缴合计'] = 0
            student_df['奖学金减免'] = 0
            student_df['实际应缴'] = 0
            student_df['表内已缴'] = student_df['总已缴']
        
        # 填充缺失值
        merged['应缴合计'] = merged.get('应缴合计', pd.Series([0]*len(merged))).fillna(0)
        merged['奖学金减免'] = merged.get('奖学金减免', pd.Series([0]*len(merged))).fillna(0)
        merged['实际应缴'] = merged.get('实际应缴', pd.Series([0]*len(merged))).fillna(0)
        merged['总已缴'] = merged['总已缴'].fillna(0)
        merged['银行流水已缴'] = merged['总已缴']
        merged['手动录入已缴'] = 0
        
        # 计算欠费（不能为负）
        merged['欠费'] = (merged['实际应缴'] - merged['总已缴']).clip(lower=0)
        
        # 分类统计
        has_scholarship = merged['奖学金减免'] > 0
        is_paid = merged['欠费'] <= 0
        is_partial = (merged['欠费'] > 0) & (merged['总已缴'] > 0)
        is_unpaid = (merged['总已缴'] == 0) & (~has_scholarship)
        scholarship_pending = (merged['总已缴'] == 0) & has_scholarship
        is_overpaid = (merged['总已缴'] > merged['实际应缴']) & (merged['实际应缴'] > 0)
        
        merged['对账状态'] = '未知'
        merged.loc[is_paid, '对账状态'] = '已缴清'
        merged.loc[is_partial, '对账状态'] = '部分缴费'
        merged.loc[is_unpaid, '对账状态'] = '未缴费'
        merged.loc[scholarship_pending, '对账状态'] = '奖学金待确认'
        merged.loc[is_overpaid, '对账状态'] = '需核实'
        
        # 统计
        status_counts = merged['对账状态'].value_counts()
        total_should = float(merged['应缴合计'].sum())
        total_discount = float(merged['奖学金减免'].sum())
        total_actual = float(merged['实际应缴'].sum())
        total_paid = float(merged['总已缴'].sum())
        total_unpaid = float(merged['欠费'].sum())
        
        # 各分类学生列表
        paid_list = merged[merged['对账状态'] == '已缴清'][['姓名', '年级', '班级', '应缴合计', '奖学金减免', '实际应缴', '银行流水已缴', '手动录入已缴', '总已缴']].head(10)
        partial_list = merged[merged['对账状态'] == '部分缴费'][['姓名', '年级', '班级', '应缴合计', '奖学金减免', '实际应缴', '银行流水已缴', '手动录入已缴', '总已缴', '欠费']].head(10)
        unpaid_list = merged[merged['对账状态'] == '未缴费'][['姓名', '年级', '班级', '应缴合计', '奖学金减免', '实际应缴', '银行流水已缴', '手动录入已缴', '总已缴', '欠费']].head(10)
        scholarship_list = merged[merged['对账状态'] == '奖学金待确认'][['姓名', '年级', '班级', '应缴合计', '奖学金减免', '实际应缴', '银行流水已缴', '手动录入已缴', '总已缴']].head(10)
        verify_list = merged[merged['对账状态'] == '需核实'][['姓名', '年级', '班级', '应缴合计', '奖学金减免', '实际应缴', '银行流水已缴', '手动录入已缴', '总已缴']].head(10)
        
        result = {
            "status": "success",
            "message": "对账完成",
            "academic_year": academic_year,
            "semester": semester,
            "summary": {
                "学生总数": int(len(merged)),
                "应缴总额": round(total_should, 2),
                "奖学金减免总额": round(total_discount, 2),
                "实际应缴总额": round(total_actual, 2),
                "已缴总额": round(total_paid, 2),
                "欠费总额": round(total_unpaid, 2),
                "缴费率": f"{round(total_paid/total_actual*100, 1) if total_actual > 0 else 0}%"
            },
            "status_breakdown": {
                "已缴清": int(status_counts.get('已缴清', 0)),
                "部分缴费": int(status_counts.get('部分缴费', 0)),
                "未缴费": int(status_counts.get('未缴费', 0)),
                "奖学金待确认": int(status_counts.get('奖学金待确认', 0)),
                "需核实": int(status_counts.get('需核实', 0))
            },
            "已缴清学生": [{
                "姓名": str(row['姓名']),
                "年级": str(row.get('年级', '')),
                "班级": str(row.get('班级', '')),
                "应缴": round(float(row['应缴合计']), 2),
                "奖学金减免": round(float(row.get('奖学金减免', 0)), 2),
                "实际应缴": round(float(row['实际应缴']), 2),
                "银行流水已缴": round(float(row.get('银行流水已缴', 0)), 2),
                "手动录入已缴": round(float(row.get('手动录入已缴', 0)), 2),
                "总已缴": round(float(row['总已缴']), 2)
            } for _, row in paid_list.iterrows()],
            "部分缴费学生": [{
                "姓名": str(row['姓名']),
                "年级": str(row.get('年级', '')),
                "班级": str(row.get('班级', '')),
                "应缴": round(float(row['应缴合计']), 2),
                "奖学金减免": round(float(row.get('奖学金减免', 0)), 2),
                "实际应缴": round(float(row['实际应缴']), 2),
                "银行流水已缴": round(float(row.get('银行流水已缴', 0)), 2),
                "手动录入已缴": round(float(row.get('手动录入已缴', 0)), 2),
                "总已缴": round(float(row['总已缴']), 2),
                "欠费": round(float(row['欠费']), 2)
            } for _, row in partial_list.iterrows()],
            "未缴费学生": [{
                "姓名": str(row['姓名']),
                "年级": str(row.get('年级', '')),
                "班级": str(row.get('班级', '')),
                "应缴": round(float(row['应缴合计']), 2),
                "奖学金减免": round(float(row.get('奖学金减免', 0)), 2),
                "实际应缴": round(float(row['实际应缴']), 2),
                "银行流水已缴": round(float(row.get('银行流水已缴', 0)), 2),
                "手动录入已缴": round(float(row.get('手动录入已缴', 0)), 2),
                "总已缴": round(float(row['总已缴']), 2),
                "欠费": round(float(row['欠费']), 2)
            } for _, row in unpaid_list.iterrows()],
            "奖学金待确认学生": [{
                "姓名": str(row['姓名']),
                "年级": str(row.get('年级', '')),
                "班级": str(row.get('班级', '')),
                "应缴": round(float(row['应缴合计']), 2),
                "奖学金减免": round(float(row.get('奖学金减免', 0)), 2),
                "实际应缴": round(float(row['实际应缴']), 2),
                "银行流水已缴": round(float(row.get('银行流水已缴', 0)), 2),
                "手动录入已缴": round(float(row.get('手动录入已缴', 0)), 2),
                "总已缴": round(float(row['总已缴']), 2)
            } for _, row in scholarship_list.iterrows()],
            "需核实学生": [{
                "姓名": str(row['姓名']),
                "年级": str(row.get('年级', '')),
                "班级": str(row.get('班级', '')),
                "应缴": round(float(row['应缴合计']), 2),
                "奖学金减免": round(float(row.get('奖学金减免', 0)), 2),
                "实际应缴": round(float(row['实际应缴']), 2),
                "银行流水已缴": round(float(row.get('银行流水已缴', 0)), 2),
                "手动录入已缴": round(float(row.get('手动录入已缴', 0)), 2),
                "总已缴": round(float(row['总已缴']), 2),
                "多缴金额": round(float(row['总已缴'] - row['实际应缴']), 2)
            } for _, row in verify_list.iterrows()]
        }
        
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return json.dumps({
            "status": "error",
            "message": f"对账失败: {str(e)}"
        }, ensure_ascii=False, indent=2)
        
        # ========== 合并数据 ==========
        # 首先合并银行流水
        merged = payment_df.merge(bank_by_student, on='姓名', how='left')
        merged['银行流水已缴'] = merged['银行流水已缴'].fillna(0)
        
        # 再合并手动录入记录
        if len(manual_payments) > 0:
            merged = merged.merge(manual_payments, on='姓名', how='left')
            merged['手动录入已缴'] = merged['手动录入已缴'].fillna(0)
        else:
            merged['手动录入已缴'] = 0.0
        
        # 总已缴 = 银行流水 + 手动录入
        merged['总已缴'] = merged['银行流水已缴'] + merged['手动录入已缴']
        
        # 计算欠费（不能为负）
        merged['欠费'] = (merged['实际应缴'] - merged['总已缴']).clip(lower=0)
        
        # ========== 分类统计 ==========
        # 分类条件（以银行流水为唯一基准）
        has_scholarship = merged['实际应缴'] < merged['合计']  # 有奖学金减免
        is_paid = merged['欠费'] <= 0  # 已缴清
        is_partial = (merged['欠费'] > 0) & (merged['总已缴'] > 0)  # 部分缴费
        is_unpaid = (merged['总已缴'] == 0) & (~has_scholarship)  # 未缴费（无奖学金）
        scholarship_pending = (merged['总已缴'] == 0) & has_scholarship  # 奖学金待确认
        is_overpaid = (merged['总已缴'] > merged['实际应缴']) & (merged['实际应缴'] > 0)  # 疑似多缴
        
        # 创建分类
        merged['对账状态'] = '未知'
        merged.loc[is_paid, '对账状态'] = '已缴清'
        merged.loc[is_partial, '对账状态'] = '部分缴费'
        merged.loc[is_unpaid, '对账状态'] = '未缴费'
        merged.loc[scholarship_pending, '对账状态'] = '奖学金待确认'
        merged.loc[is_overpaid, '对账状态'] = '需核实'
        
        # ========== 分类统计 ==========
        status_counts = merged['对账状态'].value_counts()
        
        # 计算金额汇总
        total_should = float(merged['合计'].sum())
        # 获取奖学金减免列名
        scholarship_col_name = scholarship_col if scholarship_col else '奖学金减免'
        
        total_scholarship = float(merged.get(scholarship_col_name, pd.Series([0]*len(merged))).sum()) if scholarship_col_name else 0
        total_actual = float(merged['实际应缴'].sum())
        total_paid = float(merged['总已缴'].sum())
        total_unpaid = float(merged['欠费'].sum())
        
        # 各分类学生列表
        paid_list = merged[merged['对账状态'] == '已缴清'][['姓名', '年级', '班级', '合计', scholarship_col_name, '实际应缴', '银行流水已缴', '手动录入已缴', '总已缴']].head(10)
        partial_list = merged[merged['对账状态'] == '部分缴费'][['姓名', '年级', '班级', '合计', scholarship_col_name, '实际应缴', '银行流水已缴', '手动录入已缴', '总已缴', '欠费']].head(10)
        unpaid_list = merged[merged['对账状态'] == '未缴费'][['姓名', '年级', '班级', '合计', scholarship_col_name, '实际应缴', '银行流水已缴', '手动录入已缴', '总已缴', '欠费']].head(10)
        scholarship_list = merged[merged['对账状态'] == '奖学金待确认'][['姓名', '年级', '班级', '合计', scholarship_col_name, '实际应缴', '银行流水已缴', '手动录入已缴', '总已缴']].head(10)
        verify_list = merged[merged['对账状态'] == '需核实'][['姓名', '年级', '班级', '合计', scholarship_col_name, '实际应缴', '银行流水已缴', '手动录入已缴', '总已缴']].head(10)
        
        result = {
            "status": "success",
            "message": "对账完成",
            "academic_year": academic_year,
            "semester": semester,
            "summary": {
                "学生总数": int(len(merged)),
                "应缴总额": round(total_should, 2),
                "奖学金减免总额": round(total_scholarship, 2),
                "实际应缴总额": round(total_actual, 2),
                "已缴总额": round(total_paid, 2),
                "欠费总额": round(total_unpaid, 2),
                "缴费率": f"{round(total_paid/total_actual*100, 1) if total_actual > 0 else 0}%"
            },
            "status_breakdown": {
                "已缴清": int(status_counts.get('已缴清', 0)),
                "部分缴费": int(status_counts.get('部分缴费', 0)),
                "未缴费": int(status_counts.get('未缴费', 0)),
                "奖学金待确认": int(status_counts.get('奖学金待确认', 0)),
                "需核实": int(status_counts.get('需核实', 0))
            },
            "已缴清学生": [{
                "姓名": str(row['姓名']),
                "年级": str(row['年级']),
                "班级": str(row['班级']),
                "应缴": round(float(row['合计']), 2),
                "奖学金减免": round(float(row.get(scholarship_col_name, 0)), 2),
                "实际应缴": round(float(row['实际应缴']), 2),
                "银行流水已缴": round(float(row.get('银行流水已缴', 0)), 2),
                "手动录入已缴": round(float(row.get('手动录入已缴', 0)), 2),
                "总已缴": round(float(row['总已缴']), 2)
            } for _, row in paid_list.iterrows()],
            "部分缴费学生": [{
                "姓名": str(row['姓名']),
                "年级": str(row['年级']),
                "班级": str(row['班级']),
                "应缴": round(float(row['合计']), 2),
                "奖学金减免": round(float(row.get(scholarship_col_name, 0)), 2),
                "实际应缴": round(float(row['实际应缴']), 2),
                "银行流水已缴": round(float(row.get('银行流水已缴', 0)), 2),
                "手动录入已缴": round(float(row.get('手动录入已缴', 0)), 2),
                "总已缴": round(float(row['总已缴']), 2),
                "欠费": round(float(row['欠费']), 2)
            } for _, row in partial_list.iterrows()],
            "未缴费学生": [{
                "姓名": str(row['姓名']),
                "年级": str(row['年级']),
                "班级": str(row['班级']),
                "应缴": round(float(row['合计']), 2),
                "奖学金减免": round(float(row.get(scholarship_col_name, 0)), 2),
                "实际应缴": round(float(row['实际应缴']), 2),
                "银行流水已缴": round(float(row.get('银行流水已缴', 0)), 2),
                "手动录入已缴": round(float(row.get('手动录入已缴', 0)), 2),
                "总已缴": round(float(row['总已缴']), 2),
                "欠费": round(float(row['欠费']), 2)
            } for _, row in unpaid_list.iterrows()],
            "奖学金待确认学生": [{
                "姓名": str(row['姓名']),
                "年级": str(row['年级']),
                "班级": str(row['班级']),
                "应缴": round(float(row['合计']), 2),
                "奖学金减免": round(float(row.get(scholarship_col_name, 0)), 2),
                "实际应缴": round(float(row['实际应缴']), 2),
                "银行流水已缴": round(float(row.get('银行流水已缴', 0)), 2),
                "手动录入已缴": round(float(row.get('手动录入已缴', 0)), 2),
                "总已缴": round(float(row['总已缴']), 2)
            } for _, row in scholarship_list.iterrows()],
            "需核实学生": [{
                "姓名": str(row['姓名']),
                "年级": str(row['年级']),
                "班级": str(row['班级']),
                "应缴": round(float(row['合计']), 2),
                "奖学金减免": round(float(row.get(scholarship_col_name, 0)), 2),
                "实际应缴": round(float(row['实际应缴']), 2),
                "银行流水已缴": round(float(row.get('银行流水已缴', 0)), 2),
                "手动录入已缴": round(float(row.get('手动录入已缴', 0)), 2),
                "总已缴": round(float(row['总已缴']), 2),
                "多缴金额": round(float(row['总已缴'] - row['实际应缴']), 2)
            } for _, row in verify_list.iterrows()]
        }
        
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return json.dumps({
            "status": "error",
            "message": f"对账失败: {str(e)}"
        }, ensure_ascii=False, indent=2)


@tool
def export_reminder_notices(
    payment_file_path: str,
    mode: str = "unpaid_only",
    academic_year: str = "2025-2026",
    bank_file_path: str = None
) -> str:
    """
    导出催缴通知单
    
    支持奖学金减免计算，欠费金额不能为负（避免超缴显示）。
    
    Args:
        payment_file_path: 缴费对账表文件路径
        mode: 模式（unpaid_only=仅未缴费, all=全部）
        academic_year: 学年
        bank_file_path: 银行流水文件路径（可选，用于包含银行缴费）
    
    Returns:
        催缴通知单文件下载链接
    """
    try:
        ctx = request_context.get() or new_context(method="export_reminder_notices")
        
        # 读取缴费对账表（第一行是表头）
        payment_df = pd.read_excel(payment_file_path, header=0)
        print(f"   列名: {payment_df.columns.tolist()}")
        print(f"   数据行数: {len(payment_df)}")
        
        # 确保所有必要的列都存在
        required_cols = ['应缴合计', '年级', '班级']
        name_candidates = ['学生姓名', '姓名']
        name_col = None
        for col in name_candidates:
            if col in payment_df.columns:
                name_col = col
                break
        
        if name_col is None:
            return json.dumps({
                "status": "error",
                "message": f"未找到姓名列，请确认文件包含 '学生姓名' 或 '姓名' 列"
            }, ensure_ascii=False, indent=2)
        
        # 确保年级和班级列存在
        if '年级' not in payment_df.columns:
            payment_df['年级'] = ''
        if '班级' not in payment_df.columns:
            payment_df['班级'] = ''
        
        # 识别奖学金减免列
        scholarship_col = None
        for col in ['奖学金减免', '减免金额', '奖学金']:
            if col in payment_df.columns:
                scholarship_col = col
                break
        
        # 识别应缴合计列
        total_col = None
        for col in ['应缴合计', '合计', '应缴金额', '应缴']:
            if col in payment_df.columns:
                total_col = col
                break
        
        # 计算实际应缴
        if total_col:
            payment_df['应缴合计'] = pd.to_numeric(payment_df[total_col], errors='coerce').fillna(0)
        else:
            payment_df['应缴合计'] = 0
        
        if scholarship_col:
            payment_df['奖学金减免'] = pd.to_numeric(payment_df[scholarship_col], errors='coerce').fillna(0)
        else:
            payment_df['奖学金减免'] = 0
        
        payment_df['实际应缴'] = payment_df['应缴合计'] - payment_df['奖学金减免']
        
        # 计算各项已缴 - 显式处理每一列
        def safe_numeric(val):
            if pd.isna(val):
                return 0
            try:
                return float(val)
            except (ValueError, TypeError):
                return 0
        
        payment_df['系统缴费'] = payment_df['系统'].apply(safe_numeric) if '系统' in payment_df.columns else 0
        payment_df['江苏银行'] = payment_df['江苏银行'].apply(safe_numeric) if '江苏银行' in payment_df.columns else 0
        payment_df['农商行'] = payment_df['农商行'].apply(safe_numeric) if '农商行' in payment_df.columns else 0
        payment_df['刷卡'] = payment_df['刷卡'].apply(safe_numeric) if '刷卡' in payment_df.columns else 0
        payment_df['现金'] = payment_df['现金'].apply(safe_numeric) if '现金' in payment_df.columns else 0
        
        payment_df['总已缴'] = (
            payment_df['系统缴费'] + 
            payment_df['江苏银行'] + 
            payment_df['农商行'] + 
            payment_df['刷卡'] + 
            payment_df['现金']
        )
        
        # 重命名姓名列
        if name_col != '姓名':
            payment_df = payment_df.rename(columns={name_col: '姓名'})
        
        # 确保姓名、年级、班级是字符串类型
        payment_df['姓名'] = payment_df['姓名'].astype(str)
        payment_df['年级'] = payment_df['年级'].astype(str)
        payment_df['班级'] = payment_df['班级'].astype(str)
        
        # 如果有银行流水文件，从银行流水补充缴费信息
        if bank_file_path:
            bank_df = pd.read_excel(bank_file_path)
            # 从备注中提取学生姓名
            remark_col = None
            for col in ['备注', 'remark', '摘要']:
                if col in bank_df.columns:
                    remark_col = col
                    break
            
            # 识别金额列
            amount_col = None
            for col in ['交易金额', '收入金额', '金额']:
                if col in bank_df.columns:
                    amount_col = col
                    break
            
            if not amount_col:
                amount_col = '交易金额'  # 默认使用交易金额
            
            if remark_col:
                bank_df['识别姓名'] = bank_df[remark_col].apply(
                    lambda x: _extract_student_from_remark(str(x)).get('student_name', '') if pd.notna(x) else ''
                )
            elif '学生姓名' in bank_df.columns:
                bank_df['识别姓名'] = bank_df['学生姓名']
            else:
                bank_df['识别姓名'] = ''
            
            # 按姓名汇总银行缴费
            bank_by_student = bank_df[bank_df['识别姓名'] != ''].groupby('识别姓名')[amount_col].sum().reset_index()
            bank_by_student.columns = ['姓名', '银行流水缴费']
            
            # 合并
            payment_df = payment_df.merge(bank_by_student, on='姓名', how='left')
            payment_df['银行流水缴费'] = payment_df['银行流水缴费'].fillna(0)
            payment_df['总已缴'] = payment_df['总已缴'] + payment_df['银行流水缴费']
        
        # 计算欠费（不能为负，避免超缴）
        payment_df['欠费'] = (payment_df['实际应缴'] - payment_df['总已缴']).clip(lower=0)
        
        # 筛选
        if mode == "unpaid_only":
            target_df = payment_df[payment_df['欠费'] > 0].copy()
        else:
            target_df = payment_df.copy()
        
        # 生成催缴通知内容（避免显示超缴）
        def generate_notice(row):
            name = str(row['姓名']) if pd.notna(row['姓名']) else ''
            grade = str(row['年级']) if pd.notna(row['年级']) else ''
            class_name = str(row['班级']) if pd.notna(row['班级']) else ''
            应缴合计 = float(row['应缴合计']) if pd.notna(row['应缴合计']) else 0
            奖学金减免 = float(row['奖学金减免']) if pd.notna(row['奖学金减免']) else 0
            实际应缴 = float(row['实际应缴']) if pd.notna(row['实际应缴']) else 0
            总已缴 = float(row['总已缴']) if pd.notna(row['总已缴']) else 0
            欠费 = float(row['欠费']) if pd.notna(row['欠费']) else 0
            
            notice_parts = [f"【催缴通知】{grade}{class_name}{name}家长："]
            notice_parts.append(f"您好！根据学校财务记录，您的孩子应缴费用为{应缴合计:.0f}元。")
            if 奖学金减免 > 0:
                notice_parts.append(f"已申请奖学金减免{奖学金减免:.0f}元，")
                notice_parts.append(f"实际应缴{实际应缴:.0f}元。")
            notice_parts.append(f"已缴{总已缴:.0f}元，")
            if 欠费 > 0:
                notice_parts.append(f"尚欠{欠费:.0f}元。")
                notice_parts.append(f"请尽快通过支付宝/银行转账方式进行缴费，备注请填写学生姓名和班级。")
            else:
                notice_parts.append(f"缴费已完成，感谢您的配合！")
            notice_parts.append(f"如有疑问请联系学校财务处。")
            return ''.join(notice_parts)
        
        target_df['催缴通知'] = target_df.apply(generate_notice, axis=1)
        
        # 保存到Excel
        import tempfile
        temp_file = tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False, prefix='reminder_notices_')
        temp_path = temp_file.name
        
        output_df = target_df[['姓名', '年级', '班级', '应缴合计', '奖学金减免', '实际应缴', '总已缴', '欠费', '催缴通知']]
        output_df.to_excel(temp_path, index=False)
        
        # 读取文件内容
        with open(temp_path, 'rb') as f:
            file_content = f.read()
        
        # 尝试上传到对象存储
        file_url = None
        try:
            # 从环境变量或配置获取 S3 配置
            from storage.s3.s3_storage import S3SyncStorage
            
            storage = S3SyncStorage(
                access_key=os.getenv('COZE_BUCKET_ACCESS_KEY', ''),
                secret_key=os.getenv('COZE_BUCKET_SECRET_KEY', ''),
                bucket_name=os.getenv('COZE_BUCKET_NAME', '')
            )
            
            filename = f"reminder_notices_{datetime.now().strftime('%Y%m%d')}.xlsx"
            object_key = storage.upload_file(
                file_content=file_content,
                file_name=filename,
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
            # 生成下载链接（使用关键字参数）
            file_url = storage.generate_presigned_url(key=object_key, expire_time=86400)
            
        except Exception as s3_error:
            print(f"⚠️ S3上传失败，使用本地文件: {s3_error}")
            # 上传失败，使用本地文件路径
            import shutil
            local_path = f"/tmp/reminder_notices_{datetime.now().strftime('%Y%m%d')}.xlsx"
            shutil.copy(temp_path, local_path)
            file_url = local_path
        
        # 清理临时文件
        os.remove(temp_path)
        
        return json.dumps({
            "status": "success",
            "message": "催缴通知单已导出",
            "file_url": file_url,
            "total_records": int(len(target_df)),
            "total_unpaid_amount": round(float(target_df['欠费'].sum()), 2)
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return json.dumps({
            "status": "error",
            "message": f"导出失败: {str(e)}"
        }, ensure_ascii=False, indent=2)


@tool
def send_feishu_reminder(
    student_name: str,
    grade: str,
    class_name: str,
    unpaid_amount: float,
    fee_details: str = ""
) -> str:
    """
    发送飞书催缴通知
    
    Args:
        student_name: 学生姓名
        grade: 年级
        class_name: 班级
        unpaid_amount: 欠费金额
        fee_details: 费用明细
    
    Returns:
        发送结果
    """
    try:
        ctx = request_context.get() or new_context(method="send_feishu_reminder")
        
        # 构建催缴消息
        message = f"""【催缴通知】{grade}{class_name}{student_name}家长：

您好！根据学校财务记录，您的孩子应缴费情况如下：

💰 费用明细：
{fee_details or f'欠费金额：{unpaid_amount:.2f}元'}

📌 请及时通过以下方式缴费：
1. 支付宝转账（备注：学生姓名+班级）
2. 银行转账（备注：学生姓名+班级）

📞 如有疑问请联系学校财务处。

—— 盐城外国语学校财务处"""

        # 调用飞书通知
        try:
            from tools.feishu_tools import send_feishu_text_message
            result = send_feishu_text_message(message)
            status = "success"
        except Exception as e:
            # 如果飞书发送失败，返回消息内容供手动发送
            status = "pending"
            result = {
                "message": message,
                "note": f"飞书发送失败，请手动发送: {str(e)}"
            }
        
        return json.dumps({
            "status": status,
            "message": "催缴通知已发送" if status == "success" else "请手动发送",
            "content": message if status == "pending" else None,
            "student": {
                "name": student_name,
                "grade": grade,
                "class": class_name,
                "unpaid_amount": unpaid_amount
            }
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"发送失败: {str(e)}"
        }, ensure_ascii=False, indent=2)


@tool
def batch_send_feishu_reminders(
    payment_file_path: str,
    limit: int = 10
) -> str:
    """
    批量发送飞书催缴通知
    
    Args:
        payment_file_path: 缴费对账表文件路径
        limit: 发送数量限制（避免一次发送太多）
    
    Returns:
        批量发送结果
    """
    try:
        ctx = request_context.get() or new_context(method="batch_send_feishu_reminders")
        
        # 读取缴费对账表
        payment_df = pd.read_excel(payment_file_path)
        
        # 计算欠费
        payment_df['应缴合计'] = payment_df['合计']
        payment_df['系统缴费'] = payment_df.get('系统', 0).fillna(0)
        payment_df['银行缴费'] = payment_df.get('江苏银行', 0).fillna(0) + payment_df.get('农商行', 0).fillna(0)
        payment_df['总已缴'] = payment_df['系统缴费'] + payment_df['银行缴费']
        payment_df['欠费'] = payment_df['应缴合计'] - payment_df['总已缴']
        
        # 筛选欠费学生
        unpaid = payment_df[payment_df['欠费'] > 0].head(limit)
        
        success_count = 0
        failed_count = 0
        results = []
        
        for _, row in unpaid.iterrows():
            try:
                fee_details = f"""应缴：{row['应缴合计']:.0f}元
已缴：{row['总已缴']:.0f}元
欠费：{row['欠费']:.0f}元"""
                
                result = send_feishu_reminder(
                    student_name=row['姓名'],
                    grade=row['年级'],
                    class_name=row['班级'],
                    unpaid_amount=row['欠费'],
                    fee_details=fee_details
                )
                
                result_obj = json.loads(result)
                if result_obj.get('status') == 'success':
                    success_count += 1
                else:
                    failed_count += 1
                    
                results.append({
                    "student": row['姓名'],
                    "status": result_obj.get('status'),
                    "message": result_obj.get('message', '')
                })
                
            except Exception as e:
                failed_count += 1
                results.append({
                    "student": row['姓名'],
                    "status": "error",
                    "message": str(e)
                })
        
        return json.dumps({
            "status": "success",
            "message": f"批量发送完成",
            "total": len(unpaid),
            "success": success_count,
            "failed": failed_count,
            "results": results
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"批量发送失败: {str(e)}"
        }, ensure_ascii=False, indent=2)


# ============================================
# 工具4：智能录入缴费记录（从备注提取姓名匹配）
# ============================================

@tool
def search_and_record_payment(
    student_name: str,
    amount: float,
    payment_time: str,
    payment_method: str = "alipay",
    payer_name: str = None,
    fee_type: str = "tuition",
    academic_year: str = "2025-2026",
    semester: str = "秋",
    student_no: str = None,
    grade: str = None,
    class_name: str = None
) -> str:
    """
    智能录入缴费记录
    
    流程：
    1. 如果提供了完整信息（学号或年级+班级），直接录入
    2. 如果只有姓名，搜索 students 表：
       - 找到1个学生：直接录入
       - 找到多个学生：返回选择列表供用户确认
       - 没找到学生：判断是否为欠费学生，是则录入待确认
    3. 将记录写入 pending_reconciliation 表（待对账）
    
    Args:
        student_name: 学生姓名（必填）
        amount: 缴费金额（必填）
        payment_time: 缴费时间，如 "2024-05-18 20:30:25"（必填）
        payment_method: 缴费方式（alipay/wechat/bank_transfer/cash）
        payer_name: 付款人姓名
        fee_type: 费用类型（tuition/accommodation/meal/materials）
        academic_year: 学年
        semester: 学期
        student_no: 学号（可选，完整信息时使用）
        grade: 年级（可选，完整信息时使用）
        class_name: 班级（可选，完整信息时使用）
    
    Returns:
        录入结果（成功/选择列表/需确认信息）
    """
    try:
        ctx = request_context.get() or new_context(method="search_and_record_payment")
        
        print(f"🔍 智能录入缴费记录...")
        print(f"  学生姓名: {student_name}")
        print(f"  缴费金额: {amount}")
        print(f"  缴费时间: {payment_time}")
        
        client = get_supabase_client()
        
        # 情况1：有完整信息（学号或年级+班级），直接录入
        if student_no or (grade and class_name):
            record = {
                'source_type': 'manual_entry',
                'source_type_name': f'人工录入-{payment_method}',
                'student_name': student_name,
                'amount': float(amount),
                'payment_time': payment_time,
                'fee_type': fee_type,
                'academic_year': academic_year,
                'semester': semester,
                'status': 'pending',
                'notes': f'人工录入，付款人: {payer_name or "未知"}'
            }
            if student_no:
                record['student_no'] = student_no
            if grade:
                record['grade'] = grade
            if class_name:
                record['class_name'] = class_name
            
            # 插入记录
            try:
                response = client.table('pending_reconciliation').insert(record).execute()
                return json.dumps({
                    "status": "success",
                    "message": f"缴费记录已录入",
                    "data": {
                        "学生姓名": student_name,
                        "学号": student_no,
                        "年级": grade,
                        "班级": class_name,
                        "缴费金额": amount,
                        "缴费时间": payment_time,
                        "缴费方式": payment_method,
                        "付款人": payer_name
                    }
                }, ensure_ascii=False, indent=2)
            except Exception as e:
                return json.dumps({
                    "status": "error",
                    "message": f"录入失败: {str(e)}"
                }, ensure_ascii=False, indent=2)
        
        # 情况2：只有姓名，搜索 students 表
        print(f"  仅提供姓名，搜索数据库...")
        
        # 模糊搜索学生
        try:
            # 使用精确匹配
            response = client.table('students').select('id, name, student_no, class_name, grade').eq('name', student_name).execute()
            students = response.data
            
            # 如果没找到，尝试模糊匹配
            if not students:
                response = client.table('students').select('id, name, student_no, class_name, grade').ilike('name', f'%{student_name}%').execute()
                students = response.data
            
            print(f"  找到 {len(students)} 个匹配学生")
            
            # 找到1个学生：直接录入
            if len(students) == 1:
                student = students[0]
                record = {
                    'source_type': 'manual_entry',
                    'source_type_name': f'人工录入-{payment_method}',
                    'student_name': student['name'],
                    'student_no': student.get('student_no'),
                    'grade': student.get('grade'),
                    'class_name': student.get('class_name'),
                    'amount': float(amount),
                    'payment_time': payment_time,
                    'fee_type': fee_type,
                    'academic_year': academic_year,
                    'semester': semester,
                    'status': 'pending',
                    'notes': f'人工录入，付款人: {payer_name or "未知"}'
                }
                
                try:
                    response = client.table('pending_reconciliation').insert(record).execute()
                    return json.dumps({
                        "status": "success",
                        "message": f"缴费记录已录入",
                        "data": {
                            "学生姓名": student['name'],
                            "学号": student.get('student_no'),
                            "年级": student.get('grade'),
                            "班级": student.get('class_name'),
                            "缴费金额": amount,
                            "缴费时间": payment_time,
                            "缴费方式": payment_method,
                            "付款人": payer_name
                        }
                    }, ensure_ascii=False, indent=2)
                except Exception as e:
                    return json.dumps({
                        "status": "error",
                        "message": f"录入失败: {str(e)}"
                    }, ensure_ascii=False, indent=2)
            
            # 找到多个学生：返回选择列表
            elif len(students) > 1:
                student_options = [{
                    "序号": i + 1,
                    "学生姓名": s['name'],
                    "学号": s.get('student_no'),
                    "年级": s.get('grade'),
                    "班级": s.get('class_name')
                } for i, s in enumerate(students)]
                
                return json.dumps({
                    "status": "need_selection",
                    "message": f"找到 {len(students)} 个同名学生，请选择：",
                    "students": student_options,
                    "payment_info": {
                        "学生姓名": student_name,
                        "缴费金额": amount,
                        "缴费时间": payment_time,
                        "缴费方式": payment_method,
                        "付款人": payer_name,
                        "费用类型": fee_type
                    }
                }, ensure_ascii=False, indent=2)
            
            # 没找到学生：检查是否为欠费学生
            else:
                print(f"  数据库中未找到该学生，检查是否为欠费学生...")
                
                # 检查 fee_arrears 表是否有该学生的欠费记录
                try:
                    arrears_response = client.table('fee_arrears').select('*').eq('student_name', student_name).eq('status', 'active').execute()
                    has_arrears = len(arrears_response.data) > 0
                except:
                    has_arrears = False
                
                # 检查 payment_roster 表是否有该学生
                try:
                    roster_response = client.table('payment_roster').select('*').eq('student_name', student_name).eq('academic_year', academic_year).execute()
                    in_roster = len(roster_response.data) > 0
                    if roster_response.data:
                        roster = roster_response.data[0]
                        roster_grade = roster.get('grade')
                        roster_class = roster.get('class_name')
                    else:
                        roster_grade = None
                        roster_class = None
                except:
                    in_roster = False
                    roster_grade = None
                    roster_class = None
                
                # 如果是欠费学生或在校学生（有信息），直接录入
                if has_arrears or in_roster:
                    record = {
                        'source_type': 'manual_entry',
                        'source_type_name': f'人工录入-{payment_method}',
                        'student_name': student_name,
                        'grade': roster_grade,
                        'class_name': roster_class,
                        'amount': float(amount),
                        'payment_time': payment_time,
                        'fee_type': fee_type,
                        'academic_year': academic_year,
                        'semester': semester,
                        'status': 'pending',
                        'notes': f'人工录入（数据库未匹配），付款人: {payer_name or "未知"}'
                    }
                    
                    try:
                        response = client.table('pending_reconciliation').insert(record).execute()
                        return json.dumps({
                            "status": "success",
                            "message": f"缴费记录已录入（数据库未完全匹配，人工确认）",
                            "data": {
                                "学生姓名": student_name,
                                "年级": roster_grade,
                                "班级": roster_class,
                                "缴费金额": amount,
                                "缴费时间": payment_time,
                                "缴费方式": payment_method,
                                "付款人": payer_name,
                                "备注": "请人工核实学生信息"
                            }
                        }, ensure_ascii=False, indent=2)
                    except Exception as e:
                        return json.dumps({
                            "status": "error",
                            "message": f"录入失败: {str(e)}"
                        }, ensure_ascii=False, indent=2)
                
                # 既不是欠费学生也不是在校学生，返回需要更多信息
                else:
                    return json.dumps({
                        "status": "need_more_info",
                        "message": f"未在数据库中找到学生「{student_name}」，请提供更多信息",
                        "required_info": {
                            "学号": student_no,
                            "年级": grade,
                            "班级": class_name
                        },
                        "payment_info": {
                            "学生姓名": student_name,
                            "缴费金额": amount,
                            "缴费时间": payment_time,
                            "缴费方式": payment_method,
                            "付款人": payer_name
                        }
                    }, ensure_ascii=False, indent=2)
                        
        except Exception as e:
            return json.dumps({
                "status": "error",
                "message": f"搜索学生失败: {str(e)}"
            }, ensure_ascii=False, indent=2)
    
    except Exception as e:
        import traceback
        traceback.print_exc()
        return json.dumps({
            "status": "error",
            "message": f"智能录入失败: {str(e)}"
        }, ensure_ascii=False, indent=2)


@tool
def confirm_student_and_record(
    student_index: int,
    student_name: str,
    amount: float,
    payment_time: str,
    payment_method: str = "alipay",
    payer_name: str = None,
    fee_type: str = "tuition",
    academic_year: str = "2025-2026",
    semester: str = "秋"
) -> str:
    """
    确认学生身份并录入缴费记录（用于多同名学生选择后）
    
    Args:
        student_index: 学生序号（从搜索结果中选择）
        student_name: 学生姓名
        amount: 缴费金额
        payment_time: 缴费时间
        payment_method: 缴费方式
        payer_name: 付款人姓名
        fee_type: 费用类型
        academic_year: 学年
        semester: 学期
    
    Returns:
        录入结果
    """
    try:
        ctx = request_context.get() or new_context(method="confirm_student_and_record")
        
        client = get_supabase_client()
        
        # 搜索该学生
        try:
            response = client.table('students').select('id, name, student_no, class_name, grade').eq('name', student_name).execute()
            students = response.data
            
            if not students:
                response = client.table('students').select('id, name, student_no, class_name, grade').ilike('name', f'%{student_name}%').execute()
                students = response.data
        except Exception as e:
            return json.dumps({
                "status": "error",
                "message": f"搜索学生失败: {str(e)}"
            }, ensure_ascii=False, indent=2)
        
        # 检查序号是否有效
        if student_index < 1 or student_index > len(students):
            return json.dumps({
                "status": "error",
                "message": f"无效的序号 {student_index}，可选范围: 1-{len(students)}"
            }, ensure_ascii=False, indent=2)
        
        # 获取选中的学生
        student = students[student_index - 1]
        
        # 插入缴费记录
        record = {
            'source_type': 'manual_entry',
            'source_type_name': f'人工录入-{payment_method}',
            'student_name': student['name'],
            'student_no': student.get('student_no'),
            'grade': student.get('grade'),
            'class_name': student.get('class_name'),
            'amount': float(amount),
            'payment_time': payment_time,
            'fee_type': fee_type,
            'academic_year': academic_year,
            'semester': semester,
            'status': 'pending',
            'notes': f'人工录入，付款人: {payer_name or "未知"}'
        }
        
        try:
            response = client.table('pending_reconciliation').insert(record).execute()
            return json.dumps({
                "status": "success",
                "message": f"缴费记录已录入",
                "data": {
                    "学生姓名": student['name'],
                    "学号": student.get('student_no'),
                    "年级": student.get('grade'),
                    "班级": student.get('class_name'),
                    "缴费金额": amount,
                    "缴费时间": payment_time,
                    "缴费方式": payment_method,
                    "付款人": payer_name
                }
            }, ensure_ascii=False, indent=2)
        except Exception as e:
            return json.dumps({
                "status": "error",
                "message": f"录入失败: {str(e)}"
            }, ensure_ascii=False, indent=2)
            
    except Exception as e:
        import traceback
        traceback.print_exc()
        return json.dumps({
            "status": "error",
            "message": f"确认录入失败: {str(e)}"
        }, ensure_ascii=False, indent=2)


# ============================================
# 工具5：文件上传识别统一入口
# ============================================

@tool
def upload_and_recognize_file(
    file_type: str,
    file_path: str = None,
    file_url: str = None,
    academic_year: str = "2025-2026",
    semester: str = "秋"
) -> str:
    """
    统一文件上传识别入口
    
    支持三种文件类型的自动识别和入库：
    
    1. **支付宝截图** (file_type="alipay_screenshot")
       - 支持支付宝转账截图
       - 自动识别：交易单号、时间、金额、备注
       - 自动提取：学生姓名、年级、班级
       - 入库到 pending_reconciliation 表
    
    2. **银行流水文件** (file_type="bank_statement")
       - 支持银行流水 Excel/CSV 文件
       - 自动识别收支类型、金额、日期
       - 自动提取学生姓名（从备注）
       - 入库到 bank_statements 表
    
    3. **学生应收费表格** (file_type="student_payment_roster")
       - 支持学生缴费对账表 Excel
       - 自动识别：姓名、年级、班级、应缴金额、奖学金减免
       - 自动计算：实际应缴金额
       - 入库到 payment_roster 表
    
    Args:
        file_type: 文件类型
            - "alipay_screenshot": 支付宝截图
            - "bank_statement": 银行流水文件
            - "student_payment_roster": 学生应收费表格
        file_path: 本地文件路径（可选）
        file_url: 文件URL（可选，用于远程文件）
        academic_year: 学年
        semester: 学期
    
    Returns:
        上传识别结果（JSON格式）
    """
    try:
        ctx = request_context.get() or new_context(method="upload_and_recognize_file")
        
        print(f"📁 处理文件上传: {file_type}")
        
        # 处理文件路径
        if file_path and not os.path.isabs(file_path):
            workspace_path = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
            file_path = os.path.join(workspace_path, file_path)
        
        # 根据文件类型调用对应处理函数
        if file_type == "alipay_screenshot":
            if not file_url:
                return json.dumps({
                    "status": "error",
                    "message": "支付宝截图需要提供 file_url 参数"
                }, ensure_ascii=False, indent=2)
            return recognize_alipay_screenshot(image_url=file_url, academic_year=academic_year, semester=semester)
        
        elif file_type == "bank_statement":
            if not file_path:
                return json.dumps({
                    "status": "error",
                    "message": "银行流水需要提供 file_path 参数"
                }, ensure_ascii=False, indent=2)
            return _import_bank_statement_to_db(file_path=file_path, academic_year=academic_year, semester=semester)
        
        elif file_type == "student_payment_roster":
            if not file_path:
                return json.dumps({
                    "status": "error",
                    "message": "学生应收费表格需要提供 file_path 参数"
                }, ensure_ascii=False, indent=2)
            return _import_student_payment_roster(file_path=file_path, academic_year=academic_year, semester=semester)
        
        else:
            return json.dumps({
                "status": "error",
                "message": f"不支持的文件类型: {file_type}",
                "supported_types": [
                    "alipay_screenshot: 支付宝截图",
                    "bank_statement: 银行流水文件",
                    "student_payment_roster: 学生应收费表格"
                ]
            }, ensure_ascii=False, indent=2)
    
    except Exception as e:
        import traceback
        traceback.print_exc()
        return json.dumps({
            "status": "error",
            "message": f"文件处理失败: {str(e)}"
        }, ensure_ascii=False, indent=2)


def _download_url_to_temp_file(url: str) -> str:
    """下载URL到临时文件并返回本地路径"""
    import tempfile
    import urllib.request
    
    # 创建临时文件
    suffix = '.xlsx' if '.xlsx' in url.lower() else '.csv'
    temp_file = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    temp_path = temp_file.name
    temp_file.close()
    
    try:
        # 下载文件
        urllib.request.urlretrieve(url, temp_path)
        print(f"   已下载文件到: {temp_path}")
        return temp_path
    except Exception as e:
        os.remove(temp_path)
        raise Exception(f"下载文件失败: {str(e)}")


def _import_bank_statement_to_db(
    file_path: str,
    academic_year: str = "2025-2026",
    semester: str = "秋"
) -> str:
    """
    银行流水文件导入数据库（实际格式版）
    
    实际列名格式：
    - 银行名称、对方户名、对方账号、流水号、交易金额、币种
    - 备注、交易时间、对账状态
    - 学部、年级、班级、学生姓名、学号
    - 住宿费(应缴金额)、住宿费(实付金额)
    - 伙食费(应缴金额)、伙食费(实付金额)
    - 教材、教辅材料及社会实践活动费(应缴金额)、教材、教辅材料及社会实践活动费(实付金额)
    - 教材、教辅材料及社会实践活动费（初中）(应缴金额)、教材、教辅材料及社会实践活动费（初中）(实付金额)
    - 学费(应缴金额)、学费(实付金额)
    
    Args:
        file_path: 银行流水文件路径或URL
        academic_year: 学年
        semester: 学期
    
    Returns:
        导入结果
    """
    try:
        print(f"📊 导入银行流水(实际格式): {file_path}")
        
        # 检查是否是URL
        is_url = file_path.startswith('http://') or file_path.startswith('https://')
        
        # 处理文件路径
        if not is_url:
            # 相对路径转绝对路径
            if not os.path.isabs(file_path):
                workspace_path = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
                file_path = os.path.join(workspace_path, file_path)
        
        # 下载URL或验证本地文件
        temp_path = None
        if is_url:
            temp_path = _download_url_to_temp_file(file_path)
            actual_path = temp_path
        else:
            if not os.path.exists(file_path):
                return json.dumps({
                    "status": "error",
                    "message": f"文件不存在: {file_path}"
                }, ensure_ascii=False, indent=2)
            actual_path = file_path
        
        # 读取Excel
        df = pd.read_excel(actual_path)
        print(f"   读取到 {len(df)} 条记录")
        print(f"   列名: {df.columns.tolist()}")
        
        # 导入数据库
        client = get_supabase_client()
        
        success_count = 0
        error_count = 0
        student_payment_count = 0  # 有学生姓名的记录数
        
        # 费用项目列表
        fee_items = [
            '住宿费', '伙食费', 
            '教材、教辅材料及社会实践活动费',
            '教材、教辅材料及社会实践活动费（初中）',
            '学费'
        ]
        
        for idx, row in df.iterrows():
            try:
                # 提取基本信息
                transaction_id = str(row.get('流水号', ''))
                student_name = str(row.get('学生姓名', '') or '')
                grade = str(row.get('年级', '') or '')
                class_name = str(row.get('班级', '') or '')
                department = str(row.get('学部', '') or '')
                student_no = str(row.get('学号', '') or '')
                transaction_amount = float(row.get('交易金额', 0) or 0)
                
                # 处理日期
                trans_date = row.get('交易时间')
                if pd.notna(trans_date):
                    if hasattr(trans_date, 'to_pydatetime'):
                        trans_date = trans_date.to_pydatetime().isoformat()
                    else:
                        trans_date = str(trans_date)
                else:
                    trans_date = datetime.now().isoformat()
                
                # 提取各项费用明细
                fee_details = {}
                total_should_pay = 0
                total_actual_pay = 0
                
                for fee_item in fee_items:
                    should_col = f"{fee_item}(应缴金额)"
                    actual_col = f"{fee_item}(实付金额)"
                    
                    should_amount = float(row.get(should_col, 0) or 0) if should_col in df.columns else 0
                    actual_amount = float(row.get(actual_col, 0) or 0) if actual_col in df.columns else 0
                    
                    if should_amount > 0 or actual_amount > 0:
                        fee_details[fee_item] = {
                            'should_pay': should_amount,
                            'actual_pay': actual_amount
                        }
                        total_should_pay += should_amount
                        total_actual_pay += actual_amount
                
                # 判断是否为学生缴费记录
                is_student_payment = bool(student_name and student_name not in ['', 'nan', 'None'])
                
                # 构建记录
                record = {
                    'bank_name': str(row.get('银行名称', '江苏银行') or '江苏银行'),
                    'counterparty_name': str(row.get('对方户名', '') or ''),
                    'counterparty_account': str(row.get('对方账号', '') or ''),
                    'transaction_id': transaction_id,
                    'transaction_date': trans_date,
                    'amount': transaction_amount,
                    'currency': str(row.get('币种', '人民币') or '人民币'),
                    'remark': str(row.get('备注', '') or ''),
                    'reconciliation_status': str(row.get('对账状态', '待对账') or '待对账'),
                    # 学生信息
                    'student_name': student_name if is_student_payment else None,
                    'student_no': student_no if is_student_payment else None,
                    'grade': grade if is_student_payment else None,
                    'class_name': class_name if is_student_payment else None,
                    'department': department if is_student_payment else None,
                    # 费用明细（JSON格式）
                    'fee_details': json.dumps(fee_details) if fee_details else None,
                    'total_should_pay': total_should_pay if is_student_payment else None,
                    'total_actual_pay': total_actual_pay if is_student_payment else None,
                    # 元数据
                    'academic_year': academic_year,
                    'semester': semester,
                    'is_student_payment': is_student_payment
                }
                
                # 插入数据库
                result = client.table('bank_statements').insert(record).execute()
                
                if result.data:
                    success_count += 1
                    if is_student_payment:
                        student_payment_count += 1
                else:
                    error_count += 1
                    
            except Exception as e:
                print(f"   第{idx+1}行导入失败: {e}")
                error_count += 1
        
        # 清理临时文件
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)
        
        return json.dumps({
            "status": "success",
            "message": f"银行流水导入完成",
            "file_type": "bank_statement",
            "total_records": len(df),
            "success": success_count,
            "error": error_count,
            "student_payment_records": student_payment_count,
            "columns_recognized": df.columns.tolist(),
            "table": "bank_statements"
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        # 清理临时文件
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)
        return json.dumps({
            "status": "error",
            "message": f"导入失败: {str(e)}"
        }, ensure_ascii=False, indent=2)


def _import_student_payment_roster(
    file_path: str,
    academic_year: str = "2025-2026",
    semester: str = "秋"
) -> str:
    """
    学生应收费表格导入数据库
    """
    try:
        print(f"📋 导入学生应收费表格: {file_path}")
        
        # 检查是否是URL
        is_url = file_path.startswith('http://') or file_path.startswith('https://')
        
        # 处理文件路径
        temp_path = None
        if is_url:
            temp_path = _download_url_to_temp_file(file_path)
            actual_path = temp_path
        else:
            # 相对路径转绝对路径
            if not os.path.isabs(file_path):
                workspace_path = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
                file_path = os.path.join(workspace_path, file_path)
            if not os.path.exists(file_path):
                return json.dumps({
                    "status": "error",
                    "message": f"文件不存在: {file_path}"
                }, ensure_ascii=False, indent=2)
            actual_path = file_path
        
        # 读取Excel
        df = pd.read_excel(actual_path)
        print(f"   读取到 {len(df)} 条学生记录")
        
        # 识别列名
        name_col = next((c for c in df.columns if '姓名' in c), None)
        grade_col = next((c for c in df.columns if '年级' in c), None)
        class_col = next((c for c in df.columns if '班级' in c), None)
        total_col = next((c for c in df.columns if c in ['合计', '应缴合计', '应缴金额', 'total']), None)
        discount_col = next((c for c in df.columns if any(k in c for k in ['奖学金', '减免', 'discount'])), None)
        student_no_col = next((c for c in df.columns if '学号' in c), None)
        
        if not name_col:
            return json.dumps({
                "status": "error",
                "message": "未找到学生姓名列，请确保表格包含'姓名'列",
                "found_columns": df.columns.tolist()
            }, ensure_ascii=False, indent=2)
        
        if not total_col:
            return json.dumps({
                "status": "error",
                "message": "未找到缴费金额列",
                "found_columns": df.columns.tolist()
            }, ensure_ascii=False, indent=2)
        
        print(f"   识别的列: 姓名={name_col}, 年级={grade_col}, 班级={class_col}, 合计={total_col}, 奖学金减免={discount_col}")
        
        # 导入数据库
        client = get_supabase_client()
        
        success_count = 0
        error_count = 0
        
        for idx, row in df.iterrows():
            try:
                # 获取奖学金减免
                discount = 0.0
                if discount_col:
                    discount = float(row.get(discount_col, 0) or 0)
                
                # 计算应缴合计
                total_amount = float(row.get(total_col, 0) or 0)
                
                # 计算实际应缴
                actual_amount = total_amount - discount
                
                # 获取各渠道缴费金额
                system_amount = float(row.get('系统', 0) or 0)
                bank_amount = float(row.get('江苏银行', 0) or 0) + float(row.get('农商行', 0) or 0) + float(row.get('银行', 0) or 0)
                card_amount = float(row.get('刷卡', 0) or 0)
                cash_amount = float(row.get('现金', 0) or 0)
                total_paid = system_amount + bank_amount + card_amount + cash_amount
                
                # 计算欠费
                unpaid_amount = max(0, actual_amount - total_paid)
                
                # 构建记录
                record = {
                    'student_name': str(row.get(name_col, '')),
                    'student_no': str(row.get(student_no_col, '')) if student_no_col else None,
                    'grade': str(row.get(grade_col, '')) if grade_col else None,
                    'class_name': str(row.get(class_col, '')) if class_col else None,
                    'total_amount': total_amount,
                    'scholarship_discount': discount,
                    'actual_amount': actual_amount,
                    'system_paid': system_amount,
                    'bank_paid': bank_amount,
                    'card_paid': card_amount,
                    'cash_paid': cash_amount,
                    'total_paid': total_paid,
                    'unpaid_amount': unpaid_amount,
                    'payment_status': 'paid' if unpaid_amount <= 0 else ('partial' if total_paid > 0 else 'unpaid'),
                    'academic_year': academic_year,
                    'semester': semester
                }
                
                # 先检查是否已存在
                existing = client.table('payment_roster').select('id').eq('student_name', record['student_name']).eq('academic_year', academic_year).execute()
                
                if existing.data:
                    # 更新
                    client.table('payment_roster').update(record).eq('id', existing.data[0]['id']).execute()
                else:
                    # 新增
                    client.table('payment_roster').insert(record).execute()
                
                success_count += 1
                    
            except Exception as e:
                print(f"   第{idx+1}行导入失败: {e}")
                error_count += 1
        
        # 统计
        total_students = len(df)
        total_should = float(df[total_col].sum())
        total_discount = float(df[discount_col].sum()) if discount_col else 0
        total_actual = total_should - total_discount
        total_paid = float(df.get('系统', pd.Series([0]*len(df))).sum()) + \
                      float(df.get('江苏银行', pd.Series([0]*len(df))).sum()) + \
                      float(df.get('农商行', pd.Series([0]*len(df))).sum()) + \
                      float(df.get('刷卡', pd.Series([0]*len(df))).sum()) + \
                      float(df.get('现金', pd.Series([0]*len(df))).sum())
        
        return json.dumps({
            "status": "success",
            "message": f"学生应收费表格导入完成",
            "file_type": "student_payment_roster",
            "total_students": total_students,
            "success": success_count,
            "error": error_count,
            "summary": {
                "应缴总额": round(total_should, 2),
                "奖学金减免总额": round(total_discount, 2),
                "实际应缴总额": round(total_actual, 2),
                "已缴总额": round(total_paid, 2),
                "欠费总额": round(max(0, total_actual - total_paid), 2)
            },
            "table": "payment_roster"
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        # 清理临时文件
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)
        return json.dumps({
            "status": "error",
            "message": f"导入失败: {str(e)}"
        }, ensure_ascii=False, indent=2)
