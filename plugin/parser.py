"""
告警数据解析器

负责解析和验证告警 JSON 数据
"""
from typing import Optional, Dict, Any
from .models import Alert
from astrbot.api import logger


class AlertParser:
    """告警数据解析器
    
    提供静态方法用于解析和验证告警数据
    """
    
    # 必需字段列表
    REQUIRED_FIELDS = ["alert_id", "level", "title", "description", "timestamp"]
    
    # 有效的告警级别
    VALID_LEVELS = ["info", "warning", "critical"]
    
    @staticmethod
    def validate_required_fields(data: Dict[str, Any]) -> bool:
        """验证必需字段是否存在
        
        Args:
            data: 待验证的字典数据
            
        Returns:
            bool: 如果所有必需字段都存在且非空返回 True，否则返回 False
        """
        for field in AlertParser.REQUIRED_FIELDS:
            if field not in data:
                logger.error(f"告警数据缺少必需字段: {field}")
                return False
            if not data[field] or (isinstance(data[field], str) and not data[field].strip()):
                logger.error(f"告警数据字段 {field} 为空")
                return False
        return True
    
    @staticmethod
    def normalize_level(level: str) -> str:
        """规范化告警级别
        
        如果级别不在有效列表中，返回默认值 "info" 并记录警告
        
        Args:
            level: 原始告警级别
            
        Returns:
            str: 规范化后的告警级别
        """
        if level not in AlertParser.VALID_LEVELS:
            logger.warning(f"无效的告警级别 '{level}'，使用默认值 'info'")
            return "info"
        return level
    
    @staticmethod
    def parse(data: Dict[str, Any]) -> Optional[Alert]:
        """解析 JSON 数据为 Alert 对象
        
        Args:
            data: 包含告警信息的字典
            
        Returns:
            Optional[Alert]: 解析成功返回 Alert 对象，失败返回 None
        """
        # 验证必需字段
        if not AlertParser.validate_required_fields(data):
            return None
        
        # 规范化告警级别
        level = AlertParser.normalize_level(data["level"])
        
        # 创建 Alert 对象
        try:
            alert = Alert(
                alert_id=data["alert_id"],
                level=level,
                title=data["title"],
                description=data["description"],
                timestamp=data["timestamp"],
                url=data.get("url"),  # 可选字段
                # 扩展字段：残余风险信息
                residual_risk_id=data.get("residual_risk_id"),
                residual_risk_name=data.get("residual_risk_name"),
                project_name=data.get("project_name"),
                risk_level=data.get("risk_level")
            )
            return alert
        except Exception as e:
            logger.error(f"创建 Alert 对象失败: {e}")
            return None
