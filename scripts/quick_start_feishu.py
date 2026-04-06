#!/usr/bin/env python3
"""
飞书事件订阅快速启动脚本
帮助用户快速启动服务并获取配置信息
"""
import os
import sys
import subprocess
import json
import time
import requests
from pathlib import Path


class Colors:
    """终端颜色"""
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'


def print_header(text):
    """打印标题"""
    print(f"\n{Colors.HEADER}{Colors.BOLD}{'='*60}{Colors.ENDC}")
    print(f"{Colors.HEADER}{Colors.BOLD}{text.center(60)}{Colors.ENDC}")
    print(f"{Colors.HEADER}{Colors.BOLD}{'='*60}{Colors.ENDC}\n")


def print_step(step_num, text):
    """打印步骤"""
    print(f"{Colors.OKCYAN}{Colors.BOLD}[步骤 {step_num}]{Colors.ENDC} {text}")


def print_success(text):
    """打印成功信息"""
    print(f"{Colors.OKGREEN}✅ {text}{Colors.ENDC}")


def print_warning(text):
    """打印警告信息"""
    print(f"{Colors.WARNING}⚠️  {text}{Colors.ENDC}")


def print_error(text):
    """打印错误信息"""
    print(f"{Colors.FAIL}❌ {text}{Colors.ENDC}")


def check_python_version():
    """检查Python版本"""
    print_step(1, "检查Python版本...")
    
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 11):
        print_error(f"Python版本过低: {version.major}.{version.minor}")
        print_warning("需要 Python 3.11 或更高版本")
        return False
    
    print_success(f"Python版本: {version.major}.{version.minor}.{version.micro}")
    return True


def check_dependencies():
    """检查依赖"""
    print_step(2, "检查依赖包...")
    
    required_packages = [
        'fastapi',
        'uvicorn',
        'langchain',
        'langgraph',
        'requests'
    ]
    
    missing = []
    for package in required_packages:
        try:
            __import__(package)
            print_success(f"{package} 已安装")
        except ImportError:
            missing.append(package)
            print_warning(f"{package} 未安装")
    
    if missing:
        print_warning(f"\n缺少依赖包: {', '.join(missing)}")
        install = input("是否立即安装? (y/n): ").strip().lower()
        if install == 'y':
            cmd = f"pip install {' '.join(missing)}"
            subprocess.run(cmd, shell=True, check=True)
            print_success("依赖安装完成")
        else:
            return False
    
    return True


def check_environment():
    """检查环境变量"""
    print_step(3, "检查环境变量...")
    
    env_vars = {
        'COZE_WORKSPACE_PATH': '工作目录',
        'SUPABASE_URL': 'Supabase数据库URL',
        'SUPABASE_ANON_KEY': 'Supabase密钥'
    }
    
    all_set = True
    for var, desc in env_vars.items():
        value = os.getenv(var)
        if value:
            print_success(f"{var} ({desc}): 已设置")
        else:
            print_warning(f"{var} ({desc}): 未设置")
            all_set = False
    
    return all_set


def check_port(port=8000):
    """检查端口是否可用"""
    print_step(4, f"检查端口 {port}...")
    
    import socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    result = sock.connect_ex(('127.0.0.1', port))
    sock.close()
    
    if result == 0:
        print_warning(f"端口 {port} 已被占用")
        return False
    else:
        print_success(f"端口 {port} 可用")
        return True


def generate_ngrok_command():
    """生成ngrok启动命令"""
    print_step(5, "生成ngrok启动命令...")
    
    print(f"""
{Colors.BOLD}如果您使用ngrok进行内网穿透，请执行以下命令：{Colors.ENDC}

{Colors.OKBLUE}# 终端1：启动ngrok{Colors.ENDC}
ngrok http 8000

{Colors.OKBLUE}# 终端2：启动API服务{Colors.ENDC}
python -m uvicorn src.handlers.feishu_handler:app --host 0.0.0.0 --port 8000

{Colors.WARNING}⚠️  重要：{Colors.ENDC}
- ngrok启动后会显示一个公网URL，例如：https://abc123.ngrok.io
- 将此URL配置到飞书事件订阅中：https://abc123.ngrok.io/feishu/webhook
- ngrok免费版URL每次启动都会变化，需要重新配置
""")


def generate_systemd_service():
    """生成Systemd服务配置"""
    print_step(6, "生成Systemd服务配置...")
    
    workspace = os.getenv('COZE_WORKSPACE_PATH', '/workspace/projects')
    
    service_content = f"""[Unit]
Description=Feishu Bot API Server
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory={workspace}
Environment="PATH={workspace}/.venv/bin"
ExecStart={workspace}/.venv/bin/python -m uvicorn src.handlers.feishu_handler:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
"""
    
    service_file = Path(workspace) / 'scripts' / 'feishu-bot.service'
    service_file.parent.mkdir(parents=True, exist_ok=True)
    service_file.write_text(service_content)
    
    print_success(f"服务配置已生成: {service_file}")
    print(f"""
{Colors.BOLD}部署到服务器后，执行以下命令：{Colors.ENDC}

{Colors.OKBLUE}# 复制服务文件{Colors.ENDC}
sudo cp {service_file} /etc/systemd/system/

{Colors.OKBLUE}# 启动服务{Colors.ENDC}
sudo systemctl daemon-reload
sudo systemctl start feishu-bot
sudo systemctl enable feishu-bot

{Colors.OKBLUE}# 查看状态{Colors.ENDC}
sudo systemctl status feishu-bot

{Colors.OKBLUE}# 查看日志{Colors.ENDC}
sudo journalctl -u feishu-bot -f
""")


