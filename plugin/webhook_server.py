"""
HTTP Webhook 服务器

基于 aiohttp 的 HTTP 服务器，接收 POST 请求并处理告警数据
"""
import asyncio
from typing import Callable, Optional
from aiohttp import web
from astrbot.api import logger


class WebhookServer:
    """HTTP Webhook 服务器
    
    提供 HTTP POST 端点接收告警数据
    """
    
    # 必需字段列表（与 AlertParser 保持一致）
    REQUIRED_FIELDS = ["alert_id", "level", "title", "description", "timestamp"]
    
    def __init__(self, port: int, alert_handler: Callable):
        """初始化 Webhook 服务器
        
        Args:
            port: 监听端口
            alert_handler: 告警处理回调函数，接收解析后的字典数据
        """
        self.port = port
        self.alert_handler = alert_handler
        self.app: Optional[web.Application] = None
        self.runner: Optional[web.AppRunner] = None
        self.site: Optional[web.TCPSite] = None
    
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
        
    async def handle_webhook(self, request: web.Request) -> web.Response:
        """处理 POST /alert/webhook 请求
        
        Args:
            request: aiohttp 请求对象
            
        Returns:
            web.Response: HTTP 响应
        """
        try:
            # 解析 JSON 请求体
            try:
                data = await request.json()
            except Exception as e:
                logger.warning(f"Webhook 接收到无效的 JSON 数据: {e}")
                return web.json_response(
                    {"status": "error", "message": f"Invalid JSON: {str(e)}"},
                    status=400
                )
            
            # 验证告警数据
            is_valid, error_message = self._validate_alert_data(data)
            if not is_valid:
                logger.warning(f"Webhook 接收到无效的告警数据: {error_message}")
                return web.json_response(
                    {"status": "error", "message": error_message},
                    status=400
                )
            
            # 记录接收到的告警
            logger.info(f"Webhook 接收到告警数据: alert_id={data.get('alert_id', 'unknown')}")
            
            # 调用告警处理器
            await self.alert_handler(data)
            
            # 返回成功响应
            return web.json_response(
                {"status": "ok", "message": "Alert received"},
                status=200
            )
            
        except Exception as e:
            logger.error(f"处理 Webhook 请求时发生错误: {e}", exc_info=True)
            return web.json_response(
                {"status": "error", "message": f"Internal server error: {str(e)}"},
                status=500
            )
    
    async def start(self) -> None:
        """启动 HTTP 服务器
        
        使用后台任务启动服务器，不阻塞主线程
        """
        try:
            logger.info(f"[DEBUG] 开始启动 Webhook 服务器，端口: {self.port}")
            
            # 创建 aiohttp 应用
            self.app = web.Application()
            logger.info(f"[DEBUG] aiohttp Application 已创建")
            
            # 注册路由
            self.app.router.add_post('/alert/webhook', self.handle_webhook)
            logger.info(f"[DEBUG] 路由已注册: POST /alert/webhook")
            
            # 创建 runner
            self.runner = web.AppRunner(self.app)
            await self.runner.setup()
            logger.info(f"[DEBUG] AppRunner 已设置")
            
            # 创建 TCP site
            self.site = web.TCPSite(self.runner, '0.0.0.0', self.port)
            logger.info(f"[DEBUG] TCPSite 已创建，准备启动监听 0.0.0.0:{self.port}")
            
            await self.site.start()
            logger.info(f"[DEBUG] TCPSite.start() 已完成")
            
            # 验证服务器状态
            logger.info(f"[DEBUG] 服务器状态 - app: {self.app is not None}, runner: {self.runner is not None}, site: {self.site is not None}")
            
            # 尝试获取监听的 socket 信息
            try:
                import socket
                # 创建测试连接验证端口是否真的在监听
                test_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                test_sock.settimeout(1)
                result = test_sock.connect_ex(('127.0.0.1', self.port))
                test_sock.close()
                if result == 0:
                    logger.info(f"[DEBUG] 端口 {self.port} 连接测试成功 - 服务器正在监听")
                else:
                    logger.error(f"[DEBUG] 端口 {self.port} 连接测试失败 - 错误码: {result}")
            except Exception as e:
                logger.error(f"[DEBUG] 端口测试异常: {e}")
            
            logger.info(f"Webhook 服务器已启动，监听端口 {self.port}")
            
        except Exception as e:
            logger.error(f"启动 Webhook 服务器失败: {e}", exc_info=True)
            raise
    
    async def stop(self) -> None:
        """优雅关闭服务器
        
        按顺序关闭 site、runner 和 app
        """
        try:
            logger.info("正在关闭 Webhook 服务器...")
            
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
            
            logger.info("Webhook 服务器已关闭")
            
        except Exception as e:
            logger.error(f"关闭 Webhook 服务器时发生错误: {e}", exc_info=True)
