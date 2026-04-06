#!/usr/bin/env python3
"""
微信与飞书集成快速配置脚本
帮助用户快速配置和测试消息推送功能
"""
import os
import sys
import json
import requests

# 添加项目路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))


def print_banner():
    """打印欢迎横幅"""
    banner = """
╔════════════════════════════════════════════════════════════╗
║         微信与飞书集成配置工具 v1.0                         ║
║     让您的财务智能助手连接到微信和飞书                       ║
╚════════════════════════════════════════════════════════════╝
"""
    print(banner)


def check_coze_integration(integration_id: str) -> bool:
    """检查Coze集成是否配置"""
    try:
        from coze_workload_identity import Client
        client = Client()
        credential = client.get_integration_credential(integration_id)
        return bool(credential)
    except Exception:
        return False


def test_feishu_webhook(webhook_url: str) -> bool:
    """测试飞书Webhook"""
    try:
        payload = {
            "msg_type": "text",
            "content": {
                "text": "🔔 财务智能助手配置测试成功！\n\n您可以开始使用助手发送消息了。"
            }
        }
        response = requests.post(webhook_url, json=payload, timeout=10)
        result = response.json()
        return result.get("StatusCode") == 0 or result.get("code") == 0
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        return False


def test_wechat_webhook(webhook_key: str) -> bool:
    """测试企业微信Webhook"""
    try:
        url = f"https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key={webhook_key}"
        payload = {
            "msgtype": "text",
            "text": {
                "content": "🔔 财务智能助手配置测试成功！\n\n您可以开始使用助手发送消息了。"
            }
        }
        response = requests.post(url, json=payload, timeout=10)
        result = response.json()
        return result.get("errcode") == 0
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        return False


def setup_feishu():
    """配置飞书集成"""
    print("\n" + "="*60)
    print("📱 飞书集成配置")
    print("="*60)
    
    print("\n请选择配置方式：")
    print("1. 使用Coze集成（推荐）")
    print("2. 使用本地配置文件")
    print("3. 跳过")
    
    choice = input("\n请输入选项 (1-3): ").strip()
    
    if choice == "1":
        print("\n📋 Coze集成配置步骤：")
        print("1. 访问 Coze 平台")
        print("2. 进入项目集成设置")
        print("3. 添加飞书消息集成 (integration-feishu-message)")
        print("4. 配置您的飞书机器人Webhook URL")
        
        print("\n正在检查集成配置...")
        if check_coze_integration("integration-feishu-message"):
            print("✅ 已检测到飞书集成配置")
            print("\n是否发送测试消息？(y/n): ", end="")
            if input().strip().lower() == 'y':
                print("正在发送测试消息...")
                from tools.feishu_tools import send_feishu_text_message
                result = send_feishu_text_message("🔔 财务智能助手配置测试成功！")
                print(result)
        else:
            print("⚠️ 未检测到飞书集成配置")
            print("请先在Coze平台配置集成后再试")
    
    elif choice == "2":
        print("\n📋 本地配置步骤：")
        print("1. 在飞书群聊中添加机器人")
        print("2. 复制机器人的Webhook地址")
        
        webhook_url = input("\n请输入飞书Webhook地址: ").strip()
        
        if webhook_url and "open.feishu.cn" in webhook_url:
            print("\n正在测试Webhook...")
            if test_feishu_webhook(webhook_url):
                print("✅ Webhook测试成功！")
                
                # 保存配置
                config_dir = os.path.join(os.path.dirname(__file__), '..', 'assets', 'config')
                os.makedirs(config_dir, exist_ok=True)
                
                config_file = os.path.join(config_dir, 'feishu_config.json')
                with open(config_file, 'w', encoding='utf-8') as f:
                    json.dump({"webhook_url": webhook_url}, f, indent=2)
                
                print(f"✅ 配置已保存到: {config_file}")
            else:
                print("❌ Webhook测试失败，请检查地址是否正确")
        else:
            print("❌ 无效的Webhook地址")
    
    else:
        print("⏭️  跳过飞书配置")


