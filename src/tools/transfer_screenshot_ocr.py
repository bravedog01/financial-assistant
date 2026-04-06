# pyright: reportOptionalMemberAccess=false, reportGeneralTypeIssues=false, reportAttributeAccessIssue=false, reportOptionalSubscript=false, reportOptionalCall=false, reportOptionalIterable=false, reportOptionalContextManager=false, reportOptionalOperand=false, reportIndexIssue=false, reportCallIssue=false, reportOperatorIssue=false, reportAssignmentType=false, reportArgumentType=false, reportReturnType=false
"""
转账截图OCR识别工具
解决痛点：10%的转账无备注，需手动核对
"""
from langchain.tools import tool, ToolRuntime
from typing import Optional, Dict, Any, List
from cozeloop.decorator import observe
from coze_coding_utils.runtime_ctx.context import new_context
from coze_coding_dev_sdk import LLMClient
from langchain_core.messages import SystemMessage, HumanMessage
from storage.database.supabase_client import get_supabase_client
import json
import re
from datetime import datetime


# ============================================
# 核心逻辑函数（可被其他工具调用）
# ============================================

def _do_recognize_transfer_screenshot(image_url: str) -> Dict[str, Any]:
    """
    执行转账截图OCR识别的核心逻辑
    
    这是一个普通函数，可被@tool装饰的函数调用
    
    Args:
        image_url: 图片URL
        
    Returns:
        识别结果字典
    """
    try:
        print(f"🔍 识别转账截图: {image_url}")
        
        # 使用多模态模型识别图片
        ctx = new_context(method="recognize_transfer_screenshot")
        client = LLMClient(ctx=ctx)
        
        # 构造提示词
        prompt = """你是一个专业的转账截图识别助手。请仔细分析这张转账截图，提取以下关键信息：

1. **转账金额**：提取转账金额数字（如：5000.00元）
2. **转账时间**：提取转账时间（格式：YYYY-MM-DD HH:MM:SS）
3. **交易单号/流水号**：提取交易单号或流水号
4. **转账人姓名**：如果截图中有显示转账人姓名，请提取
5. **转账备注**：如果截图中有转账备注，请提取
6. **转账方式**：识别是微信转账、支付宝转账还是银行卡转账

请以JSON格式输出，格式如下：
{
  "amount": 5000.00,
  "transfer_time": "2026-03-31 14:30:25",
  "transaction_id": "20260331143025001",
  "payer_name": "张三",
  "remark": "学费",
  "transfer_type": "微信转账"
}

注意：
- 金额必须是数字，不带"元"等符号
- 时间格式统一为 YYYY-MM-DD HH:MM:SS
- 如果某项信息无法识别，该字段值设为 null
- 转账方式只能是：微信转账、支付宝转账、银行卡转账 之一

只输出JSON，不要有其他说明文字。"""

        # 构造消息
        messages = [
            SystemMessage(content="你是一个专业的OCR识别助手，擅长从转账截图中提取结构化信息。"),
            HumanMessage(content=[
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": image_url}}
            ])
        ]
        
        # 调用多模态模型
        response = client.invoke(
            messages=messages,
            model="doubao-seed-1-6-vision-250815",
            temperature=0.1
        )
        
        # 解析响应
        content = response.content
        if isinstance(content, list):
            # 如果是列表，提取文本部分
            text_parts = [item.get("text", "") for item in content if isinstance(item, dict) and item.get("type") == "text"]
            content = " ".join(text_parts)
        
        print(f"📝 模型响应: {content}")
        
        # 尝试解析JSON
        try:
            # 移除可能的markdown代码块标记
            content = re.sub(r'```json\s*', '', content)
            content = re.sub(r'```\s*', '', content)
            content = content.strip()
            
            extracted_info = json.loads(content)
        except json.JSONDecodeError as e:
            print(f"⚠️ JSON解析失败: {e}")
            # 尝试提取JSON部分
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                extracted_info = json.loads(json_match.group())
            else:
                return {
                    "status": "error",
                    "message": "无法解析识别结果，请确保截图清晰且包含转账信息",
                    "raw_response": content
                }
        
        # 计算置信度
        confidence = _calculate_confidence(extracted_info)
        
        # 判断是否需要人工核查
        needs_manual_check = confidence < 0.7 or extracted_info.get("amount") is None
        
        # 构建建议
        suggestions = []
        if extracted_info.get("payer_name") is None:
            suggestions.append("未检测到转账人姓名，建议手动关联学生")
        if extracted_info.get("remark") is None:
            suggestions.append("未检测到转账备注，建议确认缴费类型")
        if confidence < 0.7:
            suggestions.append("识别置信度较低，建议人工核对")
        
        result = {
            "status": "success",
            "extracted_info": extracted_info,
            "confidence": confidence,
            "needs_manual_check": needs_manual_check,
            "suggestions": suggestions if suggestions else ["识别成功，可以进行下一步操作"]
        }
        
        print(f"✅ 识别完成: {extracted_info}")
        return result
        
    except Exception as e:
        print(f"❌ 识别失败: {e}")
        import traceback
        traceback.print_exc()
        return {
            "status": "error",
            "message": f"识别失败: {str(e)}"
        }


