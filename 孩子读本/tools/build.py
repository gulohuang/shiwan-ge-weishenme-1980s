"""生成孩子读本网页：网页/index.html（目录）和每册一页 网页/<册>.html。

用法（在仓库根目录）：python3 孩子读本/tools/build.py
网页文件夹可以直接用浏览器打开，也可以整个发布。
"""
import html
import os

from common import (KIDS, TARGET_LEVEL, VOL_ORDER, article_path, han_len, hsk_words, jieba_mod,
                    load_volume, parse_articles, readable, tokens)

WEB = os.path.join(KIDS, '网页')
E = html.escape
jieba = jieba_mod()
known = {w for w, l in hsk_words().items() if l <= TARGET_LEVEL}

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
          '每篇两三百字、只有几个生词。生词上方标拼音，可以只标第一次、每次都标或隐藏，还能放大字号。'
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
  <span class="lbl">生词拼音</span>
  <div class="seg" id="py">
   <button type="button" data-v="py-first" aria-pressed="true">第一次标</button>
   <button type="button" data-v="py-all" aria-pressed="false">每次都标</button>
   <button type="button" data-v="py-none" aria-pressed="false">不标</button>
  </div>
  <span class="lbl">字号</span>
  <div class="seg" id="fs">
   <button type="button" data-v="20px" aria-pressed="false">小</button>
   <button type="button" data-v="22px" aria-pressed="true">中</button>
   <button type="button" data-v="26px" aria-pressed="false">大</button>
  </div>
 </div>
</div>"""
HOW = """<ol class="how">
 <li><b>先认生词</b>读之前，和孩子一起看右边的生词表，读拼音、说意思。</li>
 <li><b>大人先读一遍</b>第一遍由大人读给孩子听，孩子用手指着字跟着看。</li>
 <li><b>孩子自己读</b>第二遍让孩子自己读。熟悉了，就把拼音换成“不标”。</li>
 <li><b>想一想</b>读完回答“想一想”，可以对照给家长的参考答案。有的篇还有小实验。</li>
</ol>"""
FOOT = """<footer class="band">
 <div class="wrap">
  <p><b>怎么检查的：</b>每篇的标题、正文、问题和生词解释，都按 HSK 3.0（2021 年《国际中文教育中文水平等级标准》）1–3 级的 2,245 个词逐词核对。只有 HSK 1–3 级的词和每篇列出的生词，或者由它们组成的词，才算“能读懂”。分词用的是 jieba。原文的覆盖率是用同样方法算出来的。</p>
  <p><b>改写原则：</b>保留每篇的问题和核心答案，以及生活里的例子；删掉学科术语、长串名词和数字；句子尽量不超过 20 个字；书面语换成口语，比如“由于”换成“因为”，“象”换成“像”；过时或不准确的科学内容已经更正，有改动的篇目都附了说明。</p>
  <p>拼音按《现代汉语词典》标注，轻声不标声调，比如“星星 xīng xing”“耳朵 ěr duo”。原文来自 1980 年代版《十万个为什么》电子化项目。</p>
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


def mark(text, targets, seen):
    if not targets:
        return E(text)
    import re
    pat = re.compile('|'.join(map(re.escape, sorted(targets, key=len, reverse=True))))
    out, pos = [], 0
    for m in pat.finditer(text):
        out.append(E(text[pos:m.start()]))
        w = m.group(0)
        out.append(ruby(w, targets[w], w not in seen))
        seen.add(w)
        pos = m.end()
    out.append(E(text[pos:]))
    return ''.join(out)


def original_stats(orig):
    text = '\n'.join([orig['title']] + orig['paras'])
    toks = tokens(jieba, text)
    unk = [t for t in toks if not readable(t, known)]
    return han_len(text), round(100 * (1 - len(unk) / max(1, len(toks)))), len(set(unk))


def article_html(stem, vname, a, orig):
    tg = {t['word']: t['py'] for t in a['targets']}
    seen = set()
    title = mark(a['title'], tg, seen)
    body = ''.join(f'<p>{mark(p, tg, seen)}</p>' for p in a['paras'])
    words = ''.join(
        f'<li><b>{E(t["word"])}</b><span class="py">{E(t["py"])}</span><span class="ex">{E(t["explain"])}</span></li>'
        for t in a['targets']) or '<li><span class="ex">这篇没有生词，全部是 HSK 1–3 的词。</span></li>'
    chars = han_len(''.join([a['title']] + a['paras']))
    oc, ocov, ounk = original_stats(orig)
    note = f'<p class="note"><b>改动说明</b>{E(a["note"])}</p>' if a['note'] else ''
    return f"""
<article id="n{a["n"]}">
 <div class="meta"><span class="no">第 {a["n"]} 篇</span><span class="subj">{E(vname)}</span></div>
 <h2>{title}</h2>
 <div class="cols">
  <div class="text">{body}
   <div class="think"><b>想一想</b><p>{E(a["question"])}</p>
    <details><summary>参考答案（给家长）</summary><p>{E(a["answer"])}</p></details></div>
  </div>
  <aside class="words"><h3>这篇的生词 · {len(a["targets"])} 个</h3><ul>{words}</ul></aside>
 </div>
 <div class="src">
  <div class="bar"><span>原文 {oc} 字 · HSK 3 能读懂 {ocov}% · 生词 {ounk} 个</span><i style="width:{ocov}%"></i></div>
  <div class="bar now"><span>改写 {chars} 字 · HSK 3 能读懂 100% · 生词 {len(a["targets"])} 个</span><i style="width:100%"></i></div>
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


main()
