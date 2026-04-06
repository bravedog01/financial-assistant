#!/bin/bash
# ngrok 安装脚本

echo "============================================================"
echo "      ngrok 内网穿透工具安装脚本"
echo "============================================================"
echo ""

# 检测操作系统
if [[ "$OSTYPE" == "linux-gnu"* ]]; then
    OS="linux"
    echo "✅ 检测到系统: Linux"
elif [[ "$OSTYPE" == "darwin"* ]]; then
    OS="macos"
    echo "✅ 检测到系统: macOS"
else
    echo "❌ 不支持的操作系统: $OSTYPE"
    exit 1
fi

echo ""
echo "请选择安装方式:"
echo "1) 快速安装（推荐）"
echo "2) 手动下载安装"
echo "3) 查看替代方案"
echo ""
read -p "请输入选项 (1/2/3): " choice

case $choice in
    1)
        echo ""
        echo "开始安装 ngrok..."
        
        if [ "$OS" == "linux" ]; then
            # Linux 安装
            echo "正在下载 ngrok..."
            curl -s https://ngrok-agent.s3.amazonaws.com/ngrok.asc | sudo tee /etc/apt/trusted.gpg.d/ngrok.asc >/dev/null
            echo "deb https://ngrok-agent.s3.amazonaws.com buster main" | sudo tee /etc/apt/sources.list.d/ngrok.list
            sudo apt update && sudo apt install ngrok
            
        elif [ "$OS" == "macos" ]; then
            # macOS 安装
            if command -v brew &> /dev/null; then
                echo "使用 Homebrew 安装..."
                brew install ngrok/ngrok/ngrok
            else
                echo "❌ 未找到 Homebrew，请使用手动安装"
                exit 1
            fi
        fi
        
        echo ""
        echo "✅ ngrok 安装完成！"
        echo ""
        ngrok version
        echo ""
        echo "下一步操作："
        echo "1. 访问 https://dashboard.ngrok.com/get-started/your-authtoken"
        echo "2. 复制您的 authtoken"
        echo "3. 运行: ngrok config add-authtoken YOUR_TOKEN"
        echo "4. 启动: ngrok http 8000"
        ;;
        
    2)
        echo ""
        echo "手动安装步骤："
        echo ""
        echo "1. 访问下载页面: https://ngrok.com/download"
        echo "2. 下载对应系统的版本"
        echo "3. 解压并移动到系统路径:"
        echo "   tar -xvzf ngrok-v3-stable-linux-amd64.tgz"
        echo "   sudo mv ngrok /usr/local/bin/"
        echo ""
        echo "4. 添加执行权限:"
        echo "   sudo chmod +x /usr/local/bin/ngrok"
        echo ""
        echo "5. 配置 authtoken:"
        echo "   ngrok config add-authtoken YOUR_TOKEN"
        ;;
        
    3)
        echo ""
        echo "============================================================"
        echo "替代方案"
        echo "============================================================"
        echo ""
        echo "【方案1】使用 Cloudflare Tunnel (免费，无需注册)"
        echo "  安装: brew install cloudflare/cloudflare/cloudflared  # macOS"
        echo "       或访问 https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/"
        echo "  使用: cloudflared tunnel --url http://localhost:8000"
        echo ""
        echo "【方案2】使用 localtunnel (免费，简单)"
        echo "  安装: npm install -g localtunnel"
        echo "  使用: lt --port 8000"
        echo ""
        echo "【方案3】使用 frp (开源，需自建服务器)"
        echo "  访问: https://github.com/fatedier/frp"
        echo ""
        echo "【方案4】使用云服务器部署"
        echo "  - 购买云服务器（阿里云、腾讯云等）"
        echo "  - 部署API服务"
        echo "  - 配置域名和HTTPS"
        echo ""
        echo "【方案5】仅本地测试（无需公网）"
        echo "  - 直接访问 http://localhost:8000"
        echo "  - 使用 curl 或 Postman 测试接口"
        echo "  - 飞书事件订阅需要在飞书开放平台配置"
        ;;
        
    *)
        echo "无效选项"
        exit 1
        ;;
esac
