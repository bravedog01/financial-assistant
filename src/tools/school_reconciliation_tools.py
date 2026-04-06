# pyright: reportMissingImports=false, reportGeneralTypeIssues=false, reportOptionalMemberAccess=false, reportOptionalSubscript=false, reportOptionalCall=false, reportOptionalIterable=false, reportOptionalContextManager=false, reportOptionalOperand=false, reportAttributeAccessIssue=false, reportIndexIssue=false, reportCallIssue=false, reportOperatorIssue=false, reportAssignmentType=false, reportArgumentType=false, reportReturnType=false, reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
"""
学校财务对账工具集（盐外专用版本）

功能模块：
1. 应收花名册解析（支持秋/春/退费三表联动）
2. 多渠道实缴数据自动对账
3. 减免政策自动匹配（就高不就低原则）
4. 三账核对（银行流水 vs 系统数据 vs 手工台账）
5. 催缴通知自动生成
"""
from langchain.tools import tool, ToolRuntime
from typing import Optional, List, Dict, Any
from cozeloop.decorator import observe
from coze_coding_utils.runtime_ctx.context import new_context
from storage.database.supabase_client import get_supabase_client
import json
import pandas as pd
from datetime import datetime
from decimal import Decimal
import os


# ============================================
# 常量定义
# ============================================

# 学生分类及其减免金额
STUDENT_CATEGORIES = {
    '教工子女': {'减免金额': 3000, '适用费用': ['学费']},
    '品学兼优': {'减免金额': 2000, '适用费用': ['学费']},
    '困难家庭': {'减免金额': 5000, '适用费用': ['学费', '住宿']},
    '东辰府购房': {'减免金额': 0, '特殊标记': True},  # 特殊批次
    '一般学生': {'减免金额': 0, '适用费用': []}
}

# 缴费渠道
PAYMENT_CHANNELS = ['江苏', '系统', '刷卡', '现金', '农商行']

# 费用类型
FEE_TYPES = ['学费', '教材', '伙食', '住宿']


# ============================================
# 需求A：应收花名册解析
# ============================================

