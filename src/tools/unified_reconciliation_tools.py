"""
统一对账工具
支持多种缴费来源的对账：
- 银行流水（对账基准）
- 支付宝截图
- 系统缴费记录
- POS机刷卡
- 现金缴费
"""
import os
import re
import json
import pandas as pd
from datetime import datetime
from typing import Optional, List, Dict, Any
from langchain.tools import tool
from coze_coding_utils.log.write_log import request_context
from coze_coding_utils.runtime_ctx.context import new_context

# pyright: reportMissingImports=false, reportGeneralTypeIssues=false, reportOptionalMemberAccess=false, reportIndexIssue=false, reportCallIssue=false, reportOptionalSubscript=false, reportAttributeAccessIssue=false, reportOperatorIssue=false

# ============================================
# 辅助函数：从备注提取学生姓名
# ============================================

def extract_student_info_from_remark(remark: str) -> Dict[str, str]:
    """
    从银行备注中提取学生信息
    
    常见格式：
    - 一年级1班张三学费
    - 张三 一年级1班 学费
    - 盐外 张三 学费
    - 初二3班 李四 住宿费缴费
    """
    if not remark:
        return {'student_name': '', 'grade': '', 'class_name': ''}
    
    # 年级列表
    grades = ['一年级', '二年级', '三年级', '四年级', '五年级', '六年级',
              '初一', '初二', '初三', '高一', '高二', '高三']
    
    result = {'student_name': '', 'grade': '', 'class_name': ''}
    
    # 提取年级
    for g in grades:
        if g in remark:
            result['grade'] = g
            break
    
    # 提取班级（格式：1班、2班等）
    class_match = re.search(r'(\d+班)', remark)
    if class_match:
        result['class_name'] = class_match.group(1)
    
    # 提取学生姓名（假设姓名是2-3个汉字，在年级班级前后）
    # 移除年级、班级、费用类型等关键词
    clean_remark = remark
    for keyword in grades + ['班', '学费', '住宿费', '伙食费', '教材费', '缴费', '盐外', ' ']:
        clean_remark = clean_remark.replace(keyword, '')
    
    # 提取2-3个汉字的姓名
    name_match = re.search(r'([\u4e00-\u9fa5]{2,3})', clean_remark)
    if name_match:
        result['student_name'] = name_match.group(1)
    
    return result


# ============================================
# 工具1：导入银行流水
# ============================================

@tool
def import_bank_statements(
    file_path: str,
    academic_year: str = "2025-2026",
    semester: str = "秋"
) -> str:
    """
    导入银行流水（对账基准数据）
    
    功能：
    1. 解析银行流水Excel文件
    2. 从备注中自动提取学生姓名、年级、班级
    3. 入库到 bank_statements 表
    4. 状态设为 pending（待对账）
    
    Args:
        file_path: 银行流水Excel文件路径
        academic_year: 学年
        semester: 学期
    
    Returns:
        导入结果统计
    """
    try:
        ctx = request_context.get() or new_context(method="import_bank_statements")
        
        print(f"📊 导入银行流水: {file_path}")
        
        # 读取Excel
        df = pd.read_excel(file_path)
        print(f"   读取到 {len(df)} 条记录")
        
        # 导入数据库
        from storage.database.supabase_client import get_supabase_client
        client = get_supabase_client()
        
        success_count = 0
        error_count = 0
        
        for idx, row in df.iterrows():
            try:
                # 从备注提取学生信息
                remark = str(row.get('remark', ''))
                student_info = extract_student_info_from_remark(remark)
                
                # 处理日期字段（Pandas Timestamp 转换）
                trans_date = row.get('transaction_date')
                if pd.notna(trans_date):
                    if hasattr(trans_date, 'to_pydatetime'):
                        trans_date = trans_date.to_pydatetime().isoformat()
                    else:
                        trans_date = str(trans_date)
                else:
                    trans_date = datetime.now().isoformat()
                
                # 构建记录
                record = {
                    'bank_name': str(row.get('bank_name', '江苏银行')),
                    'transaction_id': str(row.get('transaction_id', '')),
                    'transaction_date': trans_date,
                    'amount': float(row.get('amount', 0)),
                    'counterparty_name': str(row.get('counterparty_name', '')),
                    'remark': remark,
                    'extracted_student_name': student_info['student_name'],
                    'extracted_grade': student_info['grade'],
                    'extracted_class_name': student_info['class_name'],
                    'reconciliation_status': 'pending',
                    'academic_year': academic_year,
                    'semester': semester
                }
                
                # 插入数据库
                result = client.table('bank_statements').insert(record).execute()
                
                if result.data:
                    success_count += 1
                else:
                    error_count += 1
                    
            except Exception as e:
                print(f"   第{idx+1}行导入失败: {e}")
                error_count += 1
        
        return json.dumps({
            "status": "success",
            "message": f"银行流水导入完成",
            "total": len(df),
            "success": success_count,
            "error": error_count,
            "extracted_students": len([r for r in df.to_dict('records') if extract_student_info_from_remark(str(r.get('remark', '')))['student_name']])
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"导入失败: {str(e)}"
        }, ensure_ascii=False, indent=2)


