# 需求文档

## 简介

本插件用于接收来自运维系统的告警/提醒数据，并通过 AstrBot 的消息适配器将告警主动推送到指定的通讯平台（如微信公众号、企业微信等）。插件支持 HTTP Webhook 和 WebSocket 两种接入方式，可根据告警级别过滤消息，支持基于条件的路由规则将告警发送到不同目标，并使用模板引擎自定义消息格式。

## 术语表

- **Plugin**: AstrBot 插件，继承自 `astrbot.api.star.Star` 的 Python 类
- **Alert**: 告警消息，包含级别、标题、描述等信息的 JSON 数据
- **Webhook_Server**: 基于 aiohttp 的 HTTP 服务器，接收 POST 请求
- **WebSocket_Server**: 基于 aiohttp 的 WebSocket 服务器，支持长连接和心跳
- **Message_Chain**: AstrBot 消息链，用于构建富文本消息
- **Unified_Msg_Origin**: AstrBot 会话唯一标识符，用于指定消息发送目标
- **Alert_Level**: 告警级别，可选值为 "info"、"warning"、"critical"
- **Min_Alert_Level**: 最低告警级别阈值，低于此级别的告警将被过滤
- **Routing_Rule**: 路由规则，定义告警如何根据条件匹配到目标会话
- **Condition_Type**: 条件类型，可选值为 "level"、"title_contains"、"description_contains"、"alert_id_contains"

## 需求

### 需求 1: 插件基础结构

**用户故事:** 作为插件开发者，我希望插件符合 AstrBot v4+ 规范，以便能够在 AstrBot 环境中正常加载和运行。

#### 验收标准

1. THE Plugin SHALL 使用 `main.py` 作为入口文件
2. THE Plugin SHALL 继承 `astrbot.api.star.Star` 类
3. THE Plugin SHALL 使用 `@register` 装饰器注册插件元信息（名称、作者、描述、版本、仓库 URL）
4. THE Plugin SHALL 在 `__init__` 方法中接收 `Context` 参数并调用父类构造函数
5. THE Plugin SHALL 实现 `terminate()` 方法用于资源清理

### 需求 2: 配置管理

**用户故事:** 作为系统管理员，我希望通过配置文件灵活控制插件行为，以便适应不同的运维场景。

#### 验收标准

1. THE Plugin SHALL 使用 `_conf_schema.json` 定义配置项
2. THE Configuration SHALL 包含 `enable_webhook` (bool) 字段，用于启用/禁用 HTTP Webhook 服务
3. THE Configuration SHALL 包含 `webhook_port` (int) 字段，默认值为 8081
4. THE Configuration SHALL 包含 `enable_websocket` (bool) 字段，用于启用/禁用 WebSocket 服务
5. THE Configuration SHALL 包含 `websocket_port` (int) 字段，默认值为 8082
6. THE Configuration SHALL 包含 `min_alert_level` (string) 字段，可选值为 "info"、"warning"、"critical"，默认值为 "info"
7. THE Configuration SHALL 包含 `routing_rules` (template_list) 字段，用于定义路由规则列表
8. THE Configuration SHALL 包含 `default_target_session` (string) 字段，用于指定默认目标会话的 unified_msg_origin
9. THE Configuration SHALL 包含 `message_template` (text) 字段，用于定义 Jinja2 消息模板
10. THE Configuration SHALL 包含 `websocket_heartbeat_interval` (int) 字段，默认值为 30 秒

### 需求 3: HTTP Webhook 服务

**用户故事:** 作为运维系统开发者，我希望通过 HTTP POST 请求发送告警数据，以便快速集成到现有系统。

#### 验收标准

1. WHEN `enable_webhook` 为 true，THE Plugin SHALL 启动 aiohttp HTTP 服务器
2. THE Webhook_Server SHALL 监听配置的 `webhook_port` 端口
3. THE Webhook_Server SHALL 提供 POST `/alert/webhook` 路径接收告警数据
4. WHEN 接收到 POST 请求，THE Webhook_Server SHALL 解析 JSON 请求体
5. WHEN JSON 解析失败，THE Webhook_Server SHALL 返回 HTTP 400 状态码和错误信息
6. WHEN 告警数据有效，THE Webhook_Server SHALL 返回 HTTP 200 状态码和成功消息
7. THE Webhook_Server SHALL 在 `terminate()` 方法中优雅关闭

### 需求 4: WebSocket 服务

**用户故事:** 作为运维系统开发者，我希望通过 WebSocket 长连接发送告警数据，以便实现实时推送和双向通信。

#### 验收标准

