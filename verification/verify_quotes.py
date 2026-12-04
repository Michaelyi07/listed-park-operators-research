# -*- coding: utf-8 -*-
"""Quote traceability + AC mechanical checks for order 3274 deliverables.
Run: python verify_quotes.py  (cwd = repo/  or deliverables/3274/)
Outputs verification/quote_check_output.txt with real command and raw results.
"""
import re, os, sys, io, csv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # repo/
BASE = os.path.dirname(ROOT)  # deliverables/3274/
EXTRACT_DIR = os.path.join(os.path.dirname(ROOT), 'extract')  # ../extract next to repo/
if not os.path.isdir(EXTRACT_DIR):
    EXTRACT_DIR = os.path.join(ROOT, '..', 'extract')

REPORTS = [
    ('600895', 2022, 'extract/600895_2022_annual.md'),
    ('600895', 2023, 'extract/600895_2023_annual.md'),
    ('600895', 2024, 'extract/600895_2024_annual.md'),
    ('600895', 2025, 'extract/600895_2025_annual.md'),
    ('601512', 2022, 'extract/601512_2022_annual.md'),
    ('601512', 2023, 'extract/601512_2023_annual.md'),
    ('601512', 2024, 'extract/601512_2024_annual.txt'),
    ('601512', 2025, 'extract/601512_2025_annual.txt'),
]

def load_pages(path):
    txt = open(path, encoding='utf-8').read()
    if '<!-- Page' in txt:
        parts = re.split(r'<!--\s*Page\s+(\d+)\s*-->', txt)
        pages = {}
        for i in range(1, len(parts), 2):
            pages[int(parts[i])] = parts[i + 1]
        return pages
    parts = re.split(r'===== 第(\d+)页 / (\d+) =====', txt)
    pages = {}
    for i in range(1, len(parts), 3):
        pages[int(parts[i])] = parts[i + 2]
    return pages

STRIP = re.compile(r'[\s「」『』“”‘’\'\"]+')

def norm(s):
    return STRIP.sub('', s)

