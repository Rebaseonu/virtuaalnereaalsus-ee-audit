#!/usr/bin/env python3
"""
Samm 1: URL-ide puhastus (.html eemaldamine) - kahefaasiline, kontrollitav.

FAAS 1 - KUIVKÄIVITUS (vaikimisi, saidi kausta EI muudeta):
    python3 samm1_rakenda.py <saidi_juurkaust>
  Kirjutab saidi kausta VÄLJAPOOLE (<juurkaust>/../) UUE ajatempliga failid (ei kirjuta kunagi vanu üle):
    samm1-manifest-AAAAKKPP-HHMMSS.json  - iga kavandatud muudatus (fail, liik, rida, enne, pärast),
                                           failide SHA-256, jäetud muutmata JSON-LD kohad
    samm1-muudatused-AAAAKKPP-HHMMSS.csv - sama inimloetavalt
  Prindib järjepidevuskontrolli ENNE -> PÄRAST (sitemap vs canonical, og:url vs canonical,
  sihtfailide olemasolu, JSON-LD .html jäägid). Kui muudatus tooks sisse UUE lahknevuse, ei kirjuta manifesti.

FAAS 2 - RAKENDAMINE (ainult ülevaadatud manifestiga):
    python3 samm1_rakenda.py <saidi_juurkaust> --apply <samm1-manifest-....json>
  Peatub ILMA midagi kirjutamata, kui:
    - mõni fail on pärast kuivkäivitust muutunud (SHA-256),
    - kavandatud muudatused (või muutmata jäetud JSON-LD kohad) ei ole täpselt samad mis manifestis,
    - muudatus tooks sisse uue lahknevuse,
    - varukoopia kaust <juurkaust>/../samm1-varukoopia on juba olemas.
  Muidu: 1) varundab KÕIK muudetavad failid ja kontrollib varukoopiad,
         2) kirjutab failid ükshaaval (ajutine fail + os.replace) ja kontrollib iga faili,
         3) kontrollib, et uus kuivkäivitus annab 0 muudatust ja järjepidevus on nagu planeeritud,
         4) vea, Ctrl+C, SIGTERM või terminali sulgemise korral taastab kõik failid varukoopiast.
  Kui protsess tapetakse jõuga (kill -9, vool kadus) ja taastamine ei jõudnud käivituda:
    python3 samm1_rakenda.py <saidi_juurkaust> --restore <samm1-manifest-....json>
  taastab kõik failid varukoopiast, kontrollib SHA-256 ja kustutab jäänud *.samm1.tmp failid.
  ENNE taastamist kontrollitakse manifest: teed peavad olema suhtelised (a/b.html või sitemap.xml), ilma '..'-ta ja
  jääma saidi kausta sisse; iga varukoopiafail peab olemas olema ja SHA-256 klappima manifestiga - muidu ei taastata midagi.
  Taastamine on aatomaarne (ajutine fail + os.replace).
  Varukoopia tehakse esmalt kausta samm1-varukoopia.tmp ja nimetatakse lõpliku nime alla alles pärast
  kontrolli, nii et jõuga tapmine varundamise ajal ei jäta lõpliku nimega poolikut varukoopiat.
  Taastamise ajal eiratakse SIGINT, SIGTERM ja SIGHUP; algsed käsitlejad pannakse lõpus tagasi.

Muudab AINULT täpselt hosti https://virtuaalnereaalsus.ee aadresse (www., http://, alamdomeen, sarnase nimega
võõras host, '@'-trikid ja välised canonical/og:url/sitemap-aadressid jäävad muutmata ja kuvatakse hoiatusena).
Kuus liiki: sitemap <loc>; canonical; og:url; JSON-LD URL-id AINULT võtmetes
"url" / "@id" / "item" / "mainEntityOfPage" (väärtus peab olema puhas URL; muud kohad (nt tekstiväljad,
sameAs) jäetakse muutmata ja kuvatakse hoiatusena); redirect-stubi meta-refresh; redirect-stubi <a href>.
TÖÖ ULATUS - mis EI kuulu sammu 1 alla (teadlikult, eraldi sammudena, et iga rühm oleks eraldi kontrollitav ja tagasivõetav):
  - Samm 1b: JSON-LD kirjed, mis viitavad redirect-stubide aadressidele (6 lehe 8 kirjet) - parandatakse eraldi.
  - Samm 2: päise, menüü ja jaluse siselingid (<a href="/ostujuhid/index.html"> jne).
  - Samm 3: artiklites olevad tavalised siselingid (<a href="/ostujuhid/xreal-aura-ulevaade.html">).
  - Samm 4: assets/data/devices.json.
  - Samm 5: Pagefindi otsinguindeks (ehitatakse failinimedest uuesti).
  Pärast sammu 1 on sitemap, canonical, og:url ja need JSON-LD URL-id, mida samm 1 muudab, kooskõlas serveri
  lõppaadressiga (.html -> 301 -> puhas aadress). ERAND: sammu 1b kirjed (6 lehe 8 JSON-LD URL-i, mis osutavad
  redirect-stubidele) jäävad sammus 1 sisuliselt valeks, kuni 1b on tehtud - samm 1 muudab neil vaid .html-vormi.
  Siselingid osutavad kuni sammudeni 2-3 veel .html-ile ja serveri 301 viib külastaja ikka õigele lehele.
"""
import re, os, sys, json, csv, shutil, hashlib, datetime, signal
B = 'https://virtuaalnereaalsus.ee'
SKIP = {'.git', 'pagefind', 'node_modules'}
OWN_HOST = re.compile(r'^https://virtuaalnereaalsus\.ee(?=[/?#]|$)')       # täpne host: ei www., ei http://, ei alamdomeeni, ei '.ee.evil.com', ei '@'
OWN_P = r'https://virtuaalnereaalsus\.ee(?=[/?#])[^"\s<>]*?\.html(?:[#?][^"\s<>]*)?'
OWN = re.compile(OWN_P)
LDKEY = re.compile(r'("(?:url|@id|item|mainEntityOfPage)"\s*:\s*")(' + OWN_P + r')(")')
LDBLK = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)

