"""
ui/bazi_view.py - 八字四柱命盘视图（QTextBrowser 富文本表格，暗色主题）
"""
from PySide6.QtWidgets import QTextBrowser


class BaziView(QTextBrowser):
    """八字命盘：四柱表格 + 五行/十神统计 + 大运列表"""

    def __init__(self, result: dict, parent=None):
        super().__init__(parent)
        self.result = result or {}
        self.setReadOnly(True)
        self.setOpenExternalLinks(False)
        self.setStyleSheet(
            "QTextBrowser { background: #000000; color: #e8e8e8; border: none;"
            " font-family: 'Microsoft YaHei'; font-size: 12px; padding: 8px; }")
        self.setHtml(self._build_html())

    def _build_html(self) -> str:
        r = self.result
        pillars = r.get('pillars') or {}
        cols = [('year', '年柱'), ('month', '月柱'), ('day', '日柱'), ('time', '时柱')]
        rows = [
            ('十神', lambda p: p.get('shishen_gan', '')),
            ('天干', lambda p: f"<span style='color:#ffd479;font-size:16px;font-weight:bold'>{p.get('gan', '')}</span>"),
            ('地支', lambda p: f"<span style='color:#7fd1ff;font-size:16px;font-weight:bold'>{p.get('zhi', '')}</span>"),
            ('藏干', lambda p: '<br>'.join(
                f"{g}（{s}）" for g, s in zip(p.get('hide_gan', []), p.get('shishen_zhi', [])))),
            ('纳音', lambda p: p.get('nayin', '')),
            ('十二长生', lambda p: p.get('dishi', '')),
            ('旬空', lambda p: p.get('xunkong', '')),
        ]

        html = []
        html.append("<h2 style='color:#7fd1ff;'>八字四柱 · 命盘</h2>")
        info = f"{r.get('datetime', '')}（公历，{r.get('gender', '')}命）"
        if r.get('lunar_text'):
            info += f"　{r['lunar_text']}"
        html.append(f"<p style='color:#ccc;'>{info}</p>")
        if r.get('input_datetime') and r.get('input_datetime') != r.get('datetime'):
            html.append(f"<p style='color:#aaa;'>输入钟表时间：{r['input_datetime']}"
                        f"（已按真太阳时校正后用于排盘）</p>")
        if r.get('birthplace'):
            html.append(f"<p style='color:#aaa;'>出生地：{r['birthplace']}</p>")
        if r.get('solar_note'):
            html.append(f"<p style='color:#aaa;'>{r['solar_note']}</p>")

        html.append("<table border='1' cellspacing='0' cellpadding='7' "
                    "style='border-color:#555; width:100%;'>")
        html.append("<tr><th style='color:#7fd1ff;'>项目</th>" +
                    "".join(f"<th style='color:#7fd1ff;'>{label}</th>" for _, label in cols) +
                    "</tr>")
        for row_name, getter in rows:
            html.append(f"<tr><th style='color:#aaa;'>{row_name}</th>" +
                        "".join(f"<td align='center'>{getter(pillars.get(k, {}))}</td>"
                                for k, _ in cols) + "</tr>")
        html.append("</table>")

        dm = r.get('day_master') or {}
        ml = r.get('month_ling') or {}
        html.append(f"<p style='margin-top:10px;'><b style='color:#ffd479;'>日主</b>："
                    f"{dm.get('gan', '')}{dm.get('wuxing', '')}（日支{dm.get('zhi', '')}）　"
                    f"<b style='color:#ffd479;'>月令</b>：{ml.get('zhi', '')}{ml.get('wuxing', '')}　"
                    f"<b style='color:#ffd479;'>日主与月令</b>：{ml.get('wuxiang', '')}</p>")

        def _cnt(d, order=None):
            order = order or list((d or {}).keys())
            return "、".join(f"{k}{d[k]}" for k in order if d.get(k)) or "无"

        html.append(f"<p><b style='color:#ffd479;'>五行（明字）</b>：{_cnt(r.get('wuxing_count'), ['木', '火', '土', '金', '水'])}　"
                    f"<b style='color:#ffd479;'>五行（含藏干）</b>：{_cnt(r.get('wuxing_hide_count'), ['木', '火', '土', '金', '水'])}</p>")
        html.append(f"<p><b style='color:#ffd479;'>十神分布</b>：{_cnt(r.get('shishen_count'))}</p>")

        dy = r.get('dayun') or {}
        if dy:
            html.append(f"<h3 style='color:#7fd1ff;'>大运</h3>")
            html.append(f"<p style='color:#ccc;'>{r.get('gender', '')}命，{dy.get('qiyun', '')}"
                        + (f"（起运日期 {dy['qiyun_solar']}）" if dy.get('qiyun_solar') else "") + "</p>")
            items = []
            for d in (dy.get('list') or [])[:8]:
                cur = r.get('current_dayun') or {}
                mark = " style='color:#98c379;font-weight:bold;'" if cur and d.get('ganzhi') == cur.get('ganzhi') else ""
                items.append(
                    f"<tr><td{mark}>{d['ganzhi']}</td><td align='center'>{d['start_age']}岁起</td>"
                    f"<td align='center'>{d['start_year']}—{d['end_year']}</td></tr>")
            html.append("<table border='1' cellspacing='0' cellpadding='5' style='border-color:#555;'>"
                        "<tr><th style='color:#7fd1ff;'>大运</th><th style='color:#7fd1ff;'>起运年龄</th>"
                        "<th style='color:#7fd1ff;'>年份</th></tr>" + "".join(items) + "</table>")

        cy = r.get('current_year') or {}
        if cy:
            html.append(f"<p>当前流年：{cy.get('year', '')} {cy.get('ganzhi', '')}</p>")
        extras = []
        if r.get('taiyuan'):
            extras.append(f"胎元 {r['taiyuan']}")
        if r.get('minggong'):
            extras.append(f"命宫 {r['minggong']}")
        if r.get('shengong'):
            extras.append(f"身宫 {r['shengong']}")
        if extras:
            html.append(f"<p style='color:#aaa;'>{'　'.join(extras)}</p>")

        return "\n".join(html)
