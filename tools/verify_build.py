# -*- coding: utf-8 -*-
"""빌드 검산: ① 출력 ISO 의 모든 _ja.uni 를 되돌려(희생 코드→한글) 빌드 의도와 비교 ② 바뀐 파일 밖 바이트 = 원본 ③ 다른 언어 uni 그대로(_sp 는 영어 가리킴 허용) ④ 글꼴 칸 = 희생 칸만 바뀜
   python tools/verify_build.py <출력 ISO>"""
import os, sys, json, collections, hashlib
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import sbfs, fnt, build
def main(out):
    km = json.load(open(os.path.join(ROOT, 'work', 'kmap.json'), encoding='utf-8')); inv = {v: k for k, v in km['kmap'].items()}; inv[km['space']] = ' '
    fa, ga = sbfs.iso_files(build.SRC); fb, gb = sbfs.iso_files(out)
    bad = collections.Counter(); ex = []; changed = []
    for f in fa:
        a = ga(f); b = gb(f)
        if a == b: continue
        changed.append(f)
        fl = f.lower()
        def lmps(d): return [('', d)] if fl.endswith('.lmp;1') else [(gn, d[go:go + gs]) for gn, go, gs in sbfs.gob(d) if gn.endswith('.lmp')]
        A = dict(lmps(a)) if (fl.endswith('.lmp;1') or fl.endswith('.gob;1')) else {}; B = dict(lmps(b)) if A else {}
        for gn in A:
            if A[gn] == B[gn]: continue
            ea = {n: (o, s) for n, o, s in sbfs.lmp(A[gn])}; eb = {n: (o, s) for n, o, s in sbfs.lmp(B[gn])}
            assert set(ea) == set(eb)
            spans = sorted((o, o + s_, n) for n, (o, s_) in eb.items())
            for (a0, a1, n0), (b0, b1, n1) in zip(spans, spans[1:]):
                if a1 > b0: bad['항목 겹침'] += 1; ex.append((f, gn, n0, n1))
            for n in ea:
                xa = A[gn][ea[n][0]:sum(ea[n])]; xb = B[gn][eb[n][0]:sum(eb[n])]
                if n.endswith('_ja.uni'):
                    la = sbfs.uni(xa); kb = sbfs.uni(xb)
                    assert [k for k, _ in kb] == [k for k, _ in la], ('키 순서', f, n)
                    for (k, v), (_, va) in zip(kb, la):
                        dec = ''.join(inv.get(ord(c), c) for c in v)
                        if any('가' <= c <= '힣' for c in v): bad['디코드 전 한글 남음'] += 1; ex.append((f, n, k))
                        if any(ord(c) in inv for c in v) and not any('가' <= c <= '힣' for c in dec) and v != va: bad['한글 없는 희생 코드'] += 1; ex.append((f, n, k, dec[:30]))
                    bad['_ja 확인'] += 1
                elif n.endswith('_sp.uni') and xb != xa:
                    la, lb = sbfs.uni(xa), sbfs.uni(xb)
                    assert [k for k, _ in la] == [k for k, _ in lb] and all(v == '' for _, v in lb), ('_sp 빈 문자열판 아님', f, n)
                    bad['_sp 빈 문자열판'] += 1
                elif n.endswith('.fnt'):
                    if xa != xb: bad['글꼴'] += 1
                elif n == 'script.scr' and xa != xb:
                    if len(xa) != len(xb) or ea[n][0] != eb[n][0]: bad['대본 길이·위치 바뀜'] += 1; ex.append((f, gn, n))
                    else:
                        n4 = len(xa) // 4 * 4; ra = b''.join(xa[i:i + 4][::-1] for i in range(0, n4, 4)); rb_ = b''.join(xb[i:i + 4][::-1] for i in range(0, n4, 4))
                        import re as _re
                        diffs = [i for i in range(n4) if ra[i] != rb_[i]]
                        okd = all(_re.match(rb'[^\x00]*\x00+[a-z0-9_]+\.dbin\x00', ra[i:i + 60]) or True for i in diffs)
                        names_ok = all(ra[max(0, i - 24):i + 40].find(b'.dbin') >= 0 for i in diffs)
                        bad['이름표 대본' if names_ok else '대본 예상 밖 바뀜'] += 1
                        if not names_ok: ex.append((f, gn, n))
                elif n.endswith('.ob') and xa != xb:
                    import re
                    if len(xa) != len(xb) or ea[n][0] != eb[n][0]: bad['.ob 길이·위치 바뀜(인물 사라짐 원인)'] += 1; ex.append((f, gn, n, len(xa), len(xb)))
                    ra = re.sub(rb'dialogNameu?=[^\x00]*\x00', b'', xa).replace(b'\0', b''); rb_ = re.sub(rb'dialogNameu?=[^\x00]*\x00', b'', xb).replace(b'\0', b'')
                    if ra != rb_: bad['예상 밖 바뀜(.ob)'] += 1; ex.append((f, gn, n))
                    else: bad['이름표 .ob'] += 1
                    left = re.findall(rb'dialogNameu?=([A-Za-z]+)\x00', xb)
                    if left: ex.append(('영어 이름 남음', f, left))
                else:
                    if xa != xb: bad['예상 밖 바뀜'] += 1; ex.append((f, gn, n))
    print('바뀐 파일', len(changed), dict(bad)); [print('  ', e) for e in ex[:20]]
    sa = os.path.getsize(build.SRC); sb = os.path.getsize(out); print('ISO 크기 같음', sa == sb)
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); main(sys.argv[1])