def clean_base(b): return b[:-5] if b.endswith('/index') else b
def is_own(u): return bool(OWN_HOST.match(u))
def N(u):
    if not is_own(u): return u                      # võõras/erinev host jääb alati muutmata
    m = re.match(r'^(.*?)\.html([#?].*)?$', u)
    return clean_base(m.group(1)) + (m.group(2) or '') if m else u
def Nrel(u):
    if not u.startswith('/') or u.startswith('//'): return u      # ainult saidisisene /tee; '//host/..' on võõras
    m = re.match(r'^(/.*?)\.html([#?].*)?$', u)
    return clean_base(m.group(1)) + (m.group(2) or '') if m else u
def sha(b): return hashlib.sha256(b).hexdigest()

def spans_html(s):
    out = []; skipped = []
    stub = bool(re.search(r'http-equiv="refresh"', s, re.I))
    def grp(pat, kind, fn, own_required=False):
        for m in re.finditer(pat, s):
            b = m.group(1)
            if own_required and not is_own(b):
                skipped.append({'line': s.count('\n', 0, m.start(1)) + 1, 'tekst': b, 'põhjus': kind + ': pole täpselt https://virtuaalnereaalsus.ee aadress'}); continue
            a = fn(b)
            if a != b: out.append((kind, m.start(1), m.end(1), a))
    grp(r'<link rel="canonical" href="([^"]+)"', 'canonical', N, True)
    grp(r'<meta property="og:url" content="([^"]+)"', 'og:url', N, True)
    if stub:
        grp(r'http-equiv="refresh" content="0;url=([^"]+)"', 'stub-refresh', Nrel)
        grp(r'<a href="(/[^"]+\.html)"', 'stub-link', Nrel)
    for m in LDBLK.finditer(s):
        blk = m.group(1); covered = set()
        for k in LDKEY.finditer(blk):
            covered.add((k.start(2), k.end(2))); a = N(k.group(2))
            if a != k.group(2): out.append(('jsonld', m.start(1) + k.start(2), m.start(1) + k.end(2), a))
        for mm in OWN.finditer(blk):
            if (mm.start(), mm.end()) not in covered:
                skipped.append({'line': s.count('\n', 0, m.start(1) + mm.start()) + 1, 'tekst': mm.group(0), 'põhjus': 'JSON-LD: pole lubatud võtmes/pole puhas väärtus'})
    return out, skipped

