"""生成孩子读本网页：网页/index.html（目录）和每册一页 网页/<册>.html。

用法（在仓库根目录）：
  python3 孩子读本/tools/build.py                 生成全部网页
  python3 孩子读本/tools/build.py --review 动物_1:1-20
      列出这些篇里还没核对过的 HSK 2、3 级多音字读音，核对后写进 拼音核对.txt

网页文件夹可以直接用浏览器打开，也可以整个发布。

除了每篇的生词，HSK 2 级和 3 级的各 300 个字也标拼音（黑色，不加底色），和生词共用一个拼音开关。
其他字也带着拼音，只在选“每个字都标”时显示。
这些拼音由 pypinyin 按整段上下文自动生成，再按 plain_reading() 的规则改正「地、得、着、了」等
常用多音字，「一」「不」标变调；多音字读错的，在 拼音核对.txt 里写上正确读音。
"""
import html
import os
import re
import sys
from collections import Counter, defaultdict

from pypinyin import Style, load_phrases_dict, pinyin

from common import (KIDS, TARGET_LEVEL, VOL_ORDER, article_path, han_len, hsk_chars, hsk_words,
                    jieba_mod, load_volume, parse_articles, readable, tokens)

WEB = os.path.join(KIDS, '网页')
PY_FILE = os.path.join(KIDS, '拼音核对.txt')
E = html.escape
jieba = jieba_mod()
_words = hsk_words()
known = {w for w, l in _words.items() if l <= TARGET_LEVEL}
known2 = {w for w, l in _words.items() if l <= 2}
_levels = hsk_chars(_words)
# 标拼音的字：HSK 2 级和 3 级的字（1 级的字孩子已经认识），{字: 级}
PY_LEVEL = {c: l for c, l in _levels.items() if 2 <= l <= TARGET_LEVEL}
# 单字默认读音，以及在科普短文里两个读音都常见、每次都要核对的多音字
DEFAULT = {c: pinyin(c, style=Style.TONE)[0][0] for c in PY_LEVEL}
POLY = {c for c in PY_LEVEL if len(pinyin(c, style=Style.TONE, heteronym=True)[0]) > 1}
REAL = set('种调强转散落朝尽似待切创传奇华将曾亲'  # 血：统一读 xuè，读成 xiě 时才列出
           '长脏倒空弄片数')  # HSK 2 级


def load_checked():
    """拼音核对.txt：每行「词 拼音」，是核对过的多音字词，读音会覆盖 pypinyin 的结果。"""
    checked = {}
    if os.path.exists(PY_FILE):
        for line in open(PY_FILE, encoding='utf-8'):
            line = line.split('#')[0].strip()
            if not line:
                continue
            w, *syl = line.split()
            if len(syl) != len(w):
                sys.exit(f'拼音核对.txt：「{line}」的音节数和字数不一样')
            checked[w] = syl
    phrases = {w: [[x] for x in syl] for w, syl in checked.items() if len(w) > 1}
    if phrases:
        load_phrases_dict(phrases)
    return checked


CHECKED = load_checked()


ZHI_BEFORE = set('一二三四五六七八九十百千万两几每这那哪')


def zhi_measure(text, i):
    """第 i 个字是量词「只」（读 zhī）：前面是数字、每、这、那，或者「很多只」「一百多只」。
    「这只是…」「那只有…」里的「只」还是 zhǐ。pypinyin 对单独的「只」一律读 zhǐ。"""
    if text[i] != '只' or i == 0:
        return False
    p, n = text[i - 1], text[i + 1:i + 2]
    if p in '这那哪' and n and n in '是有能要好会在':
        return False
    return p in ZHI_BEFORE or (p == '多' and i > 1 and text[i - 2] in '很十百千万')


def is_han(c):
    return '\u4e00' <= c <= '\u9fff'


TONE_MARKS = {ch: t for t, chars in enumerate(('āēīōūǖ', 'áéíóúǘ', 'ǎěǐǒǔǚ', 'àèìòùǜ'), 1) for ch in chars}


def tone(py):
    """音节的声调 1–4，轻声为 0。"""
    return next((TONE_MARKS[ch] for ch in py if ch in TONE_MARKS), 0)


