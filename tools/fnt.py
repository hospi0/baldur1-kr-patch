# -*- coding: utf-8 -*-
r"""스노블라인드 .fnt 읽기·쓰기(2026-12-18)
  머리: u16 글자 수 · u16 높이 · u32 · u32 글자표 위치(0x214) · u32 · u32 텍스처 머리 위치 · 0x14~0x214 = ASCII(0~255) 바로 찾기 표
  글자 16 B: (코드, x0, x1, y0, y1, f5, f6, f7) — 255 넘는 코드는 표를 차례로 훑어 찾는 것으로 보임(PoC 로 확인)
  텍스처 = GIF 묶음(텍스처 머리+0x50 을 16 B 정렬): 전송마다 BITBLTBUF·TRXREG + IMAGE 덩어리(한 덩어리 최대 0x7FFF qword 라 큰 글꼴은 둘로 나뉨)
  첫 전송 = CLUT(CT32 8×2 = 16색), 둘째 = 본체(CT32 w×h) → PSMT4 (2w × 4h)"""
import struct
import numpy as np
import gsmem


class Fnt:
    def __init__(self, data):
        self.b = bytearray(data)
        self.n, self.h, self.u8, self.gofs, self.u10, self.tofs = struct.unpack_from('<HHIIII', data, 0)
        self.glyphs = [list(struct.unpack_from('<8H', data, self.gofs + 16 * i)) for i in range(self.n)]
        self.xfers = []                                             # [dbw, w, h, [(위치, 바이트 수)…]]
        p = (self.tofs + 0x50 + 15) & ~15
        cur = None
        while p + 16 <= len(data):
            lo, hi = struct.unpack_from('<QQ', data, p); nloop = lo & 0x7fff; flg = (lo >> 58) & 3; p += 16
            if flg == 0:
                for i in range(nloop):
                    d, a = struct.unpack_from('<QQ', data, p); p += 16
                    if a & 0xff == 0x50: dbw = (d >> 48) & 63
                    if a & 0xff == 0x52: w, h = d & 0xfff, (d >> 32) & 0xfff; cur = [dbw, w, h, []]; self.xfers.append(cur)
            elif flg == 2:
                cur[3].append((p, 16 * nloop)); p += 16 * nloop
            else: break
        o, n = self.xfers[0][3][0]
        self.clut = np.frombuffer(bytes(self.b[o:o + 64]), np.uint8).reshape(16, 4)
        self.tex_dbw, self.tw32, self.th32, self.chunks = self.xfers[1]
        self.W, self.H = self.tw32 * 2, self.th32 * 4
        codes = [g[0] for g in self.glyphs]                         # 이진 탐색 구간은 «원본 기준»으로 정해 둠(한글 넣은 뒤 계산하면 구간이 끊김, 12-18)
        breaks = [i for i in range(self.n - 1) if codes[i] > codes[i + 1]]
        self.sort_lo = breaks[0] + 1 if breaks and breaks[0] < 64 else 0
        after = [b for b in breaks if b >= self.sort_lo]
        self.sort_hi = after[0] + 1 if after else self.n

    def _raw(self):
        return b''.join(bytes(self.b[o:o + n]) for o, n in self.chunks)[:self.tw32 * self.th32 * 4]

    def texture(self):
        return gsmem.psmt4(gsmem.ct32_write(self._raw(), 0, self.tex_dbw, self.tw32, self.th32), 0, self.W // 64, self.W, self.H)

    def set_texture(self, img):
        m = gsmem.psmt4_write(np.zeros(4 << 20, np.uint8), img, 0, self.W // 64)
        d = gsmem.ct32_read(m, 0, self.tex_dbw, self.tw32, self.th32); q = 0
        for o, n in self.chunks:
            k = min(n, len(d) - q); self.b[o:o + k] = d[q:q + k]; q += k

    def set_glyph(self, i, g):
        self.glyphs[i] = list(g); struct.pack_into('<8H', self.b, self.gofs + 16 * i, *g)

    def bytes(self): return bytes(self.b)

    def resort(self):
        """가운데 구간(앞쪽 ASCII 묶음 뒤 ~ 끝 덧붙인 칸 앞)을 코드 순으로 다시 정렬 — 게임은 이 구간을 이진 탐색(12-18 PoC1 빈칸·쓰레기 그림)
        끝 덧붙인 칸 = 정렬이 깨지는 마지막 지점 뒤(원본 1170~). ASCII 바로 찾기 표(0x14~)는 코드로 다시 가리킴"""
        lo, hi = self.sort_lo, self.sort_hi                         # 원본 13~1169
        mid = sorted(self.glyphs[lo:hi], key=lambda g: g[0])
        assert len({g[0] for g in mid}) == len(mid), '코드 겹침'
        old = [list(g) for g in self.glyphs]
        for k, g in enumerate(mid): self.set_glyph(lo + k, g)
        tab = list(struct.unpack_from('<256H', self.b, 0x14))
        for c in range(256):
            if tab[c] != 0xFFFF and lo <= tab[c] < hi:              # 정렬 구간 안을 가리키는 것만(끝 덧붙인 칸을 가리키는 건 그대로)
                oc = old[tab[c]][0]
                tab[c] = next(i for i in range(lo, hi) if self.glyphs[i][0] == oc)
        struct.pack_into('<256H', self.b, 0x14, *tab)
        return lo, hi
