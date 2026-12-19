"""检查改写稿：每篇都要做到 HSK 3 + 本篇生词 100% 能读懂。

用法（在仓库根目录）：
  python3 孩子读本/tools/check.py                 # 检查全部已改写的文章，并显示进度
  python3 孩子读本/tools/check.py 动物_1 天文_1    # 只检查这几册
  python3 孩子读本/tools/check.py 动物_1:1-20     # 只检查第 1–20 篇
  python3 孩子读本/tools/check.py --text 某文.txt --allow 竹子,竹笋   # 检查任意一段文字
有不合格的文章时退出码为 1。
"""
import argparse
import collections
import re
import sys

from common import (MAX_SENTENCE, MAX_TARGETS, TARGET_LEVEL, VOL_ORDER, article_path, han_len,
                    hsk_words, jieba_mod, load_volume, parse_articles, readable, tokens)

ap = argparse.ArgumentParser()
ap.add_argument('vols', nargs='*')
ap.add_argument('--level', type=int, default=TARGET_LEVEL)
ap.add_argument('--text')
ap.add_argument('--allow', default='')
ap.add_argument('-q', '--quiet', action='store_true', help='只显示不合格的篇目和进度')
args = ap.parse_args()

jieba = jieba_mod()
wl = hsk_words()
known = {w for w, l in wl.items() if l <= args.level}
SENT = re.compile(r'[。！？；…\n]+')
TONE = {c: (b, t) for b, row in {'a': 'āáǎà', 'e': 'ēéěè', 'i': 'īíǐì', 'o': 'ōóǒò', 'u': 'ūúǔù', 'ü': 'ǖǘǚǜ'}.items()
        for t, c in enumerate(row, 1)}


def syllable_key(s):
    base, tone = [], 0
    for c in s:
        if c in TONE:
            b, tone = TONE[c]
            base.append(b)
        else:
            base.append(c)
    return ''.join(base), tone


def pinyin_warn(word, py):
    try:
        from pypinyin import Style, pinyin
    except ImportError:
        return None
    auto = [x[0] for x in pinyin(word, style=Style.TONE, heteronym=False)]
    mine = py.split()
    if len(auto) != len(mine):
        return f'{word}: {py} / pypinyin {" ".join(auto)}'
    for a, m in zip(auto, mine):
        (ab, at), (mb, mt) = syllable_key(a), syllable_key(m)
        if ab != mb or (mt and at != mt):
            return f'{word}: {py} / pypinyin {" ".join(auto)}'
    return None


def check_text(text, side, targets, extra_known=()):
    vocab = known | set(targets) | set(extra_known)
    for w in targets:
        jieba.add_word(w)
    toks = tokens(jieba, text)
    unk = collections.Counter(t for t in toks if not readable(t, vocab))
    side_unk = collections.Counter(t for t in tokens(jieba, side) if not readable(t, vocab))
    slen = [han_len(s) for s in SENT.split(text) if han_len(s) >= 2]
    return toks, unk, side_unk, slen


if args.text:
    text = open(args.text, encoding='utf-8').read()
    allow = [w for w in args.allow.split(',') if w]
    toks, unk, _, slen = check_text(text, '', allow)
    cov = 1 - sum(unk.values()) / max(1, len(toks))
    print(f'HSK{args.level}  {han_len(text)} 字  能读懂 {cov:.1%}  生词: {dict(unk.most_common())}')
    print(f'句长：平均 {sum(slen) / max(1, len(slen)):.1f}，最长 {max(slen or [0])}')
    sys.exit(0 if not unk else 1)

sel = {}
for spec in (args.vols or VOL_ORDER):
    stem, _, rng = spec.partition(':')
    lo, hi = (map(int, rng.split('-')) if rng else (0, 10 ** 6))
    sel[stem] = (lo, hi)

bad_total, done_total, all_total = 0, 0, 0
for stem, (lo, hi) in sel.items():
    total = len(load_volume(stem)['articles'])
    arts = parse_articles(article_path(stem))
    seen = collections.Counter(a['n'] for a in arts)
    dup = [n for n, c in seen.items() if c > 1]
    done_total += len(seen)
    all_total += total
    lines = []
    if dup:
        lines.append(f'  重复的篇号：{dup}')
    for a in arts:
        if not lo <= a['n'] <= hi:
            continue
        tg = [t['word'] for t in a['targets']]
        body = '\n'.join([a['title']] + a['paras'])
        side = '\n'.join([a['question']] + [t['explain'] for t in a['targets']])
        toks, unk, side_unk, slen = check_text(body, side, tg)
        probs = []
        if not a['title'] or not a['paras']:
            probs.append('缺标题或正文')
        if not a['question'] or not a['answer']:
            probs.append('缺“问”或“答”')
        if len(tg) > MAX_TARGETS:
            probs.append(f'生词 {len(tg)} 个，超过 {MAX_TARGETS}')
        missing = [w for w in tg if w not in body]
        if missing:
            probs.append(f'生词没在正文里出现：{missing}')
        badpy = [t['word'] for t in a['targets'] if len(t['py'].split()) != len(t['word'])]
        if badpy:
            probs.append(f'拼音音节数和字数不一致：{badpy}')
        if unk:
            probs.append(f'正文有生词：{dict(unk.most_common())}')
        if side_unk:
            probs.append(f'问题/解释有生词：{dict(side_unk.most_common())}')
        if slen and max(slen) > MAX_SENTENCE:
            longest = max(SENT.split(body), key=han_len).strip()
            probs.append(f'有句子 {max(slen)} 字，超过 {MAX_SENTENCE}：{longest}')
        warns = [w for w in (pinyin_warn(t['word'], t['py']) for t in a['targets']) if w]
        cov = 1 - sum(unk.values()) / max(1, len(toks))
        if probs:
            bad_total += 1
            lines.append(f'  ✗ 第{a["n"]}篇 {a["title"]}  ({han_len(body)}字, {cov:.1%})')
            lines += [f'      - {p}' for p in probs]
        elif not args.quiet:
            lines.append(f'  ✓ 第{a["n"]}篇 {a["title"]}  ({han_len(body)}字, 生词{len(tg)}, 最长句{max(slen or [0])})')
        if warns and not args.quiet:
            lines.append(f'      · 拼音请核对：{"；".join(warns)}')
    print(f'{stem}: 已改写 {len(seen)}/{total}')
    print('\n'.join(lines)) if lines else None
print(f'合计：已改写 {done_total}/{all_total} 篇，不合格 {bad_total} 篇')
sys.exit(1 if bad_total else 0)
