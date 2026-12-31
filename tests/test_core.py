"""
tests/test_core.py — 核心算法回归测试（仅依赖标准库 unittest + 项目运行依赖）

运行方式（在项目根目录）：
    .venv\\Scripts\\python.exe -m unittest discover -s tests -v
覆盖：奇门定局/排盘不变量/四害、梅花起卦/卦象/旺衰、塔罗抽卡、LLM 流式容错与提示词。
"""
import datetime
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.archive import (
    build_archive, save_archive, read_archive, list_archives,
    default_filename, md_to_html,
)

from core.qimen.calendar import solar_terms_covering, find_ju_and_dun
from core.qimen.paipan import pai_pan
from core.qimen.geju import SHI_GAN_KE_YING, _check_wubuyu
from core.meihua.qigua import qigua_by_time, qigua_by_number
from core.meihua.paipan import build_full_gua, _single_wangshuai
from core.meihua.yaoci import YAO_CI, get_yao_ci
from core.tarot.cards import build_all_cards
from core.tarot.draw import draw_three_cards, draw_spread, SPREADS, summarize_drawn, format_drawn_cards
from core.liuren.xiaoliuren import qike_by_numbers, qike_by_time, count_to_index, LIU_GONG
from core.bazi.bazi import paipan as bazi_paipan
from core.bazi.render import format_bazi_result as render_bazi_result
from core.cities import CITY_RECORDS, city_names, resolve_city, normalize
from core.solar_time import (
    equation_of_time, true_solar_time, describe_true_solar, in_china_dst,
    longitude_correction,
)
from core.llm.analyzer import _extra_body_for, _stream_chat, EMPTY_REPLY_HINT
from core.llm.prompt_templates import (
    format_qimen_result, build_qimen_prompt, build_meihua_prompt,
    format_meihua_result, format_liuren_result, build_liuren_prompt,
    format_bazi_result, build_bazi_prompt, build_tarot_prompt,
)


# ---------- 奇门遁甲 ----------
class TestQimen(unittest.TestCase):
    def test_ding_ju_case(self):
        """2024-06-21 10:00：夏至后、丙辰日癸巳时 → 阴遁三局 中元"""
        dt = datetime.datetime(2024, 6, 21, 10, 0)
        dun, ju, jq, yuan = find_ju_and_dun(dt, solar_terms_covering(dt))
        self.assertEqual((dun, ju, jq, yuan), ("阴遁", 3, "夏至", "中元"))
        r = pai_pan(dt, "测试", "北京")
        self.assertEqual((r["day_gz"], r["hour_gz"]), ("丙辰", "癸巳"))

    def test_jiazi_tianpan_equals_dipan(self):
        """甲子时值符归位：天盘必须等于地盘（阳遁一局特例）"""
        dt = datetime.datetime(2024, 1, 1, 0, 0)
        r = pai_pan(dt, "", "")
        self.assertEqual((r["dun_type"], r["ju"]), ("阳遁", 1))
        self.assertEqual((r["day_gz"], r["hour_gz"]), ("甲子", "甲子"))
        for info in r["pan_info"]:
            self.assertEqual(info["tian_pan"], info["di_pan"], msg=info)
        gong1 = next(i for i in r["pan_info"] if i["gong"] == 1)
        self.assertEqual(gong1["star"], "天蓬")
        self.assertEqual(gong1["door"], "休门")

    def test_pan_invariants(self):
        """九星九宫各一、八门/八神在八宫各一、四害标签结构正确"""
        dt = datetime.datetime(2024, 6, 21, 10, 0)
        r = pai_pan(dt, "", "")
        infos = r["pan_info"]
        self.assertEqual(sorted(i["gong"] for i in infos), [1, 2, 3, 4, 5, 6, 7, 8, 9])
        self.assertEqual(len({i["star"] for i in infos}), 9)
        outer = [i for i in infos if i["gong"] != 5]
        self.assertEqual(len({i["door"] for i in outer}), 8)
        self.assertEqual(len({i["shen"] for i in outer}), 8)
        for info in infos:
            for key in ("kongwang", "jixing", "rumu", "menpo", "maxing"):
                self.assertIn(key, info)
                self.assertIsInstance(info[key], bool)

    def test_kongwang_and_maxing(self):
        """癸巳时（甲申旬）：空亡午未 → 离9/坤2；巳酉丑马在亥 → 乾6"""
        dt = datetime.datetime(2024, 6, 21, 10, 0)
        r = pai_pan(dt, "", "")
        self.assertEqual(sorted(r["kongwang_gong"]), [2, 9])
        self.assertEqual(r["maxing_gong"], [6])
        self.assertEqual(r["maxing_dizhi"], "亥")

    def test_format_result(self):
        dt = datetime.datetime(2024, 6, 21, 10, 0)
        text = format_qimen_result(pai_pan(dt, "求财", "北京"))
        self.assertIn("四害", text)
        self.assertIn("坎1宫", text)
        self.assertIn("乾6宫", text)

    def test_prompt_contains_matter_and_scoring(self):
        p = build_qimen_prompt("盘面文本", "面试", "北京")
        self.assertIn("面试", p)
        self.assertIn("综合评分", p)
        p2 = build_qimen_prompt("盘面文本", "面试", "北京", is_followup=True,
                                chat_history=[{"role": "user", "content": "追问一下"}])
        self.assertIn("追问一下", p2)


