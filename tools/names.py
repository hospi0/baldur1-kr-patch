# -*- coding: utf-8 -*-
"""이름표 한글(12-18 하스피 «사람 이름 한글로»·A 방식): 맵 objects.ob 의 dialogName= 을 1바이트 코드로, 영문 글꼴(FONT.LMP gamefont*)의
   안 쓰는 악센트 글자 칸에 한글 음절을 그려 ASCII 직접 표에서 그 바이트 → 그 칸 · ⛔종류 이름(Garik·Bartley·Branoch 등 = 모델 파일 이름)은 안 건드림"""
import os, sys, struct, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import afont
FONT = r'C:\Windows\Fonts\NotoSansKR-VF.ttf'
NAMES = {   # dialogName → 한글(기존 번역 표기, 번역에 없는 셋은 영어 발음)
    'Alyth': '알리스', 'Brogan': '브로건', 'Ethon': '에톤', 'Fayed': '파예드', 'Ilivarra': '일리바라', 'Ipswitch': '입스위치',
    'Jherek': '제레크', 'Kaeira': '카에이라', 'Kolgrim': '콜그림', 'Lortimer': '로티머', 'Nebbish': '네비시', 'Osala': '오살라',
    'Torrgeir': '토르게이르', 'branoch': '브라노크', 'bartley': '바틀리',
    # 12-18 대본(script.scr)의 «대화 시작» 이름(.dbin 바로 앞) — 이름표는 여기서 옴
    'Bartley': '바틀리', 'Eldrith': '엘드리스', 'Karne': '카른', 'Keledon': '켈레돈', 'Sleyvas': '슬레이바스', 'sleyvas': '슬레이바스',
    'Xantam': '잔탐', "Sess'sth": '세스시스',
    # 12-18 주인공 기본 이름(실행 파일 0x2B1E60 등, 코드가 고정 길이로 복사 — 비교 없음)
    'Kromlech': '크롬레크', 'Adrianna': '아드리아나', 'Vahn': '반',
}
REPURPOSE_MIN = 0x80
def syllables(): return sorted({c for v in NAMES.values() for c in v})
def plan_bytes():
    """음절 → (바이트, None) — 0xA1 부터 차례로(이름표·대화하기·기본 이름 모두 인게임 일본어 글꼴로 찍힘, 12-18 확인)"""
    syl = syllables(); assert len(syl) <= 0xFF - 0xA1 + 1, ('이름 바이트 부족', len(syl))
    return {s: (0xA1 + i, None) for i, s in enumerate(syl)}


def plan(F):
    """음절 → (바이트, 글자 칸 번호) — 칸 = 일본판에서 안 쓰는 악센트·기호(0xA1 이상, 버튼 0x80~0x86 제외)"""
    asc = list(struct.unpack_from('<256H', F.b, 0x14))
    cand = [i for i, g in enumerate(F.glyphs) if g[0] >= 0xA1]
    cand += [i for i, g in enumerate(F.glyphs) if g[0] < 256 and chr(g[0]) in '#$&@^_`']          # 모자라면 일본판에서 안 쓰는 ASCII 기호 칸도
    syl = syllables(); assert len(cand) >= len(syl), ('이름 칸 부족', len(cand), len(syl))
    used_bytes = {b for b in range(256) if asc[b] and asc[b] < F.n and F.glyphs[asc[b]][0] < 0xA1}
    used_bytes |= set(range(0x80, 0xA1))
    free_bytes = [b for b in range(0xA1, 0x100) if b not in used_bytes]
    out = {}
    for s, gi, b in zip(syl, cand, free_bytes): out[s] = (b, gi)
    return out
