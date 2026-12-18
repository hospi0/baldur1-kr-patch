# -*- coding: utf-8 -*-
r"""글꼴 후보 미리보기(2026-12-18) — 원본 japfontsmall0(16px 칸, 16색 팔레트) vs 한글 후보
  게임과 같은 조건: PS2 640폭 원래 크기로 대사 상자 배경 위에 찍고 → 에뮬 화면 배율(1719/640)로 쌍선형 확대
  한글 후보는 4배 초과 표본으로 그려 팔레트(투명·반투명 검은 테두리·회색~흰 글자 16단계)로 양자화
  python tools/font_preview.py → work/preview/font_compare.png"""
import os, sys, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); import gsmem
S = 1719 / 640
FNT = os.path.join(ROOT, 'work', 'font', 'japfontsmall0.fnt')
GAL = r'C:\claude\project\conker-kr-patch\my folder\Galmuri-v2.40.3\Galmuri14.ttf'
CANDS = [('맑은 고딕 굵게', r'C:\Windows\Fonts\malgunbd.ttf', 15, None),
         ('Noto Sans KR 굵게', r'C:\Windows\Fonts\NotoSansKR-VF.ttf', 15, b'Bold'),
         ('한산뜻돋움 굵게', r'C:\Windows\Fonts\HanSantteutDotum-Bold.ttf', 15, None),
         ('갈무리14(픽셀)', GAL, 14, None)]
LINE_JA = 'だめよ。そんなわけにはいかないわ。'
LINE_KO = '안 돼요. 그럴 수는 없어요. 누가 노래하죠?'


def original():
    b = open(FNT, 'rb').read()
    n = struct.unpack_from('<H', b, 0)[0]
    g = {}
    for i in range(n):
        c, x0, x1, y0, y1, yo, adv, f = struct.unpack_from('<8H', b, 0x214 + 16 * i); g[c] = (x0, x1, y0, y1, yo, adv)
    clut = np.frombuffer(b[0x4ce0:0x4ce0 + 64], np.uint8).reshape(16, 4).astype(np.float32)
    tex = gsmem.psmt4(gsmem.ct32_write(b[0x4d70:0x4d70 + 512 * 96 * 4], 0, 8, 512, 96), 0, 16, 1024, 384)
    rgba = clut[tex]; rgba[..., 3] = np.minimum(rgba[..., 3] * 2, 255)          # PS2 알파 0x80 = 1.0
    return g, rgba, clut


def draw_original(canvas, x, y, text, g, rgba):
    for ch in text:
        if ord(ch) not in g: x += 8; continue
        x0, x1, y0, y1, yo, adv = g[ord(ch)]
        blit(canvas, rgba[y0:y1, x0:x1], x, y + yo - 6); x += adv
    return x


def blit(canvas, src, x, y):
    h, w = src.shape[:2]; a = src[..., 3:4] / 255.0
    region = canvas[y:y + h, x:x + w]; region[:] = region * (1 - a) + src[..., :3] * a


def palette():
    """원본과 같은 짜임: 0 투명 · 1~4 검은 테두리(알파 단계) · 5~15 회색→흰색(불투명)"""
    P = [(0, 0, 0, 0)] + [(0, 0, 0, a) for a in (70, 130, 190, 255)] + [(int(v), int(v), int(v), 255) for v in np.linspace(40, 255, 11)]
    return np.array(P, np.float32)


