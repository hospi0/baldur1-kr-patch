# -*- coding: utf-8 -*-
"""병합본 KO 토큰을 «일본어 원문» 기준으로 검사 — 서식 %…, 단추 기호({ } ~ | 와 0x80~0x9F), ESC 제어(0x1B..), 그 밖 제어문자
   python tools/check_tokens_ja.py <ISO> <병합본 tsv> [고친 출력]"""
import sys, re, collections, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import ja_ids
FMT = re.compile(r'%[-+ 0#]*\d*(?:\.\d+)?[sdcfuxX%]')
BTN = re.compile(r'[{}~|\x80-\x9f]')
CTL = re.compile(r'[\x00-\x09\x0b-\x1f]')
def unesc(s): return s.replace('\\n', '\n').replace('\\t', '\t').replace('\\\\', '\\')
def main(iso, path, out=None):
    J = ja_map = ja_ids.ja_map(iso)
    rows = [l.split('\t') for l in open(path, encoding='utf-8').read().split('\n')[1:] if l]
    bad = collections.defaultdict(list); fixed = []
    for i, en, ko in rows:
        ja = J.get(i); ko_ = unesc(ko)
        if ja is None: bad['일본어 없음'].append(i); fixed.append((i, en, ko)); continue
        if collections.Counter(FMT.findall(ja)) != collections.Counter(FMT.findall(ko_)): bad['서식'].append((i, FMT.findall(ja), FMT.findall(ko_), ko[:70]))
        bj, bk = BTN.findall(ja), BTN.findall(ko_)
        if bj != bk:
            if len(bj) == len(bk) and bj:            # 개수 같으면 일본어 배정 순서대로 갈아끼움(일본판 단추 배정)
                it = iter(bj); ko_ = BTN.sub(lambda m: next(it), ko_); bad['단추 갈아끼움'].append((i, bk, bj))
            else: bad['단추 개수'].append((i, bj, bk, ko[:70]))
        cj, ck = CTL.findall(ja), CTL.findall(ko_)
        if collections.Counter(cj) != collections.Counter(ck): bad['제어'].append((i, [hex(ord(c)) for c in cj], [hex(ord(c)) for c in ck], ko[:50]))
        fixed.append((i, en, ko_.replace('\\', '\\\\').replace('\n', '\\n').replace('\t', '\\t')))
    for k, v in bad.items():
        print('■', k, len(v))
        for x in v[:40]: print('   ', x)
    if out: open(out, 'w', encoding='utf-8', newline='\n').write('id\tEN\tKO\n' + ''.join('\t'.join(r) + '\n' for r in fixed))
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); main(*sys.argv[1:])
