"""
core/bazi/bazi.py - 八字四柱排盘（基于 lunar_python 的 EightChar）

程序只做确定性排盘与客观统计（四柱、十神、藏干、纳音、十二长生、旬空、
五行数量、十神分布、大运/起运、胎元/命宫/身宫、流年干支），
日主旺衰判断、格局、喜用神等交由 LLM 依上述事实解读。
"""
import datetime

from core.wuxing import GAN_WUXING, ZHI_WUXING, wangshuai

try:
    from lunar_python import Lunar  # type: ignore
    _LUNAR_OK = True
except Exception:  # pragma: no cover
    _LUNAR_OK = False

TIAN_GAN = ['甲', '乙', '丙', '丁', '戊', '己', '庚', '辛', '壬', '癸']
DI_ZHI = ['子', '丑', '寅', '卯', '辰', '巳', '午', '未', '申', '酉', '戌', '亥']
JIA_ZI = [TIAN_GAN[i % 10] + DI_ZHI[i % 12] for i in range(60)]

WUXING_ORDER = ['木', '火', '土', '金', '水']


def year_ganzhi(year: int) -> str:
    """公历年份的流年干支（1984 甲子起）"""
    return JIA_ZI[(year - 1984) % 60]


def _pillar(ec, key: str) -> dict:
    """按柱（Year/Month/Day/Time）抽取天干地支与十神藏干等"""
    get = lambda name: getattr(ec, f"get{key}{name}")()
    return {
        "gan": get("Gan"),
        "zhi": get("Zhi"),
        "ganzhi": get("Gan") + get("Zhi"),
        "shishen_gan": get("ShiShenGan"),
        "hide_gan": list(get("HideGan") or []),
        "shishen_zhi": list(get("ShiShenZhi") or []),
        "nayin": get("NaYin"),
        "dishi": get("DiShi"),
        "xunkong": get("XunKong"),
        "wuxing": get("WuXing"),
    }


def paipan(dt: datetime.datetime, gender: str = "男") -> dict:
    """
    八字排盘。
    dt: 公历出生时间（本地时间）
    gender: '男' / '女'
    """
    if not _LUNAR_OK:
        raise RuntimeError("八字排盘需要 lunar_python，请先运行：pip install lunar_python")

    gender = "女" if gender == "女" else "男"
    lunar = Lunar.fromDate(dt)
    ec = lunar.getEightChar()

    pillars = {
        "year": _pillar(ec, "Year"),
        "month": _pillar(ec, "Month"),
        "day": _pillar(ec, "Day"),
        "time": _pillar(ec, "Time"),
    }

    day_gan = ec.getDayGan()
    day_zhi = ec.getDayZhi()
    day_wx = GAN_WUXING.get(day_gan, "")
    month_zhi = ec.getMonthZhi()
    month_wx = ZHI_WUXING.get(month_zhi, "")

    # 五行统计：八字明字（4 天干 + 4 地支本气）
    wx_count = {w: 0 for w in WUXING_ORDER}
    for key in ("year", "month", "day", "time"):
        p = pillars[key]
        if p["gan"] in GAN_WUXING:
            wx_count[GAN_WUXING[p["gan"]]] += 1
        if p["zhi"] in ZHI_WUXING:
            wx_count[ZHI_WUXING[p["zhi"]]] += 1

    # 五行统计（含地支藏干）
    wx_hide = {w: 0 for w in WUXING_ORDER}
    for key in ("year", "month", "day", "time"):
        p = pillars[key]
        if p["gan"] in GAN_WUXING:
            wx_hide[GAN_WUXING[p["gan"]]] += 1
        if p["zhi"] in ZHI_WUXING:
            wx_hide[ZHI_WUXING[p["zhi"]]] += 1
        for hg in p["hide_gan"]:
            if hg in GAN_WUXING:
                wx_hide[GAN_WUXING[hg]] += 1

    # 十神分布（天干十神 + 地支藏干十神）
    shishen_count = {}
    for key in ("year", "month", "day", "time"):
        p = pillars[key]
        s = p["shishen_gan"]
        if s and s != "日主":  # 日干本身为“日主”，不计入十神分布
            shishen_count[s] = shishen_count.get(s, 0) + 1
        for s2 in p["shishen_zhi"]:
            if s2:
                shishen_count[s2] = shishen_count.get(s2, 0) + 1

    # 大运：1=男，0=女
    yun = ec.getYun(1 if gender == "男" else 0)
    qiyun = f"出生后 {yun.getStartYear()} 年 {yun.getStartMonth()} 个月 {yun.getStartDay()} 天起运"
    try:
        qiyun_solar = yun.getStartSolar().toYmd()
    except Exception:
        qiyun_solar = ""
    dayun_list = []
    for d in yun.getDaYun():
        gz = d.getGanZhi()
        if not gz:
            continue  # 起运前的空大运跳过
        dayun_list.append({
            "ganzhi": gz,
            "start_age": d.getStartAge(),
            "start_year": d.getStartYear(),
            "end_year": d.getEndYear(),
        })
        if len(dayun_list) >= 8:
            break

    now = datetime.datetime.now()
    current_year_gz = year_ganzhi(now.year)
    current_dayun = next((d for d in dayun_list
                          if d["start_year"] <= now.year <= d["end_year"]), None)

    try:
        prev_jie = lunar.getPrevJie()
        jie_text = f"{prev_jie.getName()}（{prev_jie.getSolar().toYmdHms()[:16]}）"
    except Exception:
        jie_text = ""

    month_num = abs(lunar.getMonth())
    lunar_text = (f"农历{lunar.getYear()}年{month_num}月{lunar.getDay()}日"
                  f"（生肖{lunar.getYearShengXiao()}）")

    return {
        "datetime": dt.strftime("%Y-%m-%d %H:%M"),
        "gender": gender,
        "lunar_text": lunar_text,
        "shengxiao": lunar.getYearShengXiao(),
        "pillars": pillars,
        "day_master": {"gan": day_gan, "zhi": day_zhi, "wuxing": day_wx},
        "month_ling": {
            "zhi": month_zhi,
            "wuxing": month_wx,
            "wuxiang": wangshuai(day_wx, month_wx) if day_wx and month_wx else "",
            "jieqi": jie_text,
        },
        "wuxing_count": wx_count,
        "wuxing_hide_count": wx_hide,
        "shishen_count": shishen_count,
        "dayun": {"qiyun": qiyun, "qiyun_solar": qiyun_solar, "list": dayun_list},
        "current_year": {"year": now.year, "ganzhi": current_year_gz},
        "current_dayun": current_dayun,
        "taiyuan": ec.getTaiYuan(),
        "minggong": ec.getMingGong(),
        "shengong": ec.getShenGong(),
    }