def render(ch, w, h, clut):
    big = 4; size = h - 2
    f = ImageFont.truetype(FONT, size * big)
    try: f.set_variation_by_axes([700])
    except Exception: pass
    m = Image.new('L', ((w + 4) * big, (h + 4) * big)); d = ImageDraw.Draw(m)
    bb = d.textbbox((0, 0), ch, font=f); d.text((big - bb[0], (h - 2) * big), ch, font=f, fill=255, anchor='ls')
    v = np.asarray(m.resize((w + 4, h + 4), Image.BOX), np.float32)[:h, :w] / 255
    ink = v > 0.12; o = np.zeros_like(ink)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1): o |= np.roll(np.roll(ink, dy, 0), dx, 1)
    lum = clut[:, 0].astype(float); opaque = [i for i in range(16) if clut[i][3] >= 120]
    dark = min(opaque, key=lambda i: lum[i]); light = [i for i in opaque if lum[i] >= 40]
    idx = np.zeros((h, w), np.uint8); idx[o] = dark
    tgt = v * 250; k = np.array(light)[np.abs(tgt[..., None] - lum[light][None, None, :]).argmin(-1)]
    idx[ink] = k[ink]
    cols = np.where((idx != 0).any(0))[0]
    return idx, (int(cols[-1]) + 1 if len(cols) else w)
def patch_font(b):
    F = afont.AFont(b); P = plan(F); asc = list(struct.unpack_from('<256H', F.b, 0x14))
    A = F.glyphs[asc[ord('A')]]; h = A[4] - A[3]; y_top_ref = A[3]
    rep = {gi for _, gi in P.values()}
    keep = np.zeros(F.img.shape, bool)
    for i, g in enumerate(F.glyphs):
        if i not in rep: keep[g[3]:g[4], g[1]:g[2]] = True
    for gi in rep:
        g = F.glyphs[gi]; blk = F.img[g[3]:g[4], g[1]:g[2]]; blk[~keep[g[3]:g[4], g[1]:g[2]]] = 0
    occ = keep.copy(); W = h - 2
    for s, (byte, gi) in sorted(P.items(), key=lambda x: x[1][0]):
        spot = None
        for y in range(F.H - h, -1, -1):              # 아래 줄부터 빈자리
            for x in range(0, F.W - W):
                if not occ[y:y + h, x:x + W].any(): spot = (x, y); break
            if spot: break
        assert spot, ('이름 글자 둘 빈자리 없음', s)
        x, y = spot; img, ink = render(s, W, h, F.clut)
        F.img[y:y + h, x:x + W] = img; occ[y:y + h, x:x + W] = True
        g = list(F.glyphs[gi]); g[1], g[2], g[3], g[4] = x, x + W, y, y + h; g[5] = A[5]; g[6] = ink + 1; g[7] = 0xFFFF
        F.set_glyph(gi, g); asc[byte] = gi
    bi = asc[PREFIX]; g = list(F.glyphs[bi]); g[2] = g[1]; g[6] = 0; F.set_glyph(bi, g)     # '\\' = 폭 0 빈 글자(대본 이름 앞 붙임)
    struct.pack_into('<256H', F.b, 0x14, *asc)
    return F.bytes(), P
def encode(name, P): return bytes(P[c][0] for c in NAMES[name])
PREFIX = 0x5C   # ★대본 문자열 함수(0x103350)는 첫 4바이트 묶음을 «부호 있는» 값으로 보고 형식을 고름 — 한글 바이트(≥0x80)가 맨 앞이면 음수 → 다른 형식으로 읽혀 빈 이름
                #   → 대본 이름 앞에 0x5C('\\', 영문 글꼴에서 폭 0 빈 글자로 바꿈)를 붙여 첫 묶음을 양수로
def encode_scr(name, P): return bytes([PREFIX]) + encode(name, P)
def patch_ob(ob, P):
    """objects.ob 의 dialogName=<영어>(·브라노크 오타 키 dialogNameu=branoch) → dialogName=<바이트>"""
    # ★12-18: objects.ob 앞부분 이진 기록이 문자열 «위치»로 값을 가리킴 → 길이가 바뀌면 뒤 인물 정의가 깨져 선술집 사람이 사라짐(하스피 실기)
    #   → 원래 길이 그대로: 한글 바이트 + NUL, 남는 자리는 NUL 로 채움(뒤 문자열 위치 불변)
    out = ob
    for en in NAMES:
        enc = encode(en, P)
        for key in (b'dialogName=',):          # ⛔dialogNameu(번역 키로 이름 찾기 — 음성 선택에도 쓰임, 바꾸면 바틀리가 일본어 음성, 12-18)는 안 건드림
            old = key + en.encode() + b'\0'
            new = (b'dialogName=' + enc + b'\0').ljust(len(old), b'\0')
            assert len(new) == len(old)
            out = out.replace(old, new)
    assert len(out) == len(ob)
    return out