def spans_sitemap(s):
    out = []; skipped = []
    for m in re.finditer(r'<loc>([^<]+)</loc>', s):
        b = m.group(1)
        if not is_own(b):
            skipped.append({'line': s.count('\n', 0, m.start(1)) + 1, 'tekst': b, 'põhjus': 'sitemap: pole täpselt https://virtuaalnereaalsus.ee aadress'}); continue
        a = B + '/osta/vr-tarvikud/' if b == B + '/osta/vr-tarvikud/index.html' else N(b)
        if a != b: out.append(('sitemap', m.start(1), m.end(1), a))
    return out, skipped

def apply_spans(s, spans):
    spans = sorted(spans, key=lambda x: x[1]); res = []; pos = 0
    for k, a, b, t in spans:
        if a < pos: raise RuntimeError('kattuvad muudatused')
        res.append(s[pos:a]); res.append(t); pos = b
    res.append(s[pos:]); return ''.join(res)

def walk_files(root):
    for r, d, fs in os.walk(root):
        d[:] = sorted(x for x in d if x not in SKIP)
        for n in sorted(fs):
            p = os.path.join(r, n); yield os.path.relpath(p, root).replace(os.sep, '/'), p

def plan(root):
    changes = []; new = {}; before = {}; skipped = []
    for rel, p in walk_files(root):
        if rel == 'sitemap.xml': fn = spans_sitemap
        elif rel.endswith('.html'): fn = spans_html
        else: continue
        raw = open(p, 'rb').read(); s = raw.decode('utf-8')
        sp, sk = fn(s)
        for x in sk: skipped.append({'file': rel, **x})
        if not sp: continue
        t = apply_spans(s, sp)
        for blk in LDBLK.findall(t): json.loads(blk)          # JSON-LD peab jääma kehtivaks
        before[rel] = sha(raw); new[rel] = t
        for k, a, b, x in sorted(sp, key=lambda z: z[1]):
            changes.append({'file': rel, 'kind': k, 'line': s.count('\n', 0, a) + 1, 'before': s[a:b], 'after': x})
    return changes, new, before, skipped

def exists_url(root, u):
    if not is_own(u): return True
    p = re.split(r'[#?]', u[len(B):])[0]
    if p in ('', '/'): p = '/index.html'
    elif p.endswith('/'): p += 'index.html'
    elif not p.endswith('.html'): p += '.html'
    return os.path.exists(os.path.join(root, p.lstrip('/')))

