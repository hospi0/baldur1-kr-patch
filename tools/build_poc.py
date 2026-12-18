# -*- coding: utf-8 -*-
r"""PoC 빌드(2026-12-18) — 타이틀·옵션·일시정지 메뉴 한글 + 한글 글꼴(Noto Sans KR 굵게, 원래 16/24px 칸·16색 팔레트)
  원본 = D:\hospi\My Documents\한글패치\PS2\ps2\Baldur's Gate - Dark Alliance (Japan).iso (읽기만)
  바꾸는 것: BG/DATA/GTEXT.LMP 의 gtext_ja.uni(같은 자리·같은 크기 안) · BG/DATA/JFONT.LMP 의 japfontsmall0/big0.fnt(같은 크기)
  글꼴: 일본어 글에서 가장 덜 쓰는 한자 칸을 한글 음절로 바꿔 그림(코드만 바꿈 — 255 넘는 코드는 표를 훑어 찾는다는 가정을 실기로 확인)
  python tools/build_poc.py <출력 ISO>"""
import os, sys, io, shutil, struct, collections
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); import sbfs, fnt
SRC = r"D:\hospi\My Documents\한글패치\PS2\ps2\Baldur's Gate - Dark Alliance (Japan).iso"
FONT = r'C:\Windows\Fonts\NotoSansKR-VF.ttf'
POC = {   # 키: 한글(영어 원문 기준) — 일본어 값의 끝 \n 은 그대로 붙임
    'menu_startnewgame': '새 게임', 'menu_loadsavedgame': '불러오기', 'menu_options': '옵션', 'menu_credits': '제작진',
    'menu_music': '음악', 'menu_sfx': '효과음', 'menu_controls': '컨트롤러', 'menu_vibration': '진동', 'menu_stereo': '스테레오',
    'menu_showdialog': '대화 글', 'menu_hidedialog': '대화 글 숨기기', 'menu_subtitles': '자막', 'menu_damagedisplay': '피해량 표시',
    'on': '켬', 'off': '끔', 'AcceptBack': '%c결정 %c돌아가기', 'Back': '%c돌아가기',
    'menu_returntogame': '게임으로 돌아가기', 'menu_loadgame': '불러오기', 'menu_recall': '귀환', 'menu_option': '옵션',
    'menu_changeplayers': '플레이어 변경', 'menu_exittomenu': '타이틀 화면으로', 'menu_savegame': '저장',
}


NARR = {'introcut_text1': '발더스 게이트.\n그곳은 신화와 전설, 그리고 행운과 명성이 넘치는 도시.\n이곳을 찾는 여행자라면 누구나 끌어당기고 마는 도시.\n그리고 당신 또한 그중 한 사람이었다.\n'}   # CUTTOWN.GOB/cuttown.lmp/cuttown_cut_ja.uni — 영어 없음(일본판 전용 나레이션), Claude 가 일본어에서 번역
SPACE = 0xE7F0   # 한글 문장의 띄어쓰기 = 폭 좁은 빈 글자(0번 칸 띄어쓰기는 폭이 글꼴 높이로 고정, ELF 0x140D6C)
PUA = 0xE000     # ★한글은 사설 영역 코드로(게임은 첫 글자 & 0xF800 == 0xC000 이면 «이미 글자 번호로 바꾼 문장»으로 봄 — 한글 0xC000~0xC7FF 가 걸림, 12-18 ELF 0x140908)


def kenc(s, kmap):
    import re
    if any('가' <= x <= '힣' for x in s): s = re.sub(r'([,.!?:;…])[ 　]+', r'\1', s)   # ★전역 규칙: 문장부호 뒤 공백 삭제(빌더에서)
    ko_line = any('가' <= x <= '힣' for x in s)
    return ''.join(chr(kmap[c]) if (c in kmap and ('가' <= c <= '힣' or ko_line)) else chr(SPACE_CODE) if c == ' ' and ko_line else c for c in s)   # ★7차: 기존 한글 패치(review_05)와 같은 방식 — 한글 = 그림을 바꾼 한자 칸의 원래 코드, 띄어쓰기는 원래 공백


