"""
合规性校验工具 - 法规检察官
对照《民法典》和地方租房法规，识别违法条款
"""

import re
from typing import List, Dict
from langchain_core.tools import tool

from ..models.schemas import ComplianceViolation
from .risk_keywords import HIGH_RISK_KEYWORDS, MEDIUM_RISK_KEYWORDS


# 常见违规条款检查规则
COMPLIANCE_RULES = {
    "押金上限": {
        "description": "押金不得超过规定上限",
        "check_fn": lambda clause: check_deposit_limit(clause),
        "legal_basis": "《民法典》第七百零八条及相关地方规定",
    },
    "违约金合理性": {
        "description": "违约金不得超过实际损失的 30%",
        "check_fn": lambda clause: check_penalty_ratio(clause),
        "legal_basis": "《民法典》第五百八十五条",
    },
    "维修责任划分": {
        "description": "房屋结构性维修应由出租方负责",
        "check_fn": lambda clause: check_maintenance_responsibility(clause),
        "legal_basis": "《民法典》第七百一十二条",
    },
    "提前解约权": {
        "description": "承租方应享有合理的提前解约权",
        "check_fn": lambda clause: check_early_termination(clause),
        "legal_basis": "《民法典》第七百二十四条",
    },
}


@tool
def check_legal_compliance(
    clause_summaries: List[Dict],
    city: str,
    contract_text: str
    
) -> List[Dict]:
    """
    校验条款是否符合当地法律法规
    
    Args:
        clause_summaries: 条款抽取结果列表
        city: 城市名称（用于加载地方性法规）
        contract_text: 完整合同文本（用于跨条款信息提取）
    
    Returns:
        违规项列表，包含问题描述、法规依据和风险等级
    
    Examples:
        >>> check_legal_compliance([{"clause_type": "押金", "key_fields": [...]}], "北京")
        [{
            "clause_type": "押金",
            "issue": "押金 10000 元超过 2 个月租金",
            "legal_basis": "《北京市房屋租赁管理若干规定》",
            "risk_level": "中"
        }]
    """
    violations = []
    
    for clause in clause_summaries:
        clause_type = clause.get("clause_type", "")
        
        # 检查押金条款
        if clause_type == "押金":
            deposit_violations = check_deposit_limit(clause, city, contract_text)
            violations.extend(deposit_violations)
        
        # 检查违约责任条款
        elif clause_type == "违约责任":
            penalty_violations = check_penalty_ratio(clause, city, contract_text)
            violations.extend(penalty_violations)
        
        # 检查维修条款
        elif clause_type == "维修":
            maintenance_violations = check_maintenance_responsibility(clause, city, contract_text)
            violations.extend(maintenance_violations)
        
        # 检查转租条款
        elif clause_type == "转租":
            sublet_violations = check_early_termination(clause, city, contract_text )
            violations.extend(sublet_violations)
    
    return [v.model_dump() if hasattr(v, 'model_dump') else v for v in violations] if violations else []


