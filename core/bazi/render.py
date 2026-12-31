"""
core/bazi/render.py - 八字排盘结果格式化为文本（供 LLM 提示词使用）
"""


def _fmt_count(d: dict, order=None) -> str:
    order = order or list(d.keys())
    parts = [f"{k}{d[k]}" for k in order if d.get(k)]
    return "、".join(parts) if parts else "无"


def _fmt_pillar(name: str, p: dict) -> str:
    hide = []
    for g, s in zip(p.get("hide_gan", []), p.get("shishen_zhi", [])):
        hide.append(f"{g}{s}")
    hide_txt = "、".join(hide) if hide else "无"
    return (f"- {name}：{p['ganzhi']}｜天干{p['gan']}（{p['shishen_gan']}）"
            f"｜地支{p['zhi']}（藏干：{hide_txt}）"
            f"｜纳音：{p['nayin']}｜十二长生：{p['dishi']}｜旬空：{p['xunkong']}")


def format_bazi_result(result: dict) -> str:
    """将八字排盘结果格式化为清晰文本"""
    lines = []
    lines.append(f"**出生时间（排盘用）**：{result.get('datetime', '')}（公历，{result.get('gender', '')}命）")
    if result.get("input_datetime") and result.get("input_datetime") != result.get("datetime"):
        lines.append(f"**输入钟表时间**：{result['input_datetime']}（经真太阳时校正后用于排盘）")
    if result.get("birthplace"):
        lines.append(f"**出生地**：{result['birthplace']}")
    if result.get("solar_note"):
        lines.append(f"**时间基准**：{result['solar_note']}")
    if result.get("lunar_text"):
        lines.append(f"**农历**：{result['lunar_text']}")
    ml = result.get("month_ling") or {}
    if ml:
        lines.append(f"**月令/节令**：月支{ml.get('zhi', '')}{ml.get('wuxing', '')}"
                     + (f"，此前节气：{ml.get('jieqi')}" if ml.get("jieqi") else ""))

    lines.append("")
    lines.append("**四柱八字**：")
    pillars = result.get("pillars") or {}
    for key, label in (("year", "年柱"), ("month", "月柱"), ("day", "日柱"), ("time", "时柱")):
        if key in pillars:
            lines.append(_fmt_pillar(label, pillars[key]))

    dm = result.get("day_master") or {}
    lines.append("")
    lines.append(f"**日主**：{dm.get('gan', '')}{dm.get('wuxing', '')}（日支{dm.get('zhi', '')}）")
    if ml:
        lines.append(f"**日主与月令关系**：日主{dm.get('wuxing', '')}在{ml.get('zhi', '')}月为「{ml.get('wuxiang', '')}」")

    lines.append(f"**五行统计（八字明字）**：{_fmt_count(result.get('wuxing_count') or {}, ['木', '火', '土', '金', '水'])}")
    lines.append(f"**五行统计（含藏干）**：{_fmt_count(result.get('wuxing_hide_count') or {}, ['木', '火', '土', '金', '水'])}")
    lines.append(f"**十神分布（天干+藏干）**：{_fmt_count(result.get('shishen_count') or {})}")

    dy = result.get("dayun") or {}
    if dy:
        lines.append("")
        lines.append(f"**大运**：{result.get('gender', '')}命，{dy.get('qiyun', '')}"
                     + (f"（起运日期 {dy['qiyun_solar']}）" if dy.get("qiyun_solar") else ""))
        for d in (dy.get("list") or [])[:8]:
            lines.append(f"- {d['ganzhi']}：{d['start_age']}岁起（{d['start_year']}—{d['end_year']}）")
    cy = result.get("current_year") or {}
    if cy:
        txt = f"**当前流年**：{cy.get('year', '')} {cy.get('ganzhi', '')}"
        cur = result.get("current_dayun")
        if cur:
            txt += f"；当前大运：{cur['ganzhi']}（{cur['start_age']}岁起，{cur['start_year']}—{cur['end_year']}）"
        lines.append(txt)

    extras = []
    if result.get("taiyuan"):
        extras.append(f"胎元{result['taiyuan']}")
    if result.get("minggong"):
        extras.append(f"命宫{result['minggong']}")
    if result.get("shengong"):
        extras.append(f"身宫{result['shengong']}")
    if extras:
        lines.append("**其他**：" + "、".join(extras))
    return "\n".join(lines)
