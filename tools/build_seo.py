#!/usr/bin/env python3
"""검색 유입용 정적 페이지 생성기 (품목·가이드·허브·sitemap·robots)

usage: python3 build_seo.py <앱 폴더> <출력 폴더> [--base https://urijip.rudwls1378.workers.dev/] [--date YYYY-MM-DD]

- 입력: <앱 폴더>/data.json, <앱 폴더>/src.html 의 `const COLUMNS = [ … ];`, `PLACE_LOC`, `AFTER` 리터럴 (node로 평가)
- 출력 폴더 = 사이트 루트 (앱 index.html, assets/ 가 같은 루트에 있다고 가정 · 페이지 안 경로는 상대 경로)
- 데이터에 있는 문장·수치만 사용. JS 없음, 외부 요청 없음 (본문 글꼴은 설치된 Pretendard → 시스템 글꼴)
"""
import argparse, datetime, html, json, os, re, shutil, subprocess, sys

ap = argparse.ArgumentParser()
ap.add_argument('app'); ap.add_argument('out')
ap.add_argument('--base', default='https://urijip.rudwls1378.workers.dev/')
ap.add_argument('--date', default=datetime.date.today().isoformat())
A = ap.parse_args()
BASE = A.base if A.base.endswith('/') else A.base + '/'
APP, OUT = os.path.abspath(A.app), os.path.abspath(A.out)
SITE = '우리 집'


def die(msg):
    print('build_seo: ' + msg, file=sys.stderr); sys.exit(1)


# ---------------- 입력 ----------------
try:
    DATA = json.loads(open(os.path.join(APP, 'data.json'), encoding='utf-8').read().replace(' (검수 대기)', ''))
except Exception as e:
    die(f'data.json 읽기 실패: {e}')
SRC = open(os.path.join(APP, 'src.html'), encoding='utf-8').read()
NODE = next((n for n in ['/opt/node22/bin/node', shutil.which('node')] if n and os.path.exists(n)), None)
if not NODE: die('node 없음')


def js_literal(name, opener, closer):
    m = re.search(r'^const ' + re.escape(name) + r' = ' + re.escape(opener), SRC, re.M)
    if not m: die(f'src.html 에서 {name} 리터럴을 찾지 못함')
    i = m.end() - 1
    if opener == '[':   # 여러 줄 배열: 줄 맨 앞 '];' 까지
        j = SRC.find('\n' + closer + ';', i)
        if j < 0: die(f'{name} 끝을 찾지 못함')
        lit = SRC[i:j + 1 + len(closer)]
    else:               # 한 줄 객체
        j = SRC.find('\n', i); lit = SRC[i:j].rstrip().rstrip(';')
    r = subprocess.run([NODE, '-e', f'process.stdout.write(JSON.stringify(({lit})))'], capture_output=True, text=True, timeout=30)
    if r.returncode: die(f'{name} 평가 실패: {r.stderr[:300]}')
    return json.loads(r.stdout)


COLUMNS = js_literal('COLUMNS', '[', ']')
PLACE_LOC = js_literal('PLACE_LOC', '{', '}')
AFTER = js_literal('AFTER', '{', '}')
CAT_TINT = js_literal('CAT_TINT', '{', '}')
ITEMS = DATA['items']; CAT_NAME = dict(DATA['cats']); CAT_INTRO = DATA.get('catIntro', {})
BY_ID = {i['id']: i for i in ITEMS}
if len({i['slug'] for i in ITEMS}) != len(ITEMS): die('slug 중복')
if not COLUMNS: die('COLUMNS 비어 있음')

e = lambda s: html.escape(str(s if s is not None else ''), quote=True)
split = lambda s: [x.strip() for x in re.split(r'\s+·\s+', str(s or '')) if x.strip()]


def ro(w):
    """조사 (으)로"""
    c = ord(w[-1]) - 0xAC00
    if not 0 <= c <= 11171: return w + '로'
    j = c % 28
    return w + ('로' if j in (0, 8) else '으로')


