"""
飞书消息处理器（增强版）
用于接收和处理飞书消息，支持文本、图片等多种消息类型
"""
from typing import Dict, Any, Optional
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
import json
import hashlib
import asyncio
from datetime import datetime
import requests

# Agent 相关导入
from agents.agent import build_agent
from coze_coding_utils.runtime_ctx.context import new_context
from coze_workload_identity import Client


app = FastAPI(title="财务智能助手 - 飞书接口")

# Agent 实例（全局单例）
_agent_instance = None


def get_agent():
    """获取 Agent 单例实例"""
    global _agent_instance
    if _agent_instance is None:
        _agent_instance = build_agent()
    return _agent_instance


def get_feishu_access_token() -> str:
    """获取飞书访问令牌"""
    try:
        client = Client()
        token = client.get_integration_credential("integration-feishu-base")
        return token
    except Exception:
        # 如果没有配置集成，返回空字符串（仅用于webhook模式）
        return ""


async def get_image_url_from_feishu(image_key: str) -> Optional[str]:
    """
    从飞书获取图片的临时下载链接
    
    Args:
        image_key: 飞书图片key
    
    Returns:
        图片的临时下载URL
    """
    try:
        access_token = get_feishu_access_token()
        
        if not access_token:
            # 如果没有配置access_token，返回一个提示信息
            return None
        
        # 调用飞书API获取图片下载链接
        url = f"https://open.feishu.cn/open-apis/im/v1/messages/{image_key}/resources/image"
        
        headers = {
            "Authorization": f"Bearer {access_token}"
        }
        
        response = requests.get(url, headers=headers, timeout=10)
        
        if response.status_code == 200:
            result = response.json()
            if result.get("code") == 0:
                # 返回临时下载链接
                return result.get("data", {}).get("image_url")
        
        return None
        
    except Exception as e:
        print(f"获取飞书图片链接失败: {str(e)}")
        return None


async def process_message_with_agent(user_message: str, user_id: str = "default") -> str:
    """
    使用 Agent 处理用户消息
    
    Args:
        user_message: 用户消息内容
        user_id: 用户ID（用于会话隔离）
    
    Returns:
        Agent 的回复
    """
    try:
        agent = get_agent()
        ctx = new_context(method="feishu_chat")
        
        # 构建消息
        from langchain_core.messages import HumanMessage
        
        config = {
            "configurable": {
                "thread_id": user_id  # 使用 user_id 作为会话ID
            }
        }
        
        # 调用 Agent
        result = agent.invoke(
            {"messages": [HumanMessage(content=user_message)]},
            config=config
        )
        
        # 提取回复内容
        if result and "messages" in result:
            last_message = result["messages"][-1]
            content = last_message.content
            
            # 处理不同类型的内容
            if isinstance(content, str):
                return content
            elif isinstance(content, list):
                # 如果是列表，提取文本部分
                text_parts = []
                for item in content:
                    if isinstance(item, dict) and item.get("type") == "text":
                        text_parts.append(item.get("text", ""))
                    elif isinstance(item, str):
                        text_parts.append(item)
                return "\n".join(text_parts)
            else:
                return str(content)
        
        return "抱歉，我暂时无法处理您的请求，请稍后再试。"
        
    except Exception as e:
        return f"处理消息时发生错误: {str(e)}"


