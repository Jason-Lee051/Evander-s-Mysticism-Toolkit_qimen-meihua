"""
core/cities.py - 内置城市经度表与地名匹配（供真太阳时校正使用）

数据范围：
  - 34 个省级行政中心：4 直辖市 + 23 省省会（含台北）+ 5 自治区首府 + 2 特别行政区
  - 20 个常见非省会城市（深圳、青岛、大连、厦门、苏州等）
经度取市政府驻地/市中心近似值（保留两位小数，0.01° ≈ 2.4 秒时差，足够真太阳时使用）。
港澳台不实行 1986–1991 年中国大陆夏令时，dst=False。

匹配策略（resolve_city）：
  1. 规范化（去空格、去「省/市/自治区/特别行政区/自治州/地区/盟」等后缀）后精确匹配名称/别名
  2. 输入为省份名 → 用省会/首府近似（approx=True）
  3. 输入为一段话（如「我在成都」）→ 做包含匹配（优先最长命中）
  4. 仍匹配不到 → difflib 相似度兜底（approx=True），否则返回 None，由界面提示用户重选
说明：仅凭地名文字无法计算「离哪个已记录城市最近」（没有坐标就没有距离）；
      这里不做伪地理推断，匹配不到时让用户从下拉重选或手动填写经度。
"""
import difflib

# 手动经度选项（界面下拉中的兜底项）
MANUAL_CITY = "其他（手填经度）"

