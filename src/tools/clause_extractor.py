"""
条款抽取与解析工具 - 法律翻译官
从租房合同中提取关键条款并生成结构化的人话解读
支持 LLM 抽取和规则匹配双模式
"""

from typing import List, Dict
from langchain_core.tools import tool
from langchain.messages import SystemMessage, HumanMessage
from langchain_community.chat_models import ChatTongyi
from ..models.schemas import ExtractedClause, ClauseField

import os
import json
import re

# API Key
api_key = os.getenv("DASHSCOPE_API_KEY")
model_name = "qwen3-max"

# 初始化LLM（可选）
llm = None
if api_key:
    try:
        llm = ChatTongyi(model_name=model_name, api_key=api_key)
    except Exception as e:
        print(f"⚠️ LLM 初始化失败: {e}，将使用规则匹配模式")


def _extract_key_fields(text: str, clause_type: str) -> List[Dict]:
    """从文本中提取关键字段"""
    fields = []
    
    # 提取金额
    money_pattern = r'(\d+)\s*(?:元|块|￥)'
    money_matches = re.findall(money_pattern, text)
    if money_matches:
        fields.append({
            "field_name": "金额",
            "value": money_matches[0],
            "unit": "元"
        })
    
    # 提取天数
    day_pattern = r'(\d+)\s*(?:日|天)'
    day_matches = re.findall(day_pattern, text)
    if day_matches:
        fields.append({
            "field_name": "时限",
            "value": day_matches[0],
            "unit": "天"
        })
    
    # 提取百分比
    percent_pattern = r'(\d+)%'
    percent_matches = re.findall(percent_pattern, text)
    if percent_matches:
        fields.append({
            "field_name": "比例",
            "value": percent_matches[0],
            "unit": "%"
        })
    
    return fields


def _generate_simple_interpretation(text: str, clause_type: str) -> str:
    """
    基于规则生成简单的条款解读（LLM失败时的后备方案）
    尽量使用通俗易懂的语言
    """
    interpretations = {
        "押金": "💰 这条说的是押金的事。正常情况下，你按时交租、没损坏东西，退房时押金应该全额退给你。注意看有没有'不退'、'没收'这种坑人的话，看看是不是超过2个月租金！",
        "租金": "💵 这条规定了你要付多少房租、什么时候付、怎么付。看清楚金额对不对，支付时间能不能接受。",
        "维修": "🔧 这条说的是房子坏了谁负责修。法律规定：房子本身的问题（如水管老化、墙面裂缝）应该房东修；你弄坏的东西你自己修。如果合同说'所有维修都由你负责'，那是坑！⚠️",
        "转租": "🔄 这条说的是你能不能把房子转租给别人。如果你可能中途要搬走，这个条款很重要。完全禁止转租不太合理，最好能协商。",
        "提前解约": "🚪 这条说的是如果你想提前搬走怎么办。合理的做法是：提前通知 + 赔一点违约金（通常1个月租金）。如果合同说'绝对不能提前解约'，那太苛刻了！",
        "违约责任": "⚖️ 这条说的是违约了要赔多少钱。违约金一般不超过1个月租金，如果写200%、3倍这种，明显太高了，可以谈！",
        "水电费": "💧 这条说的是水费电费谁来交、怎么算。确认是按民用标准还是商用标准（商用贵很多），以及缴费方式。",
        "物业费": "🏢 这条说的是物业管理费谁来出。有些房东会把物业费转嫁给租客，签合同前要问清楚。",
        "燃气费": "🔥 这条说的是燃气费怎么算、谁来交。一般也是按实际使用量计算，记得确认计费标准。",
        "入住人数": "👥 这条规定了最多能住几个人。超员居住可能会被房东赶出去，所以要如实告知居住人数。",
        "宠物": "🐱 这条说的是能不能养宠物。如果你有宠物或打算养，这点非常重要！如果合同禁止养宠，而你又有宠物，那就不能签这个合同。",
        "其他": "📝 这是合同中的其他约定事项。建议仔细阅读，有疑问及时和房东沟通确认。",
    }
    
    base_interpretation = interpretations.get(clause_type, "📝 这是合同中关于该事项的具体规定。建议仔细阅读，有疑问及时和房东沟通。")
    
    # 根据具体内容添加针对性提示
    if "不退" in text or "没收" in text:
        base_interpretation += "\n\n⚠️⚠️⚠️ 严重警告：条款中提到押金可能不退还，这是大坑！坚决不能接受，必须改成'无违约行为应全额退还'！"
    elif "全部" in text and "维修" in text:
        base_interpretation += "\n\n⚠️ 注意：要求你承担全部维修责任很不合理！房子老化、质量问题应该房东负责。建议改成'自然损耗由甲方负责，人为损坏由乙方负责'。"
    elif "违约金" in text and any(word in text for word in ["200%", "三倍", "三个月"]):
        base_interpretation += "\n\n⚠️ 警告：违约金定得太高了！法律不支持过高的违约金。建议改成'违约金不超过一个月租金'。"
    elif "不得" in text and ("转租" in text or "解约" in text):
        base_interpretation += "\n\n⚠️ 注意：完全禁止转租或提前解约太绝对了。生活中总有意外情况，建议争取'提前通知+适当违约金'的退出机制。"
    
    return base_interpretation


