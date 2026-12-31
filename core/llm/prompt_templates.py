"""
core/llm/prompt_templates.py - 格式化占卜结果为文本并生成分析提示词
"""

# ========== 奇门遁甲部分（原有） ==========
def format_qimen_result(result: dict) -> str:
    """将奇门遁甲排盘结果格式化为清晰文本"""
    lines = []
    lines.append(f"**排盘时间**：{result.get('datetime', '')}")
    if result.get('input_datetime') and result.get('input_datetime') != result.get('datetime'):
        lines.append(f"**输入钟表时间**：{result['input_datetime']}（经真太阳时校正后用于排盘）")
    if result.get('solar_note'):
        lines.append(f"**时间基准**：{result['solar_note']}")
    lines.append(f"**日柱**：{result.get('day_gz', '')}   **时柱**：{result.get('hour_gz', '')}")
    lines.append(f"**局数**：{result.get('dun_type', '')}{result.get('ju', '')}局   **节气**：{result.get('jieqi', '')} {result.get('yuan', '')}")
    lines.append("")
    lines.append("**九宫信息**：")
    gong_names = {
        1: "坎1宫", 8: "艮8宫", 3: "震3宫", 4: "巽4宫",
        9: "离9宫", 2: "坤2宫", 7: "兑7宫", 6: "乾6宫",
        5: "中5宫"
    }
    for info in result.get('pan_info', []):
        gong = info['gong']
        name = gong_names.get(gong, f"宫{gong}")
        if gong == 5:
            lines.append(f"{name}：（寄坤2）星{info.get('star','')}，天盘{info.get('tian_pan','')}，地盘{info.get('di_pan','')}")
        else:
            lines.append(f"{name}：神{info.get('shen','')}，星{info.get('star','')}，门{info.get('door','')}，天盘{info.get('tian_pan','')}，地盘{info.get('di_pan','')}"
                         f"{_harm_tag(info)}")

    # 四害与马星汇总
    lines.append("")
    lines.append("**四害与吉凶提示**：")
    lines.append(f"- 时柱旬空（空亡）：{_join_dizhi(result.get('kongwang_dizhi'))}")
    lines.append(f"- 驿马（动/快/应期）：{result.get('maxing_dizhi', '')}"
                 f"{_fmt_gong(result.get('maxing_gong'), '马星所在')}")
    lines.append(f"- 击刑宫：{_fmt_gong(result.get('jixing_gong'), '击刑')}")
    lines.append(f"- 入墓宫：{_fmt_gong(result.get('rumu_gong'), '入墓')}")
    lines.append(f"- 门迫宫：{_fmt_gong(result.get('menpo_gong'), '门迫')}")

    # 用神定位（按所问事项自动取用神）与格局提示
    from core.qimen.yongshen import describe_yongshen
    from core.qimen.geju import describe_geju
    ys_lines = describe_yongshen(result.get('yongshen') or [])
    if ys_lines:
        lines.append("")
        lines.append("**用神定位**（按所问事项自动选取，供断局参考）：")
        lines.extend(ys_lines)
    gj_lines = describe_geju(result.get('geju') or [])
    if gj_lines:
        lines.append("")
        lines.append("**格局提示**：")
        lines.extend(gj_lines)
    return "\n".join(lines)


def _harm_tag(info) -> str:
    tags = []
    if info.get('kongwang'):
        tags.append("空亡")
    if info.get('jixing'):
        tags.append("击刑")
    if info.get('rumu'):
        tags.append("入墓")
    if info.get('menpo'):
        tags.append("门迫")
    if info.get('maxing'):
        tags.append("马星")
    return f"（{'、'.join(tags)}）" if tags else ""


def _join_dizhi(items) -> str:
    return "、".join(items) if items else "无"


def _fmt_gong(gong_list, label: str) -> str:
    if not gong_list:
        return ""
    names = {1: "坎", 2: "坤", 3: "震", 4: "巽", 5: "中", 6: "乾", 7: "兑", 8: "艮", 9: "离"}
    return f"（{label}宫：{','.join(names.get(g, str(g)) for g in gong_list)}）"

