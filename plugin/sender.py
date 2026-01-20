"""
消息发送器

通过 AstrBot Context 发送消息到指定会话
"""
from typing import Dict, Any, Optional
import aiohttp
import json
import asyncio
from astrbot.api.star import Context
from astrbot.api.event import MessageChain
from astrbot.api import logger


class MessageSender:
    """消息发送器
    
    使用 AstrBot Context 将消息发送到指定的目标会话
    """
    
    def __init__(self, context: Context, recent_events: Optional[Dict[str, Any]] = None, 
                 max_retries: int = 2, retry_delay: float = 3.0):
        """初始化发送器
        
        Args:
            context: AstrBot Context 对象，用于发送消息
            recent_events: 最近的事件对象字典（可选）
            max_retries: 最大重试次数（默认 2 次）
            retry_delay: 重试延迟秒数（默认 3 秒）
        """
        self.context = context
        self.recent_events = recent_events or {}
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        logger.info(f"消息发送器初始化完成 (重试次数={max_retries}, 延迟={retry_delay}s)")
    
    async def send(self, target_session: str, message: str) -> bool:
        """发送消息到目标会话（带重试机制）
        
        优先尝试使用 event.send() 方法（适用于企业微信等平台）
        如果没有可用的 event 对象，则使用 context.send_message()
        
        Args:
            target_session: 目标会话的 unified_msg_origin
            message: 待发送的消息文本
            
        Returns:
            bool: 发送成功返回 True，失败返回 False
        """
        # 验证 target_session 不为空
        if not target_session or not target_session.strip():
            logger.warning("target_session 为空，跳过消息发送")
            return False
        
        # 带重试的发送逻辑
        for attempt in range(self.max_retries + 1):
            try:
                # 方法1：尝试使用保存的 event 对象发送（推荐，兼容性更好）
                if target_session in self.recent_events:
                    event = self.recent_events[target_session]
                    if attempt > 0:
                        logger.info(f"重试发送消息 (第 {attempt}/{self.max_retries} 次): target_session={target_session}")
                    else:
                        logger.info(f"使用 event.send() 方法发送消息: target_session={target_session}")
                    
                    await event.send(event.plain_result(message))
                    logger.info(f"消息发送成功 (event.send): target_session={target_session}")
                    return True
                
                # 方法2：使用 context.send_message()（某些平台可能不支持主动推送）
                if attempt > 0:
                    logger.info(f"重试发送消息 (第 {attempt}/{self.max_retries} 次): target_session={target_session}")
                else:
                    logger.info(f"使用 context.send_message() 方法发送消息: target_session={target_session}")
                
                message_chain = MessageChain().message(message)
                result = await self.context.send_message(target_session, message_chain)
                
                # 检查返回结果
                if result is False:
                    logger.warning(f"消息发送失败: target_session={target_session}, send_message 返回 False")
                    if attempt < self.max_retries:
                        await asyncio.sleep(self.retry_delay)
                        continue
                    return False
                
                logger.info(f"消息发送成功 (context.send_message): target_session={target_session}, result={result}")
                return True
                
            except Exception as e:
                error_msg = str(e)
                is_timeout = "Timeout" in error_msg or "retcode=1200" in error_msg
                
                if attempt < self.max_retries and is_timeout:
                    logger.warning(
                        f"消息发送超时，将在 {self.retry_delay}s 后重试 "
                        f"(第 {attempt + 1}/{self.max_retries + 1} 次): "
                        f"target_session={target_session}"
                    )
                    await asyncio.sleep(self.retry_delay)
                    continue
                else:
                    logger.error(
                        f"消息发送异常 (已重试 {attempt} 次): "
                        f"target_session={target_session}, error={error_msg}", 
                        exc_info=True
                    )
                    return False
        
        return False
    
    async def send_to_wecom_webhook(self, webhook_url: str, message: str) -> bool:
        """直接发送消息到企业微信 Webhook
        
        企业微信群机器人需要直接调用 webhook API，不能通过 AstrBot 适配器
        
        Args:
            webhook_url: 企业微信 webhook 地址
            message: 待发送的消息文本
            
        Returns:
            bool: 发送成功返回 True，失败返回 False
        """
        try:
            payload = {
                "msgtype": "text",
                "text": {
                    "content": message
                }
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.post(webhook_url, json=payload) as response:
                    result = await response.json()
                    
                    if result.get("errcode") == 0:
                        logger.info(f"企业微信 Webhook 消息发送成功: url={webhook_url[:50]}...")
                        return True
                    else:
                        logger.error(
                            f"企业微信 Webhook 消息发送失败: "
                            f"errcode={result.get('errcode')}, "
                            f"errmsg={result.get('errmsg')}"
                        )
                        return False
                        
        except Exception as e:
            logger.error(f"企业微信 Webhook 调用异常: {e}", exc_info=True)
            return False