def clip(s, n=120):
    """단어 경계에서 자르기 (n자 이내)"""
    s = re.sub(r'\s+', ' ', s).strip()
    if len(s) <= n: return s
    cut = s[:n - 1]
    k = cut.rfind(' ')
    if k > n * 0.6: cut = cut[:k]
    return cut.rstrip(' ,·.:') + '…'


# ---------------- 공통 틀 ----------------
CSS = """@font-face{font-family:'Galmuri11';src:url(%(R)sassets/fonts/Galmuri11-Bold.woff2) format('woff2');font-weight:700;font-display:swap}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%%}
body{margin:0;background:#EEF4FA radial-gradient(#D6E5F3 1px,transparent 1.3px) 0 0/14px 14px;color:#24303D;font:400 16px/1.7 Pretendard,'Pretendard Variable',-apple-system,BlinkMacSystemFont,'Apple SD Gothic Neo','Noto Sans KR','Malgun Gothic',system-ui,sans-serif;word-break:keep-all;overflow-wrap:anywhere}
a{color:#3B74B5}
img{display:block}
.px{image-rendering:pixelated}
.bar{display:flex;align-items:center;justify-content:space-between;gap:12px;max-width:720px;margin:0 auto;padding:8px 16px}
.brand{display:inline-flex;align-items:center;gap:8px;min-height:44px;font:700 17px/1 'Galmuri11',sans-serif;color:#24303D;text-decoration:none}
.brand img{width:28px;height:28px}
.bar a.open{display:inline-flex;align-items:center;min-height:44px;padding:0 14px;border:1.5px solid #3B74B5;border-radius:22px;background:#FFFFFF;font-size:14px;font-weight:700;text-decoration:none}
main{max-width:720px;margin:0 auto;padding:4px 16px 24px}
.crumb ol{display:flex;flex-wrap:wrap;align-items:center;gap:0;margin:0;padding:0;list-style:none;font-size:13px;color:#5B6673}
.crumb li{display:flex;align-items:center;min-height:44px}
.crumb li+li::before{content:'›';margin:0 4px;color:#8A96A3}
.crumb a,footer a,.cats a{display:inline-flex;align-items:center;min-height:44px;min-width:44px}
.crumb a{color:#5B6673}
.card{margin-top:14px;padding:20px 18px;border:1px solid #CFDFEE;border-radius:18px;background:#FFFFFF;box-shadow:0 2px 0 rgba(170,200,228,.35)}
.hero{display:flex;align-items:center;gap:16px}
.pic{flex:none;display:flex;align-items:center;justify-content:center;width:88px;height:88px;border-radius:20px}
.eyebrow{margin:0;font-size:13px;font-weight:700;color:#3B74B5}
h1{margin:4px 0 0;font:700 28px/1.25 'Galmuri11',sans-serif;letter-spacing:0}
h2{margin:30px 0 10px;font:700 18px/1.35 'Galmuri11',sans-serif;letter-spacing:0}
.lead{margin:12px 0 0;font-size:17px;color:#3A4654}
p{margin:10px 0 0}
.facts{margin:0;border-top:1px solid #DCE6F0}
.facts div{display:flex;gap:12px;padding:12px 0;border-bottom:1px solid #DCE6F0}
.facts dt{flex:none;width:84px;font-size:14px;color:#5B6673}
.facts dd{margin:0;font-weight:600}
.facts dd small{display:block;margin-top:2px;font-size:13px;font-weight:400;color:#5B6673}
ul.ck,ul.warn{margin:0;padding:0;list-style:none}
ul.ck li,ul.warn li{position:relative;padding:10px 0 10px 26px;border-top:1px solid #DCE6F0}
ul.ck li::before{content:'';position:absolute;left:4px;top:17px;width:10px;height:5px;border:solid #3B74B5;border-width:0 0 2.5px 2.5px;transform:rotate(-45deg)}
ul.warn li::before{content:'!';position:absolute;left:3px;top:12px;width:16px;height:16px;border-radius:8px;background:#B23A3A;color:#FFFFFF;font-size:11px;font-weight:700;line-height:16px;text-align:center}
.src{margin-top:18px;font-size:12px;color:#5B6673}
.src a{color:#5B6673}
.app{margin-top:26px;padding:16px;border:1.5px solid #3B74B5;border-radius:18px;background:#FFFFFF}
.apr{display:flex;align-items:center;gap:12px}
.apr img{flex:none;width:56px;height:auto}
.apr p{margin:0;font-weight:600;line-height:1.5}
.btn{display:flex;align-items:center;justify-content:center;gap:4px;min-height:48px;margin-top:12px;padding:0 18px;border-radius:14px;background:#3B74B5;color:#FFFFFF;font-weight:700;text-decoration:none}
.list{margin:0;padding:0;list-style:none}
.list li{border-top:1px solid #DCE6F0}
.list a{display:flex;align-items:center;gap:12px;min-height:56px;padding:8px 0;color:#24303D;text-decoration:none}
.list .ic{flex:none;display:flex;align-items:center;justify-content:center;width:44px;height:44px;border-radius:12px}
.list .tx{flex:1;min-width:0}
.list b{display:block;font-weight:600}
.list small{display:block;font-size:13px;color:#5B6673}
.list .go{flex:none;color:#3B74B5;font-weight:700}
.col p{font-size:17px;line-height:1.85;color:#34404D}
.cover{display:flex;align-items:center;justify-content:center;gap:18px;height:150px;margin:-20px -18px 18px;border-radius:18px 18px 0 0}
.intro{margin:4px 0 8px;font-size:14px;color:#5B6673}
footer{max-width:720px;margin:0 auto;padding:8px 16px 40px;font-size:13px;color:#5B6673}
footer nav{display:flex;flex-wrap:wrap;gap:0 16px}
footer a{color:#5B6673}
.cats{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0 0}
.cats a{justify-content:center;padding:0 14px;border:1px solid #CFDFEE;border-radius:22px;background:#F4F8FC;font-size:14px;font-weight:600;text-decoration:none}
.src a{display:inline-flex;align-items:center;min-height:44px}
:focus-visible{outline:2px solid #3B74B5;outline-offset:2px}"""