# ============================================
# 工具2：上传支付宝截图入库
# ============================================

@tool
def upload_alipay_screenshot(
    screenshot_url: str,
    student_name: str,
    amount: float,
    student_no: str = "",
    class_name: str = "",
    grade: str = "",
    fee_type: str = "学费",
    trade_no: str = ""
) -> str:
    """
    上传支付宝截图并入库待对账
    
    功能：
    1. 记录支付宝转账截图信息
    2. 入库到 pending_reconciliation 表
    3. 来源类型：alipay
    4. 状态：pending（待对账）
    
    Args:
        screenshot_url: 支付宝截图URL
        student_name: 学生姓名
        amount: 缴费金额
        student_no: 学号（可选）
        class_name: 班级（可选）
        grade: 年级（可选）
        fee_type: 费用类型
        trade_no: 支付宝交易号
    
    Returns:
        入库结果
    """
    try:
        ctx = request_context.get() or new_context(method="upload_alipay_screenshot")
        
        print(f"📸 上传支付宝截图: {student_name} - ¥{amount}")
        
        from storage.database.supabase_client import get_supabase_client
        client = get_supabase_client()
        
        # 生成凭证号
        if not trade_no:
            trade_no = f"ALI{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        record = {
            'source_type': 'alipay',
            'source_type_name': '支付宝',
            'student_name': student_name,
            'student_no': student_no,
            'class_name': class_name,
            'grade': grade,
            'amount': amount,
            'payment_time': datetime.now(),
            'fee_type': fee_type,
            'voucher_no': trade_no,
            'voucher_url': screenshot_url,
            'voucher_data': json.dumps({
                'trade_no': trade_no,
                'screenshot_url': screenshot_url
            }),
            'status': 'pending',
            'academic_year': '2025-2026',
            'semester': '秋'
        }
        
        result = client.table('pending_reconciliation').insert(record).execute()
        
        if result.data:
            return json.dumps({
                "status": "success",
                "message": "支付宝截图已入库，等待对账",
                "record_id": result.data[0]['id'],
                "trade_no": trade_no,
                "student_name": student_name,
                "amount": amount
            }, ensure_ascii=False, indent=2)
        else:
            return json.dumps({
                "status": "error",
                "message": "入库失败"
            }, ensure_ascii=False, indent=2)
            
    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"入库失败: {str(e)}"
        }, ensure_ascii=False, indent=2)


# ============================================
# 工具3：导入系统缴费记录
# ============================================