1. WHEN `enable_websocket` 为 true，THE Plugin SHALL 启动 aiohttp WebSocket 服务器
2. THE WebSocket_Server SHALL 监听配置的 `websocket_port` 端口
3. THE WebSocket_Server SHALL 提供 `/alert/ws` 路径接收 WebSocket 连接
4. THE WebSocket_Server SHALL 支持多个客户端同时连接
5. WHEN 客户端连接成功，THE WebSocket_Server SHALL 记录连接并发送欢迎消息
6. THE WebSocket_Server SHALL 每隔 `websocket_heartbeat_interval` 秒发送 ping 消息
7. WHEN 接收到客户端的 pong 消息，THE WebSocket_Server SHALL 更新心跳时间戳
8. WHEN 接收到客户端的文本消息，THE WebSocket_Server SHALL 解析 JSON 数据
9. WHEN JSON 解析失败，THE WebSocket_Server SHALL 发送错误消息给客户端
10. WHEN 客户端断开连接，THE WebSocket_Server SHALL 清理连接记录
11. THE WebSocket_Server SHALL 在 `terminate()` 方法中关闭所有连接并停止服务

### 需求 5: 告警数据解析

**用户故事:** 作为插件开发者，我希望统一解析告警数据格式，以便支持多种接入方式。

#### 验收标准

1. THE Plugin SHALL 接受包含以下字段的 JSON 告警数据：`alert_id` (string)、`level` (string)、`title` (string)、`description` (string)、`timestamp` (string)、`url` (string, 可选)
2. WHEN 告警数据缺少必需字段，THE Plugin SHALL 记录错误日志并拒绝处理
3. WHEN `level` 字段值不在 ["info", "warning", "critical"] 中，THE Plugin SHALL 记录警告日志并使用默认值 "info"
4. THE Plugin SHALL 将解析后的告警数据传递给消息转发模块

### 需求 6: 告警级别过滤

**用户故事:** 作为系统管理员，我希望只转发重要的告警消息，以便减少消息噪音。

#### 验收标准

1. THE Plugin SHALL 定义告警级别优先级：info < warning < critical
2. WHEN 告警的 `level` 低于配置的 `min_alert_level`，THE Plugin SHALL 丢弃该告警并记录日志
3. WHEN 告警的 `level` 大于或等于配置的 `min_alert_level`，THE Plugin SHALL 转发该告警

### 需求 7: 消息模板渲染

**用户故事:** 作为系统管理员，我希望自定义告警消息格式，以便满足不同的展示需求。

#### 验收标准

1. THE Plugin SHALL 使用 Jinja2 模板引擎渲染消息内容
2. THE Plugin SHALL 将告警数据的所有字段作为模板变量传递给 Jinja2
3. WHEN 模板渲染失败，THE Plugin SHALL 记录错误日志并使用默认消息格式
4. THE Plugin SHALL 支持在模板中使用条件判断和循环语句

### 需求 8: 消息路由和发送

**用户故事:** 作为系统管理员，我希望根据告警条件将消息路由到不同的目标会话，以便实现灵活的告警分发策略。

#### 验收标准

1. THE Plugin SHALL 支持配置多条路由规则
2. THE Routing_Rule SHALL 包含 `condition_type` 字段，可选值为 "level"、"title_contains"、"description_contains"、"alert_id_contains"
3. THE Routing_Rule SHALL 包含 `condition_value` 字段，用于指定匹配值
4. THE Routing_Rule SHALL 包含 `target_session` 字段，用于指定目标会话的 unified_msg_origin
5. WHEN 告警匹配多条规则，THE Plugin SHALL 使用第一条匹配的规则
6. WHEN 告警不匹配任何规则，THE Plugin SHALL 使用 `default_target_session` 发送消息
7. WHEN `default_target_session` 未配置且无匹配规则，THE Plugin SHALL 记录警告日志并跳过发送
8. THE Plugin SHALL 使用 `self.context.send_message()` 方法发送消息
9. THE Plugin SHALL 构建包含纯文本的 `Message_Chain`
10. WHEN 消息发送失败，THE Plugin SHALL 记录错误日志并捕获异常

### 需求 9: 路由规则匹配

**用户故事:** 作为系统管理员，我希望路由规则能够准确匹配告警条件，以便将告警发送到正确的目标。

#### 验收标准

1. WHEN `condition_type` 为 "level"，THE Plugin SHALL 进行精确匹配（告警级别等于 `condition_value`）
2. WHEN `condition_type` 为 "title_contains"，THE Plugin SHALL 检查告警标题是否包含 `condition_value`（不区分大小写）
3. WHEN `condition_type` 为 "description_contains"，THE Plugin SHALL 检查告警描述是否包含 `condition_value`（不区分大小写）
4. WHEN `condition_type` 为 "alert_id_contains"，THE Plugin SHALL 检查告警 ID 是否包含 `condition_value`（不区分大小写）
5. WHEN 路由规则的 `condition_type` 无效，THE Plugin SHALL 记录警告日志并跳过该规则
6. WHEN 路由规则的 `target_session` 为空，THE Plugin SHALL 记录警告日志并跳过该规则