# 「地」读 de（结构助词）：前面是这些修饰语，或者是重叠的词（慢慢、一点一点、上上下下、一前一后……）
DI_ADV = ('用力', '来回', '大声', '不停', '认真', '安全', '用心', '准确', '简单', '高兴', '容易', '重复',
          '平安', '一样', '面对面', '小心', '仔细', '清楚', '不断', '突然', '飞快', '自由', '均匀',
          '好奇', '明显', '自然', '专心', '慢', '快', '那边', '”', '"')
DI_ADV_RE = re.compile(r'(?:很|更|最|非常|特别|十分|越来越)[\u4e00-\u9fff]{1,2}$|'
                       r'一(.{1,3})[又接带连跟]一\1$|一.[一不].$|不.不.$|.来.去$')
DI_NOUN = ('地图', '地球', '地方', '地面', '地震', '地区', '地板', '地壳', '地下水', '地理', '地址', '地铁')
# 「得」读 dé（得病、得到）：前面是这些词，或者在句子开头
DE_GET_PREV = ('人', '就', '会', '可能', '容易', '因为', '为什么', '再', '以前', '科学家', '也', '都', '还')
DE_NEUTRAL = ('舍不得', '怪不得', '巴不得', '恨不得', '顾不得', '了不得', '免不得', '少不得', '怨不得',
              '记不得', '认不得', '动不得', '吃不得')
# 「着」前面是这些动词时读 zhe（跟着火、围着火星、停着不动），不读 zháo
ZHE_PREV = set('跟围冒停坐站附带藏躺看放朝迎对背向拿照挨靠举抱等拉装穿指按打随低张想留连隔盖握捧扶顺沿趴蹲飘挂开')
ER_SUFFIX = set('会点玩事哪这那孩活块边坎')    # 一会儿、一点儿、好玩儿……的「儿」读轻声 er
NUM_BEFORE = set('0123456789一二三四五六七八九十两每几')
PUNCT_OR_START = set('，。、？！：；“”"‘’（）《》…—- ')


