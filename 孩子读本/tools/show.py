"""显示原文，方便对照改写。

用法（在仓库根目录）：
  python3 孩子读本/tools/show.py 动物_1 1-10        # 第 1–10 篇原文
  python3 孩子读本/tools/show.py 动物_1 --todo 10   # 还没改写的前 10 篇
"""
import argparse

from common import article_path, load_volume, parse_articles

ap = argparse.ArgumentParser()
ap.add_argument('vol')
ap.add_argument('range', nargs='?', default='')
ap.add_argument('--todo', type=int, default=0)
args = ap.parse_args()

vol = load_volume(args.vol)
done = {a['n'] for a in parse_articles(article_path(args.vol))}
arts = vol['articles']
if args.range:
    lo, _, hi = args.range.partition('-')
    lo, hi = int(lo), int(hi or lo)
    arts = [a for a in arts if lo <= a['n'] <= hi]
if args.todo:
    arts = [a for a in arts if a['n'] not in done][:args.todo]
print(f'# {vol["meta"]["name"]}（{args.vol}）共 {len(vol["articles"])} 篇，已改写 {len(done)} 篇')
for a in arts:
    mark = '（已改写）' if a['n'] in done else ''
    print(f'\n=== 第{a["n"]}篇 {a["title"]} [{a["chars"]}字]{mark}')
    for p in a['paras']:
        print(p)
