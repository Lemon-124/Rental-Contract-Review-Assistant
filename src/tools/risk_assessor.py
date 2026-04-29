"""
个性化风险评估工具 - 专属顾问
结合用户画像和风险偏好，生成个性化的风险评级和建议
"""

from typing import List, Dict, Any
from langchain_core.tools import tool

from ..models.schemas import RiskItem
from .risk_keywords import HIGH_RISK_KEYWORDS


@tool
def personalize_risk_assessment(
    compliance_result: List[Dict],
    clause_extractions: Dict[str, List[Dict]],
    user_preference: Dict[str, Any],
) -> Dict[str, Any]:
    """
    根据用户偏好调整风险评级
    
    Args:
        compliance_result: 合规性检查结果
        clause_extractions: 条款抽取结果
        user_preference: 用户偏好设置
                        {"risk_tolerance": "保守/平衡/激进",
                         "stay_duration": "短期/长期",
                         "has_pet": bool,
                         "budget_range": str,
                         "city": str}
    
    Returns:
        个性化风险报告
    
    Examples:
        >>> personalize_risk_assessment(compliance_result, clause_extractions, user_pref)
        {
            "overall_risk_level": "高",
            "risk_score": 72.5,
            "summary": [...],
            "detailed_analysis": [...],
            "modification_suggestions": [...]
        }
    """
    risk_items = []
    
    # 1. 处理合规性违规项
    for violation in compliance_result:
        risk_level = _adjust_risk_level(
            violation.get("risk_level", "中"),
            user_preference.get("risk_tolerance", "平衡")
        )
        
        risk_items.append(RiskItem(
            title=f"[法律] {violation.get('clause_type', '条款')}违规",
            risk_type="legal",
            risk_level=risk_level,
            description=violation.get("issue", ""),
            suggestion=violation.get("suggestion", ""),
            source="compliance_check"
        ))
    
    # 2. 直接分析条款抽取结果中的高风险项
    clause_based_risks = _analyze_clause_risks(clause_extractions, user_preference)
    risk_items.extend(clause_based_risks)

    
    # 3. 检查特殊需求（宠物、预算等）
    special_risks = _check_special_requirements(
        clause_extractions,
        user_preference
    )
    risk_items.extend(special_risks)
    
    # 4. 去重：合并相同类型的风险项
    risk_items = _deduplicate_risk_items(risk_items)
    
    # 5. 计算整体风险评分
    risk_score = _calculate_risk_score(risk_items)
    overall_risk_level = _score_to_risk_level(risk_score)
    
    # 6. 生成修改建议
    modification_suggestions = []
    
    for item in risk_items:
        if item.risk_level == "高" and item.suggestion:
            if item.suggestion not in modification_suggestions:
                modification_suggestions.append(item.suggestion)
    
    # 如果没有高风险项的建议，则提供一些通用建议
    if not modification_suggestions:
        modification_suggestions.append("合同整体风险较低，但仍建议仔细审阅各项条款")
    
    # 7. 生成谈判技巧
    negotiation_tips = _generate_negotiation_tips(
        risk_items,
        user_preference
    )
    
    # 8. 按风险等级排序
    summary_risks = sorted(
        [r for r in risk_items if r.risk_level == "高"],
        key=lambda x: x.title
    )[:5]  # 最多显示 5 个高风险项
    
    return {
        "overall_risk_level": overall_risk_level,
        "risk_score": round(risk_score, 1),
        "summary": [r.model_dump() for r in summary_risks],
        "detailed_analysis": [r.model_dump() for r in risk_items],
        "modification_suggestions": modification_suggestions,
        "negotiation_tips": negotiation_tips,
    }




