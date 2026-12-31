# Open archive APIs and Library of Congress

Adapted from [Ethical Genealogy Agent Kit](https://github.com/starl3xx/ethical-genealogy-agent-kit) (MIT).

Never bypass Cloudflare, CAPTCHAs, login walls or paywalls. Use official open datasets and API keys first, keep keys only in a git-ignored `.env` (`chmod 600 .env`), and stop cleanly when a host refuses.

## Library of Congress without Cloudflare (`scripts/loc.py`)

Cold automated requests to `www.loc.gov/?fo=json` (including *Chronicling America*) currently hit an HTTP 403 Cloudflare challenge. Eight official LoC channels work with zero Cloudflare:

| Subcommand | Channel | Key needed? |
|---|---|---|
| `sanborn` | Sanborn Fire Insurance Maps AWS Open Data S3 (50,600 maps, 440k JPEGs; sheet 1 is usually the key map) | No |
| `labs` | LC Labs Open Data Packages (90k books, 3.5k phone directory reels 1891–1988, city directories, 39k stereographs) | No |
| `sru` | Official LoC MARC21 SRU Catalog (`lx2.loc.gov/sru/lcdb`) | No |
| `id-suggest` | Official LoC Linked Data Service (`id.loc.gov`) | No |
| `iiif` | Official LoC IIIF Image API (`tile.loc.gov/image-services/iiif`) | No |
| `ia-loc` | Internet Archive LoC mirror (166k+ digitized items + inside-book OCR) | No |
| `american-stories` | Harvard `AmericanStories` Chronicling America OCR 1770–1964 (Hugging Face, CC-BY-4.0) | No |
| `dpla` | Digital Public Library of America v2 (LoC + US state libraries) | Free `DPLA_API_KEY` |
| `loc-api`, `chronam` | Direct `www.loc.gov` JSON & live Chronicling America | Approved `LOC_USER_AGENT` |

Quick check:

```sh
python3 scripts/loc.py doctor --probe
python3 scripts/loc.py sanborn --state Iowa --city Dubuque --year-from 1880 --year-to 1910
python3 scripts/loc.py sru --title "History of Dubuque County" --limit 5
```

### Requesting an official `www.loc.gov` allowlist

Email `compdataservices@ask.loc.gov` or submit at https://ask.loc.gov/dataservices (select `loc.gov JSON/YAML API`) explaining that you are running private, non-commercial research paced at <= 1 request every 5 seconds with a 1-hour stop on 403/429. Save the issued `User-Agent` string in local `.env` as `LOC_USER_AGENT="..."` and treat it like a secret key.

## Official free archive APIs (`scripts/archive_apis.py`)

Audit all six keys (always redacted) with `python3 scripts/archive_apis.py doctor`:

- **DPLA (`DPLA_API_KEY`):** instant free key via `curl -X POST https://api.dp.la/v2/api_key/you@example.com`.
- **GovInfo / api.data.gov (`GOVINFO_API_KEY` or `DATA_GOV_API_KEY`):** instant free key at https://api.data.gov/signup/ — Private Relief Laws (`PLAW`) and Congressional Serial Set (`SERIALSET`) back to 1817.
- **NARA Catalog API v2 (`NARA_API_KEY`):** email `Catalog_API@nara.gov` (10,000 req/mo; bulk catalog lives on https://registry.opendata.aws/nara-national-archives-catalog/). Note: NARA can return an HTML page with HTTP 200 and `x-cache: Error from cloudfront` when a key is missing or wrong; `archive_apis.py` treats that as a refusal and pauses.
- **NYPL Digital Collections (`NYPL_API_TOKEN`):** free at https://api.repo.nypl.org/sign_up (10,000 default requests; NYC/Brooklyn directories, maps, Yizkor books, photos).
- **Europeana (`EUROPEANA_API_KEY`):** free 2-step registration — account at https://www.europeana.eu/, then key at https://www.europeana.eu/en/account/api-keys.

## Zero-key open JSON APIs & common traps

- **NARA 1950 US Census JSON:** `https://1950census.archives.gov/api/search?state=...&county=...&name=...` (major cities index as `City, County`; space-separated names OR-match; read the Sample Lines at the bottom).
- **OpenArchieven.nl (`api.openarch.nl`) & French INSEE (`deces.matchid.io`):** Dutch/Belgian registers, French civil deaths since 1970, and Reclaim The Records US datasets.
- **Ireland Census JSON APIs:** `api-census.nationalarchives.ie/census/query` (1901/1911) and `c26-api.nationalarchives.ie/api/census/query_c26a` (1926).
- **Internet Archive traps:** borrow-only (CDL) volumes return empty search-inside results that look like zero hits — never log them as `"none"`; 1880 Soundex (`T746`) covers only households with a child aged <= 10; for 1910 (`T624`), fetch high-res page JPEGs rather than PDFs.
- **State quirks:** Iowa 1925 census is a 3-frame spread naming both parents; Illinois Statewide Marriage Index is human-only and silently truncates at 150 rows; PA State Archives 1906–1970s death indices are open alphabetical PDFs.
