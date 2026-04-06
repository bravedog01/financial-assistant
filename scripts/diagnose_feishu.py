#!/usr/bin/env python3
"""
飞书事件订阅诊断工具
帮助用户诊断配置问题
"""
import os
import sys
import json
import requests
import socket
from pathlib import Path


class Colors:
    """终端颜色"""
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    OKCYAN = '\033[96m'


def check_mark(passed):
    """返回检查标记"""
    return f"{Colors.OKGREEN}✅{Colors.ENDC}" if passed else f"{Colors.FAIL}❌{Colors.ENDC}"


def check_api_server():
    """检查API服务器状态"""
    print(f"\n{Colors.BOLD}━━━ API服务器检查 ━━━{Colors.ENDC}")
    
    # 检查端口
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    result = sock.connect_ex(('127.0.0.1', 8000))
    sock.close()
    
    port_open = result == 0
    print(f"{check_mark(port_open)} 端口8000: {'已开放' if port_open else '未开放'}")
    
    if not port_open:
        print(f"  {Colors.WARNING}→ 解决方案: 启动API服务{Colors.ENDC}")
        print(f"  {Colors.OKCYAN}  python -m uvicorn src.handlers.feishu_handler:app --host 0.0.0.0 --port 8000{Colors.ENDC}")
        return False
    
    # 测试健康检查
    try:
        response = requests.get('http://localhost:8000/health', timeout=5)
        health_ok = response.status_code == 200
        print(f"{check_mark(health_ok)} 健康检查: {'正常' if health_ok else '异常'}")
        
        if health_ok:
            data = response.json()
            print(f"  {Colors.OKGREEN}→ 状态: {data.get('status')}{Colors.ENDC}")
    except Exception as e:
        print(f"{check_mark(False)} 健康检查: 失败 - {str(e)}")
        return False
    
    # 测试webhook接口
    try:
        test_data = {"type": "url_verification", "challenge": "test123"}
        response = requests.post(
            'http://localhost:8000/feishu/webhook',
            json=test_data,
            timeout=5
        )
        webhook_ok = response.status_code == 200 and response.json().get("challenge") == "test123"
        print(f"{check_mark(webhook_ok)} Webhook接口: {'正常' if webhook_ok else '异常'}")
        
        if not webhook_ok:
            print(f"  {Colors.WARNING}→ 响应: {response.text[:100]}{Colors.ENDC}")
    except Exception as e:
        print(f"{check_mark(False)} Webhook接口: 失败 - {str(e)}")
        return False
    
    return True


def check_environment():
    """检查环境变量"""
    print(f"\n{Colors.BOLD}━━━ 环境变量检查 ━━━{Colors.ENDC}")
    
    env_checks = {
        'COZE_WORKSPACE_PATH': '工作目录',
        'SUPABASE_URL': 'Supabase URL',
        'SUPABASE_ANON_KEY': 'Supabase密钥',
        'FEISHU_APP_ID': '飞书应用ID (可选)',
        'FEISHU_APP_SECRET': '飞书应用密钥 (可选)'
    }
    
    all_ok = True
    for var, desc in env_checks.items():
        value = os.getenv(var)
        is_set = bool(value)
        is_optional = '(可选)' in desc
        print(f"{check_mark(is_set or is_optional)} {var}: {'已设置' if is_set else '未设置'} ({desc})")
        
        if not is_set and not is_optional:
            all_ok = False
    
    return all_ok


def check_database():
    """检查数据库连接"""
    print(f"\n{Colors.BOLD}━━━ 数据库连接检查 ━━━{Colors.ENDC}")
    
    try:
        from storage.database.shared.model import get_supabase_client
        
        client = get_supabase_client()
        
        # 测试查询
        result = client.table('budgets').select('id').limit(1).execute()
        
        print(f"{check_mark(True)} Supabase连接: 正常")
        return True
    except Exception as e:
        print(f"{check_mark(False)} Supabase连接: 失败 - {str(e)}")
        print(f"  {Colors.WARNING}→ 请检查 SUPABASE_URL 和 SUPABASE_ANON_KEY{Colors.ENDC}")
        return False


