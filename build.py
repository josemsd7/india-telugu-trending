"""Build a catalog-only Stremio/Nuvio add-on from verified Telugu OTT records."""
import argparse
import concurrent.futures
import datetime as dt
import json
import pathlib
import re
import time
import urllib.request
from zoneinfo import ZoneInfo
from hero_badge import decorate_pilot

OWN = {'original': 'https://josemsd7.github.io/telugu-original-catalog', 'dub': 'https://josemsd7.github.io/telugu-dub-catalog'}
INDIA = 'https://indiastreams.rdata.in/catalog'
RADAR = 'https://streamradar.bricksgenius.com/catalog'
PROVIDERS = ('jiohotstar', 'netflix', 'prime', 'zee5', 'sony-liv', 'apple-tv-plus')
KINDS = ('movie', 'series')
NAMES = {'movie': ('india-telugu-trending-movies', 'India Trending · Telugu Audio — Movies'), 'series': ('india-telugu-trending-series', 'India Trending · Telugu Audio — Series')}
IMDB = re.compile(r'^tt\d{7,10}$')
PAGE = 100
RECENCY_DAYS = {"movie": 14, "series": 30}


def fetch(url):
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={'Accept': 'application/json', 'User-Agent': 'TeluguTrendingCatalog/1.0 (catalog-only)'})
            with urllib.request.urlopen(req, timeout=30) as res:
                data = res.read(12_000_001)
                if len(data) > 12_000_000:
                    raise ValueError('response too large')
                return json.loads(data)
        except (OSError, ValueError) as exc:
            if attempt == 2:
                raise RuntimeError(f'Could not read {url}: {exc}') from exc
            time.sleep(2 ** attempt)


def valid_date(value, today):
    try:
        return dt.date.fromisoformat(value) <= today
    except (TypeError, ValueError):
        return False


def evidence(payload, kind, source, today, now):
    checked = dt.datetime.fromisoformat(payload['checkedAt'].replace('Z', '+00:00'))
    if checked.tzinfo is None or now - checked > dt.timedelta(hours=48) or checked - now > dt.timedelta(minutes=5):
        raise ValueError(f'Stale or invalid evidence: {source}/{kind}')
    rows = payload['accepted']
    if not isinstance(rows, list) or not rows:
        raise ValueError(f'No accepted evidence: {source}/{kind}')
    out = {}
    for row in rows:
        id_ = row.get('id', '')
        if IMDB.fullmatch(id_) and valid_date(row.get('ottReleaseDate'), today) and row.get('platforms'):
            if row.get('type', kind) == kind:
                out[id_] = dict(row, source=source, type=kind)
    if not out:
        raise ValueError(f'No eligible evidence: {source}/{kind}')
    return out



def activity_date(row, today):
    """Use the Telugu OTT release or a released episode of a verified Telugu season.

    A series-wide latest episode can belong to a season with unknown Telugu audio.
    Only the individual accepted release listing's exact season and provenance qualify.
    """
    dates = []
    if valid_date(row.get('ottReleaseDate'), today):
        dates.append(row['ottReleaseDate'])
    if row.get('type') == 'series':
        source_url = f"https://v3-cinemeta.strem.io/meta/series/{row['id']}.json"
        reported = {n for n in row.get('reportedSeasons', []) if type(n) is int and n > 0}
        for listing in row.get('releaseListings') or []:
            if (type(listing.get('season')) is int and listing['season'] in reported
                    and listing.get('audioEvidence') and listing.get('airDateSource') == source_url
                    and valid_date(listing.get('lastAiredDate'), today)):
                dates.append(listing['lastAiredDate'])
    return max(dates, default='')


def recent_selection(selected, kind, today):
    cutoff = (today - dt.timedelta(days=RECENCY_DAYS[kind]-1)).isoformat()
    return {id_: dict(v, activityDate=activity_date(v['evidence'], today))
            for id_,v in selected.items() if activity_date(v['evidence'], today) >= cutoff}


def chart(payload, kind):
    rows = payload.get('metas')
    if not isinstance(rows, list) or not rows:
        raise ValueError(f'Missing/empty {kind} chart')
    result = []
    for rank, row in enumerate(rows, start=1):
        id_ = row.get('id', '')
        if IMDB.fullmatch(id_) and row.get('type', kind) == kind:
            result.append((id_, rank))
    if not result:
        raise ValueError(f'No IMDb IDs in {kind} chart')
    return result


def select(accepted, overall, provider_charts):
    # The overall India chart has priority. Provider charts are supplementary;
    # preserve their position and round-robin provider rank instead of inventing a unified audience rank.
    selected = {}
    def add(id_, source, rank):
        if id_ not in accepted:
            return
        if id_ not in selected:
            selected[id_] = {'evidence': accepted[id_], 'ranks': {}}
        selected[id_]['ranks'].setdefault(source, rank)
    for id_, rank in overall:
        add(id_, 'IndiaStreams', rank)
    for index in range(max((len(rows) for rows in provider_charts.values()), default=0)):
        for source, rows in provider_charts.items():
            if index < len(rows):
                id_, rank = rows[index]
                add(id_, source, rank)
    return selected


