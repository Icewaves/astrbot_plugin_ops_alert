"""
运维告警转发插件

接收来自运维系统的告警数据并通过 AstrBot 转发到指定通讯平台
支持 HTTP Webhook 和 WebSocket 两种接入方式
"""
import asyncio
import threading
from typing import Dict, Any, List, Optional
from astrbot.api.star import Star, Context, register
from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter

from .parser import AlertParser
from .filter import AlertFilter
from .router import AlertRouter
from .renderer import MessageRenderer
from .sender import MessageSender
from .webhook_server import WebhookServer
from .websocket_server import WebSocketServer
from .models import RoutingRule


@register(
    name="运维告警转发",
    author="AstrBot Plugin Developer",
    desc="接收运维系统告警并转发到通讯平台",
    version="1.0.0",
    repo="https://github.com/Icewaves/astrbot_plugin_ops_alert"
)
class OpsAlertForwarder(Star):
    """运维告警转发插件主类
    
    负责插件生命周期管理、配置加载、组件初始化和服务启动
    """
    
    def __init__(self, context: Context, config: Optional[Dict[str, Any]] = None) -> None:
        """初始化插件
        
        加载配置、初始化组件、启动服务
        
        Args:
            context: AstrBot Context 对象
            config: 插件配置字典（由 AstrBot 自动注入）
        """
        super().__init__(context)
        self.config = config or {}
        
        # 保存最近的事件对象（用于主动发送消息）
        self.recent_events: Dict[str, AstrMessageEvent] = {}
        
        # 告警去重缓存：记录最近处理过的告警 ID 和时间戳
        self.processed_alerts: Dict[str, float] = {}
        self.alert_dedup_window = 60  # 去重时间窗口（秒）
        
        logger.info("=" * 50)
        logger.info("运维告警转发插件正在初始化...")
        
        try:
            # 加载和验证配置
            self._load_config()
            
            # 初始化核心组件
            self._init_components()
            
            # 在后台线程中启动服务器
            self._start_server_thread()
            
            logger.info("运维告警转发插件初始化完成")
            logger.info("=" * 50)
            
        except Exception as e:
            logger.error(f"插件初始化失败: {e}", exc_info=True)
            raise
    
    def _load_config(self) -> None:
        """加载和验证配置
        
        从 config 字典加载配置项，设置默认值并验证
        """
        logger.info("正在加载配置...")
        
        # 使用传入的配置字典
        config = self.config
        
        # Webhook 配置
        self.enable_webhook = config.get("enable_webhook", True)
        self.webhook_port = config.get("webhook_port", 8081)
        
        # WebSocket 配置
        self.enable_websocket = config.get("enable_websocket", False)
        self.websocket_port = config.get("websocket_port", 8082)
        
        # 告警过滤配置
        self.min_alert_level = config.get("min_alert_level", "info")
        
        # 路由规则配置 - 支持 JSON 字符串格式和旧的独立配置项格式
        self.routing_rules = self._parse_routing_rules_from_config(config)
        
        # 默认目标会话
        self.default_target_session = config.get("default_target_session", "")
        
        # 消息模板配置
        self.message_template_type = config.get("message_template_type", "default")
        self.message_template_custom = config.get("message_template_custom", "")
        
        # WebSocket 心跳间隔
        self.websocket_heartbeat_interval = config.get("websocket_heartbeat_interval", 30)
        
        # 验证配置
        self._validate_config()
        
        logger.info(f"配置加载完成:")
        logger.info(f"  - Webhook: {'启用' if self.enable_webhook else '禁用'} (端口: {self.webhook_port})")
        logger.info(f"  - WebSocket: {'启用' if self.enable_websocket else '禁用'} (端口: {self.websocket_port})")
        logger.info(f"  - 最低告警级别: {self.min_alert_level}")
        logger.info(f"  - 路由规则数量: {len(self.routing_rules)}")
        logger.info(f"  - 默认目标会话: {self.default_target_session if self.default_target_session else '未配置'}")
        logger.info(f"  - 消息模板类型: {self.message_template_type}")

    def _parse_routing_rules_from_config(self, config: Dict[str, Any]) -> List[RoutingRule]:
        """从配置中解析路由规则
        
        支持三种格式：
        1. 新格式（JSON 字符串）：routing_rules_json 配置项（推荐）
        2. 新格式（list/dict）：routing_rules 配置项（如果存在）
        3. 旧格式：独立的配置项（rule_1_*, rule_2_* 等，最多 5 条）
        
        Args:
            config: 插件配置字典
            
        Returns:
            List[RoutingRule]: RoutingRule 对象列表
        """
        routing_rules = []
        
        # 优先使用 JSON 字符串格式（routing_rules_json）
        if "routing_rules_json" in config:
            rules_json = config.get("routing_rules_json", "[]")
            
            if isinstance(rules_json, str) and rules_json.strip():
                try:
                    import json
                    rules_list = json.loads(rules_json)
                    
                    if isinstance(rules_list, list):
                        logger.info(f"从 JSON 字符串解析路由规则配置，共 {len(rules_list)} 条规则")
                        
                        for i, rule_config in enumerate(rules_list):
                            if not isinstance(rule_config, dict):
                                logger.warning(f"跳过无效的路由规则 #{i+1}: 不是字典类型")
                                continue
                            
                            # 检查是否启用
                            is_enabled = rule_config.get("enabled", True)
                            if not is_enabled:
                                logger.debug(f"跳过未启用的路由规则 #{i+1}")
                                continue
                            
                            # 获取规则配置
                            condition_type = rule_config.get("condition_type", "")
                            condition_value = rule_config.get("condition_value", "")
                            target_session = rule_config.get("target_session", "")
                            
                            # 验证必填字段
                            if not condition_type or not condition_value or not target_session:
                                logger.warning(
                                    f"跳过无效的路由规则 #{i+1}: "
                                    f"condition_type={condition_type}, "
                                    f"condition_value={condition_value}, "
                                    f"target_session={target_session}"
                                )
                                continue
                            
                            # 创建 RoutingRule 对象
                            try:
                                rule = RoutingRule(
                                    condition_type=condition_type.strip(),
                                    condition_value=condition_value.strip(),
                                    target_session=target_session.strip()
                                )
                                routing_rules.append(rule)
                                
                                logger.info(
                                    f"✓ 加载路由规则 #{i+1}: "
                                    f"type={condition_type}, value={condition_value}, target={target_session}"
                                )
                            except Exception as e:
                                logger.warning(f"创建路由规则 #{i+1} 失败: {e}")
                                continue
                        
                        return routing_rules
                    else:
                        logger.error(f"routing_rules_json 解析结果不是列表类型: {type(rules_list)}")
                        
                except json.JSONDecodeError as e:
                    logger.error(f"routing_rules_json JSON 解析失败: {e}")
                except Exception as e:
                    logger.error(f"routing_rules_json 处理失败: {e}")
        
        # 尝试使用 routing_rules 配置项（兼容之前的实现）
        if "routing_rules" in config:
            rules_config = config.get("routing_rules")
            
            # 如果是字符串，尝试解析为 JSON
            if isinstance(rules_config, str):
                if rules_config.strip():
                    try:
                        import json
                        rules_config = json.loads(rules_config)
                        logger.info(f"从 routing_rules 字符串解析路由规则配置")
                    except json.JSONDecodeError as e:
                        logger.error(f"routing_rules JSON 解析失败: {e}")
                        rules_config = None
                else:
                    rules_config = None
            
            # 处理 dict 类型
            if isinstance(rules_config, dict):
                if not rules_config:
                    logger.debug("routing_rules 配置为空字典，跳过")
                else:
                    try:
                        # 如果字典的键是数字字符串，按顺序转换为列表
                        if all(k.isdigit() for k in rules_config.keys()):
                            rules_list = [rules_config[k] for k in sorted(rules_config.keys(), key=int)]
                            logger.info(f"从 routing_rules 字典格式解析，共 {len(rules_list)} 条规则")
                        else:
                            rules_list = list(rules_config.values())
                            logger.info(f"从 routing_rules 字典值解析，共 {len(rules_list)} 条规则")
                        
                        rules_config = rules_list
                    except Exception as e:
                        logger.error(f"routing_rules 字典格式转换失败: {e}")
                        rules_config = None
            
            # 处理 list 类型
            if isinstance(rules_config, list) and rules_config:
                logger.info(f"使用 routing_rules 列表格式，共 {len(rules_config)} 条规则")
                
                for i, rule_config in enumerate(rules_config):
                    if not isinstance(rule_config, dict):
                        logger.warning(f"跳过无效的路由规则 #{i+1}: 不是字典类型")
                        continue
                    
                    is_enabled = rule_config.get("enabled", True)
                    if not is_enabled:
                        logger.debug(f"跳过未启用的路由规则 #{i+1}")
                        continue
                    
                    condition_type = rule_config.get("condition_type", "")
                    condition_value = rule_config.get("condition_value", "")
                    target_session = rule_config.get("target_session", "")
                    
                    if not condition_type or not condition_value or not target_session:
                        logger.warning(
                            f"跳过无效的路由规则 #{i+1}: "
                            f"condition_type={condition_type}, "
                            f"condition_value={condition_value}, "
                            f"target_session={target_session}"
                        )
                        continue
                    
                    try:
                        rule = RoutingRule(
                            condition_type=condition_type.strip(),
                            condition_value=condition_value.strip(),
                            target_session=target_session.strip()
                        )
                        routing_rules.append(rule)
                        
                        logger.info(
                            f"✓ 加载路由规则 #{i+1}: "
                            f"type={condition_type}, value={condition_value}, target={target_session}"
                        )
                    except Exception as e:
                        logger.warning(f"创建路由规则 #{i+1} 失败: {e}")
                        continue
                
                return routing_rules
        
        # 兼容旧格式（独立配置项）
        logger.info("使用旧格式路由规则配置（最多 5 条）")
        for i in range(1, 6):
            enabled_key = f"rule_{i}_enabled"
            is_enabled = config.get(enabled_key, False)
            
            if not is_enabled:
                logger.debug(f"跳过未启用的路由规则 #{i}")
                continue
            
            condition_type = config.get(f"rule_{i}_condition_type", "")
            condition_value = config.get(f"rule_{i}_condition_value", "")
            target_session = config.get(f"rule_{i}_target_session", "")
            
            if not condition_type or not condition_value or not target_session:
                logger.warning(
                    f"跳过无效的路由规则 #{i}: "
                    f"condition_type={condition_type}, "
                    f"condition_value={condition_value}, "
                    f"target_session={target_session}"
                )
                continue
            
            try:
                rule = RoutingRule(
                    condition_type=condition_type.strip(),
                    condition_value=condition_value.strip(),
                    target_session=target_session.strip()
                )
                routing_rules.append(rule)
                
                logger.info(
                    f"✓ 加载路由规则 #{i}: "
                    f"type={condition_type}, value={condition_value}, target={target_session}"
                )
            except Exception as e:
                logger.warning(f"创建路由规则 #{i} 失败: {e}")
                continue
        
        return routing_rules
    
    def _parse_routing_rules(self, rules_config) -> List[RoutingRule]:
        """解析路由规则配置为 RoutingRule 对象列表（兼容旧版本）
        
        Args:
            rules_config: 路由规则配置（可以是列表或 JSON 字符串）
            
        Returns:
            List[RoutingRule]: RoutingRule 对象列表
        """
        routing_rules = []
        
        # 如果是字符串，尝试解析为 JSON
        if isinstance(rules_config, str):
            if not rules_config.strip():
                return routing_rules
            try:
                import json
                rules_config = json.loads(rules_config)
            except json.JSONDecodeError as e:
                logger.error(f"路由规则 JSON 解析失败: {e}")
                return routing_rules
        
        if not isinstance(rules_config, list):
            logger.warning(f"路由规则配置格式错误，应为列表，实际为 {type(rules_config).__name__}")
            return routing_rules
        
        for i, rule_config in enumerate(rules_config):
            try:
                if not isinstance(rule_config, dict):
                    logger.warning(f"跳过无效的路由规则 #{i+1}: 不是字典类型")
                    continue
                
                condition_type = rule_config.get("condition_type", "")
                condition_value = rule_config.get("condition_value", "")
                target_session = rule_config.get("target_session", "")
                
                # 基本验证
                if not condition_type or not condition_value or not target_session:
                    logger.warning(
                        f"跳过无效的路由规则 #{i+1}: "
                        f"condition_type={condition_type}, "
                        f"condition_value={condition_value}, "
                        f"target_session={target_session}"
                    )
                    continue
                
                # 创建 RoutingRule 对象
                rule = RoutingRule(
                    condition_type=condition_type,
                    condition_value=condition_value,
                    target_session=target_session
                )
                routing_rules.append(rule)
                
                logger.debug(
                    f"解析路由规则 #{i+1}: "
                    f"type={condition_type}, value={condition_value}, target={target_session}"
                )
                
            except Exception as e:
                logger.warning(f"解析路由规则 #{i+1} 失败: {e}")
                continue
        
        return routing_rules
    
    def _validate_config(self) -> None:
        """验证配置项的有效性
        
        检查端口范围、告警级别等配置项
        """
        # 验证至少启用一个服务
        if not self.enable_webhook and not self.enable_websocket:
            logger.warning("Webhook 和 WebSocket 服务都未启用，插件将无法接收告警数据")
        
        # 验证端口范围
        if self.enable_webhook:
            if not (1024 <= self.webhook_port <= 65535):
                logger.warning(f"Webhook 端口 {self.webhook_port} 超出推荐范围 (1024-65535)")
        
        if self.enable_websocket:
            if not (1024 <= self.websocket_port <= 65535):
                logger.warning(f"WebSocket 端口 {self.websocket_port} 超出推荐范围 (1024-65535)")
        
        # 验证告警级别（支持中文和英文）
        valid_levels = ["info", "warning", "critical", "信息", "警告", "严重"]
        if self.min_alert_level not in valid_levels:
            logger.warning(
                f"无效的最低告警级别 '{self.min_alert_level}'，"
                f"使用默认值 '信息'。有效值: {valid_levels}"
            )
            self.min_alert_level = "信息"
        
        # 验证路由配置
        if not self.routing_rules and not self.default_target_session:
            logger.warning(
                "未配置路由规则且未设置默认目标会话，"
                "告警将无法发送。请在配置中设置 routing_rules 或 default_target_session"
            )

    def _init_components(self) -> None:
        """初始化核心组件
        
        创建 Parser、Filter、Router、Renderer、Sender 实例
        """
        logger.info("正在初始化核心组件...")
        
        # 初始化解析器（静态方法，无需实例）
        self.parser = AlertParser
        
        # 初始化过滤器
        self.filter = AlertFilter(self.min_alert_level)
        
        # 初始化路由器
        self.router = AlertRouter(self.routing_rules, self.default_target_session)
        
        # 初始化渲染器
        self.renderer = MessageRenderer(self.message_template_type, self.message_template_custom)
        
        # 初始化发送器（传递 recent_events 引用）
        self.sender = MessageSender(self.context, self.recent_events)
        
        # 初始化服务器引用（稍后启动）
        self.webhook_server: Optional[WebhookServer] = None
        self.websocket_server: Optional[WebSocketServer] = None
        self._server_thread: Optional[threading.Thread] = None
        self._server_loop: Optional[asyncio.AbstractEventLoop] = None
        
        logger.info("核心组件初始化完成")
    
    def _start_server_thread(self) -> None:
        """在后台线程中启动服务器
        
        创建新的事件循环并在独立线程中运行服务器
        """
        def run_servers():
            """在新线程中运行服务器的事件循环"""
            try:
                logger.info("[DEBUG] 服务器线程已启动")
                
                # 创建新的事件循环
                self._server_loop = asyncio.new_event_loop()
                asyncio.set_event_loop(self._server_loop)
                logger.info(f"[DEBUG] 新事件循环已创建: {self._server_loop}")
                
                # 运行服务器启动协程
                logger.info("[DEBUG] 准备运行 _start_servers()")
                self._server_loop.run_until_complete(self._start_servers())
                logger.info("[DEBUG] _start_servers() 已完成")
                
                # 保持事件循环运行
                logger.info("[DEBUG] 事件循环开始运行 (run_forever)")
                self._server_loop.run_forever()
                logger.info("[DEBUG] 事件循环已停止")
                
            except Exception as e:
                logger.error(f"服务器线程发生错误: {e}", exc_info=True)
            finally:
                if self._server_loop:
                    logger.info("[DEBUG] 关闭事件循环")
                    self._server_loop.close()
        
        # 创建并启动后台线程
        self._server_thread = threading.Thread(target=run_servers, daemon=True, name="AlertServerThread")
        self._server_thread.start()
        logger.info(f"服务器后台线程已启动，线程名: {self._server_thread.name}, 线程ID: {self._server_thread.ident}")
        
        # 等待一小段时间，让线程有机会启动
        import time
        time.sleep(0.5)
        logger.info(f"[DEBUG] 线程状态检查 - 是否存活: {self._server_thread.is_alive()}")
        
        # 额外等待确保服务器完全启动
        time.sleep(1)
        
        # 测试端口是否可连接
        if self.enable_webhook:
            self._test_port_connectivity(self.webhook_port, "Webhook")
        if self.enable_websocket:
            self._test_port_connectivity(self.websocket_port, "WebSocket")
    
    def _test_port_connectivity(self, port: int, server_name: str) -> None:
        """测试端口连接性
        
        Args:
            port: 端口号
            server_name: 服务器名称
        """
        import socket
        try:
            test_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            test_sock.settimeout(2)
            result = test_sock.connect_ex(('127.0.0.1', port))
            test_sock.close()
            
            if result == 0:
                logger.info(f"[验证成功] {server_name} 端口 {port} 可以连接")
            else:
                logger.error(f"[验证失败] {server_name} 端口 {port} 无法连接，错误码: {result}")
        except Exception as e:
            logger.error(f"[验证异常] {server_name} 端口 {port} 测试失败: {e}")
    
    async def _start_servers(self) -> None:
        """启动 Webhook 和/或 WebSocket 服务器
        
        根据配置启动相应的服务器
        """
        try:
            # 启动 Webhook 服务器
            if self.enable_webhook:
                logger.info(f"正在启动 Webhook 服务器...")
                self.webhook_server = WebhookServer(
                    port=self.webhook_port,
                    alert_handler=self.handle_alert
                )
                await self.webhook_server.start()
            
            # 启动 WebSocket 服务器
            if self.enable_websocket:
                logger.info(f"正在启动 WebSocket 服务器...")
                self.websocket_server = WebSocketServer(
                    port=self.websocket_port,
                    alert_handler=self.handle_alert,
                    heartbeat_interval=self.websocket_heartbeat_interval
                )
                await self.websocket_server.start()
            
            logger.info("所有服务器启动完成")
            
        except Exception as e:
            logger.error(f"启动服务器失败: {e}", exc_info=True)
            # 尝试清理已启动的服务器
            await self._cleanup_servers()
            raise
    
    async def _cleanup_servers(self) -> None:
        """清理服务器资源
        
        关闭 Webhook 和 WebSocket 服务器
        """
        # 关闭 Webhook 服务器
        if self.webhook_server:
            try:
                await self.webhook_server.stop()
            except Exception as e:
                logger.error(f"关闭 Webhook 服务器时发生错误: {e}", exc_info=True)
            finally:
                self.webhook_server = None
        
        # 关闭 WebSocket 服务器
        if self.websocket_server:
            try:
                await self.websocket_server.stop()
            except Exception as e:
                logger.error(f"关闭 WebSocket 服务器时发生错误: {e}", exc_info=True)
            finally:
                self.websocket_server = None

    async def handle_alert(self, data: Dict[str, Any]) -> None:
        """处理告警数据
        
        完整的告警处理流程：解析 -> 过滤 -> 路由 -> 渲染 -> 发送
        
        Args:
            data: 告警数据字典
        """
        try:
            # 1. 解析告警数据
            alert = self.parser.parse(data)
            if not alert:
                logger.error(f"告警数据解析失败，跳过处理")
                return
            
            # 1.5 去重检查：防止短时间内重复处理相同告警
            import time
            current_time = time.time()
            
            # 清理过期的去重记录
            expired_alerts = [
                alert_id for alert_id, timestamp in self.processed_alerts.items()
                if current_time - timestamp > self.alert_dedup_window
            ]
            for alert_id in expired_alerts:
                del self.processed_alerts[alert_id]
            
            # 检查是否为重复告警
            if alert.alert_id in self.processed_alerts:
                last_processed_time = self.processed_alerts[alert.alert_id]
                time_since_last = current_time - last_processed_time
                logger.warning(
                    f"检测到重复告警，跳过处理: alert_id={alert.alert_id}, "
                    f"距上次处理 {time_since_last:.1f} 秒"
                )
                return
            
            # 记录本次处理
            self.processed_alerts[alert.alert_id] = current_time
            
            logger.info(
                f"开始处理告警: alert_id={alert.alert_id}, "
                f"level={alert.level}, title={alert.title}"
            )
            
            # 2. 过滤告警级别
            if not self.filter.should_forward(alert):
                logger.info(f"告警被过滤: alert_id={alert.alert_id}, level={alert.level}")
                return
            
            # 3. 路由到目标会话
            target_sessions = self.router.route(alert)
            if not target_sessions:
                logger.warning(
                    f"无法确定目标会话，跳过发送: alert_id={alert.alert_id}。"
                    f"请检查路由规则配置或设置 default_target_session"
                )
                return
            
            # 4. 渲染消息
            message = self.renderer.render(alert)
            
            # 5. 发送消息到所有目标会话
            success_count = 0
            for target_session in target_sessions:
                # 判断是否为企业微信 webhook URL
                if target_session.startswith("https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key="):
                    # 直接调用企业微信 webhook API
                    success = await self.sender.send_to_wecom_webhook(target_session, message)
                else:
                    # 使用 AstrBot 适配器发送
                    success = await self.sender.send(target_session, message)
                
                if success:
                    success_count += 1
                    logger.info(
                        f"告警发送成功: alert_id={alert.alert_id}, "
                        f"target_session={target_session}"
                    )
                else:
                    logger.error(
                        f"告警发送失败: alert_id={alert.alert_id}, "
                        f"target_session={target_session}"
                    )
            
            logger.info(
                f"告警处理完成: alert_id={alert.alert_id}, "
                f"成功发送 {success_count}/{len(target_sessions)} 个会话"
            )
        
        except Exception as e:
            logger.error(
                f"处理告警时发生未预期错误: {e}",
                exc_info=True
            )
    
    @filter.command("获取会话ID")
    async def get_session_id(self, event: AstrMessageEvent):
        """获取当前会话的 unified_msg_origin（用于配置路由规则）"""
        # 保存事件对象
        self.recent_events[event.unified_msg_origin] = event
        
        session_id = event.unified_msg_origin
        
        # 获取平台类型 - 从 unified_msg_origin 中提取
        platform_type = "未知"
        try:
            # unified_msg_origin 格式通常为: platform:message_type:session_id
            # 例如: wecom_ai_bot:FriendMessage:wecom_ai_bot_wecomai_YangShaoBo
            parts = session_id.split(":", 1)
            if len(parts) > 0:
                platform_type = parts[0]
        except Exception as e:
            logger.debug(f"解析平台类型失败: {e}")
        
        response = (
            f"📋 当前会话信息\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"会话ID: {session_id}\n"
            f"平台类型: {platform_type}\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"💡 使用说明：\n"
            f"将上面的会话ID复制到插件配置中的\n"
            f"'default_target_session' 或路由规则的\n"
            f"'target_session' 字段即可"
        )
        
        yield event.plain_result(response)
    
    @filter.command("测试告警")
    async def test_alert(self, event: AstrMessageEvent):
        """测试告警消息发送（用于调试）"""
        # 保存事件对象
        self.recent_events[event.unified_msg_origin] = event
        
        # 构造测试告警数据
        test_data = {
            "alert_id": "TEST-" + str(int(asyncio.get_event_loop().time())),
            "level": "info",
            "title": "测试告警消息",
            "description": "这是一条测试告警消息，用于验证消息发送功能",
            "timestamp": "2026-01-15T17:00:00",
            "url": None
        }
        
        # 先被动回复
        yield event.plain_result("正在发送测试告警...")
        
        # 然后主动发送
        try:
            await self.handle_alert(test_data)
            yield event.plain_result("✅ 测试告警已发送，请检查是否收到")
        except Exception as e:
            yield event.plain_result(f"❌ 测试告警发送失败: {e}")
    
    async def terminate(self) -> None:
        """优雅关闭插件
        
        关闭所有服务器并清理资源
        """
        logger.info("=" * 50)
        logger.info("运维告警转发插件正在关闭...")
        
        try:
            # 在服务器的事件循环中关闭服务器
            if self._server_loop and self._server_loop.is_running():
                # 调度关闭任务
                future = asyncio.run_coroutine_threadsafe(
                    self._cleanup_servers(),
                    self._server_loop
                )
                # 等待关闭完成（最多 5 秒）
                try:
                    future.result(timeout=5)
                except Exception as e:
                    logger.error(f"关闭服务器超时: {e}")
                
                # 停止事件循环
                self._server_loop.call_soon_threadsafe(self._server_loop.stop)
            else:
                # 如果事件循环未运行，直接清理
                await self._cleanup_servers()
            
            # 等待线程结束
            if self._server_thread and self._server_thread.is_alive():
                self._server_thread.join(timeout=2)
            
            logger.info("运维告警转发插件已关闭")
        except Exception as e:
            logger.error(f"关闭插件时发生错误: {e}", exc_info=True)
        finally:
            logger.info("=" * 50)
