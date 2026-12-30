# India Trending — Telugu Audio

A separate, catalog-only Stremio/Nuvio add-on for India-trending titles already present in the existing Telugu Originals and Telugu Dubs OTT catalogs. No streaming links, credentials, paid API, or changes to the original source repositories.

## Ranking and scope

- Exact IMDb ID and movie/series type intersection, never a fuzzy title match.
- IndiaStreams supplies the overall India trending order. StreamRadar supplies supplementary per-platform trending chart positions from six Indian OTT services. Overall results retain their order; additional results are interleaved by provider chart position. This is not a single measured all-India audience ranking.
- Only records with a past/current India date and recognized reported OTT platform evidence in the existing original/dub catalogs qualify. The carousel uses rolling India calendar windows: 14 days for movies, 30 days for series. Series activity uses the reported Telugu season release or a released episode date bound to the same verified Telugu season. Future episodes, unverified seasons, and old movies do not qualify. A genuinely empty recent window publishes a valid empty row rather than filling it with old titles. These catalogs cover Indian titles; unsupported Hollywood titles and older dubs outside the original catalog window are excluded, even when they may have Telugu audio. Series audio evidence may be season-specific. Actual audio tracks and regional playback availability are not inspected.
- Metadata is fetched from the existing catalog's exact-title metadata endpoint. Existing catalog release evidence remains authoritative. The trending providers' metadata is not republished.
- Every six hours, GitHub Actions tests and rebuilds. A failed or invalid/empty feed, stale source evidence, duplicate original/dub ID, or missing metadata blocks deployment; the preceding successful Pages deployment remains live. If a chart or catalog becomes sparse, the row may shrink rather than admit unverified titles.
- `status.json` documents counts, evidence dates, platform, source and chart position for each title. Source credits: [IndiaStreams](https://indiastreams.rdata.in/), [StreamRadar India](https://streamradar.bricksgenius.com/), [Telugu Originals](https://josemsd7.github.io/telugu-original-catalog/), [Telugu Dubs](https://josemsd7.github.io/telugu-dub-catalog/).

## Development

Python 3.12 standard library only. `python -m unittest -v` runs tests. `python build.py` accesses public catalog JSON endpoints and writes static `public/` output. GitHub Pages must be configured to deploy from GitHub Actions. First successful scheduled run is required to confirm runner access; do not assume live deployment from fixture tests.

One-title pilot: Hail Mary only includes a catalog-preview status text "Available in Telugu" to test Nuvio’s native hero metadata badge. The original artwork, genre, title and synopsis remain unchanged. Existing status metadata is not overwritten. Clients that enrich detail metadata may replace or ignore the label. No other titles or source catalogs are affected.
