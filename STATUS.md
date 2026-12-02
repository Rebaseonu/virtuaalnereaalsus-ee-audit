# Virtuaalnereaalsus.ee – auditi tööseis

Viimane uuendus: 02.12.2026

## 1. Auditi eesmärk

Virtuaalnereaalsus.ee tehniliste ja SEO-ga seotud probleemide süstemaatiline kontroll ning parandamine.

Töö toimub väikeste, eraldi kontrollitavate etappidena. Enne päris veebilehe muutmist testitakse muudatusi koopias.

## 2. Töö keskkonnad

- Päris veebilehe töökaust – puutumata.
- `virtuaalnereaalsus-ee-copy` – kohalike muudatuste katsetamiseks.
- GitHub: `Rebaseonu/virtuaalnereaalsus-ee-audit` – auditi kood ja tulemused.
- Kohalik dokumentatsioon: `Documents/virtuaalnereaalsus-ee-audit`.

## 3. Samm 1 – SEO URL-ide normaliseerimine

Eesmärk: eemaldada valitud enda domeeni URL-ide lõpust `.html`, et need vastaksid serveri lõppaadressidele.

Muudetavad viited:
- canonical
- og:url
- sitemap
- valitud JSON-LD URL-väljad
- redirect-stubide viited vastavalt skripti ulatusele

Sammu 1 alla ei kuulu:
- samm 1b – redirect-stubidele viitavad JSON-LD kirjed
- samm 2 – päise, menüü ja jaluse siselingid
- samm 3 – artiklite siselingid
- samm 4 – devices.json
- samm 5 – Pagefind

## 4. Sammu 1 rakendamise tulemus

Kuupäev: 02.12.2026

Katsetati ainult kaustas `virtuaalnereaalsus-ee-copy`.

| Kontroll | Tulemus |
|---|---:|
| Muudetud faile | 127 |
| Rakendatud muudatusi | 887 |
| JSON-LD .html viited enne | 115 |
| JSON-LD .html viited pärast | 0 |
| Varukoopia kontroll | 127/127 |
| Manifestiga võrdlus | 127/127 |
| Kontrollis leitud vigu | 0 |

**Oluline täpsustus:** JSON-LD `.html`-viidete arv vähenes 115-lt nullini, kuid 8 JSON-LD URL-viidet kuuel lehel osutavad endiselt redirect-stubidele. Nende sisuline parandamine kuulub eraldi sammu 1b alla.

Järelkontrolli kuivkäivitus:
- 0 muudetavat faili
- 0 muudatust
- 0 järjepidevuse lahknevust

Varukoopia:
`~/Downloads/samm1-varukoopia`

Rakendamise manifest:
`~/Downloads/samm1-manifest-20261202-120918.json`

Muudatuste CSV:
`~/Downloads/samm1-muudatused-20261202-120918.csv`

## 5. Oluline seis

- Samm 1 on edukalt rakendatud ja kontrollitud ainult koopias.
- Päris töökausta pole muudetud.
- Avalikku veebilehte pole muudetud.
- Samm 2 ei ole veel alanud.

## 6. Järgmine tegevus

Järgmine etapp on samm 1b: parandada kuuel lehel olevad 8 JSON-LD URL-viidet, mis osutavad redirect-stubidele. Enne rakendamist teha eraldi kuivkäivitus ja kontrollida tulemused.

## 7. Tööreeglid

1. Üks samm korraga.
2. Enne rakendamist kontrollida kuivkäivituse tulemused.
3. Säilitada varukoopiad ja kontrollsummad.
4. Mitte muuta päris veebilehte ilma eraldi ülevaatuse ja kasutaja nõusolekuta.
5. Dokumenteerida iga etapi muudatused ja kontrollitulemused.
6. CG, Claude ja Beam AI peavad lähtuma samast dokumenteeritud tööseisust.

## 7. Samm 1b – JSON-LD redirect-stubide parandamine

**Kuupäev:** 02.12.2026

**Staatus:** testkoopias edukalt rakendatud ja kontrollitud.

- Muudetud 6 HTML-faili.
- Parandatud 8 JSON-LD URL-viidet.
- Kõik uued URL-id kasutavad absoluutseid aadresse.
- Varukoopia: `~/Downloads/samm1b-varukoopia`
- Manifest: `~/Downloads/samm1b-manifest-20261202-132247.json`
- Sõltumatu SHA-256 kontroll: 6/6 faili korras, 0 viga.
- Korduv kuivkäivitus: 0 muudatust.

**Oluline:** muudatused on tehtud ainult testkoopias `~/Downloads/virtuaalnereaalsus-ee-copy`. Algset veebilehe töökausta ja avalikku veebilehte ei ole muudetud. Redirect-stub-failid jäid alles.

**Järgmine etapp:** sammu 2 ettevalmistamine – päise, navigatsiooni ja jaluse siselinkide kontroll.

## 8. Samm 2 – päise, peamenüü ja jaluse siselingid

**Kuupäev:** 02.12.2026

**Staatus:** testkoopias edukalt rakendatud ja sõltumatult kontrollitud.

- Muudetud 117 HTML-faili.
- Parandatud 1458 siselinki.
- Päis väljaspool peamenüüd: 80.
- Peamenüü: 737.
- Jaluse navigatsioon: 525.
- Jaluse muud lingid: 116.
- Varukoopia: `~/Downloads/samm2-varukoopia`
- Manifest: `~/Downloads/samm2-manifest-20261202-145348.json`
- Sõltumatu SHA-256 kontroll: 117/117 faili korras, 0 viga.
- GitHubi auditirepos on lähteandmed, rakendusskript, manifest ja muudatuste eelvaade.

**Oluline:** muudatused on tehtud ainult testkoopias `~/Downloads/virtuaalnereaalsus-ee-copy`. Algset veebilehe töökausta ja avalikku veebilehte ei ole muudetud.

**Järgmine etapp:** samm 3 – artiklite siselinkide kontroll ja ettevalmistamine.
