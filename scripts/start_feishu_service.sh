#!/bin/bash
# 飞书事件订阅服务启动脚本

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 打印标题
echo -e "${BLUE}============================================================${NC}"
echo -e "${BLUE}      飞书财务智能助手 - 服务启动脚本${NC}"
echo -e "${BLUE}============================================================${NC}"
echo ""

# 设置工作目录
WORKSPACE="${COZE_WORKSPACE_PATH:-/workspace/projects}"
cd "$WORKSPACE"

# 设置PYTHONPATH（关键！）
export PYTHONPATH="${WORKSPACE}/src:${PYTHONPATH}"
export COZE_WORKSPACE_PATH="${WORKSPACE}"

# 检查Python
echo -e "${YELLOW}[1/5] 检查Python环境...${NC}"
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}❌ Python3 未安装${NC}"
    exit 1
fi
echo -e "${GREEN}✅ Python版本: $(python3 --version)${NC}"

# 激活虚拟环境
echo -e "${YELLOW}[2/5] 激活虚拟环境...${NC}"
if [ -d ".venv" ]; then
    source .venv/bin/activate
    echo -e "${GREEN}✅ 虚拟环境已激活${NC}"
else
    echo -e "${YELLOW}⚠️  虚拟环境不存在，使用系统Python${NC}"
fi

# 检查依赖
echo -e "${YELLOW}[3/5] 检查依赖包...${NC}"
if ! python3 -c "import fastapi" 2>/dev/null; then
    echo -e "${YELLOW}依赖包缺失，正在安装...${NC}"
    pip install -r requirements.txt
fi
echo -e "${GREEN}✅ 依赖包检查完成${NC}"

# 检查端口
echo -e "${YELLOW}[4/5] 检查端口8000...${NC}"
if lsof -Pi :8000 -sTCP:LISTEN -t >/dev/null 2>&1; then
    echo -e "${RED}❌ 端口8000已被占用${NC}"
    echo -e "${YELLOW}占用进程:${NC}"
    lsof -i :8000
    echo ""
    read -p "是否停止占用进程? (y/n): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        lsof -ti:8000 | xargs kill -9
        echo -e "${GREEN}✅ 已停止占用进程${NC}"
    else
        exit 1
    fi
else
    echo -e "${GREEN}✅ 端口8000可用${NC}"
fi

# 启动服务
echo -e "${YELLOW}[5/5] 启动API服务...${NC}"
echo ""
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}服务地址:${NC}"
echo -e "  - API: http://localhost:8000"
echo -e "  - Webhook: http://localhost:8000/feishu/webhook"
echo -e "  - Health: http://localhost:8000/health"
echo ""
echo -e "${GREEN}日志文件:${NC}"
echo -e "  - /app/work/logs/bypass/app.log"
echo ""
echo -e "${GREEN}停止服务:${NC}"
echo -e "  - 按 Ctrl+C"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo -e "${YELLOW}启动中...${NC}"
echo ""

# 启动uvicorn
python3 -m uvicorn src.handlers.feishu_handler:app --host 0.0.0.0 --port 8000 --reload
