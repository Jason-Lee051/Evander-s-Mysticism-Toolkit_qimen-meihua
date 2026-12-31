"""
core/wuxing.py - 五行生克、地支五行、月令旺衰公共工具

供奇门（用神旺衰）、梅花（体用卦气）等模块共用，避免各模块各自维护一份表。
"""

# 五行相生：金生水、水生木、木生火、火生土、土生金
WUXING_SHENG = {'金': '水', '水': '木', '木': '火', '火': '土', '土': '金'}
# 五行相克：木克土、土克水、水克火、火克金、金克木
WUXING_KE = {'木': '土', '土': '水', '水': '火', '火': '金', '金': '木'}

# 天干五行
GAN_WUXING = {'甲': '木', '乙': '木', '丙': '火', '丁': '火', '戊': '土',
              '己': '土', '庚': '金', '辛': '金', '壬': '水', '癸': '水'}

# 地支五行
ZHI_WUXING = {'子': '水', '丑': '土', '寅': '木', '卯': '木', '辰': '土', '巳': '火',
              '午': '火', '未': '土', '申': '金', '酉': '金', '戌': '土', '亥': '水'}

# 十二地支月建五行：寅卯=木、巳午=火、申酉=金、亥子=水、辰戌丑未=土
DIZHI_WUXING = ZHI_WUXING

# 公历月近似月令（降级用，仅在 lunar_python 不可用时兜底）
MONTH_WUXING_APPROX = {1: '土', 2: '木', 3: '木', 4: '土', 5: '火', 6: '火',
                       7: '土', 8: '金', 9: '金', 10: '土', 11: '水', 12: '水'}


def month_wuxing(dt) -> str:
    """当前月令五行：优先节气月（月建，lunar_python），缺失时用公历近似"""
    try:
        from lunar_python import Lunar  # type: ignore
        lunar = Lunar.fromDate(dt)
        month_zhi = lunar.getMonthInGanZhiExact()[-1]  # 如 "丁卯" -> 卯
        wx = DIZHI_WUXING.get(month_zhi)
        if wx:
            return wx
    except Exception:
        pass
    return MONTH_WUXING_APPROX.get(dt.month, '土')


def wangshuai(wx: str, owner: str) -> str:
    """
    单五行的旺相休囚死判定（以月令 owner 为基准）：
    旺=当令，相=令生我，休=我生令，囚=我克令，死=令克我
    """
    if wx == owner:
        return "当令（旺）"
    if WUXING_SHENG.get(owner) == wx:   # 月令生我 -> 相
        return "受月令生（相）"
    if WUXING_SHENG.get(wx) == owner:   # 我生月令 -> 休
        return "生月令（休）"
    if WUXING_KE.get(wx) == owner:      # 我克月令 -> 囚
        return "克月令（囚）"
    return "受月令克（死）"               # 月令克我 -> 死