@tool
def import_system_payment_records(
    file_path: str,
    academic_year: str = "2025-2026",
    semester: str = "秋"
) -> str:
    """
    导入云谷系统缴费记录（待对账）
    
    功能：
    1. 解析系统缴费Excel
    2. 入库到 pending_reconciliation 表
    3. 来源类型：system
    4. 状态：pending（待对账）
    
    Args:
        file_path: 系统缴费Excel文件路径
        academic_year: 学年
        semester: 学期
    
    Returns:
        导入结果统计
    """
    try:
        ctx = request_context.get() or new_context(method="import_system_payment_records")
        
        print(f"💻 导入系统缴费记录: {file_path}")
        
        # 读取Excel
        df = pd.read_excel(file_path)
        print(f"   读取到 {len(df)} 条记录")
        
        from storage.database.supabase_client import get_supabase_client
        client = get_supabase_client()
        
        success_count = 0
        error_count = 0
        
        for idx, row in df.iterrows():
            try:
                # 筛选系统缴费记录
                source_type = str(row.get('source_type', 'system'))
                if source_type != 'system':
                    continue
                
                # 生成凭证号
                voucher_no = row.get('voucher_no', '') or f"SYS{datetime.now().strftime('%Y%m%d')}{idx:06d}"
                
                # 处理日期字段
                payment_time = row.get('payment_time')
                if pd.notna(payment_time):
                    if hasattr(payment_time, 'to_pydatetime'):
                        payment_time = payment_time.to_pydatetime().isoformat()
                    else:
                        payment_time = str(payment_time)
                else:
                    payment_time = datetime.now().isoformat()
                
                record = {
                    'source_type': 'system',
                    'source_type_name': '云谷系统',
                    'student_name': str(row.get('student_name', '')),
                    'student_no': str(row.get('student_no', '')),
                    'class_name': str(row.get('class_name', '')),
                    'grade': str(row.get('grade', '')),
                    'amount': float(row.get('amount', 0)),
                    'payment_time': payment_time,
                    'fee_type': str(row.get('fee_type', '学费')),
                    'voucher_no': voucher_no,
                    'voucher_data': json.dumps({
                        'order_no': voucher_no,
                        'virtual_account': str(row.get('virtual_account', ''))
                    }),
                    'status': 'pending',
                    'academic_year': academic_year,
                    'semester': semester
                }
                
                result = client.table('pending_reconciliation').insert(record).execute()
                
                if result.data:
                    success_count += 1
                else:
                    error_count += 1
                    
            except Exception as e:
                print(f"   第{idx+1}行导入失败: {e}")
                error_count += 1
        
        return json.dumps({
            "status": "success",
            "message": "系统缴费记录导入完成",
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
# 工具4：录入POS机缴费
# ============================================

@tool
def record_pos_payment(
    student_name: str,
    amount: float,
    terminal_id: str,
    batch_no: int,
    trace_no: int,
    card_no_last4: str = "",
    student_no: str = "",
    class_name: str = "",
    grade: str = "",
    fee_type: str = "学费",
    operator: str = ""
) -> str:
    """
    录入POS机刷卡缴费记录
    
    功能：
    1. 记录POS机刷卡信息
    2. 入库到 pending_reconciliation 表
    3. 来源类型：pos
    4. 状态：pending（待对账）
    
    Args:
        student_name: 学生姓名
        amount: 缴费金额
        terminal_id: 终端号
        batch_no: 批次号
        trace_no: 流水号
        card_no_last4: 卡号后4位
        student_no: 学号
        class_name: 班级
        grade: 年级
        fee_type: 费用类型
        operator: 操作员
    
    Returns:
        入库结果
    """
    try:
        ctx = request_context.get() or new_context(method="record_pos_payment")
        
        print(f"💳 录入POS机缴费: {student_name} - ¥{amount}")
        
        from storage.database.supabase_client import get_supabase_client
        client = get_supabase_client()
        
        # 生成凭证号
        voucher_no = f"POS{datetime.now().strftime('%Y%m%d')}{trace_no}"
        
        record = {
            'source_type': 'pos',
            'source_type_name': 'POS刷卡',
            'student_name': student_name,
            'student_no': student_no,
            'class_name': class_name,
            'grade': grade,
            'amount': amount,
            'payment_time': datetime.now(),
            'fee_type': fee_type,
            'voucher_no': voucher_no,
            'voucher_data': json.dumps({
                'terminal_id': terminal_id,
                'batch_no': batch_no,
                'trace_no': trace_no,
                'card_no_last4': card_no_last4,
                'operator': operator
            }),
            'status': 'pending',
            'operator_name': operator,
            'academic_year': '2025-2026',
            'semester': '秋',
            'notes': 'POS机刷卡缴费，需核对小票'
        }
        
        result = client.table('pending_reconciliation').insert(record).execute()
        
        if result.data:
            return json.dumps({
                "status": "success",
                "message": "POS机缴费记录已入库，等待对账",
                "record_id": result.data[0]['id'],
                "voucher_no": voucher_no,
                "student_name": student_name,
                "amount": amount
            }, ensure_ascii=False, indent=2)
        else:
            return json.dumps({
                "status": "error",
                "message": "入库失败"
            }, ensure_ascii=False, indent=2)
            
    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"入库失败: {str(e)}"
        }, ensure_ascii=False, indent=2)


