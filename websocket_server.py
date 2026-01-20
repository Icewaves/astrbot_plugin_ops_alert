"""
WebSocket 服务器

基于 aiohttp 的 WebSocket 服务器，支持长连接、心跳和多客户端
"""
import asyncio
import json
from typing import Callable, Optional, List
from aiohttp import web, WSMsgType
from astrbot.api import logger


class WebSocketServer:
    """WebSocket 服务器
    
    提供 WebSocket 端点接收告警数据，支持多客户端连接和心跳机制
    """
    
    # 必需字段列表（与 AlertParser 保持一致）
    REQUIRED_FIELDS = ["alert_id", "level", "title", "description", "timestamp"]
    
    def __init__(self, port: int, alert_handler: Callable, heartbeat_interval: int = 30):
        """初始化 WebSocket 服务器
        
        Args:
            port: 监听端口
            alert_handler: 告警处理回调函数，接收解析后的字典数据
            heartbeat_interval: 心跳间隔（秒），默认 30 秒
        """
        self.port = port
        self.alert_handler = alert_handler
        self.heartbeat_interval = heartbeat_interval
        self.app: Optional[web.Application] = None
        self.runner: Optional[web.AppRunner] = None
        self.site: Optional[web.TCPSite] = None
        self.connections: List[web.WebSocketResponse] = []
        self.heartbeat_tasks: List[asyncio.Task] = []
    
    def _validate_alert_data(self, data: dict) -> tuple[bool, Optional[str]]:
        """验证告警数据
        
        Args:
            data: 待验证的字典数据
            
        Returns:
            tuple[bool, Optional[str]]: (是否有效, 错误信息)
        """
        # 检查是否为字典
        if not isinstance(data, dict):
            return False, "Data must be a dictionary"
        
        # 检查必需字段
        missing_fields = []
        for field in self.REQUIRED_FIELDS:
            if field not in data:
                missing_fields.append(field)
        
        if missing_fields:
            return False, f"Missing required fields: {', '.join(missing_fields)}"
        
        # 检查字段值类型和是否为空
        invalid_fields = []
        for field in self.REQUIRED_FIELDS:
            value = data[field]
            # 检查类型是否为字符串
            if not isinstance(value, str):
                invalid_fields.append(f"{field} (must be string, got {type(value).__name__})")
                continue
            # 检查是否为空字符串
            if not value.strip():
                invalid_fields.append(f"{field} (empty)")
        
        if invalid_fields:
            return False, f"Invalid fields: {', '.join(invalid_fields)}"
        
        return True, None
    
    async def heartbeat_task(self, ws: web.WebSocketResponse) -> None:
        """心跳任务，定期发送 ping
        
        Args:
            ws: WebSocket 连接对象
        """
        try:
            while not ws.closed:
                await asyncio.sleep(self.heartbeat_interval)
                if not ws.closed:
                    await ws.ping()
                    logger.debug(f"发送心跳 ping 到客户端")
        except asyncio.CancelledError:
            logger.debug("心跳任务被取消")
        except Exception as e:
            logger.error(f"心跳任务发生错误: {e}", exc_info=True)
    
    async def handle_websocket(self, request: web.Request) -> web.WebSocketResponse:
        """处理 /alert/ws WebSocket 连接
        
        Args:
            request: aiohttp 请求对象
            
        Returns:
            web.WebSocketResponse: WebSocket 响应对象
        """
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        
        # 添加到连接列表
        self.connections.append(ws)
        logger.info(f"WebSocket 客户端已连接，当前连接数: {len(self.connections)}")
        
        # 发送欢迎消息
        try:
            await ws.send_json({
                "type": "welcome",
                "message": "Connected to alert server"
            })
        except Exception as e:
            logger.error(f"发送欢迎消息失败: {e}")
        
        # 启动心跳任务
        heartbeat = asyncio.create_task(self.heartbeat_task(ws))
        self.heartbeat_tasks.append(heartbeat)
        
        try:
            # 处理消息循环
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    # 处理文本消息
                    try:
                        # 解析 JSON
                        data = json.loads(msg.data)
                        
                        # 验证告警数据
                        is_valid, error_message = self._validate_alert_data(data)
                        if not is_valid:
                            logger.warning(f"WebSocket 接收到无效的告警数据: {error_message}")
                            await ws.send_json({
                                "type": "error",
                                "message": error_message
                            })
                            continue
                        
                        # 记录接收到的告警
                        logger.info(f"WebSocket 接收到告警数据: alert_id={data.get('alert_id', 'unknown')}")
                        
                        # 调用告警处理器
                        await self.alert_handler(data)
                        
                        # 发送成功响应
                        await ws.send_json({
                            "type": "success",
                            "message": "Alert received"
                        })
                        
                    except json.JSONDecodeError as e:
                        logger.warning(f"WebSocket 接收到无效的 JSON 数据: {e}")
                        await ws.send_json({
                            "type": "error",
                            "message": f"Invalid JSON: {str(e)}"
                        })
                    except Exception as e:
                        logger.error(f"处理 WebSocket 消息时发生错误: {e}", exc_info=True)
                        await ws.send_json({
                            "type": "error",
                            "message": f"Internal server error: {str(e)}"
                        })
                
                elif msg.type == WSMsgType.PONG:
                    # 收到 pong 响应
                    logger.debug("收到客户端 pong 响应")
                
                elif msg.type == WSMsgType.ERROR:
                    logger.error(f"WebSocket 连接错误: {ws.exception()}")
                    break
        
        except Exception as e:
            logger.error(f"WebSocket 连接处理异常: {e}", exc_info=True)
        
        finally:
            # 清理连接
            if ws in self.connections:
                self.connections.remove(ws)
            
            # 取消心跳任务
            heartbeat.cancel()
            if heartbeat in self.heartbeat_tasks:
                self.heartbeat_tasks.remove(heartbeat)
            
            logger.info(f"WebSocket 客户端已断开，当前连接数: {len(self.connections)}")
        
        return ws
    
    async def start(self) -> None:
        """启动 WebSocket 服务器
        
        使用后台任务启动服务器，不阻塞主线程
        """
        try:
            # 创建 aiohttp 应用
            self.app = web.Application()
            
            # 注册路由
            self.app.router.add_get('/alert/ws', self.handle_websocket)
            
            # 创建 runner
            self.runner = web.AppRunner(self.app)
            await self.runner.setup()
            
            # 创建 TCP site
            self.site = web.TCPSite(self.runner, '0.0.0.0', self.port)
            await self.site.start()
            
            logger.info(f"WebSocket 服务器已启动，监听端口 {self.port}")
            
        except Exception as e:
            logger.error(f"启动 WebSocket 服务器失败: {e}", exc_info=True)
            raise
    
    async def stop(self) -> None:
        """优雅关闭服务器
        
        关闭所有连接、取消心跳任务，然后关闭服务器
        """
        try:
            logger.info("正在关闭 WebSocket 服务器...")
            
            # 取消所有心跳任务
            for task in self.heartbeat_tasks:
                task.cancel()
            
            # 等待所有心跳任务完成
            if self.heartbeat_tasks:
                await asyncio.gather(*self.heartbeat_tasks, return_exceptions=True)
            self.heartbeat_tasks.clear()
            
            # 关闭所有连接
            for ws in self.connections[:]:  # 使用副本避免迭代时修改
                await ws.close()
            self.connections.clear()
            
            # 关闭 site
            if self.site:
                await self.site.stop()
                self.site = None
            
            # 关闭 runner
            if self.runner:
                await self.runner.cleanup()
                self.runner = None
            
            # 清理 app
            if self.app:
                await self.app.cleanup()
                self.app = None
            
            logger.info("WebSocket 服务器已关闭")
            
        except Exception as e:
            logger.error(f"关闭 WebSocket 服务器时发生错误: {e}", exc_info=True)
