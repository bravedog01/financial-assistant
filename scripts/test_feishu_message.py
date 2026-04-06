#!/usr/bin/env python3
"""
飞书消息测试脚本
用于测试飞书消息发送和接收功能
"""
import os
import sys
import json
import requests
from pathlib import Path


def load_config():
    """加载配置"""
    config_path = Path(os.getenv('COZE_WORKSPACE_PATH', '/workspace/projects')) / 'assets' / 'config' / 'feishu_config.json'
    
    if config_path.exists():
        with open(config_path) as f:
            return json.load(f)
    return None


def send_text_message(webhook_url, text):
    """发送文本消息"""
    data = {
        "msg_type": "text",
        "content": {
            "text": text
        }
    }
    
    try:
        response = requests.post(webhook_url, json=data, timeout=10)
        return response.status_code == 200, response.text
    except Exception as e:
        return False, str(e)


def send_rich_text_message(webhook_url, title, content):
    """发送富文本消息"""
    data = {
        "msg_type": "post",
        "content": {
            "post": {
                "zh_cn": {
                    "title": title,
                    "content": content
                }
            }
        }
    }
    
    try:
        response = requests.post(webhook_url, json=data, timeout=10)
        return response.status_code == 200, response.text
    except Exception as e:
        return False, str(e)


def send_card_message(webhook_url, title, content):
    """发送卡片消息"""
    data = {
        "msg_type": "interactive",
        "card": {
            "config": {
                "wide_screen_mode": True
            },
            "elements": [
                {
                    "tag": "div",
                    "text": {
                        "content": content,
                        "tag": "lark_md"
                    }
                }
            ],
            "header": {
                "title": {
                    "content": title,
                    "tag": "plain_text"
                },
                "template": "blue"
            }
        }
    }
    
    try:
        response = requests.post(webhook_url, json=data, timeout=10)
        return response.status_code == 200, response.text
    except Exception as e:
        return False, str(e)


def main():
    """主函数"""
    print("\n" + "="*60)
    print("飞书消息测试工具".center(60))
    print("="*60 + "\n")
    
    # 加载配置
    config = load_config()
    
    if not config:
        print("❌ 未找到配置文件")
        print("请先配置: assets/config/feishu_config.json")
        return
    
    webhook_url = config.get('webhook_url')
    
    if not webhook_url:
        print("❌ 未配置webhook_url")
        return
    
    print(f"✅ Webhook URL: {webhook_url}\n")
    
    # 测试1：发送文本消息
    print("【测试1】发送文本消息...")
    success, result = send_text_message(webhook_url, "🤖 飞书机器人测试消息")
    if success:
        print("✅ 文本消息发送成功\n")
    else:
        print(f"❌ 文本消息发送失败: {result}\n")
    
    # 测试2：发送富文本消息
    print("【测试2】发送富文本消息...")
    content = [
        [{"tag": "text", "text": "这是一条测试消息"}],
        [{"tag": "text", "text": "时间：2025-03-27"}],
        [{"tag": "text", "text": "状态：测试成功 ✅"}]
    ]
    success, result = send_rich_text_message(webhook_url, "飞书机器人测试", content)
    if success:
        print("✅ 富文本消息发送成功\n")
    else:
        print(f"❌ 富文本消息发送失败: {result}\n")
    
    # 测试3：发送卡片消息
    print("【测试3】发送卡片消息...")
    card_content = """
**测试结果**

✅ 文本消息：成功
✅ 富文本消息：成功
✅ 卡片消息：成功

---
💡 所有测试已完成
    """
    success, result = send_card_message(webhook_url, "飞书消息测试报告", card_content)
    if success:
        print("✅ 卡片消息发送成功\n")
    else:
        print(f"❌ 卡片消息发送失败: {result}\n")
    
    # 测试4：自定义消息
    print("【测试4】自定义消息")
    custom_msg = input("请输入要发送的消息（回车跳过）: ").strip()
    
    if custom_msg:
        print("发送自定义消息...")
        success, result = send_text_message(webhook_url, custom_msg)
        if success:
            print("✅ 自定义消息发送成功\n")
        else:
            print(f"❌ 自定义消息发送失败: {result}\n")
    
    # 测试5：发票识别结果示例
    print("【测试5】发送发票识别结果示例")
    invoice_result = """
📋 发票识别结果

**发票信息**
- 发票代码：3300194130
- 发票号码：50708251
- 金额：¥1,500.00

**验真结果**
- 状态：⚠️ 高风险
- 建议：人工核验

请财务人员注意审核
    """
    
    success, result = send_card_message(webhook_url, "发票识别结果", invoice_result)
    if success:
        print("✅ 发票识别结果发送成功\n")
    else:
        print(f"❌ 发票识别结果发送失败: {result}\n")
    
    print("="*60)
    print("测试完成".center(60))
    print("="*60 + "\n")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n测试已取消")
        sys.exit(0)
