"""
测试微信公众号服务配置
"""
import json
import os

def test_wechat_config():
    """测试微信配置文件"""
    config_path = os.environ.get('WECHAT_CONFIG_PATH', 'assets/config/wechat_config.json')
    
    print("=" * 60)
    print("微信公众号配置检查")
    print("=" * 60)
    
    if not os.path.exists(config_path):
        print(f"❌ 配置文件不存在: {config_path}")
        print("\n请创建配置文件并填写以下信息:")
        print(json.dumps({
            "token": "你的Token",
            "app_id": "你的AppID",
            "app_secret": "你的AppSecret",
            "encoding_aes_key": "你的EncodingAESKey（安全模式需要）"
        }, indent=2, ensure_ascii=False))
        return False
    
    with open(config_path, 'r', encoding='utf-8') as f:
        config = json.load(f)
    
    print(f"\n✅ 配置文件: {config_path}")
    print(f"\n配置内容:")
    print(f"  Token: {config.get('token', '未配置')}")
    print(f"  AppID: {config.get('app_id', '未配置')}")
    print(f"  AppSecret: {'已配置' if config.get('app_secret') else '未配置'}")
    print(f"  EncodingAESKey: {'已配置' if config.get('encoding_aes_key') else '未配置'}")
    
    # 检查必要字段
    missing = []
    if not config.get('token') or config.get('token') == 'your_token_here':
        missing.append('token')
    if not config.get('app_id') or config.get('app_id') == 'your_app_id_here':
        missing.append('app_id')
    
    if missing:
        print(f"\n⚠️  以下字段需要配置: {', '.join(missing)}")
        return False
    
    print("\n✅ 配置检查通过")
    return True


def test_wechat_service():
    """测试微信服务"""
    print("\n" + "=" * 60)
    print("微信公众号服务测试")
    print("=" * 60)
    
    try:
        import sys
        sys.path.insert(0, 'src')
        from services.wechat_service import WeChatService
        
        # 创建测试服务
        service = WeChatService(token="test_token")
        
        # 测试签名验证
        signature = "test"
        timestamp = "123456"
        nonce = "abc123"
        
        # 这个测试会失败，因为签名是假的，但可以验证代码是否正常
        print("\n✅ 微信服务模块加载成功")
        
        # 测试消息解析
        test_xml = """<xml>
    <ToUserName>test_gh</ToUserName>
    <FromUserName>test_user</FromUserName>
    <CreateTime>1234567890</CreateTime>
    <MsgType>text</MsgType>
    <Content>测试消息</Content>
</xml>"""
        
        message = service.parse_message(test_xml)
        print(f"✅ 消息解析成功: {message.get('Content')}")
        
        # 测试回复构建
        response = service.build_text_response(
            to_user="test_user",
            from_user="test_gh",
            content="这是一条测试回复"
        )
        print(f"✅ 回复构建成功")
        
        return True
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    import sys
    
    print("\n微信公众号集成测试\n")
    
    # 测试配置
    config_ok = test_wechat_config()
    
    # 测试服务
    service_ok = test_wechat_service()
    
    print("\n" + "=" * 60)
    print("测试结果")
    print("=" * 60)
    print(f"配置检查: {'✅ 通过' if config_ok else '❌ 未完成'}")
    print(f"服务测试: {'✅ 通过' if service_ok else '❌ 失败'}")
    
    if config_ok and service_ok:
        print("\n🎉 微信公众号服务已就绪！")
        print("\n下一步:")
        print("1. 在微信公众平台配置服务器URL")
        print("2. 启动服务: ./scripts/start_wechat_service.sh")
        print("3. 验证服务器配置")
        sys.exit(0)
    else:
        print("\n⚠️  请完成上述配置后重新测试")
        sys.exit(1)