def source_meta(kind, id_, source, name):
    payload = fetch(f'{OWN[source]}/meta/{kind}/{id_}.json')
    meta = payload.get('meta', {})
    if meta.get('id') != id_ or meta.get('type') != kind:
        raise ValueError(f'Metadata identity mismatch: {kind}/{id_}')
    allowed = ('id', 'type', 'name', 'poster', 'background', 'logo', 'description', 'releaseInfo', 'year', 'imdbRating', 'genres', 'runtime', 'posterShape')
    card = {key: meta[key] for key in allowed if meta.get(key) is not None}
    card.setdefault('name', name)
    # Same standard IMDb-backed artwork endpoints used by the existing catalog ecosystem.
    card.setdefault('poster', f'https://images.metahub.space/poster/medium/{id_}/img')
    card.setdefault('background', f'https://images.metahub.space/background/medium/{id_}/img')
    return card


def build(out):
    now = dt.datetime.now(dt.timezone.utc)
    today = now.astimezone(ZoneInfo('Asia/Kolkata')).date()
    reports, generated = {}, {}
    badge_pilot = None
    for kind in KINDS:
        suffix = '' if kind == 'movie' else '/series'
        accepted = {}
        for source, base in OWN.items():
            records = evidence(fetch(f'{base}{suffix}/coverage.json'), kind, source, today, now)
            duplicates = set(records) & set(accepted)
            if duplicates:
                raise ValueError(f'Original/dub conflict: {kind}: {sorted(duplicates)[:5]}')
            accepted.update(records)
        primary = 'trendingmovies' if kind == 'movie' else 'trendingtv'
        overall = chart(fetch(f'{INDIA}/{kind}/{primary}.json'), kind)
        tail = 'movies' if kind == 'movie' else 'shows'
        provider_charts = {}
        for provider in PROVIDERS:
            provider_charts[provider] = chart(fetch(f'{RADAR}/{kind}/streamradar-{provider}-top10-{tail}.json'), kind)
        all_selected = select(accepted, overall, provider_charts)
        if not all_selected:
            raise ValueError(f'No {kind} chart/evidence matches; retain last successful deployment')
        # A legitimate quiet release window may be empty. Publish a valid empty row,
        # rather than falling back to stale old titles or unrelated recommendations.
        selected = recent_selection(all_selected, kind, today)
        def meta(item):
            id_, v = item
            return source_meta(kind, id_, v['evidence']['source'], v['evidence']['name'])
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            cards = list(pool.map(meta, selected.items()))
        if kind == 'movie':
            decorated=[]
            for card in cards:
                card, report = decorate_pilot(card, selected[card['id']]['evidence'], out)
                if report: badge_pilot = report
                decorated.append(card)
            cards=decorated
        generated[kind] = cards
        reports[kind] = {'accepted': len(accepted), 'overall_entries': len(overall), 'provider_entries': {k: len(v) for k,v in provider_charts.items()}, 'matchedBeforeRecency': len(all_selected), 'windowDays': RECENCY_DAYS[kind], 'matched': len(cards), 'items': [{'id': id_, 'name': v['evidence']['name'], 'ottReleaseDate': v['evidence']['ottReleaseDate'], 'activityDate': v['activityDate'], 'platforms': v['evidence']['platforms'], 'catalog': v['evidence']['source'], 'ranks': v['ranks']} for id_,v in selected.items()]}
    render(out, generated, {'checkedAt': now.isoformat(), 'ranking': 'IndiaStreams overall order; supplementary StreamRadar provider-chart order; not a unified measured audience ranking', 'recency': 'Rolling India calendar days: movies 14, series 30; Telugu OTT date or a verified released episode in a listed Telugu season', 'sources': {'audio': OWN, 'overall': INDIA, 'providers': RADAR}, 'catalogs': reports, 'heroBadgePilot': badge_pilot})


def render(out, generated, status):
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    def save(path, data):
        p = out / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':'))+'\n', encoding='utf-8')
    manifest = {'id': 'org.josemsd7.india.telugu.trending', 'version': '1.0.0', 'name': 'India Trending — Telugu Audio', 'description': 'Recent Indian OTT discovery: trending movies released in the last 14 days; series OTT or verified Telugu season episode activity in the last 30 days. Catalog only; no streams.', 'resources': ['catalog'], 'types': list(KINDS), 'idPrefixes': ['tt'], 'catalogs': [{'type': k, 'id': NAMES[k][0], 'name': NAMES[k][1], 'extra': [{'name': 'skip', 'isRequired': False}]} for k in KINDS]}
    save('manifest.json', manifest)
    save('status.json', status)
    for kind, cards in generated.items():
        route = f'catalog/{kind}/{NAMES[kind][0]}'
        save(route+'.json', {'metas': cards[:PAGE]})
        for offset in set(range(0, len(cards)+PAGE, PAGE)) | {len(cards)}:
            save(f'{route}/skip={offset}.json', {'metas': cards[offset:offset+PAGE]})
    (out / '.nojekyll').touch()
    (out / 'index.html').write_text('<!doctype html><meta charset="utf-8"><title>India Trending — Telugu Audio</title><h1>India Trending — Telugu Audio</h1><p>Two catalog-only rows: trending Telugu OTT movies in the last 14 days and series activity in the last 30 days (India calendar). <a href="manifest.json">Manifest</a> · <a href="status.json">Sources and freshness</a></p>', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', default='public')
    build(parser.parse_args().out)
