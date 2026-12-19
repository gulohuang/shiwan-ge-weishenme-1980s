"""统计整套书的词汇量，并对照 HSK 3.0（2021）各级词表。

用法（在仓库根目录）：python3 孩子读本/tools/analyze.py
结果写进 孩子读本/统计/：summary.json、words.csv、articles.csv、volumes.csv、
general_hard_words.csv、formal_words.csv、subject_terms.csv。
"""
import collections
import csv
import json
import os
import re
import statistics

from common import LEVELS, LV, STAT_DIR, VOLS_DIR, hsk_chars, hsk_words, jieba_mod, readable

jieba = jieba_mod()
VOLS, OUT = VOLS_DIR, STAT_DIR
os.makedirs(OUT, exist_ok=True)
HAN = re.compile(r'^[\u4e00-\u9fff]+$')

word_level = hsk_words()
char_level = hsk_chars(word_level)


def known_set(level):
    return {w for w, l in word_level.items() if l <= level}


KNOWN = {L: known_set(L) for L in range(1, 8)}
_dec_cache = {}


def decomposable(tok, known, key):
    ck = (tok, key)
    if ck not in _dec_cache:
        _dec_cache[ck] = readable(tok, known)
    return _dec_cache[ck]


def word_ok(tok, level, lenient=True):
    if word_level.get(tok, 99) <= level:
        return True
    return lenient and decomposable(tok, KNOWN[level], level)


# ---- corpus ----------------------------------------------------------------
articles = []
for fn in sorted(os.listdir(VOLS)):
    if not fn.endswith('.js'):
        continue
    s = open(os.path.join(VOLS, fn), encoding='utf-8').read()
    obj = json.loads(s[s.index('=') + 1:].rstrip().rstrip(';'))
    vol = obj['meta']['name']
    subj = obj['meta']['subject']
    for a in obj['articles']:
        text = '\n'.join([a['title']] + a['paras'])
        articles.append({'vol': vol, 'subject': subj, 'n': a['n'], 'title': a['title'],
                         'summary': a.get('summary', ''), 'text': text})

tok_freq = collections.Counter()      # word token frequency
tok_vols = collections.defaultdict(set)
tok_subj = collections.defaultdict(set)
tok_arts = collections.defaultdict(set)
char_freq = collections.Counter()
sent_lens = []
art_rows = []
SENT_SPLIT = re.compile(r'[。！？；!?;…\n]+')

for idx, a in enumerate(articles):
    toks = [t for t in jieba.lcut(a['text'], HMM=False) if HAN.match(t)]
    a['toks'] = toks
    hanchars = [c for c in a['text'] if '\u4e00' <= c <= '\u9fff']
    a['nchars'] = len(hanchars)
    char_freq.update(hanchars)
    for t in toks:
        tok_freq[t] += 1
        tok_vols[t].add(a['vol'])
        tok_subj[t].add(a['subject'])
        tok_arts[t].add(idx)
    for sent in SENT_SPLIT.split('\n'.join(a['text'].split('\n')[1:])):
        n = sum(1 for c in sent if '\u4e00' <= c <= '\u9fff')
        if n >= 2:
            sent_lens.append(n)

total_tokens = sum(tok_freq.values())
total_chars = sum(char_freq.values())

summary = {
    'articles': len(articles),
    'volumes': len({a['vol'] for a in articles}),
    'han_chars_running': total_chars,
    'unique_chars': len(char_freq),
    'word_tokens': total_tokens,
    'unique_words': len(tok_freq),
    'article_chars_median': statistics.median(a['nchars'] for a in articles),
    'article_chars_mean': round(statistics.mean(a['nchars'] for a in articles)),
    'sentence_len_mean': round(statistics.mean(sent_lens), 1),
    'sentence_len_median': statistics.median(sent_lens),
    'sentences_over_30': round(sum(1 for x in sent_lens if x > 30) / len(sent_lens), 3),
    'sentences_over_20': round(sum(1 for x in sent_lens if x > 20) / len(sent_lens), 3),
    'hapax_words': sum(1 for c in tok_freq.values() if c == 1),
}

# ---- character profile -----------------------------------------------------
char_profile = []
for L in range(1, 8):
    uniq = sum(1 for c in char_freq if char_level.get(c) == L)
    cum_run = sum(n for c, n in char_freq.items() if char_level.get(c, 99) <= L)
    char_profile.append({'level': LEVELS[L - 1], 'unique_at_level': uniq,
                         'running_coverage_cum': round(cum_run / total_chars, 4)})
