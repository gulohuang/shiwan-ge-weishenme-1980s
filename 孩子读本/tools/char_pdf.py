#!/usr/bin/env python3
"""把 HSK 各级的汉字排成 PDF：每级一个文件（1–6 级各 300 字，7–9 级 1,200 字），
A4 竖版两列，每行“序号 · 字 · 拼音”，每页 50 个字。默认存到 孩子读本/hsk/pdf/。

    python3 孩子读本/tools/char_pdf.py [--pinyin-font-dir DIR] [--out DIR] [--levels 1 2 3]

字用楷体（AR PL UKai CN，Ubuntu 包 fonts-arphic-ukai）。拼音默认用 DejaVu Sans；
给了 --pinyin-font-dir 时，用该目录里的 Andika（*.woff2，Google Fonts，SIL OFL），
它的 a、g 和课本上的拼音写法一样。用 Node 版 Playwright 的 Chromium 打印成 PDF。

读音：先取 pypinyin 的单字读音，再按下面的 READINGS 改正或补上常用的其他读音。
1–3 级列 HSK 1–3 级词里出现的读音；4 级以上列整个 HSK 词表里出现的读音
（单字词按常用义补）。
"""
import argparse
import glob
import html
import math
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(__file__))
from common import HSK_DIR, LEVELS, LV, hsk_chars, hsk_words, read_list  # noqa: E402

# 多音字和 pypinyin 单字读音不合适的字。第一个是主要读音。
READINGS = {
    # HSK 1
    '不': 'bù', '一': 'yī', '子': 'zǐ', '谁': 'shéi shuí', '大': 'dà dài', '得': 'dé de děi',
    '地': 'dì de', '的': 'de dì', '都': 'dōu dū', '答': 'dá dā', '干': 'gàn gān',
    '好': 'hǎo hào', '还': 'hái huán', '假': 'jiǎ jià', '教': 'jiāo jiào', '觉': 'jué jiào',
    '吗': 'ma má', '少': 'shǎo shào', '行': 'xíng háng', '兴': 'xìng xīng', '要': 'yào yāo',
    '重': 'zhòng chóng', '分': 'fēn', '和': 'hé',
    # HSK 2
    '长': 'cháng zhǎng', '便': 'biàn pián', '处': 'chù chǔ', '倒': 'dǎo dào', '发': 'fā fà',
    '划': 'huà huá', '结': 'jié jiē', '空': 'kōng kòng', '乐': 'lè yuè', '量': 'liàng liáng',
    '片': 'piàn', '漂': 'piào', '数': 'shù shǔ', '为': 'wèi wéi', '相': 'xiāng xiàng',
    '应': 'yīng yìng', '只': 'zhǐ zhī', '脏': 'zāng',
    # HSK 3
    '调': 'diào tiáo', '似': 'sì', '种': 'zhǒng zhòng', '转': 'zhuǎn zhuàn', '切': 'qiē qiè',
    '血': 'xuè',
    # HSK 4
    '薄': 'báo bó', '担': 'dān dàn', '斗': 'dòu dǒu', '肚': 'dù', '恶': 'è ě wù',
    '供': 'gōng gòng', '降': 'jiàng xiáng', '劲': 'jìn jìng', '禁': 'jìn jīn', '卷': 'juǎn juàn',
    '率': 'lǜ shuài', '模': 'mó mú', '宁': 'níng nìng', '挑': 'tiāo tiǎo', '呀': 'ya',
    '与': 'yǔ yù', '载': 'zài zǎi', '折': 'zhé zhē', '冲': 'chōng chòng',
    # HSK 5
    '弹': 'tán dàn', '冠': 'guān guàn', '曲': 'qū qǔ', '舍': 'shě shè', '吐': 'tǔ tù',
    '吓': 'xià hè', '仔': 'zǐ zǎi', '挣': 'zhèng zhēng', '涨': 'zhǎng zhàng', '扇': 'shàn shān',
    # HSK 6
    '挨': 'āi ái', '奔': 'bēn bèn', '藏': 'cáng zàng', '佛': 'fó fú', '露': 'lù lòu',
    '埋': 'mái mán', '铺': 'pū pù', '茄': 'qié jiā', '塞': 'sāi sè', '哇': 'wa wā',
    '晕': 'yūn yùn', '扎': 'zhā zā zhá', '症': 'zhèng zhēng', '钻': 'zuān zuàn',
    '盛': 'shèng chéng', '炸': 'zhà zhá', '磨': 'mó mò', '蒙': 'méng mēng měng', '杆': 'gān gǎn',
    # HSK 7–9
    '曝': 'bào pù', '泊': 'bó pō', '卜': 'bǔ bo', '刹': 'shā chà', '揣': 'chuāi chuǎi',
    '逮': 'dǎi dài', '甸': 'diàn', '缝': 'féng fèng', '杠': 'gàng', '哄': 'hǒng hōng',
    '哗': 'huá huā', '晃': 'huǎng huàng', '豁': 'huō huò', '贾': 'jiǎ gǔ', '潦': 'liáo',
    '咧': 'liě liē', '溜': 'liū liù', '笼': 'lóng lǒng', '仆': 'pú pū', '朴': 'pǔ',
    '呛': 'qiāng qiàng', '臊': 'sāo sào', '匙': 'chí shi', '伺': 'sì cì', '嗦': 'suō',
    '帖': 'tiē tiě tiè', '咽': 'yān yàn yè', '吁': 'xū yù', '爪': 'zhǎo zhuǎ', '琢': 'zhuó zuó',
    '削': 'xiāo xuē', '剥': 'bāo bō', '撒': 'sā sǎ', '扒': 'bā pá', '勒': 'lè lēi',
    '嚼': 'jiáo jué', '掺': 'chān', '幢': 'zhuàng', '颇': 'pō', '遛': 'liù', '闷': 'mèn mēn',
    '抹': 'mǒ mā mò', '拧': 'níng nǐng', '哦': 'ó ò', '劈': 'pī pǐ', '撇': 'piē piě',
    '翘': 'qiào qiáo', '攒': 'zǎn cuán', '粘': 'zhān nián', '拽': 'zhuài zhuāi', '钉': 'dīng dìng',
    '倔': 'juè jué', '壳': 'ké qiào', '框': 'kuàng', '搂': 'lǒu lōu', '刨': 'páo bào', '脊': 'jǐ',
}


