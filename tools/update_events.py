#!/usr/bin/env python3
"""
띵조 AUTO TEAM MAKER — 명조 이벤트 · 픽업(이벤트 획득) 일정 자동 수집

명조 공식 홈페이지 공지를 읽어 (영어 공지가 빠짐없이 올라와 기준으로 쓰고, 같은 일정이 한국어 공지(kr)에 있으면 이름을 한국어로 바꿈)
  · 픽업 공지: [배너 이름] … 5성 공명자/무기 … ✦기간✦ 시작 - 종료
  · 패치 노트 · 이벤트 예고: [이벤트 이름] … ✦기간: 시작 - 종료
  · 업데이트 점검 시간(버전 시작 시각)
을 뽑아 events.json으로 저장합니다. 사이트(Index.html)는 열릴 때 이 파일을 읽어 "이벤트 일정" 탭에 보여 줍니다.

  python tools/update_events.py <게임데이터 폴더> <출력 events.json> [--from-dir 기사폴더] [--lang ko,en]

· 공식 공지의 "서버 시간"은 아시아 서버(UTC+8) 기준으로 저장합니다(한국 시간 = +1시간).
· 픽업 캐릭터 · 무기 이름은 게임 데이터(한국어 · 영어 텍스트)와 맞춰 공명자 번호 · 무기 번호로 바꿉니다.
"""
import argparse, datetime as dt, glob, html, json, os, re, sys, time, urllib.request

BASE = 'https://hw-media-cdn-mingchao.kurogame.com/akiwebsite/website2.0/json/G152/{lang}'
NEWS = 'https://wutheringwaves.kurogames.com/{lang}/main/news/detail/{id}'
KEEP_DAYS = 150          # 이 기간 안에 올라온 공지만 읽음
PAST_DAYS = 40           # 끝난 일정은 이만큼만 남김
UA = {'User-Agent': 'Mozilla/5.0 (ddingjo-atm events bot; +https://github.com/Real-Sesame/-)', 'Accept': 'application/json'}

ap = argparse.ArgumentParser()
ap.add_argument('data'); ap.add_argument('out')
ap.add_argument('--from-dir', default='', help='테스트용: 내려받아 둔 기사 JSON 폴더')
ap.add_argument('--from-dir-ko', default='', help='테스트용: 한국어 기사 JSON 폴더')
ap.add_argument('--lang', default='ko,en')
ap.add_argument('--now', default='', help='테스트용 기준 시각 (YYYY-MM-DD)')
args = ap.parse_args()
NOW = dt.datetime.fromisoformat(args.now).replace(tzinfo=dt.timezone.utc) if args.now else dt.datetime.now(dt.timezone.utc)


# ---------------------------------------------------------------- 게임 데이터: 이름 → 번호
def load(p):
    return json.load(open(os.path.join(args.data, p), encoding='utf-8'))


def textmap(lang):
    try:
        return {x['Id']: x['Content'] for x in load(f'Textmaps/{lang}/multi_text/MultiText.json')}
    except Exception:
        return {}


TM = {'ko': textmap('ko'), 'en': textmap('en')}
norm = lambda s: re.sub(r'[\s·・\-\'’:：「」『』“”"()（）]', '', (s or '')).lower()
ENT = {}      # 정규화 이름 → (kind, id, quality)
KO_NAME = {}  # (kind, id) → 한국어 이름
for r in load('BinData/role/roleinfo.json'):
    if r.get('RoleType') != 1 or r.get('IsTrial'):
        continue
    for lang in ('ko', 'en'):
        n = TM[lang].get(r['Name'], '')
        if len(norm(n)) >= 2 and not norm(n).startswith(('방랑자', 'rover')):
            ENT.setdefault(norm(n), ('char', r['Id'], r['QualityId']))
    KO_NAME[('char', r['Id'])] = TM['ko'].get(r['Name'], '')
for w in load('BinData/weapon/weaponconf.json'):
    if w.get('QualityId', 0) < 4:
        continue
    for lang in ('ko', 'en'):
        n = TM[lang].get(w.get('WeaponName'), '')
        if len(norm(n)) >= 3:
            ENT.setdefault(norm(n), ('weapon', w['ItemId'], w['QualityId']))
    KO_NAME[('weapon', w['ItemId'])] = TM['ko'].get(w.get('WeaponName'), '')
ENT_KEYS = sorted(ENT, key=len, reverse=True)
print(f'이름 사전: {len(ENT)}개 (한국어 텍스트 {len(TM["ko"]):,} · 영어 텍스트 {len(TM["en"]):,})')


