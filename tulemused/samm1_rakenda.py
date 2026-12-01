#!/usr/bin/env python3
"""Samm 1: URL-ide puhastus (.html eemaldamine). Vaikimisi KUIVKÄIVITUS (midagi ei kirjutata).
Kasutus:  python3 samm1_rakenda.py <saidi_juurkaust> [--apply]
--apply: teeb enne varukoopia kausta <juurkaust>/../samm1-varukoopia/ ja kirjutab ainult muutunud failid.
Muudab AINULT: sitemap <loc>, canonical, og:url, JSON-LD omadomeeni URL-id, stubide meta-refresh + stubi <a href>."""
import re,os,sys,json,shutil
B='https://virtuaalnereaalsus.ee'
def clean(base):
    if base.endswith('/index'): return base[:-5]
    return base
def N(u):
    m=re.match(r'^(.*?)\.html([#?].*)?$',u)
    return clean(m.group(1))+(m.group(2) or '') if m else u
def Nrel(u):
    m=re.match(r'^(/.*?)\.html([#?].*)?$',u)
    return clean(m.group(1))+(m.group(2) or '') if m else u
OWN=re.compile(r'https://virtuaalnereaalsus\.ee[^"\s<>]*?\.html(?:[#?][^"\s<>]*)?')
def rd(p):
    with open(p,'r',encoding='utf-8',newline='') as f: return f.read()
def transform_html(s):
    stub=bool(re.search(r'http-equiv="refresh"',s,re.I))
    s=re.sub(r'(<link rel="canonical" href=")([^"]+)(")',lambda m:m.group(1)+N(m.group(2))+m.group(3),s)
    s=re.sub(r'(<meta property="og:url" content=")([^"]+)(")',lambda m:m.group(1)+N(m.group(2))+m.group(3),s)
    if stub:
        s=re.sub(r'(http-equiv="refresh" content="0;url=)([^"]+)(")',lambda m:m.group(1)+Nrel(m.group(2))+m.group(3),s)
        s=re.sub(r'(<a href=")(/[^"]+\.html)(")',lambda m:m.group(1)+Nrel(m.group(2))+m.group(3),s)
    def ld(m):
        new=OWN.sub(lambda mm:N(mm.group(0)),m.group(2))
        json.loads(new)   # turvavõrk: peab jääma kehtivaks JSON-iks
        return m.group(1)+new+m.group(3)
    s=re.sub(r'(<script type="application/ld\+json">)(.*?)(</script>)',ld,s,flags=re.S)
    return s
def transform_sitemap(s):
    def f(m):
        u=m.group(1)
        if u==B+'/osta/vr-tarvikud/index.html': return '<loc>'+B+'/osta/vr-tarvikud/</loc>'
        return '<loc>'+N(u)+'</loc>'
    return re.sub(r'<loc>([^<]+)</loc>',f,s)
def main():
    root=sys.argv[1]; apply='--apply' in sys.argv
    changed=[]
    for r,d,fs in os.walk(root):
        d[:]=[x for x in d if x not in('.git','pagefind','node_modules')]
        for n in fs:
            p=os.path.join(r,n); rel=os.path.relpath(p,root)
            if rel=='sitemap.xml': t=transform_sitemap
            elif n.endswith('.html'): t=transform_html
            else: continue
            o=rd(p); s=t(o)
            if s!=o: changed.append((rel,p,s))
    print(('KIRJUTAN' if apply else 'KUIVKÄIVITUS'),'- muutuvaid faile:',len(changed))
    if apply:
        bk=os.path.join(os.path.abspath(root),'..','samm1-varukoopia')
        for rel,p,s in changed:
            os.makedirs(os.path.dirname(os.path.join(bk,rel)) or bk,exist_ok=True); shutil.copy2(p,os.path.join(bk,rel))
            with open(p,'w',encoding='utf-8',newline='') as f: f.write(s)
        print('Varukoopia:',os.path.normpath(bk))
if __name__=='__main__': main()
