# 设计文档

## 概述

本插件是一个 AstrBot v4+ 插件,用于接收来自运维系统的告警数据并通过 AstrBot 的消息适配器转发到指定通讯平台。插件采用异步架构,支持 HTTP Webhook 和 WebSocket 两种接入方式,使用 Jinja2 模板引擎自定义消息格式,提供告警级别过滤功能,并支持基于条件的路由规则将告警发送到不同目标。

核心设计原则:
- 完全异步非阻塞,基于 asyncio 和 aiohttp
- 遵循 AstrBot 插件规范,使用标准 API
- 支持多种接入方式,灵活配置
- 支持灵活的路由规则,实现智能告警分发
- 优雅的错误处理和资源管理

## 架构

### 整体架构

```mermaid
graph TB
    A[运维系统] -->|HTTP POST| B[Webhook Server]
    A -->|WebSocket| C[WebSocket Server]
    B --> D[Alert Parser]
    C --> D
    D --> E[Alert Filter]
    E --> F[Alert Router]
    F --> G[Message Renderer]
    G --> H[Message Sender]
    H --> I[AstrBot Context]
    I --> J[通讯平台]
    
    K[Config Manager] -.-> B
    K -.-> C
    K -.-> E
    K -.-> F
    K -.-> G
    K -.-> H
```

### 模块职责

1. **Webhook Server**: 基于 aiohttp 的 HTTP 服务器,接收 POST 请求
2. **WebSocket Server**: 基于 aiohttp 的 WebSocket 服务器,支持长连接和心跳
3. **Alert Parser**: 解析和验证告警 JSON 数据
4. **Alert Filter**: 根据告警级别过滤消息
5. **Alert Router**: 根据路由规则匹配目标会话
6. **Message Renderer**: 使用 Jinja2 渲染消息模板
7. **Message Sender**: 通过 AstrBot Context 发送消息
8. **Config Manager**: 管理插件配置

## 组件和接口

### 1. 插件主类 (OpsAlertForwarder)

```python
from astrbot.api.star import Star, Context, register

@register(
    name="运维告警转发",
    author="<作者名>",
    desc="接收运维系统告警并转发到通讯平台",
    version="1.0.0",
    repo="<仓库URL>"
)
class OpsAlertForwarder(Star):
    def __init__(self, context: Context) -> None:
        """初始化插件,启动服务"""
        
    async def terminate(self) -> None:
        """优雅关闭所有服务"""
```

**职责**:
- 插件生命周期管理
- 服务启动和关闭
- 配置加载和验证

### 2. HTTP Webhook 服务器

```python
class WebhookServer:
    def __init__(self, port: int, alert_handler: Callable):
        """初始化 Webhook 服务器"""
        
    async def start(self) -> None:
        """启动 HTTP 服务器"""
        
    async def stop(self) -> None:
        """停止 HTTP 服务器"""
        
    async def handle_webhook(self, request: web.Request) -> web.Response:
        """处理 POST /alert/webhook 请求"""
```

**接口**:
- `POST /alert/webhook`: 接收告警数据
  - 请求体: JSON 格式的告警数据
  - 成功响应: `{"status": "ok", "message": "Alert received"}`
  - 失败响应: `{"status": "error", "message": "<错误信息>"}`

**实现细节**:
- 使用 `aiohttp.web.Application` 创建应用
- 使用 `aiohttp.web.run_app()` 启动服务(在后台任务中)
- 解析 JSON 请求体,验证数据格式
- 调用 alert_handler 处理告警
- 返回适当的 HTTP 状态码

### 3. WebSocket 服务器

```python
class WebSocketServer:
    def __init__(self, port: int, alert_handler: Callable, heartbeat_interval: int):
        """初始化 WebSocket 服务器"""
        
    async def start(self) -> None:
        """启动 WebSocket 服务器"""
        
    async def stop(self) -> None:
        """停止 WebSocket 服务器并关闭所有连接"""
        
    async def handle_websocket(self, request: web.Request) -> web.WebSocketResponse:
        """处理 /alert/ws WebSocket 连接"""
        
    async def heartbeat_task(self, ws: web.WebSocketResponse) -> None:
        """心跳任务,定期发送 ping"""
```