def readings(c):
    if c in READINGS:
        return READINGS[c].split()
    from pypinyin import Style, pinyin
    return [pinyin(c, style=Style.TONE)[0][0]]


def level_chars(name):
    """字表文件的顺序（按拼音排）；字表外补进来的字（“入”）按读音插到合适的位置。"""
    lv = hsk_chars(hsk_words())
    level = LV[name]
    # 原始 2 级字表把“入”误作“人”（和 1 级重复）：去掉属于更低级别的重复字，再把“入”补进来
    base = [c for c in read_list(os.path.join(HSK_DIR, f'汉字_HSK{name}.txt'))
            if len(c) == 1 and lv[c] == level]
    extra = [c for c, l in lv.items() if l == level and c not in base]
    def key(c):  # 按主要读音的字母排，声调不计
        import unicodedata
        r = unicodedata.normalize('NFD', readings(c)[0])
        return ''.join(ch for ch in r if not unicodedata.combining(ch))
    for c in extra:
        i = next((i for i, b in enumerate(base) if key(b) > key(c)), len(base))
        base.insert(i, c)
    return base


CSS = """
@page { size: A4 portrait; margin: 0; }
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { width: 210mm; }
body { font-family: 'PY', sans-serif; color: #000; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.page { width: 210mm; height: 297mm; padding: 12mm 16mm 10mm; display: flex; flex-direction: column; page-break-after: always; }
.page:last-child { page-break-after: auto; }
.head { display: flex; justify-content: space-between; align-items: baseline; border-bottom: 0.6mm solid #000; padding-bottom: 2mm; margin-bottom: 1mm; }
.head h1 { font-family: 'AR PL UKai CN'; font-size: 9mm; font-weight: normal; letter-spacing: 0.5mm; }
.head h1 b { font-family: 'PY', sans-serif; font-weight: 700; font-size: 7.5mm; letter-spacing: 0; }
.head span { font-family: 'AR PL UKai CN'; font-size: 4.6mm; }
.cols { flex: 1; display: grid; grid-template-columns: 1fr 1fr; column-gap: 12mm; }
.col { display: grid; grid-template-rows: repeat(var(--rows), 1fr); }
.col + .col { border-left: 0.25mm solid #999; padding-left: 12mm; margin-left: -12mm; }
.row { display: grid; grid-template-columns: 9mm 14mm 1fr; align-items: center; border-bottom: 0.2mm dotted #999; }
.n { font-size: 2.9mm; color: #777; text-align: right; padding-right: 2.5mm; }
.c { font-family: 'AR PL UKai CN'; font-size: 9.4mm; line-height: 1; text-align: center; }
.p { font-size: 5.4mm; padding-left: 2.5mm; white-space: nowrap; }
.p i { font-style: normal; color: #555; padding: 0 1.2mm; }
.foot { text-align: center; font-size: 3.2mm; color: #555; padding-top: 1.5mm; }
"""


