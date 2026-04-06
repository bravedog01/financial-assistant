"""
发票审核工具集（增强版）
支持发票识别、规则验证、审核报告生成
支持URL、本地路径、base64编码的图片
"""
from langchain.tools import tool, ToolRuntime
from typing import Optional, Dict, Any, List, Union
from storage.database.supabase_client import get_supabase_client
from postgrest.exceptions import APIError
from cozeloop.decorator import observe
from coze_coding_dev_sdk import LLMClient
from coze_coding_utils.runtime_ctx.context import Context, new_context
from langchain_core.messages import HumanMessage, SystemMessage
import json
import os
import tempfile
import base64
import requests
from datetime import datetime
from pathlib import Path


def process_image_input(image_input: str) -> str:
    """
    处理各种格式的图片输入，返回可用的图片URL
    
    支持：
    - HTTP/HTTPS URL
    - 本地文件路径（转换为base64）
    - base64编码字符串（data:image/xxx;base64,xxx）
    - 纯base64字符串
    
    Args:
        image_input: 图片输入（URL/路径/base64）
    
    Returns:
        可用的图片URL（data URL或http URL）
    """
    print(f"🔍 处理图片输入: {image_input[:100]}...")
    
    # 1. 检查是否为HTTP/HTTPS URL
    if image_input.startswith('http://') or image_input.startswith('https://'):
        print(f"✅ 检测到网络URL")
        return image_input
    
    # 2. 检查是否为data URL (base64)
    if image_input.startswith('data:image/'):
        print(f"✅ 检测到data URL (base64)")
        return image_input
    
    # 3. 检查是否为本地文件路径
    possible_paths = [
        image_input,
        os.path.join(os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects"), image_input)
    ]
    
    for file_path in possible_paths:
        if os.path.exists(file_path):
            print(f"✅ 检测到本地文件: {file_path}")
            try:
                # 读取文件并转换为base64
                with open(file_path, 'rb') as f:
                    image_data = f.read()
                
                # 检测图片类型
                if image_data[:8] == b'\x89PNG\r\n\x1a\n':
                    mime_type = 'image/png'
                elif image_data[:2] == b'\xff\xd8':
                    mime_type = 'image/jpeg'
                elif image_data[:6] in (b'GIF87a', b'GIF89a'):
                    mime_type = 'image/gif'
                else:
                    mime_type = 'image/jpeg'  # 默认
                
                # 转换为base64
                base64_str = base64.b64encode(image_data).decode('utf-8')
                data_url = f"data:{mime_type};base64,{base64_str}"
                
                print(f"✅ 已转换为base64格式")
                return data_url
                
            except Exception as e:
                print(f"❌ 读取文件失败: {str(e)}")
                continue
    
    # 4. 尝试解码base64
    try:
        if len(image_input) > 100:
            decoded = base64.b64decode(image_input[:100], validate=True)
            print(f"✅ 检测到base64编码字符串")
            
            # 检测图片类型
            if decoded[:8] == b'\x89PNG\r\n\x1a\n':
                mime_type = 'image/png'
            elif decoded[:2] == b'\xff\xd8':
                mime_type = 'image/jpeg'
            else:
                mime_type = 'image/jpeg'
            
            return f"data:{mime_type};base64,{image_input}"
    except Exception as e:
        print(f"⚠️  base64解码失败: {str(e)}")
    
    return image_input


def _verify_invoice_rules_logic(
    invoice_data: Dict[str, Any],
    expense_type: str = "差旅费"
) -> str:
    """
    验证发票是否符合报销规则（内部逻辑函数，不使用@tool装饰）
    
    Args:
        invoice_data: 发票数据字典
        expense_type: 费用类型
    
    Returns:
        验证结果字符串
    """
    try:
        # 提取关键信息
        total_amount = invoice_data.get('total_amount', 0)
        issue_date_str = invoice_data.get('issue_date', '')
        city = invoice_data.get('city', '')
        invoice_type = invoice_data.get('invoice_type', '')
        
        # 解析日期
        try:
            issue_date = datetime.strptime(issue_date_str, '%Y-%m-%d')
        except:
            issue_date = datetime.now()
        
        # 验证规则
        validations = []
        warnings = []
        
        # 1. 检查发票日期（不能超过1年）
        days_diff = (datetime.now() - issue_date).days
        if days_diff > 365:
            validations.append(f"❌ 发票日期超过1年（{days_diff}天），无法报销")
        else:
            validations.append(f"✅ 发票日期有效（距今天{days_diff}天）")
        
        # 2. 检查城市和金额标准
        if city:
            # 查询城市分级
            city_info = _query_city_tier_logic(city)
            
            if city_info.get('status') == 'success':
                tier = city_info.get('tier', '三线')
                standards = city_info.get('standards', {})
                hotel_standard = standards.get('hotel', 250)
                meal_standard = standards.get('meal', 40)
                
                validations.append(f"✅ 城市：{city}（{tier}）")
                
                # 检查金额是否合理
                items = invoice_data.get('items', [])
                for item in items:
                    item_name = item.get('name', '')
                    item_amount = item.get('amount', 0)
                    
                    if '住宿' in item_name or '房' in item_name:
                        if item_amount > hotel_standard * 1.5:
                            warnings.append(f"⚠️ 住宿费{item_amount:.2f}元超过{tier}城市标准（{hotel_standard}元/天）")
                        else:
                            validations.append(f"✅ 住宿费符合标准")
                    
                    if '餐' in item_name or '饮食' in item_name:
                        if item_amount > meal_standard * 3:
                            warnings.append(f"⚠️ 餐费{item_amount:.2f}元可能超标")
        
        # 3. 检查发票类型
        if '专用发票' in invoice_type:
            validations.append(f"✅ 发票类型：增值税专用发票（可抵扣）")
        elif '普通发票' in invoice_type:
            validations.append(f"✅ 发票类型：增值税普通发票")
        else:
            validations.append(f"✅ 发票类型：{invoice_type}")
        
        # 4. 检查金额合理性
        if total_amount > 10000:
            warnings.append(f"⚠️ 单张发票金额较大（¥{total_amount:,.2f}），建议提供详细说明")
        
        # 生成报告
        result = "**验证结果**\n\n"
        result += "**通过项**\n"
        for v in validations:
            result += f"{v}\n"
        
        if warnings:
            result += "\n**警告项**\n"
            for w in warnings:
                result += f"{w}\n"
        
        # 总结
        if warnings:
            result += f"\n**审核意见**\n"
            result += "⚠️ 该发票存在部分问题，建议人工复核"
        else:
            result += f"\n**审核意见**\n"
            result += "✅ 该发票通过审核，可以报销"
        
        return result
        
    except Exception as e:
        return f"❌ 验证失败: {str(e)}"


def _query_city_tier_logic(city_name: str) -> Dict[str, Any]:
    """
    查询城市分级信息（内部逻辑函数，不使用@tool装饰）
    
    Args:
        city_name: 城市名称
    
    Returns:
        城市分级信息字典
    """
    # 城市分级数据（简化版）
    city_tiers = {
        # 一线城市
        '北京': {'tier': '一线', 'hotel_standard': 600, 'meal_standard': 100},
        '上海': {'tier': '一线', 'hotel_standard': 600, 'meal_standard': 100},
        '广州': {'tier': '一线', 'hotel_standard': 500, 'meal_standard': 80},
        '深圳': {'tier': '一线', 'hotel_standard': 500, 'meal_standard': 80},
        
        # 新一线城市
        '杭州': {'tier': '新一线', 'hotel_standard': 450, 'meal_standard': 70},
        '南京': {'tier': '新一线', 'hotel_standard': 400, 'meal_standard': 70},
        '成都': {'tier': '新一线', 'hotel_standard': 400, 'meal_standard': 60},
        '武汉': {'tier': '新一线', 'hotel_standard': 380, 'meal_standard': 60},
        '西安': {'tier': '新一线', 'hotel_standard': 350, 'meal_standard': 50},
        
        # 二线城市
        '长沙': {'tier': '二线', 'hotel_standard': 300, 'meal_standard': 50},
        '郑州': {'tier': '二线', 'hotel_standard': 280, 'meal_standard': 50},
        '青岛': {'tier': '二线', 'hotel_standard': 320, 'meal_standard': 55},
    }
    
    # 查询城市
    city_info = city_tiers.get(city_name)
    
    if city_info:
        return {
            "status": "success",
            "city": city_name,
            "tier": city_info['tier'],
            "standards": {
                "hotel": city_info['hotel_standard'],
                "meal": city_info['meal_standard']
            }
        }
    else:
        # 默认三线城市标准
        return {
            "status": "success",
            "city": city_name,
            "tier": "三线",
            "standards": {
                "hotel": 250,
                "meal": 40
            },
            "note": "该城市未在标准列表中，使用三线城市标准"
        }


# ============================================
# 1. 发票识别工具（增强版）
# ============================================

@tool
@observe
def recognize_single_invoice(
    image_url: str,
    runtime: ToolRuntime = None
) -> str:
    """
    识别单张发票图片，提取发票信息
    
    支持多种图片输入格式：
    - 网络URL（http/https）
    - 本地文件路径
    - base64编码字符串
    
    Args:
        image_url: 发票图片URL、本地路径或base64编码
    
    Returns:
        发票识别结果（JSON格式）
    """
    try:
        print(f"🔍 开始识别发票...")
        
        # 处理图片输入
        processed_url = process_image_input(image_url)
        
        print(f"📷 处理后的图片URL: {processed_url[:100]}...")
        
        # 检查是否成功处理
        if not processed_url.startswith(('http', 'data:image')):
            return "❌ 发票识别失败：当前文件路径格式不支持，请提供发票的网络URL、base64编码或可访问的本地路径。"
        
        # 使用多模态模型进行OCR识别
        ctx = runtime.context if runtime else new_context(method="recognize_invoice")
        llm_client = LLMClient(ctx=ctx)
        
        # 构建OCR提示词
        ocr_prompt = """请仔细识别这张发票图片，提取以下信息并以JSON格式返回：

1. 发票代码（invoice_code）
2. 发票号码（invoice_number）
3. 发票类型（invoice_type）：如增值税普通发票、增值税专用发票、电子发票等
4. 金额（amount）：不含税金额
5. 税额（tax_amount）
6. 价税合计（total_amount）：含税总金额
7. 销售方名称（seller_name）
8. 销售方税号（seller_tax_id）
9. 购买方名称（buyer_name）
10. 购买方税号（buyer_tax_id）
11. 开票日期（issue_date）：YYYY-MM-DD格式
12. 城市（city）：发票开具城市
13. 商品/服务名称（items）：商品或服务明细列表
14. 备注（remarks）

请确保：
- 所有金额字段提取为数字
- 日期格式统一为 YYYY-MM-DD
- 如果某些信息无法识别，请标注为 null
- 商品明细为数组格式

返回格式示例：
{
    "invoice_code": "1100...",
    "invoice_number": "12345678",
    "invoice_type": "增值税普通发票",
    "amount": 500.00,
    "tax_amount": 30.00,
    "total_amount": 530.00,
    "seller_name": "XX酒店",
    "seller_tax_id": "91110108...",
    "buyer_name": "XX公司",
    "buyer_tax_id": "91110108...",
    "issue_date": "2025-08-20",
    "city": "北京",
    "items": [
        {
            "name": "住宿费",
            "amount": 500.00,
            "tax_amount": 30.00
        }
    ],
    "remarks": ""
}"""
        
        messages = [
            SystemMessage(content="你是一位专业的OCR识别专家，擅长从发票图片中提取结构化信息。请仔细识别，确保数据准确性。"),
            HumanMessage(content=[
                {"type": "text", "text": ocr_prompt},
                {"type": "image_url", "image_url": {"url": processed_url}}
            ])
        ]
        
        # 使用视觉模型
        response = llm_client.invoke(
            messages=messages,
            model="doubao-seed-1-6-vision-250815",
            temperature=0.1
        )
        
        # 解析OCR结果
        try:
            content = response.content
            if isinstance(content, str):
                # 提取JSON部分
                start_idx = content.find('{')
                end_idx = content.rfind('}') + 1
                if start_idx != -1 and end_idx > start_idx:
                    json_str = content[start_idx:end_idx]
                    invoice_data = json.loads(json_str)
                else:
                    return "❌ OCR识别失败：无法从图片中提取结构化信息"
            else:
                return "❌ OCR识别失败：返回格式异常"
        except json.JSONDecodeError:
            return "❌ OCR识别失败：JSON解析错误"
        
        # 保存识别结果
        temp_dir = tempfile.gettempdir()
        result_file = os.path.join(temp_dir, f"invoice_result_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        
        with open(result_file, 'w', encoding='utf-8') as f:
            json.dump(invoice_data, f, ensure_ascii=False, indent=2)
        
        # 格式化返回结果
        result = "✅ 发票识别成功\n\n"
        result += "**发票信息**\n"
        result += f"- 发票代码：{invoice_data.get('invoice_code', '未识别')}\n"
        result += f"- 发票号码：{invoice_data.get('invoice_number', '未识别')}\n"
        result += f"- 发票类型：{invoice_data.get('invoice_type', '未识别')}\n"
        result += f"- 开票日期：{invoice_data.get('issue_date', '未识别')}\n"
        result += f"- 城市：{invoice_data.get('city', '未识别')}\n\n"
        
        result += "**金额信息**\n"
        amount = invoice_data.get('amount', 0)
        tax_amount = invoice_data.get('tax_amount', 0)
        total_amount = invoice_data.get('total_amount', 0)
        result += f"- 金额（不含税）：¥{amount:,.2f}\n"
        result += f"- 税额：¥{tax_amount:,.2f}\n"
        result += f"- 价税合计：¥{total_amount:,.2f}\n\n"
        
        result += "**销售方信息**\n"
        result += f"- 名称：{invoice_data.get('seller_name', '未识别')}\n"
        result += f"- 税号：{invoice_data.get('seller_tax_id', '未识别')}\n\n"
        
        # 商品明细
        items = invoice_data.get('items', [])
        if items:
            result += "**商品/服务明细**\n"
            for item in items:
                result += f"- {item.get('name', '未知')}: ¥{item.get('amount', 0):,.2f}\n"
        
        result += f"\n📁 识别结果已保存，可继续进行审核验证"
        
        return result
        
    except Exception as e:
        error_msg = f"❌ 发票识别失败: {str(e)}"
        print(error_msg)
        import traceback
        traceback.print_exc()
        return error_msg


# ============================================
# 2. 发票审核一体化工具（增强版）
# ============================================

@tool
@observe
def audit_invoice_from_image(
    image_url: str,
    expense_type: str = "差旅费",
    runtime: ToolRuntime = None
) -> str:
    """
    发票审核一体化流程：识别发票 → 提取信息 → 规则验证 → 生成报告
    
    支持多种图片输入格式：
    - 网络URL（http/https）
    - 本地文件路径
    - base64编码字符串
    
    Args:
        image_url: 发票图片URL、本地路径或base64编码
        expense_type: 费用类型（差旅费/招待费/办公费等）
    
    Returns:
        完整的审核报告
    """
    try:
        result = "🔍 我将对这张发票进行详细审核...\n\n"
        
        # 第一步：发票识别
        result += "## 第一步：发票识别\n\n"
        result += "→ 正在识别发票信息...\n\n"
        
        # 直接调用recognize_single_invoice的内部逻辑
        # 注意：这里不能直接调用@tool装饰的函数
        processed_url = process_image_input(image_url)
        
        if not processed_url.startswith(('http', 'data:image')):
            return "❌ 发票识别失败：当前文件路径格式不支持，请提供发票的网络URL、base64编码或可访问的本地路径。"
        
        # 使用多模态模型进行OCR识别
        ctx = runtime.context if runtime else new_context(method="audit_invoice")
        llm_client = LLMClient(ctx=ctx)
        
        ocr_prompt = """请仔细识别这张发票图片，提取以下信息并以JSON格式返回：

1. 发票代码（invoice_code）
2. 发票号码（invoice_number）
3. 发票类型（invoice_type）
4. 金额（amount）
5. 税额（tax_amount）
6. 价税合计（total_amount）
7. 销售方名称（seller_name）
8. 开票日期（issue_date）：YYYY-MM-DD格式
9. 城市（city）
10. 商品/服务明细（items）

请确保所有金额字段提取为数字，日期格式统一为 YYYY-MM-DD。"""
        
        messages = [
            SystemMessage(content="你是一位专业的OCR识别专家，擅长从发票图片中提取结构化信息。"),
            HumanMessage(content=[
                {"type": "text", "text": ocr_prompt},
                {"type": "image_url", "image_url": {"url": processed_url}}
            ])
        ]
        
        response = llm_client.invoke(
            messages=messages,
            model="doubao-seed-1-6-vision-250815",
            temperature=0.1
        )
        
        # 解析OCR结果
        content = response.content
        if isinstance(content, str):
            start_idx = content.find('{')
            end_idx = content.rfind('}') + 1
            if start_idx != -1 and end_idx > start_idx:
                json_str = content[start_idx:end_idx]
                invoice_data = json.loads(json_str)
            else:
                return "❌ 发票识别失败：无法从图片中提取结构化信息"
        else:
            return "❌ 发票识别失败：返回格式异常"
        
        # 格式化识别结果
        result += "**发票信息**\n"
        result += f"- 发票代码：{invoice_data.get('invoice_code', '未识别')}\n"
        result += f"- 发票号码：{invoice_data.get('invoice_number', '未识别')}\n"
        result += f"- 发票类型：{invoice_data.get('invoice_type', '未识别')}\n"
        result += f"- 开票日期：{invoice_data.get('issue_date', '未识别')}\n"
        result += f"- 城市：{invoice_data.get('city', '未识别')}\n\n"
        
        amount = invoice_data.get('amount', 0)
        tax_amount = invoice_data.get('tax_amount', 0)
        total_amount = invoice_data.get('total_amount', 0)
        
        result += "**金额信息**\n"
        result += f"- 金额（不含税）：¥{amount:,.2f}\n"
        result += f"- 税额：¥{tax_amount:,.2f}\n"
        result += f"- 价税合计：¥{total_amount:,.2f}\n\n"
        
        # 第二步：规则验证（调用内部逻辑函数）
        result += "## 第二步：规则验证\n\n"
        
        verification_result = _verify_invoice_rules_logic(invoice_data, expense_type)
        result += verification_result + "\n"
        
        return result
        
    except Exception as e:
        error_msg = f"❌ 发票审核失败: {str(e)}"
        print(error_msg)
        import traceback
        traceback.print_exc()
        return error_msg


# ============================================
# 3. 城市分级查询工具
# ============================================

@tool
@observe
def query_city_tier(
    city_name: str,
    runtime: ToolRuntime = None
) -> str:
    """
    查询城市分级信息
    
    Args:
        city_name: 城市名称
    
    Returns:
        城市分级信息（一线/新一线/二线/三线等）
    """
    try:
        result = _query_city_tier_logic(city_name)
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"查询失败: {str(e)}"
        }, ensure_ascii=False, indent=2)


