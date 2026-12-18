# -*- coding: utf-8 -*-
r"""발더스 게이트 다크 얼라이언스(PS2, 스노블라인드 엔진) 묶음·글 읽기 (2026-12-18)
  LMP : u32 개수 + 항목 64 B(이름 56 · u32 위치 · u32 크기)
  GOB : 항목 40 B(이름 32 · u32 위치 · u32 크기) 이름이 빌 때까지 — 안에 LMP 들
  .uni: [키 ASCII NUL][2바이트 정렬][글 UTF-16LE 0000] 반복
  python tools/sbfs.py scan <iso>   — 모든 .uni 목록·분량"""
import io, struct, sys, collections


def lmp(b):
    n, = struct.unpack_from('<I', b, 0); out = []
    for k in range(n):
        nm = b[4 + 64 * k:4 + 64 * k + 56].split(b'\0')[0].decode('latin1')
        off, sz = struct.unpack_from('<II', b, 4 + 64 * k + 56); out.append((nm, off, sz))
    return out


def gob(b):
    out = []; i = 0
    while True:
        nm = b[i:i + 32].split(b'\0')[0]
        if not nm: break
        off, sz = struct.unpack_from('<II', b, i + 32); out.append((nm.decode('latin1'), off, sz)); i += 40
    return out


def uni(b):
    """[(키, 글)]"""
    out = []; p = 0
    while p < len(b):
        e = b.index(b'\0', p); key = b[p:e].decode('latin1'); p = e + 1
        if p & 1: p += 1
        q = p
        while b[q:q + 2] != b'\0\0': q += 2
        out.append((key, b[p:q].decode('utf-16-le'))); p = q + 2
        while p < len(b) and b[p] == 0: p += 1
    return out


def iso_files(path):
    import pycdlib
    iso = pycdlib.PyCdlib(); iso.open(path); out = []
    for root, dirs, files in iso.walk(iso_path='/'):
        for f in files: out.append(root.rstrip('/') + '/' + f)
    def get(p):
        b = io.BytesIO(); iso.get_file_from_iso_fp(b, iso_path=p); return b.getvalue()
    return out, get


def all_uni(path):
    """[(디스크 파일, 묶음 경로, .uni 이름, [(키, 글)])]"""
    files, get = iso_files(path); res = []
    for f in files:
        fl = f.lower()
        if fl.endswith('.lmp;1'):
            d = get(f)
            for nm, off, sz in lmp(d):
                if nm.endswith('.uni'): res.append((f, '', nm, uni(d[off:off + sz])))
        elif fl.endswith('.gob;1'):
            d = get(f)
            for gn, go, gs in gob(d):
                if not gn.endswith('.lmp'): continue
                L = d[go:go + gs]
                for nm, off, sz in lmp(L):
                    if nm.endswith('.uni'): res.append((f, gn, nm, uni(L[off:off + sz])))
    return res


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    R = all_uni(sys.argv[2]); lang = collections.Counter(); chars = collections.Counter(); lines = collections.Counter()
    for f, g, nm, kv in R:
        l = nm.rsplit('.', 1)[0].rsplit('_', 1)[-1]; l = l if l in ('fr', 'ge', 'it', 'ja', 'sp') else 'en'
        lang[l] += 1; lines[l] += len(kv); chars[l] += sum(len(v) for k, v in kv)
    for l in lang: print(l, '파일', lang[l], '줄', lines[l], '글자', chars[l])