def page(path, title, desc, body, crumbs, og_type='article'):
    """path: 'item/baby-crib/' 처럼 루트 기준 디렉터리 (''=루트). crumbs: [(이름, 루트 기준 경로)]"""
    depth = path.count('/')
    R = '../' * depth
    url = BASE + path
    ld = {'@context': 'https://schema.org', '@type': 'BreadcrumbList',
          'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': BASE + p} for i, (n, p) in enumerate(crumbs)]}
    crumb_html = '<nav class="crumb" aria-label="현재 위치"><ol>' + ''.join(
        f'<li aria-current="page">{e(n)}</li>' if i == len(crumbs) - 1 else f'<li><a href="{R}{p}">{e(n)}</a></li>'
        for i, (n, p) in enumerate(crumbs)) + '</ol></nav>'
    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(url)}">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="{SITE}">
<meta property="og:locale" content="ko_KR">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(url)}">
<meta property="og:image" content="{e(BASE)}icons/og.png">
<meta name="theme-color" content="#EEF4FA">
<link rel="icon" href="{R}assets/baby_face.png">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False).replace('</', '<' + chr(92) + '/')}</script>
<style>
{CSS % {'R': R}}
</style>
</head>
<body>
<header class="bar"><a class="brand" href="{R}"><img class="px" src="{R}assets/baby_face.png" width="28" height="28" alt="">{SITE}</a><a class="open" href="{R}index.html">앱 열기</a></header>
<main>
{crumb_html}
{body}
</main>
<footer><nav aria-label="사이트"><a href="{R}item/">출산 준비물 전체</a><a href="{R}guide/">출산 준비 가이드</a><a href="{R}index.html">우리 집 앱</a></nav><p>일반 정보 · 진료·상담 대체 불가 · 제품 선택 전 설명서·표기 확인</p></footer>
</body>
</html>
"""


def icon(it, R, size, alt=''):
    return f'<img class="px" src="{R}assets/ic_{e(it["id"])}.png" width="{size}" height="{size}" alt="{e(alt)}">'


def app_block(R, h, label):
    return (f'<div class="app"><div class="apr"><img class="px" src="{R}assets/baby_wave.png" width="56" height="58" alt=""><p>체크하면 아기 방이 채워지는 출산 준비 미니홈</p></div>'
            f'<a class="btn" href="{R}index.html#{h}">{label} &gt;</a></div>')


def need(it): return '필수' if it.get('rec') else '선택'
def when(it): return f'{it["byWeek"]}주까지' if it.get('byWeek') else ''


def item_row(it, R):
    sub = ' · '.join(x for x in [need(it), when(it)] if x)
    return (f'<li><a href="{R}item/{e(it["slug"])}/"><span class="ic" style="background:{CAT_TINT.get(it["cat"], "#E3EDF7")}">{icon(it, R, 36)}</span>'
            f'<span class="tx"><b>{e(it["name"])}</b><small>{e(sub)}</small></span><span class="go" aria-hidden="true">›</span></a></li>')


def col_items(c): return [x for b in c['body'] for x in b.get('items', [])]


def guide_row(c, R):
    return (f'<li><a href="{R}guide/{e(c["id"])}/"><span class="tx"><b>{e(c["title"])}</b><small>{e(c["cat"])} · {c["from"]}–{c["to"]}주 · {c["read"]}분</small></span>'
            f'<span class="go" aria-hidden="true">›</span></a></li>')


def write(rel, s):
    p = os.path.join(OUT, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, 'w', encoding='utf-8').write(s)


# 지난 생성물 정리: item/ guide/ 안이 생성 파일(index.html)뿐일 때만 지움 (없어진 slug 페이지 남지 않게)
for d in ('item', 'guide'):
    p = os.path.join(OUT, d)
    if os.path.isdir(p):
        fs = [f for _, _, ff in os.walk(p) for f in ff]
        if all(f == 'index.html' for f in fs): shutil.rmtree(p)
        else: print(f'build_seo: {p} 에 생성물 외 파일이 있어 정리 생략', file=sys.stderr)

pages = []   # (루트 기준 경로, title, desc)

# ---------------- 품목 ----------------
for it in ITEMS:
    g, R, path = it.get('info') or {}, '../../', f'item/{it["slug"]}/'
    cat = CAT_NAME.get(it['cat'], '')
    title = f'{it["name"]} 고르는 법·준비 시기 | 출산 준비물 · {SITE}' if g else f'{it["name"]} | 출산 준비물 · {SITE}'
    what = g.get('what') if g.get('what') and g.get('what') != it['name'] else (g.get('why') or it.get('why', ''))
    d1 = f'{it["name"]}: {what}.'
    d2 = f'{it["byWeek"]}주까지 준비 · {need(it)}.' if it.get('byWeek') else f'{need(it)}.'
    d3 = f'체크포인트: {", ".join(split(g.get("how")))}' if g.get('how') else ''
    desc = clip(' '.join(x for x in [d1, d2, d3] if x))
    facts = [('필요 여부', need(it), ''),
             ('준비 시기', when(it), ', '.join(split(g.get('when')))) if it.get('byWeek') else None,
             ('둘 곳', PLACE_LOC.get(it.get('place'), ''), '') if PLACE_LOC.get(it.get('place')) else None,
             ('첫 사용 전', AFTER[it['after']][0], '') if it.get('after') in AFTER else None]
    facts = [f for f in facts if f]
    cols = [c for c in COLUMNS if it['id'] in col_items(c)]
    same = sorted([x for x in ITEMS if x['cat'] == it['cat'] and x['id'] != it['id']], key=lambda x: (not x.get('rec'), x.get('byWeek') or 99))
    src = g.get('src')
    body = f"""<article class="card">