def plain_reading(text, i, r):
    """HSK 1 级常用多音字的读音。pypinyin 常把「慢慢地」读成 dì、「跑得快」读成 dé、
    「都会」读成 dū，这里按前后文改正；返回 None 表示不改。"""
    c, L, p = text[i], text[:i], text[i - 1:i]
    nx, w2, prev2 = text[i + 1:i + 2], text[i:i + 2], text[i - 1:i + 1]
    if c == '的':
        return 'dí' if w2 == '的确' else 'dì' if prev2 == '目的' else 'de'
    if c == '地':
        if text.startswith(DI_NOUN, i) or not L or L.endswith(('的', '看看', '看清楚', '看不清楚')):
            return 'dì'
        for n in (1, 2, 3, 4):
            if len(L) >= 2 * n and L[-n:] == L[-2 * n:-n] and all(map(is_han, L[-n:])):
                return 'de'
        if len(L) >= 4 and L[-4] == L[-3] and L[-2] == L[-1] and is_han(L[-1]):
            return 'de'
        return 'de' if L.endswith(DI_ADV) or DI_ADV_RE.search(L) else 'dì'
    if c == '得':
        if text.startswith(('得到', '得出'), i) and p and p in '用闻看找买听吃做拿碰够摸想猜说分认算':
            return 'de'    # 用得到、看得出来
        if text.startswith(('得到', '得不到', '得出', '得病', '得分', '得奖', '得意', '得知'), i):
            return 'dé'
        if text[i - 2:i + 1] in DE_NEUTRAL:
            return 'de'
        if p == '不' or prev2 in ('获得', '心得'):
            return 'dé'
        if L.endswith('容易') and nx == '多':
            return 'de'
        if not L or (p in PUNCT_OR_START and p not in '”"’') or L.endswith(DE_GET_PREV):
            return 'dé'
        return 'de'
    if c == '着':
        if w2 in ('着急', '着凉', '着迷') or prev2 in ('睡着', '点着') or \
                text[i - 2:i + 1] in ('睡不着', '点不着', '找不着', '摸不着', '用不着', '够不着'):
            return 'zháo'
        if prev2 == '附着' or w2 in ('着陆', '着色', '着重'):
            return 'zhuó'
        if nx and nx in '火了不过完起' and p not in ZHE_PREV:
            return 'zháo'
        if p == '好' and (not nx or nx in PUNCT_OR_START):
            return 'zháo'
        return 'zhe'
    if c == '了':
        if (p == '不' and i >= 2) or w2 == '了解' or text[i:i + 3] in ('了不起', '了不得'):
            return 'liǎo'
        return 'le'
    if c == '都':
        if prev2 == '首都' or w2 == '都市' or (prev2 == '大都' and (i < 2 or text[i - 2] in PUNCT_OR_START)):
            return 'dū'    # 大都（大多）只在句子开头算
        return 'dōu'
    if c == '和':
        return 'huo' if prev2 in ('暖和', '软和', '搅和', '掺和') else 'hé'
    if c == '还':
        return 'huán' if w2 in ('还礼', '还钱', '还书') or prev2 == '归还' else 'hái'
    if c == '看':
        return 'kān' if w2 in ('看守', '看管', '看护') else 'kàn'
    if c == '没':
        return 'mò' if prev2 in ('淹没', '沉没', '埋没', '出没') else 'méi'
    if c == '呢':
        return 'ne'
    if c == '给':
        return 'jǐ' if prev2 in ('供给', '补给', '自给') or w2 == '给予' else 'gěi'
    if c == '儿':
        return 'er' if p in ER_SUFFIX else 'ér'
    if c == '谁':
        return 'shéi'
    if c == '少':
        return 'shào' if w2 in ('少年', '少女', '少儿', '少先') and p != '多' else 'shǎo'
    if c == '分':
        if prev2 == '部分':
            return 'fen'
        if w2 in ('分数', '分子'):
            return 'fēn'
    if c == '干':
        if prev2 in ('树干', '主干', '枝干', '骨干') or p == '谁' or \
                w2 in ('干活', '干什', '干坏', '干嘛', '干部') or text.startswith('干了很多活', i):
            return 'gàn'
        return 'gān'
    if c == '场':
        return 'cháng' if re.match(r'大?[雨雪寒暖春秋风病暴霜雾]', text[i + 1:i + 3]) else 'chǎng'
    if c == '行':
        if p in NUM_BEFORE or w2 in ('行列', '行数') or prev2 == '银行' or text[i:i + 3] == '行和行' \
                or text[i - 2:i + 1] == '行和行':
            return 'háng'
        return 'xíng'
    if c == '方' and prev2 == '地方':
        return 'fang'
    if c == '服' and prev2 == '衣服':
        return 'fu'
    if c == '中' and r[i] == 'zhòng' and (w2 == '中医' or not (text[i - 1:i + 1] in ('打中', '射中', '击中', '猜中', '看中', '选中', '命中', '说中')
                                             or w2 in ('中毒', '中暑', '中奖', '中弹'))):
        return 'zhōng'
    return None


def yi_bu(text, i, r):
    """「一」「不」按实际读音标变调（小学课本的标法）：在第四声前读第二声（一个 yí gè、不对 bú duì），
    「一」在第一、二、三声前读第四声（一些 yì xiē）；「一」单用、在句末、表示序数时读 yī（第一、十一、统一）；
    「看一看」「好不好」里读轻声。"""
    c, p, nx = text[i], text[i - 1:i], text[i + 1:i + 2]
    if c == '一':
        if r[i] == 'yi':
            return 'yi'
        after = text[i + 2:i + 3]
        if p and p == nx and is_han(p) and text[i - 2:i - 1] != '一' and p != '把' and \
                not (after and after in '儿子') and not (p == '种' and is_han(after)):
            return 'yi'    # 看一看；不包括「会一会儿」「下一下子」「把一把刀」「种一种树」
        if not nx or not is_han(nx) or nx in '一二三四五六七八九十〇零月号楼班' or \
                (p and p in '十第统唯之初同单逐专划') or text[i - 2:i] in ('星期', '礼拜') or \
                text.startswith('一年级', i):
            return 'yī'
    else:
        if r[i] == 'bu' or (p and p == nx and is_han(p)):
            return 'bu'
        if not nx or not is_han(nx):
            return 'bù'
    t = tone(r[i + 1]) or tone(pinyin(nx, style=Style.TONE)[0][0])
    if c == '一':
        return 'yí' if t == 4 else 'yì'
    return 'bú' if t == 4 else 'bù'


