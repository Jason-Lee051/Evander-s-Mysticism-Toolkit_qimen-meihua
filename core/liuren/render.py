"""
core/liuren/render.py - 小六壬起课结果格式化为文本（供显示与 LLM 提示词使用）
"""


def format_liuren_result(result: dict) -> str:
    """将小六壬起课结果格式化为清晰文本"""
    counts = result.get("counts", {})
    lines = []
    lines.append(f"**起课方式**：{result.get('method', '')}")
    lines.append(f"**起课时间**：{result.get('datetime', '')}")
    if result.get('input_datetime') and result.get('input_datetime') != result.get('datetime'):
        lines.append(f"**输入钟表时间**：{result['input_datetime']}（经真太阳时校正后用于起课）")
    if result.get('solar_note'):
        lines.append(f"**时间基准**：{result['solar_note']}")
    if result.get("lunar_text"):
        lines.append(f"**农历/时辰**：{result['lunar_text']}")
    lines.append(f"**起课数**：月/一数 {counts.get('month', '')}、日/二数 {counts.get('day', '')}、"
                 f"时/三数 {counts.get('hour', '')}（{result.get('hour_zhi', '')}）")
    lines.append(f"**落宫**：{result.get('name', '')}（{result.get('luck', '')}）")
    lines.append(f"**五行**：{result.get('wuxing', '')}　**六神**：{result.get('shen', '')}　"
                 f"**方位**：{result.get('direction', '')}")
    lines.append(f"**主数**：{result.get('numbers', '')}")
    lines.append(f"**关键词**：{result.get('keywords', '')}")
    lines.append(f"**宫义**：{result.get('summary', '')}")
    lines.append(f"**传统歌诀**：{result.get('poem', '')}")
    lines.append("")
    lines.append("**六宫顺序**：大安 → 留连 → 速喜 → 赤口 → 小吉 → 空亡（循环顺数）")
    return "\n".join(lines)