@app.post("/feishu/webhook")
async def feishu_webhook(request: Request):
    """
    飞书事件回调接口（增强版）
    
    支持：
    - 文本消息
    - 图片消息（发票识别）
    """
    try:
        # 获取请求体
        body = await request.body()
        data = json.loads(body)
        
        # 处理 URL 验证（飞书首次配置时会发送验证请求）
        if data.get("type") == "url_verification":
            challenge = data.get("challenge", "")
            return JSONResponse(content={"challenge": challenge})
        
        # 处理消息事件
        if data.get("type") == "event_callback":
            event = data.get("event", {})
            msg_type = event.get("msg_type", "")
            
            # 获取发送者信息
            sender = event.get("sender", {})
            sender_id = sender.get("sender_id", {})
            user_id = sender_id.get("user_id", sender_id.get("open_id", "unknown"))
            
            # ============ 处理文本消息 ============
            if msg_type == "text":
                # 获取消息内容
                message_content = event.get("message", {})
                content_str = message_content.get("content", "{}")
                
                # 解析消息内容
                try:
                    content_obj = json.loads(content_str)
                    user_message = content_obj.get("text", content_str)
                except:
                    user_message = content_str
                
                # 使用 Agent 处理消息
                response = await process_message_with_agent(user_message, user_id)
                
                # 返回响应
                return JSONResponse(content={
                    "msg_type": "text",
                    "content": {
                        "text": response
                    }
                })
            
            # ============ 处理图片消息（发票识别） ============
            elif msg_type == "image":
                # 获取消息内容
                message_content = event.get("message", {})
                content_str = message_content.get("content", "{}")
                
                try:
                    content_obj = json.loads(content_str)
                    image_key = content_obj.get("image_key", "")
                    
                    if image_key:
                        # 构建发票识别提示词
                        # 注意：由于飞书图片需要特殊处理，这里使用一个简化的方案
                        # 实际部署时需要配置飞书应用权限来获取图片URL
                        
                        # 方案1：提示用户使用公网图片URL
                        response = """📷 检测到您发送了图片！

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
- 确保图片清晰，发票四角完整可见

需要帮助？发送"帮助"查看更多指令。"""
                        
                        return JSONResponse(content={
                            "msg_type": "text",
                            "content": {
                                "text": response
                            }
                        })
                    else:
                        return JSONResponse(content={
                            "msg_type": "text",
                            "content": {
                                "text": "未能识别到图片信息，请重试"
                            }
                        })
                        
                except json.JSONDecodeError:
                    return JSONResponse(content={
                        "msg_type": "text",
                        "content": {
                            "text": "图片消息格式错误"
                        }
                    })
            
            # ============ 处理富文本消息 ============
            elif msg_type == "post":
                # 获取富文本内容
                message_content = event.get("message", {})
                content_str = message_content.get("content", "{}")
                
                try:
                    content_obj = json.loads(content_str)
                    # 提取富文本中的纯文本
                    text_content = ""
                    post_content = content_obj.get("zh_cn", {}).get("content", [])
                    for paragraph in post_content:
                        for item in paragraph:
                            if item.get("tag") == "text":
                                text_content += item.get("text", "")
                    
                    if text_content:
                        response = await process_message_with_agent(text_content, user_id)
                        return JSONResponse(content={
                            "msg_type": "text",
                            "content": {
                                "text": response
                            }
                        })
                except:
                    pass
                
                return JSONResponse(content={
                    "msg_type": "text",
                    "content": {
                        "text": "收到富文本消息，但无法解析内容"
                    }
                })
        
        # 其他事件类型
        return JSONResponse(content={"status": "ok"})
        
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/feishu/card")
async def feishu_card_callback(request: Request):
    """
    飞书卡片消息回调接口
    
    处理用户点击卡片按钮等交互事件
    """
    try:
        body = await request.body()
        data = json.loads(body)
        
        # 处理卡片交互
        action = data.get("action", {})
        user_id = data.get("user_id", "unknown")
        
        # 根据 action 类型处理
        action_value = action.get("value", {})
        action_type = action_value.get("type", "")
        
        if action_type == "approve_reimbursement":
            # 批准报销
            reimbursement_id = action_value.get("reimbursement_id")
            reviewer = action_value.get("reviewer", "审核人")
            response = await process_message_with_agent(
                f"批准报销申请 {reimbursement_id}，审核人是{reviewer}",
                user_id
            )
        elif action_type == "reject_reimbursement":
            # 拒绝报销
            reimbursement_id = action_value.get("reimbursement_id")
            reviewer = action_value.get("reviewer", "审核人")
            reason = action_value.get("reason", "未提供原因")
            response = await process_message_with_agent(
                f"拒绝报销申请 {reimbursement_id}，审核人是{reviewer}，原因是：{reason}",
                user_id
            )
        else:
            response = "未知的操作类型"
        
        return JSONResponse(content={
            "toast": {
                "type": "success",
                "content": response
            }
        })
        
    except Exception as e:
        return JSONResponse(content={
            "toast": {
                "type": "error",
                "content": f"处理失败: {str(e)}"
            }
        })


@app.get("/health")
async def health_check():
    """健康检查接口"""
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}


@app.get("/")
async def root():
    """根路径"""
    return {
        "name": "学校财务智能助手",
        "version": "1.1.0",
        "description": "基于 LangGraph 的智能财务助手，支持飞书集成",
        "features": [
            "文本消息处理",
            "图片消息接收（发票识别）",
            "富文本消息处理",
            "卡片交互"
        ],
        "endpoints": {
            "webhook": "/feishu/webhook",
            "card": "/feishu/card",
            "health": "/health"
        }
    }


# 用于直接运行的入口
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
