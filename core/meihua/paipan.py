"""
core/meihua/paipan.py - 排卦：构建本卦、变卦、互卦，计算体用
"""
from typing import Dict, List, Tuple
from .bagua import TRIGRAM_MAP, TRIGRAM_WUXING, get_gua_name, get_gua_ci
from .yaoci import get_yao_ci
import datetime

# 八卦的二进制（阳=1，阴=0，从下往上三位：低三位为下卦，高三位为上卦）
# 乾111, 兑110, 离101, 震100, 巽011, 坎010, 艮001, 坤000
_BIN_MAP = {
    1: [1, 1, 1],
    2: [1, 1, 0],
    3: [1, 0, 1],
    4: [1, 0, 0],
    5: [0, 1, 1],
    6: [0, 1, 0],
    7: [0, 0, 1],
    8: [0, 0, 0],
}

def _bin_to_trigram(bin_list):
    for num, b in _BIN_MAP.items():
        if b == bin_list:
            return num
    return None


def build_full_gua(upper_num: int, lower_num: int, moving_line: int,
                   dt: datetime.datetime = None) -> Dict:
    """
    输入上卦数、下卦数、动爻位置（1-6，从下往上），返回完整卦盘
    返回字典包含本卦、变卦、互卦、体用关系等
    dt: 起卦时间（用于月令卦气旺衰），默认当前时间
    """
    if dt is None:
        dt = datetime.datetime.now()

    # 本卦：上卦、下卦
    upper_info = TRIGRAM_MAP[upper_num]
    lower_info = TRIGRAM_MAP[lower_num]
    ben_name = get_gua_name(upper_info["name"], lower_info["name"])
    ben_gua = {
        "upper": upper_num,
        "upper_name": upper_info["name"],
        "upper_symbol": upper_info["symbol"],
        "upper_wuxing": upper_info["wuxing"],
        "lower": lower_num,
        "lower_name": lower_info["name"],
        "lower_symbol": lower_info["symbol"],
        "lower_wuxing": lower_info["wuxing"],
        "name": ben_name,
        "moving_line": moving_line,
        "gua_ci": get_gua_ci(ben_name),
        "yao_ci": get_yao_ci(ben_name, moving_line),  # 动爻爻辞
    }

    # 本卦六爻（从下往上）
    ben_lines = _BIN_MAP[lower_num] + _BIN_MAP[upper_num]
    # 变卦六爻：动爻阴阳互变
    bian_lines = ben_lines.copy()
    idx = moving_line - 1  # 转为0索引
    bian_lines[idx] = 1 - bian_lines[idx]  # 取反

    # 分离变卦上下卦
    bian_lower_num = _bin_to_trigram(bian_lines[0:3])
    bian_upper_num = _bin_to_trigram(bian_lines[3:6])
    if bian_lower_num is None or bian_upper_num is None:
        # 容错
        bian_lower_num = lower_num
        bian_upper_num = upper_num

    bian_upper_info = TRIGRAM_MAP[bian_upper_num]
    bian_lower_info = TRIGRAM_MAP[bian_lower_num]
    bian_gua = {
        "upper": bian_upper_num,
        "upper_name": bian_upper_info["name"],
        "lower": bian_lower_num,
        "lower_name": bian_lower_info["name"],
        "name": get_gua_name(bian_upper_info["name"], bian_lower_info["name"]),
        "gua_ci": get_gua_ci(get_gua_name(bian_upper_info["name"], bian_lower_info["name"])),
    }

    # 互卦：本卦 2、3、4 爻为下互，3、4、5 爻为上互（索引1-3、2-4）
    hu_lower_num = _bin_to_trigram(ben_lines[1:4])
    hu_upper_num = _bin_to_trigram(ben_lines[2:5])
    if hu_lower_num is None or hu_upper_num is None:
        # 容错
        hu_lower_num = lower_num
        hu_upper_num = upper_num
    hu_upper_info = TRIGRAM_MAP[hu_upper_num]
    hu_lower_info = TRIGRAM_MAP[hu_lower_num]
    hu_gua = {
        "upper": hu_upper_num,
        "upper_name": hu_upper_info["name"],
        "lower": hu_lower_num,
        "lower_name": hu_lower_info["name"],
        "name": get_gua_name(hu_upper_info["name"], hu_lower_info["name"]),
        "gua_ci": get_gua_ci(get_gua_name(hu_upper_info["name"], hu_lower_info["name"])),
    }

    # 体用：动爻所在之卦为用卦，另一卦为体卦
    # 动爻位置1-3在下卦，4-6在上卦
    if moving_line <= 3:
        ti_num = upper_num
        yong_num = lower_num
    else:
        ti_num = lower_num
        yong_num = upper_num

    ti_info = TRIGRAM_MAP[ti_num]
    yong_info = TRIGRAM_MAP[yong_num]
    ti_wuxing = ti_info["wuxing"]
    yong_wuxing = yong_info["wuxing"]
    # 五行相生: 金生水, 水生木, 木生火, 火生土, 土生金
    wuxing_sheng = {"金": "水", "水": "木", "木": "火", "火": "土", "土": "金"}
    # 五行相克: 木克土, 土克水, 水克火, 火克金, 金克木
    wuxing_ke = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}

    ti_sheng_yong = (wuxing_sheng.get(ti_wuxing) == yong_wuxing)
    yong_sheng_ti = (wuxing_sheng.get(yong_wuxing) == ti_wuxing)
    ti_ke_yong = (wuxing_ke.get(ti_wuxing) == yong_wuxing)
    yong_ke_ti = (wuxing_ke.get(yong_wuxing) == ti_wuxing)

    relation = ""
    if yong_sheng_ti:
        relation = "用生体（吉）"
    elif ti_sheng_yong:
        relation = "体生用（泄气，凶）"
    elif yong_ke_ti:
        relation = "用克体（凶）"
    elif ti_ke_yong:
        relation = "体克用（吉）"
    else:
        relation = "体用比和（吉）"

    # 月令五行旺衰（以起卦时刻的月建/节气月为准）
    ti_shi, yong_shi = _wuxing_wangshuai(ti_wuxing, yong_wuxing, dt)

    # 互卦、变卦与体卦的生克（互变参断：生体之卦多则吉、克体之卦多则凶）
    ti_sheng = {"金": "水", "水": "木", "木": "火", "火": "土", "土": "金"}
    ti_ke = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}

    def _relation_with_ti(wx: str) -> str:
        if wx == ti_wuxing:
            return "比和"
        if ti_sheng.get(ti_wuxing) == wx:
            return "体生之（泄体）"
        if ti_sheng.get(wx) == ti_wuxing:
            return "生体（吉）"
        if ti_ke.get(ti_wuxing) == wx:
            return "体克之"
        return "克体（凶）"

    hu_ti_relations = {
        "上互": _relation_with_ti(hu_upper_info["wuxing"]),
        "下互": _relation_with_ti(hu_lower_info["wuxing"]),
    }
    bian_ti_relations = {
        "变上": _relation_with_ti(bian_upper_info["wuxing"]),
        "变下": _relation_with_ti(bian_lower_info["wuxing"]),
    }

    return {
        "ben_gua": ben_gua,
        "bian_gua": bian_gua,
        "hu_gua": hu_gua,
        "ti_num": ti_num,
        "ti_name": ti_info["name"],
        "ti_wuxing": ti_wuxing,
        "yong_num": yong_num,
        "yong_name": yong_info["name"],
        "yong_wuxing": yong_wuxing,
        "relation": relation,
        "ti_shi": ti_shi,
        "yong_shi": yong_shi,
        "month": dt.month,
        "ben_lines": ben_lines,   # 六爻列表0-5
        "bian_lines": bian_lines,
        "hu_ti_relations": hu_ti_relations,
        "bian_ti_relations": bian_ti_relations,
        "duan_rule": _duan_rule_text(moving_line),
        "yingqi": _yingqi_candidates(ti_num, yong_num, moving_line, ti_shi, yong_shi),
    }