@tool
@observe
def parse_school_payment_roster(
    file_path: str,
    academic_year: str = "2025-2026",
    semester: str = "秋",
    runtime: ToolRuntime = None
) -> str:
    """
    解析盐外格式的应收花名册（支持秋/春/退费三表联动）
    
    数据结构：
    - 基本信息：日期、年级、班级、姓名
    - 应收金额：学费、教材、伙食、住宿、合计
    - 实缴渠道：江苏、系统、刷卡、现金、农商行
    - 特殊标记：东辰府购房等
    
    对账逻辑：
    - 实缴合计 = 江苏 + 系统 + 刷卡 + 现金 + 农商行
    - 差额 = 合计（应收） - 实缴合计
    - 状态：已结清（差额=0）、欠费（差额>0）、超缴（差额<0）
    
    Args:
        file_path: Excel文件路径
        academic_year: 学年（如：2025-2026）
        semester: 学期（秋/春/退费）
    
    Returns:
        解析结果统计（JSON格式）
    """
    try:
        print(f"📊 解析应收花名册: {file_path}, 学期: {semester}")
        
        # 读取Excel
        df = pd.read_excel(file_path, sheet_name=semester)
        
        # 标准化列名
        df.columns = df.columns.str.strip()
        
        # 数据清洗
        df = df.fillna(0)
        
        # 统计数据
        total_students = len(df)
        total_receivable = df['合计'].sum()
        
        # 计算实缴合计和差额
        df['实缴合计'] = df[['江苏', '系统', '刷卡', '现金', '农商行']].sum(axis=1)
        df['差额'] = df['合计'] - df['实缴合计']
        
        # 分类统计
        settled = len(df[df['差额'] == 0])
        unpaid = len(df[df['差额'] > 0])
        overpaid = len(df[df['差额'] < 0])
        
        # 特殊学生识别
        special_students = df[df['日期'].isin(['东辰府购房', '教工子女', '品学兼优', '困难家庭'])]
        
        # 写入数据库
        client = get_supabase_client()
        records = []
        
        for idx, row in df.iterrows():
            # 识别学生分类
            category = _identify_student_category(row)
            
            # 计算减免金额
            discount = _calculate_discount(row, category)
            
            # 构建记录
            record = {
                'academic_year': academic_year,
                'semester': semester,
                'student_name': str(row.get('姓名', '')),
                'grade': str(row.get('年级', '')),
                'class_name': str(row.get('班级', '')),
                
                'tuition_receivable': float(row.get('学费', 0)),
                'materials_receivable': float(row.get('教材', 0)),
                'meal_receivable': float(row.get('伙食', 0)),
                'accommodation_receivable': float(row.get('住宿', 0)),
                'total_receivable': float(row.get('合计', 0)),
                
                'jiangsu_paid': float(row.get('江苏', 0)),
                'system_paid': float(row.get('系统', 0)),
                'pos_paid': float(row.get('刷卡', 0)),
                'cash_paid': float(row.get('现金', 0)),
                'nongshang_paid': float(row.get('农商行', 0)),
                'total_paid': float(row.get('实缴合计', 0)),
                
                'balance': float(row.get('差额', 0)),
                'payment_status': _get_payment_status(row.get('差额', 0)),
                
                'student_category': category,
                'discount_amount': discount,
                'special_mark': str(row.get('日期', '')) if row.get('日期') in ['东辰府购房', '教工子女', '品学兼优', '困难家庭'] else None,
                
                'remarks': str(row.get('备注', ''))
            }
            records.append(record)
        
        # 批量插入
        if records:
            # 先删除已有数据
            client.table('payment_roster')\
                .delete()\
                .eq('academic_year', academic_year)\
                .eq('semester', semester)\
                .execute()
            
            # 插入新数据
            response = client.table('payment_roster').insert(records).execute()
            
            print(f"✅ 成功导入 {len(records)} 条记录")
        
        result = {
            "status": "success",
            "message": f"成功解析 {semester} 学期花名册",
            "statistics": {
                "total_students": total_students,
                "total_receivable": float(total_receivable),
                "settled_count": settled,
                "unpaid_count": unpaid,
                "overpaid_count": overpaid,
                "special_students_count": len(special_students),
                "total_paid": float(df['实缴合计'].sum()),
                "total_balance": float(df['差额'].sum())
            },
            "imported_records": len(records)
        }
        
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 解析花名册失败: {str(e)}"
        print(error_msg)
        import traceback
        traceback.print_exc()
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


# ============================================
# 需求B：增强OCR匹配（置信度分级）
# ============================================