**接口**:
- `GET /alert/ws`: WebSocket 连接端点
  - 连接成功: 发送欢迎消息 `{"type": "welcome", "message": "Connected to alert server"}`
  - 接收消息: JSON 格式的告警数据
  - 心跳: 每隔 N 秒发送 ping,期望收到 pong

**实现细节**:
- 使用 `aiohttp.web.WebSocketResponse` 处理连接
- 维护活跃连接列表 `self.connections: List[web.WebSocketResponse]`
- 为每个连接创建心跳任务
- 解析接收到的文本消息为 JSON
- 处理连接关闭和异常

### 4. 告警解析器

```python
class AlertParser:
    @staticmethod
    def parse(data: dict) -> Optional[Alert]:
        """解析和验证告警数据"""
        
    @staticmethod
    def validate_required_fields(data: dict) -> bool:
        """验证必需字段是否存在"""
        
    @staticmethod
    def normalize_level(level: str) -> str:
        """规范化告警级别"""
```

**数据模型**:
```python
@dataclass
class Alert:
    alert_id: str
    level: str  # "info", "warning", "critical"
    title: str
    description: str
    timestamp: str
    url: Optional[str] = None
```

**验证规则**:
- 必需字段: alert_id, level, title, description, timestamp
- level 必须是 ["info", "warning", "critical"] 之一,否则使用 "info"
- 所有字符串字段不能为空

### 5. 告警过滤器

```python
class AlertFilter:
    LEVEL_PRIORITY = {"info": 0, "warning": 1, "critical": 2}
    
    def __init__(self, min_level: str):
        """初始化过滤器"""
        
    def should_forward(self, alert: Alert) -> bool:
        """判断告警是否应该转发"""
```

**过滤逻辑**:
- 将告警级别映射到优先级数值
- 比较告警优先级和最低阈值
- 返回布尔值表示是否转发

### 6. 告警路由器

```python
@dataclass
class RoutingRule:
    condition_type: str  # "level", "title_contains", "description_contains", "alert_id_contains"
    condition_value: str
    target_session: str

class AlertRouter:
    def __init__(self, routing_rules: List[RoutingRule], default_target: Optional[str]):
        """初始化路由器"""
        
    def route(self, alert: Alert) -> Optional[str]:
        """根据路由规则匹配目标会话"""
        
    def _match_rule(self, alert: Alert, rule: RoutingRule) -> bool:
        """判断告警是否匹配规则"""
```

**路由逻辑**:
- 按顺序遍历路由规则
- 对每条规则调用 `_match_rule()` 判断是否匹配
- 返回第一条匹配规则的 target_session
- 如果没有匹配规则,返回 default_target
- 如果 default_target 也为空,返回 None

**匹配规则**:
- `level`: 精确匹配告警级别
- `title_contains`: 标题包含指定字符串(不区分大小写)
- `description_contains`: 描述包含指定字符串(不区分大小写)
- `alert_id_contains`: 告警 ID 包含指定字符串(不区分大小写)

### 7. 消息渲染器

```python
class MessageRenderer:
    def __init__(self, template_str: str):
        """初始化渲染器,编译 Jinja2 模板"""
        
    def render(self, alert: Alert) -> str:
        """渲染告警消息"""
        
    @staticmethod
    def get_default_template() -> str:
        """获取默认消息模板"""
```

**默认模板**:
```jinja2
🚨 {{ level|upper }} 告警

标题: {{ title }}
描述: {{ description }}
时间: {{ timestamp }}
{% if url %}链接: {{ url }}{% endif %}
告警ID: {{ alert_id }}
```

**实现细节**:
- 使用 `jinja2.Template` 编译模板
- 将 Alert 对象转换为字典传递给模板
- 捕获渲染异常,回退到默认模板

### 8. 消息发送器

```python
class MessageSender:
    def __init__(self, context: Context):
        """初始化发送器"""
        
    async def send(self, target_session: str, message: str) -> bool:
        """发送消息到目标会话"""
```

