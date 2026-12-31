"""
core/qimen/yongshen.py - 奇门用神自动定位

用神体系参考张志春《神奇之门》：日干为求测人（我方），时干为所测之事；
再按所问事项（关键词匹配）取具体用神：
  求财→戊（资本）/生门（利润）；事业→开门/日干；考试→天辅/景门/丁；
  婚恋→乙（女方）/庚（男方）/六合；疾病→天芮（病星）/天心（医生）；
  出行→景门/九天；官司→开门（法院）/惊门（诉讼）。
程序只负责把用神落宫与该宫客观状态（星门神、四害、旺衰）标出来，吉凶判断交给 LLM。
"""
import datetime

from core.wuxing import GAN_WUXING, month_wuxing, wangshuai

GONG_NAME = {1: '坎1宫', 2: '坤2宫', 3: '震3宫', 4: '巽4宫', 5: '中5宫',
             6: '乾6宫', 7: '兑7宫', 8: '艮8宫', 9: '离9宫'}

DOOR_WUXING = {'休门': '水', '生门': '土', '伤门': '木', '杜门': '木',
               '景门': '火', '死门': '土', '惊门': '金', '开门': '金'}

STAR_WUXING = {'天蓬': '水', '天芮': '土', '天冲': '木', '天辅': '木', '天禽': '土',
               '天心': '金', '天柱': '金', '天任': '土', '天英': '火'}

KIND_LABEL = {'gan': '干', 'door': '门', 'star': '星', 'shen': '神'}
TAG_KEYS = [('kongwang', '空亡'), ('jixing', '击刑'), ('rumu', '入墓'),
            ('menpo', '门迫'), ('maxing', '马星')]

# 事项 → 用神规则
# (事项名, 关键词列表, [(类型, 目标, 说明), ...])
TOPIC_RULES = [
    ("求财/财运",
     ["财", "钱", "投资", "生意", "买卖", "盈利", "收入", "工资", "薪资", "奖金",
      "股票", "基金", "贷款", "招标", "竞标", "中标", "回款", "赚钱", "收益", "分红"],
     [("gan", "戊", "资本、本金、钱财"), ("door", "生门", "利润、财源、利息")]),

    ("事业/工作",
     ["工作", "事业", "求职", "面试", "升职", "晋升", "跳槽", "入职", "岗位",
      "创业", "公司", "项目", "调动", "考核", "编制", "录用", "offer"],
     [("door", "开门", "工作、事业、单位"), ("gan", "日干", "求测人自身")]),

    ("学业/考试",
     ["考试", "学业", "升学", "考研", "高考", "中考", "成绩", "读书", "论文",
      "答辩", "留学", "录取", "上岸", "成绩"],
     [("star", "天辅", "文星、学业"), ("door", "景门", "试卷、文书、成绩"),
      ("gan", "丁", "文章、证书")]),

    ("婚恋/感情",
     ["婚", "恋", "感情", "对象", "男友", "女友", "男朋友", "女朋友", "老公",
      "老婆", "伴侣", "复合", "分手", "相亲", "桃花", "表白"],
     [("gan", "乙", "女方/妻子"), ("gan", "庚", "男方/丈夫"),
      ("shen", "六合", "婚姻、媒合")]),

    ("疾病/健康",
     ["病", "健康", "身体", "医院", "手术", "康复", "看病", "体检", "症状", "吃药", "疗效"],
     [("star", "天芮", "病星、疾病"), ("star", "天心", "医生、医药"),
      ("gan", "乙", "医药、中医")]),

    ("出行/远行",
     ["出行", "旅游", "出差", "搬家", "迁移", "出国", "行程", "航班", "自驾", "旅行", "签证"],
     [("door", "景门", "道路、行程"), ("shen", "九天", "远行、航班")]),

    ("官司/诉讼",
     ["官司", "诉讼", "起诉", "仲裁", "律师", "法院", "纠纷", "被告", "原告", "维权", "打官司"],
     [("door", "开门", "法院、法官"), ("door", "惊门", "律师、诉讼")]),

    ("失物/寻人",
     ["失物", "丢", "找东西", "寻物", "走失", "失踪", "找人", "下落", "被盗"],
     [("shen", "玄武", "盗失、遗失")]),

    ("房产/置业",
     ["买房", "房产", "房子", "置业", "租房", "楼市", "楼盘", "拆迁"],
     [("door", "生门", "房产、产业"), ("gan", "戊", "资金、房款")]),
]


def _parse_dt(text):
    try:
        return datetime.datetime.strptime(text, "%Y-%m-%d %H:%M")
    except Exception:
        return None


def _tags_of(info: dict) -> list:
    return [label for key, label in TAG_KEYS if info.get(key)]