def consistency(root, over):
    """Järjepidevuskontroll. Võtmed on URL-i VORMIST sõltumatud (normaliseeritud), et enne/pärast oleks võrreldavad."""
    get = lambda rel: over[rel] if rel in over else open(os.path.join(root, rel), encoding='utf-8').read()
    V = {}
    def add(cat, key, detail): V.setdefault(cat, {})[cat + ': ' + key] = detail
    sm = set(re.findall(r'<loc>([^<]+)</loc>', get('sitemap.xml'))) if os.path.exists(os.path.join(root, 'sitemap.xml')) else set()
    cans = {}
    for rel, p in walk_files(root):
        if not rel.endswith('.html') or rel == '404.html': continue
        s = get(rel); c = re.search(r'<link rel="canonical" href="([^"]+)"', s)
        stub = bool(re.search(r'http-equiv="refresh"', s, re.I)); noidx = bool(re.search(r'<meta name="robots" content="[^"]*noindex', s))
        og = re.search(r'<meta property="og:url" content="([^"]+)"', s)
        if stub:
            rf = re.search(r'http-equiv="refresh" content="0;url=([^"]+)"', s)
            if rf and not exists_url(root, B + rf.group(1)): add('sihtfail puudub', 'stub ' + rel, rf.group(1))
        elif c:
            if not noidx: cans[N(c.group(1))] = rel
            if og and N(og.group(1)) != N(c.group(1)): add('og:url ≠ canonical', rel, og.group(1) + ' vs ' + c.group(1))
            if not exists_url(root, c.group(1)): add('sihtfail puudub', 'canonical ' + rel, c.group(1))
        n = sum(len(OWN.findall(b)) for b in LDBLK.findall(s))
        if n: add('JSON-LD .html alles', rel, str(n) + ' URL-i')
    smn = {N(u) for u in sm}
    for u in smn - set(cans): add('sitemap ilma canonical’ita', u, '')
    for u in set(cans) - smn: add('canonical ilma sitemap’ita', u, cans[u])
    for u in sm:
        if not exists_url(root, u): add('sihtfail puudub', 'sitemap ' + N(u), u)
    return V

def summarize(pre, post):
    cats = sorted(set(pre) | set(post)); introduced = {}
    print('Järjepidevuskontroll (ENNE -> PÄRAST):')
    for c in cats or ['(lahknevusi pole)']:
        a, b = pre.get(c, {}), post.get(c, {})
        print('  %-32s %4d -> %d' % (c, len(a), len(b)))
        for k in b:
            if k not in a: introduced[k] = b[k]
    if not cats: print('  lahknevusi pole ei enne ega pärast')
    return introduced

def counts(ch):
    c = {}
    for x in ch: c[x['kind']] = c.get(x['kind'], 0) + 1
    return c

def die(msg, code=2):
    print('PEATUD:', msg)
    if code == 2: print('Midagi ei kirjutatud.')
    sys.exit(code)

def _sig(signum, frame): raise KeyboardInterrupt

_PROT = [getattr(signal, n) for n in ('SIGINT', 'SIGTERM', 'SIGHUP') if hasattr(signal, n)]

def safe_rel(base, rel):
    """Lubatud on ainult suhteline tee kujul a/b.html või sitemap.xml, ilma '..', '.', tühja osa, \\, diski-tähe ega
    SKIP-kaustata, ja tegelik (realpath) asukoht peab jääma base sisse (ka sümbolilinkide järel)."""
    if not isinstance(rel, str) or not rel or '\\' in rel or '\x00' in rel or rel.startswith('/') or re.match(r'^[A-Za-z]:', rel): return False
    parts = rel.split('/')
    if any(p in ('', '.', '..') or p in SKIP for p in parts): return False
    if not (rel == 'sitemap.xml' or rel.endswith('.html')): return False
    rb = os.path.realpath(base)
    return os.path.realpath(os.path.join(base, rel)).startswith(rb + os.sep)

def check_restore_inputs(root, bk, man):
    """Kontrollib manifesti ENNE kui midagi taastatakse. Tagastab vigade loendi (tühi = korras)."""
    err = []
    f = man.get('failid') if isinstance(man, dict) else None
    if not isinstance(f, dict) or not f: return ['manifestis puudub "failid" loend']
    for rel, h in f.items():
        if not safe_rel(root, rel): err.append('ohtlik/lubamatu tee manifestis: %r' % (rel,)); continue
        if not (isinstance(h, str) and re.fullmatch(r'[0-9a-f]{64}', h)): err.append('vigane SHA-256: %r' % (rel,)); continue
        if not safe_rel(bk, rel): err.append('varukoopia tee väljaspool varukoopiat: %r' % (rel,)); continue
        src = os.path.join(bk, rel)
        if not os.path.isfile(src): err.append('varukoopiafail puudub: ' + rel); continue
        if sha(open(src, 'rb').read()) != h: err.append('varukoopiafaili SHA-256 ei klapi manifestiga: ' + rel)
    return err

