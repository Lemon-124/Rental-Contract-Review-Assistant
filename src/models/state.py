"""
租房合同审核系统的共享状态定义
使用 LangGraph 的 StateGraph 进行状态管理
"""

from typing import TypedDict, Annotated, List, Optional, Dict, Any

from .schemas import (
    ExtractedClause,
    ComplianceViolation,
    RiskReport,
    UserPreference,
    RemainingSteps,
)


class RentalContractState(TypedDict):
    """租房合同审核系统的共享状态"""
    
    # 基础信息
    user_id: str  # 用于加载用户偏好（预算、区域、租期等）
    contract_text: str  # 原始合同文本
    
    # 各 Agent 输出
    clause_extractions: Dict[str, List[ExtractedClause]]  # 条款抽取结果 {clause_type: [clauses]}
    risk_assessment: Dict[str, Any]  # 风险评估报告
    compliance_check: List[ComplianceViolation]  # 合规性校验结果
    
    # 最终输出
    risk_report: Optional[RiskReport]  # 最终风险体检报告
    
    # 配置信息
    user_preference: Optional[UserPreference]  # 用户偏好
    city: str  # 城市名称，用于加载地方性法规

def create_initial_state(
    user_id: str = "default",
    contract_text: str = "",
    city: str = "北京",
) -> RentalContractState:
    """
    创建初始状态
    
    Args:
        user_id: 用户 ID
        contract_text: 合同文本
        city: 城市名称
    
    Returns:
        初始化的状态对象
    """
    return RentalContractState(
        user_id=user_id,
        contract_text=contract_text,
        clause_extractions={},
        risk_assessment={},
        compliance_check=[],
        risk_report=None,
        user_preference=None,
        city=city,
    )
