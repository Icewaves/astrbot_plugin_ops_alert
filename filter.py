"""
告警过滤器

根据告警级别过滤消息
"""
from .models import Alert
from astrbot.api import logger


class AlertFilter:
    """告警过滤器
    
    根据配置的最低告警级别过滤告警消息
    """
    
    # 告警级别优先级映射
    LEVEL_PRIORITY = {
        "info": 0,
        "warning": 1,
        "critical": 2
    }
    
    # 中文到英文的映射
    LEVEL_CN_TO_EN = {
        "信息": "info",
        "警告": "warning",
        "严重": "critical"
    }
    
    def __init__(self, min_level: str):
        """初始化过滤器
        
        Args:
            min_level: 最低告警级别阈值，可选值为 "info"、"warning"、"critical" 或 "信息"、"警告"、"严重"
        """
        # 支持中文配置值
        self.min_level = self.LEVEL_CN_TO_EN.get(min_level, min_level)
        self.min_priority = self.LEVEL_PRIORITY.get(self.min_level, 0)
        logger.info(f"告警过滤器初始化，最低级别: {min_level} -> {self.min_level} (优先级: {self.min_priority})")
    
    def should_forward(self, alert: Alert) -> bool:
        """判断告警是否应该转发
        
        根据告警级别与最低级别阈值比较，决定是否转发告警
        
        Args:
            alert: 待判断的告警对象
            
        Returns:
            bool: 如果告警级别大于或等于最低阈值返回 True，否则返回 False
        """
        alert_priority = self.LEVEL_PRIORITY.get(alert.level, 0)
        should_forward = alert_priority >= self.min_priority
        
        if not should_forward:
            logger.debug(
                f"告警被过滤: alert_id={alert.alert_id}, "
                f"level={alert.level} (优先级 {alert_priority}) < "
                f"min_level={self.min_level} (优先级 {self.min_priority})"
            )
        
        return should_forward