def restore(root, bk, before):
    """Taastab failid varukoopiast ATOMAARSELT (ajutine fail + os.replace). Taastamise ajaks eiratakse
    SIGINT/SIGTERM/SIGHUP (algsed käsitlejad pannakse lõpus tagasi). Iga fail eraldi (üks tõrge ei jäta teisi
    taastamata), lubamatud teed jäetakse vahele, ajutised failid kustutatakse ja lõpus kontrollitakse KÕIK failid SHA-256-ga."""
    old = {sg: signal.signal(sg, signal.SIG_IGN) for sg in _PROT}
    try:
        ok = True
        for rel in before:
            if not (safe_rel(root, rel) and safe_rel(bk, rel)): print('  taastamine jätab vahele lubamatu tee:', repr(rel)); ok = False; continue
            src = os.path.join(bk, rel); dst = os.path.join(root, rel); tmp = dst + '.samm1.tmp'
            try:
                if os.path.exists(src):
                    shutil.copy2(src, tmp); os.replace(tmp, dst)
            except Exception as e:
                print('  taastamise tõrge:', rel, e); ok = False
                try: os.remove(tmp)
                except OSError: pass
        for r, d, fs in os.walk(root):
            d[:] = [x for x in d if x not in SKIP]
            for n in fs:
                if n.endswith('.samm1.tmp'):
                    try: os.remove(os.path.join(r, n))
                    except OSError: pass
        for r, h in before.items():
            if not safe_rel(root, r): ok = False; continue
            p = os.path.join(root, r)
            if not (os.path.exists(p) and sha(open(p, 'rb').read()) == h): ok = False
        return ok
    finally:
        for sg, h in old.items(): signal.signal(sg, h)