def find_entities(text):
    """문장 안에 나오는 공명자 · 무기 이름을 긴 이름부터 찾아 (kind, id, q) 목록으로"""
    t = norm(text); out = []
    for k in ENT_KEYS:
        i = t.find(k)
        if i < 0:
            continue
        out.append((i, ENT[k])); t = t[:i] + '\0' * len(k) + t[i + len(k):]
    return [e for _, e in sorted(out)]


# ---------------------------------------------------------------- 공지 가져오기
def get_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode('utf-8'))


def fetch_articles(lang):
    base = BASE.format(lang=lang); t = int(time.time() * 1000)
    menu = get_json(f'{base}/ArticleMenu.json?t={t}')
    cut = NOW - dt.timedelta(days=KEEP_DAYS)
    ids = []
    for m in menu:
        st = m.get('startTime') or m.get('createTime') or ''
        try:
            when = dt.datetime.strptime(st[:19], '%Y-%m-%d %H:%M:%S').replace(tzinfo=dt.timezone.utc)
        except Exception:
            when = NOW
        if when >= cut and m.get('articleId'):
            ids.append(str(m['articleId']))
    arts = []
    for i in ids:
        try:
            arts.append(get_json(f'{base}/article/{i}.json?t={t}'))
        except Exception as e:
            print('  기사 실패', i, e, file=sys.stderr)
        time.sleep(0.15)
    return arts


def local_articles(d):
    return [json.load(open(f, encoding='utf-8')) for f in glob.glob(os.path.join(d, '*.json')) if re.match(r'^\d+\.json$', os.path.basename(f))]


# ---------------------------------------------------------------- 공지 해석
DATE = r'(?:\d{4}[-./]\d{1,2}[-./]\d{1,2}|\d{4}년\s*\d{1,2}월\s*\d{1,2}일)\s*\d{1,2}:\d{2}'
VERSION_START = r'(?:Version\s*|버전\s*|Ver\.?\s*)?(?P<v>\d+\.\d+)\s*(?:버전\s*)?(?:[Uu]pdate|업데이트)(?:\s*(?:후|이후|after))?'
RANGE = re.compile(rf'(?:(?P<a>{DATE})|{VERSION_START})\s*(?:\(\s*(?:server time|서버 시간|한국 시간|UTC[+-]\d+)\s*\))?\s*[-~–—〜]\s*(?P<b>{DATE})(?P<tail>[^\n]{{0,30}})')
DUR = re.compile(r'(Duration|Event Period|Time|기간|일정|시간)', re.I)
MAINT = re.compile(r'(Maintenance Time|점검 시간|업데이트 시간|업데이트 점검)', re.I)
HEAD = re.compile(r'^\s*[\[【]([^\]】]{1,60})[\]】]\s*(.{0,70})$')
CONVENE = re.compile(r'(Convene|획득|소환|튜닝|기원|확률\s*UP)', re.I)


def lines_of(a):
    t = a.get('articleContent') or ''
    t = re.sub(r'<(br|/div|/p|/li|/h\d|/td|/tr|/span)[^>]*>', '\n', t, flags=re.I)
    t = html.unescape(re.sub(r'<[^>]+>', '', t)).replace('\xa0', ' ')
    return [l.strip() for l in t.split('\n') if l.strip()]


TZDEF = [8]  # 공지에 시간대가 없을 때: 영어 공지 = 서버 시간(아시아 UTC+8), 한국어 공지 = 한국 시간(UTC+9)


def tz_of(s):
    m = re.search(r'UTC\s*([+-])\s*(\d{1,2})', s)
    if m:
        return (1 if m.group(1) == '+' else -1) * int(m.group(2))
    if '한국 시간' in s or 'KST' in s:
        return 9
    return TZDEF[0]


def iso(s, tz):
    s = re.sub(r'(\d{4})년\s*(\d{1,2})월\s*(\d{1,2})일\s*', r'\1-\2-\3 ', s.strip())
    s = re.sub(r'[./]', '-', s)
    d = dt.datetime.strptime(re.sub(r'\s+', ' ', s), '%Y-%m-%d %H:%M')
    return d.replace(tzinfo=dt.timezone(dt.timedelta(hours=tz))).isoformat()


def parse_range(s):
    m = RANGE.search(s)
    if not m:
        return None
    tz = tz_of(s)
    return {'s': iso(m.group('a'), tz) if m.group('a') else None, 'sv': None if m.group('a') else m.group('v'), 'e': iso(m.group('b'), tz)}


