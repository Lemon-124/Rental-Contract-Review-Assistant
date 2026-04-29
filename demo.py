# demo.py - 租房避坑助手演示程序
"""
这是一个简单的演示程序，用于展示租房避坑助手的基本功能
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.graph.workflow import analyze_contract
from src.tools.risk_assessor import create_user_preference


def simple_demo():
    """简单的合同分析演示"""
    
    print("🏠 欢迎使用租房避坑助手 Demo!")
    print("=" * 50)
    
    # 示例租房合同文本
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
    
    print("📄 正在分析示例合同...")
    
    # 创建用户偏好设置
    user_preference = create_user_preference(
        user_id="demo_user",
        risk_tolerance="平衡",  # 风险容忍度：保守/平衡/激进
        stay_duration="长期",   # 租期计划
        has_pet=False,          # 是否有宠物
        budget_range="500-8000", # 预算范围
        city="北京"             # 所在城市
    )
    
    # 执行合同分析
    result = analyze_contract(
        contract_text=sample_contract,
        user_id="demo_user",
        city="北京",
        user_preference=user_preference
    )
    
    # 显示分析结果
    if "risk_report" in result and result["risk_report"]:
        report = result["risk_report"]
        
        print("\n📊 风险分析报告:")
        print(f"整体风险等级: {report.overall_risk_level}")
        print(f"风险评分 (0-100): {report.risk_score:.1f}")
        print(f"发现风险项: {len(report.detailed_analysis)}个")
        print(f"修改建议: {len(report.modification_suggestions)}条")
        
        # 显示核心风险摘要
        if report.summary:
            print("\n⚠️ 核心风险摘要:")
            for i, risk in enumerate(report.summary, 1):
                print(f"{i}. [{risk.risk_level}] {risk.title}")
                print(f"   {risk.description}")
                print(f"   💡 建议: {risk.suggestion}")
        
        # 显示部分详细分析
        if report.detailed_analysis:
            print(f"\n📋 详细分析 (前{min(3, len(report.detailed_analysis))}项):")
            for i, risk in enumerate(report.detailed_analysis[:3], 1):
                print(f"{i}. [{risk.risk_level}] {risk.title}")
                print(f"   类型: {risk.risk_type}")
                print(f"   描述: {risk.description}")
                print(f"   💡 建议: {risk.suggestion}")
        
        # 显示修改建议
        if report.modification_suggestions:
            print(f"\n✍️ 合同修改建议:")
            for i, suggestion in enumerate(report.modification_suggestions, 1):
                print(f"{i}. {suggestion}")
        
        # 显示谈判技巧
        if report.negotiation_tips:
            print(f"\n💡 谈判技巧:")
            for tip in report.negotiation_tips:
                print(f"- {tip}")
                
    else:
        print("❌ 分析失败，未生成风险报告")
    
    return result


if __name__ == "__main__":
    try:
        result = simple_demo()
        print("\n✅ Demo 运行完成!")
    except Exception as e:
        print(f"\n❌ Demo 运行出错: {str(e)}")
        import traceback
        traceback.print_exc()