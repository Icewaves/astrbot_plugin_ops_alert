"""
消息渲染器

使用 Jinja2 模板引擎渲染告警消息
"""
from jinja2 import Template, TemplateError
from .models import Alert
from astrbot.api import logger


class MessageRenderer:
    """消息渲染器
    
    使用 Jinja2 模板引擎将告警数据渲染为格式化的消息文本
    """
    
    # 预设模板（支持中英文键名）
    TEMPLATES = {
        "default": """🚨 {{ level|upper }} 告警

标题: {{ title }}
描述: {{ description }}
时间: {{ timestamp }}
{% if url %}链接: {{ url }}{% endif %}
告警ID: {{ alert_id }}""",
        
        "默认": """🚨 {{ level|upper }} 告警

标题: {{ title }}
描述: {{ description }}
时间: {{ timestamp }}
{% if url %}链接: {{ url }}{% endif %}
告警ID: {{ alert_id }}""",
        
        "simple": """【{{ level|upper }}】{{ title }}

{{ description }}

时间: {{ timestamp }}{% if url %}
链接: {{ url }}{% endif %}""",
        
        "简洁": """【{{ level|upper }}】{{ title }}

{{ description }}

时间: {{ timestamp }}{% if url %}
链接: {{ url }}{% endif %}""",
        
        "detailed": """━━━━━━━━━━━━━━━━━━━━━━
🚨 告警通知
━━━━━━━━━━━━━━━━━━━━━━

📌 级别: {{ level|upper }}
📋 标题: {{ title }}

📝 详细描述:
{{ description }}

🕐 发生时间: {{ timestamp }}
{% if url %}🔗 详情链接: {{ url }}{% endif %}
🆔 告警编号: {{ alert_id }}

━━━━━━━━━━━━━━━━━━━━━━""",
        
        "详细": """━━━━━━━━━━━━━━━━━━━━━━
🚨 告警通知
━━━━━━━━━━━━━━━━━━━━━━

📌 级别: {{ level|upper }}
📋 标题: {{ title }}

📝 详细描述:
{{ description }}

🕐 发生时间: {{ timestamp }}
{% if url %}🔗 详情链接: {{ url }}{% endif %}
🆔 告警编号: {{ alert_id }}

━━━━━━━━━━━━━━━━━━━━━━""",
        
        "emoji": """{% if level == 'critical' %}🔴{% elif level == 'warning' %}🟡{% else %}🔵{% endif %} {{ level|upper }} 告警

📢 {{ title }}

💬 {{ description }}

⏰ {{ timestamp }}{% if url %}
🔗 {{ url }}{% endif %}
🏷️ {{ alert_id }}""",
        
        "表情符号": """{% if level == 'critical' %}🔴{% elif level == 'warning' %}🟡{% else %}🔵{% endif %} {{ level|upper }} 告警

📢 {{ title }}

💬 {{ description }}

⏰ {{ timestamp }}{% if url %}
🔗 {{ url }}{% endif %}
🏷️ {{ alert_id }}"""
    }
    
    def __init__(self, template_type: str = "default", custom_template: str = ""):
        """初始化渲染器，编译 Jinja2 模板
        
        Args:
            template_type: 模板类型 (default/默认/simple/简洁/detailed/详细/emoji/表情符号/custom/自定义)
            custom_template: 自定义模板字符串（仅当 template_type 为 custom/自定义 时使用）
        """
        # 选择模板
        if template_type in ["custom", "自定义"] and custom_template and custom_template.strip():
            template_str = custom_template
            logger.info("使用自定义消息模板")
        elif template_type in self.TEMPLATES:
            template_str = self.TEMPLATES[template_type]
            logger.info(f"使用预设消息模板: {template_type}")
        else:
            template_str = self.TEMPLATES["default"]
            logger.warning(f"未知的模板类型 '{template_type}'，使用默认模板")
        
        try:
            self.template = Template(template_str)
            logger.info("消息模板编译成功")
        except TemplateError as e:
            logger.error(f"模板编译失败: {e}，使用默认模板")
            self.template = Template(self.TEMPLATES["default"])
    
    def render(self, alert: Alert) -> str:
        """渲染告警消息
        
        将告警数据传递给 Jinja2 模板进行渲染
        
        Args:
            alert: 待渲染的告警对象
            
        Returns:
            str: 渲染后的消息文本
        """
        try:
            # 将 Alert 对象转换为字典，传递给模板
            alert_dict = {
                "alert_id": alert.alert_id,
                "level": alert.level,
                "title": alert.title,
                "description": alert.description,
                "timestamp": alert.timestamp,
                "url": alert.url
            }
            
            # 渲染模板
            message = self.template.render(**alert_dict)
            logger.debug(f"消息渲染成功: alert_id={alert.alert_id}")
            return message
            
        except TemplateError as e:
            logger.error(f"模板渲染失败: {e}，使用默认模板回退")
            # 回退到默认模板
            try:
                default_template = Template(self.TEMPLATES["default"])
                alert_dict = {
                    "alert_id": alert.alert_id,
                    "level": alert.level,
                    "title": alert.title,
                    "description": alert.description,
                    "timestamp": alert.timestamp,
                    "url": alert.url
                }
                message = default_template.render(**alert_dict)
                return message
            except Exception as fallback_error:
                logger.error(f"默认模板渲染也失败: {fallback_error}")
                # 最后的回退：返回简单的文本格式
                return (
                    f"🚨 {alert.level.upper()} 告警\n\n"
                    f"标题: {alert.title}\n"
                    f"描述: {alert.description}\n"
                    f"时间: {alert.timestamp}\n"
                    f"{'链接: ' + alert.url if alert.url else ''}\n"
                    f"告警ID: {alert.alert_id}"
                )
        except Exception as e:
            logger.error(f"渲染过程发生未预期错误: {e}")
            # 最后的回退：返回简单的文本格式
            return (
                f"🚨 {alert.level.upper()} 告警\n\n"
                f"标题: {alert.title}\n"
                f"描述: {alert.description}\n"
                f"时间: {alert.timestamp}\n"
                f"{'链接: ' + alert.url if alert.url else ''}\n"
                f"告警ID: {alert.alert_id}"
            )
    
    @staticmethod
    def get_default_template() -> str:
        """获取默认消息模板（保留用于兼容性）
        
        Returns:
            str: 默认的 Jinja2 模板字符串
        """
        return MessageRenderer.TEMPLATES["default"]