TRIED = {}
VTITLE = {}  # 버전 → 부제 (예: 3.7 → 거울에 잠긴 허상, 마음이 비추는 인간 세상)  # 언어별로 읽은 결과(진단용)
VER_IN_TITLE = re.compile(r'(?:Version|버전|Ver\.?|V)\s*(\d+\.\d+)|(\d+\.\d+)\s*버전', re.I)


def handle(a, items, versions):
    title = (a.get('articleTitle') or '').strip(); aid = str(a.get('articleId'))
    L = lines_of(a)
    vm = VER_IN_TITLE.search(title); tver = (vm.group(1) or vm.group(2)) if vm else None
    mt = re.search(r'「([^」]{4,60})」\s*(\d+\.\d+)\s*버전', title)
    if mt:
        VTITLE[mt.group(2)] = mt.group(1).strip()
    else:
        mt = re.search(r'Version\s*(\d+\.\d+)\s*[:"“]\s*([^"”|]{4,80})', title)
        if mt:
            VTITLE.setdefault('en:' + mt.group(1), mt.group(2).strip(' "”'))
    for i, line in enumerate(L):
        # 버전 업데이트 점검 → 버전 시작 시각
        if MAINT.search(line) and tver and re.search(r'(Update|업데이트|Patch|패치)', title, re.I):
            r = parse_range(line + ' ' + (L[i + 1] if i + 1 < len(L) else ''))
            if r and r['s']:
                versions.setdefault(tver, r['e'])
                items.append({'k': 'maint', 'n': f'{tver} 버전 업데이트 점검', 't': '점검', 's': r['s'], 'e': r['e'], 'a': aid})
            continue
        if not DUR.search(line):
            continue
        seg = line if re.search(r'\d{4}(?:[-./]\d|년)', line) else (line + ' ' + (L[i + 1] if i + 1 < len(L) else ''))
        if re.search(r'(Permanent|상시|영구)', seg, re.I):
            continue
        r = parse_range(seg)
        if not r:
            continue
        # 위쪽에서 [이름] 제목 줄 찾기
        hi = None
        for j in range(i - 1, max(-1, i - 12), -1):
            if HEAD.match(L[j]) and not L[j].startswith('✦'):
                hi = j; break
        if hi is not None:
            m = HEAD.match(L[hi]); name, kind_txt = m.group(1).strip(), m.group(2).strip(); block = ' '.join(L[hi:i])
            m2 = HEAD.match(kind_txt)  # [분류] [이벤트 이름] 종류  → 안쪽 이름 사용
            if m2:
                name, kind_txt = m2.group(1).strip(), m2.group(2).strip()
        else:
            m = re.search(r'[\[【]([^\]】]{1,60})[\]】]\s*([^,!|]{0,40})', title)
            if not m:
                continue
            name, kind_txt = m.group(1).strip(), m.group(2).strip(); block = title + ' ' + ' '.join(L[max(0, i - 6):i])
        ents = find_entities(block)
        head = name + ' ' + kind_txt
        is_conv = bool(CONVENE.search(head)) and bool(ents)
        if is_conv:
            five = [e for e in ents if e[2] == 5]; four = [e for e in ents if e[2] == 4]
            kind = 'weapon' if (re.search(r'(Weapon|무기)', head, re.I) or (five and five[0][0] == 'weapon')) else 'char'
            five = [e for e in five if e[0] == kind] or five
            four = [e for e in four if e[0] == kind]
            if not five:
                continue
            items.append({'k': kind, 'n': name, 't': kind_txt, **r, 'f5': [e[1] for e in five][:4], 'f4': [e[1] for e in four][:4], 'a': aid})
        else:
            if re.search(r'(Maintenance|점검)', head, re.I):
                continue
            items.append({'k': 'event', 'n': name, 't': re.sub(r',?\s*(Coming Soon|is now underway|곧 오픈|오픈 예정).*$', '', kind_txt, flags=re.I).strip(' ,!'), **r, 'a': aid})


def parse(arts, tz):
    items, versions = [], {}; TZDEF[0] = tz
    for a in sorted(arts, key=lambda a: int(a.get('articleId') or 0)):
        handle(a, items, versions)
    for x in items:  # 버전 업데이트로 시작하는 일정에 시작 시각 채우기
        if not x.get('s') and x.get('sv') and x['sv'] in versions:
            x['s'] = versions[x['sv']]
    return items, versions


