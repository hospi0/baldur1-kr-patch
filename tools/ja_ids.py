# -*- coding: utf-8 -*-
"""id → 일본어 원문(추출기와 같은 id 규칙) — 토큰 기준은 «번역이 들어갈 일본어 칸»"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import extract
def ja_map(iso):
    T = extract.table(iso); out = {}
    for (base, l), copies in T.items():
        if l != 'ja': continue
        main_src, main_kv = copies[0]
        for k, v in main_kv.items(): out['%s:%s' % (base, k)] = v
        for src, kv in copies[1:]:
            for k, v in kv.items():
                if main_kv.get(k) != v: out['%s@%s:%s' % (base, src, k)] = v
    return out