**实现细节**:
- 验证 target_session 不为空
- 使用 `MessageChain().message(message)` 构建消息链
- 调用 `context.send_message(target_session, message_chain)`
- 捕获发送异常并记录日志

## 数据模型

### 配置模型

```python
@dataclass
class PluginConfig:
    enable_webhook: bool = True
    webhook_port: int = 8081
    enable_websocket: bool = False
    websocket_port: int = 8082
    min_alert_level: str = "info"
    routing_rules: List[Dict[str, str]] = field(default_factory=list)
    default_target_session: str = ""
    message_template: str = ""
    websocket_heartbeat_interval: int = 30
```

### 路由规则模型

```python
@dataclass
class RoutingRule:
    condition_type: str
    condition_value: str
    target_session: str
```

### 告警数据模型

```python
@dataclass
class Alert:
    alert_id: str
    level: str
    title: str
    description: str
    timestamp: str
    url: Optional[str] = None
```

## 正确性属性

*属性是关于系统应该满足的特征或行为的形式化陈述,它应该在所有有效执行中都成立。属性是人类可读规范和机器可验证正确性保证之间的桥梁。*

### 属性 1: Webhook 服务器正确解析有效 JSON

*对于任意*包含所有必需字段(alert_id, level, title, description, timestamp)的 JSON 数据,Webhook 服务器应该成功解析并返回 HTTP 200 状态码

**验证: 需求 3.4, 3.6, 5.1**

### 属性 2: Webhook 服务器拒绝无效 JSON

*对于任意*无效的 JSON 数据或缺少必需字段的数据,Webhook 服务器应该返回 HTTP 400 状态码

**验证: 需求 3.5, 5.2**

### 属性 3: WebSocket 服务器正确解析有效 JSON

*对于任意*包含所有必需字段的 JSON 告警数据,WebSocket 服务器应该成功解析并处理

**验证: 需求 4.8, 5.1**

### 属性 4: WebSocket 服务器拒绝无效 JSON

*对于任意*无效的 JSON 数据,WebSocket 服务器应该发送错误消息给客户端

**验证: 需求 4.9, 5.2**

### 属性 5: 告警级别过滤正确性

*对于任意*告警和最低级别阈值,当告警级别低于阈值时应该被过滤,当告警级别大于或等于阈值时应该被转发

**验证: 需求 6.2, 6.3**

### 属性 6: 无效告警级别使用默认值

*对于任意*不在 ["info", "warning", "critical"] 中的 level 值,解析器应该将其规范化为 "info"

**验证: 需求 5.3**

### 属性 7: 模板渲染包含所有字段

*对于任意*告警数据和有效的 Jinja2 模板,渲染后的消息应该能够访问告警的所有字段

**验证: 需求 7.2**

### 属性 8: 模板渲染失败回退

*对于任意*无效的 Jinja2 模板,渲染器应该捕获异常并使用默认模板格式

**验证: 需求 7.3**

### 属性 9: WebSocket 支持多客户端

*对于任意*数量的客户端(在合理范围内,如 1-10 个),WebSocket 服务器应该能够同时接受和处理连接

**验证: 需求 4.4**

### 属性 10: 路由规则精确匹配

*对于任意*告警和 condition_type 为 "level" 的路由规则,当且仅当告警级别等于 condition_value 时应该匹配

**验证: 需求 9.1**

### 属性 11: 路由规则包含匹配

*对于任意*告警和 condition_type 为 "title_contains"/"description_contains"/"alert_id_contains" 的路由规则,当且仅当对应字段包含 condition_value 时应该匹配(不区分大小写)

**验证: 需求 9.2, 9.3, 9.4**

### 属性 12: 路由规则优先级

*对于任意*告警和多条匹配的路由规则,应该使用第一条匹配的规则的 target_session

**验证: 需求 8.5**

### 属性 13: 路由回退机制

*对于任意*告警,当没有匹配的路由规则时,应该使用 default_target_session

**验证: 需求 8.6**

