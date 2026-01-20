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
    # 扩展字段：残余风险信息
    residual_risk_id: Optional[str] = None  # 残余风险ID
    residual_risk_name: Optional[str] = None  # 残余风险名称
    project_name: Optional[str] = None  # 所属项目名称
    risk_level: Optional[str] = None  # 风险等级


@dataclass
class RoutingRule:
    """路由规则数据模型
    
    定义告警如何根据条件匹配到目标会话
    """
    condition_type: str  # "level", "title_contains", "description_contains", "alert_id_contains"
    condition_value: str
    target_session: str