# ============================================
# 4. 发票规则验证工具
# ============================================

@tool
@observe
def verify_invoice_rules(
    invoice_data: str,
    expense_type: str = "差旅费",
    runtime: ToolRuntime = None
) -> str:
    """
    验证发票是否符合报销规则
    
    Args:
        invoice_data: 发票数据（JSON字符串）
        expense_type: 费用类型
    
    Returns:
        验证结果
    """
    try:
        # 解析发票数据
        if isinstance(invoice_data, str):
            invoice = json.loads(invoice_data)
        else:
            invoice = invoice_data
        
        # 调用内部逻辑函数
        return _verify_invoice_rules_logic(invoice, expense_type)
        
    except Exception as e:
        return f"❌ 验证失败: {str(e)}"


# ============================================
# 5. 重复发票检查工具
# ============================================

@tool
@observe
def check_invoice_duplicate(
    invoice_code: str,
    invoice_number: str,
    runtime: ToolRuntime = None
) -> str:
    """
    检查发票是否重复报销
    
    Args:
        invoice_code: 发票代码
        invoice_number: 发票号码
    
    Returns:
        检查结果
    """
    try:
        client = get_supabase_client()
        
        # 查询数据库
        response = client.table('invoices').select('*')\
            .eq('invoice_code', invoice_code)\
            .eq('invoice_number', invoice_number)\
            .execute()
        
        if response.data:
            result = {
                "status": "duplicate",
                "message": "⚠️ 该发票已报销",
                "existing_record": response.data[0]
            }
        else:
            result = {
                "status": "ok",
                "message": "✅ 该发票未重复"
            }
        
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"检查失败: {str(e)}"
        }, ensure_ascii=False, indent=2)
