"""
core/tarot/draw.py — 洗牌与抽卡逻辑

采用 Fisher-Yates 算法洗牌，随机源为 SystemRandom（os.urandom，密码学强度），
保证同一时刻连续抽牌也不会重复；每张牌 50% 概率正位、50% 概率逆位；
从 78 张全牌库中按牌阵抽取且互不重复。

牌阵均为数据驱动（SPREADS），新增牌阵只需在 SPREADS 中加一组位置定义。
"""
import random
from typing import List, Dict, Any

from .cards import build_all_cards

# 真随机源：普通 random 的梅森旋转对占卜场景已足够，但 SystemRandom（os.urandom）
# 更符合"抽牌"语义，且开销可忽略（仅 78 次调用）。
_RNG = random.SystemRandom()

# 默认牌阵（兼容旧接口的三牌阵：过去 / 现在 / 未来）
DEFAULT_SPREAD = "三牌阵（过去/现在/未来）"

# 牌阵定义：名称 -> [(位置名, 位置含义), ...]
SPREADS: Dict[str, List[tuple]] = {
    "三牌阵（过去/现在/未来）": [
        ("过去", "事情的起因、根源与已形成的影响"),
        ("现在", "当前处境、核心矛盾与自身状态"),
        ("未来", "发展趋势、可能结果与提示"),
    ],
    "单张指引": [
        ("指引", "当下最需要看见的核心讯息与建议"),
    ],
    "身心灵": [
        ("身", "身体、行动与现实层面"),
        ("心", "情绪、心理与内在状态"),
        ("灵", "精神、意义与更高指引"),
    ],
    "二选一": [
        ("现状", "当前处境与决策起点"),
        ("选项A", "选择 A 的发展与体现"),
        ("选项A结果", "选择 A 的可能结果"),
        ("选项B", "选择 B 的发展与体现"),
        ("选项B结果", "选择 B 的可能结果"),
    ],
    "凯尔特十字": [
        ("现状", "核心处境与当前状态"),
        ("挑战", "横跨其上的阻碍、挑战或对立力量"),
        ("根基", "事情的根源、潜意识或基础"),
        ("过去", "已经过去但仍影响现在的事"),
        ("目标", "意识层面的目标、理想或可达的最佳结果"),
        ("近期未来", "不久将出现的发展"),
        ("自我态度", "自我认知、态度与立场"),
        ("外界影响", "他人、环境对事情的影响"),
        ("希望与恐惧", "内心的期待与担忧"),
        ("结果", "综合以上后的最终结果与走向"),
    ],
}

# 兼容旧引用：三牌阵位置定义
SPREAD_POSITIONS = SPREADS[DEFAULT_SPREAD]

# 位置数上限（牌库 78 张，取 12 以内足够）
MAX_SPREAD_CARDS = 12

SUIT_CN = {"wands": "权杖", "cups": "圣杯", "swords": "宝剑", "pentacles": "星币"}
ELEMENT_CN = {"fire": "火", "water": "水", "air": "风", "earth": "土"}


def shuffle_deck() -> List[Dict[str, Any]]:
    """
    洗牌：使用 Fisher-Yates 算法随机排列 78 张牌。
    每张牌额外标记 is_reversed（True = 逆位）。
    """
    deck = build_all_cards()
    # Fisher-Yates 洗牌
    n = len(deck)
    for i in range(n - 1, 0, -1):
        j = _RNG.randint(0, i)
        deck[i], deck[j] = deck[j], deck[i]
    # 随机正逆位（50/50）
    for card in deck:
        card["is_reversed"] = _RNG.random() < 0.5
    return deck


def draw_spread(spread_name: str = DEFAULT_SPREAD) -> List[Dict[str, Any]]:
    """
    按指定牌阵抽牌（互不重复），返回有序列表。
    每张牌含 draw_index、position、position_meaning、spread。
    """
    positions = SPREADS.get(spread_name)
    if not positions:
        spread_name = DEFAULT_SPREAD
        positions = SPREADS[DEFAULT_SPREAD]
    if len(positions) > MAX_SPREAD_CARDS:
        positions = positions[:MAX_SPREAD_CARDS]
    deck = shuffle_deck()
    drawn = []
    for i, (pos, meaning) in enumerate(positions):
        card = deck.pop(0)
        card["draw_index"] = i
        card["position"] = pos
        card["position_meaning"] = meaning
        card["spread"] = spread_name
        drawn.append(card)
    return drawn


