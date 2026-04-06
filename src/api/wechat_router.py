"""
微信公众号 API 路由
"""
import logging
from fastapi import APIRouter, Request, Query, HTTPException
from fastapi.responses import PlainTextResponse
from typing import Optional

from services.wechat_service import WeChatService, WeChatMessageHandler

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/wechat", tags=["微信公众号"])

# 微信服务实例（需要在启动时初始化）
wechat_service: Optional[WeChatService] = None
message_handler: Optional[WeChatMessageHandler] = None


def init_wechat(token: str, encoding_aes_key: str = None, app_id: str = None, graph_service=None):
    """
    初始化微信服务
    
    Args:
        token: 微信公众号Token
        encoding_aes_key: 消息加密密钥
        app_id: 微信公众号AppID
        graph_service: Agent图服务实例
    """
    global wechat_service, message_handler
    
    wechat_service = WeChatService(token, encoding_aes_key, app_id)
    if graph_service:
        message_handler = WeChatMessageHandler(graph_service)
    
    logger.info("微信公众号服务初始化完成")


@router.get("")
async def verify_wechat(
    signature: str = Query(..., description="微信签名"),
    timestamp: str = Query(..., description="时间戳"),
    nonce: str = Query(..., description="随机数"),
    echostr: str = Query(..., description="随机字符串")
):
    """
    微信服务器验证接口
    
    微信公众号后台配置的服务器URL会调用此接口进行验证
    """
    if not wechat_service:
        raise HTTPException(status_code=500, detail="微信服务未初始化")
    
    # 验证签名
    if wechat_service.verify_signature(signature, timestamp, nonce):
        logger.info("微信服务器验证成功")
        return PlainTextResponse(content=echostr)
    else:
        logger.warning("微信服务器验证失败")
        raise HTTPException(status_code=403, detail="签名验证失败")


@router.post("")
async def handle_wechat_message(request: Request):
    """
    处理微信消息
    
    接收微信推送的消息并返回回复
    """
    if not wechat_service or not message_handler:
        raise HTTPException(status_code=500, detail="微信服务未初始化")
    
    try:
        # 获取XML数据
        xml_data = await request.body()
        xml_str = xml_data.decode('utf-8')
        
        logger.info(f"收到微信消息: {xml_str[:500]}")
        
        # 解析消息
        message = wechat_service.parse_message(xml_str)
        
        if not message:
            return PlainTextResponse(content="success")
        
        # 处理消息
        from_user = message.get('FromUserName', '')
        to_user = message.get('ToUserName', '')
        
        response_content = await message_handler.handle_message(message)
        
        # 构建回复
        if response_content:
            response_xml = wechat_service.build_text_response(
                to_user=from_user,
                from_user=to_user,
                content=response_content
            )
            return PlainTextResponse(content=response_xml, media_type="application/xml")
        else:
            return PlainTextResponse(content="success")
            
    except Exception as e:
        logger.error(f"处理微信消息失败: {e}", exc_info=True)
        return PlainTextResponse(content="success")


@router.get("/status")
async def wechat_status():
    """微信服务状态检查"""
    return {
        "status": "ok" if wechat_service else "not_initialized",
        "message": "微信公众号服务运行中" if wechat_service else "微信公众号服务未初始化"
    }
