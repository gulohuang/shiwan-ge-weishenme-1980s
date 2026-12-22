"""孩子读本工具的公共部分：路径、HSK 词表、分词与“能不能读懂”的判断、文章文件的读写。"""
import json
import logging
import os
import re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
KIDS = os.path.join(ROOT, '孩子读本')
VOLS_DIR = os.path.join(ROOT, '电子版', 'data', 'vols')
ART_DIR = os.path.join(KIDS, '文章')
HSK_DIR = os.path.join(KIDS, 'hsk')
STAT_DIR = os.path.join(KIDS, '统计')

LEVELS = ['1', '2', '3', '4', '5', '6', '7-9']
LV = {name: i + 1 for i, name in enumerate(LEVELS)}
HAN = re.compile(r'^[\u4e00-\u9fff]+$')
VOL_ORDER = ['动物_1', '动物_2', '植物_1', '植物_2', '天文_1', '地学_1', '气象_1',
             '物理_1', '物理_2', '化学_1', '化学_2', '医学_1', '医学_2', '数学_1']
TARGET_LEVEL = 3          # 改写目标：HSK 3
MAX_TARGETS = 5           # 每篇最多 5 个生词
MAX_SENTENCE = 30         # 单句超过 30 字算不合格（建议不超过 20）


def han_len(s):
    return sum(1 for c in s if '\u4e00' <= c <= '\u9fff')


def read_list(path):
    return [w.strip() for w in open(path, encoding='utf-8').read().split('\n') if w.strip()]


def hsk_words():
    """词 -> HSK 级别（1..7，7 表示 7-9 级）。"""
    lv = {}
    for name in LEVELS:
        for w in read_list(os.path.join(HSK_DIR, f'词汇_HSK{name}.txt')):
            if HAN.match(w):
                lv.setdefault(w, LV[name])
    return lv


def hsk_chars(word_level=None):
    lv = {}
    for name in LEVELS:
        for c in read_list(os.path.join(HSK_DIR, f'汉字_HSK{name}.txt')):
            if len(c) == 1:
                lv.setdefault(c, LV[name])
    # 原始 2 级字表里的“入”误作“人”（和 1 级重复，只有 2999 个不同的字）：词表里出现、字表里没有的字，按所在词的级别补上
    for w, l in sorted((word_level or hsk_words()).items(), key=lambda x: x[1]):
        for c in w:
            lv.setdefault(c, l)
    return lv


def jieba_mod():
    import jieba
    jieba.setLogLevel(logging.ERROR)
    return jieba


def tokens(jieba, text):
    return [t for t in jieba.lcut(text, HMM=False) if HAN.match(t)]


def readable(tok, vocab):
    """tok 能否完全拆成 vocab 里的词（“这时”= 这 + 时 也算认识）。"""
    n = len(tok)
    ok = [True] + [False] * n
    for i in range(1, n + 1):
        for j in range(max(0, i - 6), i):
            if ok[j] and tok[j:i] in vocab:
                ok[i] = True
                break
    return ok[n]


def load_volume(stem):
    s = open(os.path.join(VOLS_DIR, f'{stem}.js'), encoding='utf-8').read()
    return json.loads(s[s.index('=') + 1:].rstrip().rstrip(';'))


def volume_names():
    out = {}
    for stem in VOL_ORDER:
        meta = load_volume(stem)['meta']
        out[stem] = meta['name']
    return out


# ---- 文章文件格式 ------------------------------------------------------------
# 每册一个文件：文章/<册>.txt。一篇以“@篇号”开头，下面每行一个字段：
#   题 标题
#   词 生词 | 拼音 | 解释        （0–5 行）
#   文 一段正文                  （多行）
#   问 想一想
#   答 参考答案（给家长，不限词汇）
#   注 改动说明（可选，给家长）
# “#”开头的行是注释。

def parse_articles(path):
    arts, cur = [], None
    if not os.path.exists(path):
        return arts
    for ln, raw in enumerate(open(path, encoding='utf-8'), 1):
        line = raw.rstrip('\n').strip()
        if not line or line.startswith('#'):
            continue
        if line.startswith('@'):
            cur = {'n': int(line[1:].strip()), 'title': '', 'targets': [], 'paras': [],
                   'question': '', 'answer': '', 'note': '', 'line': ln}
            arts.append(cur)
            continue
        key, _, val = line.partition(' ')
        val = val.strip()
        if cur is None:
            raise ValueError(f'{path}:{ln}: 在“@篇号”之前出现内容')
        if key == '题':
            cur['title'] = val
        elif key == '词':
            parts = [p.strip() for p in val.split('|')]
            if len(parts) != 3:
                raise ValueError(f'{path}:{ln}: 词 行要写成“生词 | 拼音 | 解释”')
            cur['targets'].append({'word': parts[0], 'py': parts[1], 'explain': parts[2]})
        elif key == '文':
            cur['paras'].append(val)
        elif key == '问':
            cur['question'] = val
        elif key == '答':
            cur['answer'] = val
        elif key == '注':
            cur['note'] = val
        else:
            raise ValueError(f'{path}:{ln}: 不认识的字段“{key}”')
    return arts


def article_path(stem):
    return os.path.join(ART_DIR, f'{stem}.txt')