def tidy(items, lang):
    out, seen = [], {}
    cut = NOW - dt.timedelta(days=PAST_DAYS)
    for x in items:
        e = dt.datetime.fromisoformat(x['e'])
        if e < cut or (x.get('s') and dt.datetime.fromisoformat(x['s']) >= e):
            continue
        key = (x['k'], norm(x['n']), x['e'][:10])
        if key in seen:
            out[seen[key]] = {**out[seen[key]], **{k: v for k, v in x.items() if v}}
            continue
        seen[key] = len(out); out.append(x)
    for x in out:
        if not x.get('sv'):
            x.pop('sv', None)
        x.setdefault('url', NEWS.format(lang=lang, id=x['a']))
    return out


T = lambda x: dt.datetime.fromisoformat(x).timestamp() if x else None
near = lambda a, b: a is not None and b is not None and abs(a - b) <= 120  # 같은 시각(초 단위, 2분 오차)


KIND_KW = [(r'login', r'출석'), (r'explor', r'탐색|탐사|탐험'), (r'combat|battle', r'전투'), (r'leisure|mini', r'미니|캐주얼'), (r'web', r'웹'),
           (r'co-?op|multi', r'멀티|협력'), (r'photo', r'촬영|사진'), (r'fishing', r'낚시'), (r'resonator|character', r'캐릭터|공명자'), (r'weapon', r'무기')]


def kind_score(a, b):
    a, b = (a or '').lower(), b or ''
    return sum(1 for e, k in KIND_KW if re.search(e, a) and re.search(k, b)) - sum(1 for e, k in KIND_KW if bool(re.search(e, a)) != bool(re.search(k, b)))


def korean_overlay(base, ko):
    """영어 공지로 만든 일정에, 같은 일정(종류 · 시작/종료 시각 · 픽업 대상이 같음)이 한국어 공지에 있으면 이름을 한국어로.
       한국어 일정 하나는 한 번만 쓰고, 시각이 같은 후보가 여럿이면 이벤트 종류(출석 · 탐색 · 전투 …)가 맞는 쪽을 고름"""
    pairs = []
    for xi, x in enumerate(base):
        if x['k'] == 'maint':
            continue
        for yi, y in enumerate(ko):
            if y['k'] != x['k'] or not near(T(x['e']), T(y['e'])):
                continue
            if x['k'] in ('char', 'weapon'):
                if not set(x.get('f5', [])) & set(y.get('f5', [])):
                    continue
                sc = 10
            else:
                same_start = near(T(x.get('s')), T(y.get('s'))) or (x.get('sv') and x.get('sv') == y.get('sv'))
                if not same_start:
                    continue
                sc = 5 + kind_score(x.get('t'), y.get('t'))
            pairs.append((sc, xi, yi))
    used_x, used_y, hit = set(), set(), 0
    for sc, xi, yi in sorted(pairs, reverse=True):
        if xi in used_x or yi in used_y or sc < 4:
            continue
        x, y = base[xi], ko[yi]
        x['n'], x['t'] = y['n'], y.get('t') or x.get('t'); x['ko'] = 1
        if y.get('url'):
            x['url'] = y['url']
        used_x.add(xi); used_y.add(yi); hit += 1
    # 이름이 맞는 한국어 일정은 없어도, 같은 기간의 한국어 픽업 공지가 있으면 공지 주소만이라도 한국어로
    for x in base:
        if '/en/' not in (x.get('url') or '') or x['k'] == 'maint':
            continue
        grp = ('char', 'weapon') if x['k'] in ('char', 'weapon') else (x['k'],)
        y = next((y for y in ko if y['k'] in grp and y.get('url') and near(T(x['e']), T(y['e']))
                  and (near(T(x.get('s')), T(y.get('s'))) or (x.get('sv') and x.get('sv') == y.get('sv')))), None)
        if y:
            x['url'] = y['url']
    return hit


def korean_banner_names(items):
    """한국어 공지에 없어 영어 이름으로 남은 픽업은 게임 데이터의 한국어 이름으로 '○○ 캐릭터 이벤트 튜닝'"""
    n = 0
    for x in items:
        if x['k'] in ('char', 'weapon') and not x.get('ko') and not x.get('gd') and x.get('f5') and not re.search(r'[가-힣]', x.get('n') or ''):
            nm = KO_NAME.get((x['k'], x['f5'][0]))
            if nm:
                x['en'] = x['n']; x['n'] = f'{nm} {"캐릭터" if x["k"] == "char" else "무기"} 이벤트 튜닝'; n += 1
    return n


