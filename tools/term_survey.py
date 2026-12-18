# -*- coding: utf-8 -*-
"""두 편 병합본에서 고유명사 후보 → 번역 표기 후보(공통 한글 낱말) 표 — 1·2편 통일 검사용"""
import sys, re, collections
STOP = set('I A The This That These Those You Your We Our He She It They My Me What Where When Why How Who Yes No Now Well Good Then There Here But And Or If So Not Do Does Did Is Are Was Were Be Have Has Had Let Thank Thanks Please Oh Ah Hmm Very Come Go Take Give Get Press Use Select Move Exit Return Enter Find Kill Bring Talk Speak Hello Greetings Farewell Perhaps Maybe Indeed Of In On At To For With From By As All Any Some One Two Three Four Five Ten First Second Third New Old Great Ok OK Okay Just Only Even Still Yet Also'.split())
def load(p):
    return [l.split('\t') for l in open(p, encoding='utf-8').read().split('\n')[1:] if l]
def terms(en):
    out = set()
    for m in re.finditer(r"(?<![A-Za-z'])([A-Z][a-z'’]+(?:[ -](?:of|the|de)?[ -]?[A-Z][a-z'’]+)*)", en):
        t = m.group(1).replace('’', "'")
        if t.split()[0] in STOP and len(t.split()) == 1: continue
        if t.split()[0] in STOP: t = ' '.join(t.split()[1:])
        if len(t) >= 3: out.add(t)
    return out
def kwords(ko): return set(w for w in re.findall(r'[가-힣]{2,}', ko))
def strip_josa(w):
    for j in ('으로써','에게서','으로','에서','에게','까지','부터','처럼','보다','하고','이랑','과','와','은','는','이','가','을','를','의','에','도','만','께','로','야','여','이여'):
        if w.endswith(j) and len(w) - len(j) >= 2: return w[:-len(j)]
    return w
def survey(rows):
    occ = collections.defaultdict(list)
    for i, en, ko in rows:
        for t in terms(en): occ[t].append(ko)
    res = {}
    for t, kos in occ.items():
        c = collections.Counter()
        for ko in kos: c.update(set(strip_josa(w) for w in kwords(ko)))
        res[t] = (len(kos), c.most_common(4))
    return res
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    r1 = survey(load(sys.argv[1])); r2 = survey(load(sys.argv[2]))
    allt = sorted(set(r1) | set(r2), key=lambda t: -(r1.get(t, (0,))[0] + r2.get(t, (0,))[0]))
    with open(sys.argv[3], 'w', encoding='utf-8') as f:
        f.write('용어\t1편 수\t1편 표기 후보\t2편 수\t2편 표기 후보\n')
        for t in allt:
            a = r1.get(t, (0, [])); b = r2.get(t, (0, []))
            if a[0] + b[0] < 2: continue
            f.write('%s\t%d\t%s\t%d\t%s\n' % (t, a[0], ' '.join('%s(%d)' % x for x in a[1]), b[0], ' '.join('%s(%d)' % x for x in b[1])))
    print('용어 후보', sum(1 for t in allt if r1.get(t,(0,))[0]+r2.get(t,(0,))[0] >= 2))
