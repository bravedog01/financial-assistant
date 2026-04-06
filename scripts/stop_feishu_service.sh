#!/bin/bash
# 飞书事件订阅服务停止脚本

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${YELLOW}正在停止飞书服务...${NC}"

# 查找并停止进程
if lsof -ti:8000 >/dev/null 2>&1; then
    lsof -ti:8000 | xargs kill -15
    echo -e "${GREEN}✅ 服务已停止${NC}"
else
    echo -e "${YELLOW}⚠️  没有运行在端口8000的服务${NC}"
fi

# 如果使用systemd
if systemctl is-active --quiet feishu-bot; then
    sudo systemctl stop feishu-bot
    echo -e "${GREEN}✅ Systemd服务已停止${NC}"
fi

echo -e "${GREEN}完成${NC}"
