"""
企业微信消息集成工具
用于向企业微信群组发送消息通知
"""
from langchain.tools import tool, ToolRuntime
from typing import Optional, List
from cozeloop.decorator import observe
import requests
import json
import base64
import hashlib
import re
from coze_workload_identity import Client


def _get_webhook_key() -> str:
    """
    获取企业微信机器人webhook_key
    
    优先级：
    1. Coze 集成凭证
    2. 本地配置文件（未来扩展）
    """
    # 方式1：从 Coze 集成凭证读取
    try:
        client = Client()
        credential = client.get_integration_credential("integration-wechat-bot")
        webhook_key = json.loads(credential)["webhook_key"]
        
        # 如果是完整URL，提取key参数
        if "https" in webhook_key:
            match = re.search(r"key=([a-zA-Z0-9-]+)", webhook_key)
            if match:
                return match.group(1)
        
        return webhook_key
    except Exception:
        pass
    
    raise ValueError(
        "企业微信 Webhook Key 未配置。请在 Coze 平台配置 integration-wechat-bot 集成"
    )


@tool
@observe
def send_wechat_text_message(
    text: str,
    mentioned_list: Optional[List[str]] = None,
    mentioned_mobile_list: Optional[List[str]] = None,
    runtime: ToolRuntime = None
) -> str:
    """
    向企业微信群发送文本消息
    
    Args:
        text: 消息文本内容（最长2048字节）
        mentioned_list: @的用户ID列表（可选，支持"@all"）
        mentioned_mobile_list: @的手机号列表（可选，支持"@all"）
    
    Returns:
        发送结果
    
    示例:
        send_wechat_text_message("预算审批已通过")
        send_wechat_text_message("@所有人 请注意", mentioned_list=["@all"])
    """
    try:
        webhook_key = _get_webhook_key()
        url = f"https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key={webhook_key}"
        
        payload = {
            "msgtype": "text",
            "text": {
                "content": text
            }
        }
        
        if mentioned_list:
            payload["text"]["mentioned_list"] = mentioned_list
        if mentioned_mobile_list:
            payload["text"]["mentioned_mobile_list"] = mentioned_mobile_list
        
        response = requests.post(url, json=payload, timeout=10)
        result = response.json()
        
        if result.get("errcode") == 0:
            return "✅ 企业微信消息发送成功"
        else:
            return f"❌ 发送失败: {result.get('errmsg', result)}"
            
    except Exception as e:
        return f"❌ 发送消息时发生错误: {str(e)}"


@tool
@observe
def send_wechat_markdown_message(
    content: str,
    runtime: ToolRuntime = None
) -> str:
    """
    向企业微信群发送Markdown消息
    
    Args:
        content: Markdown格式内容（最长4096字节）
    
    Returns:
        发送结果
    
    示例:
        send_wechat_markdown_message(
            "## 预算通知\\n"
            "> 预算金额：¥10,000\\n"
            "> 已使用：¥8,500"
        )
    """
    try:
        webhook_key = _get_webhook_key()
        url = f"https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key={webhook_key}"
        
        payload = {
            "msgtype": "markdown",
            "markdown": {
                "content": content
            }
        }
        
        response = requests.post(url, json=payload, timeout=10)
        result = response.json()
        
        if result.get("errcode") == 0:
            return "✅ Markdown消息发送成功"
        else:
            return f"❌ 发送失败: {result.get('errmsg', result)}"
            
    except Exception as e:
        return f"❌ 发送消息时发生错误: {str(e)}"