### 需求 10: 异步非阻塞操作

**用户故事:** 作为插件开发者，我希望所有网络操作都是异步的，以便不阻塞 AstrBot 主线程。

#### 验收标准

1. THE Plugin SHALL 使用 `asyncio` 进行异步编程
2. THE Plugin SHALL 使用 `aiohttp` 作为 HTTP 和 WebSocket 服务器框架
3. THE Plugin SHALL 使用 `async def` 定义所有异步方法
4. THE Plugin SHALL 使用 `await` 调用所有异步操作
5. THE Plugin SHALL 不使用同步阻塞的网络库（如 Flask、http.server）

### 需求 11: 日志记录

**用户故事:** 作为系统管理员，我希望插件记录详细的运行日志，以便排查问题和监控状态。

#### 验收标准

1. THE Plugin SHALL 使用 `from astrbot.api import logger` 导入日志模块
2. THE Plugin SHALL 在服务启动时记录 info 级别日志
3. THE Plugin SHALL 在接收到告警时记录 info 级别日志
4. WHEN 发生错误时，THE Plugin SHALL 记录 error 级别日志并包含异常堆栈
5. WHEN 告警被过滤时，THE Plugin SHALL 记录 debug 级别日志
6. WHEN 路由规则匹配时，THE Plugin SHALL 记录 debug 级别日志，包含匹配的规则和目标会话

### 需求 12: 优雅关闭

**用户故事:** 作为插件开发者，我希望插件能够优雅地关闭所有服务，以便避免资源泄漏。

#### 验收标准

1. THE Plugin SHALL 在 `terminate()` 方法中关闭 HTTP 服务器
2. THE Plugin SHALL 在 `terminate()` 方法中关闭所有 WebSocket 连接
3. THE Plugin SHALL 在 `terminate()` 方法中关闭 WebSocket 服务器
4. THE Plugin SHALL 在关闭服务时记录日志
5. THE Plugin SHALL 捕获并记录关闭过程中的异常

### 需求 13: 依赖管理

**用户故事:** 作为插件用户，我希望插件自动安装所需的第三方库，以便简化部署流程。

#### 验收标准

1. THE Plugin SHALL 在 `requirements.txt` 中列出所有第三方依赖
2. THE Plugin SHALL 包含 `aiohttp` 依赖（用于 HTTP 和 WebSocket 服务）
3. THE Plugin SHALL 包含 `jinja2` 依赖（用于模板渲染）
4. THE Plugin SHALL 不包含 AstrBot 核心库依赖（由 AstrBot 提供）

### 需求 14: 元数据定义

**用户故事:** 作为插件开发者，我希望定义插件的元数据信息，以便在 AstrBot 插件市场中展示。

#### 验收标准

1. THE Plugin SHALL 在 `metadata.yaml` 中定义插件名称、作者、描述、版本、仓库 URL
2. THE Plugin SHALL 在 `metadata.yaml` 中声明支持的 AstrBot 最低版本（v4.9.0+）
3. THE Plugin SHALL 在 `metadata.yaml` 中声明插件类型为 "star"

### 需求 15: 文档说明

**用户故事:** 作为插件用户，我希望有详细的使用文档，以便快速上手和测试插件。

#### 验收标准

1. THE Plugin SHALL 提供 `README.md` 文档
2. THE README SHALL 包含插件功能简介
3. THE README SHALL 包含安装步骤说明
4. THE README SHALL 包含配置项详细说明（包括路由规则配置示例）
5. THE README SHALL 包含 HTTP Webhook 测试示例（使用 curl 命令）
6. THE README SHALL 包含 WebSocket 测试示例（使用 Python 或其他工具）
7. THE README SHALL 包含路由规则配置示例和说明
8. THE README SHALL 包含常见问题解答

### 需求 16: 错误处理

**用户故事:** 作为插件开发者，我希望插件能够妥善处理各种异常情况，以便保证系统稳定性。

#### 验收标准

1. WHEN HTTP 请求解析失败，THE Plugin SHALL 返回 400 错误并记录日志
2. WHEN WebSocket 消息解析失败，THE Plugin SHALL 发送错误消息给客户端并记录日志
3. WHEN 消息发送失败，THE Plugin SHALL 记录错误日志但不中断服务
4. WHEN 模板渲染失败，THE Plugin SHALL 使用默认消息格式并记录日志
5. WHEN 服务启动失败，THE Plugin SHALL 记录错误日志并抛出异常
6. WHEN 路由规则配置无效，THE Plugin SHALL 记录警告日志并跳过该规则
7. WHEN 没有匹配的路由规则且无默认目标，THE Plugin SHALL 记录警告日志并跳过发送