def char_pinyin(text):
    """逐字拼音（带声调，轻声不标），按整段上下文判断多音字；返回的列表和 text 一样长。
    顺序：pypinyin（已载入 拼音核对.txt 里的词）→ HSK 1 级多音字的规则 → 「一」「不」变调。"""
    r = [x[0] for x in pinyin(text, style=Style.TONE, errors=lambda s: list(s))]
    if len(r) != len(text):
        raise ValueError(f'拼音和文字对不齐：{text}')
    for i in range(len(text)):
        if zhi_measure(text, i):
            r[i] = 'zhī'
        else:
            r[i] = plain_reading(text, i, r) or r[i]
    for i, c in enumerate(text):
        if c in '一不':
            r[i] = yi_bu(text, i, r)
    return r

HEAD = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="claude:search" content="{search}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=ZCOOL+KuaiLe&display=swap" rel="stylesheet">
<link href="https://cdn.jsdelivr.net/npm/lxgw-wenkai-screen-webfont@1.7.0/lxgwwenkaigbscreen.css" rel="stylesheet">
<link href="style.css" rel="stylesheet">
</head>
"""
SEARCH = ('一本给孩子读的中文科普读本：把 1980 年代版《十万个为什么》的短文改写成 HSK 3 水平，'
          '每篇两三百字、只有几个生词。生词和 HSK 2、3 级的字上方标拼音，可以只标第一次、每次都标、每个字都标或隐藏，还能放大字号。'
          '每篇有生词表、想一想问题和给家长的参考答案。像一套夜空封面的分级读物、儿童绘本。')
HERO_SVG = """
<svg viewBox="0 0 640 420" role="img" aria-label="夜空、月亮、星星和草地上的萤火虫">
 <defs>
  <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0b1838"/><stop offset="1" stop-color="#23417a"/></linearGradient>
  <radialGradient id="glow"><stop offset="0" stop-color="#f4ff9a"/><stop offset=".35" stop-color="#d9f25c" stop-opacity=".75"/><stop offset="1" stop-color="#d9f25c" stop-opacity="0"/></radialGradient>
  <radialGradient id="moonlight"><stop offset="0" stop-color="#fff6cf" stop-opacity=".35"/><stop offset="1" stop-color="#fff6cf" stop-opacity="0"/></radialGradient>
  <clipPath id="moonclip"><circle cx="470" cy="110" r="58"/></clipPath>
 </defs>
 <rect width="640" height="420" fill="url(#sky)"/>
 <circle cx="470" cy="110" r="140" fill="url(#moonlight)"/>
 <circle cx="470" cy="110" r="58" fill="#fff3c4"/>
 <g clip-path="url(#moonclip)" fill="#e9d9a0"><circle cx="500" cy="138" r="40"/></g>
 <circle cx="452" cy="92" r="9" fill="#efe2b0"/><circle cx="486" cy="78" r="5" fill="#efe2b0"/><circle cx="440" cy="126" r="6" fill="#efe2b0"/>
 <g fill="#ffffff" class="stars">
  <circle cx="60" cy="50" r="2.2"/><circle cx="130" cy="96" r="1.6"/><circle cx="210" cy="40" r="2.4"/><circle cx="280" cy="118" r="1.5"/>
  <circle cx="340" cy="58" r="2"/><circle cx="600" cy="60" r="2.2"/><circle cx="580" cy="190" r="1.6"/><circle cx="380" cy="190" r="1.4"/>
  <circle cx="90" cy="170" r="1.5"/><circle cx="170" cy="210" r="1.8"/><circle cx="250" cy="180" r="1.3"/>
  <path d="M232 92 l3 9 9 3 -9 3 -3 9 -3 -9 -9 -3 9 -3z"/><path d="M560 128 l2 7 7 2 -7 2 -2 7 -2 -7 -7 -2 7 -2z"/>
 </g>
 <path d="M0 300 C120 270 220 292 330 276 C440 260 540 284 640 268 V420 H0Z" fill="#2c4d6e"/>
 <path d="M0 330 C140 312 250 336 380 318 C500 302 580 326 640 316 V420 H0Z" fill="#1d3a4f"/>
 <path d="M0 362 C160 350 300 372 460 356 C540 348 600 360 640 356 V420 H0Z" fill="#12293a"/>
 <g fill="#12293a">
  <path d="M70 362 C66 330 58 316 48 304 C64 314 74 332 78 362Z"/><path d="M84 362 C88 326 98 310 112 300 C100 318 94 338 92 362Z"/>
  <path d="M520 358 C516 330 506 314 494 304 C512 316 524 334 528 358Z"/><path d="M536 358 C542 328 552 314 566 306 C554 322 546 340 544 358Z"/>
  <path d="M300 368 C298 344 292 334 284 326 C296 334 304 348 306 368Z"/>
 </g>
 <g class="flies">
  <circle cx="150" cy="300" r="22" fill="url(#glow)"/><circle cx="150" cy="300" r="3.2" fill="#f7ffb8"/>
  <circle cx="240" cy="262" r="18" fill="url(#glow)"/><circle cx="240" cy="262" r="2.8" fill="#f7ffb8"/>
  <circle cx="380" cy="300" r="24" fill="url(#glow)"/><circle cx="380" cy="300" r="3.4" fill="#f7ffb8"/>
  <circle cx="455" cy="248" r="16" fill="url(#glow)"/><circle cx="455" cy="248" r="2.6" fill="#f7ffb8"/>
  <circle cx="590" cy="290" r="20" fill="url(#glow)"/><circle cx="590" cy="290" r="3" fill="#f7ffb8"/>
 </g>
 <text x="96" y="128" font-size="92" fill="#ffffff" fill-opacity=".14" font-family="ZCOOL KuaiLe, sans-serif">？</text>
