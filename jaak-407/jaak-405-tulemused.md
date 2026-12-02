# Samm 2b/3b – ülejäänud sisemiste URL-ide parandamine

Kuupäev: 2026-12-02
Keskkond: kohalik testkoopia `virtuaalnereaalsus-ee-copy`

## Eesmärk

Leida ja parandada sammude 2 ja 3 järel alles jäänud aktiivsed sisemised `.html`-lingid.

## Lähteolukord

Sõltumatu kontroll leidis 407 sisemist `.html`-linki 10 erineva siht-URL-iga.

Neist:
- 405 aktiivset linki;
- 2 linki HTML-kommentaarides.

Kommentaarides olevaid linke ei muudetud.

## Tehtud muudatused

Parandati 405 aktiivset linki 117 HTML-failis.

| Vana URL | Uus URL | Linke |
|---|---|---:|
| `/autor/andres-liiv.html` | `/autor/andres-liiv` | 117 |
| `/kontakt.html` | `/kontakt` | 116 |
| `/index.html` | `/` | 97 |
| `/ostujuhid/index.html` | `/ostujuhid/` | 25 |
| `/blog/index.html` | `/blog/` | 18 |
| `/mangud/index.html` | `/mangud/` | 12 |
| `/vordlused/index.html` | `/vordlused/` | 11 |
| `/vr-eestis/index.html` | `/vr-eestis/` | 9 |
| **Kokku** | | **405** |

## Kontrollid

- Algne leidude arv: 407.
- Aktiivseid linke enne parandamist: 405.
- Kommentaarides olevaid linke: 2.
- Eelvaate CSV: 405 rida.
- Eelvaate vastavuskontroll: 405/405, 0 viga.
- Rakendatud muudatusi: 405.
- Mõjutatud HTML-faile: 117.
- Sõltumatu järelkontroll: 0 aktiivset `.html`-siselinki.
- Uute URL-ide kontroll: 405/405.
- Varukoopia algsete URL-ide kontroll: 405/405.
- Kommentaarides olevad 2 linki jäid muutmata.

## Tööfailid

- `~/Downloads/jaak-405-aktiivsed-asukohad.txt`
- `~/Downloads/jaak-405-muudatuste-eelvaade.csv`
- `~/Downloads/jaak-405_rakenda.py`
- Varukoopia: `~/Downloads/jaak-405-varukoopia`

## Muutmata

- Tegelik veebilehe töökaust.
- Avalik veebileht.
- Kaks HTML-kommentaarides olevat linki.
- Auditi algsed lähtefailid.

## Staatus

Parandus ja kirjeldatud kontrollid on testkoopias lõpetatud.
Enne tegeliku veebilehe töökausta muudatuste rakendamist tuleb seal teha uus sõltumatu inventuur ja kuivkäivitus.

Pagefindi otsingutulemuste `.html`-URL-ide küsimus on eraldi lahendamata töö ning seda käesolev samm ei hõlma.
