# AstrBot 插件开发技术指南

本文档是 AstrBot 插件开发的关键技术内容汇总和索引。完整文档位于 `astrbot-docs/` 目录。

## 快速索引

1. **插件开发指南** - `astrbot-docs/01-插件开发指南.md`
2. **最小实例** - `astrbot-docs/02-最小实例.md`
3. **消息事件处理** - `astrbot-docs/03-消息事件处理.md`
4. **消息发送** - `astrbot-docs/04-消息发送.md`
5. **插件配置** - `astrbot-docs/05-插件配置.md`
6. **AI 功能** - `astrbot-docs/06-AI功能.md`
7. **插件存储** - `astrbot-docs/07-插件存储.md`
8. **文转图** - `astrbot-docs/08-文转图.md`
9. **会话控制** - `astrbot-docs/09-会话控制.md`
10. **杂项** - `astrbot-docs/10-杂项.md`

---

## 核心技术要点

### 1. 插件基础结构

```python
from astrbot.api.event import filter, AstrMessageEvent
from astrbot.api.star import Context, Star, register
from astrbot.api import logger

@register("插件名", "作者", "描述", "版本", "仓库URL")
class MyPlugin(Star):
    def __init__(self, context: Context):
        super().__init__(context)
    
    @filter.command("指令名")
    async def handler(self, event: AstrMessageEvent):
        '''指令描述'''
        yield event.plain_result("回复内容")
    
    async def terminate(self):
        '''插件卸载时调用'''
        pass
```

### 2. 事件过滤器

- `@filter.command("指令名")` - 注册指令
- `@filter.command_group("组名")` - 注册指令组
- `@filter.on_event()` - 接收所有事件
- `@filter.on_event(EventMessageType.GROUP_MESSAGE)` - 仅群聊
- `@filter.on_platform(PlatformAdapterType.AIOCQHTTP)` - 指定平台
- `@filter.admin_command("指令名")` - 管理员指令

### 3. 消息发送

**被动消息：**
```python
yield event.plain_result("文本")
yield event.image_result("图片路径或URL")
yield event.chain_result([消息链])
```

**主动消息：**
```python
await self.context.send_message(unified_msg_origin, message_chain)
```

**富媒体消息链：**
```python
import astrbot.api.message_components as Comp

chain = [
    Comp.At(qq=user_id),
    Comp.Plain("文本"),
    Comp.Image.fromURL("URL"),
    Comp.Image.fromFileSystem("路径"),
    Comp.File(file="路径", name="文件名"),
    Comp.Record(file="路径"),
    Comp.Video.fromURL("URL")
]
```

### 4. 插件配置

在插件目录创建 `_conf_schema.json`：

```json
{
  "配置项名": {
    "type": "string|int|float|bool|object|list|dict|template_list",
    "description": "描述",
    "hint": "提示信息",
    "default": "默认值",
    "options": ["选项1", "选项2"],
    "items": {}
  }
}
```

在插件中使用：配置会自动传入 `__init__()` 方法。

### 5. AI 功能

**调用大模型：**
```python
from astrbot.core.agent.tool import ToolSet

prov_id = await self.context.get_current_chat_provider_id(event.unified_msg_origin)
llm_resp = await self.context.tool_loop_agent(
    event=event,
    chat_provider_id=prov_id,
    prompt="提示词",
    tools=ToolSet([工具列表]),
    max_steps=30
)
```

**定义 Tool（装饰器方式）：**
```python
@self.context.register_tool()
async def tool_name(param: str) -> str:
    """
    工具描述
    
    Args:
        param(string): 参数描述
    
    Returns(string): 返回值描述
    """
    return "结果"
```

**注册 Tool：**
```python
def __init__(self, context: Context):
    super().__init__(context)
    self.context.register_llm_tool(ToolInstance())
```

### 6. 插件存储

**KV 存储（需 v4.9.2+）：**
```python
await self.put_kv_data("key", value)
value = await self.get_kv_data("key", default_value)
await self.delete_kv_data("key")
```

**大文件存储：**
```python
from astrbot.core.utils.astrbot_path import get_astrbot_data_path
plugin_data_path = get_astrbot_data_path() / "plugin_data" / self.name
```

### 7. 会话控制

用于实现多轮对话（需 v3.4.36+）：

```python
from astrbot.core.utils.session_waiter import session_waiter, SessionController

@session_waiter(timeout=60, record_history_chains=False)
async def waiter(controller: SessionController, event: AstrMessageEvent):
    # 处理用户输入
    await event.send(event.plain_result("回复"))
    
    # 保持会话
    controller.keep(timeout=60, reset_timeout=True)
    
    # 或停止会话
    # controller.stop()

try:
    await waiter(event)
except TimeoutError:
    yield event.plain_result("超时")
```

### 8. 事件钩子

- `@filter.on_bot_ready()` - Bot 初始化完成
- `@filter.on_waiting_llm_request()` - 等待 LLM 请求
- `@filter.on_llm_request()` - LLM 请求时
- `@filter.on_llm_response()` - LLM 响应时
- `@filter.on_decorating_result()` - 发送消息前
- `@filter.after_message_sent()` - 发送消息后

### 9. 常用 API

**获取消息信息：**
```python
event.message_str  # 纯文本内容
event.get_sender_name()  # 发送者名称
event.get_sender_id()  # 发送者 ID
event.get_group_id()  # 群组 ID
event.unified_msg_origin  # 会话唯一标识
```

**控制事件传播：**
```python
event.stop_event()  # 停止事件传播
```

**获取平台实例：**
```python
platform = self.context.get_platform(filter.PlatformAdapterType.AIOCQHTTP)
```

**获取所有插件：**
```python
plugins = self.context.get_all_stars()
```

### 10. 依赖管理

在插件目录创建 `requirements.txt`，列出所需的第三方库。

---

## 开发流程

1. 使用插件模板创建仓库
2. 克隆到 `data/plugins/<插件名>` 目录
3. 更新 `metadata.yaml` 元数据
4. 编写插件代码
5. 使用 WebUI 热重载测试
6. 发布到插件市场

## 支持的消息平台

QQ、企业微信应用、企业微信智能机器人、微信客服、微信公众号、飞书、钉钉、Telegram、Discord、Slack、Misskey、Satori 等。

## 参考资源

- 官方文档：https://docs.astrbot.app/
- 开发者 QQ 群：975206796
- 完整文档目录：`astrbot-docs/`