</svg>"""
TOOLS = """<div class="tools band" style="padding-block:10px">
 <div class="wrap">
  <span class="lbl">拼音</span>
  <div class="seg" id="py">
   <button type="button" data-v="py-first" aria-pressed="true" title="生词和 HSK 2、3 级的字，只在第一次出现时标拼音">第一次标</button>
   <button type="button" data-v="py-all" aria-pressed="false" title="生词和 HSK 2、3 级的字，每次出现都标拼音">每次都标</button>
   <button type="button" data-v="py-every" aria-pressed="false" title="每一个字都标拼音">每个字都标</button>
   <button type="button" data-v="py-none" aria-pressed="false">不标</button>
  </div>
  <span class="lbl">字号</span>
  <div class="seg" id="fs">
   <button type="button" data-v="20px" aria-pressed="false">小</button>
   <button type="button" data-v="22px" aria-pressed="true">中</button>
   <button type="button" data-v="26px" aria-pressed="false">大</button>
  </div>
  <span class="legend"><i>黄底</i>是这篇的生词。“第一次标”“每次都标”给生词和 HSK 2、3 级的字标拼音，“每个字都标”给每一个字标拼音</span>
 </div>
</div>"""
HOW = """<ol class="how">
 <li><b>先认生词</b>读之前，和孩子一起看右边的生词表，读拼音、说意思。</li>
 <li><b>大人先读一遍</b>第一遍由大人读给孩子听，孩子用手指着字跟着看。</li>
 <li><b>孩子自己读</b>第二遍让孩子自己读。不带黄底的拼音标的是 HSK 2、3 级的字，帮孩子认字；认的字还不多时，可以选“每个字都标”。熟悉了，就把拼音换成“第一次标”或“不标”。</li>
 <li><b>想一想</b>读完回答“想一想”，可以对照给家长的参考答案。有的篇还有小实验。</li>