beyond_chars = {c: n for c, n in char_freq.items() if c not in char_level}
summary['unique_chars_beyond_hsk'] = len(beyond_chars)
summary['running_chars_beyond_hsk'] = round(sum(beyond_chars.values()) / total_chars, 4)

# char coverage by corpus-internal frequency rank
def coverage_curve(counter, total, targets=(0.8, 0.9, 0.95, 0.98, 0.99)):
    out, run, k = {}, 0, 0
    ts = list(targets)
    for _, n in counter.most_common():
        run += n
        k += 1
        while ts and run / total >= ts[0]:
            out[str(ts.pop(0))] = k
    return out

summary['chars_needed_for_coverage'] = coverage_curve(char_freq, total_chars)
summary['words_needed_for_coverage'] = coverage_curve(tok_freq, total_tokens)

# ---- word profile ----------------------------------------------------------
word_profile = []
for L in range(1, 8):
    uniq = sum(1 for w in tok_freq if word_level.get(w) == L)
    strict = sum(n for w, n in tok_freq.items() if word_level.get(w, 99) <= L)
    lenient = sum(n for w, n in tok_freq.items() if word_ok(w, L))
    uniq_unknown_lenient = sum(1 for w in tok_freq if not word_ok(w, L))
    word_profile.append({'level': LEVELS[L - 1], 'unique_at_level': uniq,
                         'running_cov_strict': round(strict / total_tokens, 4),
                         'running_cov_lenient': round(lenient / total_tokens, 4),
                         'unique_words_unknown_lenient': uniq_unknown_lenient})
summary['unique_words_not_in_hsk'] = sum(1 for w in tok_freq if w not in word_level)

# ---- per-article difficulty -------------------------------------------------
for idx, a in enumerate(articles):
    toks = a['toks']
    row = {'vol': a['vol'], 'n': a['n'], 'title': a['title'], 'han_chars': a['nchars'],
           'tokens': len(toks)}
    for L in (2, 3, 4, 5, 6, 7):
        unk = [t for t in toks if not word_ok(t, L)]
        row[f'cov_hsk{LEVELS[L-1]}'] = round(1 - len(unk) / max(1, len(toks)), 4)
        row[f'new_types_hsk{LEVELS[L-1]}'] = len(set(unk))
    art_rows.append(row)


def dist(key):
    vals = [r[key] for r in art_rows]
    return {'median': round(statistics.median(vals), 4),
            'share_ge_98': round(sum(v >= 0.98 for v in vals) / len(vals), 3),
            'share_ge_95': round(sum(v >= 0.95 for v in vals) / len(vals), 3),
            'share_ge_90': round(sum(v >= 0.90 for v in vals) / len(vals), 3)}


article_profile = {}
for L in ('2', '3', '4', '5', '6', '7-9'):
    d = dist(f'cov_hsk{L}')
    d['new_types_median'] = statistics.median(r[f'new_types_hsk{L}'] for r in art_rows)
    article_profile[f'HSK{L}'] = d

# ---- per-volume -------------------------------------------------------------
vol_rows = []
for vol in sorted({a['vol'] for a in articles}):
    va = [r for r in art_rows if r['vol'] == vol]
    vt = collections.Counter()
    for a in articles:
        if a['vol'] == vol:
            vt.update(a['toks'])
    vol_rows.append({'vol': vol, 'articles': len(va),
                     'han_chars': sum(r['han_chars'] for r in va),
                     'unique_words': len(vt),
                     'median_cov_hsk3': round(statistics.median(r['cov_hsk3'] for r in va), 4),
                     'median_cov_hsk4': round(statistics.median(r['cov_hsk4'] for r in va), 4),
                     'median_new_types_hsk3': statistics.median(r['new_types_hsk3'] for r in va),
                     'median_new_types_hsk4': statistics.median(r['new_types_hsk4'] for r in va)})