# ========== 结构化输出要求（供两种术数共用） ==========
MARKDOWN_FORMAT_RULE = """
【输出格式（必须遵守）】
请使用 Markdown 语法输出，做到分段清晰、重点突出：
- 用 `## 小标题` 划分板块（如：## 综合评分、## 盘局要点、## 结论与建议），不要写成一大段连续文字；
- 要点用无序列表 `- ` 或有序列表 `1. ` 逐条列出，每条只讲一件事；
- 关键结论、方位、时间、吉凶等关键词用 `**加粗**` 标出；
- 当需要罗列多项对照信息（如各宫吉凶、多个方位/时间/方案对比、利弊分析等）时，**必须使用 Markdown 表格**呈现，格式示例：

| 项目 | 情况 | 吉凶 |
| --- | --- | --- |
| 坎1宫 | 天蓬+休门 | 吉 |

- 段落之间保留空行，避免大段文字堆叠。
"""


def build_qimen_prompt(pan_text: str, matter: str, location: str,
                       is_followup=False, chat_history=None) -> str:
    """生成奇门遁甲分析提示词（评分强制放在开头）"""
    history_text = ""
    if chat_history:
        history_text = "\n【对话历史】\n" + "\n".join(
            f"{'用户' if m['role']=='user' else 'AI'}：{m['content']}"
            for m in chat_history
        )
    if is_followup:
        prompt = f"""你是一位精通奇门遁甲的占卜师。用户正在对之前的排盘分析进行追问。
请结合之前的排盘结果与对话历史，**直接回答用户的追问**，不要重复此前的完整分析。

要求：
1. 只围绕用户本次的问题作答，可引用盘面依据支撑结论；
2. 若涉及多个因素/方案/时间点的比较，请用 Markdown 表格呈现；
3. 简洁明确，篇幅控制在必要范围内。
{MARKDOWN_FORMAT_RULE}
【排盘结果】：
{pan_text}

【对话历史】：
{history_text}

请回答："""
    else:
        prompt = f"""你是一位精通奇门遁甲的占卜师。请根据以下排盘结果，结合用户提供的预测事项和地点，进行详细、易懂的断局分析。

要求：
1. **首先，在回答的最开头给出针对所问事项的综合评分（百分制），并简要说明评分依据。**
   评分应基于盘中吉凶、用神旺衰、格局组合等因素综合给出。
2. 接着简要解释盘局特点（如用神落宫、吉凶格局）。
3. 然后结合事项"{matter}"和地点"{location}"，给出针对性结论和建议。
4. 如果涉及方位、时间，请结合盘内信息提示。
5. 语气平和，避免绝对化。
{MARKDOWN_FORMAT_RULE}
建议的板块结构（可按需增减，但要分段）：
## 综合评分
## 盘局要点
## 针对所问事项的结论
## 行动建议
（如需对比各宫吉凶、多个方案或时间点，请插入 Markdown 表格）

排盘结果：
{pan_text}

请开始分析："""
    return prompt

# ========== 梅花易数部分（新增） ==========
def format_meihua_result(gua_data: dict) -> str:
    """格式化梅花易数卦盘为文本"""
    from core.meihua.render import format_meihua_result as _format
    return _format(gua_data)

def build_meihua_prompt(pan_text: str, question: str, background: str = "",
                        is_followup=False, chat_history=None) -> str:
    """生成梅花易数分析提示词（评分放在开头）"""
    history_text = ""
    if chat_history:
        history_text = "\n【对话历史】\n" + "\n".join(
            f"{'用户' if m['role']=='user' else 'AI'}：{m['content']}"
            for m in chat_history
        )
    if is_followup:
        prompt = f"""你是一位精通《梅花易数》的资深易学专家。用户正在对之前的卦象分析进行追问。
请结合之前的卦象数据与对话历史，**直接回答用户的追问**，不要重复此前的完整分析。

要求：
1. 只围绕用户本次的问题作答，可引用卦象依据支撑结论；
2. 若涉及多个因素/方案/时间点的比较，请用 Markdown 表格呈现；
3. 简洁明确，篇幅控制在必要范围内。
{MARKDOWN_FORMAT_RULE}
【卦象数据】：
{pan_text}

【对话历史】：
{history_text}

请回答："""
    else:
        prompt = f"""你是一位精通《梅花易数》的资深易学专家。请根据以下卦象信息，为问卦者提供细致、有洞察力的解读。

要求：
1. **首先，在回答的最开头给出针对所问事项的综合评分（百分制），并简要说明评分依据。**
   评分应基于体用生克、卦气旺衰、卦象吉凶、卦辞爻象等因素综合给出。
2. 接着进行卦象总览，解释本卦、变卦、互卦的核心含义，并适当引用提供的卦辞、动爻爻辞辅助理解。
3. 详细分析体用生克关系，并结合月令卦气旺衰（体卦/用卦当令与否）说明对所问之事的吉凶影响。
4. 解读动爻的位置与动爻爻辞的含义及其启示（按卦象数据给出的《周易本义》断卦法取用）。
5. 结合卦象数据给出的「应期参考（粗略候选）」与卦象、体用旺衰，给出应期判断（何时应验），并说明仅供参考。
6. 若背景中提供了「外应」（起卦时的所见所闻），可结合外应参断。
7. 最后给出综合建议，语言通俗易懂。注意：梅花易数为传统文化参考工具，语气庄重温和，避免绝对化断言。
{MARKDOWN_FORMAT_RULE}
建议的板块结构（可按需增减，但要分段）：
## 综合评分
## 卦象总览
## 体用与旺衰分析
## 针对所问事项的结论
## 应期与建议
（如需对比本卦/互卦/变卦的吉凶，或罗列多个时间点，请插入 Markdown 表格）

【问卦者信息】：
所问事项：{question}
背景：{background if background else "无额外信息"}

【卦象数据】：
{pan_text}

请开始分析："""
    return prompt