used = None
if args.from_dir:
    arts = local_articles(args.from_dir)
    items, versions = parse(arts, 8); used = 'local'; out = tidy(items, 'en')
    if args.from_dir_ko:
        ko_items = tidy(parse(local_articles(args.from_dir_ko), 9)[0], 'kr')
        print('한국어 일정', len(ko_items), '· 이름 바꿈', korean_overlay(out, ko_items))
else:
    got = {}
    for lang in [l.strip() for l in args.lang.split(',') if l.strip()]:
        cands = ['kr', 'ko'] if lang in ('ko', 'kr') else [lang]  # 한국어 공지 폴더는 kr
        for code in cands:
            try:
                arts = fetch_articles(code)
            except Exception as e:
                TRIED[code] = {'error': str(e)[:120]}; continue
            items, versions = parse(arts, 9 if code in ('kr', 'ko') else 8)
            TRIED[code] = {'articles': len(arts), 'banners': sum(x['k'] in ('char', 'weapon') for x in items), 'events': sum(x['k'] == 'event' for x in items)}
            print(f'공지 {len(arts)}개 ({code}) · 픽업 {TRIED[code]["banners"]} · 이벤트 {TRIED[code]["events"]}')
            got['ko' if code in ('kr', 'ko') else code] = (items, versions, code); break
    # 영어 공지가 가장 빠짐없이 올라오므로 기준으로 쓰고, 한국어 공지에 같은 일정이 있으면 이름을 한국어로 바꿈
    base_lang = 'en' if 'en' in got and TRIED[got['en'][2]]['banners'] else ('ko' if 'ko' in got and TRIED[got['ko'][2]]['banners'] else None)
    if not base_lang:
        print('공지를 읽지 못해 기존 events.json을 그대로 둡니다.'); sys.exit(0)
    items, versions, code = got[base_lang]
    out = tidy(items, 'en' if base_lang == 'en' else 'kr')
    used = base_lang
    if base_lang == 'en' and 'ko' in got:
        ko_items = tidy(got['ko'][0], 'kr')
        n = korean_overlay(out, ko_items); used = 'en+ko'
        print(f'한국어 이름으로 바꾼 일정: {n}개')
print(f'게임 데이터 이름으로 바꾼 픽업: {korean_banner_names(out)}개')
out.sort(key=lambda x: (x.get('s') or x['e'], x['k']))
# 신규 / 복각: 게임 데이터의 튜닝 화면 목록에서 그 캐릭터 · 무기가 대표인 배너가 몇 번째인지 셈
try:
    _views = sorted(load('BinData/gacha/gachaviewinfo.json'), key=lambda v: v['Id'])
    _cnt = {}
    for v in _views:
        if v.get('Type') in (2, 3) and v.get('ShowIdList'):
            k = (v['Type'], v['ShowIdList'][0]); _cnt[k] = _cnt.get(k, 0) + 1
    for x in out:
        if x['k'] in ('char', 'weapon') and x.get('f5'):
            n = _cnt.get((2 if x['k'] == 'char' else 3, x['f5'][0]), 0)
            if n:
                x['rr'] = 1 if n >= 2 else 0
except Exception as e:
    print('신규/복각 판별 생략:', e, file=sys.stderr)

