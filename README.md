# 运维告警转发插件

一个用于 AstrBot 的运维告警转发插件，可以接收来自运维系统的告警/提醒数据，并通过 AstrBot 的消息适配器将告警主动推送到指定的通讯平台（如微信公众号、企业微信、QQ、飞书、钉钉等）。

## ✨ 功能特性

- 🔌 **多种接入方式**：支持 HTTP Webhook 和 WebSocket 两种接入方式
- 🎯 **智能路由**：支持基于条件的路由规则，将不同类型的告警发送到不同的目标会话
- 🔍 **告警过滤**：可根据告警级别（info/warning/critical）过滤消息，减少消息噪音
- 🎨 **多种消息模板**：内置默认、简洁、详细、表情符号等多种模板，支持 Jinja2 自定义模板
- 🔄 **告警去重**：自动去重短时间内的重复告警，避免消息轰炸
- 📱 **企业微信 Webhook 支持**：直接支持企业微信群机器人 Webhook URL
- ⚡ **异步非阻塞**：基于 asyncio 和 aiohttp，不阻塞 AstrBot 主线程
- 🔄 **多客户端支持**：WebSocket 模式支持多个客户端同时连接
- 💓 **心跳机制**：WebSocket 连接自动心跳保活
- 🛠️ **便捷指令**：提供 `/获取会话ID` 和 `/测试告警` 指令，方便配置和调试

## 📋 系统要求

- AstrBot v4.9.0 或更高版本
- Python 3.8+

## 🚀 安装步骤

### 方法一：通过 AstrBot 插件市场安装（推荐）

1. 打开 AstrBot WebUI
2. 进入「插件市场」
3. 搜索「运维告警转发」
4. 点击「安装」

### 方法二：手动安装

1. 克隆本仓库到 AstrBot 的插件目录：

```bash
cd <AstrBot安装目录>/data/plugins
git clone https://github.com/Icewaves/astrbot_plugin_ops_alert.git ops-alert-forwarder
```

2. 重启 AstrBot 或在 WebUI 中热重载插件

## ⚙️ 配置说明

在 AstrBot WebUI 的插件配置页面进行配置，或直接编辑配置文件。

### 基础配置

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| `enable_webhook` | bool | `true` | 是否启用 HTTP Webhook 服务 |
| `webhook_port` | int | `8081` | HTTP Webhook 服务器监听端口 |
| `enable_websocket` | bool | `false` | 是否启用 WebSocket 服务 |
| `websocket_port` | int | `8082` | WebSocket 服务器监听端口 |
| `min_alert_level` | string | `"信息"` | 最低告警级别，可选值：`信息`、`警告`、`严重` |
| `default_target_session` | string | `""` | 默认目标会话的 unified_msg_origin，支持多个会话（用逗号分隔） |
| `routing_rules_json` | text | `"[]"` | 路由规则配置（JSON 格式），支持任意数量的规则 |
| `message_template_type` | string | `"默认"` | 消息模板类型，可选：`默认`、`简洁`、`详细`、`表情符号`、`自定义` |
| `message_template_custom` | text | `""` | 自定义消息模板（Jinja2 格式），仅当模板类型为 `自定义` 时生效 |
| `websocket_heartbeat_interval` | int | `30` | WebSocket 心跳间隔（秒） |

### 路由规则配置

路由规则允许你根据告警的不同属性将消息发送到不同的目标会话。规则按顺序匹配，使用第一条匹配的规则。

#### 路由规则字段

| 字段 | 类型 | 说明 |
|------|------|------|
| `enabled` | bool | 是否启用该规则（可选，默认 `true`） |
| `condition_type` | string | 条件类型，可选值：<br>- `告警级别` 或 `level`：精确匹配告警级别<br>- `标题包含` 或 `title_contains`：标题包含指定字符串（不区分大小写）<br>- `描述包含` 或 `description_contains`：描述包含指定字符串（不区分大小写）<br>- `告警ID包含` 或 `alert_id_contains`：告警 ID 包含指定字符串（不区分大小写） |
| `condition_value` | string | 匹配值，支持多个值（用逗号分隔），满足任一即匹配 |
| `target_session` | string | 目标会话的 unified_msg_origin，支持多个会话（用逗号分隔） |

#### 路由规则配置示例

在 WebUI 的"路由规则配置（JSON格式）"中，输入 JSON 格式的规则数组：

```json
[
  {
    "enabled": true,
    "condition_type": "告警级别",
    "condition_value": "严重",
    "target_session": "qq_group_123456789"
  },
  {
    "enabled": true,
    "condition_type": "标题包含",
    "condition_value": "数据库,MySQL",
    "target_session": "qq_group_987654321,qq_group_111111111"
  },
  {
    "enabled": true,
    "condition_type": "描述包含",
    "condition_value": "生产环境",
    "target_session": "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=your-key-here"
  },
  {
    "enabled": false,
    "condition_type": "告警ID包含",
    "condition_value": "PROD",
    "target_session": "qq_group_222222222"
  }
]
```

