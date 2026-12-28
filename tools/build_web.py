"""웹 버전 만들기: 앱(proto6/index.html)에 Supabase 연결을 붙여 web/ 폴더로 내보냄"""
import os, re, shutil, sys
from PIL import Image
APP = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/proto6'
OUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # 저장소 루트
h = open(os.path.join(APP, 'index.html'), encoding='utf-8').read()
head_add = '''<meta name="description" content="출산 준비물 체크리스트, 주수별 가이드, 아기 방 꾸미기, 태교 일기와 가족 다이어리를 한곳에서.">
<meta property="og:title" content="우리 집 출산 준비">
<meta property="og:description" content="출산 준비물 체크리스트와 주수별 가이드, 아기 방 꾸미기">
<meta property="og:type" content="website">
<meta property="og:image" content="icons/og.png">
<meta name="theme-color" content="#F6F3EE">
<link rel="manifest" href="manifest.webmanifest">
<link rel="icon" href="icons/icon-192.png">
<link rel="apple-touch-icon" href="icons/icon-180.png">
'''
h = re.sub(r'<meta name="claude:search"[^>]*>\n?', '', h)
h = h.replace('<title>우리 집 출산 준비</title>', '<title>우리 집 출산 준비</title>\n' + head_add, 1)
i = h.index('<script>')
h = h[:i] + '<script src="vendor/supabase-2.120.0.js"></script>\n<script src="config.js"></script>\n<script src="uj.js"></script>\n' + h[i:]
os.makedirs(OUT, exist_ok=True)
open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8').write(h)
dst = os.path.join(OUT, 'assets')
if os.path.exists(dst): shutil.rmtree(dst)
shutil.copytree(os.path.join(APP, 'assets'), dst)
# 아이콘
os.makedirs(os.path.join(OUT, 'icons'), exist_ok=True)
baby = Image.open(os.path.join(APP, 'assets', 'baby_sit.png')).convert('RGBA')
def icon(n, pad=.16, bg=(239, 231, 220, 255)):
    c = Image.new('RGBA', (n, n), bg); s = int(n * (1 - 2 * pad)); k = s / max(baby.size)
    b = baby.resize((int(baby.width * k), int(baby.height * k)), Image.NEAREST)
    c.alpha_composite(b, ((n - b.width) // 2, (n - b.height) // 2)); return c
for n in (180, 192, 512): icon(n).convert('RGB').save(os.path.join(OUT, 'icons', f'icon-{n}.png'))
icon(512, pad=.26).convert('RGB').save(os.path.join(OUT, 'icons', 'icon-maskable-512.png'))
og = Image.new('RGB', (1200, 630), (239, 231, 220)); b = baby.resize((baby.width * 3, baby.height * 3), Image.NEAREST)
og.paste(b, ((1200 - b.width) // 2, (630 - b.height) // 2), b); og.save(os.path.join(OUT, 'icons', 'og.png'))
print('web/index.html', len(h))

# 검색 유입용 정적 페이지 (품목·가이드·sitemap·robots)
import subprocess
subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_seo.py"), APP, OUT], check=True)