# ---------- 梅花易数 ----------
class TestMeihua(unittest.TestCase):
    def test_time_qigua_known_date(self):
        """2024-02-10 12:00（甲辰年正月初一午时）：年支5+月1+日1=7 → 艮7/坎6/动2"""
        upper, lower, moving = qigua_by_time(datetime.datetime(2024, 2, 10, 12, 0))
        self.assertEqual((upper, lower, moving), (7, 6, 2))

    def test_number_qigua(self):
        self.assertEqual(qigua_by_number(9, 10, 7), (1, 2, 1))
        self.assertEqual(qigua_by_number(8, 8, 6), (8, 8, 6))

    def test_full_gua(self):
        """上坤下坎 → 地水师；二爻动 → 变坤为地；互卦地雷复；体坤克用坎（吉）"""
        g = build_full_gua(8, 6, 2, dt=datetime.datetime(2024, 2, 10, 12, 0))
        self.assertEqual(g["ben_gua"]["name"], "地水师")
        self.assertEqual(g["bian_gua"]["name"], "坤为地")
        self.assertEqual(g["hu_gua"]["name"], "地雷复")
        self.assertEqual(g["ben_lines"], [0, 1, 0, 0, 0, 0])
        self.assertEqual(g["bian_lines"], [0, 0, 0, 0, 0, 0])
        self.assertEqual((g["ti_name"], g["yong_name"]), ("坤", "坎"))
        self.assertEqual(g["relation"], "体克用（吉）")
        self.assertEqual(g["hu_ti_relations"], {"上互": "比和", "下互": "克体（凶）"})
        self.assertEqual(g["bian_ti_relations"], {"变上": "比和", "变下": "比和"})

    def test_wangshuai(self):
        """月令为木：木旺、火相、水休、金囚、土死"""
        self.assertEqual(_single_wangshuai("木", "木"), "当令（旺）")
        self.assertEqual(_single_wangshuai("火", "木"), "受月令生（相）")
        self.assertEqual(_single_wangshuai("水", "木"), "生月令（休）")
        self.assertEqual(_single_wangshuai("金", "木"), "克月令（囚）")
        self.assertEqual(_single_wangshuai("土", "木"), "受月令克（死）")

    def test_meihua_prompt(self):
        g = build_full_gua(8, 6, 2, dt=datetime.datetime(2024, 2, 10, 12, 0))
        p = build_meihua_prompt("卦象文本", "考试", "考研")
        self.assertIn("考试", p)
        self.assertIn("综合评分", p)


# ---------- 塔罗牌 ----------
class TestTarot(unittest.TestCase):
    def test_deck(self):
        deck = build_all_cards()
        self.assertEqual(len(deck), 78)
        self.assertEqual(len({c["id"] for c in deck}), 78)

    def test_draw_three(self):
        for _ in range(20):
            drawn = draw_three_cards()
            self.assertEqual(len(drawn), 3)
            self.assertEqual(len({c["id"] for c in drawn}), 3)
            self.assertEqual([c["position"] for c in drawn], ["过去", "现在", "未来"])
            for c in drawn:
                self.assertIsInstance(c["is_reversed"], bool)


# ---------- LLM 层 ----------
class _Delta:
    def __init__(self, content="", reasoning=None):
        self.content = content
        if reasoning is not None:
            self.reasoning_content = reasoning


class _Chunk:
    def __init__(self, delta):
        self.choices = [type("Choice", (), {"delta": delta})()]


class _FakeCompletions:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        r = self.responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


class _FakeClient:
    def __init__(self, responses):
        self.chat = type("Chat", (), {})()
        self.chat.completions = _FakeCompletions(responses)


def _gen_raise():
    yield _Chunk(_Delta("你好"))
    raise RuntimeError("boom")


def _gen_content(text):
    yield _Chunk(_Delta(text))


def _gen_reasoning_only():
    yield _Chunk(_Delta("", reasoning="思考中..."))