def _find_by_kind(result: dict, kind: str, target: str):
    """
    在盘面中定位用神，返回 [(宫数, 盘别说明), ...]。
    - 干：天盘干所在宫（主）+ 地盘干所在宫（参看）；日干/时干取天盘落宫
    - 门 / 星 / 神：直接找对应宫位
    """
    infos = result.get('pan_info', [])
    rows = []

    if kind == 'gan':
        if target == '日干':
            gan = (result.get('day_gz') or '')[:1]
        elif target == '时干':
            gan = (result.get('hour_gz') or '')[:1]
        else:
            gan = target

        if gan == '甲':
            # 甲遁于旬首六仪（值符），以值符宫为落宫
            for info in infos:
                if info.get('shen') == '值符':
                    return [(info['gong'], '值符宫（甲遁旬首）')]
            return []

        tian = [i['gong'] for i in infos if i.get('tian_pan') == gan]
        di = [i['gong'] for i in infos if i.get('di_pan') == gan]
        if tian:
            rows.append((tian[0], '天盘'))
        # 日干/时干只看天盘落宫；具体用神干兼看地盘（同宫则不重复）
        if target not in ('日干', '时干') and di and di[0] != (tian[0] if tian else None):
            rows.append((di[0], '地盘'))
        return rows

    if kind == 'door':
        for info in infos:
            if info['gong'] != 5 and info.get('door') == target:
                return [(info['gong'], '')]
        return []

    if kind == 'star':
        for info in infos:
            if info.get('star') == target:
                pan = '中5宫（寄坤2）' if info['gong'] == 5 else ''
                return [(info['gong'], pan)]
        return []

    if kind == 'shen':
        for info in infos:
            if info.get('shen') == target:
                return [(info['gong'], '')]
        return []

    return []


def _wuxing_of(kind: str, target: str):
    if kind == 'gan':
        return GAN_WUXING.get(target)
    if kind == 'door':
        return DOOR_WUXING.get(target)
    if kind == 'star':
        return STAR_WUXING.get(target)
    return None


def select_yongshen(result: dict, matter: str = "") -> list:
    """
    根据盘面与所问事项返回用神条目列表。
    每条：
      {topic, kind, target, desc, gong, gong_name, pan, state, tags, wangshuai}
    """
    matter = matter or ""
    specs = [('通用', 'gan', '日干', '求测人、我方'),
             ('通用', 'gan', '时干', '所测之事')]
    matched_topics = []
    for topic, keywords, rules in TOPIC_RULES:
        if any(k and k in matter for k in keywords):
            matched_topics.append(topic)
            for kind, target, desc in rules:
                specs.append((topic, kind, target, desc))

    # 去重（同类型同目标只保留一条）
    seen = set()
    unique_specs = []
    for topic, kind, target, desc in specs:
        key = (kind, target)
        if key in seen:
            continue
        seen.add(key)
        unique_specs.append((topic, kind, target, desc))

    dt = _parse_dt(result.get('datetime', ''))
    owner = month_wuxing(dt) if dt else None

    infos = {i['gong']: i for i in result.get('pan_info', [])}
    entries = []
    for topic, kind, target, desc in unique_specs:
        locations = _find_by_kind(result, kind, target)
        if not locations:
            continue
        wx = _wuxing_of(kind, target)
        ws = f"{wx}{wangshuai(wx, owner)}" if (wx and owner) else ""
        if target in ('日干', '时干'):
            actual = (result.get('day_gz') if target == '日干' else result.get('hour_gz')) or ''
            if actual:
                desc = f"{desc}，{target}{actual[:1]}"
        for gong, pan in locations:
            info = infos.get(gong, {})
            state_parts = []
            if info.get('shen'):
                state_parts.append(f"神{info['shen']}")
            if info.get('star'):
                state_parts.append(f"星{info['star']}")
            if info.get('door'):
                state_parts.append(f"门{info['door']}")
            if info.get('tian_pan'):
                state_parts.append(f"天盘{info['tian_pan']}")
            if info.get('di_pan'):
                state_parts.append(f"地盘{info['di_pan']}")
            entries.append({
                'topic': topic,
                'kind': KIND_LABEL.get(kind, kind),
                'target': target,
                'desc': desc,
                'gong': gong,
                'gong_name': GONG_NAME.get(gong, f"{gong}宫"),
                'pan': pan,
                'state': "、".join(state_parts),
                'tags': _tags_of(info),
                'wangshuai': ws,
            })
    return entries


def describe_yongshen(entries: list) -> list:
    """把用神条目转为文本行（供提示词/报告）"""
    lines = []
    for e in entries:
        head = f"- [{e['topic']}] {e['target']}（{e['desc']}）"
        if e.get('pan'):
            head += f"·{e['pan']}"
        head += f" 落{e['gong_name']}"
        extra = []
        if e.get('state'):
            extra.append(e['state'])
        if e.get('wangshuai'):
            extra.append(f"用神旺衰：{e['wangshuai']}")
        if e.get('tags'):
            extra.append("四害：" + "、".join(e['tags']))
        else:
            extra.append("四害：无")
        lines.append(head + "（" + "；".join(extra) + "）")
    return lines
