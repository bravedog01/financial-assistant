# pyright: reportOptionalMemberAccess=false, reportGeneralTypeIssues=false, reportAttributeAccessIssue=false, reportOptionalSubscript=false, reportOptionalCall=false, reportOptionalIterable=false, reportOptionalContextManager=false, reportOptionalOperand=false, reportIndexIssue=false, reportCallIssue=false, reportOperatorIssue=false, reportAssignmentType=false, reportArgumentType=false, reportReturnType=false
"""
发票管理工具
用于发票验真、票据OCR识别等功能
"""
from langchain.tools import tool, ToolRuntime
from typing import Optional, Dict, Any, List
from storage.database.supabase_client import get_supabase_client
from postgrest.exceptions import APIError
from cozeloop.decorator import observe
from datetime import datetime
from coze_coding_dev_sdk import LLMClient
from coze_coding_utils.runtime_ctx.context import Context, new_context
from langchain_core.messages import HumanMessage, SystemMessage
import json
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
def verify_invoice(
    invoice_code: str,
    invoice_number: str,
    invoice_type: str,
    amount: float,
    tax_amount: float,
    seller_name: str,
    issue_date: str,
    reimbursement_id: Optional[int] = None,
    runtime: ToolRuntime = None
) -> str:
    """
    发票验真（使用AI分析发票信息）
    
    Args:
        invoice_code: 发票代码
        invoice_number: 发票号码
        invoice_type: 发票类型（如：增值税普通发票、增值税专用发票等）
        amount: 金额（不含税）
        tax_amount: 税额
        seller_name: 销售方名称
        issue_date: 开票日期（YYYY-MM-DD格式）
        reimbursement_id: 关联报销ID（可选）
    
    Returns:
        验真结果
    """
    try:
        client = get_supabase_client()
        
        # 检查发票是否已存在
        existing = client.table('invoices').select('*').eq('invoice_code', invoice_code).eq('invoice_number', invoice_number).maybe_single().execute()
        
        if existing is not None:
            return f"⚠️ 发票已存在\n" \
                   f"   发票代码：{invoice_code}\n" \
                   f"   发票号码：{invoice_number}\n" \
                   f"   已于 {existing.data['created_at']} 录入系统"
        
        # 使用AI进行发票验真分析
        ctx = runtime.context if runtime else new_context(method="verify_invoice")
        llm_client = LLMClient(ctx=ctx)
        
        # 构建验真提示词
        verification_prompt = f"""请分析以下发票信息，判断其真实性和合理性：

发票代码：{invoice_code}
发票号码：{invoice_number}
发票类型：{invoice_type}
金额（不含税）：¥{amount:,.2f}
税额：¥{tax_amount:,.2f}
销售方：{seller_name}
开票日期：{issue_date}

请从以下几个方面分析：
1. 发票代码和号码格式是否符合规范
2. 发票类型是否常见和合法
3. 金额和税额是否合理（税率通常在3%-13%之间）
4. 销售方名称是否完整合理
5. 开票日期是否在合理范围内

请以JSON格式返回分析结果：
{{
    "is_valid": true/false,
    "confidence": 0.0-1.0,
    "analysis": "详细分析说明",
    "risk_level": "low/medium/high",
    "suggestions": "如有问题，给出建议"
}}"""
        
        messages = [
            SystemMessage(content="你是一位专业的财务审核专家，擅长发票验真和财务合规审核。"),
            HumanMessage(content=verification_prompt)
        ]
        
        response = llm_client.invoke(messages=messages, temperature=0.3)
        
        # 解析AI返回结果
        try:
            content = response.content
            if isinstance(content, str):
                # 提取JSON部分
                start_idx = content.find('{')
                end_idx = content.rfind('}') + 1
                if start_idx != -1 and end_idx > start_idx:
                    json_str = content[start_idx:end_idx]
                    verification_result = json.loads(json_str)
                else:
                    verification_result = {
                        "is_valid": False,
                        "confidence": 0.0,
                        "analysis": "无法解析验真结果",
                        "risk_level": "unknown",
                        "suggestions": "请人工审核"
                    }
            else:
                verification_result = {
                    "is_valid": False,
                    "confidence": 0.0,
                    "analysis": "返回格式异常",
                    "risk_level": "unknown",
                    "suggestions": "请人工审核"
                }
        except Exception:
            verification_result = {
                "is_valid": False,
                "confidence": 0.0,
                "analysis": "解析失败",
                "risk_level": "unknown",
                "suggestions": "请人工审核"
            }
        
        # 保存发票信息到数据库
        invoice_data = {
            'invoice_code': invoice_code,
            'invoice_number': invoice_number,
            'invoice_type': invoice_type,
            'amount': amount,
            'tax_amount': tax_amount,
            'seller_name': seller_name,
            'issue_date': issue_date,
            'is_verified': verification_result.get('is_valid', False),
            'verification_result': json.dumps(verification_result, ensure_ascii=False)
        }
        
        if reimbursement_id:
            invoice_data['reimbursement_id'] = reimbursement_id
        
        insert_response = client.table('invoices').insert(invoice_data).execute()
        
        # 格式化返回结果
        is_valid = verification_result.get('is_valid', False)
        status_icon = "✅" if is_valid else "⚠️"
        
        result = f"{status_icon} 发票验真完成\n\n"
        result += f"**发票信息**\n"
        result += f"- 发票代码：{invoice_code}\n"
        result += f"- 发票号码：{invoice_number}\n"
        result += f"- 发票类型：{invoice_type}\n"
        result += f"- 金额：¥{amount:,.2f}（含税 ¥{amount + tax_amount:,.2f}）\n"
        result += f"- 销售方：{seller_name}\n"
        result += f"- 开票日期：{issue_date}\n\n"
        
        result += f"**验真结果**\n"
        result += f"- 验真状态：{'通过' if is_valid else '未通过'}\n"
        result += f"- 置信度：{verification_result.get('confidence', 0) * 100:.1f}%\n"
        result += f"- 风险等级：{verification_result.get('risk_level', 'unknown').upper()}\n"
        result += f"- 分析说明：{verification_result.get('analysis', '无')}\n"
        
        if verification_result.get('suggestions'):
            result += f"- 建议：{verification_result['suggestions']}\n"
        
        if insert_response.data:
            result += f"\n发票已录入系统，编号：{insert_response.data[0]['id']}"
        
        return result
        
    except APIError as e:
        return f"发票验真失败: {e.message}"
    except Exception as e:
        return f"发票验真时发生错误: {str(e)}"


