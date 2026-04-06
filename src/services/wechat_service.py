"""
微信公众号集成服务
处理微信消息并与Agent交互
"""
import hashlib
import time
import xml.etree.ElementTree as ET
from typing import Optional, Dict, Any
from fastapi import Request
import logging

logger = logging.getLogger(__name__)


class WeChatService:
    """微信公众号服务"""
    
    def __init__(self, token: str, encoding_aes_key: str = None, app_id: str = None):
        """
        初始化微信服务
        
        Args:
            token: 微信公众号配置的Token
            encoding_aes_key: 消息加密密钥（可选，安全模式下需要）
            app_id: 微信公众号AppID
        """
        self.token = token
        self.encoding_aes_key = encoding_aes_key
        self.app_id = app_id
    
    def verify_signature(self, signature: str, timestamp: str, nonce: str) -> bool:
        """
        验证微信服务器签名
        
        Args:
            signature: 微信发送的签名
            timestamp: 时间戳
            nonce: 随机数
            
        Returns:
            签名是否有效
        """
        try:
            # 将token、timestamp、nonce三个参数进行字典序排序
            params = [self.token, timestamp, nonce]
            params.sort()
            
            # 将三个参数字符串拼接成一个字符串
            temp_str = "".join(params)
            
            # 进行sha1加密
            hash_sha1 = hashlib.sha1(temp_str.encode('utf-8')).hexdigest()
            
            # 与signature对比
            return hash_sha1 == signature
        except Exception as e:
            logger.error(f"验证签名失败: {e}")
            return False
    
    def parse_message(self, xml_data: str) -> Dict[str, Any]:
        """
        解析微信消息XML
        
        Args:
            xml_data: 微信发送的XML消息
            
        Returns:
            解析后的消息字典
        """
        try:
            root = ET.fromstring(xml_data)
            message = {}
            
            for child in root:
                message[child.tag] = child.text
            
            return message
        except Exception as e:
            logger.error(f"解析消息失败: {e}")
            return {}
    
    def build_text_response(self, to_user: str, from_user: str, content: str) -> str:
        """
        构建文本回复消息
        
        Args:
            to_user: 接收方OpenID
            from_user: 开发者公众号ID
            content: 回复内容
            
        Returns:
            XML格式的回复消息
        """
        timestamp = int(time.time())
        
        # 限制回复内容长度（微信限制2048字节）
        if len(content.encode('utf-8')) > 2000:
            content = content[:600] + "...\n\n回复内容过长，请查看完整报告或导出Excel文件。"
        
        response = f"""<xml>
    <ToUserName><![CDATA[{to_user}]]></ToUserName>
    <FromUserName><![CDATA[{from_user}]]></FromUserName>
    <CreateTime>{timestamp}</CreateTime>
    <MsgType><![CDATA[text]]></MsgType>
    <Content><![CDATA[{content}]]></Content>
</xml>"""
        return response
    
    def build_news_response(self, to_user: str, from_user: str, articles: list) -> str:
        """
        构建图文回复消息
        
        Args:
            to_user: 接收方OpenID
            from_user: 开发者公众号ID
            articles: 文章列表，每篇文章包含title, description, picurl, url
            
        Returns:
            XML格式的图文回复消息
        """
        timestamp = int(time.time())
        article_count = len(articles)
        
        articles_xml = ""
        for article in articles[:8]:  # 最多8条
            articles_xml += f"""
    <item>
        <Title><![CDATA[{article.get('title', '')}]]></Title>
        <Description><![CDATA[{article.get('description', '')}]]></Description>
        <PicUrl><![CDATA[{article.get('picurl', '')}]]></PicUrl>
        <Url><![CDATA[{article.get('url', '')}]]></Url>
    </item>"""
        
        response = f"""<xml>
    <ToUserName><![CDATA[{to_user}]]></ToUserName>
    <FromUserName><![CDATA[{from_user}]]></FromUserName>
    <CreateTime>{timestamp}</CreateTime>
    <MsgType><![CDATA[news]]></MsgType>
    <ArticleCount>{article_count}</ArticleCount>
    <Articles>{articles_xml}
    </Articles>
</xml>"""
        return response