class TestLLM(unittest.TestCase):
    def test_extra_body_for(self):
        self.assertEqual(_extra_body_for("deepseek-v4-flash"), {"reasoning_effort": "none"})
        self.assertIsNone(_extra_body_for("deepseek-reasoner"))
        self.assertIsNone(_extra_body_for("gpt-4o"))

    def test_partial_error_does_not_duplicate(self):
        """已输出部分正文后中途异常：不重试、不重复输出，追加中断提示"""
        client = _FakeClient([_gen_raise(), _gen_content("不应该出现")])
        out = list(_stream_chat(client, "gpt-4o", [], {"max_tokens": 100}))
        self.assertEqual(len(out), 2)
        self.assertEqual(out[0], "你好")
        self.assertIn("输出中断", out[1])
        self.assertEqual(len(client.chat.completions.calls), 1)

    def test_retry_when_only_reasoning(self):
        """首轮仅有思考无正文 → 自动换参数重试，最终只输出正文"""
        client = _FakeClient([_gen_reasoning_only(), _gen_content("正文")])
        out = list(_stream_chat(client, "deepseek-v4-flash", [], {"max_tokens": 100}))
        self.assertEqual(out, ["正文"])
        self.assertEqual(len(client.chat.completions.calls), 2)
        self.assertIn("extra_body", client.chat.completions.calls[0])

    def test_empty_reply_hint(self):
        client = _FakeClient([_gen_reasoning_only(), _gen_reasoning_only()])
        out = list(_stream_chat(client, "deepseek-v4-flash", [], {"max_tokens": 100}))
        self.assertEqual(out, [EMPTY_REPLY_HINT])


# ---------- 奇门增强：用神与格局 ----------
class TestQimenEnhance(unittest.TestCase):
    def _pan(self, matter=""):
        return pai_pan(datetime.datetime(2024, 6, 21, 10, 0), matter, "北京")

    def test_yongshen_common_and_wealth(self):
        r = self._pan("求财")
        targets = [e["target"] for e in r["yongshen"]]
        for t in ("日干", "时干", "戊", "生门"):
            self.assertIn(t, targets)
        # 戊：天盘落离9宫、地盘落震3宫（底盘比对）
        wu = {(e["gong"], e["pan"]) for e in r["yongshen"] if e["target"] == "戊"}
        self.assertEqual(wu, {(9, "天盘"), (3, "地盘")})

    def test_yongshen_marriage_topic(self):
        r = self._pan("感情复合")
        targets = [e["target"] for e in r["yongshen"]]
        for t in ("乙", "庚", "六合"):
            self.assertIn(t, targets)

    def test_yongshen_fields(self):
        for e in self._pan("面试").get("yongshen", []):
            for key in ("gong", "gong_name", "state", "tags", "wangshuai", "topic"):
                self.assertIn(key, e)
            self.assertTrue(1 <= e["gong"] <= 9)

    def test_geju_table_complete(self):
        self.assertEqual(len(SHI_GAN_KE_YING), 81)
        self.assertEqual(SHI_GAN_KE_YING[("戊", "丙")]["name"], "青龙返首")
        self.assertEqual(SHI_GAN_KE_YING[("丙", "戊")]["name"], "飞鸟跌穴")

    def test_geju_detection(self):
        r = self._pan("")
        names = [g["name"] for g in r["geju"]]
        self.assertIn("大格", names)      # 兑7宫 庚加癸
        self.assertIn("青龙折足", names)  # 离9宫 戊加辛
        for g in r["geju"]:
            self.assertIn(g["kind"], ("吉", "凶", "平"))

    def test_fuyin_detected(self):
        r = pai_pan(datetime.datetime(2024, 1, 1, 0, 0), "", "")
        fuyin = [g for g in r["geju"] if g["name"] == "伏吟"]
        self.assertEqual(len(fuyin), 1)
        self.assertIn("九星伏吟", fuyin[0]["detail"])
        self.assertIn("八门伏吟", fuyin[0]["detail"])

    def test_wubuyu(self):
        self.assertIsNotNone(_check_wubuyu("甲子", "庚午"))   # 庚金克甲木、同为阳
        self.assertIsNone(_check_wubuyu("乙丑", "庚午"))      # 阴阳不同性不成立

    def test_format_contains_yongshen_geju(self):
        text = format_qimen_result(self._pan("面试"))
        self.assertIn("用神定位", text)
        self.assertIn("格局提示", text)
        self.assertIn("大格", text)
        self.assertIn("日干", text)


# ---------- 梅花增强：爻辞/断卦法/应期 ----------
class TestMeihuaEnhance(unittest.TestCase):
    def test_all_64_gua_have_6_yao(self):
        self.assertEqual(len(YAO_CI), 64)
        for name, lines in YAO_CI.items():
            self.assertEqual(len(lines), 6, msg=name)
            for line in lines:
                self.assertTrue(line.strip(), msg=name)
        self.assertEqual(get_yao_ci("乾为天", 1), "初九：潜龙勿用。")

    def test_yao_ci_duan_rule_yingqi(self):
        g = build_full_gua(8, 6, 2, dt=datetime.datetime(2024, 2, 10, 12, 0))
        self.assertEqual(g["ben_gua"]["yao_ci"], "九二：在师中，吉无咎，王三锡命。")
        self.assertIn("周易本义", g["duan_rule"])
        yq = g["yingqi"]
        self.assertIn("偏近", yq["moving"])       # 第2爻在内卦
        self.assertIn("体卦数8", yq["numbers"])
        self.assertIn("受月令克", yq["prosperity"])
        # 动爻在上卦时应期偏远
        g2 = build_full_gua(8, 6, 5, dt=datetime.datetime(2024, 2, 10, 12, 0))
        self.assertIn("偏远", g2["yingqi"]["moving"])

    def test_format_contains_new_sections(self):
        g = build_full_gua(8, 6, 2, dt=datetime.datetime(2024, 2, 10, 12, 0))
        text = format_meihua_result(g)
        self.assertIn("动爻爻辞", text)
        self.assertIn("互卦卦辞", text)
        self.assertIn("断卦法", text)
        self.assertIn("应期参考", text)