# 说明：字段 name=城市名，province=所属省/区（直辖市与特区与 name 相同），
# kind=类型，lon=东经经度，lat=北纬纬度（预留），dst=是否适用 1986–1991 大陆夏令时
CITY_RECORDS = [
    # ---- 直辖市 ----
    {"name": "北京", "province": "北京", "kind": "直辖市", "lon": 116.41, "lat": 39.90, "dst": True, "aliases": ["京"]},
    {"name": "天津", "province": "天津", "kind": "直辖市", "lon": 117.20, "lat": 39.13, "dst": True, "aliases": ["津"]},
    {"name": "上海", "province": "上海", "kind": "直辖市", "lon": 121.47, "lat": 31.23, "dst": True, "aliases": ["沪"]},
    {"name": "重庆", "province": "重庆", "kind": "直辖市", "lon": 106.55, "lat": 29.56, "dst": True, "aliases": ["渝"]},
    # ---- 省会 / 首府 ----
    {"name": "石家庄", "province": "河北", "kind": "省会", "lon": 114.51, "lat": 38.04, "dst": True},
    {"name": "太原", "province": "山西", "kind": "省会", "lon": 112.55, "lat": 37.87, "dst": True},
    {"name": "呼和浩特", "province": "内蒙古", "kind": "首府", "lon": 111.75, "lat": 40.84, "dst": True, "aliases": ["呼市"]},
    {"name": "沈阳", "province": "辽宁", "kind": "省会", "lon": 123.43, "lat": 41.81, "dst": True},
    {"name": "长春", "province": "吉林", "kind": "省会", "lon": 125.32, "lat": 43.82, "dst": True},
    {"name": "哈尔滨", "province": "黑龙江", "kind": "省会", "lon": 126.64, "lat": 45.76, "dst": True, "aliases": ["哈市"]},
    {"name": "南京", "province": "江苏", "kind": "省会", "lon": 118.80, "lat": 32.06, "dst": True, "aliases": ["宁"]},
    {"name": "杭州", "province": "浙江", "kind": "省会", "lon": 120.16, "lat": 30.27, "dst": True, "aliases": ["杭"]},
    {"name": "合肥", "province": "安徽", "kind": "省会", "lon": 117.23, "lat": 31.82, "dst": True},
    {"name": "福州", "province": "福建", "kind": "省会", "lon": 119.30, "lat": 26.08, "dst": True, "aliases": ["榕城"]},
    {"name": "南昌", "province": "江西", "kind": "省会", "lon": 115.86, "lat": 28.68, "dst": True},
    {"name": "济南", "province": "山东", "kind": "省会", "lon": 117.12, "lat": 36.65, "dst": True, "aliases": ["泉城"]},
    {"name": "郑州", "province": "河南", "kind": "省会", "lon": 113.63, "lat": 34.75, "dst": True},
    {"name": "武汉", "province": "湖北", "kind": "省会", "lon": 114.31, "lat": 30.59, "dst": True, "aliases": ["江城"]},
    {"name": "长沙", "province": "湖南", "kind": "省会", "lon": 112.94, "lat": 28.23, "dst": True},
    {"name": "广州", "province": "广东", "kind": "省会", "lon": 113.26, "lat": 23.13, "dst": True, "aliases": ["羊城"]},
    {"name": "南宁", "province": "广西", "kind": "首府", "lon": 108.37, "lat": 22.82, "dst": True, "aliases": ["绿城"]},
    {"name": "海口", "province": "海南", "kind": "省会", "lon": 110.20, "lat": 20.04, "dst": True},
    {"name": "成都", "province": "四川", "kind": "省会", "lon": 104.07, "lat": 30.67, "dst": True, "aliases": ["蓉城", "蓉"]},
    {"name": "贵阳", "province": "贵州", "kind": "省会", "lon": 106.63, "lat": 26.65, "dst": True},
    {"name": "昆明", "province": "云南", "kind": "省会", "lon": 102.83, "lat": 25.04, "dst": True, "aliases": ["春城"]},
    {"name": "拉萨", "province": "西藏", "kind": "首府", "lon": 91.14, "lat": 29.65, "dst": True},
    {"name": "西安", "province": "陕西", "kind": "省会", "lon": 108.94, "lat": 34.34, "dst": True, "aliases": ["长安"]},
    {"name": "兰州", "province": "甘肃", "kind": "省会", "lon": 103.83, "lat": 36.06, "dst": True},
    {"name": "西宁", "province": "青海", "kind": "省会", "lon": 101.78, "lat": 36.62, "dst": True},
    {"name": "银川", "province": "宁夏", "kind": "首府", "lon": 106.23, "lat": 38.49, "dst": True},
    {"name": "乌鲁木齐", "province": "新疆", "kind": "首府", "lon": 87.62, "lat": 43.83, "dst": True, "aliases": ["乌市"]},
    {"name": "台北", "province": "台湾", "kind": "省会", "lon": 121.56, "lat": 25.03, "dst": False},
    # ---- 特别行政区 ----
    {"name": "香港", "province": "香港", "kind": "特别行政区", "lon": 114.17, "lat": 22.32, "dst": False, "aliases": ["港"]},
    {"name": "澳门", "province": "澳门", "kind": "特别行政区", "lon": 113.54, "lat": 22.20, "dst": False, "aliases": ["澳"]},
    # ---- 常见非省会城市 ----
    {"name": "深圳", "province": "广东", "kind": "主要城市", "lon": 114.06, "lat": 22.54, "dst": True, "aliases": ["鹏城"]},
    {"name": "青岛", "province": "山东", "kind": "主要城市", "lon": 120.38, "lat": 36.07, "dst": True, "aliases": ["岛城"]},
    {"name": "大连", "province": "辽宁", "kind": "主要城市", "lon": 121.61, "lat": 38.91, "dst": True},
    {"name": "厦门", "province": "福建", "kind": "主要城市", "lon": 118.09, "lat": 24.48, "dst": True, "aliases": ["鹭岛"]},
    {"name": "苏州", "province": "江苏", "kind": "主要城市", "lon": 120.59, "lat": 31.30, "dst": True},
    {"name": "宁波", "province": "浙江", "kind": "主要城市", "lon": 121.55, "lat": 29.87, "dst": True},
    {"name": "无锡", "province": "江苏", "kind": "主要城市", "lon": 120.31, "lat": 31.49, "dst": True},
    {"name": "温州", "province": "浙江", "kind": "主要城市", "lon": 120.70, "lat": 28.00, "dst": True},
    {"name": "佛山", "province": "广东", "kind": "主要城市", "lon": 113.12, "lat": 23.02, "dst": True},
    {"name": "东莞", "province": "广东", "kind": "主要城市", "lon": 113.75, "lat": 23.02, "dst": True},
    {"name": "珠海", "province": "广东", "kind": "主要城市", "lon": 113.58, "lat": 22.27, "dst": True},
    {"name": "三亚", "province": "海南", "kind": "主要城市", "lon": 109.51, "lat": 18.25, "dst": True},
    {"name": "桂林", "province": "广西", "kind": "主要城市", "lon": 110.29, "lat": 25.27, "dst": True},
    {"name": "洛阳", "province": "河南", "kind": "主要城市", "lon": 112.45, "lat": 34.62, "dst": True},
    {"name": "唐山", "province": "河北", "kind": "主要城市", "lon": 118.18, "lat": 39.63, "dst": True},
    {"name": "烟台", "province": "山东", "kind": "主要城市", "lon": 121.45, "lat": 37.46, "dst": True},
    {"name": "徐州", "province": "江苏", "kind": "主要城市", "lon": 117.28, "lat": 34.20, "dst": True},
    {"name": "泉州", "province": "福建", "kind": "主要城市", "lon": 118.68, "lat": 24.87, "dst": True},
    {"name": "汕头", "province": "广东", "kind": "主要城市", "lon": 116.68, "lat": 23.35, "dst": True},
    {"name": "常州", "province": "江苏", "kind": "主要城市", "lon": 119.95, "lat": 31.79, "dst": True},
]