</ol>"""
FOOT = """<footer class="band">
 <div class="wrap">
  <p><b>怎么检查的：</b>每篇的标题、正文、问题和生词解释，都按 HSK 3.0（2021 年《国际中文教育中文水平等级标准》）1–3 级的 2,245 个词逐词核对。只有 HSK 1–3 级的词和每篇列出的生词，或者由它们组成的词，才算“能读懂”。分词用的是 jieba。原文的覆盖率是用同样方法算出来的。改写后的“HSK 2 能读懂”只按 HSK 1–2 级的词和每篇列出的生词算，后面的“生词”是超出 HSK 2 的词数（包括列出的生词）。</p>
  <p><b>改写原则：</b>保留每篇的问题和核心答案，以及生活里的例子；删掉学科术语、长串名词和数字；句子尽量不超过 20 个字；书面语换成口语，比如“由于”换成“因为”，“象”换成“像”；过时或不准确的科学内容已经更正，有改动的篇目都附了说明。</p>
  <p>拼音按《现代汉语词典》标注，轻声不标声调，比如“星星 xīng xing”“耳朵 ěr duo”；“一”“不”按实际读音标变调，比如“一个 yí gè”“一起 yì qǐ”“不对 bú duì”。生词的拼音是逐个手写的；其他字的拼音由 pypinyin 按上下文生成，HSK 2、3 级的多音字逐个核对过，“地、得、着、了”这些常用多音字按前后文的规则判断。原文来自 1980 年代版《十万个为什么》电子化项目。</p>
 </div>
</footer>
<script src="app.js"></script>
</body>
</html>
"""


def ruby(word, py, first):
    syl = py.split()
    if len(syl) == len(word):
        inner = ''.join(f'{E(c)}<rt>{E(s)}</rt>' for c, s in zip(word, syl))
    else:
        inner = f'{E(word)}<rt>{E(py)}</rt>'
    return f'<ruby class="t{" first" if first else ""}">{inner}</ruby>'


def target_spans(text, targets):
    """生词在 text 里的位置：{开始: (结束, 词)}。"""
    if not targets:
        return {}
    pat = re.compile('|'.join(map(re.escape, sorted(targets, key=len, reverse=True))))
    return {m.start(): (m.end(), m.group(0)) for m in pat.finditer(text)}


def mark(text, targets, seen):
    """生词加高亮拼音（class t），其他 HSK 2、3 级的字加黑色拼音（class c2、c3），
    别的汉字加不带 class 的拼音（只在“每个字都标”时显示）。
    seen 记录这一篇里已经出现过的生词和字，用来区分“第一次”。"""
    spans = target_spans(text, targets)
    pys = char_pinyin(text)
    out, plain, i = [], [], 0
    while i < len(text):
        if i in spans:
            end, w = spans[i]
            out.append(E(''.join(plain)))
            plain = []
            out.append(ruby(w, targets[w], w not in seen))
            seen.add(w)
            i = end
            continue
        c = text[i]
        if c in PY_LEVEL:
            out.append(E(''.join(plain)))
            plain = []
            first = ' first' if ('字', c) not in seen else ''
            seen.add(('字', c))
            out.append(f'<ruby class="c{PY_LEVEL[c]}{first}">{E(c)}<rt>{E(pys[i])}</rt></ruby>')
        elif is_han(c):
            out.append(E(''.join(plain)))
            plain = []
            out.append(f'<ruby>{E(c)}<rt>{E(pys[i])}</rt></ruby>')
        else:
            plain.append(c)
        i += 1
    out.append(E(''.join(plain)))
    return ''.join(out)


def original_stats(orig):
    text = '\n'.join([orig['title']] + orig['paras'])
    toks = tokens(jieba, text)
    unk = [t for t in toks if not readable(t, known)]
    return han_len(text), round(100 * (1 - len(unk) / max(1, len(toks)))), len(set(unk))


def hsk2_stats(a):
    """改写后按 HSK 2 算：HSK 1–2 的词和本篇生词算能读懂；生词 = 超出 HSK 2 的词（含本篇生词）。"""
    text = '\n'.join([a['title']] + a['paras'])
    toks = tokens(jieba, text)
    tw = {t['word'] for t in a['targets']}
    unk = [t for t in toks if not readable(t, known2 | tw)]
    beyond = set(unk) | {w for w in tw if w in text and not readable(w, known2)}
    return round(100 * (1 - len(unk) / max(1, len(toks)))), len(beyond)


def article_html(stem, vname, a, orig):
    tg = {t['word']: t['py'] for t in a['targets']}
    seen = set()
    title = mark(a['title'], tg, seen)
    body = ''.join(f'<p>{mark(p, tg, seen)}</p>' for p in a['paras'])
    question = mark(a['question'], tg, seen)
    words = ''.join(
        f'<li><b>{E(t["word"])}</b><span class="py">{E(t["py"])}</span>'
        f'<span class="ex">{mark(t["explain"], {}, seen)}</span></li>'
        for t in a['targets']) or '<li><span class="ex">这篇没有生词，全部是 HSK 1–3 的词。</span></li>'
    chars = han_len(''.join([a['title']] + a['paras']))
    oc, ocov, ounk = original_stats(orig)
    cov2, unk2 = hsk2_stats(a)
    note = f'<p class="note"><b>改动说明</b>{E(a["note"])}</p>' if a['note'] else ''
    return f"""
