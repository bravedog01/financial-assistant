# pyright: reportOptionalMemberAccess=false, reportGeneralTypeIssues=false, reportAttributeAccessIssue=false, reportOptionalSubscript=false, reportOptionalCall=false, reportOptionalIterable=false, reportOptionalContextManager=false, reportOptionalOperand=false, reportIndexIssue=false, reportCallIssue=false, reportOperatorIssue=false, reportAssignmentType=false, reportArgumentType=false, reportReturnType=false
"""
发票报销一体化工具
提供从图片到报销的完整流程
"""
from langchain.tools import tool, ToolRuntime
from typing import Optional, Dict, Any
from storage.database.supabase_client import get_supabase_client
from postgrest.exceptions import APIError
from cozeloop.decorator import observe
from datetime import datetime
from coze_coding_dev_sdk import LLMClient
from coze_coding_utils.runtime_ctx.context import Context, new_context
from langchain_core.messages import HumanMessage, SystemMessage
import json
import re
import os
import requests
from pathlib import Path
import tempfile


def check_and_compress_image(image_url: str, max_size_mb: float = 9.5) -> str:
    """
    检查图片大小并压缩（如果需要）
    支持自动下载并压缩网络图片
    
    Args:
        image_url: 图片URL或本地路径
        max_size_mb: 最大大小（MB），默认9.5MB（留0.5MB余量）
    
    Returns:
        可用的图片路径（压缩后的或原始的）
    """
    # 判断是网络URL还是本地路径
    if image_url.startswith('http://') or image_url.startswith('https://'):
        # 网络URL - 需要先下载检查大小
        try:
            print(f"🔍 检查网络图片: {image_url[:50]}...")
            response = requests.head(image_url, timeout=5, allow_redirects=True)
            content_length = int(response.headers.get('content-length', 0))
            size_mb = content_length / (1024 * 1024)
            
            print(f"   图片大小: {size_mb:.2f} MB")
            
            if size_mb > max_size_mb:
                # 自动下载并压缩
                print(f"⚠️  图片过大 ({size_mb:.2f}MB > {max_size_mb}MB)")
                print(f"📥 正在自动下载并压缩...")
                
                try:
                    # 下载图片
                    img_response = requests.get(image_url, timeout=30)
                    img_response.raise_for_status()
                    
                    # 保存到临时文件
                    temp_dir = tempfile.gettempdir()
                    temp_file = os.path.join(temp_dir, "downloaded_invoice.jpg")
                    
                    with open(temp_file, 'wb') as f:
                        f.write(img_response.content)
                    
                    print(f"✅ 下载完成")
                    
                    # 压缩
                    compressed_path = os.path.join(temp_dir, "compressed_invoice.jpg")
                    
                    from utils.image_compressor import compress_image_pil
                    success, message = compress_image_pil(
                        temp_file,
                        compressed_path,
                        max_size_mb=max_size_mb,
                        max_width=2048,
                        max_height=2048
                    )
                    
                    if success:
                        print(f"✅ {message}")
                        print(f"📁 使用压缩后的图片: {compressed_path}")
                        
                        # 清理原文件
                        try:
                            os.remove(temp_file)
                        except:
                            pass
                        
                        return compressed_path
                    else:
                        return f"❌ 图片压缩失败: {message}\n\n请尝试：\n1. 手动下载图片\n2. 使用本地路径重新识别\n3. 或运行: python scripts/fix_image_size.py"
                        
                except Exception as e:
                    return f"❌ 自动处理失败: {str(e)}\n\n请手动处理：\n1. 运行: python scripts/fix_image_size.py\n2. 输入图片URL\n3. 使用压缩后的图片"
            
            print(f"✅ 图片大小正常，直接下载处理")
            
            # 大小正常，仍然下载到本地以便处理
            try:
                img_response = requests.get(image_url, timeout=30)
                img_response.raise_for_status()
                
                temp_dir = tempfile.gettempdir()
                temp_file = os.path.join(temp_dir, "downloaded_invoice.jpg")
                
                with open(temp_file, 'wb') as f:
                    f.write(img_response.content)
                
                print(f"✅ 图片已下载: {temp_file}")
                return temp_file
                
            except Exception as e:
                print(f"⚠️  下载失败: {e}，使用原URL")
                return image_url
            
        except Exception as e:
            print(f"⚠️  无法检查图片大小: {e}，尝试直接下载")
            
            # 尝试直接下载
            try:
                img_response = requests.get(image_url, timeout=30)
                img_response.raise_for_status()
                
                temp_dir = tempfile.gettempdir()
                temp_file = os.path.join(temp_dir, "downloaded_invoice.jpg")
                
                with open(temp_file, 'wb') as f:
                    f.write(img_response.content)
                
                size_mb = os.path.getsize(temp_file) / (1024 * 1024)
                print(f"✅ 图片已下载，大小: {size_mb:.2f} MB")
                
                if size_mb > max_size_mb:
                    # 需要压缩
                    print(f"⚠️  图片过大，开始压缩...")
                    
                    compressed_path = os.path.join(temp_dir, "compressed_invoice.jpg")
                    
                    from utils.image_compressor import compress_image_pil
                    success, message = compress_image_pil(
                        temp_file,
                        compressed_path,
                        max_size_mb=max_size_mb,
                        max_width=2048,
                        max_height=2048
                    )
                    
                    if success:
                        print(f"✅ {message}")
                        return compressed_path
                    else:
                        return f"❌ 图片压缩失败: {message}"
                else:
                    return temp_file
                    
            except Exception as e:
                return f"❌ 下载失败: {str(e)}"
    else:
        # 本地路径 - 检查并压缩
        if not os.path.exists(image_url):
            return f"❌ 图片文件不存在: {image_url}"
        
        size_mb = os.path.getsize(image_url) / (1024 * 1024)
        print(f"🔍 本地图片大小: {size_mb:.2f} MB")
        
        if size_mb <= max_size_mb:
            print(f"✅ 图片大小正常，无需压缩")
            return image_url
        
        # 需要压缩
        print(f"⚠️  图片过大 ({size_mb:.2f}MB > {max_size_mb}MB)，开始自动压缩...")
        
        try:
            from utils.image_compressor import compress_image_pil
            
            # 创建临时文件
            temp_dir = tempfile.gettempdir()
            compressed_path = os.path.join(temp_dir, f"compressed_{Path(image_url).name}")
            
            success, message = compress_image_pil(
                image_url,
                compressed_path,
                max_size_mb=max_size_mb,
                max_width=2048,
                max_height=2048
            )
            
            if success:
                print(f"✅ {message}")
                print(f"📁 压缩后路径: {compressed_path}")
                return compressed_path
            else:
                return f"❌ 图片压缩失败: {message}"
        except ImportError:
            return f"❌ 压缩工具未安装，请运行: pip install Pillow"
        except Exception as e:
            return f"❌ 压缩失败: {str(e)}"


