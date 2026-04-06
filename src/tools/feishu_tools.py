"""
飞书消息集成工具
用于向飞书群组发送消息通知
"""
from langchain.tools import tool, ToolRuntime
from typing import Optional, Dict, Any, List
from cozeloop.decorator import observe
import requests
import json
import os
from coze_workload_identity import Client


def _get_webhook_url() -> str:
    """
    获取飞书机器人 webhook URL
    优先级：
    1. 本地配置文件 assets/config/feishu_config.json
    2. Coze 集成凭证
    """
    # 方式1：从本地配置文件读取
    try:
        workspace_path = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
        config_path = os.path.join(workspace_path, "assets/config/feishu_config.json")
        
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
                webhook_url = config.get("webhook_url")
                if webhook_url:
                    return webhook_url
    except Exception:
        pass
    
    # 方式2：从 Coze 集成凭证读取
    try:
        client = Client()
        credential = client.get_integration_credential("integration-feishu-message")
        return json.loads(credential)["webhook_url"]
    except Exception:
        pass
    
    raise ValueError("飞书 Webhook URL 未配置。请在 assets/config/feishu_config.json 中配置或设置 Coze 集成凭证")


@tool
@observe
def send_feishu_text_message(
    text: str,
    runtime: ToolRuntime = None
) -> str:
    """
    向飞书群组发送文本消息
    
    Args:
        text: 消息文本内容
    
    Returns:
        发送结果
    """
    try:
        webhook_url = _get_webhook_url()
        
        payload = {
            "msg_type": "text",
            "content": {
                "text": text
            }
        }
        
        response = requests.post(webhook_url, json=payload, timeout=10)
        result = response.json()
        
        if result.get("StatusCode") == 0 or result.get("code") == 0:
            return f"✅ 飞书消息发送成功"
        else:
            return f"❌ 飞书消息发送失败: {result}"
            
    except Exception as e:
        return f"❌ 发送飞书消息时发生错误: {str(e)}"


@tool
@observe
def send_feishu_rich_message(
    title: str,
    content: str,
    link_url: Optional[str] = None,
    link_text: Optional[str] = None,
    runtime: ToolRuntime = None
) -> str:
    """
    向飞书群组发送富文本消息（支持标题、内容、链接）
    
    Args:
        title: 消息标题
        content: 消息内容
        link_url: 链接地址（可选）
        link_text: 链接文本（可选）
    
    Returns:
        发送结果
    """
    try:
        webhook_url = _get_webhook_url()
        
        message_content = [[{"tag": "text", "text": content}]]
        
        if link_url and link_text:
            message_content[0].append({
                "tag": "a",
                "text": link_text,
                "href": link_url
            })
        
        payload = {
            "msg_type": "post",
            "content": {
                "post": {
                    "zh_cn": {
                        "title": title,
                        "content": message_content
                    }
                }
            }
        }
        
        response = requests.post(webhook_url, json=payload, timeout=10)
        result = response.json()
        
        if result.get("StatusCode") == 0 or result.get("code") == 0:
            return f"✅ 飞书富文本消息发送成功"
        else:
            return f"❌ 飞书消息发送失败: {result}"
            
    except Exception as e:
        return f"❌ 发送飞书消息时发生错误: {str(e)}"


@tool
@observe
def send_feishu_card_message(
    title: str,
    content: str,
    button_text: Optional[str] = None,
    button_url: Optional[str] = None,
    runtime: ToolRuntime = None
) -> str:
    """
    向飞书群组发送交互式卡片消息
    
    Args:
        title: 卡片标题
        content: 卡片内容
        button_text: 按钮文本（可选）
        button_url: 按钮跳转链接（可选）
    
    Returns:
        发送结果
    """
    try:
        webhook_url = _get_webhook_url()
        
        elements = [{
            "tag": "div",
            "text": {
                "tag": "lark_md",
                "content": content
            }
        }]
        
        # 添加按钮
        if button_text and button_url:
            elements.append({
                "tag": "action",
                "actions": [{
                    "tag": "button",
                    "text": {
                        "content": button_text,
                        "tag": "plain_text"
                    },
                    "type": "primary",
                    "url": button_url
                }]
            })
        
        payload = {
            "msg_type": "interactive",
            "card": {
                "header": {
                    "title": {
                        "tag": "plain_text",
                        "content": title
                    },
                    "template": "blue"
                },
                "elements": elements
            }
        }
        
        response = requests.post(webhook_url, json=payload, timeout=10)
        result = response.json()
        
        if result.get("StatusCode") == 0 or result.get("code") == 0:
            return f"✅ 飞书卡片消息发送成功"
        else:
            return f"❌ 飞书消息发送失败: {result}"
            
    except Exception as e:
        return f"❌ 发送飞书消息时发生错误: {str(e)}"