<article id="n{a["n"]}">
 <div class="meta"><span class="no">第 {a["n"]} 篇</span><span class="subj">{E(vname)}</span><button type="button" class="prt" data-print aria-label="打印第 {a["n"]} 篇">打印本篇</button></div>
 <h2>{title}</h2>
 <div class="cols">
  <div class="text">{body}
   <div class="think"><b>想一想</b><p>{question}</p>
    <details><summary>参考答案（给家长）</summary><p>{E(a["answer"])}</p></details></div>
  </div>
  <aside class="words"><h3>这篇的生词 · {len(a["targets"])} 个</h3><ul>{words}</ul></aside>
 </div>
 <div class="src">
  <div class="bar"><span>原文 {oc} 字 · HSK&nbsp;3 能读懂 {ocov}% · 生词 {ounk} 个</span><i style="width:{ocov}%"></i></div>
  <div class="bar now"><span>改写 {chars} 字 · HSK&nbsp;3 能读懂 100% · 生词 {len(a["targets"])} 个 · HSK&nbsp;2 能读懂 {cov2}% · 生词 {unk2} 个</span><i style="width:100%"></i></div>
  <p>原文：1980 年代版《十万个为什么》{E(vname)}第 {a["n"]} 篇《{E(orig["title"].rstrip("？?"))}》</p>
  {note}
 </div>
</article>"""


def main():
    os.makedirs(WEB, exist_ok=True)
    summary = []
    for stem in VOL_ORDER:
        vol = load_volume(stem)
        vname = vol['meta']['name']
        origs = {a['n']: a for a in vol['articles']}
        arts = sorted(parse_articles(article_path(stem)), key=lambda a: a['n'])
        summary.append((stem, vname, len(arts), len(origs), sum(len(a['targets']) for a in arts)))
        if not arts:
            continue
        toc = ''.join(f'<a href="#n{a["n"]}"><span>{a["n"]}</span>{E(a["title"])}</a>' for a in arts)
        cards = ''.join(article_html(stem, vname, a, origs[a['n']]) for a in arts)
        page = HEAD.format(title=f'孩子读本 · {E(vname)}', search=SEARCH) + f"""<body class="py-first">
<header class="band vol">
 <div class="wrap">
  <div>
   <p class="top"><a href="index.html">← 十万个为什么孩子读本</a></p>
   <h1>{E(vname)}</h1>
   <p>已改写 {len(arts)} / {len(origs)} 篇 · 按 HSK 3 水平改写</p>
  </div>
 </div>
</header>
{TOOLS}
<section class="band">
 <div class="wrap">
  <h2 class="sec">目录</h2>
  <nav class="toc">{toc}</nav>
 </div>
</section>
<main class="band" style="padding-top:0">
 <div class="wrap">{cards}
 </div>
</main>
""" + FOOT
        open(os.path.join(WEB, f'{stem}.html'), 'w', encoding='utf-8').write(page)

    done = sum(s[2] for s in summary)
    total = sum(s[3] for s in summary)
    words = sum(s[4] for s in summary)
    vols = ''.join(
        f'<li><a href="{stem}.html"{"" if n else " class=todo"}><b>{E(vname)}</b>'
        f'<div class="bar now"><i style="width:{round(100 * n / t)}%"></i></div>'
        f'<span>已改写 {n} / {t} 篇</span></a></li>'
        for stem, vname, n, t, _ in summary)
    index = HEAD.format(title='十万个为什么孩子读本', search=SEARCH) + f"""<body>
