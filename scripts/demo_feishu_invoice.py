"""
飞书发票识别 Demo
演示如何在飞书中进行发票识别和报销处理
"""
import asyncio
from datetime import datetime


async def demo_invoice_recognition():
    """演示发票识别流程"""
    
    print("=" * 60)
    print("🤖 飞书财务智能助手 - 发票识别 Demo")
    print("=" * 60)
    print()
    
    # 模拟用户在飞书中的交互
    demos = [
        {
            "title": "场景1：发送图片URL进行发票识别",
            "user_message": "识别发票 https://example.com/invoice-test.jpg",
            "description": "用户直接发送包含图片URL的消息"
        },
        {
            "title": "场景2：完整报销流程",
            "user_message": """处理发票图片 https://example.com/invoice-test.jpg
申请人：张三
部门：教务处
报销类型：差旅费
事由：参加北京教育研讨会""",
            "description": "用户一次性提供所有信息，系统自动完成识别、验真、报销"
        },
        {
            "title": "场景3：发送图片文件",
            "user_message": "[用户发送了一张图片]",
            "description": "用户直接在飞书群聊中发送图片文件",
            "bot_response": """📷 检测到您发送了图片！

为了识别发票，请使用以下方式之一：

**方式1：直接发送图片URL**
如果您的发票图片已有公网访问链接，请直接发送URL，例如：
```
识别发票 https://your-image-url.com/invoice.jpg
```

**方式2：完整报销流程**
发送包含图片URL的消息，例如：
```
处理发票图片 https://your-image-url.com/invoice.jpg
申请人是张三，部门是教务处
```

💡 **提示**：
- 如需处理本地图片，请先将图片上传至图床获取URL
- 支持的图片格式：JPG、PNG、PDF
- 图片大小建议：≤ 5MB
- 确保图片清晰，发票四角完整可见"""
        }
    ]
    
    for i, demo in enumerate(demos, 1):
        print(f"📌 {demo['title']}")
        print("-" * 60)
        print(f"📝 说明：{demo['description']}")
        print()
        print(f"💬 用户发送：")
        print(f"   {demo['user_message']}")
        print()
        
        if 'bot_response' in demo:
            print(f"🤖 机器人回复：")
            print(demo['bot_response'])
        else:
            print(f"🤖 机器人处理中...")
            print("   [调用发票识别工具进行OCR识别]")
            print("   [调用AI验真工具进行风险评估]")
            print("   [调用预算检查工具检查余额]")
            print("   [调用报销工具创建申请]")
            print("   [调用飞书通知工具发送审核通知]")
            print()
            print(f"✅ 处理完成！具体回复请查看实际运行结果")
        
        print()
        print("=" * 60)
        print()
    
    # 展示完整的处理流程
    print("📋 发票识别完整流程")
    print("-" * 60)
    print()
    
    steps = [
        ("1️⃣ 图片接收", "飞书webhook接收图片消息或URL"),
        ("2️⃣ OCR识别", "调用多模态模型进行发票OCR识别"),
        ("3️⃣ 信息提取", "提取发票代码、号码、金额、开票方等关键信息"),
        ("4️⃣ AI验真", "使用AI模型进行多维度风险评估"),
        ("5️⃣ 预算检查", "检查部门预算余额是否充足"),
        ("6️⃣ 报销创建", "自动创建报销申请记录"),
        ("7️⃣ 通知审核", "通过飞书通知财务人员审核"),
        ("8️⃣ 结果反馈", "向用户返回处理结果")
    ]
    
    for step_name, step_desc in steps:
        print(f"{step_name:12} {step_desc}")
        print()
    
    print("=" * 60)
    print()
    
    # 展示支持的指令
    print("💡 支持的飞书指令")
    print("-" * 60)
    print()
    
    commands = [
        ("识别发票 [URL]", "仅识别发票信息，不创建报销"),
        ("处理发票图片 [URL]", "识别并创建报销申请"),
        ("查询报销 [单号]", "查询报销申请状态"),
        ("批准报销 [单号]", "批准报销申请（需权限）"),
        ("拒绝报销 [单号] [原因]", "拒绝报销申请（需权限）"),
        ("查询预算 [部门]", "查询部门预算余额"),
        ("预算预警 [部门]", "设置部门预算预警"),
        ("生成报表 [类型]", "生成财务报表")
    ]
    
    print(f"{'指令':30} {'说明'}")
    print("-" * 60)
    for cmd, desc in commands:
        print(f"{cmd:30} {desc}")
    print()
    
    print("=" * 60)
    print()
    
    # 部署建议
    print("🚀 如何部署使用")
    print("-" * 60)
    print()
    
    deployment_steps = [
        "1. 配置Supabase数据库（运行DDL脚本创建表）",
        "2. 配置飞书机器人（获取Webhook URL）",
        "3. 启动FastAPI服务（监听飞书事件）",
        "4. 在飞书开放平台配置事件订阅",
        "5. 在飞书群聊中添加机器人",
        "6. 开始发送消息或图片进行测试"
    ]
    
    for step in deployment_steps:
        print(f"  {step}")
    print()
    
    print("=" * 60)
    print()
    
    # 技术架构
    print("🏗️ 技术架构")
    print("-" * 60)
    print()
    print("飞书群聊 → Webhook服务 → Agent → 工具集 → 数据库")
    print("   ↓           ↓           ↓        ↓        ↓")
    print(" 用户消息   事件处理   意图识别  执行操作  持久化")
    print()
    
    components = {
        "前端": "飞书群聊机器人",
        "接入层": "FastAPI + Webhook",
        "业务层": "LangGraph Agent",
        "工具层": "OCR/验真/报销/通知工具",
        "数据层": "Supabase (PostgreSQL)",
        "AI层": "Doubao多模态模型"
    }
    
    for layer, tech in components.items():
        print(f"  {layer:8} {tech}")
    print()
    
    print("=" * 60)
    print()
    print("✅ Demo展示完成！")
    print()
    print("📖 详细使用指南请查看：docs/FEISHU_INVOICE_GUIDE.md")
    print("🚀 部署文档请查看：docs/FEISHU_DEPLOYMENT.md")
    print("💡 发票报销Demo请查看：docs/INVOICE_REIMBURSEMENT_DEMO.md")
    print()


if __name__ == "__main__":
    asyncio.run(demo_invoice_recognition())