def main():
    out = io.StringIO()
    out.write('$ python verification/verify_quotes.py   (run 2026-12-04, Windows, Python %s)\n\n' % sys.version.split()[0])

    # index reports
    corpus = []  # (code, year, page, normtext)
    for code, year, rel in REPORTS:
        p = os.path.join(BASE, rel)
        pages = load_pages(p)
        for pg, body in pages.items():
            corpus.append((code, year, pg, norm(body)))
    out.write('indexed %d report-pages from 8 annual reports\n' % len(corpus))

    # index web snapshots (fetched 2026-12-04, see web_sources headers)
    ws_dir = os.path.join(ROOT, 'verification', 'web_sources')
    n_ws = 0
    if os.path.isdir(ws_dir):
        for fn in sorted(os.listdir(ws_dir)):
            if fn.endswith('.txt'):
                body = open(os.path.join(ws_dir, fn), encoding='utf-8').read()
                corpus.append(('WEB', 0, fn, norm(body)))
                n_ws += 1
    out.write('indexed %d web source snapshots\n\n' % n_ws)

    # collect quoted spans from deliverable md files; also cross-check claimed citation pages
    targets = ['memo/research_memo_zh.md', 'tables/stages_x_tools.md', 'tables/metrics_definitions.md']
    n_ok = n_fail = n_pg_ok = n_pg_fail = 0
    CITE = re.compile(r'(20\d\d)\s*年报第\s*([\d、,，\-\u2014\s]+?)页')
    for t in targets:
        fp = os.path.join(ROOT, t)
        txt = open(fp, encoding='utf-8').read()
        out.write('== %s ==\n' % t)
        # section context for company inference (memo)
        cur_company = None
        for line in txt.split('\n'):
            if re.match(r'^#{1,3}\s', line):
                if '张江高科' in line:
                    cur_company = '600895'
                elif '中新集团' in line:
                    cur_company = '601512'
            spans = list(re.finditer(r'「([^」]{8,})」', line))
            for m in spans:
                sp = m.group(1)
                # collect ALL citation (year,page-set) pairs within 260 chars after span (stop at next 「)
                rest = line[m.end():]
                rest = rest.split('「')[0][:260]
                cited = set()  # (year, page)
                for cm in CITE.finditer(rest):
                    year = int(cm.group(1))
                    pages = [int(p) for p in re.split(r'[、,，\-\u2014\s]+', cm.group(2).strip()) if p.isdigit()]
                    for p in pages:
                        cited.add((year, p))
                frags = [f for f in norm(sp).split('……') if len(f) >= 6]
                for fr in frags:
                    hits = sorted({(c, y, pg) for c, y, pg, body in corpus if fr in body})
                    ar_hits = {h for h in hits if h[0] != 'WEB'}
                    web_hits = {pg for c, y, pg in hits if c == 'WEB'}
                    if hits:
                        n_ok += 1
                        pages_by = {}
                        for c, y, pg in sorted(ar_hits):
                            pages_by.setdefault((c, y), []).append(pg)
                        parts = []
                        for (c, y), v in sorted(pages_by.items()):
                            parts.append('%s-%d p%s' % (c, y, ','.join(map(str, v))))
                        if web_hits:
                            parts.append('WEB:' + ','.join(sorted(str(p) for p in web_hits)))
                        hs = '; '.join(parts)
                    else:
                        n_fail += 1
                        hs = ''
                    page_msg = ''
                    if cited and ar_hits:
                        found = {(c, y, pg) for c, y, pg in ar_hits if (y, pg) in cited}
                        if found:
                            n_pg_ok += 1
                            page_msg = ' [page-check OK: cited %s | matched %s]' % (
                                sorted(cited), sorted({(y, pg) for c, y, pg in found}))
                        else:
                            n_pg_fail += 1
                            page_msg = ' [PAGE-MISMATCH: cited %s | found %s]' % (
                                sorted(cited), sorted({(c, y, pg) for c, y, pg in ar_hits}))
                    if hits:
                        out.write('PASS | %s | %s%s\n' % (fr[:48], hs, page_msg))
                    else:
                        out.write('FAIL | %s\n' % fr[:80])
        out.write('\n')

    out.write('summary: %d fragments PASS, %d fragments FAIL; page-check %d OK, %d MISMATCH\n\n' % (n_ok, n_fail, n_pg_ok, n_pg_fail))

    # AC2: stage names verbatim in stages table
    st = open(os.path.join(ROOT, 'tables/stages_x_tools.md'), encoding='utf-8').read()
    out.write('== AC2 stage names verbatim ==\n')
    for name in ['线索获取', '接待参观', '项目评审', '签约', '入驻服务']:
        out.write('%s : %s\n' % (name, 'OK' if name in st else 'MISSING'))
    out.write('\n')

    # AC3: no monetary figures inside metrics table (digits followed by 元/万元/亿元/美元)
    mt = open(os.path.join(ROOT, 'tables/metrics_definitions.md'), encoding='utf-8').read()
    body = mt.split('|---|')[1] if '|---|' in mt else mt
    money = re.findall(r'\d+(?:\.\d+)?\s*(?:元|万元|亿元|亿美元|美元)', body)
    out.write('== AC3 money-figure scan in metrics table ==\n')
    out.write('matches: %s\n' % (money if money else 'none (PASS)'))
    out.write('\n')

    # AC4: registry rows and access dates
    with open(os.path.join(ROOT, 'sources/registry.csv'), encoding='utf-8-sig') as f:
        rows = list(csv.reader(f))
    data = [r for r in rows[1:] if r and r[0].strip()]
    dated = [r for r in data if len(r) > 6 and re.match(r'\d{4}-\d{2}-\d{2}', r[6])]
    out.write('== AC4 source registry ==\n')
    out.write('rows=%d (need >=8), with access date=%d (need all)\n' % (len(data), len(dated)))
    out.write('unique URL count=%d\n' % len({r[5] for r in data}))

    txt_out = out.getvalue()
    os.makedirs(os.path.join(ROOT, 'verification'), exist_ok=True)
    open(os.path.join(ROOT, 'verification', 'quote_check_output.txt'), 'w', encoding='utf-8').write(txt_out)
    print(txt_out[-1500:])

if __name__ == '__main__':
    main()