# ---------- 塔罗增强：多牌阵与统计 ----------
class TestTarotEnhance(unittest.TestCase):
    def test_all_spreads(self):
        expected = {"三牌阵（过去/现在/未来）": 3, "单张指引": 1, "身心灵": 3,
                    "二选一": 5, "凯尔特十字": 10}
        for name, count in expected.items():
            drawn = draw_spread(name)
            self.assertEqual(len(drawn), count, msg=name)
            self.assertEqual(len({c["id"] for c in drawn}), count, msg=name)
            self.assertEqual([c["position"] for c in drawn],
                             [p[0] for p in SPREADS[name]])
            self.assertTrue(all(c["spread"] == name for c in drawn))

    def test_unknown_spread_falls_back(self):
        drawn = draw_spread("不存在的牌阵")
        self.assertEqual(len(drawn), 3)
        self.assertEqual(drawn[0]["spread"], "三牌阵（过去/现在/未来）")

    def test_stats(self):
        drawn = draw_spread("凯尔特十字")
        st = summarize_drawn(drawn)
        self.assertEqual(st["total"], 10)
        self.assertEqual(st["major"] + st["minor"], 10)
        self.assertEqual(sum(st["suits"].values()), st["minor"])
        self.assertEqual(st["reversed"] + st["upright"], 10)
        self.assertEqual(sum(st["elements"].values()), st["minor"])

    def test_format_and_prompt(self):
        text = format_drawn_cards(draw_spread("二选一"))
        self.assertIn("二选一抽牌结果", text)
        self.assertIn("牌阵统计", text)
        self.assertIn("大阿卡纳", text)
        p = build_tarot_prompt("牌阵文本", "要不要换工作", "")
        self.assertIn("要不要换工作", p)
        self.assertIn("综合评分", p)


# ---------- 小六壬 ----------
class TestLiuren(unittest.TestCase):
    def test_count_formula(self):
        for a in (1, 2, 4, 12, 30):
            for b in (1, 9, 12, 25):
                for c in (1, 6, 9, 12):
                    self.assertEqual(count_to_index(a, b, c), (a + b + c - 3) % 6)

    def test_qike_by_numbers(self):
        self.assertEqual(qike_by_numbers(4, 12, 9)["name"], "小吉")  # 文档示例
        self.assertEqual(qike_by_numbers(1, 1, 1)["name"], "大安")
        self.assertEqual(qike_by_numbers(2, 1, 1)["name"], "留连")
        self.assertEqual(qike_by_numbers(6, 6, 6)["name"], "赤口")

    def test_qike_by_time(self):
        # 2026-06-15 15:30 → 农历五月初一 申时（9）：5+1+9-3=12 → 大安
        r = qike_by_time(datetime.datetime(2026, 6, 15, 15, 30))
        self.assertEqual((r["counts"]["month"], r["counts"]["day"], r["counts"]["hour"]),
                         (5, 1, 9))
        self.assertEqual(r["name"], "大安")
        self.assertIn("申时", r["hour_zhi"])

    def test_gong_data(self):
        self.assertEqual(len(LIU_GONG), 6)
        for g in LIU_GONG:
            for key in ("name", "wuxing", "shen", "direction", "luck",
                        "numbers", "keywords", "summary", "poem"):
                self.assertTrue(g.get(key), msg=(g["name"], key))

    def test_format_and_prompt(self):
        r = qike_by_numbers(4, 12, 9)
        text = format_liuren_result(r)
        self.assertIn("小吉", text)
        self.assertIn("落宫", text)
        self.assertIn("传统歌诀", text)
        p = build_liuren_prompt(text, "这次面试", "")
        self.assertIn("这次面试", p)
        self.assertIn("综合评分", p)