def font_faces(font_dir):
    if not font_dir:
        return "@font-face { font-family: 'PY'; src: local('DejaVu Sans'); }"
    css = open(glob.glob(os.path.join(font_dir, '*.css'))[0], encoding='utf-8').read()
    css = css.replace("font-family: 'Andika'", "font-family: 'PY'")
    for url in set(__import__('re').findall(r'url\((https://[^)]+)\)', css)):
        local = os.path.join(font_dir, url.rsplit('/', 1)[1])
        if os.path.exists(local):
            css = css.replace(url, 'file://' + local)
    return css


def build_html(name, chars, rows, font_dir):
    n = len(chars)
    per = 2 * rows
    pages = math.ceil(n / per)
    label = name.replace('-', '–')
    out = []
    for p in range(pages):
        cols = []
        for k in range(2):
            start = p * per + k * rows
            cells = []
            for i in range(start, min(start + rows, n)):
                c = chars[i]
                py = '<i>/</i>'.join(html.escape(r) for r in readings(c))
                cells.append(f'<div class="row"><span class="n">{i + 1}</span>'
                             f'<span class="c">{c}</span><span class="p">{py}</span></div>')
            cols.append(f'<div class="col">{"".join(cells)}</div>')
        out.append(f'<section class="page"><div class="head"><h1><b>HSK {label}</b> 级汉字</h1>'
                   f'<span>{n:,} 个字</span></div>'
                   f'<div class="cols" style="--rows:{rows}">{"".join(cols)}</div>'
                   f'<div class="foot">{p + 1} / {pages}</div></section>')
    return (f'<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><style>'
            f'{font_faces(font_dir)}{CSS}</style></head><body>{"".join(out)}</body></html>')


PRINT_JS = r"""
const { chromium } = require('playwright');
(async () => {
  const jobs = JSON.parse(process.argv[1]);
  const browser = await chromium.launch();
  const page = await browser.newPage();
  for (const [src, dst] of jobs) {
    await page.goto('file://' + src);
    await page.evaluate(() => document.fonts.ready);
    await page.pdf({ path: dst, format: 'A4', printBackground: true, preferCSSPageSize: true });
  }
  await browser.close();
})();
"""


def main():
    import json
    import subprocess
    ap = argparse.ArgumentParser()
    ap.add_argument('--pinyin-font-dir', default='')
    ap.add_argument('--out', default=os.path.join(HSK_DIR, 'pdf'))
    ap.add_argument('--levels', nargs='*', default=LEVELS, help='默认全部：1 2 3 4 5 6 7-9')
    ap.add_argument('--rows', type=int, default=25, help='每列几行')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        jobs = []
        for name in a.levels:
            chars = level_chars(name)
            src = os.path.join(tmp, f'hsk{name}.html')
            open(src, 'w', encoding='utf-8').write(build_html(name, chars, a.rows, a.pinyin_font_dir))
            dst = os.path.abspath(os.path.join(a.out, f'HSK{name}_汉字.pdf'))
            jobs.append([src, dst])
            print(f'HSK {name}: {len(chars)} 个字 → {dst}')
        # Python 版 Playwright 不一定装了，用 Node 版（npm 包 playwright）打印
        subprocess.run(['node', '-e', PRINT_JS, json.dumps(jobs)], check=True)


if __name__ == '__main__':
    main()
