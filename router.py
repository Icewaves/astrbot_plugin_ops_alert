"""
告警路由器

根据路由规则将告警匹配到目标会话
"""
from typing import List, Optional
from .models import Alert, RoutingRule
from astrbot.api import logger


class AlertRouter:
    """告警路由器
    
    根据配置的路由规则将告警路由到不同的目标会话
    """
    
    # 有效的条件类型
    VALID_CONDITION_TYPES = [
        "level",
        "title_contains",
        "description_contains",
        "alert_id_contains"
    ]
    
    # 中文条件类型到英文的映射
    CONDITION_TYPE_CN_TO_EN = {
        "告警级别": "level",
        "标题包含": "title_contains",
        "描述包含": "description_contains",
        "告警ID包含": "alert_id_contains"
    }
    
    # 中文告警级别到英文的映射
    LEVEL_CN_TO_EN = {
        "信息": "info",
        "警告": "warning",
        "严重": "critical"
    }
    
    def __init__(self, routing_rules: List[RoutingRule], default_target: Optional[str]):
        """初始化路由器
        
        Args:
            routing_rules: 路由规则列表
            default_target: 默认目标会话的 unified_msg_origin，当没有匹配规则时使用
        """
        self.routing_rules = routing_rules
        self.default_target = default_target
        logger.info(
            f"告警路由器初始化，规则数量: {len(routing_rules)}, "
            f"默认目标: {default_target if default_target else '未配置'}"
        )
    
    def route(self, alert: Alert) -> Optional[List[str]]:
        """根据路由规则匹配目标会话
        
        按顺序遍历路由规则，返回第一条匹配规则的目标会话列表。
        如果没有匹配的规则，返回默认目标列表。
        
        Args:
            alert: 待路由的告警对象
            
        Returns:
            Optional[List[str]]: 目标会话的 unified_msg_origin 列表，如果无匹配且无默认目标则返回 None
        """
        # 遍历路由规则，使用第一条匹配的规则
        for i, rule in enumerate(self.routing_rules):
            # 验证规则有效性
            if not rule.target_session or not rule.target_session.strip():
                logger.warning(
                    f"跳过无效规则 #{i+1}: target_session 为空"
                )
                continue
            
            # 规范化条件类型（支持中文）
            normalized_condition_type = self.CONDITION_TYPE_CN_TO_EN.get(
                rule.condition_type, rule.condition_type
            )
            
            if normalized_condition_type not in self.VALID_CONDITION_TYPES:
                logger.warning(
                    f"跳过无效规则 #{i+1}: condition_type '{rule.condition_type}' 无效"
                )
                continue
            
            # 判断是否匹配
            if self._match_rule(alert, rule, normalized_condition_type):
                # 解析目标会话（支持多个会话，用逗号分隔）
                target_sessions = [s.strip() for s in rule.target_session.split(',') if s.strip()]
                logger.debug(
                    f"告警匹配规则 #{i+1}: alert_id={alert.alert_id}, "
                    f"condition_type={rule.condition_type}, "
                    f"condition_value={rule.condition_value}, "
                    f"target_sessions={target_sessions}"
                )
                return target_sessions
        
        # 没有匹配的规则，使用默认目标
        if self.default_target:
            # 解析默认目标（支持多个会话，用逗号分隔）
            default_targets = [s.strip() for s in self.default_target.split(',') if s.strip()]
            logger.debug(
                f"告警未匹配任何规则，使用默认目标: alert_id={alert.alert_id}, "
                f"target_sessions={default_targets}"
            )
            return default_targets
        
        # 没有匹配规则且无默认目标
        logger.warning(
            f"告警未匹配任何规则且无默认目标: alert_id={alert.alert_id}"
        )
        return None
    
    def _match_rule(self, alert: Alert, rule: RoutingRule, normalized_condition_type: str) -> bool:
        """判断告警是否匹配规则
        
        根据条件类型执行不同的匹配逻辑：
        - level: 精确匹配告警级别（支持多个值，用逗号分隔）
        - title_contains: 标题包含指定字符串（不区分大小写，支持多个值）
        - description_contains: 描述包含指定字符串（不区分大小写，支持多个值）
        - alert_id_contains: 告警 ID 包含指定字符串（不区分大小写，支持多个值）
        
        Args:
            alert: 待匹配的告警对象
            rule: 路由规则
            normalized_condition_type: 规范化后的条件类型（英文）
            
        Returns:
            bool: 如果匹配返回 True，否则返回 False
        """
        # 解析条件值（支持多个值，用逗号分隔）
        condition_values = [v.strip() for v in rule.condition_value.split(',') if v.strip()]
        
        if normalized_condition_type == "level":
            # 精确匹配告警级别（支持中文值）
            for condition_value in condition_values:
                # 转换中文级别为英文
                normalized_value = self.LEVEL_CN_TO_EN.get(condition_value, condition_value)
                if alert.level == normalized_value:
                    return True
            return False
        
        elif normalized_condition_type == "title_contains":
            # 标题包含匹配（不区分大小写）
            alert_title_lower = alert.title.lower()
            for condition_value in condition_values:
                if condition_value.lower() in alert_title_lower:
                    return True
            return False
        
        elif normalized_condition_type == "description_contains":
            # 描述包含匹配（不区分大小写）
            alert_desc_lower = alert.description.lower()
            for condition_value in condition_values:
                if condition_value.lower() in alert_desc_lower:
                    return True
            return False
        
        elif normalized_condition_type == "alert_id_contains":
            # 告警 ID 包含匹配（不区分大小写）
            alert_id_lower = alert.alert_id.lower()
            for condition_value in condition_values:
                if condition_value.lower() in alert_id_lower:
                    return True
            return False
        
        # 不应该到达这里，因为在 route() 中已经验证了 condition_type
        return False