def _analyze_clause_risks(
    clause_extractions: Dict[str, List[Dict]],
    user_preference: Dict[str, Any]
) -> List[RiskItem]:
    """
    直接分析条款抽取结果，识别高风险条款
    这是对合规检查的补充，捕捉那些可能不违法但风险很高的条款
    """
    risks = []
    
    for clause_type, clauses in clause_extractions.items():
        # 防御性编程：确保 clause_type 是字符串
        if not isinstance(clause_type, str):
            print(f"⚠️ 警告: clause_type 不是字符串类型: {type(clause_type)}, 值: {clause_type}")
            continue
        
        # 使用统一的高风险关键词库
        keywords = HIGH_RISK_KEYWORDS.get(clause_type, [])
        
        for clause in clauses:
            # 支持对象和字典两种格式
            if hasattr(clause, 'original_text'):
                # ExtractedClause 对象
                original_text = clause.original_text
                risk_level_from_llm = clause.risk_level
                risk_desc_from_llm = getattr(clause, 'risk_description', '')
                interpretation = getattr(clause, 'plain_interpretation', '')
            elif isinstance(clause, dict):
                # 字典格式
                original_text = clause.get("original_text", "")
                risk_level_from_llm = clause.get("risk_level", "低")
                risk_desc_from_llm = clause.get("risk_description", "")
                interpretation = clause.get("plain_interpretation", "")
            else:
                continue
            
             # 特殊处理：宠物条款的风险评估需要结合用户偏好
            if clause_type == "宠物":
                # 宠物条款不在这里评估风险，而是由 _check_special_requirements 处理
                # 因为"禁止养宠物"对不养宠的用户来说不是风险
                continue

            # 如果 LLM/规则 已经标记为高风险，直接采用
            if risk_level_from_llm == "高":
                # 优先使用LLM生成的风险描述，如果没有则使用通用建议
                description = risk_desc_from_llm if risk_desc_from_llm else original_text[:150]
                
                risks.append(RiskItem(
                    title=f"[条款] {clause_type}存在高风险",
                    risk_type="contract",
                    risk_level="高",
                    description=description if len(description) <= 150 else description[:150],
                    suggestion=_generate_suggestion_for_clause(clause_type, original_text),
                    source="clause_extraction"
                ))
            # 否则检查是否包含高风险关键词
            elif any(kw in original_text for kw in keywords):
                risks.append(RiskItem(
                    title=f"[条款] {clause_type}存在潜在风险",
                    risk_type="contract",
                    risk_level="高",
                    description=original_text[:150] if len(original_text) > 150 else original_text,
                    suggestion=_generate_suggestion_for_clause(clause_type, original_text),
                    source="keyword_match"
                ))
    
    print(f"🔍 条款风险分析: 发现 {len(risks)} 个高风险条款")
    
    return risks


def _generate_dedup_key(item: RiskItem) -> str:
    """生成去重键，识别相似的风险项"""
    title = item.title
    
    # 提取核心主题（去掉前缀如 [条款]、[法律] 等）
    import re
    core_subject = re.sub(r'^\[[^\]]+\]\s*', '', title)
    
    # 进一步简化，只保留关键词
    if "维修" in core_subject:
        return "维修责任"
    elif "转租" in core_subject:
        return "转租限制"
    elif "押金" in core_subject:
        return "押金问题"
    elif "违约" in core_subject:
        return "违约责任"
    elif "解约" in core_subject:
        return "提前解约"
    elif "租金" in core_subject:
        return "租金调整"
    else:
        # 默认使用前20个字符作为去重键
        return core_subject[:20]


def _risk_level_priority(level: str) -> int:
    """风险等级优先级：高>中>低"""
    return {"高": 3, "中": 2, "低": 1}.get(level, 0)



def _adjust_risk_level(base_level: str, risk_tolerance: str) -> str:
    """
    根据用户风险容忍度调整风险等级
    
    - 保守型：中风险升级为高风险
    - 激进型：低风险可能忽略
    """
    if risk_tolerance == "保守":
        if base_level == "中":
            return "高"
        elif base_level == "低":
            return "中"
    elif risk_tolerance == "激进":
        if base_level == "低":
            return "低"  # 保持不变，忽略低风险
    
    return base_level