# ---------- 八字四柱 ----------
class TestBazi(unittest.TestCase):
    def setUp(self):
        self.r = bazi_paipan(datetime.datetime(1995, 8, 15, 10, 30), "男")

    def test_pillars(self):
        p = self.r["pillars"]
        self.assertEqual([p[k]["ganzhi"] for k in ("year", "month", "day", "time")],
                         ["乙亥", "甲申", "戊寅", "丁巳"])
        self.assertEqual(p["year"]["shishen_gan"], "正官")
        self.assertEqual(p["day"]["shishen_gan"], "日主")
        self.assertEqual(p["year"]["nayin"], "山头火")
        self.assertEqual(p["year"]["dishi"], "绝")

    def test_day_master_and_month_ling(self):
        self.assertEqual(self.r["day_master"], {"gan": "戊", "zhi": "寅", "wuxing": "土"})
        self.assertEqual(self.r["month_ling"]["zhi"], "申")
        self.assertEqual(self.r["month_ling"]["wuxiang"], "生月令（休）")

    def test_wuxing_counts(self):
        self.assertEqual(sum(self.r["wuxing_count"].values()), 8)
        self.assertGreater(sum(self.r["wuxing_hide_count"].values()), 8)
        self.assertNotIn("日主", self.r["shishen_count"])

    def test_dayun_and_gender(self):
        dy = self.r["dayun"]["list"]
        self.assertTrue(dy)
        self.assertEqual((dy[0]["ganzhi"], dy[0]["start_age"]), ("癸未", 3))
        female = bazi_paipan(datetime.datetime(1995, 8, 15, 10, 30), "女")
        self.assertEqual(female["dayun"]["list"][0]["ganzhi"], "乙酉")

    def test_format_and_prompt(self):
        text = render_bazi_result(self.r)
        for kw in ("四柱八字", "年柱：乙亥", "大运", "当前流年", "日主"):
            self.assertIn(kw, text)
        self.assertIn("乙亥", format_bazi_result(self.r))
        p = build_bazi_prompt(text, "今年运势", "北京")
        self.assertIn("今年运势", p)
        self.assertIn("综合评分", p)
        self.assertIn("喜用", p)


# ---------- 五术数分析链路（离线 mock LLM） ----------
class TestAnalyzerDispatch(unittest.TestCase):
    """用假 OpenAI 客户端验证五种术数从排盘数据到流式输出的完整链路"""

    def _run(self, fn, *args):
        from unittest import mock
        import core.llm.analyzer as analyzer
        fake_client = _FakeClient([_gen_content("正文")])
        with mock.patch.object(analyzer, "OpenAI", return_value=fake_client):
            out = list(fn(*args, api_key="test-key", base_url="http://localhost",
                          model="gpt-4o"))
        self.assertEqual(out, ["正文"])
        # 确认请求里带着用户所问事项
        user_msg = fake_client.chat.completions.calls[0]["messages"][1]["content"]
        self.assertTrue(user_msg)

    def test_all_five_streams(self):
        from core.llm.analyzer import (
            analyze_qimen_stream, analyze_meihua_stream, analyze_tarot_stream,
            analyze_liuren_stream, analyze_bazi_stream,
        )
        self._run(analyze_qimen_stream, pai_pan(datetime.datetime(2024, 6, 21, 10, 0), "面试", "北京"), "面试", "北京")
        self._run(analyze_meihua_stream, build_full_gua(8, 6, 2), "考试", "外应：听见鸟叫")
        self._run(analyze_tarot_stream, draw_spread("二选一"), "要不要换工作", "")
        self._run(analyze_liuren_stream, qike_by_numbers(4, 12, 9), "面试", "")
        self._run(analyze_bazi_stream, bazi_paipan(datetime.datetime(1995, 8, 15, 10, 30), "男"), "今年运势", "北京")