def patch_scr(x, P):
    """대본 script.scr(문자열 4바이트씩 뒤집어 저장) — «.dbin 바로 앞» 이름 문자열만(대화 시작 = 이름표) 같은 길이로 한글 바이트 + NUL
       ⛔.dbin 이 안 따라오는 같은 이름(Jherek 등)은 인물 식별자(callName)라 안 건드림"""
    n4 = len(x) // 4 * 4
    r = bytearray(b''.join(x[i:i + 4][::-1] for i in range(0, n4, 4)))
    cnt = 0
    for m in re.finditer(rb'\x00([^\x00]{1,24})(?=\x00+[a-z0-9_]+\.dbin\x00)', bytes(r)):
        nm = m.group(1).decode('latin1')
        if nm not in NAMES: continue
        enc = encode_scr(nm, P); a = m.start(1)
        assert len(enc) <= len(nm), ('대본 이름이 원래보다 김', nm)
        r[a:a + len(nm)] = enc + b'\0' * (len(nm) - len(enc)); cnt += 1
    out = b''.join(bytes(r[i:i + 4])[::-1] for i in range(0, n4, 4)) + x[n4:]
    assert len(out) == len(x)
    return out, cnt


def render_name(ch, cell, size, base):
    """이름표 전용 한글(12-18 하스피 안 A: 작은 칸 14px·간격 2) — 모든 음절 «같은 기준선» base, 본고딕 700 + 1px 외곽선(색인 4), 1편 팔레트 7~15"""
    b = 4; f = ImageFont.truetype(FONT, size * b)
    try: f.set_variation_by_axes([700])
    except Exception: pass
    m = Image.new('L', ((cell + 8) * b, (cell + 8) * b)); d = ImageDraw.Draw(m); bb = d.textbbox((0, 0), ch, font=f)
    d.text((b - bb[0], base * b), ch, font=f, fill=255, anchor='ls')
    v = np.asarray(m.resize((cell + 8, cell + 8), Image.BOX), np.float32) / 255
    ink = v > 0.12; o = np.zeros_like(ink)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1): o |= np.roll(np.roll(ink, dy, 0), dx, 1)
    assert not o[cell:].any() and not o[:, cell:].any(), ('이름 글자 칸 넘침', ch, cell, base)
    lv = np.array([0, 0, 0, 0, 0, 0, 50, 54, 92, 114, 134, 160, 188, 210, 230, 250])
    idx = np.zeros(v.shape, np.uint8); idx[o] = 4
    k = np.abs(v[..., None] * 250 - lv[None, None, 7:]).argmin(-1) + 7; idx[ink] = k[ink]
    idx = idx[:cell, :cell]; cols = np.where((idx != 0).any(0))[0]
    return idx, (int(cols[-1]) + 1 if len(cols) else 0)


def pick_base(cell, size):
    """45음절이 모두 외곽선까지 칸 안에 드는 기준선 — 위아래 여백이 고르게(가운데)"""
    best = None
    for base in range(size - 4, cell):
        try:
            tops, bots = [], []
            for s in syllables():
                img, _ = render_name(s, cell, size, base); ys = np.where((img != 0).any(1))[0]; tops.append(ys[0]); bots.append(ys[-1])
            sc = abs(min(tops) - (cell - 1 - max(bots)))
            if best is None or sc < best[0]: best = (sc, base)
        except AssertionError: continue
    return best[1]


ELF_NAMES = [(0x2B1E60, 'Kromlech', 9), (0x2B1E70, 'Adrianna', 9), (0x2C68D0, 'Vahn', 5)]   # (가상 주소, 영어, 코드가 복사하는 바이트 수)


def patch_elf(b, P, va2off):
    b = bytearray(b)
    for va, en, n in ELF_NAMES:
        o = va2off(va); assert bytes(b[o:o + len(en) + 1]) == en.encode() + b'\0', ('기본 이름 자리 다름', en)
        enc = encode(en, P); assert len(enc) + 1 <= n
        b[o:o + len(en) + 1] = enc + b'\0' * (len(en) + 1 - len(enc))
    return bytes(b)
