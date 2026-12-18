# -*- coding: utf-8 -*-
r"""발더스 게이트 다크 얼라이언스 1편(PS2 일본판) 한글 빌드 (2026-12-18~)
  원본 = D:\hospi\My Documents\한글패치\PS2\ps2\Baldur's Gate - Dark Alliance (Japan).iso (읽기만) → 출력 ISO 제자리 쓰기(파일 크기·위치 그대로)
  글: data/ko/final_ko.tsv(하스피 번역 병합·용어 통일) + ja_only_ko.tsv + narr_ko.tsv + dups.tsv (tools/ko_table.py)
  글꼴(PoC11 실기 확정): 덜 쓰는 한자 칸에 한글 — 글자 표 코드 그대로, 전진 폭(f6)만
    · 인게임 JFONT(짝·홀 필드 나눔)·메뉴 FRONTEND 모두 본고딕 700 13/19px + 1px 외곽선(12-18 갈무리14 → 본고딕)
  배치: 대사 act* = 336px·3줄/쪽(\x0c) · 컷신 *_cut = 560px·4줄 · 그 밖(UI) = 그 문장 일본어 원문의 폭·줄 수
  자리: _ja.uni 가 커지면 바로 뒤 _sp.uni 를 «같은 키·빈 문자열»판으로 줄여 그 자리까지 씀(⛔영어로 돌리기 = 컷신 끝 크래시, 12-18)
  python tools/build.py <출력 ISO>"""
import os, sys, io, re, struct, shutil, collections
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import sbfs, fnt, ko_table, extract, build_poc
import names as nameplate
SRC = r"D:\hospi\My Documents\한글패치\PS2\ps2\Baldur's Gate - Dark Alliance (Japan).iso"
PUNCT = '.,!?…:;；·\'"()-'          # 한글 줄 속 부호도 한글 글꼴로(원래 ASCII 부호는 흐리고 폭 16) — 단추 기호 { } ~ | 와 % 는 제외
BTN = set('{}~|\x84\x86')
PUNCT_SPACE = re.compile(r'([,.!?…:;；])[ 　]+')   # ★전역 규칙: 문장부호 뒤 공백 삭제(빌더에서)
LAYOUT = {'act': (336, 3), 'cut': (560, 4)}
GAP_PUNCT = set('.,!?:;…；')      # ★12-18 하스피: 가변폭 글꼴은 부호 뒤 공백을 지우면 붙어 버림 → 부호 전진 폭을 띄어쓰기만큼 넓힘(공백 삭제 규칙은 그대로)
GAP = {16: 5, 24: 7}


def kind(base):
    if base.startswith('act') or base in ('xantam', 'tavern'): return 'act'
    if base.endswith('_cut'): return 'cut'
    return 'ui'


def is_ko(s): return any('가' <= c <= '힣' for c in s)


class Metrics:
    """한국어 배치용 전진 폭 — 인게임 작은 글꼴(JFONT small) 기준: 한글·부호 = render_noto 잉크 끝, 띄어쓰기 = 5, ASCII = 원래 표"""
    def __init__(self, F):
        self.asc = struct.unpack_from('<256H', F.b, 0x14); self.F = F; self.G = {g[0]: g for g in F.glyphs}; self.c = {}
    def adv(self, ch, ko):
        if ch == ' ' and ko: return 5
        if ko and ('가' <= ch <= '힣' or ch in PUNCT):
            if ch not in self.c: self.c[ch] = build_poc.render_noto(ch, 16)[1] + (GAP[16] if ch in GAP_PUNCT else 0)
            return self.c[ch]
        o = ord(ch)
        if o < 256: return self.F.glyphs[self.asc[o]][6] if self.asc[o] < self.F.n and self.asc[o] else self.F.h
        g = self.G.get(o); return g[6] if g else self.F.h
    def width(self, s, ko=True): return sum(self.adv(c, ko) for c in s)