# ========== 塔罗牌部分（新增） ==========
def format_tarot_result(drawn: list) -> str:
    """格式化塔罗抽牌结果为文本"""
    from core.tarot.draw import format_drawn_cards as _fmt
    return _fmt(drawn)


def build_tarot_prompt(pan_text: str, question: str, background: str = '',
                       is_followup=False, chat_history=None) -> str:
    """生成塔罗牌分析提示词"""
    history_text = ''
    if chat_history:
        history_text = "\n【对话历史】\n" + "\n".join(
            f"{'用户' if m['role']=='user' else 'AI'}：{m['content']}"
            for m in chat_history
        )
    if is_followup:
        prompt = f"""你是一位精通韦特系塔罗牌的资深占卜师。用户正在对之前的塔罗解读进行追问。
请结合之前的牌阵与对话历史，**直接回答用户的追问**，不要重复此前的完整分析。

要求：
1. 只围绕本次问题作答，可引用牌阵依据支撑结论；
2. 若涉及多个因素的比较，请用 Markdown 表格呈现；
3. 简洁明确，篇幅控制在必要范围内。
{MARKDOWN_FORMAT_RULE}
【问卜者信息】：
所问事项：{question}
背景：{background if background else "无额外信息"}

【牌阵数据】：
{pan_text}

【对话历史】：
{history_text}

请回答："""
    else:
        prompt = f"""你是一位精通韦特系塔罗牌的资深占卜师。
请根据以下牌阵解读（牌阵名称、各位置及含义见下方牌阵数据），为问卜者提供细致、有洞察力的分析。

要求：
1. **首先，在回答的最开头给出针对所问事项的综合评分（百分制），并简要说明评分依据。**
   评分应基于牌面吉凶组合、正逆位含义、牌阵位置等因素综合给出。
2. 按牌阵数据给出的位置顺序逐一解读每张牌（结合其位置含义），结合问卜事项说明每张牌的作用。
3. 参考「牌阵统计」中的大/小阿卡纳比例、花色与四元素分布、正逆位比例，分析牌阵整体能量倾向。
4. 综合分析牌阵整体走向（二选一牌阵需分别比较两个选项；凯尔特十字需整合各位置的互动关系），给出针对性结论与建议。
5. 语气庄重温和，避免绝对化断言。注意：塔罗牌为传统文化参考工具。
{MARKDOWN_FORMAT_RULE}
建议的板块结构（可按需增减，但要分段）：
## 综合评分
## 牌阵解读（按位置逐张）
## 综合结论与建议
（如需对比多张牌或时间点，请插入 Markdown 表格）

【问卜者信息】：
所问事项：{question}
背景：{background if background else "无额外信息"}

【牌阵数据】：
{pan_text}

请开始分析："""
    return prompt


# ========== 小六壬部分（新增） ==========
def format_liuren_result(result: dict) -> str:
    """格式化小六壬起课结果为文本"""
    from core.liuren.render import format_liuren_result as _format
    return _format(result)