#### 路由规则说明

1. **规则优先级**：规则按配置顺序匹配，使用第一条匹配的规则
2. **默认目标**：如果没有匹配的规则，使用 `default_target_session`
3. **大小写不敏感**：所有 `contains` 类型的匹配都不区分大小写
4. **多值支持**：`condition_value` 和 `target_session` 都支持多个值（用逗号分隔）
5. **企业微信 Webhook**：`target_session` 可以直接填写企业微信群机器人的 Webhook URL
6. **中英文兼容**：`condition_type` 支持中文和英文配置
7. **调试日志**：路由匹配过程会记录 debug 级别日志，便于调试

### 消息模板配置

插件提供多种预设模板和自定义模板功能。

#### 预设模板

在配置中选择 `message_template_type`：

- **默认**：标准格式，包含所有告警信息
- **简洁**：精简格式，适合移动端查看
- **详细**：详细格式，带分隔线和图标
- **表情符号**：使用彩色圆点表示告警级别

#### 自定义模板

选择模板类型为 `自定义`，然后在 `message_template_custom` 中使用 Jinja2 语法编写模板。

**可用变量**：
- `alert_id`：告警 ID
- `level`：告警级别（info/warning/critical）
- `title`：告警标题
- `description`：告警描述
- `timestamp`：告警时间戳
- `url`：告警链接（可选）
- `project_name`：项目名称（可选，扩展字段）
- `residual_risk_name`：残余风险名称（可选，扩展字段）
- `risk_level`：风险等级（可选，扩展字段）

**自定义模板示例**：

```jinja2
⚠️ 【{{ level|upper }}】{{ title }}

📝 详情：{{ description }}
{% if project_name %}📂 项目：{{ project_name }}{% endif %}
🕐 时间：{{ timestamp }}
{% if url %}🔗 查看详情：{{ url }}{% endif %}
🆔 ID：{{ alert_id }}
```

## 📡 使用方法

### 获取目标会话 ID

**方法一：使用插件指令（推荐）**

在目标群或私聊中发送指令：
```
/获取会话ID
```

插件会回复当前会话的 `unified_msg_origin`，直接复制到配置中即可。

**方法二：查看日志**

在 AstrBot 日志中查找 `unified_msg_origin`，格式通常为：

- QQ 群：`qq_group_123456789`
- QQ 私聊：`qq_private_987654321`
- 企业微信：`wecom_ai_bot:FriendMessage:wecom_ai_bot_wecomai_xxx`
- 企业微信群机器人 Webhook：`https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=xxx`

### 测试告警功能

在任意会话中发送指令：
```
/测试告警
```

插件会向当前会话发送一条测试告警消息，用于验证配置是否正确。

### HTTP Webhook 方式

#### 告警数据格式

```json
{
  "alert_id": "ALERT-2024-001",
  "level": "critical",
  "title": "服务器 CPU 使用率过高",
  "description": "服务器 prod-web-01 的 CPU 使用率达到 95%，持续时间超过 5 分钟",
  "timestamp": "2026-01-13 14:30:00",
  "url": "https://monitor.example.com/alerts/001"
}
```

#### 字段说明

| 字段 | 类型 | 必需 | 说明 |
|------|------|------|------|
| `alert_id` | string | ✅ | 告警唯一标识符 |
| `level` | string | ✅ | 告警级别：`info`、`warning`、`critical` |
| `title` | string | ✅ | 告警标题 |
| `description` | string | ✅ | 告警详细描述 |
| `timestamp` | string | ✅ | 告警时间戳 |
| `url` | string | ❌ | 告警详情链接（可选） |
| `project_name` | string | ❌ | 项目名称（可选，扩展字段） |
| `residual_risk_name` | string | ❌ | 残余风险名称（可选，扩展字段） |
| `risk_level` | string | ❌ | 风险等级（可选，扩展字段） |

#### 测试示例（使用 curl）

```bash
# 发送一个 critical 级别的告警
curl -X POST http://localhost:8081/alert/webhook \
  -H "Content-Type: application/json" \
  -d '{
    "alert_id": "TEST-001",
    "level": "critical",
    "title": "测试告警",
    "description": "这是一条测试告警消息",
    "timestamp": "2026-01-13 14:30:00",
    "url": "https://example.com"
  }'

# 发送一个 warning 级别的告警
curl -X POST http://localhost:8081/alert/webhook \
  -H "Content-Type: application/json" \
  -d '{
    "alert_id": "TEST-002",
    "level": "warning",
    "title": "磁盘空间告警",
    "description": "服务器 /data 分区使用率达到 80%",
    "timestamp": "2026-01-13 14:35:00"
  }'

# 发送一个 info 级别的告警
curl -X POST http://localhost:8081/alert/webhook \
  -H "Content-Type: application/json" \
  -d '{
    "alert_id": "TEST-003",
    "level": "info",
    "title": "服务重启通知",
    "description": "应用服务已成功重启",
    "timestamp": "2026-01-13 14:40:00"
  }'
```