## 错误处理

### 1. 配置错误

**场景**: 配置项缺失或无效
**处理**:
- 使用默认值
- 记录警告日志
- 继续启动插件

### 2. 服务启动失败

**场景**: 端口被占用或权限不足
**处理**:
- 记录错误日志
- 抛出异常,阻止插件加载
- 在日志中提示用户检查端口配置

### 3. JSON 解析失败

**场景**: 接收到无效的 JSON 数据
**处理**:
- HTTP: 返回 400 状态码和错误信息
- WebSocket: 发送错误消息给客户端
- 记录警告日志,包含原始数据

### 4. 告警数据验证失败

**场景**: 缺少必需字段或字段类型错误
**处理**:
- 记录错误日志,列出缺失字段
- 拒绝处理该告警
- 返回错误响应

### 5. 模板渲染失败

**场景**: Jinja2 模板语法错误或变量不存在
**处理**:
- 记录错误日志,包含模板内容和异常信息
- 使用默认模板渲染
- 继续发送消息

### 6. 路由规则无效

**场景**: condition_type 无效或 target_session 为空
**处理**:
- 记录警告日志,包含规则详情
- 跳过该规则,继续匹配下一条
- 不中断告警处理流程

### 7. 无匹配路由规则

**场景**: 没有匹配的路由规则且 default_target_session 为空
**处理**:
- 记录警告日志,包含告警详情
- 跳过消息发送
- 不中断服务

### 8. 消息发送失败

**场景**: target_session 无效或平台不可用
**处理**:
- 记录错误日志,包含目标会话和异常信息
- 捕获异常,不中断服务
- 继续处理后续告警

### 9. WebSocket 连接异常

**场景**: 客户端异常断开或网络错误
**处理**:
- 清理连接记录
- 停止心跳任务
- 记录信息日志

### 10. 资源清理失败

**场景**: terminate() 方法执行时出现异常
**处理**:
- 记录错误日志
- 尝试继续清理其他资源
- 确保不抛出异常到 AstrBot

## 测试策略

### 单元测试

使用 pytest 和 pytest-asyncio 进行异步单元测试:

1. **AlertParser 测试**
   - 测试有效数据解析
   - 测试缺失字段处理
   - 测试无效 level 规范化

2. **AlertFilter 测试**
   - 测试各级别过滤逻辑
   - 测试边界情况

3. **AlertRouter 测试**
   - 测试各种条件类型的匹配
   - 测试规则优先级
   - 测试默认目标回退
   - 测试无效规则处理

4. **MessageRenderer 测试**
   - 测试默认模板渲染
   - 测试自定义模板渲染
   - 测试模板错误处理

5. **MessageSender 测试**
   - 使用 Mock 测试消息发送
   - 测试空 target_session 处理
   - 测试发送异常处理

### 属性测试

使用 Hypothesis 进行基于属性的测试,每个测试运行至少 100 次:

1. **属性 1-2: Webhook JSON 解析**
   - 生成随机有效/无效告警数据
   - 验证响应状态码
   - **Feature: ops-alert-forwarder, Property 1: Webhook 服务器正确解析有效 JSON**
   - **Feature: ops-alert-forwarder, Property 2: Webhook 服务器拒绝无效 JSON**

2. **属性 3-4: WebSocket JSON 解析**
   - 生成随机有效/无效告警数据
   - 验证服务器响应
   - **Feature: ops-alert-forwarder, Property 3: WebSocket 服务器正确解析有效 JSON**
   - **Feature: ops-alert-forwarder, Property 4: WebSocket 服务器拒绝无效 JSON**

3. **属性 5: 告警级别过滤**
   - 生成随机告警级别和阈值组合
   - 验证过滤决策正确性
   - **Feature: ops-alert-forwarder, Property 5: 告警级别过滤正确性**

4. **属性 6: 无效级别规范化**
   - 生成随机无效 level 值
   - 验证规范化为 "info"
   - **Feature: ops-alert-forwarder, Property 6: 无效告警级别使用默认值**