<header class="band">
 <div class="wrap">
  <div>
   <h1>十万个为什么<br>孩子读本</h1>
   <p>把 1980 年代版《十万个为什么》的 {total:,} 篇短文，按 HSK 3 水平重新写给孩子读。每篇只有几个生词，读之前先认一认，读完想一想。</p>
   <ul class="figs">
    <li><b>{done:,}</b><span>篇已改写，共 {total:,} 篇</span></li>
    <li><b>{words:,}</b><span>个生词，每篇最多 5 个</span></li>
    <li><b>100%</b><span>HSK 3 + 生词能读懂</span></li>
   </ul>
  </div>
  {HERO_SVG}
 </div>
</header>
<section class="band">
 <div class="wrap">
  <h2 class="sec">14 册</h2>
  <ul class="vols">{vols}</ul>
  {HOW}
 </div>
</section>
""" + FOOT
    open(os.path.join(WEB, 'index.html'), 'w', encoding='utf-8').write(index)
    print(f'已生成网页：{done}/{total} 篇，{sum(1 for s in summary if s[2])} 册有内容 → {WEB}')


def parse_specs(args):
    """「动物_1」或「动物_1:1-20」→ [(册, 起, 止)]。"""
    out = []
    for a in args or VOL_ORDER:
        stem, _, rng = a.partition(':')
        lo, _, hi = rng.partition('-')
        out.append((stem, int(lo) if lo else 0, int(hi or lo) if rng else 10 ** 9))
    return out


def is_checked(text, i, w, pos):
    """第 i 个字算核对过：拼音核对.txt 里有它所在的词，或者有一个覆盖它的、和前后文连着的词。"""
    if w in CHECKED:
        return True
    for k in CHECKED:
        if len(k) < 2 or text[i] not in k:
            continue
        for st in range(max(0, i - len(k) + 1), i + 1):
            if text[st:st + len(k)] == k:
                return True
    return False


def review(args):
    """列出还没核对过的 HSK 2、3 级多音字读音。

    要核对的：REAL 里的字（两个读音都常见），以及 pypinyin 没用单字默认读音的字。
    按 jieba 分出的词归类；单字词带上前后一个词。拼音核对.txt 里有这个词
    （单字词：有「字+后一个词」或「前一个词+字」）就算核对过了。
    每一组打印一行可以直接改了贴进 拼音核对.txt 的「词 拼音」和一个例句。"""
    groups = defaultdict(lambda: {'n': 0, 'ex': '', 'lines': []})
    for stem, lo, hi in parse_specs(args):
        for a in parse_articles(article_path(stem)):
            if not lo <= a['n'] <= hi:
                continue
            tg = {t['word'] for t in a['targets']}
            for text in [a['title'], *a['paras'], a['question'], *(t['explain'] for t in a['targets'])]:
                pys = char_pinyin(text)
                skip = set()
                for st, (en, _) in target_spans(text, tg).items():
                    skip.update(range(st, en))
                toks = jieba.lcut(text, HMM=False)
                pos = 0
                for k, w in enumerate(toks):
                    for j, c in enumerate(w):
                        i = pos + j
                        if c not in POLY or i in skip:
                            continue
                        rd = pys[i]
                        if c not in REAL and rd == DEFAULT[c] or zhi_measure(text, i):
                            continue
                        if len(w) > 1:
                            key, cands = w, [(w, pos)]
                        else:
                            prev = toks[k - 1] if k else ''
                            nxt = toks[k + 1] if k + 1 < len(toks) else ''
                            key = f'{prev}|{c}|{nxt}'
                            cands = [(c + nxt, i), (prev + c, i - len(prev))]
                        if is_checked(text, i, w, pos):
                            continue
                        g = groups[(c, rd, key)]
                        g['n'] += 1
                        if not g['ex']:
                            g['ex'] = f'{stem}@{a["n"]} …{text[max(0, i - 10):i + 10]}…'
                            g['lines'] = [f'{x} {" ".join(pys[st:st + len(x)])}'
                                          for x, st in cands if len(x) > 1 and all('\u4e00' <= ch <= '\u9fff' for ch in x)]
                    pos += len(w)
    for (c, rd, key), g in sorted(groups.items()):
        print(f'{c} {rd:7} {key:12} ×{g["n"]:<3} {" / ".join(g["lines"]):24} {g["ex"]}')
    print(f'共 {len(groups)} 组待核对' if groups else '没有待核对的多音字')


if __name__ == '__main__':
    if sys.argv[1:2] == ['--review']:
        review(sys.argv[2:])
    else:
        main()
