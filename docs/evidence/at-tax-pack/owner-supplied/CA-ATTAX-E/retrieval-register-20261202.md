# Work order CA-ATTAX-EVIDENCE-20261202-E — retrieval register

**Owner GO:** 2026-12-02, in chat: "Yes, retrieve it", answering the request to retrieve VersStG § 6 from RIS (1–2 pages) to close E05, E06 and E22. The law ID was found through RIS's own open-data search, not guessed.

**Pages used:** 2 content documents, both on `ogd.ris.bka.gv.at`. Two metadata searches were made on the RIS open-data API (`data.bka.gv.at`). No other host, no paid call, no credential, no form, no crawl. User-agent `CarAutopsy-evidence/1.0`. Requests were 2 seconds apart.

**Robots:**
- `www.ris.bka.gv.at/robots.txt` disallows `/GeltendeFassung/`, `/geltendefassung/` and `/showdata/`; none was fetched.
- `data.bka.gv.at/robots.txt` has no `Disallow` lines.
- `ogd.ris.bka.gv.at/robots.txt` returned no rules.

## Metadata searches (RIS OGD API v2.6)

1. `https://data.bka.gv.at/ris/api/v2.6/Bundesrecht?Applikation=BrKons&Titel=Versicherungssteuergesetz&Paragraf.Von=6&Paragraf.Bis=6&Fassung.FassungVom=2026-12-02`, at 2026-12-02T19:45:44Z.
   - Result: *Versicherungssteuergesetz 1953*, Gesetzesnummer **10003834**.
   - § 6 is NOR40268817, in force 01.04.2025 to **31.12.2026**.
   - (The earlier CA-ATTAX-B fetch used Gesetzesnummer 10004549, which is the wrong law.)
2. `https://data.bka.gv.at/ris/api/v2.6/Bundesrecht?Applikation=BrKons&Gesetzesnummer=10003834&Fassung.FassungVom=2027-01-01`, at 2026-12-02T19:46:07Z.
   - Result: § 6 is NOR40273612, in force from **01.01.2027**, last amended by BGBl. I Nr. 97/2025.

## Content documents

| # | URL | Retrieved (UTC) | SHA-256 of raw HTML |
|---|---|---|---|
| 1 | `https://ogd.ris.bka.gv.at/Dokumente/Bundesnormen/NOR40268817/NOR40268817.html` | 2026-12-02T19:46:14.19Z → 19:46:25.38Z | `6e0240029340e33d9fe06dbdaeac221ce75a8ad5965e0522e68a9f3e908084d1` |
| 2 | `https://ogd.ris.bka.gv.at/Dokumente/Bundesnormen/NOR40273612/NOR40273612.html` | 2026-12-02T19:46:27.58Z → 19:46:27.75Z | `0be311932fd846659ddac832c183e6ddbc42cf968527457fea7a5ce65a28ba1d` |

## Extracted text committed

The visible text was extracted with BeautifulSoup and saved as UTF-8 with LF line endings. The SHA-256 values below are over the LF-normalised file.

| File | SHA-256 |
|---|---|
| `VERSSTG-1953-P6-NOR40268817.txt` | `622c6e92b31f55112fe4ad62b6e8602dcefdc020b61a4dea862c1764729223eb` |
| `VERSSTG-1953-P6-NOR40273612.txt` | `50c12225e62333580c316dd7fdd9f66a79ef27ccf67f65f1cdae7137f13b1131` |

Licence: official Austrian law text, which is free of copyright under § 7 UrhG. The raw HTML is not committed.