# 공지에 빠진 배너 보충: 게임 데이터의 튜닝 화면 목록에서, 공지된 배너와 번호가 이어진(같은 시기에 열린) 배너를 같은 기간으로 넣음
try:
    vby = {2: {}, 3: {}}
    for v in _views:
        if v.get('Type') in (2, 3) and v.get('ShowIdList'):
            vby[v['Type']][v['Id']] = v
    latest = {}
    for t, vs in vby.items():
        for vid, v in vs.items():
            latest[(t, v['ShowIdList'][0])] = max(vid, latest.get((t, v['ShowIdList'][0]), 0))
    now_ts = NOW.timestamp(); added = 0
    for t, k in ((2, 'char'), (3, 'weapon')):
        mine = [x for x in out if x['k'] == k and x.get('f5') and latest.get((t, x['f5'][0]))]
        ended = [latest[(t, x['f5'][0])] for x in mine if T(x['e']) < now_ts]
        cur = [x for x in mine if (T(x.get('s')) or 0) <= now_ts < T(x['e'])]
        if not cur:
            continue
        lo = max(ended) if ended else 0; hi = max(latest[(t, x['f5'][0])] for x in cur)
        # 번호가 끊긴 배너는 지난 시기 것(예: 3.8 후반 히유키 95 ↔ 4.0 안나 97)이라 넣지 않음
        cids = [latest[(t, x['f5'][0])] for x in cur]; first = min(cids)
        while first - 1 in vby[t] and first - 1 > lo:
            first -= 1
        lo = max(lo, first - 1)
        ref = max(cur, key=lambda x: latest[(t, x['f5'][0])])
        have = {x['f5'][0] for x in cur}
        for vid in sorted(vby[t]):
            if not (lo < vid <= hi):
                continue
            rid = vby[t][vid]['ShowIdList'][0]
            if rid in have or latest.get((t, rid)) != vid:
                continue
            nm = KO_NAME.get((k, rid)) or str(rid)
            out.append({'k': k, 'n': f'{nm} {"캐릭터" if t == 2 else "무기"} 이벤트 튜닝', 't': '캐릭터 이벤트 튜닝' if t == 2 else '무기 이벤트 튜닝',
                        's': ref.get('s'), 'e': ref['e'], 'f5': [rid], 'f4': list(ref.get('f4') or vby[t][vid].get('UpList') or [])[:4], 'a': ref['a'], 'url': ref.get('url'), 'gd': 1,
                        'rr': 1 if _cnt.get((t, rid), 0) >= 2 else 0})
            have.add(rid); added += 1
    if added:
        print(f'공지에 없어 게임 데이터로 보충한 배너: {added}개')
        out.sort(key=lambda x: (x.get('s') or x['e'], x['k']))
except Exception as e:
    print('배너 보충 생략:', e, file=sys.stderr)

# 직접 적은 일정(tools/events-manual.json): 공지에서 못 읽는 콜라보 튜닝 · 미리 발표된 다음 배너. 같은 배너가 공지에서 들어오면 공지를 씀
def add_manual(out):
    try:
        man = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'events-manual.json'), encoding='utf-8'))['items']
    except Exception as e:
        print('직접 적은 일정 생략:', e, file=sys.stderr); return
    for m in man:
        if T(m['e']) < NOW.timestamp() - PAST_DAYS * 86400:
            continue
        if any(x['k'] == m['k'] and x.get('f5') == m['f5'] and (T(x.get('s')) or 0) < T(m['e']) and T(m['s']) < T(x['e']) for x in out):
            continue
        out.append({**m, 'manual': 1})
    out.sort(key=lambda x: (x.get('s') or x['e'], x['k']))


add_manual(out)

# 버전 정보: 부제 · 시작(업데이트 점검 끝) · 끝(다음 버전 시작, 모르면 그 버전 픽업이 끝나는 시각)
vinfo = {}
for v, st in sorted(versions.items(), key=lambda kv: tuple(map(int, kv[0].split('.')))):
    nxt = [versions[w] for w in versions if tuple(map(int, w.split('.'))) > tuple(map(int, v.split('.')))]
    end = min(nxt) if nxt else max([x['e'] for x in out if x['k'] in ('char', 'weapon', 'event') and (x.get('s') or '') >= st] or [None])
    vinfo[v] = {'title': VTITLE.get(v) or VTITLE.get('en:' + v) or '', 'ko': bool(VTITLE.get(v)), 's': st, 'e': end}
names = {f'{k}:{i}': n for (k, i), n in KO_NAME.items() if n and any(i in (x.get('f5', []) + x.get('f4', [])) for x in out)}

doc = {'schema': 1, 'src': 'wutheringwaves.kurogames.com', 'lang': used, 'tz': 'UTC+8 (아시아 서버 기준)', 'versions': versions, 'vinfo': vinfo,
       'names': names, 'items': out,
       'stats': {'banners': sum(x['k'] in ('char', 'weapon') for x in out), 'events': sum(x['k'] == 'event' for x in out), 'read': TRIED}}
old = None
if os.path.exists(args.out):
    try:
        old = json.load(open(args.out, encoding='utf-8'))
    except Exception:
        old = None
strip = lambda d: {k: v for k, v in (d or {}).items() if k not in ('updated', 'stats')}
if old and strip(old) == strip(doc):
    print('변경 없음 — 파일을 그대로 둡니다.'); sys.exit(0)
doc['updated'] = NOW.strftime('%Y-%m-%dT%H:%M:%SZ')
with open(args.out, 'w', encoding='utf-8') as f:
    json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
print(f'저장: {args.out} · 픽업 {doc["stats"]["banners"]} · 이벤트 {doc["stats"]["events"]} · 버전 {sorted(versions)} · {os.path.getsize(args.out):,} bytes')