@tool
@observe
def ocr_invoice(
    image_url: str,
    runtime: ToolRuntime = None
) -> str:
    """
    票据OCR识别（从图片中提取发票信息）
    
    Args:
        image_url: 发票图片URL
    
    Returns:
        识别到的发票信息
    """
    try:
        # 检查图片大小并压缩（如果需要）
        processed_url = check_and_compress_image(image_url, max_size_mb=9.0)
        
        # 如果返回的是错误消息
        if processed_url.startswith('❌') or processed_url.startswith('⚠️'):
            return processed_url
        
        # 记录是否压缩
        is_compressed = processed_url != image_url
        
        # 使用多模态模型进行OCR识别
        ctx = runtime.context if runtime else new_context(method="ocr_invoice")
        llm_client = LLMClient(ctx=ctx)
        
        # 构建OCR提示词
        ocr_prompt = """请识别这张发票图片，提取以下信息并以JSON格式返回：

1. 发票代码（invoice_code）
2. 发票号码（invoice_number）
3. 发票类型（invoice_type）
4. 金额（amount，不含税金额）
5. 税额（tax_amount）
6. 销售方名称（seller_name）
7. 购买方名称（buyer_name）
8. 开票日期（issue_date，YYYY-MM-DD格式）
9. 其他备注信息（remarks）

请确保：
- 所有金额字段提取为数字
- 日期格式统一为 YYYY-MM-DD
- 如果某些信息无法识别，请标注为 "未识别"

返回格式：
{
    "invoice_code": "...",
    "invoice_number": "...",
    "invoice_type": "...",
    "amount": 0.00,
    "tax_amount": 0.00,
    "seller_name": "...",
    "buyer_name": "...",
    "issue_date": "YYYY-MM-DD",
    "remarks": "..."
}"""
        
        messages = [
            SystemMessage(content="你是一位专业的OCR识别专家，擅长从发票图片中提取结构化信息。"),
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
                    ocr_result = json.loads(json_str)
                else:
                    return "❌ OCR识别失败：无法从图片中提取结构化信息"
            else:
                return "❌ OCR识别失败：返回格式异常"
        except json.JSONDecodeError:
            return "❌ OCR识别失败：JSON解析错误"
        
        # 格式化返回结果
        result = "✅ 发票OCR识别成功\n\n"
        
        # 如果图片被压缩，显示提示
        if is_compressed:
            result += "💡 提示：图片已自动压缩以满足模型要求\n\n"
        
        result += "**识别结果**\n"
        result += f"- 发票代码：{ocr_result.get('invoice_code', '未识别')}\n"
        result += f"- 发票号码：{ocr_result.get('invoice_number', '未识别')}\n"
        result += f"- 发票类型：{ocr_result.get('invoice_type', '未识别')}\n"
        
        amount = ocr_result.get('amount', 0)
        tax_amount = ocr_result.get('tax_amount', 0)
        result += f"- 金额：¥{amount:,.2f}（税额：¥{tax_amount:,.2f}）\n"
        
        result += f"- 销售方：{ocr_result.get('seller_name', '未识别')}\n"
        result += f"- 购买方：{ocr_result.get('buyer_name', '未识别')}\n"
        result += f"- 开票日期：{ocr_result.get('issue_date', '未识别')}\n"
        
        if ocr_result.get('remarks'):
            result += f"- 备注：{ocr_result['remarks']}\n"
        
        result += "\n💡 提示：请核对识别结果，如有误可手动修正后再提交验真。"
        
        return result
        
    except Exception as e:
        return f"票据OCR识别失败: {str(e)}"


@tool
@observe
def query_invoices(
    invoice_code: Optional[str] = None,
    invoice_number: Optional[str] = None,
    reimbursement_id: Optional[int] = None,
    is_verified: Optional[bool] = None,
    limit: int = 20,
    runtime: ToolRuntime = None
) -> str:
    """
    查询发票记录
    
    Args:
        invoice_code: 发票代码（可选）
        invoice_number: 发票号码（可选）
        reimbursement_id: 关联报销ID（可选）
        is_verified: 是否已验真（可选）
        limit: 返回记录数量限制（默认20条）
    
    Returns:
        发票记录列表
    """
    try:
        client = get_supabase_client()
        
        # 构建查询
        query = client.table('invoices').select('*')
        
        if invoice_code:
            query = query.eq('invoice_code', invoice_code)
        if invoice_number:
            query = query.eq('invoice_number', invoice_number)
        if reimbursement_id:
            query = query.eq('reimbursement_id', reimbursement_id)
        if is_verified is not None:
            query = query.eq('is_verified', is_verified)
        
        response = query.order('created_at', desc=True).limit(limit).execute()
        
        if not response.data:
            return "未找到符合条件的发票记录"
        
        # 格式化输出
        result_lines = ["## 发票记录查询结果\n"]
        result_lines.append("| 编号 | 发票代码 | 发票号码 | 类型 | 金额 | 销售方 | 验真状态 |")
        result_lines.append("|------|----------|----------|------|------|--------|----------|")
        
        for record in response.data:
            created_at = datetime.fromisoformat(record['created_at'].replace('Z', '+00:00'))
            verify_status = "✅ 已验真" if record['is_verified'] else "⏳ 未验真"
            
            result_lines.append(
                f"| {record['id']} | {record['invoice_code']} | {record['invoice_number']} | "
                f"{record['invoice_type'][:10]} | ¥{float(record['amount']):,.2f} | "
                f"{record['seller_name'][:15]}... | {verify_status} |"
            )
        
        return "\n".join(result_lines)
        
    except APIError as e:
        return f"查询发票记录失败: {e.message}"
    except Exception as e:
        return f"查询发票记录时发生错误: {str(e)}"