@tool
@observe
def process_invoice_image(
    image_url: str,
    applicant: str,
    department: str,
    description: Optional[str] = None,
    budget_id: Optional[int] = None,
    runtime: ToolRuntime = None
) -> str:
    """
    发票报销一体化处理：图片识别 -> 发票验真 -> 提交报销
    
    Args:
        image_url: 发票图片URL
        applicant: 申请人姓名
        department: 所属部门
        description: 报销说明（可选，如不填则使用发票内容）
        budget_id: 关联预算ID（可选）
    
    Returns:
        完整的处理结果
    """
    try:
        result_lines = ["# 📄 发票报销处理流程\n"]
        
        # ==================== 第一步：检查并压缩图片 ====================
        result_lines.append("## 第一步：图片预处理\n")
        result_lines.append(f"📷 原始图片: {image_url}\n")
        
        # 检查图片大小并压缩（如果需要）
        processed_url = check_and_compress_image(image_url, max_size_mb=9.0)
        
        # 如果返回的是错误消息
        if processed_url.startswith('❌') or processed_url.startswith('⚠️'):
            return processed_url
        
        # 如果图片被压缩
        if processed_url != image_url:
            result_lines.append(f"✅ 图片已压缩: {processed_url}\n")
            actual_image_url = processed_url
        else:
            result_lines.append(f"✅ 图片大小正常，无需压缩\n")
            actual_image_url = image_url
        
        result_lines.append("\n")
        
        # ==================== 第二步：OCR识别 ====================
        result_lines.append("## 第二步：发票识别（OCR）\n")
        
        ctx = runtime.context if runtime else new_context(method="process_invoice_image")
        llm_client = LLMClient(ctx=ctx)
        
        ocr_prompt = """请识别这张发票图片，提取以下信息并以JSON格式返回：

1. 发票代码（invoice_code）
2. 发票号码（invoice_number）
3. 发票类型（invoice_type）
4. 金额（amount，不含税金额，纯数字）
5. 税额（tax_amount，纯数字）
6. 销售方名称（seller_name）
7. 购买方名称（buyer_name）
8. 开票日期（issue_date，YYYY-MM-DD格式）
9. 价税合计（total_amount，纯数字）
10. 发票用途/备注（remarks）

重要：
- 所有金额字段必须是纯数字，不要包含货币符号
- 日期格式统一为 YYYY-MM-DD
- 如果某些信息无法识别，请标注为 null

返回格式示例：
{
    "invoice_code": "1100191020",
    "invoice_number": "12345678",
    "invoice_type": "增值税普通发票",
    "amount": 1000.00,
    "tax_amount": 60.00,
    "total_amount": 1060.00,
    "seller_name": "北京科技有限公司",
    "buyer_name": "XXX大学",
    "issue_date": "2024-01-15",
    "remarks": "会议服务费"
}"""
        
        messages = [
            SystemMessage(content="你是一位专业的OCR识别专家，擅长从发票图片中准确提取结构化信息。请严格按照JSON格式返回，不要添加任何额外说明。"),
            HumanMessage(content=[
                {"type": "text", "text": ocr_prompt},
                {"type": "image_url", "image_url": {"url": actual_image_url}}
            ])
        ]
        
        # 使用视觉模型
        ocr_response = llm_client.invoke(
            messages=messages,
            model="doubao-seed-1-6-vision-250815",
            temperature=0.1
        )
        
        # 解析OCR结果
        ocr_result = None
        try:
            content = ocr_response.content
            if isinstance(content, str):
                # 提取JSON部分
                start_idx = content.find('{')
                end_idx = content.rfind('}') + 1
                if start_idx != -1 and end_idx > start_idx:
                    json_str = content[start_idx:end_idx]
                    ocr_result = json.loads(json_str)
        except json.JSONDecodeError as e:
            return f"❌ OCR识别失败：无法解析识别结果\n\n错误信息：{str(e)}"
        
        if not ocr_result:
            return "❌ OCR识别失败：无法从图片中提取发票信息，请确保图片清晰且包含完整发票内容"
        
        # 显示识别结果
        result_lines.append("✅ **识别成功**\n")
        result_lines.append(f"- 发票代码：{ocr_result.get('invoice_code', '未识别')}")
        result_lines.append(f"- 发票号码：{ocr_result.get('invoice_number', '未识别')}")
        result_lines.append(f"- 发票类型：{ocr_result.get('invoice_type', '未识别')}")
        result_lines.append(f"- 不含税金额：¥{ocr_result.get('amount', 0):,.2f}")
        result_lines.append(f"- 税额：¥{ocr_result.get('tax_amount', 0):,.2f}")
        result_lines.append(f"- 价税合计：¥{ocr_result.get('total_amount', 0):,.2f}")
        result_lines.append(f"- 销售方：{ocr_result.get('seller_name', '未识别')}")
        result_lines.append(f"- 开票日期：{ocr_result.get('issue_date', '未识别')}")
        
        # 检查必要字段
        required_fields = ['invoice_code', 'invoice_number', 'amount']
        missing_fields = [f for f in required_fields if not ocr_result.get(f)]
        
        if missing_fields:
            result_lines.append(f"\n⚠️ **警告**：以下必要字段未能识别：{', '.join(missing_fields)}")
            return "\n".join(result_lines)
        
        # ==================== 第二步：发票验真 ====================
        result_lines.append("\n## 第二步：发票验真\n")
        
        # 构建验真分析
        verification_prompt = f"""请分析以下发票信息的真实性和合规性：

发票代码：{ocr_result.get('invoice_code')}
发票号码：{ocr_result.get('invoice_number')}
发票类型：{ocr_result.get('invoice_type')}
不含税金额：{ocr_result.get('amount')}
税额：{ocr_result.get('tax_amount')}
税率：{(ocr_result.get('tax_amount', 0) / ocr_result.get('amount', 1) * 100) if ocr_result.get('amount', 0) > 0 else 0:.1f}%
销售方：{ocr_result.get('seller_name')}
购买方：{ocr_result.get('buyer_name')}
开票日期：{ocr_result.get('issue_date')}

请从以下维度进行分析：
1. **格式规范性**：发票代码和号码格式是否符合国家规范
2. **类型合法性**：发票类型是否常见和合法
3. **金额合理性**：税额计算是否正确，税率是否在合理范围（3%-13%）
4. **信息完整性**：销售方、购买方信息是否完整
5. **日期合理性**：开票日期是否在合理范围内
6. **风险提示**：是否存在可能的重复报销风险

返回JSON格式：
{{
    "is_valid": true/false,
    "confidence": 0.0-1.0,
    "risk_level": "low/medium/high",
    "analysis": "详细分析说明",
    "suggestions": "建议（如有问题）",
    "tax_rate_check": "税率是否合理",
    "format_check": "格式是否规范"
}}"""
        
        verify_messages = [
            SystemMessage(content="你是一位专业的财务审核专家，擅长发票验真和合规审核。请严格按照JSON格式返回分析结果。"),
            HumanMessage(content=verification_prompt)
        ]
        
        verify_response = llm_client.invoke(messages=verify_messages, temperature=0.3)
        
        # 解析验真结果
        verify_result = None
        try:
            content = verify_response.content
            if isinstance(content, str):
                start_idx = content.find('{')
                end_idx = content.rfind('}') + 1
                if start_idx != -1 and end_idx > start_idx:
                    json_str = content[start_idx:end_idx]
                    verify_result = json.loads(json_str)
        except json.JSONDecodeError:
            verify_result = {
                "is_valid": False,
                "confidence": 0.5,
                "risk_level": "unknown",
                "analysis": "验真分析失败，建议人工审核"
            }
        
        # 保存发票到数据库
        client = get_supabase_client()
        
        invoice_data = {
            'invoice_code': ocr_result.get('invoice_code'),
            'invoice_number': ocr_result.get('invoice_number'),
            'invoice_type': ocr_result.get('invoice_type', '未知'),
            'amount': float(ocr_result.get('amount', 0)),
            'tax_amount': float(ocr_result.get('tax_amount', 0)),
            'seller_name': ocr_result.get('seller_name', ''),
            'issue_date': ocr_result.get('issue_date', datetime.now().strftime('%Y-%m-%d')),
            'is_verified': verify_result.get('is_valid', False),
            'verification_result': json.dumps(verify_result, ensure_ascii=False)
        }
        
        insert_response = client.table('invoices').insert(invoice_data).execute()
        invoice_id = insert_response.data[0]['id'] if insert_response.data else None
        
        # 显示验真结果
        is_valid = verify_result.get('is_valid', False)
        status_icon = "✅" if is_valid else "⚠️"
        
        result_lines.append(f"{status_icon} **验真{'通过' if is_valid else '未通过'}**\n")
        result_lines.append(f"- 置信度：{verify_result.get('confidence', 0) * 100:.1f}%")
        result_lines.append(f"- 风险等级：{verify_result.get('risk_level', 'unknown').upper()}")
        result_lines.append(f"- 格式检查：{verify_result.get('format_check', '未检查')}")
        result_lines.append(f"- 税率检查：{verify_result.get('tax_rate_check', '未检查')}")
        result_lines.append(f"\n**分析说明**：{verify_result.get('analysis', '无')}")
        
        if verify_result.get('suggestions'):
            result_lines.append(f"\n**建议**：{verify_result['suggestions']}")
        
        if invoice_id:
            result_lines.append(f"\n发票已录入系统，编号：{invoice_id}")
        
        # ==================== 第三步：检查预算 ====================
        result_lines.append("\n## 第三步：预算检查\n")
        
        reimbursement_amount = float(ocr_result.get('total_amount', ocr_result.get('amount', 0)))
        
        if budget_id:
            budget_response = client.table('budgets').select('*').eq('id', budget_id).maybe_single().execute()
            
            if budget_response:
                budget_data = budget_response.data
                budget_amount = float(budget_data['budget_amount'])
                used_amount = float(budget_data['used_amount'])
                remaining = budget_amount - used_amount
                
                result_lines.append(f"**预算信息**：{budget_data['department']} - {budget_data['category']}")
                result_lines.append(f"- 预算总额：¥{budget_amount:,.2f}")
                result_lines.append(f"- 已使用：¥{used_amount:,.2f}")
                result_lines.append(f"- 剩余预算：¥{remaining:,.2f}")
                
                if reimbursement_amount > remaining:
                    result_lines.append(f"\n❌ **预算不足**：报销金额 ¥{reimbursement_amount:,.2f} 超过剩余预算 ¥{remaining:,.2f}")
                    return "\n".join(result_lines)
                else:
                    result_lines.append(f"\n✅ **预算充足**：可报销金额 ¥{reimbursement_amount:,.2f}")
        else:
            result_lines.append("⚠️ 未指定预算项目，跳过预算检查")
        
        # ==================== 第四步：提交报销 ====================
        result_lines.append("\n## 第四步：提交报销申请\n")
        
        # 使用发票备注作为报销说明，或使用用户提供的说明
        reimbursement_desc = description or f"{ocr_result.get('remarks', '发票报销')} - {ocr_result.get('seller_name', '')}"
        
        reimbursement_data = {
            'applicant': applicant,
            'department': department,
            'amount': reimbursement_amount,
            'description': reimbursement_desc,
            'status': 'pending'
        }
        
        if budget_id:
            reimbursement_data['budget_id'] = budget_id
        
        reimb_response = client.table('reimbursements').insert(reimbursement_data).execute()
        
        if reimb_response.data:
            record = reimb_response.data[0]
            result_lines.append("✅ **报销申请提交成功**\n")
            result_lines.append(f"- **申请编号**：{record['id']}")
            result_lines.append(f"- **申请人**：{applicant}")
            result_lines.append(f"- **部门**：{department}")
            result_lines.append(f"- **报销金额**：¥{reimbursement_amount:,.2f}")
            result_lines.append(f"- **报销说明**：{reimbursement_desc}")
            result_lines.append(f"- **状态**：⏳ 待审核")
            
            if budget_id:
                result_lines.append(f"- **关联预算**：{budget_data['department']} - {budget_data['category']}")
        else:
            result_lines.append("❌ 报销申请提交失败")
        
        # ==================== 汇总信息 ====================
        result_lines.append("\n---")
        result_lines.append("\n### 📋 处理汇总")
        result_lines.append(f"\n| 步骤 | 状态 | 说明 |")
        result_lines.append(f"|------|------|------|")
        result_lines.append(f"| OCR识别 | ✅ 成功 | 识别出发票信息 |")
        result_lines.append(f"| 发票验真 | {'✅ 通过' if is_valid else '⚠️ 需人工审核'} | 风险等级：{verify_result.get('risk_level', 'unknown').upper()} |")
        result_lines.append(f"| 预算检查 | {'✅ 通过' if budget_id else '⏭️ 跳过'} | {'预算充足' if budget_id else '未指定预算'} |")
        result_lines.append(f"| 报销提交 | ✅ 成功 | 申请编号：{record['id']} |")
        
        result_lines.append("\n### 📌 下一步操作")
        result_lines.append("\n1. 等待财务人员审核")
        result_lines.append("2. 审核通过后，系统将自动更新预算使用金额")
        result_lines.append("3. 支付完成后，报销流程结束")
        
        # 如果验真未通过，添加提醒
        if not is_valid:
            result_lines.append("\n⚠️ **注意**：此发票验真未通过，建议财务人员重点审核")
        
        return "\n".join(result_lines)
        
    except APIError as e:
        return f"❌ 处理失败（数据库错误）：{e.message}"
    except Exception as e:
        return f"❌ 处理失败：{str(e)}"