@tool
@observe
def send_wechat_image_message(
    image_url: str,
    runtime: ToolRuntime = None
) -> str:
    """
    向企业微信群发送图片消息（通过URL）
    
    Args:
        image_url: 图片URL地址（支持JPG、PNG格式）
    
    Returns:
        发送结果
    
    示例:
        send_wechat_image_message("https://example.com/image.jpg")
    """
    try:
        # 下载图片
        img_response = requests.get(image_url, timeout=30)
        img_response.raise_for_status()
        img_data = img_response.content
        
        # 检查图片大小（企业微信限制2MB）
        if len(img_data) > 2 * 1024 * 1024:
            return "❌ 图片大小超过2MB限制"
        
        # 转换为base64和md5
        b64 = base64.b64encode(img_data).decode("utf-8")
        md5 = hashlib.md5(img_data).hexdigest()
        
        webhook_key = _get_webhook_key()
        url = f"https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key={webhook_key}"
        
        payload = {
            "msgtype": "image",
            "image": {
                "base64": b64,
                "md5": md5
            }
        }
        
        response = requests.post(url, json=payload, timeout=10)
        result = response.json()
        
        if result.get("errcode") == 0:
            return "✅ 图片消息发送成功"
        else:
            return f"❌ 发送失败: {result.get('errmsg', result)}"
            
    except Exception as e:
        return f"❌ 发送图片时发生错误: {str(e)}"


@tool
@observe
def send_wechat_news_message(
    articles: List[dict],
    runtime: ToolRuntime = None
) -> str:
    """
    向企业微信群发送图文消息
    
    Args:
        articles: 文章列表，每个文章包含：
            - title: 标题（必填）
            - description: 描述（可选）
            - url: 跳转链接（必填）
            - picurl: 图片URL（可选）
    
    Returns:
        发送结果
    
    示例:
        send_wechat_news_message([
            {
                "title": "预算审批通知",
                "description": "您的预算申请已通过",
                "url": "https://example.com/detail",
                "picurl": "https://example.com/image.jpg"
            }
        ])
    """
    try:
        webhook_key = _get_webhook_key()
        url = f"https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key={webhook_key}"
        
        payload = {
            "msgtype": "news",
            "news": {
                "articles": articles
            }
        }
        
        response = requests.post(url, json=payload, timeout=10)
        result = response.json()
        
        if result.get("errcode") == 0:
            return "✅ 图文消息发送成功"
        else:
            return f"❌ 发送失败: {result.get('errmsg', result)}"
            
    except Exception as e:
        return f"❌ 发送图文消息时发生错误: {str(e)}"


@tool
@observe
def send_budget_alert_to_wechat(
    department: str,
    category: str,
    budget_amount: float,
    used_amount: float,
    execution_rate: float,
    runtime: ToolRuntime = None
) -> str:
    """
    发送预算超支预警到企业微信
    
    Args:
        department: 部门名称
        category: 预算类别
        budget_amount: 预算金额
        used_amount: 已使用金额
        execution_rate: 执行率（百分比）
    
    Returns:
        发送结果
    
    示例:
        send_budget_alert_to_wechat(
            department="教务处",
            category="办公用品",
            budget_amount=10000.0,
            used_amount=8500.0,
            execution_rate=85.0
        )
    """
    try:
        webhook_key = _get_webhook_key()
        url = f"https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key={webhook_key}"
        
        remaining = budget_amount - used_amount
        
        # 根据执行率设置状态
        if execution_rate >= 100:
            status = "🔴 超支"
            color_indicator = "紧急"
        elif execution_rate >= 80:
            status = "⚠️ 预警"
            color_indicator = "注意"
        else:
            status = "✅ 正常"
            color_indicator = "正常"
        
        content = f"""## 💰 预算预警通知
**部门**：{department}
**类别**：{category}
**状态**：{status}

> 预算金额：¥{budget_amount:,.2f}
> 已使用：¥{used_amount:,.2f}
> 剩余预算：¥{remaining:,.2f}
> 执行率：{execution_rate:.1f}%

请及时关注预算使用情况，合理控制支出。"""
        
        payload = {
            "msgtype": "markdown",
            "markdown": {
                "content": content
            }
        }
        
        response = requests.post(url, json=payload, timeout=10)
        result = response.json()
        
        if result.get("errcode") == 0:
            return "✅ 预算预警已发送到企业微信"
        else:
            return f"❌ 发送失败: {result.get('errmsg', result)}"
            
    except Exception as e:
        return f"❌ 发送预警时发生错误: {str(e)}"


