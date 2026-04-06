#!/bin/bash
# 微信公众号服务启动脚本

set -e

WORK_DIR="${COZE_WORKSPACE_PATH:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
PORT=${1:-8000}

echo "============================================================"
echo "    学校财务智能助手 - 微信公众号服务"
echo "============================================================"
echo ""
echo "工作目录: ${WORK_DIR}"
echo "服务端口: ${PORT}"
echo ""

# 激活虚拟环境
if [ -f "${WORK_DIR}/.venv/bin/activate" ]; then
    source "${WORK_DIR}/.venv/bin/activate"
    echo "✅ 已激活虚拟环境"
fi

# 检查配置
CONFIG_FILE="${WORK_DIR}/assets/config/wechat_config.json"
if [ ! -f "$CONFIG_FILE" ]; then
    echo "⚠️  微信配置文件不存在，正在创建模板..."
    mkdir -p "${WORK_DIR}/assets/config"
    cat > "$CONFIG_FILE" << 'EOF'
{
    "token": "your_token_here",
    "app_id": "your_app_id_here",
    "app_secret": "your_app_secret_here",
    "encoding_aes_key": "",
    "description": "微信公众号配置 - 请填写真实信息"
}
EOF
    echo "✅ 已创建配置模板: $CONFIG_FILE"
    echo "请先填写配置后再启动服务"
    exit 1
fi

# 设置环境变量
export WECHAT_CONFIG_PATH="$CONFIG_FILE"
export COZE_WORKSPACE_PATH="$WORK_DIR"

echo ""
echo "🚀 启动服务..."
echo ""

# 启动HTTP服务
cd "$WORK_DIR"
python src/main.py -m http -p $PORT