@tool
@observe
def send_budget_alert_to_feishu(
    department: str,
    category: str,
    budget_amount: float,
    used_amount: float,
    execution_rate: float,
    runtime: ToolRuntime = None
) -> str:
    """
    发送预算超支预警到飞书
    
    Args:
        department: 部门名称
        category: 预算类别
        budget_amount: 预算金额
        used_amount: 已使用金额
        execution_rate: 执行率（百分比）
    
    Returns:
        发送结果
    """
    try:
        webhook_url = _get_webhook_url()
        
        remaining = budget_amount - used_amount
        
        # 根据执行率设置颜色
        if execution_rate >= 100:
            color = "red"
            status = "🔴 超支"
        elif execution_rate >= 80:
            color = "yellow"
            status = "⚠️ 预警"
        else:
            color = "blue"
            status = "正常"
        
        payload = {
            "msg_type": "interactive",
            "card": {
                "header": {
                    "title": {
                        "tag": "plain_text",
                        "content": f"💰 预算预警通知"
                    },
                    "template": color
                },
                "elements": [
                    {
                        "tag": "div",
                        "text": {
                            "tag": "lark_md",
                            "content": f"**部门**：{department}\n**类别**：{category}\n**状态**：{status}"
                        }
                    },
                    {
                        "tag": "div",
                        "fields": [
                            {
                                "is_short": True,
                                "text": {
                                    "tag": "lark_md",
                                    "content": f"**预算金额**\n¥{budget_amount:,.2f}"
                                }
                            },
                            {
                                "is_short": True,
                                "text": {
                                    "tag": "lark_md",
                                    "content": f"**已使用**\n¥{used_amount:,.2f}"
                                }
                            },
                            {
                                "is_short": True,
                                "text": {
                                    "tag": "lark_md",
                                    "content": f"**剩余预算**\n¥{remaining:,.2f}"
                                }
                            },
                            {
                                "is_short": True,
                                "text": {
                                    "tag": "lark_md",
                                    "content": f"**执行率**\n{execution_rate:.1f}%"
                                }
                            }
                        ]
                    },
                    {
                        "tag": "note",
                        "elements": [
                            {
                                "tag": "plain_text",
                                "content": "请及时关注预算使用情况，合理控制支出。"
                            }
                        ]
                    }
                ]
            }
        }
        
        response = requests.post(webhook_url, json=payload, timeout=10)
        result = response.json()
        
        if result.get("StatusCode") == 0 or result.get("code") == 0:
            return f"✅ 预算预警已发送到飞书"
        else:
            return f"❌ 发送失败: {result}"
            
    except Exception as e:
        return f"❌ 发送预警时发生错误: {str(e)}"


@tool
@observe
def send_reimbursement_notification_to_feishu(
    applicant: str,
    department: str,
    amount: float,
    description: str,
    status: str,
    reimbursement_id: int,
    runtime: ToolRuntime = None
) -> str:
    """
    发送报销审核通知到飞书
    
    Args:
        applicant: 申请人
        department: 部门
        amount: 报销金额
        description: 报销说明
        status: 状态
        reimbursement_id: 报销ID
    
    Returns:
        发送结果
    """
    try:
        webhook_url = _get_webhook_url()
        
        status_map = {
            'pending': ('⏳ 待审核', 'yellow'),
            'approved': ('✅ 已批准', 'green'),
            'rejected': ('❌ 已拒绝', 'red'),
            'paid': ('💰 已支付', 'blue')
        }
        
        status_text, color = status_map.get(status, (status, 'blue'))
        
        payload = {
            "msg_type": "interactive",
            "card": {
                "header": {
                    "title": {
                        "tag": "plain_text",
                        "content": f"📝 报销审核通知"
                    },
                    "template": color
                },
                "elements": [
                    {
                        "tag": "div",
                        "text": {
                            "tag": "lark_md",
                            "content": f"**申请人**：{applicant}\n**部门**：{department}\n**状态**：{status_text}"
                        }
                    },
                    {
                        "tag": "div",
                        "fields": [
                            {
                                "is_short": True,
                                "text": {
                                    "tag": "lark_md",
                                    "content": f"**报销金额**\n¥{amount:,.2f}"
                                }
                            },
                            {
                                "is_short": True,
                                "text": {
                                    "tag": "lark_md",
                                    "content": f"**报销编号**\n{reimbursement_id}"
                                }
                            }
                        ]
                    },
                    {
                        "tag": "div",
                        "text": {
                            "tag": "lark_md",
                            "content": f"**报销说明**：{description}"
                        }
                    }
                ]
            }
        }
        
        response = requests.post(webhook_url, json=payload, timeout=10)
        result = response.json()
        
        if result.get("StatusCode") == 0 or result.get("code") == 0:
            return f"✅ 报销通知已发送到飞书"
        else:
            return f"❌ 发送失败: {result}"
            
    except Exception as e:
        return f"❌ 发送通知时发生错误: {str(e)}"