def draw_three_cards() -> List[Dict[str, Any]]:
    """三牌阵（过去 / 现在 / 未来）抽卡，保留旧接口"""
    return draw_spread(DEFAULT_SPREAD)


def summarize_drawn(drawn: List[Dict]) -> Dict[str, Any]:
    """
    牌阵结构统计（客观判据，供 LLM 参考）：
      大/小阿卡纳数量、小牌花色分布、四元素分布、正逆位数量。
    """
    total = len(drawn)
    major = sum(1 for c in drawn if c.get("is_major"))
    minor = total - major
    suits = {s: 0 for s in SUIT_CN}
    elements = {e: 0 for e in ELEMENT_CN}
    for c in drawn:
        if c.get("is_major"):
            continue
        if c.get("suit") in suits:
            suits[c["suit"]] += 1
        if c.get("element") in elements:
            elements[c["element"]] += 1
    reversed_n = sum(1 for c in drawn if c.get("is_reversed"))
    return {
        "total": total,
        "major": major,
        "minor": minor,
        "suits": suits,
        "elements": elements,
        "reversed": reversed_n,
        "upright": total - reversed_n,
    }


def format_stats(drawn: List[Dict]) -> str:
    """把牌阵统计格式化为文本（供提示词引用）"""
    if not drawn:
        return ""
    st = summarize_drawn(drawn)
    lines = ["**牌阵统计**（供解读参考）："]
    lines.append(f"- 牌数：{st['total']} 张｜大阿卡纳 {st['major']} 张、小阿卡纳 {st['minor']} 张")
    if st["minor"]:
        suit_txt = "、".join(f"{SUIT_CN[s]}{st['suits'][s]}" for s in SUIT_CN if st["suits"].get(s))
        elem_txt = "、".join(f"{ELEMENT_CN[e]}{st['elements'][e]}" for e in ELEMENT_CN if st["elements"].get(e))
        lines.append(f"- 小牌花色分布：{suit_txt}")
        lines.append(f"- 四元素分布（小牌）：{elem_txt}")
    lines.append(f"- 正逆位：正位 {st['upright']} 张、逆位 {st['reversed']} 张")
    if st["major"] and st["minor"] == 0 and st["total"] > 1:
        lines.append("- 全部为大阿卡纳：多指重大命运课题、阶段性转折，非日常琐事")
    return "\n".join(lines)


def format_drawn_cards(drawn: List[Dict]) -> str:
    """格式化抽卡结果，供渲染与 AI 提示词使用"""
    spread_name = drawn[0].get("spread") if drawn else ""
    lines = []
    title = f"**{spread_name}抽牌结果**" if spread_name else "**抽牌结果**"
    lines.append(f"{title}（韦特系 78 张全牌库随机抽取）")
    lines.append("")
    for card in drawn:
        idx = card.get("draw_index", 0)
        if card.get("position"):
            pos = card["position"]
        elif 0 <= idx < len(SPREAD_POSITIONS):
            pos = SPREAD_POSITIONS[idx][0]
        else:
            pos = f"第{idx + 1}张"
        pos_meaning = card.get("position_meaning", "")
        ori = "逆位" if card.get("is_reversed") else "正位"
        kw = card.get("keywords_r") if card.get("is_reversed") else card.get("keywords_u")
        meaning = card.get("meaning_r") if card.get("is_reversed") else card.get("meaning_u")
        head = f"- **{card.get('symbol', '')} {card.get('name_cn', '')}（{ori}）** — 位置：{pos}"
        if pos_meaning:
            head += f"（{pos_meaning}）"
        lines.append(head)
        lines.append(f"  关键词：{kw}")
        lines.append(f"  含义：{meaning}")
        if card.get("is_major"):
            lines.append("  备注：大阿卡纳，多指关键的命运课题或重要阶段")
    stats = format_stats(drawn)
    if stats:
        lines.append("")
        lines.append(stats)
    return "\n".join(lines)
