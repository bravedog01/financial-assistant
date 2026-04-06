# 微信与飞书集成完整指南

> 让用户通过微信或飞书与财务智能助手实时交互

---

## 📋 目录

- [方案概览](#方案概览)
- [飞书集成](#飞书集成)
- [微信集成](#微信集成)
- [功能对比](#功能对比)
- [最佳实践](#最佳实践)

---

## 方案概览

### 可用方案对比

| 方案 | 平台 | 交互方式 | 配置难度 | 推荐指数 |
|-----|------|---------|---------|----------|
| **飞书Webhook** | 飞书 | 群聊机器人推送 | ⭐ 简单 | ⭐⭐⭐⭐⭐ |
| **飞书事件订阅** | 飞书 | 双向对话 | ⭐⭐⭐ 中等 | ⭐⭐⭐⭐⭐ |
| **企业微信Webhook** | 企业微信 | 群聊机器人推送 | ⭐ 简单 | ⭐⭐⭐⭐ |
| **微信公众号** | 微信 | 图文消息发布 | ⭐⭐⭐⭐ 复杂 | ⭐⭐ (非实时交互) |

### 推荐方案

1. **立即可用**：飞书Webhook推送（已实现）
2. **完整体验**：飞书事件订阅（双向对话）
3. **企业内部**：企业微信Webhook推送
4. **对外宣传**：微信公众号文章发布

---

## 飞书集成

### 方案一：Webhook推送（推荐入门）

#### 特点
- ✅ 配置简单，5分钟可用
- ✅ 无需公网IP或域名
- ✅ 适合主动推送通知
- ❌ 仅支持单向消息（Agent → 飞书群）
- ❌ 用户无法在飞书中直接回复

#### 配置步骤

##### 1. 创建飞书群聊机器人

1. 打开飞书群聊
2. 点击群设置 → 群机器人 → 添加机器人
3. 选择"自定义机器人"
4. 设置机器人名称（如：财务助手）
5. 复制 **Webhook地址**

##### 2. 配置Webhook URL

**方式1：本地配置文件（推荐）**

```bash
# 创建配置目录
mkdir -p assets/config

# 创建配置文件
cat > assets/config/feishu_config.json <<EOF
{
  "webhook_url": "https://open.feishu.cn/open-apis/bot/v2/hook/your-webhook-key"
}
EOF
```

**方式2：使用Coze集成（高级）**

```python
# 通过Coze平台配置飞书集成
# 集成ID: integration-feishu-message
# 无需手动配置，自动获取webhook_url
```

##### 3. 使用示例

**发送文本消息**
```python
from tools.feishu_tools import send_feishu_text_message

# 在Agent中使用工具
result = send_feishu_text_message("预算审批已通过！")
```

**发送富文本消息**
```python
from tools.feishu_tools import send_feishu_rich_message

result = send_feishu_rich_message(
    title="报销审核通知",
    content="您的报销申请已通过审核",
    link_url="https://example.com/detail",
    link_text="查看详情"
)
```

**发送卡片消息**
```python
from tools.feishu_tools import send_feishu_card_message

result = send_feishu_card_message(
    title="预算预警",
    content="本月预算已使用80%",
    button_text="查看详情",
    button_url="https://example.com/budget"
)
```

**发送预算预警**
```python
from tools.feishu_tools import send_budget_alert_to_feishu

result = send_budget_alert_to_feishu(
    department="教务处",
    category="办公用品",
    budget_amount=10000.0,
    used_amount=8500.0,
    execution_rate=85.0
)
```

---

### 方案二：事件订阅（完整双向对话）

#### 特点
- ✅ 支持双向对话
- ✅ 用户可在飞书中直接与Agent交互
- ✅ 支持文本、图片、富文本等多种消息类型
- ✅ 完整的对话体验
- ❌ 需要公网可访问的服务器
- ❌ 配置相对复杂

#### 架构说明

```
用户 → 飞书群聊 → 飞书服务器 → 您的服务器(FastAPI) → Agent → 飞书群聊 → 用户
```

#### 配置步骤

##### 1. 创建飞书企业自建应用

1. 访问 [飞书开放平台](https://open.feishu.cn/)
2. 创建企业自建应用
3. 记录 **App ID** 和 **App Secret**
4. 开通权限：
   - `im:message` - 获取与发送消息
   - `im:message:send_as_bot` - 以应用身份发消息
   - `im:resource` - 获取图片资源

##### 2. 部署FastAPI服务

**服务已准备好，位于 `src/handlers/feishu_handler.py`**

```bash
# 启动服务
cd /workspace/projects
python src/handlers/feishu_handler.py
```

服务将在 `http://0.0.0.0:8000` 启动

##### 3. 暴露公网访问

**使用Cloudflare Tunnel（推荐）**

```bash
# 安装cloudflared
curl -L https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 -o cloudflared
chmod +x cloudflared

# 启动隧道
./cloudflared tunnel --url http://localhost:8000
```

会得到类似 `https://xxx.trycloudflare.com` 的公网地址

**使用ngrok**

```bash
# 安装ngrok
# 参考 docs/NGROK_INSTALL_GUIDE.md

# 启动隧道
ngrok http 8000
```

**使用localtunnel**

```bash
# 安装
npm install -g localtunnel

# 启动隧道
lt --port 8000
```

##### 4. 配置飞书事件订阅

1. 进入飞书应用后台
2. 找到"事件订阅"设置
3. 配置 **请求网址**：`https://your-domain.com/feishu/webhook`
4. 添加事件：
   - `im.message.receive_v1` - 接收消息
5. 发布应用版本

##### 5. 将机器人添加到群聊

1. 在飞书群聊中添加机器人
2. 选择您创建的企业自建应用
3. 开始对话！

#### 支持的消息类型

| 消息类型 | 支持状态 | 说明 |
|---------|---------|------|
| 文本消息 | ✅ 完全支持 | 直接对话 |
| 图片消息 | ✅ 支持 | 发票识别引导 |
| 富文本消息 | ✅ 支持 | 解析文本内容 |
| 卡片交互 | ✅ 支持 | 按钮点击回调 |

#### 测试示例

**文本对话**
```
用户: 查询本月预算
助手: 本月预算执行情况如下...
```

**发票识别**
```
用户: [发送图片]
助手: 📷 检测到您发送了图片！
     为了识别发票，请使用以下方式...
```

**报销申请**
```
用户: 申请报销，金额500元，办公用品采购
助手: 已创建报销申请，编号：123
```

---

## 微信集成

### 方案一：企业微信机器人（推荐）

#### 特点
- ✅ 配置简单，与飞书Webhook类似
- ✅ 适合企业内部使用
- ✅ 支持多种消息类型
- ❌ 仅支持单向推送
- ❌ 仅限企业微信用户

#### 配置步骤

##### 1. 创建企业微信群聊机器人

1. 打开企业微信群聊
2. 点击群设置 → 群机器人 → 添加机器人
3. 复制 **Webhook地址**

##### 2. 使用Coze集成

```python
from coze_workload_identity import Client
import requests
import json

# 获取webhook_key
client = Client()
credential = client.get_integration_credential("integration-wechat-bot")
webhook_key = json.loads(credential)["webhook_key"]

# 发送文本消息
url = f"https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key={webhook_key}"
payload = {
    "msgtype": "text",
    "text": {
        "content": "预算审批已通过！"
    }
}
response = requests.post(url, json=payload)
```

##### 3. 完整示例工具

**创建 `src/tools/wechat_tools.py`**

```python
from langchain.tools import tool, ToolRuntime
from typing import Optional, Dict, Any, List
from cozeloop.decorator import observe
import requests
import json
import base64
import hashlib
from coze_workload_identity import Client


def _get_webhook_key() -> str:
    """获取企业微信机器人webhook_key"""
    client = Client()
    credential = client.get_integration_credential("integration-wechat-bot")
    webhook_key = json.loads(credential)["webhook_key"]
    
    # 如果是完整URL，提取key参数
    if "https" in webhook_key:
        import re
        match = re.search(r"key=([a-zA-Z0-9-]+)", webhook_key)
        if match:
            return match.group(1)
    
    return webhook_key


@tool
@observe
def send_wechat_text_message(
    text: str,
    mentioned_list: Optional[List[str]] = None,
    runtime: ToolRuntime = None
) -> str:
    """
    向企业微信群发送文本消息
    
    Args:
        text: 消息文本内容
        mentioned_list: @的用户ID列表（可选，支持"@all"）
    
    Returns:
        发送结果
    """
    try:
        webhook_key = _get_webhook_key()
        url = f"https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key={webhook_key}"
        
        payload = {
            "msgtype": "text",
            "text": {
                "content": text
            }
        }
        
        if mentioned_list:
            payload["text"]["mentioned_list"] = mentioned_list
        
        response = requests.post(url, json=payload, timeout=10)
        result = response.json()
        
        if result.get("errcode") == 0:
            return "✅ 企业微信消息发送成功"
        else:
            return f"❌ 发送失败: {result}"
            
    except Exception as e:
        return f"❌ 发送消息时发生错误: {str(e)}"


@tool
@observe
def send_wechat_markdown_message(
    content: str,
    runtime: ToolRuntime = None
) -> str:
    """
    向企业微信群发送Markdown消息
    
    Args:
        content: Markdown格式内容
    
    Returns:
        发送结果
    """
    try:
        webhook_key = _get_webhook_key()
        url = f"https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key={webhook_key}"
        
        payload = {
            "msgtype": "markdown",
            "markdown": {
                "content": content
            }
        }
        
        response = requests.post(url, json=payload, timeout=10)
        result = response.json()
        
        if result.get("errcode") == 0:
            return "✅ Markdown消息发送成功"
        else:
            return f"❌ 发送失败: {result}"
            
    except Exception as e:
        return f"❌ 发送消息时发生错误: {str(e)}"


@tool
@observe
def send_wechat_image_message(
    image_url: str,
    runtime: ToolRuntime = None
) -> str:
    """
    向企业微信群发送图片消息
    
    Args:
        image_url: 图片URL地址
    
    Returns:
        发送结果
    """
    try:
        # 下载图片
        img_response = requests.get(image_url, timeout=30)
        img_response.raise_for_status()
        img_data = img_response.content
        
        # 转换为base64和md5
        b64 = base64.b64encode(img_data).decode("utf-8")
        md5 = hashlib.md5(img_data).hexdigest()
        
        webhook_key = _get_webhook_key()
        url = f"https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key={webhook_key}"
        
        payload = {
            "msgtype": "image",
            "image": {
                "base64": b64,
                "md5": md5
            }
        }
        
        response = requests.post(url, json=payload, timeout=10)
        result = response.json()
        
        if result.get("errcode") == 0:
            return "✅ 图片消息发送成功"
        else:
            return f"❌ 发送失败: {result}"
            
    except Exception as e:
        return f"❌ 发送图片时发生错误: {str(e)}"


@tool
@observe
def send_budget_alert_to_wechat(
    department: str,
    category: str,
    budget_amount: float,
    used_amount: float,
    execution_rate: float,
    runtime: ToolRuntime = None
) -> str:
    """
    发送预算超支预警到企业微信
    
    Args:
        department: 部门名称
        category: 预算类别
        budget_amount: 预算金额
        used_amount: 已使用金额
        execution_rate: 执行率（百分比）
    
    Returns:
        发送结果
    """
    try:
        webhook_key = _get_webhook_key()
        url = f"https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key={webhook_key}"
        
        remaining = budget_amount - used_amount
        
        # 根据执行率设置状态
        if execution_rate >= 100:
            status = "🔴 超支"
        elif execution_rate >= 80:
            status = "⚠️ 预警"
        else:
            status = "✅ 正常"
        
        content = f"""## 💰 预算预警通知
**部门**：{department}
**类别**：{category}
**状态**：{status}

> 预算金额：¥{budget_amount:,.2f}
> 已使用：¥{used_amount:,.2f}
> 剩余预算：¥{remaining:,.2f}
> 执行率：{execution_rate:.1f}%

请及时关注预算使用情况，合理控制支出。"""
        
        payload = {
            "msgtype": "markdown",
            "markdown": {
                "content": content
            }
        }
        
        response = requests.post(url, json=payload, timeout=10)
        result = response.json()
        
        if result.get("errcode") == 0:
            return "✅ 预算预警已发送到企业微信"
        else:
            return f"❌ 发送失败: {result}"
            
    except Exception as e:
        return f"❌ 发送预警时发生错误: {str(e)}"
```

---

### 方案二：微信公众号（非实时交互）

#### 特点
- ✅ 可触达所有微信用户
- ✅ 适合发布财务公告、报表
- ✅ 支持图文、视频等内容
- ❌ 不适合实时对话
- ❌ 需要微信认证
- ❌ 接口权限限制多

#### 适用场景

- 发布月度财务报表
- 推送预算执行情况
- 发布财务政策通知
- 财务知识科普文章

#### 使用方式

**已提供完整的公众号集成，详见微信公众号技能**

主要功能：
1. 生成图文消息
2. 创建草稿
3. 发布文章
4. 查询文章数据

**示例：发布财务月报**

```python
from tools.wechat_official_tools import WeChatOfficial

client = WeChatOfficial()

# 1. 生成封面图片
img_url = client.generate_image_by_prompt("财务报表封面，专业商务风格")

# 2. 上传永久素材
perm = client.upload_permanent_image(img_url)

# 3. 上传图文图片
news_img_url = client.upload_news_image(img_url)

# 4. 创建图文消息
content_html = f"""
<h1>2024年1月财务月报</h1>
<img src="{news_img_url}"/>
<p>本月预算执行情况良好...</p>
"""

article = {
    "title": "2024年1月财务月报",
    "content": content_html,
    "thumb_media_id": perm["media_id"],
    "digest": "本月预算执行率85%，各项支出正常"
}

media_id = client.add_draft([article])

# 5. 发布
publish_id = client.publish_draft(media_id)
```

---

## 功能对比

### 消息类型支持

| 功能 | 飞书Webhook | 飞书事件订阅 | 企业微信Webhook | 微信公众号 |
|-----|------------|------------|---------------|-----------|
| 文本消息 | ✅ | ✅ | ✅ | ❌ |
| 富文本消息 | ✅ | ✅ | ✅ (Markdown) | ✅ |
| 图片消息 | ✅ | ✅ | ✅ | ✅ |
| 卡片消息 | ✅ | ✅ | ✅ | ✅ |
| 双向对话 | ❌ | ✅ | ❌ | ❌ |
| 图片识别 | ❌ | ✅ | ❌ | ❌ |

### 使用场景推荐

| 场景 | 推荐方案 | 原因 |
|-----|---------|------|
| 预算预警通知 | 飞书Webhook | 快速推送，配置简单 |
| 报销审批通知 | 企业微信Webhook | 企业内部沟通 |
| 财务咨询对话 | 飞书事件订阅 | 双向交互体验好 |
| 发票识别处理 | 飞书事件订阅 | 支持图片消息 |
| 发布财务报表 | 微信公众号 | 可触达所有用户 |
| 预算查询对话 | 飞书事件订阅 | 交互式查询 |

---

## 最佳实践

### 1. 混合使用策略

**推荐配置：**

```
飞书事件订阅（主） + 企业微信Webhook（辅） + 微信公众号（公告）
```

- **日常对话**：使用飞书事件订阅，提供完整交互体验
- **企业通知**：使用企业微信Webhook，推送重要消息
- **月度公告**：使用微信公众号，发布正式报表

### 2. 消息格式建议

**文本消息**
```
✅ 预算审批已通过

审批编号：#12345
申请金额：¥5,000.00
审批时间：2024-01-15 14:30

查看详情：https://...
```

**卡片消息（飞书）**
```json
{
  "标题": "💰 预算预警",
  "内容": "本月预算已使用85%",
  "颜色": "yellow",
  "按钮": [
    {"文本": "查看详情", "链接": "..."},
    {"文本": "调整预算", "链接": "..."}
  ]
}
```

**Markdown消息（企业微信）**
```markdown
## 💰 预算预警通知

**部门**：教务处
**状态**：⚠️ 预警

> 预算金额：¥10,000
> 已使用：¥8,500
> 执行率：85%

[查看详情](https://...)
```

### 3. 错误处理

```python
try:
    result = send_feishu_text_message("测试消息")
    if "成功" in result:
        print("✅ 发送成功")
    else:
        print(f"⚠️ 发送失败: {result}")
except Exception as e:
    print(f"❌ 异常: {e}")
    # 降级方案：发送到备用渠道
    send_wechat_text_message("飞书消息发送失败，请检查配置")
```

### 4. 配置检查清单

**飞书Webhook**
- [ ] 创建飞书群聊机器人
- [ ] 复制Webhook地址
- [ ] 配置到 `assets/config/feishu_config.json`
- [ ] 测试发送消息

**飞书事件订阅**
- [ ] 创建飞书企业自建应用
- [ ] 开通必要权限
- [ ] 部署FastAPI服务
- [ ] 配置公网访问
- [ ] 配置事件订阅URL
- [ ] 将应用添加到群聊
- [ ] 测试对话功能

**企业微信Webhook**
- [ ] 创建企业微信群聊机器人
- [ ] 在Coze平台配置集成
- [ ] 测试发送消息

**微信公众号**
- [ ] 注册微信公众号
- [ ] 完成微信认证
- [ ] 在Coze平台配置集成
- [ ] 测试发布文章

---

## 快速开始

### 最快5分钟体验（飞书Webhook）

```bash
# 1. 配置Webhook URL
mkdir -p assets/config
cat > assets/config/feishu_config.json <<EOF
{
  "webhook_url": "你的飞书机器人Webhook地址"
}
EOF

# 2. 测试发送
python -c "
from tools.feishu_tools import send_feishu_text_message
print(send_feishu_text_message('财务助手已上线！'))
"
```

### 完整双向对话（飞书事件订阅）

```bash
# 1. 启动服务
python src/handlers/feishu_handler.py

# 2. 暴露公网访问
./cloudflared tunnel --url http://localhost:8000

# 3. 在飞书应用后台配置事件订阅URL
# https://your-domain.trycloudflare.com/feishu/webhook

# 4. 在群聊中与机器人对话
```

---

## 常见问题

### Q1: 飞书机器人不回复消息？

**检查项：**
1. 是否配置了事件订阅URL？
2. 服务是否正常运行？
3. 公网地址是否可访问？
4. 是否添加了正确的事件权限？

**解决方案：**
- 使用Webhook推送方案（立即可用）
- 参考 `docs/FEISHU_TROUBLESHOOTING.md`

### Q2: 企业微信消息发送失败？

**检查项：**
1. Webhook地址是否正确？
2. 是否在Coze平台配置了集成？
3. 消息格式是否符合规范？

**解决方案：**
```python
# 检查webhook_key
from coze_workload_identity import Client
client = Client()
credential = client.get_integration_credential("integration-wechat-bot")
print(credential)  # 确认能获取到凭证
```

### Q3: 如何同时使用多个群聊？

**飞书方案：**
```python
# 配置多个webhook
webhooks = {
    "财务群": "https://open.feishu.cn/.../hook/key1",
    "行政群": "https://open.feishu.cn/.../hook/key2"
}

# 根据场景选择发送
send_feishu_text_message("消息内容", webhook_url=webhooks["财务群"])
```

**企业微信方案：**
```python
# 在Coze平台配置多个集成
# integration-wechat-bot-finance
# integration-wechat-bot-admin
```

---

## 相关文档

- [飞书快速开始](./FEISHU_QUICK_START.md)
- [飞书事件订阅配置](./FEISHU_EVENT_SUBSCRIPTION_GUIDE.md)
- [飞书问题排查](./FEISHU_TROUBLESHOOTING.md)
- [飞书发票识别](./FEISHU_INVOICE_GUIDE.md)
- [API密钥来源说明](./API_KEY_SOURCE.md)

---

## 技术支持

如有问题，请查看：
1. 项目文档：`docs/` 目录
2. 代码示例：`src/tools/` 和 `src/handlers/`
3. 配置模板：`assets/config/`

---

**最后更新：2024-01-15**
