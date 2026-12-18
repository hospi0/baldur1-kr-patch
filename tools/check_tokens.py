# -*- coding: utf-8 -*-
"""병합본 토큰 검사: 서식(%s %d %c %%), 줄바꿈(\\n 문자열·실제), 단추 기호(영어판 { } ~ | 등 → 일본판 숫자 코드?), 제어문자"""
import sys, re, collections
TOK = re.compile(r'%[-+ 0#]*\d*(?:\.\d+)?[sdcfuxX%]|\\n|\n|[\x00-\x09\x0b-\x1f]')
def toks(s): return collections.Counter(TOK.findall(s))
def main(path):
    rows = [l.split('\t') for l in open(path, encoding='utf-8').read().split('\n')[1:] if l]
    bad = []
    for i, en, ko in rows:
        if toks(en) != toks(ko): bad.append((i, dict(toks(en)), dict(toks(ko)), en[:60], ko[:60]))
    print(path, '줄', len(rows), '토큰 다름', len(bad))
    for b in bad: print(' ', b)
    # 영어에 남은 특수 기호 종류
    sym = collections.Counter(c for _, en, _ in rows for c in en if not c.isalnum() and c not in " .,'!?-:;\"()/*&+%\n\\")
    print('영어 특수 기호', sym.most_common(30))
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); main(sys.argv[1])