# ---------- 真太阳时与城市经度 ----------
class TestSolarTime(unittest.TestCase):
    PROVINCE_KINDS = ("直辖市", "省会", "首府", "特别行政区")

    def test_city_table(self):
        self.assertEqual(len(CITY_RECORDS), 54)
        self.assertEqual(len(city_names()), 54)
        self.assertEqual(len(set(city_names())), 54)
        centers = [r for r in CITY_RECORDS if r["kind"] in self.PROVINCE_KINDS]
        self.assertEqual(len(centers), 34)  # 4 直辖市 + 23 省会 + 5 首府 + 2 特区
        for r in CITY_RECORDS:
            self.assertTrue(70.0 <= r["lon"] <= 140.0, msg=r["name"])
            self.assertTrue(3.0 <= r["lat"] <= 54.0, msg=r["name"])
        by_name = {r["name"]: r for r in CITY_RECORDS}
        for name in ("北京", "上海", "天津", "重庆", "香港", "澳门", "台北"):
            self.assertIn(name, by_name)
        self.assertFalse(by_name["香港"]["dst"])
        self.assertFalse(by_name["澳门"]["dst"])
        self.assertFalse(by_name["台北"]["dst"])
        self.assertTrue(by_name["成都"]["dst"])

    def test_normalize_and_resolve(self):
        self.assertEqual(normalize(" 北京市 "), "北京")
        self.assertEqual(normalize("香港特别行政区"), "香港")
        self.assertEqual(normalize("广西壮族自治区"), "广西壮族")

        def res(text):
            r = resolve_city(text)
            return None if r is None else (r["record"]["name"], r["approx"], r["matched_by"])

        self.assertEqual(res("成都"), ("成都", False, "exact"))
        self.assertEqual(res("北京市"), ("北京", False, "exact"))
        self.assertEqual(res("乌市"), ("乌鲁木齐", False, "exact"))
        self.assertEqual(res("四川"), ("成都", True, "province"))
        self.assertEqual(res("四川省"), ("成都", True, "province"))
        self.assertEqual(res("广西壮族自治区"), ("南宁", True, "province"))
        self.assertEqual(res("我在成都"), ("成都", False, "contains"))
        self.assertEqual(res("香港特别行政区"), ("香港", False, "exact"))
        self.assertEqual(res("乌鲁木奇"), ("乌鲁木齐", True, "fuzzy"))
        self.assertIsNone(res("乱写的东西"))
        self.assertIsNone(res(""))

    def test_equation_of_time(self):
        # 2 月中旬约 -14 分，11 月初约 +16 分，4/6/9 月接近 0
        self.assertAlmostEqual(equation_of_time(datetime.datetime(2024, 2, 11, 12)), -14.2, delta=1.5)
        self.assertAlmostEqual(equation_of_time(datetime.datetime(2024, 11, 3, 12)), 16.3, delta=1.5)
        self.assertAlmostEqual(equation_of_time(datetime.datetime(2024, 4, 15, 12)), 0.0, delta=2.0)
        self.assertAlmostEqual(equation_of_time(datetime.datetime(2024, 6, 13, 12)), 0.0, delta=2.0)
        self.assertAlmostEqual(equation_of_time(datetime.datetime(2024, 9, 1, 12)), 0.0, delta=2.0)

    def test_longitude_correction(self):
        self.assertAlmostEqual(longitude_correction(120.0), 0.0)
        self.assertAlmostEqual(longitude_correction(135.0), 60.0)
        self.assertAlmostEqual(longitude_correction(116.41), -14.36, places=2)

    def test_true_solar_time(self):
        dt = datetime.datetime(1995, 8, 15, 10, 30)
        eot = equation_of_time(dt)
        info = true_solar_time(dt, 116.41)
        self.assertFalse(info["dst_applied"])
        self.assertAlmostEqual(info["total_minutes"], -14.36 + eot, places=3)
        # 120°E 只有均时差
        self.assertAlmostEqual(true_solar_time(dt, 120.0)["total_minutes"], eot, places=3)
        # 135°E = +60 分 + 均时差
        self.assertAlmostEqual(true_solar_time(dt, 135.0)["total_minutes"], 60.0 + eot, places=3)
        # 校正结果为分钟级整数秒
        self.assertEqual(info["corrected"].second, 0)
        self.assertEqual(info["corrected"].microsecond, 0)
        # 成都 13:00 应校正到 12 点前（未时→午时）
        dt_cd = datetime.datetime(1995, 8, 15, 13, 0)
        info_cd = true_solar_time(dt_cd, 104.07)
        self.assertEqual(info_cd["corrected"].hour, 11)

    def test_dst(self):
        self.assertTrue(in_china_dst(datetime.datetime(1990, 7, 1)))
        self.assertFalse(in_china_dst(datetime.datetime(1995, 7, 1)))
        self.assertFalse(in_china_dst(datetime.datetime(1986, 5, 3)))
        self.assertTrue(in_china_dst(datetime.datetime(1986, 5, 4)))
        dt = datetime.datetime(1990, 7, 1, 12, 0)
        info = true_solar_time(dt, 104.07)
        self.assertTrue(info["dst_applied"])
        self.assertAlmostEqual(info["dst_minutes"], -60.0)
        self.assertTrue(9 <= info["corrected"].hour <= 10)  # 12:00 - 60 - 63.7 - 3.5 ≈ 09:53
        # 港澳台不适用大陆夏令时
        info_hk = true_solar_time(dt, 114.17, dst_zone=False)
        self.assertFalse(info_hk["dst_applied"])
        # 关掉夏令时处理
        info_no = true_solar_time(dt, 104.07, apply_dst=False)
        self.assertFalse(info_no["dst_applied"])

    def test_longitude_range(self):
        with self.assertRaises(ValueError):
            true_solar_time(datetime.datetime(2024, 1, 1, 12), 50.0)
        with self.assertRaises(ValueError):
            true_solar_time(datetime.datetime(2024, 1, 1, 12), 160.0)

    def test_describe(self):
        info = true_solar_time(datetime.datetime(1990, 7, 1, 12, 0), 104.07)
        text = describe_true_solar(info, {"name": "成都"})
        for kw in ("成都 104.07°E", "经度项", "均时差", "夏令时", "校正后 1990-07-01 09:53"):
            self.assertIn(kw, text)
        text2 = describe_true_solar(info, {"name": "成都"}, approx=True)
        self.assertIn("近似地点", text2)

    def test_true_solar_changes_bazi_hour_pillar(self):
        """成都钟表 13:00（未时）按真太阳时约 11:56（午时），时柱应改变"""
        dt = datetime.datetime(1995, 8, 15, 13, 0)
        info = true_solar_time(dt, 104.07)
        self.assertEqual(info["corrected"].hour, 11)
        r_raw = bazi_paipan(dt, "男")
        r_solar = bazi_paipan(info["corrected"], "男")
        self.assertNotEqual(r_raw["pillars"]["time"]["ganzhi"],
                            r_solar["pillars"]["time"]["ganzhi"])

    def test_bazi_render_solar_note(self):
        dt = datetime.datetime(1995, 8, 15, 13, 0)
        info = true_solar_time(dt, 104.07)
        res = bazi_paipan(info["corrected"], "男")
        res["input_datetime"] = dt.strftime("%Y-%m-%d %H:%M")
        res["birthplace"] = "成都"
        res["solar_note"] = describe_true_solar(info, {"name": "成都"})
        text = render_bazi_result(res)
        self.assertIn("**输入钟表时间**：1995-08-15 13:00", text)
        self.assertIn("**出生地**：成都", text)
        self.assertIn("**时间基准**：真太阳时校正", text)