def setup_wechat():
    """配置企业微信集成"""
    print("\n" + "="*60)
    print("💬 企业微信集成配置")
    print("="*60)
    
    print("\n请选择配置方式：")
    print("1. 使用Coze集成（推荐）")
    print("2. 手动输入Webhook Key")
    print("3. 跳过")
    
    choice = input("\n请输入选项 (1-3): ").strip()
    
    if choice == "1":
        print("\n📋 Coze集成配置步骤：")
        print("1. 访问 Coze 平台")
        print("2. 进入项目集成设置")
        print("3. 添加企业微信机器人集成 (integration-wechat-bot)")
        print("4. 配置您的企业微信机器人Webhook Key")
        
        print("\n正在检查集成配置...")
        if check_coze_integration("integration-wechat-bot"):
            print("✅ 已检测到企业微信集成配置")
            print("\n是否发送测试消息？(y/n): ", end="")
            if input().strip().lower() == 'y':
                print("正在发送测试消息...")
                from tools.wechat_tools import send_wechat_text_message
                result = send_wechat_text_message("🔔 财务智能助手配置测试成功！")
                print(result)
        else:
            print("⚠️ 未检测到企业微信集成配置")
            print("请先在Coze平台配置集成后再试")
    
    elif choice == "2":
        print("\n📋 本地配置步骤：")
        print("1. 在企业微信群聊中添加机器人")
        print("2. 复制机器人的Webhook地址或Key")
        
        webhook_key = input("\n请输入企业微信Webhook Key: ").strip()
        
        if webhook_key:
            print("\n正在测试Webhook...")
            if test_wechat_webhook(webhook_key):
                print("✅ Webhook测试成功！")
                print("请在Coze平台配置企业微信集成并输入此Key")
            else:
                print("❌ Webhook测试失败，请检查Key是否正确")
        else:
            print("❌ 无效的Webhook Key")
    
    else:
        print("⏭️  跳过企业微信配置")


def show_usage_examples():
    """显示使用示例"""
    print("\n" + "="*60)
    print("📖 使用示例")
    print("="*60)
    
    print("\n【飞书示例】")
    print("""
from tools.feishu_tools import send_feishu_text_message, send_budget_alert_to_feishu

# 发送文本消息
send_feishu_text_message("预算审批已通过")

# 发送预算预警
send_budget_alert_to_feishu(
    department="教务处",
    category="办公用品",
    budget_amount=10000.0,
    used_amount=8500.0,
    execution_rate=85.0
)
""")
    
    print("\n【企业微信示例】")
    print("""
from tools.wechat_tools import send_wechat_text_message, send_budget_alert_to_wechat

# 发送文本消息
send_wechat_text_message("预算审批已通过")

# 发送预算预警
send_budget_alert_to_wechat(
    department="教务处",
    category="办公用品",
    budget_amount=10000.0,
    used_amount=8500.0,
    execution_rate=85.0
)
""")
    
    print("\n【飞书双向对话】")
    print("""
# 1. 启动服务
python src/handlers/feishu_handler.py

# 2. 暴露公网访问
./cloudflared tunnel --url http://localhost:8000

# 3. 在飞书应用后台配置事件订阅URL
# https://your-domain.trycloudflare.com/feishu/webhook

# 4. 在群聊中与机器人对话
""")


def show_architecture():
    """显示架构说明"""
    print("\n" + "="*60)
    print("🏗️  集成架构说明")
    print("="*60)
    
    print("""
┌─────────────────────────────────────────────────────────────┐
│                      用户交互层                              │
├─────────────────┬──────────────────┬────────────────────────┤
│   飞书群聊      │   企业微信群聊    │    微信公众号           │
│  (双向对话)     │   (单向推送)      │   (图文发布)           │
└────────┬────────┴────────┬──────────┴────────┬──────────────┘
         │                  │                    │
         ├──────────────────┼────────────────────┤
         │                  │                    │
┌────────▼──────────────────▼────────────────────▼──────────────┐
│                   FastAPI 服务层                              │
│          (src/handlers/feishu_handler.py)                    │
└────────────────────────┬──────────────────────────────────────┘
                         │
┌────────────────────────▼──────────────────────────────────────┐
│                  财务智能助手 Agent                           │
│              (src/agents/agent.py)                           │
│  ┌─────────────────────────────────────────────────────────┐ │
│  │  核心能力：                                              │ │
│  │  - 预算管理                                              │ │
│  │  - 报销管理                                              │ │
│  │  - 发票识别                                              │ │
│  │  - 财务查询                                              │ │
│  └─────────────────────────────────────────────────────────┘ │
└────────────────────────┬──────────────────────────────────────┘
                         │
┌────────────────────────▼──────────────────────────────────────┐
│                   数据存储层                                  │
│  ┌──────────────────┬──────────────────┬───────────────────┐ │
│  │   Supabase DB    │   对象存储 S3     │   记忆存储        │ │
│  │  (业务数据)      │   (文件/图片)     │   (会话上下文)    │ │
│  └──────────────────┴──────────────────┴───────────────────┘ │
└───────────────────────────────────────────────────────────────┘
""")


def main():
    """主函数"""
    print_banner()
    
    while True:
        print("\n请选择操作：")
        print("1. 配置飞书集成")
        print("2. 配置企业微信集成")
        print("3. 查看使用示例")
        print("4. 查看架构说明")
        print("5. 退出")
        
        choice = input("\n请输入选项 (1-5): ").strip()
        
        if choice == "1":
            setup_feishu()
        elif choice == "2":
            setup_wechat()
        elif choice == "3":
            show_usage_examples()
        elif choice == "4":
            show_architecture()
        elif choice == "5":
            print("\n👋 感谢使用！再见！")
            break
        else:
            print("❌ 无效选项，请重新选择")


if __name__ == "__main__":
    main()