def uni_write(kv):
    out = bytearray()
    for k, v in kv:
        out += k.encode('latin1') + b'\0'
        if len(out) & 1: out += b'\0'
        out += v.encode('utf-16-le') + b'\0\0'
    return bytes(out)


def iso_entries(path):
    import pycdlib
    iso = pycdlib.PyCdlib(); iso.open(path); r = {}
    for p in ('/BG/DATA/GTEXT.LMP;1', '/BG/DATA/JFONT.LMP;1', '/BG/DATA/FRONTEND.LMP;1', '/BG/DATA/CUTTOWN.GOB;1'):
        rec = iso.get_record(iso_path=p); r[p] = (rec.extent_location() * 2048, rec.data_length)
    return iso, r


GALMURI = os.path.join(ROOT, 'work', 'fonts', 'Galmuri14.ttf')   # ★9차(12-18 하스피): 안티 없는 도트 글꼴 갈무리14(SIL OFL) — 굵기 일정·또렷 · ⛔갈무리11 굵게 전역 금지


def render(ch, cell, size, clut, field=False):
    """갈무리14 도트 그대로(안티 없음) → 색인: 글자 = 흰색(15), 오른쪽 아래 1px 그림자 = 검정(4), 나머지 투명(0)
    세로 위치는 모든 글자 같은 기준선(칸 가운데), 왼쪽 1px 띄움 · 반환 (색인 그림, 잉크 오른쪽 끝)"""
    f = ImageFont.truetype(GALMURI, 15)
    im = Image.new('L', (cell + 8, cell + 8), 0); d = ImageDraw.Draw(im); d.fontmode = '1'
    asc, desc = f.getmetrics(); top = (cell - 15) // 2
    d.text((0 if cell <= 16 else 1, top), ch, font=f, fill=255)     # 16칸은 왼쪽 여백 0(넓은 글자 14px + 그림자 1px = 15)
    full = np.array(im) > 127
    ys = np.where(full.any(1))[0]
    if len(ys) and ys[-1] >= cell - 1: full = np.roll(full, -(ys[-1] - (cell - 2)), 0)   # 꼬리가 칸 아래로 넘치는 부호(쉼표 등)는 넘친 만큼 위로
    assert not full[cell:].any() and not full[:, cell:].any(), ('칸 넘침', ch, cell)   # 잉크는 칸 안, 칸 밖 그림자 1px 만 잘림(쉼표 꼬리)
    a = full[:cell, :cell]
    sh = np.zeros_like(a); sh[1:, 1:] = a[:-1, :-1]
    idx = np.zeros((cell, cell), np.uint8); idx[sh & ~a] = 4; idx[a] = 15
    assert clut[15][0] >= 240 and clut[4][3] >= 120 and clut[0][3] <= 1, '팔레트 가정(0 투명·4 검정·15 흰색)'
    cols = np.where((idx != 0).any(0))[0]
    return idx, (int(cols[-1]) + 1 if len(cols) else 0)