class TestSolarIntegration(unittest.TestCase):
    """真太阳时接入奇门/梅花/小六壬后的时间敏感性与盘面说明"""

    def setUp(self):
        self.dt = datetime.datetime(1995, 8, 15, 13, 0)   # 成都钟表 13:00（未时）
        self.info = true_solar_time(self.dt, 104.07)      # → 11:51（午时）
        self.note = describe_true_solar(self.info, {"name": "成都"})

    def test_qimen_time_changes_hour_pillar(self):
        raw = pai_pan(self.dt, "求财", "成都")
        corr = pai_pan(self.info["corrected"], "求财", "成都")
        self.assertEqual(raw["hour_gz"], "己未")
        self.assertEqual(corr["hour_gz"], "戊午")
        corr["solar_note"] = self.note
        corr["input_datetime"] = self.dt.strftime("%Y-%m-%d %H:%M")
        text = format_qimen_result(corr)
        self.assertIn("**时间基准**：真太阳时校正", text)
        self.assertIn("**输入钟表时间**：1995-08-15 13:00", text)

    def test_meihua_time_qigua_changes(self):
        self.assertNotEqual(qigua_by_time(self.dt), qigua_by_time(self.info["corrected"]))
        g = build_full_gua(*qigua_by_time(self.info["corrected"]), dt=self.info["corrected"])
        g["solar_note"] = self.note
        text = format_meihua_result(g)
        self.assertIn("时间基准：真太阳时校正", text)

    def test_liuren_time_changes_gong(self):
        raw = qike_by_time(self.dt)
        corr = qike_by_time(self.info["corrected"])
        self.assertEqual(raw["name"], "速喜")
        self.assertEqual(corr["name"], "留连")
        corr["solar_note"] = self.note
        corr["input_datetime"] = self.dt.strftime("%Y-%m-%d %H:%M")
        text = format_liuren_result(corr)
        self.assertIn("**时间基准**：真太阳时校正", text)
        self.assertIn("**输入钟表时间**：1995-08-15 13:00", text)