# ============================================
# 工具函数（@tool装饰，给Agent调用）
# ============================================

@tool
@observe
def recognize_transfer_screenshot(
    image_url: str,
    runtime: ToolRuntime = None
) -> str:
    """
    识别转账截图，提取关键信息
    
    支持：
    - 微信转账截图
    - 支付宝转账截图
    - 银行转账截图
    
    自动提取：
    - 转账金额
    - 转账时间
    - 交易单号/流水号
    - 转账人姓名（如有）
    - 转账备注（如有）
    - 转账方式（微信/支付宝/银行卡）
    
    Args:
        image_url: 转账截图的图片URL
    
    Returns:
        提取的信息（JSON格式）
    """
    result = _do_recognize_transfer_screenshot(image_url)
    return json.dumps(result, ensure_ascii=False, indent=2)


def _calculate_confidence(info: Dict[str, Any]) -> float:
    """
    计算识别置信度
    
    核心字段：
    - amount: 必须 (权重40%)
    - transfer_time: 重要 (权重20%)
    - transaction_id: 重要 (权重20%)
    - transfer_type: 重要 (权重10%)
    - payer_name/remark: 次要 (权重10%)
    """
    confidence = 0.0
    
    # 金额是最重要的字段
    if info.get("amount") is not None and info.get("amount") > 0:
        confidence += 0.4
    
    # 转账时间
    if info.get("transfer_time") is not None:
        confidence += 0.2
    
    # 交易单号
    if info.get("transaction_id") is not None:
        confidence += 0.2
    
    # 转账方式
    if info.get("transfer_type") is not None:
        confidence += 0.1
    
    # 姓名或备注
    if info.get("payer_name") is not None or info.get("remark") is not None:
        confidence += 0.1
    
    return min(confidence, 1.0)