def print_feishu_config_guide():
    """打印飞书配置指南"""
    print_step(7, "飞书配置指南")
    
    print(f"""
{Colors.BOLD}{'='*60}{Colors.ENDC}
{Colors.BOLD}在飞书开放平台配置以下内容：{Colors.ENDC}
{Colors.BOLD}{'='*60}{Colors.ENDC}

{Colors.OKCYAN}1️⃣  创建应用{Colors.ENDC}
   - 访问: https://open.feishu.cn/
   - 创建企业自建应用
   - 记录 App ID 和 App Secret

{Colors.OKCYAN}2️⃣  配置权限{Colors.ENDC}
   必选权限:
   ✅ im:message:receive_as_bot  (接收消息)
   ✅ im:message:send_as_bot     (发送消息)
   ✅ im:resource                 (获取图片资源)

{Colors.OKCYAN}3️⃣  配置事件订阅{Colors.ENDC}
   - 请求地址: https://your-domain.com/feishu/webhook
   - 订阅事件: im.message.receive_v1

{Colors.OKCYAN}4️⃣  发布应用{Colors.ENDC}
   - 创建版本并发布
   - 等待管理员审批

{Colors.OKCYAN}5️⃣  添加机器人到群聊{Colors.ENDC}
   - 在群聊中添加机器人
   - 开始测试

{Colors.BOLD}详细文档: docs/FEISHU_EVENT_SUBSCRIPTION_GUIDE.md{Colors.ENDC}
""")


def test_api_server():
    """测试API服务器"""
    print_step(8, "测试API服务器...")
    
    try:
        # 测试健康检查
        response = requests.get('http://localhost:8000/health', timeout=5)
        if response.status_code == 200:
            print_success("API服务器运行正常")
            print_success(f"响应: {response.json()}")
            return True
        else:
            print_error(f"API服务器响应异常: {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print_error("无法连接到API服务器")
        print_warning("请先启动服务: python -m uvicorn src.handlers.feishu_handler:app --host 0.0.0.0 --port 8000")
        return False
    except Exception as e:
        print_error(f"测试失败: {str(e)}")
        return False


def print_quick_start_guide():
    """打印快速启动指南"""
    print_header("飞书事件订阅快速启动指南")
    
    print(f"""
{Colors.BOLD}🚀 快速启动步骤{Colors.ENDC}

{Colors.OKBLUE}方式一：本地开发（使用ngrok）{Colors.ENDC}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. 启动ngrok:
   {Colors.OKGREEN}ngrok http 8000{Colors.ENDC}

2. 记录ngrok生成的公网URL:
   例如: https://abc123.ngrok.io

3. 启动API服务:
   {Colors.OKGREEN}python -m uvicorn src.handlers.feishu_handler:app --host 0.0.0.0 --port 8000{Colors.ENDC}

4. 在飞书开放平台配置事件订阅:
   URL: https://abc123.ngrok.io/feishu/webhook

5. 在飞书群聊中测试发送消息


{Colors.OKBLUE}方式二：云服务器部署{Colors.ENDC}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. 上传代码到服务器

2. 安装依赖:
   {Colors.OKGREEN}pip install -r requirements.txt{Colors.ENDC}

3. 配置环境变量(.env文件)

4. 启动服务:
   {Colors.OKGREEN}sudo systemctl start feishu-bot{Colors.ENDC}

5. 配置域名和HTTPS

6. 在飞书开放平台配置事件订阅


{Colors.OKBLUE}详细文档{Colors.ENDC}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📖 配置指南: docs/FEISHU_EVENT_SUBSCRIPTION_GUIDE.md
🔧 问题排查: docs/FEISHU_TROUBLESHOOTING.md
💬 使用示例: docs/FEISHU_INVOICE_GUIDE.md
""")


def main():
    """主函数"""
    print_quick_start_guide()
    
    # 执行检查
    checks_passed = True
    
    if not check_python_version():
        checks_passed = False
    
    if not check_dependencies():
        checks_passed = False
    
    if not check_environment():
        print_warning("\n部分环境变量未设置，可能影响功能")
        print_warning("请参考 .env.example 配置环境变量")
    
    if not check_port():
        print_warning("\n端口被占用，请先停止占用进程或更换端口")
    
    # 生成配置
    generate_ngrok_command()
    generate_systemd_service()
    
    # 打印飞书配置指南
    print_feishu_config_guide()
    
    # 测试服务器（如果已启动）
    if input("\n是否测试API服务器? (y/n): ").strip().lower() == 'y':
        test_api_server()
    
    # 总结
    print_header("配置完成")
    
    print(f"""
{Colors.OKGREEN}{Colors.BOLD}✅ 下一步操作：{Colors.ENDC}

{Colors.BOLD}1. 启动服务{Colors.ENDC}
   python -m uvicorn src.handlers.feishu_handler:app --host 0.0.0.0 --port 8000

{Colors.BOLD}2. 配置飞书{Colors.ENDC}
   访问 https://open.feishu.cn/ 创建应用并配置事件订阅

{Colors.BOLD}3. 测试功能{Colors.ENDC}
   在飞书群聊中发送消息进行测试

{Colors.BOLD}4. 查看日志{Colors.ENDC}
   tail -f /app/work/logs/bypass/app.log

{Colors.BOLD}📖 详细文档: docs/FEISHU_EVENT_SUBSCRIPTION_GUIDE.md{Colors.ENDC}

{Colors.OKGREEN}祝您配置顺利！🎉{Colors.ENDC}
""")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n{Colors.WARNING}操作已取消{Colors.ENDC}")
        sys.exit(0)
    except Exception as e:
        print_error(f"发生错误: {str(e)}")
        sys.exit(1)
