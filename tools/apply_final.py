# -*- coding: utf-8 -*-
"""최종 번역 만들기(12-18 하스피 승인): 병합본 → 일본판 단추 배정(check_tokens_ja 출력) → 시스템 메시지 고침(fix_system_ko.tsv)
   → 1·2편 용어 통일 + 받침 바뀐 뒤 조사 맞춤 → 조사 병기·서식 뒤 조사 정리 → data/ko/final_ko.tsv
   python tools/apply_final.py <프로젝트> <단추 맞춘 tsv> <출력>"""
import sys, os, re
TERMS = [   # (바꿀 말, 새 말) — 12-18 하스피 «추천안대로»
    ('제렉', '제레크'), ('랜덜라', '랜달라'), ('합다자르', '하브다자르'), ('두르벰', '더르벰'),
    ('클랭게딘', '클랑게딘'), ('하퍼단', '하퍼'), ('보주', '오브'), ('극한 모드', '익스트림 모드'), ('서부 하트랜드', '서부 심장지대'), ('세스스', '세스시스'), ('달 엘프', '문 엘프'), ('엘프의 노래 선술집', '엘프송 선술집'),
]
JOSA = [('이라고', '라고'), ('이에요', '예요'), ('으로', '로'), ('이', '가'), ('을', '를'), ('은', '는'), ('과', '와'), ('아', '야')]
def jong(c):
    k = ord(c) - 0xAC00
    return k % 28 if 0 <= k < 11172 else 0
def fix_josa(word, josa):
    b = jong(word[-1]); out = josa
    for has, no in JOSA:
        if josa in (has, no):
            if josa in ('으로', '로'): out = '로' if (b == 0 or b == 8) else '으로'
            elif has in ('이라고', '이에요'): out = has if b else no
            else: out = has if b else no
            break
    return out
def replace_term(s, old, new):
    def sub(m):
        j = m.group(2) or ''
        return new + (fix_josa(new, j) if j else '')
    return re.sub(re.escape(old) + r'(이라고|이에요|으로|로|이|가|을|를|은|는|과|와|아|야)?(?![가-힣])' if True else '', sub, s) if True else s
def replace_term2(s, old, new):
    # 낱말 뒤에 무엇이 와도 바꾸고, 받침 따라 갈리는 조사만 새 말에 맞춤(«이»는 뒤가 한글 아니면 조사, 한글이면 서술격이라 그대로)
    pat = re.compile(re.escape(old) + r'(이라고|이에요|으로|이(?![가-힣])|가(?![가-힣])|을|를|은|는|과|와|로)?')
    return pat.sub(lambda m: new + (fix_josa(new, m.group(1)) if m.group(1) else ''), s)
def josa_rules(i, ko):
    # 단추 기호 뒤 «을(를)·은(는)» 병기 → «버튼» 낱말에 조사
    ko = re.sub(r'(\S+ 버튼) ([{}~|\x84\x86]) ?(을|은)\((를|는)\)', r'\2 \1\3', ko)
    ko = re.sub(r'([{}~|\x84\x86]) ?을\(를\)', r'\1 버튼을', ko)
    ko = re.sub(r'([{}~|\x84\x86]) ?은\(는\)', r'\1 버튼은', ko)
    ko = re.sub(r'(%c)(으로|로)(?=[ 가-힣])', r'\1 버튼으로', ko)
    ko = re.sub(r'(%d)(와|과) (%d)의', r'\1, \3의', ko)
    ko = ko.replace('저장 데이터 %d을(를)', '저장 데이터 %d번을').replace('플레이어 %d을(를) ', '플레이어 %d ')
    ko = ko.replace('\x85', '...')
    return ko
def main(proj, src, out):
    rows = [l.split('\t') for l in open(src, encoding='utf-8').read().split('\n')[1:] if l]
    fix = {}
    fp = os.path.join(proj, 'data', 'ko', 'fix_system_ko.tsv')
    if os.path.exists(fp):
        for l in open(fp, encoding='utf-8').read().split('\n')[1:]:
            if l.strip(): p = l.split('\t'); fix[p[0]] = p[1]
    res = []; changed = 0
    for i, en, ko in rows:
        k0 = ko
        if i in fix: ko = fix[i]
        if re.match(r'gtext:(down|up)ToL\d', i): ko = re.sub(r'레벨 ?(\d+)(으로|로)', r'\1층으로', ko); ko = re.sub(r'레벨 ?(\d+)', r'\1층', ko)
        for old, new in TERMS: ko = replace_term2(ko, old, new)
        if 'Extreme' in en: ko = replace_term2(ko, '극한', '익스트림')
        if 'Gauntlet' in en:                                                   # 12-18 하스피 «건틀릿, 소서리스로 통일» — 2편 표현에 맞춤
            ko = replace_term2(ko, '시련', '건틀릿')
            ko = ko.replace('건틀릿의 길에서는', '건틀릿 안에서는').replace('건틀릿의 길에서 나가기', '건틀릿 나가기').replace('건틀릿의 길', '건틀릿')
        if 'Sorceress' in en: ko = replace_term2(ko, '소서러', '소서리스')
        if re.search(r'(?i)rejuv', en): ko = re.sub(r'(?<!마력 )회복 물약', '마력 회복 물약', ko)   # 12-19 하스피 «마력 회복 물약으로 통일»
        if re.search(r'(?i)caravan', en): ko = re.sub(r'대상(?=[ 의을이은과행마주경포에]|$)', '상단', ko)   # 12-19 하스피 «대상 경비병은 모호» → 상단
        ko = re.sub(r'(?:마력 )?회복 물약' if re.search(r'(?i)rejuv', en) else r'마력 회복 물약', '마력 물약', ko)   # 12-19 하스피 «마력 물약» (두 편)
        ko = josa_rules(i, ko)
        if ko != k0: changed += 1
        res.append((i, en, ko))
    open(out, 'w', encoding='utf-8', newline='\n').write('id\tEN\tKO\n' + ''.join('\t'.join(r) + '\n' for r in res))
    print(proj, '최종', len(res), '줄 · 바뀐 줄', changed)
    return res
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); main(*sys.argv[1:])