def _assess_risk_by_rules(text: str, clause_type: str) -> tuple:
    """
    基于规则评估风险等级
    返回 (risk_level, risk_description)
    """
    high_risk_patterns = [
        r"押金.*?不退",
        r"没收.*?押金",
        r"违约金.*?[2-9]\d{2}%",  # 200%及以上
        r"违约金.*?[三三四五六七八九]个月",
        r"全部.*?维修.*?租客",
        r"结构性.*?维修.*?租客",
        r"不得.*?提前.*?解约",
        r"禁止.*?转租",
        r"房东.*?随时.*?(?:涨租|解除)",
    ]
    
    medium_risk_patterns = [
        r"转租.*?同意",
        r"违约金.*?一个月",
        r"维修.*?协商",
        r"其他.*?费用",
    ]
    
    # 检查高风险特征
    for pattern in high_risk_patterns:
        if re.search(pattern, text, re.IGNORECASE):
            return ("高", f"检测到高风险特征：'{text[:50]}...' 包含可能对租客不利的绝对化表述或过高违约金")
    
    # 检查中风险特征
    for pattern in medium_risk_patterns:
        if re.search(pattern, text, re.IGNORECASE):
            return ("中", f"检测到中等风险特征：'{text[:50]}...' 条款表述可能存在模糊或不公平之处")
    
    # 默认为低风险
    return ("低", "条款内容基本符合常规，未发现明显风险点")


