#!/usr/bin/env python3
"""
Samm 1: URL-ide puhastus (.html eemaldamine) - kahefaasiline, kontrollitav.

FAAS 1 - KUIVKÄIVITUS (vaikimisi, midagi saidi kaustas EI muudeta):
    python3 samm1_rakenda.py <saidi_juurkaust>
  Kirjutab saidi kausta VÄLJAPOOLE (<juurkaust>/../):
    samm1-manifest.json  - iga kavandatud muudatus (fail, liik, rida, enne, pärast) + failide SHA-256
    samm1-muudatused.csv - sama inimloetavalt (ülevaatamiseks)

FAAS 2 - RAKENDAMINE (ainult ülevaadatud manifestiga):
    python3 samm1_rakenda.py <saidi_juurkaust> --apply <samm1-manifest.json>
  Peatub ILMA midagi kirjutamata, kui:
    - mõni fail on pärast kuivkäivitust muutunud (SHA-256 ei klapi),
    - skripti praegu kavandatud muudatused ei ole täpselt samad mis manifestis
      (nii lisandunud kui puuduvad muudatused),
    - varukoopia kaust <juurkaust>/../samm1-varukoopia on juba olemas.
  Muidu: 1) varundab KÕIK muudetavad failid ja kontrollib varukoopiad,
         2) kirjutab failid ükshaaval (ajutine fail + os.replace),
         3) kontrollib iga faili SHA-256 ja et uus kuivkäivitus annab 0 muudatust,
         4) vea korral taastab kõik failid varukoopiast.

Muudab AINULT (kuus liiki): sitemap <loc>, canonical, og:url, JSON-LD omadomeeni URL-id,
redirect-stubi meta-refresh ja redirect-stubi nähtav <a href>. Ei puutu muud.
Samm 1b (stubidele viitavad JSON-LD kirjed) EI ole selle skripti osa.
"""
import re, os, sys, json, csv, shutil, hashlib
B = 'https://virtuaalnereaalsus.ee'
SKIP = {'.git', 'pagefind', 'node_modules'}
OWN = re.compile(r'https://virtuaalnereaalsus\.ee[^"\s<>]*?\.html(?:[#?][^"\s<>]*)?')

def clean_base(b):
    return b[:-5] if b.endswith('/index') else b
def N(u):
    m = re.match(r'^(.*?)\.html([#?].*)?$', u)
    return clean_base(m.group(1)) + (m.group(2) or '') if m else u
def Nrel(u):
    m = re.match(r'^(/.*?)\.html([#?].*)?$', u)
    return clean_base(m.group(1)) + (m.group(2) or '') if m else u
def sha(b): return hashlib.sha256(b).hexdigest()

def spans_html(s):
    """Tagastab [(kind,start,end,uus)] - ainult lubatud kuus liiki."""
    out = []
    stub = bool(re.search(r'http-equiv="refresh"', s, re.I))
    def grp(pat, kind, fn, flags=0):
        for m in re.finditer(pat, s, flags):
            b = m.group(1); a = fn(b)
            if a != b: out.append((kind, m.start(1), m.end(1), a))
    grp(r'<link rel="canonical" href="([^"]+)"', 'canonical', N)
    grp(r'<meta property="og:url" content="([^"]+)"', 'og:url', N)
    if stub:
        grp(r'http-equiv="refresh" content="0;url=([^"]+)"', 'stub-refresh', Nrel)
        grp(r'<a href="(/[^"]+\.html)"', 'stub-link', Nrel)
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', s, re.S):
        for mm in OWN.finditer(m.group(1)):
            a = N(mm.group(0))
            if a != mm.group(0):
                out.append(('jsonld', m.start(1) + mm.start(), m.start(1) + mm.end(), a))
    return out

def spans_sitemap(s):
    out = []
    for m in re.finditer(r'<loc>([^<]+)</loc>', s):
        b = m.group(1)
        a = B + '/osta/vr-tarvikud/' if b == B + '/osta/vr-tarvikud/index.html' else N(b)
        if a != b: out.append(('sitemap', m.start(1), m.end(1), a))
    return out

def apply_spans(s, spans):
    spans = sorted(spans, key=lambda x: x[1]); res = []; pos = 0
    for k, a, b, t in spans:
        if a < pos: raise RuntimeError('kattuvad muudatused')
        res.append(s[pos:a]); res.append(t); pos = b
    res.append(s[pos:]); return ''.join(res)

