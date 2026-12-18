# -*- coding: utf-8 -*-
r"""번역 TSV 뽑기(2026-12-18) — 바탕 = 일본판(화면에 나오는 건 *_ja.uni), 원문 = 영어(같은 키)
  1편: 영어 = 일본판 디스크 안 무접미 .uni · 2편: 영어 = 북미판 ISO 의 .uni(키 대소문자 무시 짝)
  my files/tsv/<접두>_NNN.tsv (18KB) — 열: id(uni이름:키) · EN · KO (하스피 12-18 «영어 원문으로만»)
  · 영어 짝 없는 일본판 전용 줄은 TSV 에 넣지 않고 data/ja_only.tsv
  · 같은 EN+JA 짝은 한 번만(data/dups.tsv 로 나머지 id → 대표 id) · 줄바꿈 \n, 탭 \t 로
  python tools/extract.py <일본판 ISO> <접두> [영어 ISO]"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); import sbfs
LIMIT = 18 * 1024
LANGS = ('fr', 'ge', 'it', 'ja', 'sp')
import re
RACE = re.compile(r'_(human|elf|dwarf)$', re.I)   # 일본판만 주인공 선택지를 종족별로 나눔(_o1_human 등) → 영어 _o1 과 짝, 번역은 한 번(빌더가 세 칸에 같이)


def esc(s): return s.replace('\\', '\\\\').replace('\n', '\\n').replace('\t', '\\t').replace('\r', '\\r')


def occurrences(iso):
    """[(사본 이름, uni 기본이름, 언어, {키: 글})] — 사본 이름 = GOB/LMP 파일 이름(확장자 뺀 대문자)"""
    out = []
    for f, g, nm, kv in sbfs.all_uni(iso):
        base = nm.rsplit('.', 1)[0]; l = base.rsplit('_', 1)[-1]
        if l in LANGS: base = base[:-len(l) - 1]
        else: l = 'en'
        src = f.split('/')[-1].split(';')[0].rsplit('.', 1)[0].upper()
        if src.endswith('_UK'): continue                                # GTEXT_UK.LMP = 실행 파일이 안 읽는 옛 사본(1편 ELF 는 «gtext.lmp»만)
        out.append((src, base.lower(), l, dict(kv)))
    return out


def table(iso):
    """{(기본이름, 언어): [(사본, {키: 글})…]} — 첫 항목 = 기준 사본(같은 이름 묶음 파일 «GTEXT.LMP» 우선, 12-18 UK 사본 옛 번역 사고)"""
    T = {}
    for src, base, l, kv in occurrences(iso): T.setdefault((base, l), []).append((src, kv))
    for (base, l), c in T.items(): c.sort(key=lambda x: (x[0] != base.upper(), x[0].endswith('_UK'), x[0]))
    return T


def main(jp_iso, stem, en_iso=None):
    T = table(jp_iso); E = table(en_iso) if en_iso else T
    rows, seen, dups, jaonly = [], {}, [], []
    def en_of(base, src, k):
        c = E.get((base, 'en'), [])
        for s_, kv in sorted(c, key=lambda x: x[0] != src):          # 같은 사본의 영어 먼저, 없으면 기준 사본
            ci = {kk.lower(): v for kk, v in kv.items()}
            for kk in (k, RACE.sub('', k)):
                e = kv.get(kk, ci.get(kk.lower(), ''))
                if e: return e
        return ''
    for (base, l), copies in sorted(T.items()):
        if l != 'ja': continue
        main_src, main_kv = copies[0]
        todo = [(main_src, k, v, '%s:%s' % (base, k)) for k, v in main_kv.items()]
        for src, kv in copies[1:]:                                   # 내용이 다른 사본은 사본 이름 붙여 따로
            for k, v in kv.items():
                if main_kv.get(k) != v: todo.append((src, k, v, '%s@%s:%s' % (base, src, k)))
        for src, k, ja, i in todo:
            if not ja.strip(): continue
            e = en_of(base, src, k)
            if not e.strip(): jaonly.append('%s\t%s\n' % (esc(i), esc(ja))); continue
            if e in seen: dups.append('%s\t%s\n' % (esc(i), esc(seen[e]))); continue
            seen[e] = i; rows.append('%s\t%s\t\n' % (esc(i), esc(e)))
    os.makedirs(os.path.join(ROOT, 'data'), exist_ok=True)
    open(os.path.join(ROOT, 'data', 'dups.tsv'), 'w', encoding='utf-8', newline='\n').write('# 같은 영어 문장 id\t번역을 가져올 id\n' + ''.join(dups))
    open(os.path.join(ROOT, 'data', 'ja_only.tsv'), 'w', encoding='utf-8', newline='\n').write('# 영어 짝 없는 일본판 전용 줄 id\t일본어\n' + ''.join(jaonly))
    outdir = os.path.join(ROOT, 'my files', 'tsv'); os.makedirs(outdir, exist_ok=True)
    for f in os.listdir(outdir):
        if f.startswith(stem + '_') and f.endswith('.tsv'): os.remove(os.path.join(outdir, f))
    head = 'id\tEN\tKO\n'; files, cur, size = [], [], len(head.encode())
    for r in rows:
        n = len(r.encode())
        if cur and size + n > LIMIT: files.append(cur); cur, size = [], len(head.encode())
        cur.append(r); size += n
    if cur: files.append(cur)
    for k, rs in enumerate(files, 1):
        open(os.path.join(outdir, '%s_%03d.tsv' % (stem, k)), 'w', encoding='utf-8', newline='\n').write(head + ''.join(rs))
    print('번역 줄 %d · 같은 문장 %d · 영어 없는 일본판 전용 줄 %d · TSV %d개' % (len(rows), len(dups), len(jaonly), len(files)))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); main(*sys.argv[1:])