def _extract_with_llm(contract_text: str, clause_type: str) -> List[Dict]:
    """使用 LLM 抽取条款"""
    
    # 检查 LLM 是否可用
    if not llm:
        print(f"   ⚠️ LLM 未初始化，跳过 LLM 抽取")
        return []
    
    # 构建提示词 
    sys_prompt = SystemMessage(
    f"""你是专业的法律条款分析师。请从租房合同中抽取【{clause_type}】相关条款。

    <合同文本>：
    {contract_text[:3000]}

    <要求>：
    1. 提取原文
    2. 用通俗语言解释（50-100字，像朋友聊天）
    3. 识别关键字段（金额、时间等）
    4. 评估风险等级（低/中/高）

    <输出格式>：
    - original_text: 原文
    - plain_interpretation: 通俗解释
    - key_fields: 关键字段数组，每项含 field_name, value, unit
    - risk_level: 风险等级
    - risk_description: 风险描述

    如无相关条款，返回空数组 []。
    """)

    messages = [
        sys_prompt, 
        HumanMessage(f"抽取【{clause_type}】条款，返回 JSON 格式。")
    ]

    try:
        print(f"   🤖 调用 LLM...")
        response = llm.invoke(messages)
        print(f"   ✅ LLM 响应成功")
    except Exception as e:
        print(f"   ❌ LLM 调用失败: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        return []

    # 解析 JSON 响应
    try:
        content = response.content if hasattr(response, 'content') else str(response)
        print(f"   📄 LLM 原始输出长度: {len(content)} 字符")
        
        # 清理可能的markdown标记
        content = content.strip()
        if content.startswith('```json'):
            content = content[7:]
        elif content.startswith('```'):
            content = content[3:]
        if content.endswith('```'):
            content = content[:-3]
        content = content.strip()
        
        # 尝试提取 JSON 块
        import re
        
        # 方法1: 查找 JSON 数组
        json_match = re.search(r'\[\s*\{.*\}\s*\]', content, re.DOTALL)
        if json_match:
            content = json_match.group(0)
            print(f"   🔍 找到 JSON 数组")
        else:
            # 方法2: 查找单个 JSON 对象
            json_match = re.search(r'\{[^{{}}]*\}', content, re.DOTALL)
            if json_match:
                content = json_match.group(0)
                print(f"   🔍 找到 JSON 对象")
            else:
                # 方法3: 查找最外层的方括号或花括号
                start_bracket = content.find('[')
                end_bracket = content.rfind(']')
                if start_bracket != -1 and end_bracket != -1 and start_bracket < end_bracket:
                    content = content[start_bracket:end_bracket+1]
                    print(f"   🔍 使用方括号提取")
                else:
                    start_brace = content.find('{')
                    end_brace = content.rfind('}')
                    if start_brace != -1 and end_brace != -1 and start_brace < end_brace:
                        content = content[start_brace:end_brace+1]
                        print(f"   🔍 使用花括号提取")
                    else:
                        print(f"   ❌ 无法找到 JSON 结构")
                        print(f"   输出片段: {content[:200]}")
                        return []

        print(f"   📝 待解析内容: {content[:100]}...")
        result = json.loads(content)
        
        # 确保每个结果都有必需的字段
        processed_results = []
        if isinstance(result, list):
            for idx, item in enumerate(result):
                if isinstance(item, dict):
                    # 补充缺失的字段
                    item.setdefault("clause_type", clause_type)
                    item.setdefault("original_text", "")
                    item.setdefault("plain_interpretation", "暂无解读")
                    item.setdefault("key_fields", [])
                    item.setdefault("risk_level", "低")
                    item.setdefault("risk_description", None)
                    
                    # 检查是否是有效结果
                    original = item.get('original_text', '').strip()
                    interpretation = item.get('plain_interpretation', '').strip()
                    
                    # 跳过完全为空的结果
                    if not original and (not interpretation or interpretation == "暂无解读"):
                        print(f"   ⚠️ 跳过空结果{idx+1}")
                        continue
                    
                    print(f"   📝 条款{idx+1} 解读: {interpretation[:60]}...")
                    processed_results.append(item)
                else:
                    print(f"   ⚠️ 跳过非字典项: {type(item)}")
            
            print(f"   ✅ 成功解析 {len(processed_results)} 条 LLM 结果")
            return processed_results
            
        elif isinstance(result, dict):
            # 补充缺失的字段
            result.setdefault("clause_type", clause_type)
            result.setdefault("original_text", "")
            result.setdefault("plain_interpretation", "暂无解读")
            result.setdefault("key_fields", [])
            result.setdefault("risk_level", "低")
            result.setdefault("risk_description", None)
            
            print(f"   📝 解读: {result['plain_interpretation'][:60]}...")
            print(f"   ✅ 成功解析 1 条 LLM 结果")
            return [result]
        else:
            print(f"   ⚠️  unexpected result type: {type(result)}")
            return []
            
    except json.JSONDecodeError as e:
        print(f"   ❌ JSON 解析失败: {e}")
        print(f"   📄 原始输出片段: {str(response.content)[:300]}...")
        
        # 尝试修复常见的JSON格式问题
        try:
            print(f"   🔧 尝试修复 JSON...")
            fixed_content = content
            
            # 替换单引号为双引号（但要小心字符串内部的引号）
            # fixed_content = fixed_content.replace("'", '"')
            
            # 处理换行符
            fixed_content = fixed_content.replace('\n', '\\n').replace('\r', '\\r').replace('\t', '\\t')
            
            # 移除末尾逗号
            fixed_content = re.sub(r',\s*([}\]])', r'\1', fixed_content)
            
            # 处理未转义的引号
            # 这是一个简化的修复，可能不完美
            fixed_content = re.sub(r'(?<!\\)"(?!,|\s*[}\]])', '\\"', fixed_content)
            
            result = json.loads(fixed_content)
            print(f"   ✅ 修复后成功解析")
            
            # 处理结果...
            processed_results = []
            if isinstance(result, list):
                for item in result:
                    if isinstance(item, dict):
                        item.setdefault("clause_type", clause_type)
                        item.setdefault("original_text", "")
                        item.setdefault("plain_interpretation", "暂无解读")
                        item.setdefault("key_fields", [])
                        item.setdefault("risk_level", "低")
                        item.setdefault("risk_description", None)
                        processed_results.append(item)
                return processed_results
            elif isinstance(result, dict):
                result.setdefault("clause_type", clause_type)
                result.setdefault("original_text", "")
                result.setdefault("plain_interpretation", "暂无解读")
                result.setdefault("key_fields", [])
                result.setdefault("risk_level", "低")
                result.setdefault("risk_description", None)
                return [result]
        except Exception as fix_e:
            print(f"   ❌ 修复也失败了: {fix_e}")
        
        return []
        
    except Exception as e:
        print(f"   ❌ 未知错误: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        return []

def _extract_with_rules(contract_text: str, clause_type: str) -> List[Dict]:
    """
    使用规则匹配抽取条款（LLM 失败时的后备方案）
    通过关键词匹配定位相关条款段落
    """
    results = []
    seen_texts = set()  # 用于去重
    
    # 定义各条款类型的关键词
    keyword_patterns = {
        "押金": [r"押金[\s:：]*[\d]+", r"保证金[\s:：]*[\d]+", r"押\s*\d+\s*付\s*\d+", r"履约保证金", r"订金"],
        "租金": [r"租金[\s:：]*[\d]+", r"月租[\s:：]*[\d]+", r"每月.*?[\d]+\s*元", r"房租", r"租赁费"],
        "维修": [r"维修", r"损坏.*?负责", r"修缮", r"维护", r"修理"],
        "转租": [r"转租", r"转借", r"转让", r"出借"],
        "提前解约": [r"提前.*?(?:解约|退租|终止|解除)", r"违约.*?退租", r"中途.*?退", r"未满.*?期"],
        "违约责任": [r"违约", r"违约金", r"赔偿责任", r"罚金"],
        "水电费": [r"水费", r"电费", r"水电", r"能源费"],
        "物业费": [r"物业", r"管理费", r"物业服务"],
        "燃气费": [r"燃气", r"煤气", r"天然气"],
        "入住人数": [r"居住.*?人", r"入住.*?人", r"限.*?人", r"不得.*?多人"],
        "宠物": [r"宠物", r"养狗", r"养猫", r"动物"],
    }
    
    patterns = keyword_patterns.get(clause_type, [])
    if not patterns:
        print(f"   ⚠️ 未找到 [{clause_type}] 的关键词模式")
        return []
    
    # 按段落分割合同
    paragraphs = re.split(r'\n\s*\n|(?<=[。！？])\s*\n', contract_text)
    
    for para in paragraphs:
        para = para.strip()
        if not para or len(para) < 10:
            continue
        
        # 检查是否包含关键词
        matched = False
        if patterns:  # 如果有定义的模式，进行匹配
            for pattern in patterns:
                if re.search(pattern, para, re.IGNORECASE):
                    matched = True
                    break
        else:
            # 如果没有定义特定模式，尝试查找包含条款类型名称的段落
            if clause_type in para:
                matched = True
        
        if matched:
            # 去重：检查是否已经添加过相同或相似的文本
            para_normalized = ' '.join(para.split())  # 标准化空白字符
            if para_normalized in seen_texts:
                print(f"   ⚠️ 跳过重复段落: {para[:30]}...")
                continue
            seen_texts.add(para_normalized)
            
            # 提取关键信息
            key_fields = _extract_key_fields(para, clause_type)

             # 生成简单的人话解读（基于规则匹配）
            interpretation = _generate_simple_interpretation(para, clause_type)
            print(f"   📝 生成解读: {interpretation[:50]}...")
            
            # 评估风险等级
            risk_level, risk_desc = _assess_risk_by_rules(para, clause_type)

            results.append({
                "clause_type": clause_type,
                "original_text": para,
                "plain_interpretation": interpretation,
                "key_fields": key_fields,
                "risk_level": risk_level,
                "risk_description": risk_desc
            })
    
    print(f"   ✅ 规则匹配完成，共 {len(results)} 条结果")
    return results

def merge_llm_and_rule_results(llm_results: List[Dict], rule_results: List[Dict], clause_type: str = "") -> List[Dict]:
    """
    融合 LLM 和规则匹配结果（协作模式）
    
    策略：
    1. 以 LLM 结果为主体（保留其通俗解释和风险判断）
    2. 用规则结果校验和补充关键字段
    3. 对于 LLM 未覆盖但规则命中的条款，补充进去
    4. 风险等级冲突时，取更高风险（保守策略）
    5. 严格过滤掉空结果和重复结果
    """
    
    # 严格过滤空结果
    def is_valid_result(result):
        """检查结果是否有效"""
        if not isinstance(result, dict):
            return False
        original_text = result.get('original_text', '').strip()
        interpretation = result.get('plain_interpretation', '').strip()
        # 至少要有原文或解读之一，且不能只是默认值
        has_content = len(original_text) > 5 or (len(interpretation) > 5 and interpretation != "暂无解读")
        if not has_content:
            print(f"   ⚠️ 过滤无效结果: original_text长度={len(original_text)}, interpretation='{interpretation[:20]}'")
        return has_content
    
    print(f"   📊 过滤前: LLM {len(llm_results)} 条, 规则 {len(rule_results)} 条")
    
    llm_results = [r for r in llm_results if is_valid_result(r)]
    rule_results = [r for r in rule_results if is_valid_result(r)]
    
    print(f"   📊 过滤后: LLM {len(llm_results)} 条, 规则 {len(rule_results)} 条")
    
    if not llm_results:
        # LLM 失败，完全使用规则结果
        if rule_results:
            print(f"   ⚠️ LLM 抽取失败，使用规则匹配结果 ({len(rule_results)} 条)")
        else:
            print(f"   ⚠️ LLM 和规则都未找到结果")
        return rule_results
    
    if not rule_results:
        # 规则未命中，仅使用 LLM 结果
        print(f"   ✅ 仅使用 LLM 结果 ({len(llm_results)} 条)")
        return llm_results
    
    merged = []
    used_rule_indices = set()
    
    # 处理 LLM 结果，用规则结果增强
    for llm_idx, llm_clause in enumerate(llm_results):
        enhanced_clause = llm_clause.copy()
        
        # 查找对应的规则匹配结果
        best_match_idx = None
        best_match_score = 0
        
        for idx, rule_clause in enumerate(rule_results):
            # 计算文本相似度
            llm_text = set(llm_clause.get('original_text', '').split())
            rule_text = set(rule_clause.get('original_text', '').split())
            
            if not llm_text or not rule_text:
                continue
            
            # Jaccard 相似度
            intersection = len(llm_text & rule_text)
            union = len(llm_text | rule_text)
            similarity = intersection / union if union > 0 else 0
            
            if similarity > best_match_score and similarity > 0.3:
                best_match_score = similarity
                best_match_idx = idx
        
        # 如果找到匹配的规则结果，进行融合
        if best_match_idx is not None:
            rule_clause = rule_results[best_match_idx]
            used_rule_indices.add(best_match_idx)
            
            # 1. 补充关键字段（规则提取的金额、比例等更精确）
            if not enhanced_clause.get('key_fields') and rule_clause.get('key_fields'):
                enhanced_clause['key_fields'] = rule_clause['key_fields']
            elif rule_clause.get('key_fields'):
                # 合并字段，去重
                existing_fields = {f['field_name'] for f in enhanced_clause.get('key_fields', [])}
                for field in rule_clause['key_fields']:
                    if field['field_name'] not in existing_fields:
                        enhanced_clause.setdefault('key_fields', []).append(field)
            
            # 2. 风险等级校验：如果规则判定为高风险而 LLM 判定为低/中，提升风险等级
            rule_risk = rule_clause.get('risk_level', '低')
            llm_risk = enhanced_clause.get('risk_level', '低')
            
            risk_priority = {'高': 3, '中': 2, '低': 1}
            if risk_priority.get(rule_risk, 0) > risk_priority.get(llm_risk, 0):
                # 规则发现更高风险，提升等级并添加说明
                enhanced_clause['risk_level'] = rule_risk
                enhanced_clause['risk_description'] = (
                    f"{enhanced_clause.get('risk_description', '')}\n"
                    f"[规则校验补充] {rule_clause.get('risk_description', '')}"
                )
            
            print(f"   🔗 LLM结果{llm_idx+1} 与规则结果{best_match_idx+1} 融合 (相似度: {best_match_score:.2f})")
        
        merged.append(enhanced_clause)
    
    # 添加规则匹配中未被 LLM 覆盖的结果
    for idx, rule_clause in enumerate(rule_results):
        if idx not in used_rule_indices:
            # 检查是否与已有的 LLM 结果重复
            is_duplicate = False
            rule_text_normalized = ' '.join(rule_clause.get('original_text', '').split())
            
            for existing in merged:
                existing_text_normalized = ' '.join(existing.get('original_text', '').split())
                
                # 如果原文完全相同或高度相似，视为重复
                if (rule_text_normalized == existing_text_normalized or 
                    (len(rule_text_normalized) > 10 and len(existing_text_normalized) > 10 and 
                     (rule_text_normalized in existing_text_normalized or existing_text_normalized in rule_text_normalized))):
                    is_duplicate = True
                    print(f"   ⚠️ 跳过重复的规则结果{idx+1}")
                    break
            
            if not is_duplicate:
                merged.append(rule_clause)
                print(f"   ➕ 添加规则补充结果{idx+1}")
    
    # 最终去重：基于原文内容去重
    final_merged = []
    seen_texts = set()
    for item in merged:
        text = ' '.join(item.get('original_text', '').split())
        if text and text not in seen_texts:
            seen_texts.add(text)
            final_merged.append(item)
        elif not text:
            # 如果没有原文，检查解读
            interp = item.get('plain_interpretation', '').strip()
            if interp and interp != "暂无解读":
                final_merged.append(item)
                print(f"   ⚠️ 保留无原文但有解读的结果")
    
    print(f"   ✅ 融合完成: 原始{len(merged)}条 -> 去重后{len(final_merged)}条")
    
    return final_merged

@tool
def extract_rental_clauses(contract_text: str, clause_type: str) -> List[Dict]:
    """
    从租房合同中抽取指定类型的条款，返回原文 + 人话解读
    采用 LLM 为主、规则为辅的协作架构
    
    Args:
        contract_text: 合同全文
        clause_type: 条款类型（押金/租金/维修/转租/提前解约/违约责任）
    
    Returns:
        抽取的条款列表，包含原文、解读和关键字段
    """
    # 定义支持的条款类型
    supported_types = [
        "押金", "租金", "维修", "转租", "提前解约", 
        "违约责任", "水电费", "物业费", "燃气费",
        "入住人数", "宠物", "其他"
    ]
    
    print(f"\n🔍 开始抽取 [{clause_type}] 条款...")
    
    # 并行执行 LLM 抽取和规则匹配
    rule_results = _extract_with_rules(contract_text, clause_type)
    print(f"   📋 规则匹配结果: {len(rule_results)} 条")
    
    llm_results = []
    if llm:
        try:
            print(f"   🤖 正在调用 LLM 抽取...")
            llm_results = _extract_with_llm(contract_text, clause_type)
            print(f"   ✅ LLM 抽取成功，获得 {len(llm_results)} 条结果")
        except Exception as e:
            print(f"   ⚠️ LLM 抽取流程出错: {e}")
            import traceback
            traceback.print_exc()
    
    # 融合两种结果
    final_results = merge_llm_and_rule_results(llm_results, rule_results, clause_type)
    print(f"   🎯 最终结果: {len(final_results)} 条\n")
    
    return final_results


def parse_clause_to_object(clause_dict: Dict) -> ExtractedClause:
    """将字典转换为 ExtractedClause 对象"""
    # 安全获取各个字段，提供默认值防止 KeyError
    clause_type = clause_dict.get("clause_type", "未知")
    original_text = clause_dict.get("original_text", "")
    plain_interpretation = clause_dict.get("plain_interpretation", "暂无解读")
    key_fields = [
        ClauseField(**field) for field in clause_dict.get("key_fields", [])
    ]
    risk_level = clause_dict.get("risk_level", "低")
    risk_description = clause_dict.get("risk_description")
    
    return ExtractedClause(
        clause_type=clause_type,
        original_text=original_text,
        plain_interpretation=plain_interpretation,
        key_fields=key_fields,
        risk_level=risk_level,
        risk_description=risk_description
    )