def check_dependencies():
    """检查依赖包"""
    print(f"\n{Colors.BOLD}━━━ 依赖包检查 ━━━{Colors.ENDC}")
    
    required = [
        'fastapi', 'uvicorn', 'langchain', 'langgraph',
        'requests', 'supabase', 'pydantic'
    ]
    
    all_ok = True
    for package in required:
        try:
            __import__(package)
            print(f"{check_mark(True)} {package}: 已安装")
        except ImportError:
            print(f"{check_mark(False)} {package}: 未安装")
            all_ok = False
    
    if not all_ok:
        print(f"  {Colors.WARNING}→ 解决方案: pip install -r requirements.txt{Colors.ENDC}")
    
    return all_ok


def check_agent():
    """检查Agent"""
    print(f"\n{Colors.BOLD}━━━ Agent检查 ━━━{Colors.ENDC}")
    
    try:
        from agents.agent import build_agent
        
        agent = build_agent()
        print(f"{check_mark(True)} Agent构建: 成功")
        
        # 检查配置文件
        config_path = Path(os.getenv('COZE_WORKSPACE_PATH', '/workspace/projects')) / 'config' / 'agent_llm_config.json'
        
        if config_path.exists():
            with open(config_path) as f:
                config = json.load(f)
            
            has_model = 'config' in config and 'model' in config['config']
            print(f"{check_mark(has_model)} 模型配置: {'已配置' if has_model else '未配置'}")
            
            if has_model:
                print(f"  {Colors.OKGREEN}→ 模型: {config['config']['model']}{Colors.ENDC}")
        else:
            print(f"{check_mark(False)} 配置文件: 不存在")
        
        return True
    except Exception as e:
        print(f"{check_mark(False)} Agent构建: 失败 - {str(e)}")
        return False


def check_ngrok():
    """检查ngrok状态"""
    print(f"\n{Colors.BOLD}━━━ ngrok检查 ━━━{Colors.ENDC}")
    
    try:
        response = requests.get('http://localhost:4040/api/tunnels', timeout=2)
        if response.status_code == 200:
            tunnels = response.json().get('tunnels', [])
            
            if tunnels:
                print(f"{check_mark(True)} ngrok运行: 正常 ({len(tunnels)}个隧道)")
                
                for tunnel in tunnels:
                    public_url = tunnel.get('public_url', '')
                    print(f"  {Colors.OKGREEN}→ 公网URL: {public_url}{Colors.ENDC}")
                    print(f"  {Colors.OKCYAN}→ Webhook URL: {public_url}/feishu/webhook{Colors.ENDC}")
            else:
                print(f"{check_mark(False)} ngrok隧道: 无活跃隧道")
        else:
            print(f"{check_mark(False)} ngrok API: 无响应")
    except:
        print(f"{check_mark(False)} ngrok: 未运行")
        print(f"  {Colors.WARNING}→ 如果需要内网穿透，请运行: ngrok http 8000{Colors.ENDC}")