def check_deposit_limit(clause: Dict, city: str, contract_text: str = "") -> List[ComplianceViolation]:
    """检查押金条款的合规性"""
    violations = []
    
    # 检查押金金额是否合理
    if clause.get("clause_type") == "押金":
        # 尝试从合同文本中提取租金信息
        text = clause.get("original_text", "")

        # 先在押金段落中查找租金信息
        rent_match = re.search(r'(?:月租金|租金|月租)[\s:：]*[^\d]*(\d{2,5})\s*元', contract_text)

        # 如果押金段落中没有找到租金信息，则在合同文本中查找
        if not rent_match and contract_text:
            # 优化正则：支持"人民币"等前缀，以及多种租金表述格式
            rent_patterns = [
                r'(?:月租金|租金|月租)[\s:：]*[^\d]*?(\d{2,5})\s*元',  # 允许非数字字符（如"人民币"）
                r'租金.*?(\d{2,5})\s*元',  # 宽松匹配：租金...数字元
            ]
            
            for pattern in rent_patterns:
                rent_match = re.search(pattern, contract_text)
                if rent_match:
                    break
        
        # 优化押金提取：支持多种格式
        deposit_patterns = [
            r'押金[\s:：]*(\d{2,5})\s*元',
            r'支付押金(\d{2,5})\s*元',
            r'保证金[\s:：]*(\d{2,5})\s*元',
        ]
        
        deposit_match = None
        for pattern in deposit_patterns:
            deposit_match = re.search(pattern, contract_text)
            if deposit_match:
                break
        
        
        print(f"🔍 调试信息:")
        print(f"   租金匹配: {rent_match.group(1) if rent_match else '未找到'}")
        print(f"   押金匹配: {deposit_match.group(1) if deposit_match else '未找到'}")
        
        
        if deposit_match:
            deposit_amount = int(deposit_match.group(1))
            
            # 如果找到了租金，基于租金比例判断
            if rent_match:
                rent_amount = int(rent_match.group(1))
                if rent_amount > 0:
                    deposit_months = deposit_amount / rent_amount

                    print(f"🔍 押金检查: 押金{deposit_amount}元, 租金{rent_amount}元, 比例{deposit_months:.1f}个月")
                    
                    if deposit_months > 2:
                        violations.append(ComplianceViolation(
                            clause_type="押金",
                            issue=f"押金{deposit_amount}元过高，相当于{deposit_months:.1f}个月租金，超过常规标准（通常为1-2个月租金）",
                            legal_basis="《民法典》第七百零八条及相关地方规定",
                            risk_level="高",
                            suggestion="建议将押金调整为不超过2个月租金"
                        ))
                    elif deposit_months > 1.5:
                        violations.append(ComplianceViolation(
                            clause_type="押金",
                            issue=f"押金{deposit_amount}元偏高，相当于{deposit_months:.1f}个月租金",
                            legal_basis="《民法典》第七百零八条及相关地方规定",
                            risk_level="中",
                            suggestion="建议将押金调整为不超过1.5个月租金"
                        ))
            else:
                # 没有找到租金时使用绝对值判断，但使用更合理的阈值
                # 根据不同城市等级设置不同的阈值
                if deposit_amount > 5000:
                    violations.append(ComplianceViolation(
                        clause_type="押金",
                        issue=f"押金{deposit_amount}元过高，远超常规标准",
                        legal_basis="《民法典》第七百零八条及相关地方规定",
                        risk_level="高",
                        suggestion="建议降低押金金额至合理范围"
                    ))
                elif deposit_amount > 3000:
                    violations.append(ComplianceViolation(
                        clause_type="押金",
                        issue=f"押金{deposit_amount}元偏高",
                        legal_basis="《民法典》第七百零八条及相关地方规定",
                        risk_level="中",
                        suggestion="建议适当降低押金金额"
                    ))
    
    # 检查退还条件是否合理
    original_text = clause.get("original_text", "")

    # 高风险：绝对化不退押金表述
    if any(pattern in original_text for pattern in HIGH_RISK_KEYWORDS["押金"]):
        violations.append(ComplianceViolation(
            clause_type="押金",
            issue="合同包含'不退还押金'或'没收押金'等绝对化表述",
            legal_basis="《民法典》第四百九十七条：格式条款不合理地免除或者减轻其责任、加重对方责任、限制对方主要权利的无效",
            risk_level="高",
            suggestion="要求修改为'根据实际损失扣除相应费用后退还剩余押金'"
        ))
    
    # 中风险：模糊的扣除条件
    if any(pattern in original_text for pattern in MEDIUM_RISK_KEYWORDS["押金"]):
        violations.append(ComplianceViolation(
            clause_type="押金",
            issue="押金扣除条件模糊，甲方拥有过大裁量权",
            legal_basis="《民法典》第六条：民事主体从事民事活动，应当遵循公平原则",
            risk_level="中",
            suggestion="要求明确押金扣除的具体情形和标准，如'仅在实际造成损坏时按维修费用扣除'"
        ))
    
    return violations


