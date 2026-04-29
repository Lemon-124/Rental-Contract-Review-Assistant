"""
租房合同审核系统的核心数据模型
定义结构化输出格式，确保机器可读性
"""

from typing import List, Optional
from pydantic import BaseModel, Field


class ClauseField(BaseModel):
    """条款关键字段"""
    field_name: str = Field(description="字段名称，如'金额'、'时限'等")
    value: str = Field(description="字段值")
    unit: Optional[str] = Field(default=None, description="单位，如'元'、'天'等")


class ExtractedClause(BaseModel):
    """抽取的单条条款"""
    clause_type: str = Field(description="条款类型，如'押金'、'租金'、'维修'等")
    original_text: str = Field(description="合同原文")
    plain_interpretation: str = Field(description="人话解读")
    key_fields: List[ClauseField] = Field(description="关键字段列表")
    risk_level: str = Field(default="低", description="风险等级：低/中/高")
    risk_description: Optional[str] = Field(default=None, description="风险描述")


class ComplianceViolation(BaseModel):
    """合规性违规项"""
    clause_type: str = Field(description="涉及的条款类型")
    issue: str = Field(description="问题描述")
    legal_basis: str = Field(description="法规依据")
    risk_level: str = Field(description="风险等级：低/中/高")
    suggestion: Optional[str] = Field(default=None, description="修改建议")


class RiskItem(BaseModel):
    """风险项"""
    title: str = Field(description="风险标题")
    risk_type: str = Field(description="风险类型：legal/image/contract/custom")
    risk_level: str = Field(description="风险等级：低/中/高")
    description: str = Field(description="风险描述")
    suggestion: str = Field(description="应对建议")
    source: str = Field(default="system", description="风险来源")


class RiskReport(BaseModel):
    """最终风险报告"""
    overall_risk_level: str = Field(description="整体风险等级")
    risk_score: float = Field(description="风险评分 (0-100)")
    summary: List[RiskItem] = Field(description="核心风险摘要")
    detailed_analysis: List[RiskItem] = Field(description="详细分析")
    modification_suggestions: List[str] = Field(description="修改建议列表")
    negotiation_tips: List[str] = Field(default=[], description="谈判技巧")


class UserPreference(BaseModel):
    """用户偏好设置"""
    user_id: str = Field(description="用户 ID")
    risk_tolerance: str = Field(default="平衡", description="风险容忍度：保守/平衡/激进")
    stay_duration: str = Field(default="长期", description="租期：短期/长期")
    has_pet: bool = Field(default=False, description="是否养宠物")
    budget_range: Optional[str] = Field(default=None, description="预算范围")
    preferred_areas: List[str] = Field(default=[], description="偏好区域")
    city: str = Field(default="北京", description="所在城市")


class RemainingSteps(BaseModel):
    """防止无限循环的计数器"""
    max_steps: int = Field(default=25, description="最大步骤数")
    current_step: int = Field(default=0, description="当前步骤")
    
    def decrement(self) -> int:
        self.current_step += 1
        return self.max_steps - self.current_step
    
    def is_exceeded(self) -> bool:
        return self.current_step >= self.max_steps