def plan(root):
    changes = []; new = {}; before = {}
    for r, d, fs in os.walk(root):
        d[:] = sorted(x for x in d if x not in SKIP)
        for n in sorted(fs):
            p = os.path.join(r, n); rel = os.path.relpath(p, root).replace(os.sep, '/')
            if rel == 'sitemap.xml': fn = spans_sitemap
            elif n.endswith('.html'): fn = spans_html
            else: continue
            raw = open(p, 'rb').read(); s = raw.decode('utf-8')
            sp = fn(s)
            if not sp: continue
            t = apply_spans(s, sp)
            for blk in re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, re.S):
                json.loads(blk)                       # JSON-LD peab jääma kehtivaks
            before[rel] = sha(raw); new[rel] = t
            for k, a, b, x in sorted(sp, key=lambda z: z[1]):
                changes.append({'file': rel, 'kind': k, 'line': s.count('\n', 0, a) + 1,
                                'before': s[a:b], 'after': x})
    return changes, new, before

def counts(ch):
    c = {}
    for x in ch: c[x['kind']] = c.get(x['kind'], 0) + 1
    return c

def die(msg, code=2):
    print('PEATUD:', msg); print('Midagi ei kirjutatud.' if code == 2 else ''); sys.exit(code)

def main(argv):
    if len(argv) < 2: print(__doc__); return 1
    root = os.path.abspath(argv[1]); outdir = os.path.normpath(os.path.join(root, '..'))
    changes, new, before = plan(root)
    print('Muutuvaid faile:', len(new), '| muudatusi kokku:', len(changes), counts(changes))
    if '--apply' not in argv:
        man = {'versioon': 2, 'failid': before, 'muudatused': changes, 'arvud': counts(changes)}
        json.dump(man, open(os.path.join(outdir, 'samm1-manifest.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        with open(os.path.join(outdir, 'samm1-muudatused.csv'), 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.writer(f); w.writerow(['fail', 'liik', 'rida', 'enne', 'pärast'])
            for x in changes: w.writerow([x['file'], x['kind'], x['line'], x['before'], x['after']])
        print('KUIVKÄIVITUS: kirjutasin', os.path.join(outdir, 'samm1-manifest.json'), 'ja samm1-muudatused.csv. Saidi kaustas muudeti 0 faili.')
        return 0
    i = argv.index('--apply')
    if i + 1 >= len(argv): die('--apply vajab manifesti faili teed')
    man = json.load(open(argv[i + 1], encoding='utf-8'))
    if man['muudatused'] != changes: die('kavandatud muudatused EI ole samad mis manifestis (lisandunud või puuduvad); tee kuivkäivitus uuesti ja vaata üle')
    if man['failid'] != before: die('mõni fail on pärast kuivkäivitust muutunud (SHA-256 ei klapi)')
    if not changes: print('Pole midagi muuta.'); return 0
    bk = os.path.join(outdir, 'samm1-varukoopia')
    if os.path.exists(bk): die('varukoopia kaust on juba olemas: ' + bk + ' (ei kirjuta üle; nimeta see ümber või kustuta käsitsi)')
    # 1) varukoopia KÕIGIST muudetavatest failidest + kontroll
    for rel in new:
        dst = os.path.join(bk, rel); os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(os.path.join(root, rel), dst)
        if sha(open(dst, 'rb').read()) != before[rel]: die('varukoopia kontroll ebaõnnestus: ' + rel, 3)
    print('Varukoopia valmis ja kontrollitud:', bk, '(' + str(len(new)) + ' faili)')
    # 2) kirjutamine, 3) kontroll, 4) vea korral taastamine
    done = []
    try:
        for rel, t in new.items():
            p = os.path.join(root, rel); tmp = p + '.samm1.tmp'
            with open(tmp, 'wb') as f: f.write(t.encode('utf-8'))
            os.replace(tmp, p); done.append(rel)
            if sha(open(p, 'rb').read()) != sha(t.encode('utf-8')): raise RuntimeError('kirjutuse kontroll: ' + rel)
        again, _, _ = plan(root)
        if again: raise RuntimeError('pärast rakendamist jäi ' + str(len(again)) + ' muudatust alles')
    except Exception as e:
        print('VIGA:', e, '- taastan failid varukoopiast')
        for rel in done + [x for x in new if x not in done]:
            shutil.copy2(os.path.join(bk, rel), os.path.join(root, rel))
            try: os.remove(os.path.join(root, rel) + '.samm1.tmp')
            except OSError: pass
        ok = all(sha(open(os.path.join(root, r), 'rb').read()) == before[r] for r in new)
        print('Taastamine', 'õnnestus (kõik failid on algsed)' if ok else 'EI ÕNNESTUNUD - kasuta käsitsi varukoopiat: ' + bk)
        return 3
    print('VALMIS: muudetud', len(new), 'faili,', len(changes), 'muudatust. Kontroll: uus kuivkäivitus annab 0 muudatust.')
    return 0

if __name__ == '__main__': sys.exit(main(sys.argv))