# ---- hard words: general (spread across subjects) vs subject terms ----------
n_subjects = len({a['subject'] for a in articles})
word_rows = []
for w, n in tok_freq.items():
    lvl = word_level.get(w)
    word_rows.append({'word': w, 'freq': n, 'hsk_level': LEVELS[lvl - 1] if lvl else '',
                      'readable_at': next((LEVELS[L - 1] for L in range(1, 8) if word_ok(w, L)), ''),
                                            'subjects': len(tok_subj[w]), 'volumes': len(tok_vols[w]),
                      'articles': len(tok_arts[w])})
word_rows.sort(key=lambda r: -r['freq'])


def hard_above(r, L):
    return r['readable_at'] == '' or LV[r['readable_at']] > L


general_hard = [r for r in word_rows if hard_above(r, 3) and r['subjects'] >= 7 and r['articles'] >= 15]
subject_terms = collections.defaultdict(list)
for r in word_rows:
    if hard_above(r, 4) and r['subjects'] <= 2 and r['articles'] >= 3:
        subj = next(iter(tok_subj[r['word']]))
        if r['subjects'] == 1:
            subject_terms[subj].append(r)

# ---- formal / written-style function words ----------------------------------
FORMAL = {
    '之所以': '……是因为', '由于': '因为', '因而': '所以', '因此': '所以', '即': '就是', '则': '就/却',
    '便': '就', '均': '都', '皆': '都', '其': '它的/他们的', '此': '这', '于': '在/对', '亦': '也',
    '与': '和', '及': '和', '以及': '和', '并': '而且/并且', '而': '可是/而且', '若': '如果', '如': '比如/像',
    '较': '比较', '甚至': '甚至', '极': '非常', '颇': '很', '该': '这个', '予以': '（删）', '加以': '（删）',
    '进行': '（换成具体动词）', '具有': '有', '能够': '能', '称为': '叫做', '所谓': '人们说的', '一般': '通常',
    '某些': '一些', '大量': '很多', '逐渐': '慢慢地', '显著': '明显', '依靠': '靠', '呈': '是/显出',
    '造成': '让/使', '形成': '变成', '促使': '让', '致使': '让', '从而': '这样就', '然而': '可是',
    '仍': '还', '仍然': '还是', '尚': '还', '故': '所以', '凡': '只要是', '乃': '是', '系': '是',
    '象': '像', '好象': '好像', '不象': '不像', '那末': '那么',
}
formal_rows = []
for w, alt in FORMAL.items():
    n = tok_freq.get(w, 0)
    if n:
        formal_rows.append({'word': w, 'freq': n, 'per_10k_chars': round(n / total_chars * 1e4, 1),
                            'hsk_level': LEVELS[word_level[w] - 1] if w in word_level else '',
                            'spoken_alternative': alt})
formal_rows.sort(key=lambda r: -r['freq'])

# ---- write outputs ----------------------------------------------------------
def write_csv(name, rows):
    if not rows:
        return
    with open(os.path.join(OUT, name), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


write_csv('words.csv', word_rows)
write_csv('articles.csv', sorted(art_rows, key=lambda r: -r['cov_hsk4']))
write_csv('volumes.csv', vol_rows)
write_csv('general_hard_words.csv', general_hard)
write_csv('formal_words.csv', formal_rows)
st_rows = []
for subj, rows in subject_terms.items():
    for r in rows[:40]:
        st_rows.append({'subject': subj, **r})
write_csv('subject_terms.csv', st_rows)

result = {'summary': summary, 'char_profile': char_profile, 'word_profile': word_profile,
          'article_profile': article_profile, 'volumes': vol_rows,
          'general_hard_top': [(r['word'], r['freq'], r['subjects'], r['readable_at'] or '-')
                               for r in general_hard[:80]],
          'subject_terms_top': {s: [(r['word'], r['freq']) for r in rows[:15]]
                                for s, rows in subject_terms.items()},
          'formal_top': [(r['word'], r['freq'], r['per_10k_chars'], r['hsk_level'] or '-')
                         for r in formal_rows[:40]],
          'top_beyond_chars': sorted(beyond_chars.items(), key=lambda x: -x[1])[:60],
          'sentence_len_hist': {k: sum(1 for x in sent_lens if lo <= x <= hi)
                                for k, (lo, hi) in {'2-10': (2, 10), '11-20': (11, 20),
                                                    '21-30': (21, 30), '31-50': (31, 50),
                                                    '51+': (51, 10**6)}.items()}}
json.dump(result, open(os.path.join(OUT, 'summary.json'), 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)
print('已写入', OUT)