#### 响应示例

成功响应（HTTP 200）：
```json
{
  "status": "ok",
  "message": "Alert received"
}
```

失败响应（HTTP 400）：
```json
{
  "status": "error",
  "message": "Missing required field: title"
}
```

### WebSocket 方式

#### Python 测试脚本

创建文件 `test_websocket.py`：

```python
import asyncio
import json
import aiohttp

async def send_alert():
    """通过 WebSocket 发送告警"""
    uri = "ws://localhost:8082/alert/ws"
    
    async with aiohttp.ClientSession() as session:
        async with session.ws_connect(uri) as ws:
            print("✅ WebSocket 连接成功")
            
            # 接收欢迎消息
            welcome = await ws.receive_json()
            print(f"📨 收到欢迎消息: {welcome}")
            
            # 发送告警数据
            alert_data = {
                "alert_id": "WS-TEST-001",
                "level": "critical",
                "title": "WebSocket 测试告警",
                "description": "这是通过 WebSocket 发送的测试告警",
                "timestamp": "2026-01-13 15:00:00",
                "url": "https://example.com/alert/ws-001"
            }
            
            await ws.send_json(alert_data)
            print(f"📤 已发送告警: {alert_data['alert_id']}")
            
            # 等待一段时间以接收可能的响应
            await asyncio.sleep(2)
            
            # 发送多条告警
            for i in range(3):
                alert = {
                    "alert_id": f"WS-TEST-{i+2:03d}",
                    "level": ["info", "warning", "critical"][i % 3],
                    "title": f"批量测试告警 #{i+1}",
                    "description": f"这是第 {i+1} 条批量测试告警",
                    "timestamp": "2026-01-13 15:00:00"
                }
                await ws.send_json(alert)
                print(f"📤 已发送告警: {alert['alert_id']}")
                await asyncio.sleep(1)
            
            print("✅ 所有告警发送完成")
            
            # 保持连接以测试心跳
            print("💓 等待心跳测试（30秒）...")
            await asyncio.sleep(30)

if __name__ == "__main__":
    asyncio.run(send_alert())
```

运行测试：

```bash
python test_websocket.py
```

#### JavaScript/Node.js 测试脚本

创建文件 `test_websocket.js`：

```javascript
const WebSocket = require('ws');

const ws = new WebSocket('ws://localhost:8082/alert/ws');

ws.on('open', function open() {
  console.log('✅ WebSocket 连接成功');
  
  // 发送告警数据
  const alert = {
    alert_id: 'JS-TEST-001',
    level: 'warning',
    title: 'JavaScript 测试告警',
    description: '这是通过 JavaScript 发送的测试告警',
    timestamp: new Date().toISOString(),
    url: 'https://example.com/alert/js-001'
  };
  
  ws.send(JSON.stringify(alert));
  console.log('📤 已发送告警:', alert.alert_id);
});

ws.on('message', function message(data) {
  console.log('📨 收到消息:', data.toString());
});

ws.on('error', function error(err) {
  console.error('❌ 错误:', err);
});

ws.on('close', function close() {
  console.log('🔌 连接已关闭');
});
```

运行测试：

```bash
npm install ws
node test_websocket.js
```

## 🔧 集成示例

### Prometheus Alertmanager

在 Alertmanager 配置中添加 webhook receiver：

```yaml
receivers:
  - name: 'astrbot-webhook'
    webhook_configs:
      - url: 'http://<AstrBot服务器IP>:8081/alert/webhook'
        send_resolved: true

route:
  receiver: 'astrbot-webhook'
  group_by: ['alertname']
  group_wait: 10s
  group_interval: 10s
  repeat_interval: 1h
```

需要编写一个中间转换服务将 Alertmanager 的告警格式转换为本插件的格式。

### Zabbix

在 Zabbix 中创建 Media Type：

1. 类型：Webhook
2. 脚本：编写 JavaScript 脚本调用本插件的 HTTP API
3. 参数：配置告警字段映射

### 自定义监控系统

在你的监控系统中，当检测到告警时，发送 HTTP POST 请求到插件的 Webhook 端点：

