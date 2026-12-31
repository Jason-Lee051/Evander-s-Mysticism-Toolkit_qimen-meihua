"""
core/liuren/xiaoliuren.py - 小六壬（马前课）起课

规则（1896 年刊本系统，主流民间掌诀）：
  六宫固定顺序循环：大安 → 留连 → 速喜 → 赤口 → 小吉 → 空亡
  起课：从大安起正月，顺数至本月；从本月宫起初一，顺数至当日；
        从当日宫起子时，顺数至本时辰，最后落宫即结果。
  等价公式（大安记为第 0 位）：(月 + 日 + 时辰序数 - 3) mod 6
  时间起课用农历月、日与时辰地支；数字起课直接把三个数当作“月/日/时”序数来数。

六宫五行/六神/主数/方位与断辞取自 1896 年刊本传统歌诀，属公有领域民俗资料。
"""
import datetime

# 六宫数据（顺序即掌诀顺序）
LIU_GONG = [
    {
        "name": "大安", "wuxing": "木", "shen": "青龙", "direction": "东",
        "luck": "吉", "numbers": "一、五、七",
        "keywords": "安稳、平顺、守成、不动",
        "summary": "局势平稳，事情按部就班，宜守成、静待，不宜急动。",
        "poem": "大安事事昌，求财在坤方，失物去不远，宅舍保安康，行人身未动，病者主无妨，将军回田野，仔细与推详。",
    },
    {
        "name": "留连", "wuxing": "水", "shen": "玄武", "direction": "北",
        "luck": "凶", "numbers": "二、八、十",
        "keywords": "拖延、反复、迟滞、牵连",
        "summary": "进展迟滞反复，宜耐心等待、重新检查条件，不宜逼迫催促。",
        "poem": "留连事难成，求谋日未明，官事只宜缓，去者未回程，失物南方见，急讨方称心，更须防口舌，人口且平平。",
    },
    {
        "name": "速喜", "wuxing": "火", "shen": "朱雀", "direction": "南",
        "luck": "吉", "numbers": "三、六、九",
        "keywords": "喜讯、迅速、进展快、机会",
        "summary": "喜讯来得快，宜迅速行动、把握眼前时机。",
        "poem": "速喜喜来临，求财向南行，失物申未午，逢人路上寻，官事有福德，病者无祸侵，田家六畜吉，行人有信音。",
    },
    {
        "name": "赤口", "wuxing": "金", "shen": "白虎", "direction": "西",
        "luck": "凶", "numbers": "四、七、十",
        "keywords": "口舌、争执、是非、官非",
        "summary": "易生口舌是非与争执，宜慎言防官非，避免冲突。",
        "poem": "赤口主口舌，官非切要防，失物急去寻，行人有惊慌，鸡犬多作怪，病者出西方，更须防咒咀，恐怕染瘟癀。",
    },
    {
        "name": "小吉", "wuxing": "木", "shen": "六合", "direction": "东",
        "luck": "吉", "numbers": "一、五、七",
        "keywords": "和合、小有进展、喜讯、合作",
        "summary": "小有吉利、多能如愿，宜顺势推进、寻求合作与助力。",
        "poem": "小吉最吉昌，路上好商量，阴人来报喜，失物在坤方，行人立便至，交关甚是强，凡事皆和合，病者祷上苍。",
    },
    {
        "name": "空亡", "wuxing": "土", "shen": "勾陈", "direction": "中",
        "luck": "凶", "numbers": "三、六、九",
        "keywords": "落空、未成、消息稀、阻滞",
        "summary": "落空难成、消息未明，宜暂缓投入、另寻出路。",
        "poem": "空亡事不长，阴人小乖张，求财无利益，行人有灾殃，失物寻不见，官事有刑伤，病人逢暗鬼，禳解保安康。",
    },
]

DI_ZHI = ['子', '丑', '寅', '卯', '辰', '巳', '午', '未', '申', '酉', '戌', '亥']

try:
    from lunar_python import Lunar  # type: ignore
    _LUNAR_OK = True
except Exception:  # pragma: no cover
    _LUNAR_OK = False


def hour_branch_no(hour: int) -> int:
    """小时 -> 时辰序数（子时=1 … 亥时=12）"""
    return (hour + 1) // 2 % 12 + 1


def hour_branch_name(hour: int) -> str:
    return DI_ZHI[hour_branch_no(hour) - 1]


def count_to_index(month_count: int, day_count: int, hour_count: int) -> int:
    """
    三数顺数落宫：从大安(0)起，依次顺数 月→日→时。
    等价于 (month_count + day_count + hour_count - 3) mod 6。
    """
    idx = 0
    idx = (idx + (month_count - 1)) % 6
    idx = (idx + (day_count - 1)) % 6
    idx = (idx + (hour_count - 1)) % 6
    return idx


def _build_result(idx: int, method: str, dt: datetime.datetime,
                  month_count: int, day_count: int, hour_count: int,
                  lunar_text: str = "", hour_zhi: str = "") -> dict:
    g = LIU_GONG[idx]
    return {
        "method": method,
        "datetime": dt.strftime("%Y-%m-%d %H:%M"),
        "lunar_text": lunar_text,
        "hour_zhi": hour_zhi or f"{DI_ZHI[(hour_count - 1) % 12]}时",
        "counts": {"month": month_count, "day": day_count, "hour": hour_count},
        "index": idx,
        "name": g["name"],
        "wuxing": g["wuxing"],
        "shen": g["shen"],
        "direction": g["direction"],
        "luck": g["luck"],
        "numbers": g["numbers"],
        "keywords": g["keywords"],
        "summary": g["summary"],
        "poem": g["poem"],
        "all_gong": [x["name"] for x in LIU_GONG],
    }


def qike_by_time(dt: datetime.datetime = None) -> dict:
    """时间起课：农历月 + 农历日 + 时辰地支序数"""
    if dt is None:
        dt = datetime.datetime.now()
    hour_count = hour_branch_no(dt.hour)
    hour_zhi = f"{hour_branch_name(dt.hour)}时"
    if _LUNAR_OK:
        lunar = Lunar.fromDate(dt)
        month = abs(lunar.getMonth())
        day = lunar.getDay()
        lunar_text = f"农历{month}月{day}日 {hour_zhi}"
    else:
        # 降级：公历近似（精度有限，界面/README 已说明）
        month, day = dt.month, dt.day
        lunar_text = f"公历{month}月{day}日 {hour_zhi}（未安装 lunar_python，农历降级）"
    idx = count_to_index(month, day, hour_count)
    return _build_result(idx, "时间起课", dt, month, day, hour_count,
                         lunar_text=lunar_text, hour_zhi=hour_zhi)


def qike_by_numbers(n1: int, n2: int, n3: int,
                    dt: datetime.datetime = None) -> dict:
    """
    数字（报数）起课：三个正整数依次当作月、日、时的序数顺数。
    等价于 (n1 + n2 + n3 - 3) mod 6 落宫。
    """
    if dt is None:
        dt = datetime.datetime.now()
    idx = count_to_index(int(n1), int(n2), int(n3))
    return _build_result(idx, "数字起课", dt, int(n1), int(n2), int(n3))