def main(argv):
    if len(argv) < 2: print(__doc__); return 1
    root = os.path.abspath(argv[1]); outdir = os.path.normpath(os.path.join(root, '..'))
    bk = os.path.join(outdir, 'samm1-varukoopia')
    if '--restore' in argv:
        i = argv.index('--restore')
        if i + 1 >= len(argv): die('--restore vajab manifesti faili teed')
        if not os.path.isdir(bk): die('varukoopia kausta pole: ' + bk)
        man = json.load(open(argv[i + 1], encoding='utf-8'))
        err = check_restore_inputs(root, bk, man)
        if err:
            print('PEATUD: manifest/varukoopia ei läbinud kontrolli, midagi ei taastatud:')
            for e in err[:15]: print('   ', e)
            return 2
        ok = restore(root, bk, man['failid'])
        print('TAASTAMINE', 'õnnestus: kõik manifestis olevad failid on algsed (SHA-256 klapib)' if ok else 'EI ÕNNESTUNUD täielikult - kontrolli käsitsi: ' + bk)
        return 0 if ok else 3
    changes, new, before, skipped = plan(root)
    print('Muutuvaid faile:', len(new), '| muudatusi kokku:', len(changes), counts(changes))
    if skipped:
        print('HOIATUS: %d URL-i jäetakse MUUTMATA:' % len(skipped))
        for x in skipped[:15]: print('   ', x['file'], 'rida', x['line'], x['tekst'], '|', x.get('põhjus', ''))
    pre = consistency(root, {}); post = consistency(root, new)
    introduced = summarize(pre, post)
    if introduced:
        print('UUED lahknevused, mille muudatus tooks sisse:')
        for k, v in list(introduced.items())[:10]: print('   ', k, v)
        die('muudatus tooks sisse uusi lahknevusi', 4)
    if '--apply' not in argv:
        ts = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
        mp = os.path.join(outdir, 'samm1-manifest-%s.json' % ts); cp = os.path.join(outdir, 'samm1-muudatused-%s.csv' % ts)
        man = {'versioon': 3, 'failid': before, 'muudatused': changes, 'jäetud': skipped, 'arvud': counts(changes)}
        with open(mp, 'x', encoding='utf-8') as f: json.dump(man, f, ensure_ascii=False, indent=1)
        with open(cp, 'x', newline='', encoding='utf-8-sig') as f:
            w = csv.writer(f); w.writerow(['fail', 'liik', 'rida', 'enne', 'pärast'])
            for x in changes: w.writerow([x['file'], x['kind'], x['line'], x['before'], x['after']])
        print('KUIVKÄIVITUS: kirjutasin', mp, 'ja', cp, '- saidi kaustas muudeti 0 faili.')
        return 0
    i = argv.index('--apply')
    if i + 1 >= len(argv): die('--apply vajab manifesti faili teed')
    man = json.load(open(argv[i + 1], encoding='utf-8'))
    if man['muudatused'] != changes or man.get('jäetud') != skipped:
        die('kavandatud muudatused EI ole samad mis manifestis (lisandunud või puuduvad); tee kuivkäivitus uuesti ja vaata üle')
    if man['failid'] != before: die('mõni fail on pärast kuivkäivitust muutunud (SHA-256 ei klapi)')
    if not changes: print('Pole midagi muuta.'); return 0
    if os.path.exists(bk): die('varukoopia kaust on juba olemas: ' + bk + ' (ei kirjuta üle). Kui eelmine jooks katkes: --restore <selle jooksu manifest>, seejärel nimeta kaust ümber või kustuta käsitsi')
    for name in ('SIGTERM', 'SIGHUP'):                        # terminali sulgemine / kill -> sama tee mis Ctrl+C
        if hasattr(signal, name): signal.signal(getattr(signal, name), _sig)
    bkt = bk + '.tmp'                                         # pooleli varukoopia ei kanna kunagi lõplikku nime
    if os.path.exists(bkt): shutil.rmtree(bkt)                # jäänuk varasemast jõuga tapetud jooksust
    try:                                                      # 1) varukoopia KÕIGIST + kontroll (kasutaja failid veel puutumata)
        for rel in new:
            dst = os.path.join(bkt, rel); os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(root, rel), dst)
            if sha(open(dst, 'rb').read()) != before[rel]: raise RuntimeError('varukoopia kontroll ebaõnnestus: ' + rel)
        os.rename(bkt, bk)
    except BaseException as e:
        shutil.rmtree(bkt, ignore_errors=True)
        print('KATKESTATUD varundamise ajal (%s). Saidi faile ei puututud, poolik varukoopia kustutati.' % type(e).__name__); return 3
    print('Varukoopia valmis ja kontrollitud:', bk, '(' + str(len(new)) + ' faili)')
    try:                                                      # 2) kirjutamine + kontroll
        for rel, t in new.items():
            p = os.path.join(root, rel); tmp = p + '.samm1.tmp'
            with open(tmp, 'wb') as f: f.write(t.encode('utf-8'))
            os.replace(tmp, p)
            if sha(open(p, 'rb').read()) != sha(t.encode('utf-8')): raise RuntimeError('kirjutuse kontroll: ' + rel)
        again, _, _, sk2 = plan(root)
        if again: raise RuntimeError('pärast rakendamist jäi ' + str(len(again)) + ' muudatust alles')
        if sk2 != skipped: raise RuntimeError('muutmata jäetud JSON-LD kohad muutusid')
        if {c: set(v) for c, v in consistency(root, {}).items()} != {c: set(v) for c, v in post.items()}:
            raise RuntimeError('järjepidevus ei ole selline nagu planeeritud')
    except BaseException as e:                                # 3) taastamine (ka Ctrl+C / SIGTERM / SIGHUP)
        print('KATKESTATUD/VIGA (%s: %s) - taastan failid varukoopiast' % (type(e).__name__, e))
        ok = restore(root, bk, before)
        print('Taastamine', 'õnnestus (kõik failid on algsed)' if ok else 'EI ÕNNESTUNUD - kasuta: --restore <manifest>; varukoopia: ' + bk)
        return 3
    print('VALMIS: muudetud', len(new), 'faili,', len(changes), 'muudatust. Kontroll: uus kuivkäivitus annab 0 muudatust, järjepidevus nagu planeeritud.')
    return 0

if __name__ == '__main__': sys.exit(main(sys.argv))