def _deduplicate_risk_items(risk_items: List[RiskItem]) -> List[RiskItem]:
    """
    去重风险项：合并相同类型的风险项，保留最高风险等级
    """
    if not risk_items:
        return []
    
    # 使用字典按主题分组
    grouped = {}
    for item in risk_items:
        key = _generate_dedup_key(item)
        if key not in grouped:
            grouped[key] = []
        grouped[key].append(item)
    
    # 每组保留风险等级最高的项
    deduplicated = []
    for key, items in grouped.items():
        # 按风险等级排序，取最高风险的项
        best_item = max(items, key=lambda x: _risk_level_priority(x.risk_level))
        deduplicated.append(best_item)
    
    return deduplicated


def _check_special_requirements(
    clause_extractions: Dict[str, List[Dict]],
    user_preference: Dict[str, Any]
) -> List[RiskItem]:
    """检查特殊需求相关的风险"""
    risks = []
    
    # 养宠用户：检查宠物条款
    if user_preference.get("has_pet"):
        pet_clauses = clause_extractions.get("宠物", [])
        if not pet_clauses:
            risks.append(RiskItem(
                title="[宠物] 您有养宠需求，但合同中未明确宠物条款",
                risk_type="custom",
                risk_level="中",
                description="合同未提及宠物，入住后可能被禁止养宠或被要求额外押金",
                suggestion="建议增加补充条款：'乙方可饲养宠物，但需遵守小区管理规定，造成损坏照价赔偿'",
                source="user_preference"
            ))

        else:
            # 检查宠物条款是否有限制性内容
            for clause in pet_clauses:
                original_text = clause.get("original_text", "")
                if any(keyword in original_text for keyword in ["不得养宠物", "禁止养宠物", "不允许养宠物", "严禁养宠物"]):
                    risks.append(RiskItem(
                        title="[宠物] 合同明确禁止养宠物，与您的需求冲突",
                        risk_type="custom",
                        risk_level="高",
                        description=original_text[:150] if len(original_text) > 150 else original_text,
                        suggestion="与房东协商是否可以养宠物，或寻找允许养宠的房屋",
                        source="user_preference"
                    ))
    
    
    # 短期租住用户：检查提前解约条款
    if user_preference.get("stay_duration") == "短期":
        termination_clauses = clause_extractions.get("提前解约", [])
        if termination_clauses:
            for clause in termination_clauses:
                if "不得提前解约" in clause.get("original_text", ""):
                    risks.append(RiskItem(
                        title="[租期] 合同禁止提前解约，不适合短期租住",
                        risk_type="contract",
                        risk_level="高",
                        description="合同规定不得提前解约，但您的租期较短，可能存在变数",
                        suggestion="要求增加提前解约条款：'乙方提前 30 天通知并支付 1 个月违约金后可解约'",
                        source="user_preference"
                    ))
    
    # 预算敏感用户：检查租金调整条款
    if user_preference.get("budget_range"):
        rent_clauses = clause_extractions.get("租金", [])
        for clause in rent_clauses:
            original_text = clause.get("original_text", "")
            if "租金递增" in original_text or "租金上调" in original_text:
                risks.append(RiskItem(
                    title="[预算] 合同包含租金调整条款，可能超出您的预算",
                    risk_type="contract",
                    risk_level="中",
                    description=original_text[:100],
                    suggestion="要求删除租金自动调整条款，或约定最大涨幅上限（如不超过 5%）",
                    source="user_preference"
                ))
    
    return risks


def _calculate_risk_score(risk_items: List[RiskItem]) -> float:
    """
    计算整体风险评分 (0-100)
    
    算法：
    - 每个高风险项 +20 分
    - 每个中风险项 +10 分
    - 每个低风险项 +5 分
    - 满分 100 分
    """
    score = 0
    for item in risk_items:
        if item.risk_level == "高":
            score += 20
        elif item.risk_level == "中":
            score += 10
        else:
            score += 5
    
    return min(score, 100)  # 最高 100 分


def _score_to_risk_level(score: float) -> str:
    """将分数转换为风险等级"""
    if score >= 60:
        return "高"
    elif score >= 30:
        return "中"
    else:
        return "低"