def build_liuren_prompt(pan_text: str, question: str, background: str = '',
                        is_followup=False, chat_history=None) -> str:
    """生成小六壬分析提示词（评分放在开头）"""
    history_text = ''
    if chat_history:
        history_text = "\n【对话历史】\n" + "\n".join(
            f"{'用户' if m['role'] == 'user' else 'AI'}：{m['content']}"
            for m in chat_history
        )
    if is_followup:
        prompt = f"""你是一位精通小六壬（马前课）掌诀的占卜师。用户正在对之前的起课解读进行追问。
请结合之前的起课结果与对话历史，**直接回答用户的追问**，不要重复此前的完整分析。

要求：
1. 只围绕本次问题作答，可引用落宫、六神、五行、宫义等依据支撑结论；
2. 若涉及多个因素的比较，请用 Markdown 表格呈现；
3. 简洁明确，篇幅控制在必要范围内。
{MARKDOWN_FORMAT_RULE}
【起课结果】：
{pan_text}

【对话历史】：
{history_text}

请回答："""
    else:
        prompt = f"""你是一位精通小六壬（马前课）掌诀的占卜师。请根据以下起课结果，结合问卜者所问事项与背景，进行细致、有洞察力的解读。

要求：
1. **首先，在回答的最开头给出针对所问事项的综合评分（百分制），并简要说明评分依据。**
   评分应基于落宫吉凶、六神、五行、宫义与歌诀等因素综合给出。
2. 解释落宫的核心含义（宫义、关键词、六神、五行、方位、主数），可适当引用传统歌诀辅助说明。
3. 结合所问事项"{question}"，给出针对性结论与建议；若问及方位、数字、时间，可结合落宫方位与主数提示。
4. 语气平和，避免绝对化；注意小六壬为民间传统参考工具，结果仅供参考。
{MARKDOWN_FORMAT_RULE}
建议的板块结构（可按需增减，但要分段）：
## 综合评分
## 落宫解读
## 针对所问事项的结论
## 行动建议

【问卜者信息】：
所问事项：{question}
背景：{background if background else "无额外信息"}

【起课结果】：
{pan_text}

请开始分析："""
    return prompt


# ========== 八字四柱部分（新增） ==========
def format_bazi_result(result: dict) -> str:
    """格式化八字排盘结果为文本"""
    from core.bazi.render import format_bazi_result as _format
    return _format(result)


def build_bazi_prompt(pan_text: str, question: str, background: str = '',
                      is_followup=False, chat_history=None) -> str:
    """生成八字四柱分析提示词（评分放在开头）"""
    history_text = ''
    if chat_history:
        history_text = "\n【对话历史】\n" + "\n".join(
            f"{'用户' if m['role'] == 'user' else 'AI'}：{m['content']}"
            for m in chat_history
        )
    if is_followup:
        prompt = f"""你是一位精通四柱八字命理的命理师。用户正在对之前的八字分析进行追问。
请结合之前的八字排盘与对话历史，**直接回答用户的追问**，不要重复此前的完整分析。

要求：
1. 只围绕本次问题作答，可引用四柱、十神、五行、大运等依据支撑结论；
2. 若涉及多个因素的比较，请用 Markdown 表格呈现；
3. 简洁明确，篇幅控制在必要范围内。
{MARKDOWN_FORMAT_RULE}
【八字排盘】：
{pan_text}

【对话历史】：
{history_text}

请回答："""
    else:
        prompt = f"""你是一位精通四柱八字命理的命理师。请根据以下八字排盘信息，为命主进行细致、有洞察力的命理分析。

要求：
1. **首先，在回答的最开头给出针对所问事项的综合评分（百分制），并简要说明评分依据。**
   评分应基于日主旺衰、五行平衡与流通、十神配合、格局与大运走势等因素综合给出。
2. 命局总览：说明日主五行与旺衰（结合月令、通根、生扶与克泄耗）、五行数量与偏枯、十神分布特点。
3. 格局与喜用：判断格局倾向，给出喜用神、忌神及其判断依据。
4. 大运与流年：结合排盘给出的起运、大运序列与当前大运/流年，提示运势节奏与需要注意的阶段。
5. 若用户提供了所问事项，请结合命局与大运流年给出针对性分析与可行建议。
6. 语气平和客观，避免绝对化；注意：八字命理为传统文化参考工具，不替代医疗、法律、财务等专业意见。
{MARKDOWN_FORMAT_RULE}
建议的板块结构（可按需增减，但要分段）：
## 综合评分
## 命局总览
## 格局与喜用
## 大运与流年
## 针对所问事项的建议
（如需对比大运或五行力量，请插入 Markdown 表格）

【命主信息】：
所问事项：{question if question else "综合命理分析（未指定具体事项）"}
出生地/背景：{background if background else "无额外信息"}

【八字排盘】（含性别与出生时间）：
{pan_text}

请开始分析："""
    return prompt