@tool
@observe
def send_reimbursement_notification_to_wechat(
    applicant: str,
    department: str,
    amount: float,
    description: str,
    status: str,
    reimbursement_id: int,
    runtime: ToolRuntime = None
) -> str:
    """
    发送报销审核通知到企业微信
    
    Args:
        applicant: 申请人
        department: 部门
        amount: 报销金额
        description: 报销说明
        status: 状态（pending/approved/rejected/paid）
        reimbursement_id: 报销ID
    
    Returns:
        发送结果
    
    示例:
        send_reimbursement_notification_to_wechat(
            applicant="张三",
            department="教务处",
            amount=500.0,
            description="办公用品采购",
            status="approved",
            reimbursement_id=123
        )
    """
    try:
        webhook_key = _get_webhook_key()
        url = f"https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key={webhook_key}"
        
        status_map = {
            'pending': '⏳ 待审核',
            'approved': '✅ 已批准',
            'rejected': '❌ 已拒绝',
            'paid': '💰 已支付'
        }
        
        status_text = status_map.get(status, status)
        
        content = f"""## 📝 报销审核通知
**申请人**：{applicant}
**部门**：{department}
**状态**：{status_text}

> 报销金额：¥{amount:,.2f}
> 报销编号：{reimbursement_id}
> 报销说明：{description}"""
        
        payload = {
            "msgtype": "markdown",
            "markdown": {
                "content": content
            }
        }
        
        response = requests.post(url, json=payload, timeout=10)
        result = response.json()
        
        if result.get("errcode") == 0:
            return "✅ 报销通知已发送到企业微信"
        else:
            return f"❌ 发送失败: {result.get('errmsg', result)}"
            
    except Exception as e:
        return f"❌ 发送通知时发生错误: {str(e)}"


@tool
@observe
def send_monthly_report_to_wechat(
    month: str,
    total_budget: float,
    total_used: float,
    total_reimbursements: int,
    pending_approvals: int,
    runtime: ToolRuntime = None
) -> str:
    """
    发送月度财务报告到企业微信
    
    Args:
        month: 月份（如：2024年1月）
        total_budget: 总预算
        total_used: 总支出
        total_reimbursements: 报销笔数
        pending_approvals: 待审批数量
    
    Returns:
        发送结果
    
    示例:
        send_monthly_report_to_wechat(
            month="2024年1月",
            total_budget=100000.0,
            total_used=85000.0,
            total_reimbursements=150,
            pending_approvals=5
        )
    """
    try:
        webhook_key = _get_webhook_key()
        url = f"https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key={webhook_key}"
        
        execution_rate = (total_used / total_budget * 100) if total_budget > 0 else 0
        remaining = total_budget - total_used
        
        content = f"""## 📊 {month}财务月报

**预算执行情况**
> 总预算：¥{total_budget:,.2f}
> 总支出：¥{total_used:,.2f}
> 剩余预算：¥{remaining:,.2f}
> 执行率：{execution_rate:.1f}%

**业务统计**
> 报销笔数：{total_reimbursements}
> 待审批：{pending_approvals}

{'⚠️ 请注意控制预算支出' if execution_rate >= 80 else '✅ 预算执行情况良好'}"""
        
        payload = {
            "msgtype": "markdown",
            "markdown": {
                "content": content
            }
        }
        
        response = requests.post(url, json=payload, timeout=10)
        result = response.json()
        
        if result.get("errcode") == 0:
            return "✅ 月度报告已发送到企业微信"
        else:
            return f"❌ 发送失败: {result.get('errmsg', result)}"
            
    except Exception as e:
        return f"❌ 发送报告时发生错误: {str(e)}"


# 使用示例
if __name__ == "__main__":
    # 示例1：发送文本消息
    print("示例1：发送文本消息")
    result = send_wechat_text_message("企业微信机器人测试消息")
    print(result)
    
    # 示例2：发送Markdown消息
    print("\n示例2：发送Markdown消息")
    result = send_wechat_markdown_message(
        "## 测试通知\n"
        "> 这是测试内容\n"
        "> 时间：2024-01-15"
    )
    print(result)
    
    # 示例3：发送预算预警
    print("\n示例3：发送预算预警")
    result = send_budget_alert_to_wechat(
        department="教务处",
        category="办公用品",
        budget_amount=10000.0,
        used_amount=8500.0,
        execution_rate=85.0
    )
    print(result)
