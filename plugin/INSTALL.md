# 插件安装说明

## 安装步骤

1. 将整个 `plugin` 目录复制到 AstrBot 的插件目录：
   ```
   <AstrBot安装目录>/data/plugins/ops-alert-forwarder/
   ```

2. 在 AstrBot WebUI 中重载插件，或重启 AstrBot

3. 在插件配置页面进行配置

## 目录结构

```
plugin/
├── main.py                  # 插件主文件
├── models.py                # 数据模型
├── parser.py                # 告警数据解析器
├── filter.py                # 告警过滤器
├── router.py                # 告警路由器
├── renderer.py              # 消息渲染器
├── sender.py                # 消息发送器
├── webhook_server.py        # HTTP Webhook 服务器
├── websocket_server.py      # WebSocket 服务器
├── metadata.yaml            # 插件元数据
├── _conf_schema.json        # 配置项定义
├── requirements.txt         # 依赖包列表
├── README.md                # 使用文档
└── LICENSE                  # 许可证
```

## 依赖说明

插件依赖以下 Python 包（会自动安装）：
- aiohttp >= 3.9.0
- jinja2 >= 3.1.0

## 更多信息

详细使用说明请查看 README.md 文件。