<div class="hero"><span class="pic" style="background:{CAT_TINT.get(it['cat'], '#E3EDF7')}">{icon(it, R, 72, it['name'] + ' 픽셀 아이콘')}</span>
<div><p class="eyebrow">{e(cat)}</p><h1>{e(it['name'])}</h1></div></div>
<p class="lead">{e(g.get('what') or it.get('why', ''))}</p>
<h2>한눈에 보기</h2>
<dl class="facts">{''.join(f'<div><dt>{k}</dt><dd>{e(v)}{f"<small>{e(s)}</small>" if s else ""}</dd></div>' for k, v, s in facts)}</dl>
{f'<h2>용도</h2><p>{e(g["why"])}</p>' if g.get('why') else ''}
{f'<h2>고를 때 체크포인트</h2><ul class="ck">{"".join(f"<li>{e(x)}</li>" for x in split(g["how"]))}</ul>' if g.get('how') else ''}
{f'<h2>주의사항</h2><ul class="warn">{"".join(f"<li>{e(x)}</li>" for x in split(g["warn"]))}</ul>' if g.get('warn') else ''}
{f'<p class="src">참고 · <a href="{e(src["url"])}" rel="noopener nofollow">{e(src["label"])}</a></p>' if src and src.get('url') else ''}
{app_block(R, f"item-{e(it['slug'])}", "내 준비물 체크하기")}
{f'<h2>관련 가이드</h2><ul class="list">{"".join(guide_row(c, R) for c in cols)}</ul>' if cols else ''}
{f'<h2>같은 분류 품목 · {e(cat)}</h2><ul class="list">{"".join(item_row(x, R) for x in same)}</ul>' if same else ''}
</article>"""
    write(path + 'index.html', page(path, title, desc, body, [(SITE, ''), ('출산 준비물', 'item/'), (cat, f'item/#cat-{it["cat"]}'), (it['name'], path)]))
    pages.append((path, title, desc))

# ---------------- 가이드 ----------------
for c in COLUMNS:
    R, path = '../../', f'guide/{c["id"]}/'
    title = f'{c["title"]} | 출산 준비 가이드 · {SITE}'
    first = next((b['p'] for b in c['body'] if b.get('p')), '')
    desc = clip(f'{c["dek"]}. {first}')
    ids = [i for i in (c.get('icons') or col_items(c)) if i in BY_ID][:3]
    parts = []
    for b in c['body']:
        if b.get('h'): parts.append(f'<h2>{e(b["h"])}</h2>')
        elif b.get('p'): parts.append(f'<p>{e(b["p"])}</p>')
        elif b.get('items'): parts.append('<ul class="list">' + ''.join(item_row(BY_ID[i], R) for i in b['items'] if i in BY_ID) + '</ul>')
    src = c.get('src')
    others = [x for x in COLUMNS if x['id'] != c['id']]
    body = f"""<article class="card col">
