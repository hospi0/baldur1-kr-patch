# -*- coding: utf-8 -*-
"""빌드용 «(사본, uni 기본이름, 키) → 한국어» — 최종본 + 일본판 전용 번역 + 중복(dups) + 종족 갈래, 추출기 id 규칙 그대로"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
def unesc(s): return s.replace('\\n', '\n').replace('\\t', '\t').replace('\\r', '\r').replace('\\\\', '\\')
def load_ko():
    ko = {}
    for l in open(os.path.join(ROOT, 'data', 'ko', 'final_ko.tsv'), encoding='utf-8').read().split('\n')[1:]:
        if l.strip(): p = l.split('\t'); ko[p[0]] = unesc(p[2])
    jf = os.path.join(ROOT, 'data', 'ko', 'ja_only_ko.tsv')
    for l in open(jf, encoding='utf-8').read().split('\n')[1:]:
        if l.strip() and not l.startswith('#'): p = l.split('\t'); ko[unesc(p[0])] = unesc(p[1])
    # ★일본판 cuttown_cut 키 배치: 영어 introcut_text1(«Easy pickings…») = 일본 lalal101, 일본 introcut_text1 = 일본판 전용 나레이션
    if 'cuttown_cut:introcut_text1' in ko: ko['cuttown_cut:lalal101'] = ko['cuttown_cut:introcut_text1']
    for l in open(os.path.join(ROOT, 'data', 'ko', 'narr_ko.tsv'), encoding='utf-8').read().split('\n')[1:]:
        if l.strip(): p = l.split('\t'); ko[p[0]] = unesc(p[1])
    for l in open(os.path.join(ROOT, 'data', 'dups.tsv'), encoding='utf-8').read().split('\n')[1:]:
        if l.strip() and not l.startswith('#'):
            a, b = l.split('\t')[:2]
            if b in ko and a not in ko: ko[a] = ko[b]
    for fn in ('fix_system_ko.tsv', 'tone_fix_ko.tsv'):             # 시스템 메시지·말투 고침은 일본판 전용 줄에도 마지막에 덮어씀
        fp = os.path.join(ROOT, 'data', 'ko', fn)
        if os.path.exists(fp):
            for l in open(fp, encoding='utf-8').read().split('\n')[1:]:
                if l.strip(): p = l.split('\t'); ko[p[0]] = unesc(p[1])
    import apply_final                                           # 일본판 전용·나레이션 줄에도 1·2편 용어 통일(하퍼스→하퍼 등)
    for k in list(ko):
        v = ko[k]
        for old, new in apply_final.TERMS: v = apply_final.replace_term2(v, old, new)
        ko[k] = v.replace('하퍼스', '하퍼')
    return ko
def lookup(ko, base, src, key, main):
    """id = base:key (기준 사본·같은 내용 사본) 또는 base@SRC:key (내용 다른 사본)"""
    for i in (('%s:%s' % (base, key)) if main else ('%s@%s:%s' % (base, src, key)), '%s:%s' % (base, key)):
        if i in ko: return ko[i]
    return None
