"""
LangGraph 工作流编排
实现多 Agent 协作的租房合同审核流程
"""

from typing import Dict, Any
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from ..models.state import RentalContractState, create_initial_state
from ..models.schemas import RiskReport
from ..tools.clause_extractor import extract_rental_clauses, parse_clause_to_object
from ..tools.compliance_checker import check_legal_compliance
from ..tools.risk_assessor import personalize_risk_assessment


# ========== 节点函数 ==========

def clause_extraction_node(state: RentalContractState) -> Dict[str, Any]:
    """
    条款抽取节点
    从合同中提取各类关键条款
    """
    contract_text = state["contract_text"]
    
    # 定义要抽取的条款类型
    clause_types = ["押金", "租金", "维修", "转租", "提前解约", "违约责任", "水电费", "物业费", "入住人数", "宠物", "其他"]
    
    extractions = {}
    for clause_type in clause_types:
        result = extract_rental_clauses.invoke({
            "contract_text": contract_text,
            "clause_type": clause_type
        })
        
        if result:  # 只保存有结果的条款
            extractions[clause_type] = [parse_clause_to_object(r) for r in result]
    
    return {"clause_extractions": extractions}


def compliance_check_node(state: RentalContractState) -> Dict[str, Any]:
    """
    合规性校验节点
    检查条款是否符合法律法规
    """
    clause_extractions = state.get("clause_extractions", {})
    city = state.get("city", "北京")
    contract_text = state.get("contract_text", "")
    
    # 将所有条款汇总为字典格式
    all_clauses = []
    for clauses in clause_extractions.values():
        for clause in clauses:
            # 如果是对象，转换为字典；如果已经是字典，直接使用
            if hasattr(clause, 'model_dump'):
                all_clauses.append(clause.model_dump())
            elif isinstance(clause, dict):
                all_clauses.append(clause)
    
    print(f"🔍 合规检查: 共 {len(all_clauses)} 条条款需要检查")
    
    if not all_clauses:
        return {"compliance_check": []}
    
    result = check_legal_compliance.invoke({
        "clause_summaries": all_clauses,
        "contract_text": contract_text,
        "city": city
    })
    
    print(f"✅ 合规检查完成: 发现 {len(result)} 条违规")
    
    return {"compliance_check": result}


def risk_assessment_node(state: RentalContractState) -> Dict[str, Any]:
    """
    风险评估节点
    生成个性化风险报告
    """
    compliance_result = state.get("compliance_check", [])
    clause_extractions = {
        k: [c.model_dump() for c in v]
        for k, v in state.get("clause_extractions", {}).items()
    }
    
    # 使用用户偏好（如果有）
    user_preference = state.get("user_preference")
    if not user_preference:
        # 创建默认偏好
        from ..tools.risk_assessor import create_user_preference
        user_preference = create_user_preference(
            user_id=state.get("user_id", "default"),
            city=state.get("city", "北京")
        )
    
    result = personalize_risk_assessment.invoke({
        "compliance_result": compliance_result,
        "clause_extractions": clause_extractions,
        "user_preference": user_preference
    })
    
    return {"risk_assessment": result}


def report_generation_node(state: RentalContractState) -> Dict[str, Any]:
    """
    报告生成节点
    将风险评估结果转换为最终报告格式
    """
    risk_assessment = state.get("risk_assessment", {})
    
    if not risk_assessment:
        return {"risk_report": None}
    
    # 构建 RiskReport 对象
    from ..models.schemas import RiskItem
    
    # 从 risk_assessment 中提取摘要和详细分析
    summary_data = risk_assessment.get("summary", [])
    detailed_data = risk_assessment.get("detailed_analysis", [])
    
    # 将字典转换为 RiskItem 对象
    summary_items = [RiskItem(**item) if isinstance(item, dict) else item for item in summary_data]
    detailed_items = [RiskItem(**item) if isinstance(item, dict) else item for item in detailed_data]
    
    report = RiskReport(
        overall_risk_level=risk_assessment.get("overall_risk_level", "中"),
        risk_score=risk_assessment.get("risk_score", 50.0),
        summary=summary_items,
        detailed_analysis=detailed_items,
        modification_suggestions=risk_assessment.get("modification_suggestions", []),
        negotiation_tips=risk_assessment.get("negotiation_tips", [])
    )
    
    return {"risk_report": report}

# ========== 构建工作流 ==========

def build_workflow() -> StateGraph:
    """
    构建完整的 LangGraph 工作流
    
    流程：
    1. 条款抽取
    2. 合规性校验
    3. 风险评估
    4. 报告生成
    """
    workflow = StateGraph(RentalContractState)
    
    # 添加节点
    workflow.add_node("clause_extractor", clause_extraction_node)
    workflow.add_node("compliance_checker", compliance_check_node)
    workflow.add_node("risk_assessor", risk_assessment_node)
    workflow.add_node("report_generator", report_generation_node)
    
    # 设置入口
    workflow.set_entry_point("clause_extractor")
    
    # 添加边 - 条款抽取后并行执行合规检查
    workflow.add_edge("clause_extractor", "compliance_checker")
    
    # 合规检查完成后进入风险评估
    workflow.add_edge("compliance_checker", "risk_assessor")
    
    # 风险评估后直接生成报告
    workflow.add_edge("risk_assessor", "report_generator")
    
    # 报告生成后结束
    workflow.add_edge("report_generator", END)
    
    return workflow

# ... existing code ...


# ========== 编译应用 ==========

def create_app() -> Any:
    """
    创建并编译 LangGraph 应用
    """
    workflow = build_workflow()
    
    # 使用内存检查点保存器（支持对话历史）
    memory = MemorySaver()
    
    app = workflow.compile(checkpointer=memory)
    return app


# ========== 便捷函数 ==========

def analyze_contract(
    contract_text: str,
    user_id: str = "default",
    city: str = "北京",
    user_preference: Dict = None
) -> Dict[str, Any]:
    """
    便捷函数：分析租房合同
    
    Args:
        contract_text: 合同文本
        user_id: 用户 ID
        city: 城市名称
        user_preference: 用户偏好设置
    
    Returns:
        风险分析报告
    """
    # 创建工作流应用
    app = create_app()
    
    # 创建初始状态
    initial_state = create_initial_state(
        user_id=user_id,
        contract_text=contract_text,
        city=city
    )
    
    # 设置用户偏好
    if user_preference:
        initial_state["user_preference"] = user_preference
    
    # 运行工作流
    config = {"configurable": {"thread_id": f"contract_{user_id}"}}
    result = app.invoke(initial_state, config=config)
    
    return result