def render_field(ch, cell, clut):
    """★10차 인게임(JFONT) — 필드 하나 = 세로 cell/2 줄이 진짜 해상도(짝·홀 필드를 번갈아/섞어 찍어 가는 가로획이 빠지거나 합쳐짐, 12-18 실기 행렬 분석)
    → 세로 cell/2 줄용 도트 글꼴(작은 = 갈무리7, 큰 = 갈무리11 보통)을 가로 2배로, «두 필드에 같은 그림» · 흰색 15 + 필드 공간 (1,1) 그림자 검정 4"""
    fh = cell // 2
    path, size = (('Galmuri7.ttf', 8) if cell <= 16 else ('Galmuri11.ttf', 12))
    f = ImageFont.truetype(os.path.join(ROOT, 'work', 'fonts', path), size)
    im = Image.new('L', (cell + 8, fh + 8), 0); d = ImageDraw.Draw(im); d.fontmode = '1'; d.text((0, -1), ch, font=f, fill=255)
    full = np.array(im) > 127
    ys = np.where(full.any(1))[0]
    if len(ys) and ys[-1] >= fh - 1: full = np.roll(full, -(ys[-1] - (fh - 2)), 0)    # 꼬리 넘치는 부호는 위로
    assert not full[fh:].any() and not full[:, cell // 2:].any(), ('필드 칸 넘침', ch, cell)
    a = full[:fh, :cell // 2]; sh = np.zeros_like(a); sh[1:, 1:] = a[:-1, :-1]
    fld = np.zeros(a.shape, np.uint8); fld[sh & ~a] = 4; fld[a] = 15
    assert clut[15][0] >= 240 and clut[4][3] >= 120 and clut[0][3] <= 1, '팔레트 가정'
    img = np.repeat(np.repeat(fld, 2, 1), 2, 0)          # 가로 2배 · 두 필드(짝·홀 줄) 같은 그림
    cols = np.where((img != 0).any(0))[0]
    return img, (int(cols[-1]) + 1 if len(cols) else 0)


NOTO_LV = np.array([0, 0, 0, 0, 0, 0, 50, 54, 92, 114, 134, 160, 188, 210, 230, 250])


def render_noto(ch, cell):
    """★11차 인게임(JFONT) — 하스피 선택 B: 본고딕(Noto Sans KR) 700, 16칸 13px / 24칸 19px, 4배 표본 안티 + 8방향 1px 외곽선(검정 4)
    획 ~2px + 외곽선이라 짝·홀 필드가 섞여도 획이 살아남음(기존 패치 review_05 분석) · 원래 해상도 그림 → 짝·홀 나눔은 main 의 fh 처리
    기준선 고정(16칸 13행, 24칸 19행), 왼쪽 1px(외곽선 자리) · 반환 (색인 그림, 잉크(외곽선 포함) 오른쪽 끝)"""
    size, base = (13, 13) if cell <= 16 else (19, 19)
    big = 4; f = ImageFont.truetype(FONT, size * big)
    try: f.set_variation_by_axes([700])
    except Exception: pass
    m = Image.new('L', (cell * big + 8 * big, cell * big + 8 * big), 0); d = ImageDraw.Draw(m)
    bb = d.textbbox((0, 0), ch, font=f)
    d.text((big - bb[0], base * big), ch, font=f, fill=255, anchor='ls')   # 잉크 왼끝 = 1열(0열은 외곽선)
    v = np.asarray(m.resize((cell + 8, cell + 8), Image.BOX), np.float32) / 255
    ys = np.where((v > 0.12).any(1))[0]
    if len(ys) and ys[-1] > cell - 2: v = np.roll(v, -(ys[-1] - (cell - 2)), 0)    # 꼬리 넘치는 부호(쉼표 등)는 외곽선 자리까지 위로
    ink = v > 0.12
    o = np.zeros_like(ink)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1): o |= np.roll(np.roll(ink, dy, 0), dx, 1)
    assert not o[cell:].any() and not o[:, cell:].any() , ('칸 넘침', ch, cell)
    idx = np.zeros(v.shape, np.uint8); idx[o] = 4
    lv = v * 250
    k = np.abs(lv[..., None] - NOTO_LV[None, None, 7:]).argmin(-1) + 7
    idx[ink] = k[ink]
    idx = idx[:cell, :cell]
    cols = np.where((idx != 0).any(0))[0]
    return idx, (int(cols[-1]) + 1 if len(cols) else 0)


def main(out):
    iso, E = iso_entries(SRC)
    def get(p):
        b = io.BytesIO(); iso.get_file_from_iso_fp(b, iso_path=p); return bytearray(b.getvalue())
    gt = get('/BG/DATA/GTEXT.LMP;1'); jf = get('/BG/DATA/JFONT.LMP;1'); fr = get('/BG/DATA/FRONTEND.LMP;1')
    # 1) gtext_ja.uni
    ents = {nm: (o, s) for nm, o, s in sbfs.lmp(bytes(gt))}; o, s = ents['gtext_ja.uni']
    kv = sbfs.uni(bytes(gt[o:o + s]))
    w0 = uni_write(kv); tail = bytes(gt[o + len(w0):o + s])
    assert bytes(gt[o:o + len(w0)]) == w0 and tail.strip(b'\0') == b'', 'uni 왕복 실패'     # 원본 끝 0 4바이트 꼬리 그대로
    used = collections.Counter(c for k, v in kv for c in v)
    PUNCT = '.,!?…:;\'"()-~'   # ★9차: 한글 문장 속 부호도 갈무리14로(원래 ASCII 부호는 흐리고 전진 폭 16) — %c 등 토큰은 제외
    ko = sorted({c for v in list(POC.values()) + list(NARR.values()) if any('가' <= x <= '힣' for x in v) for c in v if '가' <= c <= '힣' or c in PUNCT})
    O = fnt.Fnt(bytes(jf[dict((n, (a, b)) for n, a, b in sbfs.lmp(bytes(jf)))['japfontsmall0.fnt'][0]:][:dict((n, (a, b)) for n, a, b in sbfs.lmp(bytes(jf)))['japfontsmall0.fnt'][1]]))
    vict = sorted([g[0] for g in O.glyphs if 0x4E00 <= g[0] <= 0x9FFF], key=lambda c: (used[chr(c)], -c))[:len(ko) + 1]
    kmap = {c: v for c, v in zip(ko, vict)}; global SPACE_CODE; SPACE_CODE = vict[len(ko)]     # ★7차: 글자 표는 건드리지 않음(네 사본 모두 같은 코드·순서 확인됨)
    new = [(k, kenc(POC[k] + ('\n' if v.endswith('\n') else ''), kmap) if k in POC else v) for k, v in kv]
    nb = uni_write(new) + tail; nxt = min([x for x, _ in ents.values() if x > o] + [len(gt)])
    assert len(nb) <= nxt - o, ('uni 가 자리보다 큼', len(nb), nxt - o)
    gt[o:nxt] = nb + b'\0' * (nxt - o - len(nb)); struct.pack_into('<I', gt, 4 + 64 * [nm for nm, _, _ in sbfs.lmp(bytes(gt))].index('gtext_ja.uni') + 60, len(nb))
    # 2) 글꼴: 필요한 한글 음절
    for buf, tag in ((jf, 'JFONT'), (fr, 'FRONTEND')):                 # ★FRONTEND.LMP 에도 같은 글자표의 글꼴 사본(타이틀·옵션이 씀) — 사본마다 따로 그려 넣음
        for nm, size in (('japfontsmall0.fnt', 15), ('japfontbig0.fnt', 22)):
            fe = {n: (oo, ss) for n, oo, ss in sbfs.lmp(bytes(buf))}; fo, fs = fe[nm]
            F = fnt.Fnt(bytes(buf[fo:fo + fs])); tex = F.texture()
            fh = (max(g[4] for g in F.glyphs) + 1) // 2 if tag == 'JFONT' else 0
            if fh:   # ★JFONT 사본 = 인게임용 «필드 나눔» 배치: 위 fh 줄 = 원래 그림 짝수 줄, 다음 fh 줄 = 홀수 줄(FRONTEND 그림과 100% 일치 검산, 12-18)
                full = tex.copy(); full[0:2 * fh:2] = tex[:fh]; full[1:2 * fh:2] = tex[fh:2 * fh]; field_tex, tex = tex, full
            gi = {g[0]: i for i, g in enumerate(F.glyphs)}; tab0 = bytes(F.b[F.gofs:F.gofs + F.n * 16])
            for ch in ko:
                g = F.glyphs[gi[kmap[ch]]]; x0, x1, y0, y1 = g[1:5]; cell = x1 - x0
                assert y0 % 2 == 0 and (y1 - y0) % 2 == 0, ('필드 칸 정렬', g)
                img, ink = (render_noto(ch, cell) if fh else render(ch, cell, size, F.clut)); tex[y0:y1, x0:x1] = img
                g2 = list(g); g2[6] = min(cell, ink); F.set_glyph(gi[kmap[ch]], g2)    # 코드는 그대로, 전진 폭만(f6, ELF 0x140EEC) = 잉크(외곽선 포함) 끝
            g = F.glyphs[gi[SPACE_CODE]]; x0, x1, y0, y1 = g[1:5]; tex[y0:y1, x0:x1] = 0
            g2 = list(g); g2[6] = 5 if (x1 - x0) <= 16 else 7; F.set_glyph(gi[SPACE_CODE], g2)   # 좁은 띄어쓰기 = 비운 한자 칸
            # F.resort() ⛔빼둠(12-18 PoC5): 찾기는 선형 탐색이라 정렬 불필요, 번호를 바꾸면 원래 순서의 표 사본으로 그리는 화면(인트로 나레이션)에서 다른 칸(한자)이 찍힘
            if fh:
                ft = field_tex.copy(); ft[:fh] = tex[0:2 * fh:2]; ft[fh:2 * fh] = tex[1:2 * fh:2]; tex = ft
            F.set_texture(tex); nbf = F.bytes(); assert len(nbf) == fs
            ob = bytes(buf[fo:fo + F.gofs + F.n * 16]); assert all(nbf[F.gofs + 16 * i:F.gofs + 16 * i + 12] == ob[F.gofs + 16 * i:F.gofs + 16 * i + 12] and nbf[F.gofs + 16 * i + 14:F.gofs + 16 * i + 16] == ob[F.gofs + 16 * i + 14:F.gofs + 16 * i + 16] for i in range(F.n)) and nbf[:F.gofs] == ob[:F.gofs], '글자 표가 f6 밖에서 바뀜'
            buf[fo:fo + fs] = nbf
            print(tag, nm, '한글', len(ko), '자')
    ct = get('/BG/DATA/CUTTOWN.GOB;1')
    for gn, go, gs in sbfs.gob(bytes(ct)):
        if gn != 'cuttown.lmp': continue
        L = bytearray(ct[go:go + gs]); le = sbfs.lmp(bytes(L)); names = [n for n, _, _ in le]
        o2, s2 = dict((n, (a, b)) for n, a, b in le)['cuttown_cut_ja.uni']
        kv2 = sbfs.uni(bytes(L[o2:o2 + s2])); w2 = uni_write(kv2); tail2 = bytes(L[o2 + len(w2):o2 + s2])
        assert bytes(L[o2:o2 + len(w2)]) == w2 and tail2.strip(b'\0') == b'', '컷신 uni 왕복 실패'
        nb2 = uni_write([(k, kenc(NARR[k], kmap) if k in NARR else v) for k, v in kv2]) + tail2
        nxt2 = min([a for _, a, _ in le if a > o2] + [len(L)])
        assert len(nb2) <= nxt2 - o2, ('컷신 uni 가 자리보다 큼', len(nb2), nxt2 - o2)
        L[o2:nxt2] = nb2 + b'\0' * (nxt2 - o2 - len(nb2)); struct.pack_into('<I', L, 4 + 64 * names.index('cuttown_cut_ja.uni') + 60, len(nb2))
        ct[go:go + gs] = L
    # 3) ISO 제자리 쓰기(같은 크기)
    shutil.copyfile(SRC, out)
    with open(out, 'r+b') as f:
        for p, data in (('/BG/DATA/GTEXT.LMP;1', gt), ('/BG/DATA/JFONT.LMP;1', jf), ('/BG/DATA/FRONTEND.LMP;1', fr), ('/BG/DATA/CUTTOWN.GOB;1', ct)):
            off, ln = E[p]; assert len(data) == ln, (p, len(data), ln); f.seek(off); f.write(data)
    print('ISO', out, '· 메뉴', len(POC), '줄 · 한글', ''.join(ko))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); main(sys.argv[1])
