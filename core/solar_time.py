"""
core/solar_time.py - 真太阳时校正

公式（中国大陆/港澳台统一使用东八区北京时间，UTC+8，中央经线 120°E 平太阳时）：
    真太阳时 = 输入钟表时间
             − 60 分钟（若处于 1986–1991 年中国大陆夏令时，钟表拨快 1 小时）
             + 4 分钟 × (出生地经度 − 120)
             + 均时差（按日期，约 −14 ~ +16 分钟）

均时差采用 NOAA/Spencer 近似公式（误差约 1 分钟内），
真太阳时 − 平太阳时 = EoT：2 月中旬约 −14 分，11 月初约 +16 分。

夏令时：中国 1986–1991 年实行夏令时，起止日期见 CHINA_DST_PERIODS；
港澳台不适用（由调用方按城市记录 dst 标志传 dst_zone=False）。
说明：起止日为日期级近似（结束日整天按夏令时处理），边界日凌晨出生者可能有 ≤1 小时误差。
"""
import datetime as _dt
import math

# 中国 1986–1991 年夏令时（每年 4/5 月中旬起至 9 月中旬，钟表拨快 1 小时）
CHINA_DST_PERIODS = [
    (_dt.date(1986, 5, 4), _dt.date(1986, 9, 14)),
    (_dt.date(1987, 4, 12), _dt.date(1987, 9, 13)),
    (_dt.date(1988, 4, 10), _dt.date(1988, 9, 11)),
    (_dt.date(1989, 4, 16), _dt.date(1989, 9, 17)),
    (_dt.date(1990, 4, 15), _dt.date(1990, 9, 16)),
    (_dt.date(1991, 4, 14), _dt.date(1991, 9, 15)),
]


def in_china_dst(dt) -> bool:
    """判断日期是否处于中国大陆 1986–1991 年夏令时期间（日期级近似）"""
    d = dt.date() if isinstance(dt, _dt.datetime) else dt
    return any(start <= d <= end for start, end in CHINA_DST_PERIODS)


def equation_of_time(dt: _dt.datetime) -> float:
    """
    均时差（分钟）= 真太阳时 − 平太阳时。
    NOAA/Spencer 近似公式（以当日年内日序 + 时刻计算），误差 < 1 分钟。
    """
    n = dt.timetuple().tm_yday
    hours = dt.hour + dt.minute / 60.0
    gamma = 2.0 * math.pi / 365.0 * (n - 1 + (hours - 12.0) / 24.0)
    eot = 229.18 * (
        0.000075
        + 0.001868 * math.cos(gamma)
        - 0.032077 * math.sin(gamma)
        - 0.014615 * math.cos(2 * gamma)
        - 0.040849 * math.sin(2 * gamma)
    )
    return eot


def longitude_correction(longitude: float) -> float:
    """经度项（分钟）：相对东八区中央经线 120°E，每偏东 1° 加 4 分钟、偏西减 4 分钟"""
    return 4.0 * (longitude - 120.0)


def true_solar_time(dt: _dt.datetime, longitude: float,
                    apply_dst: bool = True, dst_zone: bool = True) -> dict:
    """
    计算真太阳时。
    dt: 输入钟表时间（北京时间，naive datetime）
    longitude: 出生地东经经度（70–140°E，仅支持中国区域）
    apply_dst: 是否自动处理 1986–1991 大陆夏令时
    dst_zone: 该地是否适用大陆夏令时（港澳台传 False）

    返回 dict:
      input_time / corrected / longitude / longitude_minutes / eot_minutes /
      dst_applied / dst_minutes / total_minutes
    """
    if not (70.0 <= longitude <= 140.0):
        raise ValueError("经度超出支持范围（仅支持东经 70°–140°，即中国区域）")

    dst_applied = bool(apply_dst and dst_zone and in_china_dst(dt))
    dst_min = -60.0 if dst_applied else 0.0
    base = dt + _dt.timedelta(minutes=dst_min)

    lon_min = longitude_correction(longitude)
    eot_min = equation_of_time(base)
    total = dst_min + lon_min + eot_min
    # 四舍五入到分钟，避免秒级小数影响展示与时辰判断
    corrected = dt + _dt.timedelta(minutes=total)
    corrected = (corrected + _dt.timedelta(seconds=30)).replace(second=0, microsecond=0)

    return {
        "input_time": dt,
        "corrected": corrected,
        "longitude": longitude,
        "longitude_minutes": lon_min,
        "eot_minutes": eot_min,
        "dst_applied": dst_applied,
        "dst_minutes": dst_min,
        "total_minutes": total,
    }


def describe_true_solar(info: dict, city=None, approx: bool = False) -> str:
    """把校正结果格式化为一行说明（用于结果页与提示词）"""
    if isinstance(city, dict):
        name = city.get("name") or ""
    else:
        name = city or ""
    loc = f"{name} {info['longitude']:.2f}°E" if name else f"{info['longitude']:.2f}°E"
    parts = [loc]
    if approx:
        parts.append("近似地点")
    parts.append(f"经度项 {info['longitude_minutes']:+.1f} 分")
    parts.append(f"均时差 {info['eot_minutes']:+.1f} 分")
    if info.get("dst_applied"):
        parts.append("1986–1991 夏令时 −60.0 分")
    parts.append(f"校正后 {info['corrected'].strftime('%Y-%m-%d %H:%M')}")
    return "真太阳时校正：" + "，".join(parts)