```python
import requests

def send_alert_to_astrbot(alert_data):
    """发送告警到 AstrBot"""
    url = "http://localhost:8081/alert/webhook"
    
    payload = {
        "alert_id": alert_data["id"],
        "level": alert_data["severity"],  # info/warning/critical
        "title": alert_data["title"],
        "description": alert_data["message"],
        "timestamp": alert_data["time"],
        "url": alert_data.get("link")
    }
    
    try:
        response = requests.post(url, json=payload, timeout=5)
        response.raise_for_status()
        print(f"✅ 告警已发送: {alert_data['id']}")
    except Exception as e:
        print(f"❌ 发送失败: {e}")
```


## ❓ 常见问题

### Q1: 如何查看目标会话的 unified_msg_origin？

**A:** 在 AstrBot 日志中搜索 `unified_msg_origin`，或者在目标群/私聊中发送任意消息，查看日志中的会话标识。

### Q2: 告警没有发送到指定的目标会话？

**A:** 请检查：
1. `default_target_session` 或路由规则中的 `target_session` 是否正确
2. 告警级别是否低于 `min_alert_level` 被过滤
3. 路由规则是否正确匹配（查看 debug 日志）
4. AstrBot 是否已连接到目标平台

### Q3: 如何调试路由规则？

**A:** 
1. 将 AstrBot 日志级别设置为 DEBUG
2. 查看日志中的路由匹配信息
3. 确认规则的 `condition_type` 和 `condition_value` 是否正确
4. 注意 `contains` 类型匹配不区分大小写

### Q4: WebSocket 连接频繁断开？

**A:** 
1. 检查网络稳定性
2. 调整 `websocket_heartbeat_interval` 参数
3. 确保客户端正确响应 ping/pong 消息
4. 查看日志中的错误信息

### Q5: 如何自定义消息格式？

**A:** 在配置中设置 `message_template`，使用 Jinja2 模板语法。可用变量：`alert_id`、`level`、`title`、`description`、`timestamp`、`url`。

### Q6: 支持哪些通讯平台？

**A:** 本插件通过 AstrBot 发送消息，支持 AstrBot 支持的所有平台，包括：
- QQ（官方 Bot、go-cqhttp）
- 微信公众号
- 企业微信
- 飞书
- 钉钉
- Telegram
- Discord
- Slack
- 等等

### Q7: 端口被占用怎么办？

**A:** 在插件配置中修改 `webhook_port` 或 `websocket_port` 为其他可用端口。

### Q8: 如何过滤低级别告警？

**A:** 设置 `min_alert_level` 为 `warning` 或 `critical`，只转发重要告警。

### Q9: 可以同时启用 Webhook 和 WebSocket 吗？

**A:** 可以。将 `enable_webhook` 和 `enable_websocket` 都设置为 `true` 即可。

### Q10: 如何测试路由规则是否生效？

**A:** 
1. 配置路由规则
2. 在目标会话中发送 `/测试告警` 指令
3. 或使用 curl 发送测试告警（参考上方示例）
4. 查看 AstrBot 日志中的路由匹配信息
5. 确认消息是否发送到正确的目标会话

### Q11: 告警去重是如何工作的？

**A:** 插件会记录最近 60 秒内处理过的告警 ID，如果在此时间窗口内收到相同 ID 的告警，会自动跳过处理，避免重复发送。

### Q12: 如何使用企业微信群机器人？

**A:** 
1. 在企业微信群中添加群机器人，获取 Webhook URL
2. 将 Webhook URL 直接填写到 `target_session` 或 `default_target_session` 配置中
3. 插件会自动识别并使用企业微信 Webhook API 发送消息

## 📝 更新日志

### v1.0.0 (2026-01-20)

- ✨ 初始版本发布
- 🔌 支持 HTTP Webhook 和 WebSocket 接入
- 🎯 支持基于条件的智能路由规则（支持任意数量规则）
- 🔍 支持告警级别过滤（中英文配置）
- 🎨 内置多种消息模板，支持 Jinja2 自定义模板
- 🔄 自动去重短时间内的重复告警
- 📱 直接支持企业微信群机器人 Webhook
- 🛠️ 提供 `/获取会话ID` 和 `/测试告警` 便捷指令
- ⚡ 完全异步非阻塞架构
- 🌐 支持多目标会话（路由规则和默认目标均支持多个会话）

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

## 📄 许可证

MIT License

## 🔗 相关链接

- [AstrBot 官方文档](https://docs.astrbot.app/)
- [AstrBot GitHub](https://github.com/Soulter/AstrBot)
- [插件开发指南](https://docs.astrbot.app/dev-plugin/)
- [问题反馈](https://github.com/Icewaves/astrbot_plugin_ops_alert/issues)

## 💬 联系方式

- AstrBot 开发者 QQ 群：975206796
- 插件作者：Icewaves

---

**⭐ 如果这个插件对你有帮助，请给个 Star！**