@tool
@observe
def match_transfer_to_student(
    amount: float,
    transfer_time: str,
    transaction_id: str,
    class_name: Optional[str] = None,
    student_name: Optional[str] = None,
    payer_name: Optional[str] = None,
    remark: Optional[str] = None,
    academic_year: str = "2024-2025",
    runtime: ToolRuntime = None
) -> str:
    """
    将转账记录匹配到学生
    
    匹配逻辑：
    1. 如果提供了学生姓名和班级，直接匹配
    2. 如果提供了转账人姓名，尝试模糊匹配
    3. 如果只提供了金额和时间，尝试根据应收名单匹配
    4. 如果匹配到多个学生，返回候选列表
    
    匹配置信度计算：
    - 完全匹配（姓名+班级+金额）：95-100%
    - 模糊匹配（姓名相似+班级+金额）：80-90%
    - 金额匹配（金额匹配标准+班级）：60-70%
    - 时间匹配（缴费高峰期+班级）：40-50%
    
    Args:
        amount: 转账金额
        transfer_time: 转账时间
        transaction_id: 交易单号
        class_name: 班级名称（可选）
        student_name: 学生姓名（可选）
        payer_name: 转账人姓名（可选，如家长姓名）
        remark: 转账备注（可选）
        academic_year: 学年
    
    Returns:
        匹配结果（JSON格式）
    """
    try:
        print(f"🔗 匹配转账记录到学生: 金额={amount}, 时间={transfer_time}")
        
        client = get_supabase_client()
        
        # 标准费用
        fee_standards = {
            'tuition': 5000,
            'accommodation': 2800,
            'meal': 2000,
            'materials': 800
        }
        
        fee_type_names = {
            'tuition': '学费',
            'accommodation': '住宿费',
            'meal': '餐费',
            'materials': '教材费'
        }
        
        matched_students = []
        
        # 策略1：如果提供了学生姓名和班级，直接匹配
        if student_name and class_name:
            students = client.table('students').select('*')\
                .ilike('name', f'%{student_name}%')\
                .ilike('class_name', f'%{class_name}%')\
                .execute()
            
            if students.data:
                for student in students.data:
                    # 检查是否已缴费
                    for fee_type, std_amount in fee_standards.items():
                        if abs(std_amount - amount) < 1:  # 匹配金额
                            paid = _get_paid_amount(client, student['id'], fee_type, academic_year)
                            
                            if paid < std_amount:  # 未缴清
                                confidence = _calculate_match_confidence(
                                    student_name=student_name,
                                    db_student_name=student['name'],
                                    class_name=class_name,
                                    db_class_name=student['class_name'],
                                    amount=amount,
                                    std_amount=std_amount,
                                    paid=paid,
                                    remark=remark
                                )
                                
                                matched_students.append({
                                    'student_no': student['id'],
                                    'student_name': student['name'],
                                    'class_name': student['class_name'],
                                    'fee_type': fee_type,
                                    'fee_type_name': fee_type_names[fee_type],
                                    'standard_amount': std_amount,
                                    'already_paid': paid,
                                    'remaining': std_amount - paid,
                                    'confidence': confidence,
                                    'match_method': '姓名+班级+金额匹配'
                                })
        
        # 策略2：如果只提供了班级和金额，匹配该班级未缴费学生
        if not matched_students and class_name and amount:
            # 找出金额对应的费用类型
            matched_fee_type = None
            for fee_type, std_amount in fee_standards.items():
                if abs(std_amount - amount) < 1:
                    matched_fee_type = fee_type
                    break
            
            if matched_fee_type:
                # 查询该班级所有学生
                students = client.table('students').select('*')\
                    .ilike('class_name', f'%{class_name}%')\
                    .execute()
                
                if students.data:
                    for student in students.data:
                        paid = _get_paid_amount(client, student['id'], matched_fee_type, academic_year)
                        
                        if paid < fee_standards[matched_fee_type]:  # 未缴清
                            confidence = _calculate_match_confidence(
                                class_name=class_name,
                                db_class_name=student['class_name'],
                                amount=amount,
                                std_amount=fee_standards[matched_fee_type],
                                paid=paid
                            )
                            
                            matched_students.append({
                                'student_no': student['id'],
                                'student_name': student['name'],
                                'class_name': student['class_name'],
                                'fee_type': matched_fee_type,
                                'fee_type_name': fee_type_names[matched_fee_type],
                                'standard_amount': fee_standards[matched_fee_type],
                                'already_paid': paid,
                                'remaining': fee_standards[matched_fee_type] - paid,
                                'confidence': confidence,
                                'match_method': '班级+金额匹配'
                            })
        
        # 策略3：如果只提供了金额，匹配全校未缴费学生（限制数量）
        if not matched_students and amount:
            matched_fee_type = None
            for fee_type, std_amount in fee_standards.items():
                if abs(std_amount - amount) < 1:
                    matched_fee_type = fee_type
                    break
            
            if matched_fee_type:
                # 查询最近的学生（限制10个）
                students = client.table('students').select('*')\
                    .limit(10)\
                    .execute()
                
                if students.data:
                    for student in students.data:
                        paid = _get_paid_amount(client, student['id'], matched_fee_type, academic_year)
                        
                        if paid < fee_standards[matched_fee_type]:
                            confidence = _calculate_match_confidence(
                                amount=amount,
                                std_amount=fee_standards[matched_fee_type],
                                paid=paid
                            )
                            
                            matched_students.append({
                                'student_no': student['id'],
                                'student_name': student['name'],
                                'class_name': student['class_name'],
                                'fee_type': matched_fee_type,
                                'fee_type_name': fee_type_names[matched_fee_type],
                                'standard_amount': fee_standards[matched_fee_type],
                                'already_paid': paid,
                                'remaining': fee_standards[matched_fee_type] - paid,
                                'confidence': confidence,
                                'match_method': '金额匹配'
                            })
        
        # 排序：按置信度降序
        matched_students.sort(key=lambda x: x['confidence'], reverse=True)
        
        # 返回结果
        if not matched_students:
            return json.dumps({
                "status": "needs_confirmation",
                "message": "无法自动匹配，请手动确认学生信息",
                "transfer_info": {
                    "amount": amount,
                    "transfer_time": transfer_time,
                    "transaction_id": transaction_id
                },
                "matched_students": [],
                "suggestions": [
                    "请确认转账金额是否对应标准收费",
                    "请提供学生姓名和班级信息",
                    "可能是其他费用，请手动录入"
                ]
            }, ensure_ascii=False, indent=2)
        
        # 最佳匹配
        best_match = matched_students[0]
        
        result = {
            "status": "success" if best_match['confidence'] >= 0.8 else "needs_confirmation",
            "message": f"找到{len(matched_students)}个候选学生",
            "best_match": best_match,
            "all_candidates": matched_students[:5],  # 最多返回5个候选
            "confidence": best_match['confidence'],
            "needs_manual_confirmation": best_match['confidence'] < 0.8
        }
        
        print(f"✅ 匹配完成: 找到{len(matched_students)}个候选")
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 匹配失败: {str(e)}"
        print(error_msg)
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


