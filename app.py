"""
租房避坑助手 - Streamlit Web 应用
提供用户上传合同、查看风险分析的交互界面
"""

import streamlit as st

# 导入核心功能
from src.graph.workflow import analyze_contract
from src.tools.risk_assessor import create_user_preference


# ========== 页面配置 ==========
st.set_page_config(
    page_title="租房避坑助手",
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ========== 自定义 CSS 样式 ==========
st.markdown("""
<style>
    .risk-high {
        background-color: #ffebee;
        border-left: 4px solid #f44336;
        padding: 10px;
        margin: 10px 0;
        border-radius: 4px;
    }
    .risk-medium {
        background-color: #fff3e0;
        border-left: 4px solid #ff9800;
        padding: 10px;
        margin: 10px 0;
        border-radius: 4px;
    }
    .risk-low {
        background-color: #e8f5e9;
        border-left: 4px solid #4caf50;
        padding: 10px;
        margin: 10px 0;
        border-radius: 4px;
    }
    .clause-card {
        background-color: #f5f5f5;
        border-left: 4px solid #2196f3;
        padding: 15px;
        margin: 10px 0;
        border-radius: 4px;
    }
    .clause-original {
        background-color: #fff9c4;
        padding: 10px;
        margin: 10px 0;
        border-radius: 4px;
        font-style: italic;
    }
    .clause-interpretation {
        background-color: #e3f2fd;
        padding: 10px;
        margin: 10px 0;
        border-radius: 4px;
    }
</style>
""", unsafe_allow_html=True)


# ========== 侧边栏：用户配置 ==========
with st.sidebar:
    st.title("⚙️ 配置")
    
    # API Key 配置
    st.header("🔑 API 配置")
    api_key = st.text_input(
        "DashScope API Key",
        type="password",
        placeholder="请输入你的 DashScope API Key",
        help="用于调用通义千问模型进行合同分析"
    )
    
    if api_key:
        import os
        os.environ['DASHSCOPE_API_KEY'] = api_key
        st.success("✅ API Key 已设置")
    else:
        st.warning("⚠️ 未配置 API Key，将使用规则匹配模式（功能受限）")
    
    st.divider()
    
    st.header("📍 基本信息")
    city = st.selectbox(
        "所在城市",
        ["北京", "上海", "广州", "深圳", "杭州", "成都", "南京", "武汉"],
        index=0
    )
    
    st.header("👤 用户偏好")
    risk_tolerance = st.select_slider(
        "风险容忍度",
        options=["保守", "平衡", "激进"],
        value="平衡"
    )
    
    stay_duration = st.radio(
        "租期计划",
        options=["短期 (1 年以下)", "长期 (1 年以上)"],
        index=1
    )
    
    has_pet = st.checkbox("🐱 有养宠物")
    
    budget_range = st.text_input(
        "💰 预算范围（可选）",
        placeholder="如：500-5000 元/月"
    )
    
    st.divider()
    
    st.header("ℹ️ 使用说明")
    st.markdown("""
    1. **上传合同**：粘贴租房合同文本
    2. **配置偏好**：在左侧设置您的城市和风险偏好
    3. **查看报告**：获取详细的风险分析和条款解读
    
    💡 **提示**：
    - 红色标记为高风险条款，建议必须修改
    - 橙色标记为中风险条款，建议协商
    - 绿色标记为低风险条款，可接受
    """)


# ========== 主界面 ==========
st.title("🏠 租房避坑助手")
st.markdown("**AI 驱动的智能合同审核系统** · 基于 LangGraph 多智能体架构")


# ========== 合同上传区域 ==========
st.header("📄 上传租房合同")
contract_text = st.text_area(
    "📝 粘贴合同文本",
    height=300,
    placeholder="请将租房合同内容粘贴到这里...\n\n示例：\n甲方（出租方）：张三\n乙方（承租方）：李四\n第一条 房屋基本情况\n该房屋位于北京市朝阳区 XXX 小区 X 号楼 X 单元 X 室，建筑面积 XX 平方米...\n第二条 租赁期限\n租赁期自 2024 年 1 月 1 日起至 2024 年 12 月 31 日止，共计 12 个月...\n第三条 租金及支付方式\n该房屋月租金为人民币 8000 元，乙方应于每月 5 日前支付...",
    key="contract_input"
)

# 分析按钮
col1, col2 = st.columns([2, 1])
with col1:
    analyze_btn = st.button(
        "🔍 开始分析",
        type="primary",
        disabled=not contract_text.strip(),
        use_container_width=True
    )

# 分析触发
if analyze_btn and contract_text.strip():
    # 保存分析请求到 session state
    st.session_state.analyze_requested = True
    st.session_state.contract_text = contract_text
    st.session_state.city = city
    st.session_state.user_preference = create_user_preference(
        user_id="web_user",
        risk_tolerance=risk_tolerance,
        stay_duration="短期" if "短期" in stay_duration else "长期",
        has_pet=has_pet,
        budget_range=budget_range if budget_range else None,
        city=city
    )


# ========== 风险分析结果 ==========
if "analyze_requested" in st.session_state:
    st.divider()
    st.header("📊 风险分析报告")
    
    # 显示加载动画
    with st.spinner("🤖 AI 正在分析合同，请稍候..."):
        try:
            # 执行分析
            result = analyze_contract(
                contract_text=st.session_state.contract_text,
                user_id="web_user",
                city=st.session_state.city,
                user_preference=st.session_state.user_preference
            )
            
            # 提取风险报告和条款抽取结果
            risk_report = result.get("risk_report")
            risk_assessment = result.get("risk_assessment", {})
            clause_extractions = result.get("clause_extractions", {})
            
            if risk_report:
                # 1. 整体风险评分
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    risk_level = risk_report.overall_risk_level
                    emoji_map = {"高": "🔴", "中": "🟡", "低": "🟢"}
                    st.metric(
                        "整体风险等级",
                        f"{emoji_map.get(risk_level, '⚪')} {risk_level}"
                    )
                
                with col2:
                    risk_score = risk_report.risk_score
                    st.metric(
                        "风险评分 (0-100)",
                        f"{risk_score:.1f}",
                        delta=f"{'较高' if risk_score > 60 else '适中' if risk_score > 30 else '较低'}"
                    )
                
                with col3:
                    risk_count = len(risk_report.detailed_analysis)
                    st.metric(
                        "发现风险项",
                        f"{risk_count}个"
                    )
                
                st.divider()
                
                # 2. 核心风险摘要
                st.subheader("⚠️ 核心风险摘要")
                if risk_report.summary:
                    for i, risk in enumerate(risk_report.summary, 1):
                        risk_class = f"risk-{risk.risk_level.lower()}"
                        st.markdown(f"""
                        <div class="{risk_class}">
                            <strong>{i}. {risk.title}</strong><br>
                            {risk.description}<br>
                            💡 <em>建议：{risk.suggestion}</em>
                        </div>
                        """, unsafe_allow_html=True)
                else:
                    st.success("✅ 未发现重大风险项")
                
                st.divider()
                
                # 3. 详细分析
                st.subheader("📋 详细风险分析")
                with st.expander("查看所有风险项", expanded=False):
                    for risk in risk_report.detailed_analysis:
                        icon = "🔴" if risk.risk_level == "高" else "🟡" if risk.risk_level == "中" else "🟢"
                        st.markdown(f"**{icon} {risk.title}**")
                        st.markdown(f"- 风险类型：{risk.risk_type}")
                        st.markdown(f"- 风险描述：{risk.description}")
                        st.markdown(f"- 💡 建议：{risk.suggestion}")
                        st.divider()
                
                st.divider()
                
                # 4. 条款翻译与解读
                st.subheader("📖 条款通俗翻译")
                st.markdown("以下是合同中关键条款的原文及通俗解释：")
                
                if clause_extractions:
                    # 按条款类型分组显示
                    clause_type_names = {
                        "押金": "💰 押金条款",
                        "租金": "💵 租金条款",
                        "维修": "🔧 维修条款",
                        "转租": "🔄 转租条款",
                        "提前解约": "🚪 提前解约条款",
                        "违约责任": "⚖️ 违约责任条款",
                        "水电费": "💧 水电费条款",
                        "物业费": "🏢 物业费条款",
                        "燃气费": "🔥 燃气费条款",
                        "入住人数": "👥 入住人数条款",
                        "宠物": "🐱 宠物条款",
                        "其他": "📝 其他条款"
                    }
                    
                    for clause_type, clauses in clause_extractions.items():
                        if clauses:  # 只显示有内容的条款
                            clause_name = clause_type_names.get(clause_type, f"📄 {clause_type}条款")
                            st.markdown(f"### {clause_name}")
                            
                            for idx, clause in enumerate(clauses, 1):
                                 # 获取条款属性（兼容对象和字典）
                                if hasattr(clause, 'original_text'):
                                    original_text = clause.original_text
                                    interpretation = clause.plain_interpretation
                                    risk_level = clause.risk_level
                                    risk_desc = clause.risk_description or ""
                                    key_fields = clause.key_fields if hasattr(clause, 'key_fields') else []
                                    print(f"🔍 [对象] 条款类型: {clause_type}, 解读长度: {len(interpretation) if interpretation else 0}")
                                elif isinstance(clause, dict):
                                    original_text = clause.get("original_text", "")
                                    interpretation = clause.get("plain_interpretation", "暂无解读")
                                    risk_level = clause.get("risk_level", "低")
                                    risk_desc = clause.get("risk_description", "")
                                    key_fields = clause.get("key_fields", [])
                                    print(f"🔍 [字典] 条款类型: {clause_type}, 解读长度: {len(interpretation) if interpretation else 0}")
                                else:
                                    print(f"⚠️ [未知] 条款类型: {clause_type}, 数据类型: {type(clause)}")
                                    continue
                                
                                # 显示条款卡片
                                st.markdown(f'<div class="clause-card">', unsafe_allow_html=True)
                                
                                # 原文
                                st.markdown("**📜 原文：**")
                                st.markdown(f'<div class="clause-original">{original_text}</div>', unsafe_allow_html=True)
                                
                                 # 通俗解释（重点突出）
                                st.markdown("**💬 通俗解释：**")
                                # 确保解释内容安全地显示，避免 HTML 注入问题
                                if not interpretation or interpretation.strip() == "":
                                    interpretation = "暂无解读"
                                    print(f"⚠️ 解读为空，使用默认值")
                                safe_interpretation = interpretation.replace('\n', '<br>') if interpretation else "暂无解读"
                                print(f"✅ 显示解读: {safe_interpretation[:50]}...")
                                st.markdown(f'<div class="clause-interpretation" style="font-size: 1.1em; line-height: 1.6;">{safe_interpretation}</div>', unsafe_allow_html=True)

                                
                                # 关键字段
                                if key_fields:
                                    st.markdown("**📌 关键字段：**")
                                    cols = st.columns(min(len(key_fields), 3))
                                    for i, field in enumerate(key_fields):
                                        if i < len(cols):
                                            with cols[i]:
                                                field_name = field.field_name if hasattr(field, 'field_name') else field.get('field_name', '')
                                                value = field.value if hasattr(field, 'value') else field.get('value', '')
                                                unit = field.unit if hasattr(field, 'unit') else field.get('unit', '')
                                                st.metric(field_name, f"{value}{unit}")
                                
                                st.markdown('</div>', unsafe_allow_html=True)
                                st.divider()
                else:
                    st.info("ℹ️ 未能从合同中抽取到具体条款，请检查合同文本格式")
                
                st.divider()
                
                # 5. 修改建议
                st.subheader("✍️ 合同修改建议")
                for i, suggestion in enumerate(risk_report.modification_suggestions, 1):
                    st.markdown(f"{i}. {suggestion}")
                
                st.divider()
                
                # 6. 谈判技巧
                if risk_report.negotiation_tips:
                    st.subheader("💡 谈判技巧")
                    for tip in risk_report.negotiation_tips:
                        st.info(tip)
                
                # 导出按钮
                st.divider()
                col1, col2 = st.columns(2)
                with col1:
                    st.download_button(
                        label="📥 下载报告（JSON）",
                        data=str(risk_assessment),
                        file_name=f"租房风险分析报告_{st.session_state.city}.json",
                        mime="application/json",
                        use_container_width=True
                    )
                with col2:
                    if st.button("🔄 重新分析", use_container_width=True):
                        del st.session_state.analyze_requested
                        st.rerun()
            
            else:
                st.error("分析失败，请检查合同文本格式")
        
        except Exception as e:
            st.error(f"分析过程出错：{str(e)}")
            st.exception(e)


# ========== 常见问题 ==========
st.divider()
st.header("❓ 常见问题 FAQ")

faq_items = [
    {
        "question": "这个系统能完全替代律师吗？",
        "answer": "不能。本系统旨在帮助您快速识别常见风险点，但不能替代专业法律意见。对于重大合同或复杂情况，建议咨询专业律师。"
    },
    {
        "question": "风险评分是如何计算的？",
        "answer": "风险评分基于多个因素：违法条款数量、风险等级、与您偏好的匹配度等。每个高风险项 +20 分，中风险 +10 分，低风险 +5 分，满分 100 分。"
    },
    {
        "question": "如何理解风险等级？",
        "answer": "🔴 高风险：违反法律法规或可能造成重大损失，建议必须修改；🟡 中风险：权利义务不明确，可能产生纠纷，建议协商；🟢 低风险：符合常规，可接受。"
    },
    {
        "question": "我的合同数据安全吗？",
        "answer": "本系统运行在本地，合同数据不会上传到外部服务器（除非使用在线 LLM 服务）。建议使用本地部署的模型以保护隐私。"
    }
]

for item in faq_items:
    with st.expander(item["question"]):
        st.markdown(item["answer"])

st.divider()
st.markdown("""
### 📞 需要帮助？

如果您在使用过程中遇到问题，可以：
- 查看项目的 README.md 文档
- 在 GitHub 提交 Issue
- 联系技术支持
""")


# ========== 页脚 ==========
st.divider()
st.markdown("""
<div style='text-align: center; color: gray; font-size: 0.9em;'>
    租房避坑助手 v1.0 · 基于 LangGraph 多智能体架构<br>
    ⚠️ 免责声明：本报告仅供参考，不构成法律意见
</div>
""", unsafe_allow_html=True)