@tool
@observe
def quick_verify_invoice_image(
    image_url: str,
    runtime: ToolRuntime = None
) -> str:
    """
    快速发票识别和验真（仅识别+验真，不提交报销）
    
    Args:
        image_url: 发票图片URL
    
    Returns:
        识别和验真结果
    """
    try:
        ctx = runtime.context if runtime else new_context(method="quick_verify_invoice_image")
        llm_client = LLMClient(ctx=ctx)
        
        # 第一步：OCR识别
        ocr_prompt = """请识别这张发票图片，提取以下信息并以JSON格式返回：

1. 发票代码（invoice_code）
2. 发票号码（invoice_number）
3. 发票类型（invoice_type）
4. 金额（amount，不含税金额，纯数字）
5. 税额（tax_amount，纯数字）
6. 销售方名称（seller_name）
7. 开票日期（issue_date，YYYY-MM-DD格式）

返回格式：
{
    "invoice_code": "...",
    "invoice_number": "...",
    "invoice_type": "...",
    "amount": 0.00,
    "tax_amount": 0.00,
    "seller_name": "...",
    "issue_date": "YYYY-MM-DD"
}"""
        
        messages = [
            SystemMessage(content="你是专业的发票识别助手。"),
            HumanMessage(content=[
                {"type": "text", "text": ocr_prompt},
                {"type": "image_url", "image_url": {"url": image_url}}
            ])
        ]
        
        ocr_response = llm_client.invoke(
            messages=messages,
            model="doubao-seed-1-6-vision-250815",
            temperature=0.1
        )
        
        # 解析结果
        ocr_result = None
        try:
            content = ocr_response.content
            if isinstance(content, str):
                start_idx = content.find('{')
                end_idx = content.rfind('}') + 1
                if start_idx != -1 and end_idx > start_idx:
                    ocr_result = json.loads(content[start_idx:end_idx])
        except:
            pass
        
        if not ocr_result:
            return "❌ 无法识别发票信息，请确保图片清晰"
        
        # 第二步：快速验真
        amount = ocr_result.get('amount', 0)
        tax = ocr_result.get('tax_amount', 0)
        tax_rate = (tax / amount * 100) if amount > 0 else 0
        
        risk_level = "low"
        issues = []
        
        # 检查格式
        if not re.match(r'^\d{10,12}$', str(ocr_result.get('invoice_code', ''))):
            issues.append("发票代码格式异常")
            risk_level = "medium"
        
        if not re.match(r'^\d{8,10}$', str(ocr_result.get('invoice_number', ''))):
            issues.append("发票号码格式异常")
            risk_level = "medium"
        
        # 检查税率
        if tax_rate < 3 or tax_rate > 13:
            issues.append(f"税率异常：{tax_rate:.1f}%")
            risk_level = "medium"
        
        # 格式化输出
        result = "## 📄 发票快速识别结果\n\n"
        result += "### 识别信息\n"
        result += f"| 项目 | 内容 |\n"
        result += f"|------|------|\n"
        result += f"| 发票代码 | {ocr_result.get('invoice_code', '未识别')} |\n"
        result += f"| 发票号码 | {ocr_result.get('invoice_number', '未识别')} |\n"
        result += f"| 发票类型 | {ocr_result.get('invoice_type', '未识别')} |\n"
        result += f"| 不含税金额 | ¥{amount:,.2f} |\n"
        result += f"| 税额 | ¥{tax:,.2f} |\n"
        result += f"| 税率 | {tax_rate:.1f}% |\n"
        result += f"| 销售方 | {ocr_result.get('seller_name', '未识别')} |\n"
        result += f"| 开票日期 | {ocr_result.get('issue_date', '未识别')} |\n"
        
        result += f"\n### 验真结果\n"
        result += f"- **风险等级**：{'✅ ' + risk_level.upper() if risk_level == 'low' else '⚠️ ' + risk_level.upper()}\n"
        
        if issues:
            result += f"- **问题提示**：{', '.join(issues)}\n"
        else:
            result += f"- **检查结果**：格式规范，税率合理\n"
        
        return result
        
    except Exception as e:
        return f"❌ 处理失败：{str(e)}"