# ============================================
# 工具5：录入现金缴费
# ============================================

@tool
def record_cash_payment(
    student_name: str,
    amount: float,
    receipt_no: str = "",
    collector: str = "",
    student_no: str = "",
    class_name: str = "",
    grade: str = "",
    fee_type: str = "伙食费"
) -> str:
    """
    录入现金缴费记录
    
    功能：
    1. 记录现金缴费信息
    2. 入库到 pending_reconciliation 表
    3. 来源类型：cash
    4. 状态：pending（待对账）
    
    Args:
        student_name: 学生姓名
        amount: 缴费金额
        receipt_no: 收据号
        collector: 收款人
        student_no: 学号
        class_name: 班级
        grade: 年级
        fee_type: 费用类型
    
    Returns:
        入库结果
    """
    try:
        ctx = request_context.get() or new_context(method="record_cash_payment")
        
        print(f"💵 录入现金缴费: {student_name} - ¥{amount}")
        
        from storage.database.supabase_client import get_supabase_client
        client = get_supabase_client()
        
        # 生成凭证号
        if not receipt_no:
            receipt_no = f"CASH{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        record = {
            'source_type': 'cash',
            'source_type_name': '现金缴费',
            'student_name': student_name,
            'student_no': student_no,
            'class_name': class_name,
            'grade': grade,
            'amount': amount,
            'payment_time': datetime.now(),
            'fee_type': fee_type,
            'voucher_no': receipt_no,
            'voucher_data': json.dumps({
                'receipt_no': receipt_no,
                'collector': collector
            }),
            'status': 'pending',
            'operator_name': collector,
            'academic_year': '2025-2026',
            'semester': '秋',
            'notes': '现金缴费，已开具收据'
        }
        
        result = client.table('pending_reconciliation').insert(record).execute()
        
        if result.data:
            return json.dumps({
                "status": "success",
                "message": "现金缴费记录已入库，等待对账",
                "record_id": result.data[0]['id'],
                "receipt_no": receipt_no,
                "student_name": student_name,
                "amount": amount
            }, ensure_ascii=False, indent=2)
        else:
            return json.dumps({
                "status": "error",
                "message": "入库失败"
            }, ensure_ascii=False, indent=2)
            
    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"入库失败: {str(e)}"
        }, ensure_ascii=False, indent=2)


# ============================================
# 工具6：执行统一对账
# ============================================

