"""Holt den Valorant-Rank über die HenrikDev-API und schreibt valorant.json.

Der Schlüssel kommt aus dem GitHub-Secret HENRIK_KEY und steht nie in einer Datei.
Geschrieben wird nur, wenn sich Rank oder RR geändert haben.
"""
import datetime, json, os, sys, urllib.error, urllib.parse, urllib.request

FILE = 'valorant.json'
BASE = os.environ.get('HENRIK_BASE', 'https://api.henrikdev.xyz')
MANUAL = os.environ.get('GITHUB_EVENT_NAME') == 'workflow_dispatch'


def stop(text):
    """Alte Werte bleiben stehen. Rot wird der Lauf nur, wenn ihn jemand von Hand startet."""
    print(f'::{"error" if MANUAL else "warning"}::{text}')
    sys.exit(1 if MANUAL else 0)


def main():
    key = os.environ.get('HENRIK_KEY', '').strip()
    if not key:
        stop('Das Secret HENRIK_KEY fehlt noch.')
    q = lambda name: urllib.parse.quote(os.environ[name], safe='')
    url = f"{BASE}/valorant/v3/mmr/{q('RIOT_REGION')}/pc/{q('RIOT_NAME')}/{q('RIOT_TAG')}"
    req = urllib.request.Request(url, headers={'Authorization': key, 'Accept': 'application/json', 'User-Agent': 'zkeven-ranks'})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            data = json.load(r)['data']
    except urllib.error.HTTPError as e:
        why = {401: 'Schlüssel fehlt', 403: 'Schlüssel ungültig', 404: 'Account, Region oder Rank nicht gefunden', 429: 'zu viele Abfragen'}
        stop(f'API antwortet mit {e.code}: {why.get(e.code, "Fehler beim Anbieter")}')
    except (OSError, ValueError, KeyError, TypeError) as e:
        stop(f'Keine brauchbare Antwort: {type(e).__name__}')
    try:
        cur = data['current']
        new = {'rank': cur['tier']['name'], 'rr': cur['rr']}
        peak = (data.get('peak') or {}).get('tier') or {}
        new['peak'] = peak.get('name')
        new['last'] = cur.get('last_change')
        assert isinstance(new['rank'], str) and 0 < len(new['rank']) < 30
        assert type(new['rr']) is int and 0 <= new['rr'] < 5000
        assert new['peak'] is None or isinstance(new['peak'], str) and len(new['peak']) < 30
        if type(new['last']) is not int or abs(new['last']) > 200:
            new['last'] = None
    except (KeyError, TypeError, AttributeError, AssertionError):
        stop('Die Antwort der API sieht anders aus als erwartet.')
    try:
        with open(FILE, encoding='utf-8') as f:
            old = json.load(f)
    except (OSError, ValueError):
        old = {}
    if all(old.get(k) == v for k, v in new.items()):
        print('Unverändert:', new)
        return
    new['updatedAt'] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    with open(FILE, 'w', encoding='utf-8') as f:
        json.dump(new, f, indent=2, ensure_ascii=False)
        f.write('\n')
    print('Neu:', new)


main()