def check_penalty_ratio(clause: Dict, city: str, contract_text: str = "") -> List[ComplianceViolation]:
    """检查违约责任条款的合规性"""
    violations = []
    original_text = clause.get("original_text", "")
    
    # 高风险：违约金比例过高
    if any(pattern in original_text for pattern in HIGH_RISK_KEYWORDS["违约责任"]):
        violations.append(ComplianceViolation(
            clause_type="违约责任",
            issue="违约金比例过高，可能被认定为无效",
            legal_basis="《民法典》第五百八十五条：约定的违约金过分高于造成的损失的，人民法院或者仲裁机构可以根据当事人的请求予以适当减少。司法实践中超过实际损失 30% 的部分通常不支持。",
            risk_level="高",
            suggestion="建议修改为'违约金不超过一个月租金'或'按实际损失赔偿'"
        ))
    
    # 高风险：单方面违约责任
    if ("乙方违约" in original_text or "承租方违约" in original_text) and \
       ("甲方违约" not in original_text and "出租方违约" not in original_text):
        violations.append(ComplianceViolation(
            clause_type="违约责任",
            issue="违约责任条款仅约束承租方，未约定出租方违约责任",
            legal_basis="《民法典》第四条：民事主体在民事活动中的法律地位一律平等",
            risk_level="高",
            suggestion="要求补充甲方违约责任条款，确保双方权利义务对等"
        ))
    
    # 中风险：违约金表述模糊
    if any(pattern in original_text for pattern in MEDIUM_RISK_KEYWORDS["违约责任"]) and \
       not any(pattern in original_text for pattern in ["具体金额", "计算方式", "按比例"]):
        violations.append(ComplianceViolation(
            clause_type="违约责任",
            issue="违约责任表述模糊，缺乏明确的计算标准",
            legal_basis="《民法典》第五百八十五条：当事人可以约定一方违约时应当根据违约情况向对方支付一定数额的违约金",
            risk_level="中",
            suggestion="要求明确违约金的具体金额或计算方式，避免后续纠纷"
        ))
    
    return violations


def check_maintenance_responsibility(clause: Dict, city: str, contract_text: str = "") -> List[ComplianceViolation]:
    """检查维修条款的合规性"""
    violations = []
    original_text = clause.get("original_text", "")
    
    # 高风险：将所有维修责任推给承租方
    if any(pattern in original_text for pattern in HIGH_RISK_KEYWORDS["维修"]):
        violations.append(ComplianceViolation(
            clause_type="维修",
            issue="合同试图将全部维修责任转嫁给承租方,维修责任划分不明确",
            legal_basis="《民法典》第七百一十二条：出租人应当履行租赁物的维修义务，但是当事人另有约定的除外。但房屋结构性问题、自然损耗应由出租方负责。",
            risk_level="高",
            suggestion="明确区分：房屋主体结构、固定设施自然老化由甲方负责；人为损坏、日常消耗品更换由乙方负责"
        ))
    
    return violations


def check_early_termination(clause: Dict, city: str, contract_text: str = "") -> List[ComplianceViolation]:
    """检查转租/提前解约条款的合规性"""
    violations = []
    original_text = clause.get("original_text", "")
    
    # 高风险：完全禁止提前解约且无违约金机制
    if any(pattern in original_text for pattern in HIGH_RISK_KEYWORDS["提前解约"]):
        violations.append(ComplianceViolation(
            clause_type="提前解约",
            issue="合同禁止提前解约且未提供合理的退出机制",
            legal_basis="《民法典》第七百二十四条：有下列情形之一，非因承租人原因致使租赁物无法使用的，承租人可以解除合同",
            risk_level="高",
            suggestion="要求增加提前解约条款：'乙方提前30天通知并支付1个月违约金后可解约'"
        ))
    
    # 高风险：完全禁止转租且无任何例外
    if any(pattern in original_text for pattern in HIGH_RISK_KEYWORDS["转租"]):
        violations.append(ComplianceViolation(
            clause_type="转租",
            issue="合同完全禁止转租，未给予合理解释空间",
            legal_basis="《民法典》第七百一十六条：承租人经出租人同意，可以将租赁物转租给第三人",
            risk_level="高",
            suggestion="建议修改为'乙方转租需提前征得甲方书面同意，甲方无正当理由不得拒绝'"
        ))
    
    # 中风险：转租条件过于苛刻
    if any(pattern in original_text for pattern in MEDIUM_RISK_KEYWORDS["转租"]):
        violations.append(ComplianceViolation(
            clause_type="转租",
            issue="转租条款赋予甲方过大的自由裁量权",
            legal_basis="《民法典》第七条：民事主体从事民事活动，应当遵循诚信原则",
            risk_level="中",
            suggestion="建议增加'甲方无正当理由不得拒绝'的限制条款"
        ))

    return violations