<div class="cover" style="background:{e(c.get('tint') or '#E3EDF7')}" aria-hidden="true">{''.join(icon(BY_ID[i], R, 72) for i in ids)}</div>
<p class="eyebrow">{e(c['cat'])} 가이드 · {c['from']}–{c['to']}주 · {c['read']}분</p>
<h1>{e(c['title'])}</h1>
<p class="lead">{e(c['dek'])}</p>
{''.join(parts)}
{f'<p class="src">참고 · <a href="{e(src["url"])}" rel="noopener nofollow">{e(src["label"])}</a></p>' if src and src.get('url') else ''}
{app_block(R, f"guide-{e(c['id'])}", "내 주수에 맞는 준비물 보기")}
<h2>다른 가이드</h2><ul class="list">{''.join(guide_row(x, R) for x in others)}</ul>
</article>"""
    write(path + 'index.html', page(path, title, desc, body, [(SITE, ''), ('출산 준비 가이드', 'guide/'), (c['title'], path)]))
    pages.append((path, title, desc))

# ---------------- 허브 ----------------
R = '../'
n = len(ITEMS)
cats = [(k, nm) for k, nm in DATA['cats'] if any(i['cat'] == k for i in ITEMS)]
title = f'출산 준비물 체크리스트 {n}가지 · 분류별 정리 | {SITE}'
desc = clip(f'출산 준비물 {n}가지를 {ro(", ".join(nm for _, nm in cats))} 나눠 정리. 품목마다 필수·선택, 준비 시기, 고를 때 체크포인트.')
secs = ''.join(f"""<section id="cat-{k}"><h2>{e(nm)} <small style="font:400 14px/1 sans-serif;color:#5B6673">{sum(i['cat'] == k for i in ITEMS)}</small></h2>
{f'<p class="intro">{e(CAT_INTRO[k])}</p>' if CAT_INTRO.get(k) else ''}<ul class="list">{''.join(item_row(i, R) for i in sorted([i for i in ITEMS if i['cat'] == k], key=lambda x: (not x.get('rec'), x.get('byWeek') or 99)))}</ul></section>""" for k, nm in cats)
body = f"""<div class="card">
<h1>출산 준비물 체크리스트</h1>
<p class="lead">{n}가지 · 필수 {sum(1 for i in ITEMS if i.get('rec'))} · 선택 {sum(1 for i in ITEMS if not i.get('rec'))}</p>
<nav aria-label="분류"><p class="cats">{''.join(f'<a href="#cat-{k}">{e(nm)}</a>' for k, nm in cats)}</p></nav>
{app_block(R, f"prep", "내 준비물 체크하기")}
{secs}
</div>"""
write('item/index.html', page('item/', title, desc, body, [(SITE, ''), ('출산 준비물', 'item/')], 'website'))
pages.append(('item/', title, desc))

title = f'출산 준비 가이드 {len(COLUMNS)}편 · 주수별 정리 | {SITE}'
desc = clip(f'출산 준비 가이드 {len(COLUMNS)}편 · {", ".join(c["cat"] for c in sorted(COLUMNS, key=lambda c: (c["from"], c["to"])))}. 준비 시기별 글과 관련 준비물 정리.')
body = f"""<div class="card">
<h1>출산 준비 가이드</h1>
<p class="lead">준비 시기 순 · 전체 {len(COLUMNS)}편</p>
<ul class="list">{''.join(guide_row(c, R) for c in sorted(COLUMNS, key=lambda c: (c['from'], c['to'])))}</ul>
{app_block(R, f"guides", "내 주수에 맞는 글 보기")}
</div>"""
write('guide/index.html', page('guide/', title, desc, body, [(SITE, ''), ('출산 준비 가이드', 'guide/')], 'website'))
pages.append(('guide/', title, desc))

# ---------------- sitemap · robots ----------------
urls = [''] + ['item/', 'guide/'] + [p for p, _, _ in pages if p not in ('item/', 'guide/')]
sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
sm += [f'<url><loc>{e(BASE + u)}</loc><lastmod>{A.date}</lastmod></url>' for u in urls]
sm.append('</urlset>')
open(os.path.join(OUT, 'sitemap.xml'), 'w', encoding='utf-8').write('\n'.join(sm) + '\n')
open(os.path.join(OUT, 'robots.txt'), 'w', encoding='utf-8').write(f'User-agent: *\nAllow: /\nSitemap: {BASE}sitemap.xml\n')

# ---------------- 자체 검사 ----------------
titles, descs = [t for _, t, _ in pages], [d for _, _, d in pages]
assert len(set(titles)) == len(titles), 'title 중복'
assert len(set(descs)) == len(descs), 'description 중복'
assert all(len(d) <= 120 for d in descs), 'description 120자 초과'
print(f'build_seo: 품목 {len(ITEMS)} · 가이드 {len(COLUMNS)} · 허브 2 · sitemap {len(urls)} URL → {OUT}')