@tool
def execute_reconciliation(
    academic_year: str = "2025-2026",
    semester: str = "秋",
    amount_tolerance: float = 0.01
) -> str:
    """
    执行统一对账（核心工具）
    
    对账逻辑：
    1. 以银行流水为基准
    2. 与待对账记录进行匹配（按学生姓名+金额）
    3. 匹配规则：
       - 学生姓名相同
       - 金额相同（允许误差）
       - 时间接近（可选）
    4. 输出对账结果：
       - 已匹配：银行流水与待对账记录对应
       - 银行有记录无：银行流水有，无对应缴费记录
       - 记录有银行无：有缴费记录，银行流水无
    5. 更新对账状态
    
    Args:
        academic_year: 学年
        semester: 学期
        amount_tolerance: 金额误差容忍度（默认0.01元）
    
    Returns:
        对账结果统计
    """
    try:
        ctx = request_context.get() or new_context(method="execute_reconciliation")
        
        print(f"🔄 执行统一对账: {academic_year} {semester}学期")
        
        from storage.database.supabase_client import get_supabase_client
        client = get_supabase_client()
        
        # 1. 获取银行流水（基准）
        bank_result = client.table('bank_statements')\
            .select('*')\
            .eq('academic_year', academic_year)\
            .eq('semester', semester)\
            .execute()
        
        bank_records = bank_result.data if bank_result.data else []
        print(f"   银行流水: {len(bank_records)} 条")
        
        # 2. 获取待对账记录
        pending_result = client.table('pending_reconciliation')\
            .select('*')\
            .eq('academic_year', academic_year)\
            .eq('semester', semester)\
            .eq('status', 'pending')\
            .execute()
        
        pending_records = pending_result.data if pending_result.data else []
        print(f"   待对账记录: {len(pending_records)} 条")
        
        # 3. 构建索引（按学生姓名）
        pending_by_name = {}
        for p in pending_records:
            name = p.get('student_name', '')
            if name not in pending_by_name:
                pending_by_name[name] = []
            pending_by_name[name].append(p)
        
        # 4. 执行对账
        matched_count = 0
        bank_no_record_count = 0
        amount_mismatch_count = 0
        
        reconciliation_results = []
        
        for bank in bank_records:
            student_name = bank.get('extracted_student_name', '')
            bank_amount = float(bank.get('amount', 0))
            
            if not student_name:
                # 无法识别学生姓名
                reconciliation_results.append({
                    'bank_statement_id': bank['id'],
                    'student_name': '',
                    'bank_amount': bank_amount,
                    'record_amount': 0,
                    'difference_amount': bank_amount,
                    'result_status': 'no_match',
                    'result_description': '银行备注无法识别学生姓名'
                })
                bank_no_record_count += 1
                continue
            
            # 查找匹配的待对账记录
            matched_pending = None
            if student_name in pending_by_name:
                for p in pending_by_name[student_name]:
                    p_amount = float(p.get('amount', 0))
                    # 金额匹配（允许误差）
                    if abs(bank_amount - p_amount) <= amount_tolerance:
                        matched_pending = p
                        break
                    elif abs(bank_amount - p_amount) <= bank_amount * 0.05:  # 5%误差
                        # 部分匹配
                        matched_pending = p
                        amount_mismatch_count += 1
                        break
            
            if matched_pending:
                # 匹配成功
                matched_count += 1
                
                # 更新银行流水状态
                client.table('bank_statements')\
                    .update({
                        'reconciliation_status': 'matched',
                        'matched_record_id': matched_pending['id']
                    })\
                    .eq('id', bank['id'])\
                    .execute()
                
                # 更新待对账记录状态
                client.table('pending_reconciliation')\
                    .update({
                        'status': 'matched',
                        'matched_bank_id': bank['id']
                    })\
                    .eq('id', matched_pending['id'])\
                    .execute()
                
                # 记录对账结果
                reconciliation_results.append({
                    'bank_statement_id': bank['id'],
                    'pending_record_id': matched_pending['id'],
                    'student_name': student_name,
                    'bank_amount': bank_amount,
                    'record_amount': float(matched_pending.get('amount', 0)),
                    'difference_amount': abs(bank_amount - float(matched_pending.get('amount', 0))),
                    'result_status': 'matched' if abs(bank_amount - float(matched_pending.get('amount', 0))) <= amount_tolerance else 'amount_mismatch',
                    'match_type': 'auto'
                })
                
                # 从待匹配列表中移除
                pending_by_name[student_name].remove(matched_pending)
            else:
                # 银行有，记录无
                bank_no_record_count += 1
                
                client.table('bank_statements')\
                    .update({'reconciliation_status': 'unmatched'})\
                    .eq('id', bank['id'])\
                    .execute()
                
                reconciliation_results.append({
                    'bank_statement_id': bank['id'],
                    'student_name': student_name,
                    'bank_amount': bank_amount,
                    'record_amount': 0,
                    'difference_amount': bank_amount,
                    'result_status': 'bank_only',
                    'result_description': f'银行有流水，无对应缴费记录（学生：{student_name}）'
                })
        
        # 5. 统计未匹配的待对账记录
        record_no_bank_count = 0
        for name, records in pending_by_name.items():
            for p in records:
                record_no_bank_count += 1
                
                client.table('pending_reconciliation')\
                    .update({'status': 'unmatched'})\
                    .eq('id', p['id'])\
                    .execute()
                
                reconciliation_results.append({
                    'pending_record_id': p['id'],
                    'student_name': name,
                    'bank_amount': 0,
                    'record_amount': float(p.get('amount', 0)),
                    'difference_amount': float(p.get('amount', 0)),
                    'result_status': 'record_only',
                    'result_description': f'有缴费记录，银行流水无对应（来源：{p.get("source_type_name")}）'
                })
        
        # 6. 入库对账结果
        if reconciliation_results:
            for r in reconciliation_results[:100]:  # 限制批量插入数量
                r['academic_year'] = academic_year
                r['semester'] = semester
                client.table('reconciliation_results').insert(r).execute()
        
        # 7. 返回结果
        result = {
            "status": "success",
            "message": "对账完成",
            "summary": {
                "银行流水总数": len(bank_records),
                "待对账记录总数": len(pending_records),
                "匹配成功": matched_count,
                "金额不符": amount_mismatch_count,
                "银行有记录无": bank_no_record_count,
                "记录有银行无": record_no_bank_count
            },
            "by_source": {},
            "action_required": []
        }
        
        # 按来源统计未匹配记录
        for p in pending_records:
            source = p.get('source_type_name', '未知')
            if source not in result["by_source"]:
                result["by_source"][source] = {"total": 0, "matched": 0, "unmatched": 0}
            result["by_source"][source]["total"] += 1
        
        # 处理建议
        if bank_no_record_count > 0:
            result["action_required"].append(f"有{bank_no_record_count}条银行流水无对应缴费记录，需核实是否漏录")
        if record_no_bank_count > 0:
            result["action_required"].append(f"有{record_no_bank_count}条缴费记录银行无流水，需核实到账情况")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return json.dumps({
            "status": "error",
            "message": f"对账失败: {str(e)}"
        }, ensure_ascii=False, indent=2)


