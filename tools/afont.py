# -*- coding: utf-8 -*-
"""영문 글꼴(FONT.LMP gamefont*.fnt) — 텍스처 = PSMT4 직접 전송(4비트 선형), 인게임용 짝·홀 필드 나눔
   AFont(b): .img(필드 되돌린 원래 그림) .glyphs .clut · set_glyph · bytes()"""
import struct
import numpy as np
class AFont:
    def __init__(self, b):
        self.b = bytearray(b)
        self.n, self.h, _, self.gofs, _, self.tofs = struct.unpack_from('<HHIIII', b, 0)
        self.glyphs = [list(struct.unpack_from('<8H', b, self.gofs + 16 * i)) for i in range(self.n)]
        p = (self.tofs + 0x50 + 15) & ~15; imgs = []; W = H = 0
        while p + 16 <= len(b):
            lo, hi = struct.unpack_from('<QQ', b, p); nloop = lo & 0x7fff; flg = (lo >> 58) & 3; p += 16
            if flg == 0:
                for i in range(nloop):
                    dd, a = struct.unpack_from('<QQ', b, p); p += 16
                    if a & 0xff == 0x52: W, H = dd & 0xfff, (dd >> 32) & 0xfff
            elif flg == 2: imgs.append((p, 16 * nloop, W, H)); p += 16 * nloop
            else: break
        (cp, cn, _, _), (self.tp, self.tn, self.W, self.H) = imgs[0], imgs[-1]
        self.clut = np.frombuffer(bytes(self.b[cp:cp + 64]), np.uint8).reshape(16, 4)
        raw = np.frombuffer(bytes(self.b[self.tp:self.tp + self.tn]), np.uint8)
        fld = np.stack([raw & 15, raw >> 4], -1).reshape(self.H, self.W)
        self.fh = self.H // 2
        self.img = fld.copy(); self.img[0::2] = fld[:self.fh]; self.img[1::2] = fld[self.fh:2 * self.fh]
    def set_glyph(self, i, g):
        self.glyphs[i] = list(g); struct.pack_into('<8H', self.b, self.gofs + 16 * i, *g)
    def bytes(self):
        fld = np.empty_like(self.img); fld[:self.fh] = self.img[0::2]; fld[self.fh:2 * self.fh] = self.img[1::2]
        f = fld.reshape(-1, 2).astype(np.uint8); raw = (f[:, 0] & 15) | ((f[:, 1] & 15) << 4)
        self.b[self.tp:self.tp + self.tn] = raw.tobytes(); return bytes(self.b)