def _duan_rule_text(moving_line: int) -> str:
    """《周易本义》变占法说明（本程序起卦恒为一爻动）"""
    return (f"按《周易本义》变占法：本卦第{moving_line}爻独动（一爻变），"
            "以本卦动爻爻辞为主断，并参看本卦卦辞与变卦卦辞。")


def _yingqi_candidates(ti_num: int, yong_num: int, moving_line: int,
                       ti_shi: str, yong_shi: str) -> Dict[str, str]:
    """
    应期粗略候选（仅供参考，具体应期由 LLM 结合卦象综合判断）：
      - 动爻位置：初/二/三爻偏近（日、旬计），四/五/上爻偏远（月、年计）
      - 卦数：先天八卦数（乾1兑2离3震4巽5坎6艮7坤8），体数/用数可作日、月、年之数
      - 旺衰：体卦旺相则应速，休囚死则应迟
    """
    if moving_line <= 3:
        moving = f"动爻在第{moving_line}爻（下卦/内卦），应期偏近，可按日、旬计"
        speed = "偏近"
    else:
        moving = f"动爻在第{moving_line}爻（上卦/外卦），应期偏远，可按月、年计"
        speed = "偏远"
    lo, hi = min(ti_num, yong_num), max(ti_num, yong_num)
    numbers = (f"体卦数{ti_num}、用卦数{yong_num}（先天八卦数），"
               f"可参考 {lo} 或 {hi} 之数（日/月/年）为应期候选")
    prosperity = f"体：{ti_shi}；用：{yong_shi}（体旺则应速，体衰则应迟）"
    return {
        "moving": moving,
        "numbers": numbers,
        "prosperity": prosperity,
        "summary": f"粗略参考：应期{speed}，候选数字 {lo} 或 {hi}；{prosperity}",
    }


# 月令旺衰等公共五行工具统一放在 core.wuxing（奇门用神旺衰也复用）
from core.wuxing import (
    DIZHI_WUXING as _DIZHI_WUXING,
    MONTH_WUXING_APPROX as _MONTH_WUXING_APPROX,
    WUXING_SHENG,
    month_wuxing as _month_wuxing,
    wangshuai as _single_wangshuai,
)


def _wuxing_wangshuai(ti_wx: str, yong_wx: str, dt: datetime.datetime):
    """依据月令返回 (体卦旺衰说明, 用卦旺衰说明)"""
    owner = _month_wuxing(dt)
    ti = _single_wangshuai(ti_wx, owner)
    yo = _single_wangshuai(yong_wx, owner)
    return f"{ti_wx}卦{ti}", f"{yong_wx}卦{yo}"