# ============================================
# 工具7：查询对账结果
# ============================================

@tool
def query_reconciliation_status(
    academic_year: str = "2025-2026",
    semester: str = "秋",
    status: str = ""
) -> str:
    """
    查询对账状态和结果
    
    Args:
        academic_year: 学年
        semester: 学期
        status: 筛选状态（pending/matched/unmatched，空则查全部）
    
    Returns:
        对账状态统计
    """
    try:
        ctx = request_context.get() or new_context(method="query_reconciliation_status")
        
        from storage.database.supabase_client import get_supabase_client
        client = get_supabase_client()
        
        # 查询银行流水状态
        bank_query = client.table('bank_statements')\
            .select('id, reconciliation_status, extracted_student_name, amount')\
            .eq('academic_year', academic_year)\
            .eq('semester', semester)
        
        if status:
            bank_query = bank_query.eq('reconciliation_status', status)
        
        bank_result = bank_query.execute()
        bank_records = bank_result.data if bank_result.data else []
        
        # 查询待对账记录状态
        pending_query = client.table('pending_reconciliation')\
            .select('id, status, source_type_name, student_name, amount')\
            .eq('academic_year', academic_year)\
            .eq('semester', semester)
        
        if status:
            pending_query = pending_query.eq('status', status)
        
        pending_result = pending_query.execute()
        pending_records = pending_result.data if pending_result.data else []
        
        # 统计
        bank_status = {"pending": 0, "matched": 0, "unmatched": 0}
        pending_status = {"pending": 0, "matched": 0, "unmatched": 0}
        by_source = {}
        
        for b in bank_records:
            s = b.get('reconciliation_status', 'pending')
            bank_status[s] = bank_status.get(s, 0) + 1
        
        for p in pending_records:
            s = p.get('status', 'pending')
            pending_status[s] = pending_status.get(s, 0) + 1
            
            source = p.get('source_type_name', '未知')
            if source not in by_source:
                by_source[source] = {"total": 0, "pending": 0, "matched": 0}
            by_source[source]["total"] += 1
            by_source[source][s] = by_source[source].get(s, 0) + 1
        
        return json.dumps({
            "status": "success",
            "academic_year": academic_year,
            "semester": semester,
            "bank_statements": {
                "total": len(bank_records),
                "by_status": bank_status
            },
            "pending_records": {
                "total": len(pending_records),
                "by_status": pending_status,
                "by_source": by_source
            }
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"查询失败: {str(e)}"
        }, ensure_ascii=False, indent=2)