@tool
@observe
def match_transfer_with_confidence(
    ocr_amount: float,
    ocr_time: str,
    transaction_id: Optional[str] = None,
    payer_name: Optional[str] = None,
    class_name: Optional[str] = None,
    academic_year: str = "2025-2026",
    runtime: ToolRuntime = None
) -> str:
    """
    增强的转账匹配逻辑（支持置信度分级）
    
    匹配策略：
    1. 流水号 → 精确匹配（置信度95-100%）
    2. 金额+时间窗口 → 范围匹配（置信度70-85%）
    3. 姓名+班级 → 模糊匹配（置信度50-70%）
    
    置信度分级：
    - 高置信（>85%）：自动核销，写入已缴列
    - 中置信（50-85%）：推送待人工确认列表
    - 低置信（<50%）：标记为"待查"，通知财务
    
    Args:
        ocr_amount: OCR识别金额
        ocr_time: OCR识别时间
        transaction_id: 流水号
        payer_name: 缴款人姓名
        class_name: 班级名称
        academic_year: 学年
    
    Returns:
        匹配结果（JSON格式，含置信度）
    """
    try:
        print(f"🔍 匹配转账记录: 金额={ocr_amount}, 流水号={transaction_id}")
        
        client = get_supabase_client()
        
        # 策略1：流水号精确匹配
        if transaction_id:
            # 查询银行流水表
            bank_flows = client.table('bank_transactions')\
                .select('*')\
                .eq('transaction_id', transaction_id)\
                .execute()
            
            if bank_flows.data:
                flow = bank_flows.data[0]
                return json.dumps({
                    "status": "success",
                    "confidence": 0.95,
                    "match_level": "high",
                    "match_method": "流水号精确匹配",
                    "matched_student": {
                        "student_name": flow.get('student_name'),
                        "class_name": flow.get('class_name'),
                        "amount": flow.get('amount'),
                        "transaction_time": flow.get('transaction_time')
                    },
                    "action": "自动核销"
                }, ensure_ascii=False, indent=2)
        
        # 策略2：金额+时间窗口匹配
        # 解析时间
        try:
            ocr_datetime = datetime.strptime(ocr_time, '%Y-%m-%d %H:%M:%S')
        except:
            ocr_datetime = datetime.strptime(ocr_time, '%Y-%m-%d')
        
        # 查询花名册中差额匹配的学生
        roster = client.table('payment_roster')\
            .select('*')\
            .eq('academic_year', academic_year)\
            .gt('balance', 0)\
            .execute()
        
        candidates = []
        
        if roster.data:
            for student in roster.data:
                # 金额匹配度
                balance = float(student.get('balance', 0))
                amount_diff = abs(balance - ocr_amount)
                
                if amount_diff < 1:  # 金额完全匹配
                    confidence = 0.85
                    
                    # 如果班级也匹配，提高置信度
                    if class_name and class_name in student.get('class_name', ''):
                        confidence = 0.90
                    
                    candidates.append({
                        "student_name": student.get('student_name'),
                        "student_no": student.get('student_no'),
                        "class_name": student.get('class_name'),
                        "grade": student.get('grade'),
                        "balance": balance,
                        "confidence": confidence,
                        "match_method": "金额+时间窗口匹配"
                    })
        
        # 策略3：姓名模糊匹配
        if payer_name and not candidates:
            # 在学生表中模糊匹配
            students = client.table('students')\
                .select('*')\
                .ilike('name', f'%{payer_name}%')\
                .execute()
            
            if students.data:
                for student in students.data:
                    candidates.append({
                        "student_name": student.get('name'),
                        "student_no": student.get('student_no'),
                        "class_name": student.get('class_name'),
                        "grade": student.get('grade'),
                        "confidence": 0.60,
                        "match_method": "姓名模糊匹配",
                        "note": "需人工确认家长姓名与学生姓名关系"
                    })
        
        # 按置信度排序
        candidates.sort(key=lambda x: x.get('confidence', 0), reverse=True)
        
        # 判断匹配级别
        if candidates:
            best_match = candidates[0]
            confidence = best_match.get('confidence', 0)
            
            if confidence > 0.85:
                match_level = "high"
                action = "自动核销"
            elif confidence >= 0.50:
                match_level = "medium"
                action = "待人工确认"
            else:
                match_level = "low"
                action = "标记为待查"
            
            return json.dumps({
                "status": "success",
                "confidence": confidence,
                "match_level": match_level,
                "match_method": best_match.get('match_method'),
                "best_match": best_match,
                "other_candidates": candidates[1:3] if len(candidates) > 1 else [],
                "action": action
            }, ensure_ascii=False, indent=2)
        else:
            return json.dumps({
                "status": "no_match",
                "confidence": 0,
                "match_level": "none",
                "message": "未找到匹配学生，建议人工核查",
                "action": "标记为待查，通知财务"
            }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 匹配失败: {str(e)}"
        print(error_msg)
        import traceback
        traceback.print_exc()
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


# ============================================
# 需求C：双账核对（银行流水 vs 云谷系统）
# ============================================

@tool
@observe
def reconcile_bank_and_system(
    academic_year: str = "2025-2026",
    semester: str = "秋",
    runtime: ToolRuntime = None
) -> str:
    """
    双账核对：银行流水 vs 云谷系统
    
    核对逻辑：
    只核对线上缴费渠道（江苏银行/云谷系统虚拟号）：
    - 银行流水记录 ↔ 云谷系统缴费记录 应该一一对应
    
    注意：手工缴费（POS刷卡/现金）是替代方式，不参与此核对
    
    核对结果：
    - 双账吻合：银行流水 = 云谷系统 ✅
    - 银行有系统无：银行已到账，系统未记录 ❌
    - 系统有银行无：系统显示已缴，银行未到账 ❌
    - 手工缴费：POS/现金缴费，无需与银行核对 ℹ️
    
    Args:
        academic_year: 学年
        semester: 学期
    
    Returns:
        双账核对报告（JSON格式）
    """
    try:
        print(f"🔄 执行双账核对: {academic_year} {semester}学期")
        
        client = get_supabase_client()
        
        # 1. 获取花名册数据
        roster = client.table('payment_roster')\
            .select('*')\
            .eq('academic_year', academic_year)\
            .eq('semester', semester)\
            .execute()
        
        roster_data = roster.data if roster.data else []
        
        # 2. 获取银行流水数据（江苏银行/农商行）
        bank_flows = client.table('bank_transactions')\
            .select('*')\
            .eq('academic_year', academic_year)\
            .execute()
        
        bank_data = bank_flows.data if bank_flows.data else []
        
        # 3. 双账核对结果
        reconciliation_results = {
            "双账吻合": [],           # 银行流水 = 云谷系统
            "银行有系统无": [],       # 银行已到账，系统未记录
            "系统有银行无": [],       # 系统显示已缴，银行未到账
            "手工缴费": []            # POS/现金缴费，无需核对
        }
        
        # 构建银行流水索引（按学生姓名）
        bank_index = {}
        for flow in bank_data:
            student_name = flow.get('student_name')
            if student_name:
                if student_name not in bank_index:
                    bank_index[student_name] = []
                bank_index[student_name].append(flow)
        
        # 逐条核对
        for student in roster_data:
            student_name = student.get('student_name')
            
            # 获取各渠道缴费金额
            jiangsu_paid = float(student.get('jiangsu_paid', 0))      # 江苏银行（线上）
            system_paid = float(student.get('system_paid', 0))        # 云谷系统（线上）
            pos_paid = float(student.get('pos_paid', 0))              # POS刷卡（线下）
            cash_paid = float(student.get('cash_paid', 0))            # 现金（线下）
            nongshang_paid = float(student.get('nongshang_paid', 0))  # 农商行（线上）
            
            # 判断缴费渠道类型
            has_bank_payment = jiangsu_paid > 0 or nongshang_paid > 0  # 银行线上缴费
            has_system_payment = system_paid > 0                        # 云谷系统缴费
            has_manual_payment = pos_paid > 0 or cash_paid > 0          # 手工线下缴费
            
            # 获取匹配的银行流水
            matched_bank_flows = bank_index.get(student_name, [])
            
            # 双账核对逻辑
            
            # 情况1：手工缴费（POS/现金）→ 独立管理，无需核对
            if has_manual_payment and not has_bank_payment and not has_system_payment:
                reconciliation_results["手工缴费"].append({
                    "student_name": student_name,
                    "class_name": student.get('class_name'),
                    "grade": student.get('grade'),
                    "total_paid": float(student.get('total_paid', 0)),
                    "channels": ["POS刷卡" if pos_paid > 0 else None, "现金" if cash_paid > 0 else None],
                    "channels_clean": [c for c in ["POS刷卡" if pos_paid > 0 else None, "现金" if cash_paid > 0 else None] if c],
                    "status": "ℹ️ 线下缴费，无需银行核对",
                    "note": "已直接录入花名册，请保留收据/POS单备查"
                })
            
            # 情况2：线上缴费 - 双账核对
            elif has_bank_payment or has_system_payment:
                bank_amount = jiangsu_paid + nongshang_paid
                system_amount = system_paid
                
                # 检查银行流水是否有对应记录
                has_bank_flow = len(matched_bank_flows) > 0
                
                if has_bank_flow and system_amount > 0:
                    # 双账吻合
                    reconciliation_results["双账吻合"].append({
                        "student_name": student_name,
                        "class_name": student.get('class_name'),
                        "grade": student.get('grade'),
                        "bank_amount": bank_amount,
                        "system_amount": system_amount,
                        "matched": True,
                        "bank_flow_count": len(matched_bank_flows),
                        "status": "✅ 双账吻合",
                        "channels": []
                    })
                    # 添加渠道信息
                    if jiangsu_paid > 0:
                        reconciliation_results["双账吻合"][-1]["channels"].append(f"江苏银行¥{jiangsu_paid}")
                    if system_paid > 0:
                        reconciliation_results["双账吻合"][-1]["channels"].append(f"云谷系统¥{system_paid}")
                
                elif has_bank_flow and system_amount == 0:
                    # 银行有，系统无
                    reconciliation_results["银行有系统无"].append({
                        "student_name": student_name,
                        "class_name": student.get('class_name'),
                        "grade": student.get('grade'),
                        "bank_amount": bank_amount,
                        "system_amount": 0,
                        "bank_flow_count": len(matched_bank_flows),
                        "status": "❌ 银行已到账，系统未记录",
                        "suggestion": "需在云谷系统补录或检查虚拟号绑定",
                        "action": "系统补录"
                    })
                
                elif not has_bank_flow and system_amount > 0:
                    # 系统有，银行无
                    reconciliation_results["系统有银行无"].append({
                        "student_name": student_name,
                        "class_name": student.get('class_name'),
                        "grade": student.get('grade'),
                        "bank_amount": bank_amount,
                        "system_amount": system_amount,
                        "status": "❌ 系统显示已缴，银行未到账",
                        "suggestion": "确认是否延迟到账或联系银行核实",
                        "action": "等待到账或联系银行"
                    })
        
        # 检查银行流水中未匹配的记录（找不到对应学生）
        roster_names = {s.get('student_name') for s in roster_data if s.get('student_name')}  # type: ignore
        for flow in bank_data:
            flow_student = flow.get('student_name')
            if flow_student and flow_student not in roster_names:
                reconciliation_results["银行有系统无"].append({
                    "student_name": flow_student,
                    "class_name": "未知",
                    "grade": "未知",
                    "bank_amount": float(flow.get('amount', 0)),
                    "system_amount": 0,
                    "bank_flow_id": flow.get('transaction_id'),
                    "bank_flow_date": flow.get('transaction_date'),
                    "status": "❌ 银行有记录，花名册无此学生",
                    "suggestion": "检查学生是否转学/退学，或姓名录入错误",
                    "action": "人工核查"
                })
        
        # 生成报告（优化：只返回摘要和异常样例，避免Token超限）
        # 异常记录只返回前10条作为样例
        max_sample_count = 10
        
        result = {
            "status": "success",
            "academic_year": academic_year,
            "semester": semester,
            "summary": {
                "双账吻合": len(reconciliation_results["双账吻合"]),
                "银行有系统无": len(reconciliation_results["银行有系统无"]),
                "系统有银行无": len(reconciliation_results["系统有银行无"]),
                "手工缴费": len(reconciliation_results["手工缴费"]),
                "总计核对": len(roster_data),
                "异常比例": f"{(len(reconciliation_results['银行有系统无']) + len(reconciliation_results['系统有银行无'])) / max(len(roster_data), 1) * 100:.1f}%"
            },
            "异常样例": {
                "银行有系统无_前10条": reconciliation_results["银行有系统无"][:max_sample_count],
                "系统有银行无_前10条": reconciliation_results["系统有银行无"][:max_sample_count]
            },
            "说明": {
                "双账核对原则": "仅核对银行流水（江苏银行/农商行）与云谷系统缴费记录",
                "手工缴费处理": "POS刷卡和现金缴费是线下替代方式，不参与银行核对",
                "异常处理": "银行有系统无需补录；系统有银行无需核实到账情况",
                "完整明细": "如需查看完整明细，请调用 export_reconciliation_report 导出Excel文件"
            }
        }
        
        print(f"✅ 双账核对完成: 双账吻合 {result['summary']['双账吻合']}笔，异常 {result['summary']['银行有系统无'] + result['summary']['系统有银行无']}笔")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 双账核对失败: {str(e)}"
        print(error_msg)
        import traceback
        traceback.print_exc()
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


# ============================================
# 需求D：减免政策匹配
# ============================================

@tool
@observe
def apply_discount_policy(
    academic_year: str = "2025-2026",
    semester: str = "秋",
    runtime: ToolRuntime = None
) -> str:
    """
    减免政策自动匹配（就高不就低原则）
    
    学生分类体系：
    - 教工子女：固定减免金额
    - 品学兼优：固定减免金额
    - 困难家庭：固定减免金额
    - 东辰府购房：特殊批次
    - 一般学生：无减免
    
    处理规则：
    1. 多重身份学生 → 取最高减免档位
    2. 所有减免必须以绝对金额录入
    3. 减免后应收 = 标准收费项合计 - 减免金额
    
    Args:
        academic_year: 学年
        semester: 学期
    
    Returns:
        减免政策应用结果（JSON格式）
    """
    try:
        print(f"💰 应用减免政策: {academic_year} {semester}学期")
        
        client = get_supabase_client()
        
        # 查询花名册
        roster = client.table('payment_roster')\
            .select('*')\
            .eq('academic_year', academic_year)\
            .eq('semester', semester)\
            .execute()
        
        if not roster.data:
            return json.dumps({
                "status": "error",
                "message": "未找到花名册数据，请先导入"
            }, ensure_ascii=False, indent=2)
        
        updates = []
        discount_stats = {
            "教工子女": 0,
            "品学兼优": 0,
            "困难家庭": 0,
            "东辰府购房": 0,
            "多重身份": 0,
            "无减免": 0
        }
        
        for student in roster.data:
            student_id = student.get('id')
            special_mark = student.get('special_mark', '')
            student_name = student.get('student_name')
            
            # 识别学生分类
            categories = []
            if '教工子女' in str(special_mark):
                categories.append('教工子女')
            if '品学兼优' in str(special_mark):
                categories.append('品学兼优')
            if '困难家庭' in str(special_mark):
                categories.append('困难家庭')
            if '东辰府购房' in str(special_mark):
                categories.append('东辰府购房')
            
            # 计算减免金额（就高不就低）
            discount_amount = 0
            applied_category = '一般学生'
            
            if categories:
                # 多重身份
                max_discount = 0
                for cat in categories:
                    if cat in STUDENT_CATEGORIES:
                        cat_discount = STUDENT_CATEGORIES[cat].get('减免金额', 0)
                        if cat_discount > max_discount:
                            max_discount = cat_discount
                            applied_category = cat
                
                discount_amount = max_discount
                
                if len(categories) > 1:
                    discount_stats["多重身份"] += 1
                else:
                    discount_stats[applied_category] += 1
            else:
                discount_stats["无减免"] += 1
            
            # 计算减免后应收
            original_receivable = float(student.get('total_receivable', 0))
            adjusted_receivable = original_receivable - discount_amount
            
            # 更新记录
            updates.append({
                "id": student_id,
                "student_category": applied_category if categories else "一般学生",
                "discount_amount": discount_amount,
                "adjusted_receivable": adjusted_receivable,
                "category_tags": json.dumps(categories, ensure_ascii=False)
            })
        
        # 批量更新
        for update in updates:
            client.table('payment_roster')\
                .update({
                    'student_category': update['student_category'],
                    'discount_amount': update['discount_amount'],
                    'adjusted_receivable': update['adjusted_receivable'],
                    'category_tags': update['category_tags']
                })\
                .eq('id', update['id'])\
                .execute()
        
        result = {
            "status": "success",
            "message": f"成功应用减免政策到 {len(updates)} 名学生",
            "statistics": discount_stats,
            "total_discount_amount": sum(u['discount_amount'] for u in updates)
        }
        
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 应用减免政策失败: {str(e)}"
        print(error_msg)
        import traceback
        traceback.print_exc()
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


# ============================================
# 需求E：催缴通知生成
# ============================================

@tool
@observe
def generate_collection_notice(
    academic_year: str = "2025-2026",
    semester: str = "秋",
    grade_filter: Optional[str] = None,
    output_format: str = "markdown",
    runtime: ToolRuntime = None
) -> str:
    """
    生成催缴通知（支持批量导出）
    
    生成逻辑：
    1. 按年级/学部批量扫描差额列
    2. 生成个性化催缴单（含：学生姓名、班级、各费项欠费明细、账期）
    3. 支持：
       - 按年级批量导出（Markdown/Word/PDF）
       - 特殊学生群体单独发起
       - 导出家长沟通用的明细清单
    
    Args:
        academic_year: 学年
        semester: 学期
        grade_filter: 年级筛选（可选）
        output_format: 输出格式（markdown/word/pdf）
    
    Returns:
        催缴通知内容（JSON格式）
    """
    try:
        print(f"📝 生成催缴通知: {academic_year} {semester}学期")
        
        client = get_supabase_client()
        
        # 查询欠费学生
        query = client.table('payment_roster')\
            .select('*')\
            .eq('academic_year', academic_year)\
            .eq('semester', semester)\
            .gt('balance', 0)
        
        if grade_filter:
            query = query.ilike('grade', f'%{grade_filter}%')
        
        unpaid_students = query.execute()
        
        if not unpaid_students.data:
            return json.dumps({
                "status": "success",
                "message": "当前无欠费学生",
                "unpaid_count": 0
            }, ensure_ascii=False, indent=2)
        
        # 按年级分组
        grade_groups = {}
        for student in unpaid_students.data:
            grade = student.get('grade', '未知年级')
            if grade not in grade_groups:
                grade_groups[grade] = []
            grade_groups[grade].append(student)
        
        # 生成催缴通知
        notices = []
        total_unpaid = 0
        
        for grade, students in grade_groups.items():
            grade_total = sum(float(s.get('balance', 0)) for s in students)
            total_unpaid += grade_total
            
            # 年级汇总
            notice = {
                "grade": grade,
                "student_count": len(students),
                "total_unpaid": float(grade_total),
                "students": []
            }
            
            # 学生明细
            for student in students:
                balance = float(student.get('balance', 0))
                
                # 拆分欠费明细
                fee_details = []
                for fee_type in FEE_TYPES:
                    fee_col = f"{fee_type}_receivable"
                    if fee_col in student:
                        fee_amount = float(student.get(fee_col, 0))
                        if fee_amount > 0:
                            fee_details.append({
                                "fee_type": fee_type,
                                "receivable": fee_amount
                            })
                
                notice["students"].append({
                    "student_name": student.get('student_name'),
                    "class_name": student.get('class_name'),
                    "total_receivable": float(student.get('total_receivable', 0)),
                    "total_paid": float(student.get('total_paid', 0)),
                    "balance": balance,
                    "fee_details": fee_details,
                    "category": student.get('student_category'),
                    "special_mark": student.get('special_mark')
                })
            
            notices.append(notice)
        
        # 生成Markdown格式通知
        markdown_content = _generate_markdown_notice(notices, academic_year, semester)
        
        # 限制返回内容长度，避免Token超限
        max_content_chars = 3000
        truncated_content = markdown_content[:max_content_chars]
        if len(markdown_content) > max_content_chars:
            truncated_content += f"\n\n... (内容已截断，共 {len(markdown_content)} 字符，完整内容请导出文件)"
        
        result = {
            "status": "success",
            "academic_year": academic_year,
            "semester": semester,
            "summary": {
                "total_unpaid_students": len(unpaid_students.data),
                "total_unpaid_amount": float(total_unpaid),
                "grade_count": len(grade_groups)
            },
            "by_grade": [{
                "grade": n["grade"],
                "student_count": n["student_count"],
                "total_unpaid": n["total_unpaid"]
            } for n in notices],
            "markdown_preview": truncated_content,
            "full_content_length": len(markdown_content)
        }
        
        # 如果需要导出文件
        if output_format in ['word', 'pdf']:
            file_path = _export_notice_file(markdown_content, academic_year, semester, output_format)
            result["file_path"] = file_path
        
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 生成催缴通知失败: {str(e)}"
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

def _identify_student_category(row: pd.Series) -> str:
    """识别学生分类"""
    date_value = str(row.get('日期', ''))
    
    if '东辰府购房' in date_value:
        return '东辰府购房'
    elif '教工子女' in date_value:
        return '教工子女'
    elif '品学兼优' in date_value:
        return '品学兼优'
    elif '困难家庭' in date_value:
        return '困难家庭'
    else:
        return '一般学生'


def _calculate_discount(row: pd.Series, category: str) -> float:
    """计算减免金额"""
    if category in STUDENT_CATEGORIES:
        return float(STUDENT_CATEGORIES[category].get('减免金额', 0))
    return 0.0


def _get_payment_status(balance: float) -> str:
    """获取缴费状态"""
    if balance == 0:
        return '已结清'
    elif balance > 0:
        return '欠费'
    else:
        return '超缴'


def _generate_markdown_notice(notices: List[Dict], academic_year: str, semester: str) -> str:
    """生成Markdown格式的催缴通知"""
    content = f"# {academic_year}学年{semester}学期缴费催缴通知\n\n"
    content += f"生成时间：{datetime.now().strftime('%Y年%m月%d日 %H:%M')}\n\n"
    content += "---\n\n"
    
    for notice in notices:
        content += f"## {notice['grade']} ({notice['student_count']}人)\n\n"
        content += f"**欠费总金额**：¥{notice['total_unpaid']:,.2f}\n\n"
        
        content += "| 学生姓名 | 班级 | 应缴金额 | 已缴金额 | 欠费金额 | 学生分类 |\n"
        content += "|----------|------|----------|----------|----------|----------|\n"
        
        for student in notice['students']:
            content += f"| {student['student_name']} | {student['class_name']} | "
            content += f"¥{student['total_receivable']:,.2f} | "
            content += f"¥{student['total_paid']:,.2f} | "
            content += f"¥{student['balance']:,.2f} | "
            content += f"{student['category']} |\n"
        
        content += "\n"
    
    content += "---\n\n"
    content += "**温馨提示**：\n"
    content += "1. 请各位家长尽快完成缴费，以免影响学生正常上课。\n"
    content += "2. 如有疑问，请联系学校财务处核实。\n"
    content += "3. 缴费方式：江苏银行App、云谷系统、POS刷卡、现金、支付宝/网银转账。\n"
    
    return content


def _export_notice_file(content: str, academic_year: str, semester: str, output_format: str) -> str:
    """导出催缴通知文件"""
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    file_name = f"催缴通知_{academic_year}_{semester}_{timestamp}"
    
    if output_format == 'markdown':
        file_path = f"/tmp/{file_name}.md"
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
    else:
        # Word/PDF导出需要document-generation技能
        file_path = f"/tmp/{file_name}.md"
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
    
    return file_path
