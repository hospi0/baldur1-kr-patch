# -*- coding: utf-8 -*-
"""옛판 기준 번역(my files/번역)을 현재 추출본(my files/tsv)에 병합 — id 우선, 없으면 영어 문장으로
   python tools/merge_ko.py <프로젝트 폴더> <번역 파일 glob> <현재 추출 glob> <출력 tsv>"""
import sys, glob, os, collections
def load(pat):
    rows = []
    for f in sorted(glob.glob(pat)):
        for l in open(f, encoding='utf-8-sig').read().split('\n'):
            if not l.strip() or l.startswith('id\t'): continue
            p = l.split('\t'); rows.append(p + [''] * (3 - len(p)))
    return rows
def main(proj, tr_pat, cur_pat, out):
    tr = load(os.path.join(proj, tr_pat)); cur = load(os.path.join(proj, cur_pat))
    by_id = {r[0]: r for r in tr}; by_en = collections.defaultdict(list)
    new_ko = {}
    nf = os.path.join(proj, 'data', 'ko', 'new_lines_ko.tsv')
    if os.path.exists(nf):
        for l in open(nf, encoding='utf-8').read().split('\n')[1:]:
            if l.strip(): p = l.split('\t'); new_ko[p[0]] = p[1]
    for r in tr: by_en[r[1]].append(r)
    res = []; stat = collections.Counter(); changed = []; missing = []
    for cid, en, _ in cur:
        if cid in new_ko:                                            # 새 번역 파일(다시 뽑기로 영어 짝이 바뀐 줄 등)이 가장 우선
            res.append((cid, en, new_ko[cid])); stat['새 번역 파일'] += 1
        elif cid in by_id and by_id[cid][1] == en:
            res.append((cid, en, by_id[cid][2])); stat['id 일치'] += 1
        elif cid in by_id and en in by_en:                           # id 는 같은데 영어가 다른 문장 → 같은 영어의 옛 번역
            res.append((cid, en, by_en[en][0][2])); stat['영어 바뀜→같은 영어 번역'] += 1
        elif cid in by_id:
            o = by_id[cid]; res.append((cid, en, o[2])); stat['id 일치(영어 철자만 바뀜)'] += 1; changed.append((cid, o[1], en, o[2]))
        elif en in by_en:
            res.append((cid, en, by_en[en][0][2])); stat['영어로 일치'] += 1
        else:
            res.append((cid, en, '')); stat['번역 없음'] += 1; missing.append((cid, en))
    used = {r[0] for r in res}
    unused = [r for r in tr if r[0] not in {c[0] for c in cur} and r[1] not in {c[1] for c in cur}]
    open(out, 'w', encoding='utf-8', newline='\n').write('id\tEN\tKO\n' + ''.join('\t'.join(r) + '\n' for r in res))
    print(proj, dict(stat), '· 영어 바뀐 줄', len(changed), '· 안 쓰인 옛 번역', len(unused))
    return res, changed, missing, unused
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    res, ch, mi, un = main(*sys.argv[1:])
    for c in ch[:60]: print('바뀜', c[0], '|', c[1][:70], '→', c[2][:70])
    for m in mi: print('없음', m[0], '|', m[1][:100])
    for u in un[:40]: print('안씀', u[0], '|', u[1][:80])
