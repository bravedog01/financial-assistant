#!/usr/bin/env python3
"""
飞书消息推送工具
用于直接从Coze向飞书群推送处理结果
"""
import os
import sys
import json
from pathlib import Path


def load_feishu_config():
    """加载飞书配置"""
    config_path = Path(os.getenv('COZE_WORKSPACE_PATH', '/workspace/projects')) / 'assets' / 'config' / 'feishu_config.json'
    
    if config_path.exists():
        with open(config_path) as f:
            return json.load(f)
    return None


def send_to_feishu(content, msg_type="text"):
    """发送消息到飞书"""
    import requests
    
    config = load_feishu_config()
    
    if not config or 'webhook_url' not in config:
        return False, "未配置飞书Webhook URL"
    
    webhook_url = config['webhook_url']
    
    # 构建消息
    if msg_type == "text":
        data = {
            "msg_type": "text",
            "content": {
                "text": content
            }
        }
    elif msg_type == "card":
        data = {
            "msg_type": "interactive",
            "card": {
                "config": {"wide_screen_mode": True},
                "elements": [
                    {
                        "tag": "div",
                        "text": {"content": content, "tag": "lark_md"}
                    }
                ],
                "header": {
                    "title": {"content": "财务助手通知", "tag": "plain_text"},
                    "template": "blue"
                }
            }
        }
    else:
        return False, "不支持的消息类型"
    
    try:
        response = requests.post(webhook_url, json=data, timeout=10)
        if response.status_code == 200:
            return True, "发送成功"
        else:
            return False, f"发送失败: {response.text}"
    except Exception as e:
        return False, f"发送异常: {str(e)}"


def notify_invoice_result(invoice_info, applicant, department):
    """发送发票处理结果到飞书"""
    
    # 构建消息内容
    content = f"""📋 **发票处理完成通知**

**申请人**: {applicant}
**部门**: {department}

**发票信息**
- 发票代码: {invoice_info.get('invoice_code', '未识别')}
- 发票号码: {invoice_info.get('invoice_number', '未识别')}
- 金额: ¥{invoice_info.get('amount', 0):,.2f}
- 税额: ¥{invoice_info.get('tax_amount', 0):,.2f}
- 价税合计: ¥{invoice_info.get('total_amount', 0):,.2f}

**验真结果**: {invoice_info.get('verification_status', '待验真')}

请财务人员及时审核。
"""
    
    return send_to_feishu(content, "card")


if __name__ == "__main__":
    # 示例用法
    print("\n" + "="*60)
    print("飞书消息推送工具".center(60))
    print("="*60 + "\n")
    
    # 测试发送
    test_content = """🤖 飞书机器人测试消息

这是一条测试消息，用于验证Webhook配置是否正确。

如果您看到这条消息，说明配置成功！✅
"""
    
    print("正在发送测试消息...")
    success, message = send_to_feishu(test_content)
    
    if success:
        print("✅ 消息发送成功！")
        print("请检查飞书群是否收到消息。\n")
    else:
        print(f"❌ 发送失败: {message}\n")
        print("请检查配置文件: assets/config/feishu_config.json")