def check_feishu_webhook():
    """检查飞书Webhook配置"""
    print(f"\n{Colors.BOLD}━━━ 飞书Webhook检查 ━━━{Colors.ENDC}")
    
    config_path = Path(os.getenv('COZE_WORKSPACE_PATH', '/workspace/projects')) / 'assets' / 'config' / 'feishu_config.json'
    
    if config_path.exists():
        with open(config_path) as f:
            config = json.load(f)
        
        webhook_url = config.get('webhook_url', '')
        
        if webhook_url:
            print(f"{check_mark(True)} Webhook URL: 已配置")
            print(f"  {Colors.OKGREEN}→ {webhook_url}{Colors.ENDC}")
            
            # 测试发送
            try:
                test_data = {
                    "msg_type": "text",
                    "content": {
                        "text": "🔍 诊断测试消息"
                    }
                }
                
                send_test = input("\n是否发送测试消息到飞书? (y/n): ").strip().lower()
                if send_test == 'y':
                    response = requests.post(webhook_url, json=test_data, timeout=5)
                    if response.status_code == 200:
                        print(f"{check_mark(True)} 测试消息: 发送成功")
                    else:
                        print(f"{check_mark(False)} 测试消息: 发送失败 - {response.text}")
            except Exception as e:
                print(f"{check_mark(False)} 测试消息: 发送失败 - {str(e)}")
        else:
            print(f"{check_mark(False)} Webhook URL: 未配置")
    else:
        print(f"{check_mark(False)} 配置文件: 不存在 ({config_path})")


def print_summary(results):
    """打印诊断总结"""
    print(f"\n{Colors.BOLD}{'='*60}{Colors.ENDC}")
    print(f"{Colors.BOLD}诊断总结{Colors.ENDC}".center(60))
    print(f"{Colors.BOLD}{'='*60}{Colors.ENDC}\n")
    
    total = len(results)
    passed = sum(results.values())
    
    print(f"总检查项: {total}")
    print(f"通过: {Colors.OKGREEN}{passed}{Colors.ENDC}")
    print(f"失败: {Colors.FAIL}{total - passed}{Colors.ENDC}")
    
    if passed == total:
        print(f"\n{Colors.OKGREEN}{Colors.BOLD}✅ 所有检查通过！系统运行正常。{Colors.ENDC}")
    else:
        print(f"\n{Colors.WARNING}{Colors.BOLD}⚠️  存在问题，请根据上述提示修复。{Colors.ENDC}")
        
        print(f"\n{Colors.BOLD}常见问题解决方案：{Colors.ENDC}")
        print(f"1. API服务器未启动:")
        print(f"   {Colors.OKCYAN}python -m uvicorn src.handlers.feishu_handler:app --host 0.0.0.0 --port 8000{Colors.ENDC}")
        print(f"\n2. 依赖包缺失:")
        print(f"   {Colors.OKCYAN}pip install -r requirements.txt{Colors.ENDC}")
        print(f"\n3. 环境变量未设置:")
        print(f"   {Colors.OKCYAN}参考 .env.example 配置环境变量{Colors.ENDC}")
        print(f"\n4. 数据库连接失败:")
        print(f"   {Colors.OKCYAN}检查 SUPABASE_URL 和 SUPABASE_ANON_KEY{Colors.ENDC}")


def main():
    """主函数"""
    print(f"\n{Colors.BOLD}{'='*60}{Colors.ENDC}")
    print(f"{Colors.BOLD}飞书事件订阅诊断工具{Colors.ENDC}".center(60))
    print(f"{Colors.BOLD}{'='*60}{Colors.ENDC}")
    
    results = {
        'API服务器': False,
        '环境变量': False,
        '数据库': False,
        '依赖包': False,
        'Agent': False
    }
    
    # 执行检查
    results['依赖包'] = check_dependencies()
    results['环境变量'] = check_environment()
    results['数据库'] = check_database()
    results['Agent'] = check_agent()
    results['API服务器'] = check_api_server()
    
    # 可选检查
    check_ngrok()
    check_feishu_webhook()
    
    # 打印总结
    print_summary(results)
    
    print(f"\n{Colors.OKCYAN}📖 详细文档: docs/FEISHU_EVENT_SUBSCRIPTION_GUIDE.md{Colors.ENDC}")
    print(f"{Colors.OKCYAN}🔧 问题排查: docs/FEISHU_TROUBLESHOOTING.md{Colors.ENDC}\n")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n{Colors.WARNING}诊断已取消{Colors.ENDC}")
        sys.exit(0)