def wrap(text, width, M):
    """띄어쓰기에서 접기(낱말이 폭보다 길면 글자 단위) — 기존 \n 은 그대로 줄바꿈"""
    out = []
    for para in text.split('\n'):
        line = ''
        for w in re.split(r'( )', para):
            if w == '': continue
            cand = line + w
            if M.width(cand.rstrip(' ')) <= width or not line.strip():
                if M.width(cand) > width and not line.strip():      # 한 낱말이 폭보다 김 → 글자 단위
                    for ch in w:
                        if M.width(line + ch) > width and line: out.append(line); line = ch
                        else: line += ch
                else: line = cand
            else:
                out.append(line.rstrip(' ')); line = '' if w == ' ' else w
        out.append(line.rstrip(' '))
    return out


def paginate(text, width, nl, M):
    """★쪽 나누기(12-18 하스피 «해요.» 한 낱말만 다음 쪽 — 메모리 규칙 «자막 꼬리 혼자 남기지 말 것»):
    쪽 수 최소 → 문장 끝(. ! ? … 뒤)에서 나눔, 쪽마다 줄 수 고르게 · 한 문장이 쪽보다 길면 줄 단위로 고르게(4줄=2+2, 7줄=3+2+2)"""
    lines = wrap(text, width, M)
    if len(lines) <= nl: return ['\n'.join(lines)]
    P = -(-len(lines) // nl)
    sents = [x for x in re.split(r'(?<=[.!?…])', text) if x.strip()]
    best = None
    def rec(i, acc):
        nonlocal best
        if len(acc) > P: return
        if i == len(sents):
            if len(acc) == P:
                sizes = [len(wrap(g, width, M)) for g in acc]
                score = (min(sizes), -max(sizes))
                if best is None or score > best[0]: best = (score, list(acc))
            return
        for j in range(i + 1, len(sents) + 1):
            g = ''.join(sents[i:j])
            if len(wrap(g, width, M)) > nl: break
            rec(j, acc + [g])
    if len(sents) <= 14: rec(0, [])
    if best: return ['\n'.join(wrap(g, width, M)) for g in best[1]]
    q, r = divmod(len(lines), P); out = []; i = 0
    for p in range(P):
        n = q + (1 if p < r else 0); out.append('\n'.join(lines[i:i + n])); i += n
    return out


def layout(base, key, ko, ja, M, report):
    """한국어 → 일본판 형식(\n 줄바꿈, \x0c 쪽 넘김, 끝 \n 은 일본어 원문을 따름)"""
    body = ko.rstrip('\n'); tail = '\n' if ja.endswith('\n') else ''
    body = PUNCT_SPACE.sub(r'\1', body) if is_ko(body) else body
    k = kind(base)
    if k in LAYOUT:
        width, nl = LAYOUT[k]
        pages = []
        for chunk in body.split('\x0c'):
            pages += paginate(chunk, width, nl, M)
        return '\x0c'.join(pages) + tail
    # UI: 일본어가 한 줄이면 접지 않고 폭만 검사, 여러 줄이면 일본어 최대 폭으로 접고 줄 수 검사
    jl = [l for l in ja.replace('\x0c', '\n').split('\n') if l]
    jw = max([M.width(l, False) for l in jl] or [0]); n = len(jl)
    if n <= 1 and '\n' not in body:
        if is_ko(body) and M.width(body) > max(jw, 48) * 1.5 and M.width(body) - jw > 64: report['UI 폭(한 줄)'].append((base, key, jw, M.width(body), body))
        return body + tail
    ls = wrap(body, max(jw, 160), M)
    if len(ls) > n + 1: report['UI 줄 수'].append((base, key, n, len(ls), body[:60]))
    return '\n'.join(ls) + tail


def kenc(s, kmap, space):
    ko = is_ko(s)
    out = []
    for c in s:
        if c in kmap and ('가' <= c <= '힣' or ko): out.append(chr(kmap[c]))
        elif c == ' ' and ko: out.append(chr(space))
        else: out.append(c)
    return ''.join(out)


def uni_write(kv):
    out = bytearray()
    for k, v in kv:
        out += k.encode('latin1') + b'\0'
        if len(out) & 1: out += b'\0'
        out += v.encode('utf-16-le') + b'\0\0'
    return bytes(out)


def main(out):
    report = collections.defaultdict(list)
    ko = ko_table.load_ko()
    files, get = sbfs.iso_files(SRC)
    T = extract.table(SRC)
    mains = {base: c[0][0] for (base, l), c in T.items() if l == 'ja'}
    mainkv = {base: c[0][1] for (base, l), c in T.items() if l == 'ja'}
    jf = get('/BG/DATA/JFONT.LMP;1'); fe = {n: (o, s) for n, o, s in sbfs.lmp(jf)}
    F0 = fnt.Fnt(jf[fe['japfontsmall0.fnt'][0]:sum(fe['japfontsmall0.fnt'])]); M = Metrics(F0)
    # 1) 모든 _ja.uni 의 새 글(인코딩 전) 만들기
    plan = []           # (iso 경로, gob 안 lmp 이름 or '', uni 이름, base, [(키, 새 글(한국어 평문), 일본어)])
    for f in files:
        fl = f.lower()
        if not (fl.endswith('.lmp;1') or fl.endswith('.gob;1')) or '_UK' in f.upper(): continue
        if not (fl.endswith('gtext.lmp;1') or fl.endswith('.gob;1')): continue
        d = get(f); src = f.split('/')[-1].split(';')[0].rsplit('.', 1)[0].upper()
        lmps = [('', d)] if fl.endswith('.lmp;1') else [(gn, d[go:go + gs]) for gn, go, gs in sbfs.gob(d) if gn.endswith('.lmp')]
        for gn, L in lmps:
            for nm, off, sz in sbfs.lmp(L):
                if not nm.endswith('_ja.uni'): continue
                base = nm[:-7].lower(); kv = sbfs.uni(L[off:off + sz]); rows = []
                for k, v in kv:
                    t = ko_table.lookup(ko, base, src, k, mains.get(base) == src or mainkv.get(base, {}).get(k) == v)
                    if t is None:
                        if v.strip() and not v.startswith(';;') and not v.startswith('; '): report['번역 없음'].append((base, k, v[:40]))
                        rows.append((k, None, v)); continue
                    rows.append((k, layout(base, k, t, v, M, report), v))
                plan.append((f, gn, nm, base, rows))
    # 2a) 이름표 계획(영문 글꼴 바이트) 먼저 — 인게임 글꼴 1바이트 표 연결에 씀
    NP = nameplate.plan_bytes()
    # 2) 글꼴: 필요한 글자 → 희생 한자(남는 일본어에 안 쓰이는 것, 일본어 사용 빈도 낮은 순)
    need = sorted({c for *_, rows in plan for k, t, v in rows if t for c in t if ('가' <= c <= '힣') or (c in PUNCT and is_ko(t))} | set(NP))
    keep_ja = collections.Counter(c for *_, rows in plan for k, t, v in rows if t is None for c in v)
    used_ja = collections.Counter(c for *_, rows in plan for k, t, v in rows for c in v)
    cand = [g[0] for g in F0.glyphs if 0x4E00 <= g[0] <= 0x9FFF and chr(g[0]) not in keep_ja]
    cand.sort(key=lambda c: (used_ja[chr(c)], c))
    assert len(cand) >= len(need) + 1, ('희생 한자 부족', len(cand), len(need))
    vict = {c: v for c, v in zip(need, cand)}; space = cand[len(need)]
    kmap = dict(vict)
    # ★이름표 전용 칸(12-18 하스피 안 A): 쓰지 않게 된 가나 칸에 이름 음절을 따로(작은 14px·큰 21px, 같은 기준선, 간격) —
    #   칸 코드 = 이름 바이트(U+00A1~): «대화하기 %s» 가 이름 바이트를 U+00xx 로 붙여 코드로 찾고, 이름표는 1바이트 직접 표로 찾음
    kana = [g[0] for g in F0.glyphs if 0x3041 <= g[0] <= 0x30FF and chr(g[0]) not in keep_ja]
    assert len(kana) >= len(NP), ('이름 전용 칸 부족', len(kana), len(NP))
    namegl = {syl: k for syl, k in zip(sorted(NP), kana)}
    NBASE = {16: nameplate.pick_base(16, 14), 24: nameplate.pick_base(24, 21)}
    print('한글·부호', len(need), '자 · 희생 한자', len(need) + 1, '/', len(cand))
    fonts = {}
    for lmpn, tag in (('/BG/DATA/JFONT.LMP;1', 'JFONT'), ('/BG/DATA/FRONTEND.LMP;1', 'FRONTEND')):
        buf = bytearray(get(lmpn)); fe2 = {n: (o, s) for n, o, s in sbfs.lmp(bytes(buf))}
        for nm, size in (('japfontsmall0.fnt', 15), ('japfontbig0.fnt', 22)):
            fo, fs = fe2[nm]; F = fnt.Fnt(bytes(buf[fo:fo + fs])); tex = F.texture()
            fh = (max(g[4] for g in F.glyphs) + 1) // 2 if tag == 'JFONT' else 0
            if fh: full = tex.copy(); full[0:2 * fh:2] = tex[:fh]; full[1:2 * fh:2] = tex[fh:2 * fh]; field_tex, tex = tex, full
            gi = {g[0]: i for i, g in enumerate(F.glyphs)}
            for ch in need:
                g = F.glyphs[gi[vict[ch]]]; x0, x1, y0, y1 = g[1:5]; cell = x1 - x0
                img, ink = build_poc.render_noto(ch, cell)        # 12-18 하스피 «본고딕이 짱»: 메뉴(FRONTEND)도 본고딕 700+외곽선(갈무리14 그만)
                if ch in GAP_PUNCT: ink += GAP[16 if cell <= 16 else 24]
                tex[y0:y1, x0:x1] = img; g2 = list(g); g2[6] = min(cell, ink); g2[0] = kmap[ch]; F.set_glyph(gi[vict[ch]], g2)
            g = F.glyphs[gi[space]]; x0, x1, y0, y1 = g[1:5]; tex[y0:y1, x0:x1] = 0
            g2 = list(g); g2[6] = 5 if (x1 - x0) <= 16 else 7; F.set_glyph(gi[space], g2)
            asc_ = list(struct.unpack_from('<256H', F.b, 0x14))                # 대화 시작 안내(«대화하기 %s»)의 이름 바이트 → 같은 음절 한글 칸
            for syl, (byte, _) in NP.items():
                ni = gi[namegl[syl]]; g = list(F.glyphs[ni]); x0, x1, y0, y1 = g[1:5]; cell = x1 - x0
                img, ink = nameplate.render_name(syl, cell, 14 if cell <= 16 else 21, NBASE[16 if cell <= 16 else 24])
                tex[y0:y1, x0:x1] = img; g[0] = byte; g[6] = min(cell, ink + (2 if cell <= 16 else 3)); F.set_glyph(ni, g)
                asc_[byte] = ni
            yi = asc_[nameplate.PREFIX]; gy = list(F.glyphs[yi]); gy[2] = gy[1]; gy[6] = 0; F.set_glyph(yi, gy)   # ★이름표도 이 글꼴 — 0x5C(일본 글꼴 «¥») = 폭 0 빈 글자(대본 이름 앞 붙임, 12-18 실기 «¥알리스»)
            struct.pack_into('<256H', F.b, 0x14, *asc_)
            if fh: ft = field_tex.copy(); ft[:fh] = tex[0:2 * fh:2]; ft[fh:2 * fh] = tex[1:2 * fh:2]; tex = ft   # ★필드 다시 나누기는 이름 글자까지 다 그린 뒤
            F.set_texture(tex); nb = F.bytes(); assert len(nb) == fs
            buf[fo:fo + fs] = nb
        fonts[lmpn] = bytes(buf)
    # 2b) 이름표 글꼴(2a 에서 고친 FONT.LMP)
    # ⛔FONT.LMP(영문 글꼴)는 이름표에 안 쓰임(12-18 RAM 확인) → 원본 그대로
    # 2c) 주인공 기본 이름(실행 파일)
    import pycdlib as _pc
    elf = get('/SLPS_251.40;1'); ph = struct.unpack_from('<I', elf, 0x1c)
    segs = [struct.unpack_from('<IIIIII', elf, ph[0] + 32 * i) for i in range(struct.unpack_from('<H', elf, 0x2c)[0])]
    def va2off(v):
        for t, off, va, pa, fsz, msz in segs:
            if t == 1 and va <= v < va + fsz: return off + v - va
    fonts['/SLPS_251.40;1'] = nameplate.patch_elf(elf, NP, va2off)
    # 3) 글 쓰기 — 파일별로 묶음 다시 쓰기(크기 그대로)
    newfiles = dict(fonts); byfile = collections.defaultdict(list)
    for f, gn, nm, base, rows in plan: byfile[f].append((gn, nm, base, rows))
    for f in files:                                                     # 이름(dialogName)만 바뀌는 GOB 도 포함
        if f.upper().endswith('.GOB;1') and f not in byfile:
            d0 = get(f)
            if any(b'dialogName' in d0[go:go + gs] or b'script.scr' in d0[go:go + gs] for gn, go, gs in sbfs.gob(d0) if gn.endswith('.lmp')):
                byfile[f] = []
    for f, items in byfile.items():
        d = bytearray(newfiles.get(f) or get(f))
        def fix_lmp(L, items_here):
            L = bytearray(L); ents = sbfs.lmp(bytes(L)); names_ = [n for n, _, _ in ents]
            for idx_, (n_, o_, s_) in enumerate(ents):                  # 이름표: 대본 script.scr 의 대화 시작 이름(같은 길이)
                if n_ == 'script.scr':
                    sc, cnt = nameplate.patch_scr(bytes(L[o_:o_ + s_]), NP)
                    if cnt: L[o_:o_ + s_] = sc; report['이름표 script.scr'].append((f.split('/')[-1], cnt))
            for idx_, (n_, o_, s_) in enumerate(ents):                  # 대화 시작 안내: objects.ob dialogName(같은 길이)
                if n_.endswith('.ob'):
                    ob = bytes(L[o_:o_ + s_]); nob = nameplate.patch_ob(ob, NP)
                    if nob != ob:
                        assert len(nob) == s_; L[o_:o_ + s_] = nob                       # 길이 그대로(항목 크기 안 바꿈)
                        report['이름표 dialogName'].append((f.split('/')[-1], n_, s_ - len(nob)))
            ents = sbfs.lmp(bytes(L)); names = names_
            for gn, nm, base, rows in items_here:
                idx = names.index(nm); off, sz = ents[idx][1], ents[idx][2]
                old = bytes(L[off:off + sz]); kv0 = sbfs.uni(old); w0 = uni_write(kv0); tail = old[len(w0):]
                assert old[:len(w0)] == w0 and tail.strip(b'\0') == b'', ('uni 왕복', f, nm)
                nbytes = uni_write([(k, kenc(t, kmap, space) if t is not None else v) for k, t, v in rows]) + tail
                order = sorted(range(len(ents)), key=lambda i: ents[i][1]); pos = order.index(idx)
                nxt = ents[order[pos + 1]][1] if pos + 1 < len(order) else len(L)
                if len(nbytes) > nxt - off:
                    # ★12-18 고침: _sp 를 영어로 «돌리면»(두 항목이 같은 데이터) 인트로 컷신이 끝날 때 키 지우기 루프(0x137228)가 무한 루프 → 크래시
                    #   대신 _sp.uni 를 «같은 키·빈 문자열»판으로 줄여 _ja 바로 뒤(0x80 정렬)에 둠 — 항목 안 겹침
                    spn = nm[:-7] + '_sp.uni'
                    assert pos + 1 < len(order) and names[order[pos + 1]] == spn, ('자리 부족·뒤가 _sp 아님', f, nm)
                    si = names.index(spn); so, ss = ents[si][1], ents[si][2]
                    sp_old = bytes(L[so:so + ss]); sp_kv = sbfs.uni(sp_old); w1 = uni_write(sp_kv); sp_tail = sp_old[len(w1):]
                    sp_new = uni_write([(k, '') for k, _ in sp_kv]) + sp_tail
                    nxt2 = ents[order[pos + 2]][1] if pos + 2 < len(order) else len(L)
                    so2 = off + ((len(nbytes) + 0x7f) & ~0x7f)
                    assert so2 + len(sp_new) <= nxt2, ('_sp 줄여도 부족', f, nm, so2 + len(sp_new) - nxt2)
                    L[so:nxt2] = b'\0' * (nxt2 - so)
                    L[so2:so2 + len(sp_new)] = sp_new
                    struct.pack_into('<II', L, 4 + 64 * si + 56, so2, len(sp_new)); nxt = so2
                    report['_sp 빈 문자열판으로 줄임'].append((f.split('/')[-1], gn, nm, len(old), len(nbytes), ss, len(sp_new)))
                L[off:nxt] = nbytes + b'\0' * (nxt - off - len(nbytes))
                struct.pack_into('<I', L, 4 + 64 * idx + 60, len(nbytes))
                ents = sbfs.lmp(bytes(L))
            return bytes(L)
        if f.lower().endswith('.lmp;1'):
            d = bytearray(fix_lmp(d, items))
        else:
            g = {gn: (go, gs) for gn, go, gs in sbfs.gob(bytes(d))}
            for gn in {x[0] for x in items} | {gn for gn, (go, gs) in g.items() if gn.endswith('.lmp') and (b'dialogName' in d[go:go + gs] or b'script.scr' in d[go:go + gs])}:
                go, gs = g[gn]; nL = fix_lmp(bytes(d[go:go + gs]), [x for x in items if x[0] == gn]); assert len(nL) == gs
                d[go:go + gs] = nL
        newfiles[f] = bytes(d)
    # 4) ISO 제자리 쓰기
    import pycdlib
    iso = pycdlib.PyCdlib(); iso.open(SRC); loc = {}
    for p in newfiles:
        r = iso.get_record(iso_path=p); loc[p] = (r.extent_location() * 2048, r.data_length)
    iso.close()
    shutil.copyfile(SRC, out)
    with open(out, 'r+b') as fo:
        for p, data in newfiles.items():
            off, ln = loc[p]; assert len(data) == ln, (p, len(data), ln); fo.seek(off); fo.write(data)
    # 5) 보고
    import json
    rep = os.path.join(ROOT, 'work', 'build_report.txt')
    with open(rep, 'w', encoding='utf-8') as f:
        for k, v in report.items():
            f.write('■ %s %d\n' % (k, len(v)))
            for x in v: f.write('   %r\n' % (x,))
    json.dump({'kmap': {c: v for c, v in kmap.items()}, 'space': space}, open(os.path.join(ROOT, 'work', 'kmap.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    print('ISO', out, '· 바뀐 파일', len(newfiles), '·', ' · '.join('%s %d' % (k, len(v)) for k, v in report.items()))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); main(sys.argv[1])