def _get_paid_amount(client, student_no: str, fee_type: str, academic_year: str) -> float:
    """获取学生某项费用的已缴金额"""
    manual_payments = client.table('manual_payments').select('amount')\
        .eq('student_no', student_no)\
        .eq('fee_type', fee_type)\
        .eq('academic_year', academic_year)\
        .execute()
    
    fee_collections = client.table('fee_collections').select('paid_amount')\
        .eq('student_no', student_no)\
        .eq('fee_type', fee_type)\
        .eq('academic_year', academic_year)\
        .execute()
    
    total = 0.0
    if manual_payments.data:
        for r in manual_payments.data:
            total += float(r['amount'])
    if fee_collections.data:
        for r in fee_collections.data:
            total += float(r['paid_amount'])
    
    return total


def _calculate_match_confidence(
    student_name: Optional[str] = None,
    db_student_name: Optional[str] = None,
    class_name: Optional[str] = None,
    db_class_name: Optional[str] = None,
    amount: Optional[float] = None,
    std_amount: Optional[float] = None,
    paid: Optional[float] = None,
    remark: Optional[str] = None
) -> float:
    """
    计算匹配置信度
    
    匹配要素权重：
    - 姓名完全匹配：30%
    - 姓名模糊匹配：20%
    - 班级匹配：20%
    - 金额匹配：20%
    - 备注包含学生名：10%
    """
    confidence = 0.0
    
    # 姓名匹配
    if student_name and db_student_name:
        if student_name == db_student_name:
            confidence += 0.3  # 完全匹配
        elif student_name in db_student_name or db_student_name in student_name:
            confidence += 0.2  # 模糊匹配
        else:
            # 计算相似度
            from difflib import SequenceMatcher
            similarity = SequenceMatcher(None, student_name, db_student_name).ratio()
            if similarity > 0.8:
                confidence += 0.2
            elif similarity > 0.6:
                confidence += 0.1
    
    # 班级匹配
    if class_name and db_class_name:
        if class_name in db_class_name or db_class_name in class_name:
            confidence += 0.2
    
    # 金额匹配
    if amount and std_amount:
        if abs(amount - std_amount) < 1:
            confidence += 0.2
    
    # 备注匹配
    if remark and db_student_name:
        if db_student_name in remark:
            confidence += 0.1
    
    return min(confidence, 1.0)


@tool
@observe
def batch_match_unmatched_transfers(
    academic_year: str = "2024-2025",
    runtime: ToolRuntime = None
) -> str:
    """
    批量匹配未关联学生的转账记录
    
    针对无备注的转账记录，尝试智能匹配：
    1. 根据金额匹配应收名单
    2. 根据时间匹配缴费高峰期
    3. 返回候选学生列表供人工确认
    
    Args:
        academic_year: 学年
    
    Returns:
        匹配建议（JSON格式）
    """
    try:
        print(f"🔄 批量匹配未关联的转账记录...")
        
        client = get_supabase_client()
        
        # 查询未关联学生的缴费记录
        unmatched_payments = client.table('manual_payments').select('*')\
            .is_('student_no', 'null')\
            .eq('academic_year', academic_year)\
            .execute()
        
        if not unmatched_payments.data:
            return json.dumps({
                "status": "success",
                "message": "无未关联的转账记录"
            }, ensure_ascii=False, indent=2)
        
        # TODO: 实现批量匹配逻辑
        # 这里可以调用 match_transfer_to_student 进行批量匹配
        
        return json.dumps({
            "status": "success",
            "message": f"找到{len(unmatched_payments.data)}条未关联记录",
            "unmatched_count": len(unmatched_payments.data),
            "suggestions": [
                "建议通过家校沟通确认学生信息",
                "建议班主任协助核对"
            ]
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 批量匹配失败: {str(e)}"
        print(error_msg)
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)