# 省份名/别名 → 省会（首府）记录名
_PROVINCE_CAPITALS = {
    "河北": "石家庄", "山西": "太原", "内蒙古": "呼和浩特", "辽宁": "沈阳",
    "吉林": "长春", "黑龙江": "哈尔滨", "江苏": "南京", "浙江": "杭州",
    "安徽": "合肥", "福建": "福州", "江西": "南昌", "山东": "济南",
    "河南": "郑州", "湖北": "武汉", "湖南": "长沙", "广东": "广州",
    "广西": "南宁", "广西壮族": "南宁", "海南": "海口", "四川": "成都",
    "贵州": "贵阳", "云南": "昆明", "西藏": "拉萨", "陕西": "西安",
    "甘肃": "兰州", "青海": "西宁", "宁夏": "银川", "宁夏回族": "银川",
    "新疆": "乌鲁木齐", "新疆维吾尔": "乌鲁木齐", "台湾": "台北",
}

_SUFFIXES = ("特别行政区", "自治区", "自治州", "地区", "省", "市", "盟")


def normalize(text: str) -> str:
    """规范化地名：去空白、去行政区划后缀（保留至少两个字）"""
    t = "".join((text or "").split())
    changed = True
    while changed:
        changed = False
        for suf in _SUFFIXES:
            if len(t) > len(suf) + 1 and t.endswith(suf):
                t = t[:-len(suf)]
                changed = True
                break
    return t


def _build_indices():
    by_name = {r["name"]: r for r in CITY_RECORDS}
    exact = {}
    for r in CITY_RECORDS:
        keys = [r["name"]] + list(r.get("aliases", []))
        for k in keys:
            exact[normalize(k)] = r
    province = {}
    for prov, cap in _PROVINCE_CAPITALS.items():
        province[normalize(prov)] = by_name[cap]
    # 直辖市的省名即城市名（已在 exact 中）
    for r in CITY_RECORDS:
        if r["kind"] == "直辖市" or r["kind"] == "特别行政区":
            province[normalize(r["province"])] = r
    return exact, province


_EXACT, _PROVINCE = _build_indices()


def city_names() -> list:
    """下拉列表用的城市名（按表中顺序：直辖市、省会首府、特区、主要城市）"""
    return [r["name"] for r in CITY_RECORDS]


def display_name(record: dict) -> str:
    """展示用名称：直辖市/特区显示「北京」，其余显示「四川·成都」"""
    if record["province"] == record["name"]:
        return record["name"]
    return f"{record['province']}·{record['name']}"


def resolve_city(text: str):
    """
    把用户输入解析为城市记录。
    返回 {'record': dict, 'approx': bool, 'matched_by': str} 或 None。
    approximate 为 True 表示是按省份/模糊/包含推断的近似结果。
    """
    raw = (text or "").strip()
    if not raw:
        return None
    t = normalize(raw)
    if not t:
        return None

    # 1) 精确名称/别名
    rec = _EXACT.get(t)
    if rec:
        return {"record": rec, "approx": False, "matched_by": "exact"}

    # 2) 省份/自治区名 → 省会近似
    rec = _PROVINCE.get(t)
    if rec:
        return {"record": rec, "approx": True, "matched_by": "province"}

    # 3) 一段话中包含城市/省份名（取最长命中，避免短名误伤）
    hits = [(len(k), rec) for k, rec in _EXACT.items() if len(k) >= 2 and k in t]
    if hits:
        hits.sort(key=lambda x: -x[0])
        return {"record": hits[0][1], "approx": False, "matched_by": "contains"}
    prov_hits = [(len(k), rec) for k, rec in _PROVINCE.items() if len(k) >= 2 and k in t]
    if prov_hits:
        prov_hits.sort(key=lambda x: -x[0])
        return {"record": prov_hits[0][1], "approx": True, "matched_by": "province_contains"}

    # 4) 相似度兜底（错别字）
    close = difflib.get_close_matches(t, list(_EXACT.keys()), n=1, cutoff=0.6)
    if close:
        return {"record": _EXACT[close[0]], "approx": True, "matched_by": "fuzzy"}

    return None