5. **属性 7: 模板字段访问**
   - 生成随机告警数据
   - 验证所有字段在模板中可用
   - **Feature: ops-alert-forwarder, Property 7: 模板渲染包含所有字段**

6. **属性 8: 模板错误回退**
   - 生成随机无效模板
   - 验证回退到默认模板
   - **Feature: ops-alert-forwarder, Property 8: 模板渲染失败回退**

7. **属性 9: 多客户端支持**
   - 生成随机数量的并发连接
   - 验证所有连接都能成功
   - **Feature: ops-alert-forwarder, Property 9: WebSocket 支持多客户端**

8. **属性 10: 路由规则精确匹配**
   - 生成随机告警和 level 类型规则
   - 验证精确匹配逻辑
   - **Feature: ops-alert-forwarder, Property 10: 路由规则精确匹配**

9. **属性 11: 路由规则包含匹配**
   - 生成随机告警和 contains 类型规则
   - 验证包含匹配逻辑(不区分大小写)
   - **Feature: ops-alert-forwarder, Property 11: 路由规则包含匹配**

10. **属性 12: 路由规则优先级**
    - 生成随机告警和多条匹配规则
    - 验证使用第一条匹配规则
    - **Feature: ops-alert-forwarder, Property 12: 路由规则优先级**

11. **属性 13: 路由回退机制**
    - 生成随机告警和不匹配的规则
    - 验证使用默认目标
    - **Feature: ops-alert-forwarder, Property 13: 路由回退机制**

### 集成测试

1. **端到端 Webhook 测试**
   - 启动插件
   - 发送 HTTP POST 请求
   - 验证消息发送(使用 Mock Context)

2. **端到端 WebSocket 测试**
   - 启动插件
   - 建立 WebSocket 连接
   - 发送告警数据
   - 验证消息发送

3. **路由规则集成测试**
   - 配置多条路由规则
   - 发送不同类型的告警
   - 验证路由到正确的目标

4. **服务关闭测试**
   - 启动服务
   - 调用 terminate()
   - 验证服务停止响应

### 测试配置

- 使用 pytest fixtures 管理测试资源
- 使用 aiohttp.test_utils 进行服务器测试
- 使用 unittest.mock 模拟 AstrBot Context
- 属性测试最小迭代次数: 100
- 集成测试使用临时端口避免冲突

## 实现注意事项

### 1. 异步编程

- 所有 I/O 操作必须使用 async/await
- 使用 asyncio.create_task() 创建后台任务
- 使用 asyncio.gather() 等待多个任务
- 正确处理任务取消和异常

### 2. 资源管理

- 使用 try/finally 确保资源清理
- 维护服务器和连接的引用
- 在 terminate() 中按顺序关闭资源

### 3. 日志记录

- 使用 `from astrbot.api import logger`
- 记录关键操作: 服务启动/关闭、告警接收、路由匹配、消息发送
- 错误日志包含足够的上下文信息
- 使用适当的日志级别: debug, info, warning, error

### 4. 配置验证

- 在 __init__ 中验证配置
- 为缺失配置提供合理默认值
- 验证端口范围(1024-65535)
- 验证 min_alert_level 在允许列表中
- 验证路由规则的 condition_type 有效性

### 5. 路由规则处理

- 按顺序遍历规则,使用第一条匹配的规则
- 字符串匹配使用 `.lower()` 实现不区分大小写
- 跳过无效规则,记录警告但不中断处理
- 提供清晰的日志记录路由决策过程

### 6. 线程安全

- WebSocket 连接列表需要线程安全操作
- 使用 asyncio.Lock 保护共享状态
- 避免在异步上下文中使用同步锁

### 7. 性能考虑

- 限制 WebSocket 连接数量(如最多 100 个)
- 使用连接池管理资源
- 避免在请求处理中执行耗时操作
- 考虑使用消息队列缓冲告警

### 8. AstrBot 集成

- 不要在 __init__ 中执行耗时操作
- 使用 asyncio.create_task() 启动后台服务
- 确保 terminate() 能够优雅关闭
- 遵循 AstrBot 的日志和错误处理约定