def render_ko(path, size, variation, text):
    big = 4; H = 16 * big
    f = ImageFont.truetype(path, size * big)
    if variation:
        try: f.set_variation_by_name(variation)
        except Exception: pass
    w = int(f.getlength(text)) + 8 * big
    m = Image.new('L', (w, H + 4 * big), 0); ImageDraw.Draw(m).text((2 * big, 0), text, font=f, fill=255)
    fill = np.asarray(m.resize((w // big, (H + 4 * big) // big), Image.LANCZOS), np.float32) / 255
    # 테두리: 글자 알파를 1px 넓혀 오른쪽 아래로 그림자 겸 테두리
    out = np.asarray(Image.fromarray((fill * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)), np.float32) / 255
    sh = np.zeros_like(out); sh[1:, 1:] = out[:-1, :-1]; edge = np.maximum(out, sh)
    P = palette(); h, w2 = fill.shape
    # 각 화소 = 테두리 검정 위에 글자(흰 정도 fill) — 팔레트에서 가장 가까운 것
    rgb = fill * 255; alpha = np.maximum(edge, fill) * 255
    want = np.stack([rgb, rgb, rgb, alpha], -1)
    d = ((want[:, :, None, :] - P[None, None]) ** 2).sum(-1); idx = d.argmin(-1)
    q = P[idx]; return q


def main():
    os.makedirs(os.path.join(ROOT, 'work', 'preview'), exist_ok=True)
    bg = Image.open(os.path.join(ROOT, 'work', 'states', '6.png')).convert('RGB')
    col = np.asarray(bg.crop((1500, 1180, 1600, 1230)), np.float32).reshape(-1, 3).mean(0)   # 글자 없는 대사 상자 바탕색
    box = Image.new('RGB', (int(1159 / S), 40), tuple(int(v) for v in col))
    g, rgba, clut = original()
    rows = []
    def panel(label, fn):
        c = np.asarray(box, np.float32).copy(); fn(c)
        im = Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).resize((int(c.shape[1] * S), int(c.shape[0] * S)), Image.BILINEAR)
        lab = Image.new('RGB', (im.width, 34), (20, 20, 20)); ImageDraw.Draw(lab).text((8, 4), label, font=ImageFont.truetype(r'C:\Windows\Fonts\malgunbd.ttf', 22), fill=(255, 220, 120))
        rows.extend([lab, im])
    panel('원본 일본어 글꼴(16px, 그대로)', lambda c: draw_original(c, 20, 12, LINE_JA, g, rgba))
    for name, path, size, var in CANDS:
        def f(c, path=path, size=size, var=var):
            q = render_ko(path, size, var, LINE_KO); blit(c, q, 20, 8)
        panel('한글 후보: %s (16px 칸 안, 4배 표본 AA → 16색)' % name, f)
    # 2번 방식: 고해상도 텍스처(16px×배율로 그림)를 16px 자리에 — 에뮬 내부 해상도 올렸을 때 보이는 모습
    for name, path, size, var in CANDS[:2]:
        big = Image.new('RGB', (int(box.width * S), int(box.height * S)), tuple(int(v) for v in col))
        f = ImageFont.truetype(path, int(size * S))
        if var:
            try: f.set_variation_by_name(var)
            except Exception: pass
        dr = ImageDraw.Draw(big); x, y = int(20 * S), int(8 * S)
        for dx, dy in ((2, 2), (1, 1), (2, 1), (1, 2)): dr.text((x + dx, y + dy), LINE_KO, font=f, fill=(0, 0, 0))
        dr.text((x, y), LINE_KO, font=f, fill=(255, 255, 255))
        lab = Image.new('RGB', (big.width, 34), (20, 20, 20)); ImageDraw.Draw(lab).text((8, 4), '2번 방식(고해상도 텍스처): %s — 에뮬 내부 해상도 올렸을 때' % name, font=ImageFont.truetype(r'C:\Windows\Fonts\malgunbd.ttf', 22), fill=(120, 220, 255))
        rows.extend([lab, big])
    W = max(r.width for r in rows); out = Image.new('RGB', (W, sum(r.height for r in rows)), (0, 0, 0)); y = 0
    for r in rows: out.paste(r, (0, y)); y += r.height
    p = os.path.join(ROOT, 'work', 'preview', 'font_compare.png'); out.save(p); print(p, out.size)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); main()
