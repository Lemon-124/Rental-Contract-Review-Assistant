"""
租房避坑助手 - 工作流测试
测试 LangGraph 工作流的完整功能
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.graph.workflow import analyze_contract
from src.tools.risk_assessor import create_user_preference


def test_basic_analysis():
    """测试基本的合同分析功能"""
    print("=" * 60)
    print("测试 1: 基本合同分析")
    print("=" * 60)
    
    # 示例合同
    sample_contract = """
    甲方（出租方）：张三
    乙方（承租方）：李四
    
    第一条 房屋基本情况
    该房屋位于北京市朝阳区 XX 小区 3 号楼 2 单元 501 室，建筑面积 85 平方米，精装修。
    
    第二条 租赁期限
    租赁期自 2024 年 3 月 1 日起至 2025 年 2 月 28 日止，共计 12 个月。
    
    第三条 租金及支付方式
    1. 该房屋月租金为人民币 8000 元。
    2. 租金支付方式：押二付一。
    3. 乙方应于每月 5 日前支付租金。
    
    第四条 押金
    1. 乙方应支付押金人民币 16000 元（贰个月租金）。
    2. 如乙方提前退租，押金不予退还。
    
    第五条 维修责任
    租赁期间，房屋内设施设备的日常维修由乙方负责并承担费用。
    
    第六条 违约责任
    任何一方违约，应向守约方支付相当于 2 个月租金的违约金。
    """
    
    # 执行分析
    result = analyze_contract(
        contract_text=sample_contract,
        user_id="test_user",
        city="北京",
        user_preference=create_user_preference(
            user_id="test_user",
            risk_tolerance="平衡",
            stay_duration="长期",
            has_pet=False,
            city="北京"
        )
    )
    
    # 验证结果
    assert "risk_report" in result, "结果应包含风险报告"
    risk_report = result["risk_report"]
    
    print(f"\n✅ 分析完成")
    print(f"整体风险等级：{risk_report.overall_risk_level}")
    print(f"风险评分：{risk_report.risk_score:.1f}")
    print(f"发现风险项：{len(risk_report.detailed_analysis)}个")
    print(f"修改建议：{len(risk_report.modification_suggestions)}条")
    
    # 打印高风险项
    if risk_report.summary:
        print("\n⚠️ 高风险项:")
        for risk in risk_report.summary:
            print(f"  - {risk['title']}")
    
    return result


def test_clause_extraction():
    """测试条款抽取功能"""
    print("\n" + "=" * 60)
    print("测试 2: 条款抽取功能")
    print("=" * 60)
    
    from src.tools.clause_extractor import extract_rental_clauses
    
    sample_text = "乙方应在签署本合同时向甲方支付押金人民币 5000 元，合同期满后退还。"
    
    result = extract_rental_clauses.invoke({
        "contract_text": sample_text,
        "clause_type": "押金"
    })
    
    print(f"\n抽取到 {len(result)} 条押金条款")
    if result:
        print(f"原文：{result[0]['original_text'][:50]}...")
        print(f"解读：{result[0]['plain_interpretation']}")
    
    return result


def test_compliance_check():
    """测试合规性检查功能"""
    print("\n" + "=" * 60)
    print("测试 3: 合规性检查功能")
    print("=" * 60)
    
    from src.tools.compliance_checker import check_legal_compliance
    
    # 模拟条款数据
    test_clauses = [
        {
            "clause_type": "押金",
            "key_fields": [
                {"field_name": "金额", "value": "20000", "unit": "元"}
            ],
            "original_text": "押金 20000 元，如乙方违约则不退还"
        },
        {
            "clause_type": "违约责任",
            "original_text": "违约方应支付 200% 的违约金"
        }
    ]
    
    result = check_legal_compliance.invoke({
        "clause_summaries": test_clauses,
        "city": "北京"
    })
    
    print(f"\n发现 {len(result)} 个违规项:")
    for violation in result:
        print(f"  - [{violation['risk_level']}] {violation['clause_type']}: {violation['issue']}")
    
    return result


def test_personalized_assessment():
    """测试个性化风险评估"""
    print("\n" + "=" * 60)
    print("测试 5: 个性化风险评估")
    print("=" * 60)
    
    from src.tools.risk_assessor import personalize_risk_assessment
    
    # 模拟数据
    compliance_result = [
        {
            "clause_type": "押金",
            "issue": "押金过高",
            "legal_basis": "《北京市房屋租赁管理若干规定》",
            "risk_level": "高",
            "suggestion": "降低押金"
        }
    ]
    
    
    clause_extractions = {
        "押金": [{"clause_type": "押金", "key_fields": []}],
        "租金": [{"clause_type": "租金", "key_fields": []}]
    }
    
    # 保守型用户
    user_pref_conservative = create_user_preference(
        user_id="test",
        risk_tolerance="保守",
        has_pet=True
    )
    
    result = personalize_risk_assessment.invoke({
        "compliance_result": compliance_result,
        "clause_extractions": clause_extractions,
        "user_preference": user_pref_conservative
    })
    
    print(f"\n保守型用户评估结果:")
    print(f"  整体风险：{result['overall_risk_level']}")
    print(f"  风险评分：{result['risk_score']}")
    print(f"  建议数量：{len(result['modification_suggestions'])}")
    
    return result


def run_all_tests():
    """运行所有测试"""
    print("\n🚀 开始运行租房避坑助手测试套件\n")
    
    try:
        test_clause_extraction()
        test_compliance_check()
        test_personalized_assessment()
        test_basic_analysis()
        
        print("\n" + "=" * 60)
        print("✅ 所有测试通过!")
        print("=" * 60)
        
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败：{str(e)}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = run_all_tests()
    exit(0 if success else 1)