class WeChatMessageHandler:
    """微信消息处理器"""
    
    def __init__(self, graph_service):
        """
        初始化消息处理器
        
        Args:
            graph_service: Agent图服务实例
        """
        self.graph_service = graph_service
        self.user_sessions: Dict[str, Dict] = {}  # 用户会话管理
    
    async def handle_message(self, message: Dict[str, Any]) -> str:
        """
        处理微信消息并返回回复
        
        Args:
            message: 解析后的微信消息
            
        Returns:
            回复内容
        """
        msg_type = message.get('MsgType', '')
        from_user = message.get('FromUserName', '')
        to_user = message.get('ToUserName', '')
        
        logger.info(f"收到消息 - 类型: {msg_type}, 用户: {from_user}")
        
        if msg_type == 'text':
            # 文本消息
            content = message.get('Content', '')
            return await self._handle_text_message(from_user, to_user, content)
        
        elif msg_type == 'image':
            # 图片消息
            pic_url = message.get('PicUrl', '')
            return await self._handle_image_message(from_user, to_user, pic_url)
        
        elif msg_type == 'event':
            # 事件消息
            event = message.get('Event', '')
            return await self._handle_event(from_user, to_user, event, message)
        
        else:
            return "暂不支持此类型消息，请发送文字内容。"
    
    async def _handle_text_message(self, from_user: str, to_user: str, content: str) -> str:
        """处理文本消息"""
        try:
            # 调用Agent处理
            payload = {"text": content}
            result = await self.graph_service.run(payload)
            
            # 提取回复内容
            if isinstance(result, dict):
                response_text = result.get('text', str(result))
            else:
                response_text = str(result)
            
            return response_text
            
        except Exception as e:
            logger.error(f"处理文本消息失败: {e}")
            return f"处理请求时出错，请稍后重试。"
    
    async def _handle_image_message(self, from_user: str, to_user: str, pic_url: str) -> str:
        """处理图片消息"""
        try:
            # 调用Agent处理图片（如发票识别）
            payload = {"text": f"请识别这张图片: {pic_url}", "image_url": pic_url}
            result = await self.graph_service.run(payload)
            
            if isinstance(result, dict):
                response_text = result.get('text', str(result))
            else:
                response_text = str(result)
            
            return response_text
            
        except Exception as e:
            logger.error(f"处理图片消息失败: {e}")
            return "图片处理失败，请稍后重试。"
    
    async def _handle_event(self, from_user: str, to_user: str, event: str, message: Dict) -> str:
        """处理事件消息"""
        if event == 'subscribe':
            # 关注事件
            return """欢迎关注学校财务智能助手！

我可以帮助您：
📊 查询支出情况
💰 学费对账管理
🎫 发票审核
📄 生成财务报表

直接发送文字消息即可开始使用！"""
        
        elif event == 'unsubscribe':
            # 取消关注事件
            logger.info(f"用户取消关注: {from_user}")
            return ""
        
        elif event == 'CLICK':
            # 菜单点击事件
            event_key = message.get('EventKey', '')
            return await self._handle_menu_click(from_user, to_user, event_key)
        
        return ""
    
    async def _handle_menu_click(self, from_user: str, to_user: str, event_key: str) -> str:
        """处理菜单点击事件"""
        menu_handlers = {
            'QUERY_EXPENSE': "查询本月支出",
            'QUERY_RECONCILIATION': "执行双账核对",
            'HELP': "使用帮助"
        }
        
        query = menu_handlers.get(event_key, "未知操作")
        
        # 调用Agent处理
        payload = {"text": query}
        result = await self.graph_service.run(payload)
        
        if isinstance(result, dict):
            return result.get('text', str(result))
        return str(result)
