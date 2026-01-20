"""
数据模型定义

定义告警数据的数据类
"""
from dataclasses import dataclass
from typing import Optional


@dataclass
class Alert:
    """告警数据模型
    
    包含告警的所有必需字段和可选字段
    """
    alert_id: str
    level: str  # "info", "warning", "critical"
    title: str
    description: str
    timestamp: str
    url: Optional[str] = None


@dataclass
class RoutingRule:
    """路由规则数据模型
    
    定义告警如何根据条件匹配到目标会话
    """
    condition_type: str  # "level", "title_contains", "description_contains", "alert_id_contains"
    condition_value: str
    target_session: str