# ---------- 本地存档（HTML + 内嵌 JSON） ----------
class TestArchive(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="mystic_archive_")
        self.dir = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def _samples(self):
        dt = datetime.datetime(1995, 8, 15, 10, 30)
        return {
            "qimen": pai_pan(datetime.datetime(2024, 6, 21, 10, 0), "面试", "北京"),
            "meihua": build_full_gua(8, 6, 2, dt=datetime.datetime(2024, 2, 10, 12, 0)),
            "tarot": draw_spread("二选一"),
            "liuren": qike_by_numbers(4, 12, 9),
            "bazi": bazi_paipan(dt, "男"),
        }

    def test_roundtrip_all_methods(self):
        chat = [
            {"role": "assistant", "content": "## 综合评分\n**82 分**\n\n- 要点一\n\n| 项 | 值 |\n| --- | --- |\n| 宫 | 吉 |"},
            {"role": "user", "content": "那应期呢？"},
            {"role": "assistant", "content": "约在 **申日**。"},
        ]
        for method, result in self._samples().items():
            data = build_archive(method, result, chat, question="测试事项", background="背景")
            path = save_archive(data, directory=self.dir)
            self.assertEqual(path.suffix, ".html")
            self.assertTrue(path.exists())
            loaded = read_archive(path)
            self.assertEqual(loaded["meta"]["method"], method)
            self.assertEqual(loaded["meta"]["question"], "测试事项")
            self.assertEqual(loaded["result"], result, msg=method)   # JSON 往返后数据一致
            self.assertEqual(loaded["chat"], chat)
            html = path.read_text(encoding="utf-8")
            self.assertIn("divination-archive", html)
            self.assertIn("测试事项", html)
            self.assertIn("综合评分", html)
            self.assertIn("<table>", html)

    def test_script_injection_is_escaped(self):
        evil = "</script><script>alert(1)</script><img src=x onerror=alert(2)>"
        data = build_archive("liuren", qike_by_numbers(4, 12, 9),
                             [{"role": "user", "content": evil},
                              {"role": "assistant", "content": "<b>不应作为HTML解析</b>"}],
                             question="<i>事项</i>", background=evil)
        path = save_archive(data, directory=self.dir)
        html = path.read_text(encoding="utf-8")
        self.assertNotIn("<script>alert(1)", html)
        self.assertNotIn("<img src=x", html)
        self.assertNotIn("<i>事项</i>", html)
        self.assertIn("&lt;i&gt;事项&lt;/i&gt;", html)
        loaded = read_archive(path)
        self.assertEqual(loaded["chat"][0]["content"], evil)
        self.assertEqual(loaded["meta"]["question"], "<i>事项</i>")

    def test_filename_sanitize_and_update(self):
        name = default_filename("qimen", "2026-01-02 03:04:05", '面试/求职?会不会*成功')
        self.assertTrue(name.startswith("奇门遁甲_20260102-030405_"))
        self.assertTrue(name.endswith(".html"))
        for bad in '\\/:*?"<>| ':
            self.assertNotIn(bad, name)

        data = build_archive("qimen", pai_pan(datetime.datetime(2024, 6, 21, 10, 0), "面试", "北京"),
                             [{"role": "assistant", "content": "初版分析"}],
                             question="面试", background="北京",
                             saved_at="2026-01-02 03:04:05")
        p = save_archive(data, directory=self.dir)
        first_created = read_archive(p)["meta"]["created_at"]

        data2 = build_archive("qimen", data["result"],
                              data["chat"] + [{"role": "user", "content": "追问"},
                                              {"role": "assistant", "content": "答复"}],
                              question="面试", background="北京",
                              saved_at="2026-01-02 03:05:00")
        p2 = save_archive(data2, path=p)
        self.assertEqual(p2, p)
        self.assertEqual(len(list_archives(self.dir)), 1)
        loaded = read_archive(p)
        self.assertEqual(len(loaded["chat"]), 3)
        self.assertEqual(loaded["meta"]["created_at"], first_created)
        self.assertEqual(loaded["meta"]["saved_at"], "2026-01-02 03:05:00")

    def test_duplicate_name_gets_suffix(self):
        data = build_archive("liuren", qike_by_numbers(1, 2, 3), [], question="同一秒",
                             saved_at="2026-01-02 03:04:05")
        p1 = save_archive(data, directory=self.dir)
        p2 = save_archive(data, directory=self.dir)
        self.assertNotEqual(p1, p2)
        self.assertTrue(p2.name.endswith("_2.html"))

    def test_list_sorted_and_skip_invalid(self):
        for i, (m, q, ts) in enumerate([("qimen", "旧", "2026-01-01 10:00:00"),
                                        ("bazi", "新", "2026-02-01 10:00:00")]):
            data = build_archive(m, self._samples()[m], [], question=q, saved_at=ts)
            save_archive(data, directory=self.dir)
        with open(os.path.join(self.dir, "junk.html"), "w", encoding="utf-8") as f:
            f.write("<html><body>不是存档</body></html>")
        items = list_archives(self.dir)
        self.assertEqual([meta["question"] for _, meta in items], ["新", "旧"])
        self.assertEqual(list_archives(os.path.join(self.dir, "不存在")), [])

    def test_invalid_archive_raises(self):
        bad = os.path.join(self.dir, "bad.html")
        with open(bad, "w", encoding="utf-8") as f:
            f.write("<html>no data</html>")
        with self.assertRaises(ValueError):
            read_archive(bad)

    def test_markdown_basics(self):
        html = md_to_html("## 小标题\n**重点** 与 `code`\n\n- a\n- b\n\n1. 一\n2. 二\n\n"
                          "| 列1 | 列2 |\n| --- | --- |\n| x | y |\n\n> 引用\n\n---\n")
        self.assertIn("小标题", html)
        self.assertIn("<strong>重点</strong>", html)
        self.assertIn("<code>code</code>", html)
        self.assertIn("<li>a</li>", html)
        self.assertIn("<ol>", html)
        self.assertIn("<table>", html)
        self.assertIn("<th>列1</th>", html)
        self.assertIn("<blockquote>引用</blockquote>", html)
        self.assertIn("<hr>", html)
        self.assertIn("&lt;script&gt;", md_to_html("<script>alert(1)</script>"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