# ============================================
# 工具8：导出对账报告
# ============================================

@tool
def export_reconciliation_report(
    academic_year: str = "2025-2026",
    semester: str = "秋"
) -> str:
    """
    导出对账报告（Excel格式）
    
    包含：
    1. 银行流水对账明细
    2. 待对账记录明细
    3. 异常记录清单
    
    Args:
        academic_year: 学年
        semester: 学期
    
    Returns:
        报告下载链接
    """
    try:
        ctx = request_context.get() or new_context(method="export_reconciliation_report")
        
        print(f"📄 导出对账报告: {academic_year} {semester}学期")
        
        from storage.database.supabase_client import get_supabase_client
        client = get_supabase_client()
        
        # 查询数据
        bank_result = client.table('bank_statements')\
            .select('*')\
            .eq('academic_year', academic_year)\
            .eq('semester', semester)\
            .execute()
        bank_records = bank_result.data if bank_result.data else []
        
        pending_result = client.table('pending_reconciliation')\
            .select('*')\
            .eq('academic_year', academic_year)\
            .eq('semester', semester)\
            .execute()
        pending_records = pending_result.data if pending_result.data else []
        
        # 创建Excel
        import tempfile
        temp_file = tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False)
        temp_path = temp_file.name
        
        with pd.ExcelWriter(temp_path, engine='openpyxl') as writer:
            # 银行流水明细
            df_bank = pd.DataFrame(bank_records)
            if not df_bank.empty:
                df_bank.to_excel(writer, sheet_name='银行流水', index=False)
            
            # 待对账记录明细
            df_pending = pd.DataFrame(pending_records)
            if not df_pending.empty:
                df_pending.to_excel(writer, sheet_name='待对账记录', index=False)
            
            # 异常记录
            unmatched_bank = [b for b in bank_records if b.get('reconciliation_status') == 'unmatched']
            unmatched_pending = [p for p in pending_records if p.get('status') == 'unmatched']
            
            df_unmatched = pd.DataFrame(unmatched_bank + unmatched_pending)
            if not df_unmatched.empty:
                df_unmatched.to_excel(writer, sheet_name='异常记录', index=False)
        
        # 上传到对象存储
        from storage.s3.s3_storage import S3SyncStorage
        storage = S3SyncStorage()
        
        filename = f"reconciliation_report_{academic_year}_{semester}.xlsx"
        upload_result = storage.upload_file(temp_path, filename)
        
        # 生成下载链接
        file_url = storage.generate_presigned_url(upload_result.get('key', filename), expires_in=86400)
        
        # 清理临时文件
        os.remove(temp_path)
        
        return json.dumps({
            "status": "success",
            "message": "对账报告已导出",
            "file_url": file_url,
            "filename": filename,
            "bank_records": len(bank_records),
            "pending_records": len(pending_records),
            "unmatched_count": len(unmatched_bank) + len(unmatched_pending)
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return json.dumps({
            "status": "error",
            "message": f"导出失败: {str(e)}"
        }, ensure_ascii=False, indent=2)