def _generate_suggestion_for_clause(clause_type: str, original_text: str) -> str:
    """
    根据条款类型和原始文本生成针对性的修改建议
    
    Args:
        clause_type: 条款类型（如"押金"、"违约责任"等）
        original_text: 原始条款文本
    
    Returns:
        针对性的修改建议
    """

    suggestions = {
        "押金": [
            "建议修改为：'租赁期满，乙方结清所有费用且房屋无损坏后，甲方应在7个工作日内全额退还押金'",
            "要求明确押金退还条件和时限，避免模糊表述",
            "增加条款：'甲方不得无故扣留或延迟退还押金'"
        ],
        "违约责任": [
            "建议修改为：'任何一方违约，应向守约方支付相当于一个月租金的违约金'",
            "要求双方违约责任对等，避免出现仅约束乙方的条款",
            "引用《民法典》第五百八十五条，约定合理的违约金数额"
        ],
        "维修": [
            "建议修改为：'房屋主体结构及固定设施的自然损耗由甲方负责维修，乙方人为损坏由乙方负责'",
            "明确区分自然损耗和人为损坏的责任归属",
            "增加紧急维修条款：'影响居住安全的故障，甲方应在24小时内响应'"
        ],
        "提前解约": [
            "建议增加：'乙方提前30天书面通知甲方，并支付一个月租金作为违约金后，可提前解除合同'",
            "要求设置合理的提前解约机制，避免完全禁止",
            "约定特殊情况下的免责解约条款（如工作调动、健康问题等）"
        ],
        "转租": [
            "建议修改为：'经甲方书面同意，乙方可将房屋转租给第三方，甲方无正当理由不得拒绝'",
            "要求明确转租条件和审批流程",
            "增加条款：'甲方应在收到转租申请后7个工作日内给予答复'"
        ],
        "租金": [
            "建议删除租金自动调整条款，或约定明确的涨幅上限（如每年不超过5%）",
            "要求租金调整需双方协商一致，并提前30天书面通知",
            "明确租金包含的费用项目（物业费、取暖费等）"
        ],
        "宠物": [
            "建议增加：'乙方可饲养小型宠物，但需遵守小区管理规定，造成损坏照价赔偿'",
            "如房东不同意养宠，建议在合同中明确约定",
            "可以提出增加宠物押金作为妥协方案"
        ]
    }
    
    # 根据条款类型返回对应的建议
    if clause_type in suggestions:
        # 可以根据原始文本中的具体关键词进一步细化建议
        return suggestions[clause_type][0]  # 返回第一个建议作为默认建议
    
    # 对于未定义的条款类型，返回通用建议
    return f"建议仔细审查'{clause_type}'条款，确保权利义务对等，必要时咨询专业人士"


def _generate_negotiation_tips(
    risk_items: List[RiskItem],
    user_preference: Dict[str, Any]
) -> List[str]:
    """生成谈判技巧"""
    tips = []
    
    high_risk_count = sum(1 for item in risk_items if item.risk_level == "高")
    
    if high_risk_count >= 3:
        tips.append("[TIP] 该合同存在多个高风险条款，建议慎重考虑是否继续签约，或寻求专业律师帮助")
    
    if any("押金" in item.title for item in risk_items):
        tips.append("[TIP] 押金谈判技巧：可以提出用'押一付一'代替'押二付一'，或者提供信用证明降低押金")
    
    if any("维修" in item.title for item in risk_items):
        tips.append("[TIP] 维修责任谈判：明确提出'自然损耗由房东负责，人为损坏由租客负责'的原则")
    
    if any("违约" in item.title for item in risk_items):
        tips.append("[TIP] 违约金谈判：引用《民法典》第五百八十五条，说明过高的违约金不受法律保护")
    
    if not tips:
        tips.append("[TIP] 合同相对规范，可以在签字前要求房东配合完成房屋交割清单和照片留存")
    
    return tips


def create_user_preference(
    user_id: str,
    risk_tolerance: str = "平衡",
    stay_duration: str = "长期",
    has_pet: bool = False,
    budget_range: str = None,
    city: str = "北京"
) -> Dict[str, Any]:
    """创建用户偏好配置"""
    return {
        "user_id": user_id,
        "risk_tolerance": risk_tolerance,
        "stay_duration": stay_duration,
        "has_pet": has_pet,
        "budget_range": budget_range,
        "city": city,
    }
