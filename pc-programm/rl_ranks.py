"""zKeven. Ranks: schaetzt die Rocket-League-MMR nach jedem Match.

Liest nur die offizielle Rocket League Stats API (lokal auf diesem PC)
und schreibt ranks.json ueber die offizielle GitHub-Schnittstelle.
Kein Tracker, kein Scraping. Braucht nur Python 3.9 oder neuer.

Starten:      python rl_ranks.py
Korrigieren:  python rl_ranks.py setze 2v2 1834 "Grand Champion III" "Division III"
Pruefen:      python rl_ranks.py test
"""
import base64
import datetime as dt
import json
import socket
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HIER = Path(__file__).resolve().parent
EINSTELLUNGEN = HIER / "einstellungen.json"
TOKEN = HIER / "token.txt"
OFFEN = HIER / "offen.json"   # Aenderungen, die noch nicht hochgeladen werden konnten
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli",
          "August", "September", "Oktober", "November", "Dezember"]


def log(text):
    print(time.strftime("%H:%M:%S"), text, flush=True)


def lade_einstellungen():
    e = json.loads(EINSTELLUNGEN.read_text(encoding="utf-8"))
    e["playlists"] = {int(k): v for k, v in e["playlists"].items()}
    e["karriere_playlists"] = {int(k) for k in e.get("karriere_playlists", [])}
    return e


def jetzt():
    return dt.datetime.now().astimezone().replace(microsecond=0)


def datum_de(t):
    return f"{t.day}. {MONATE[t.month - 1]} {t.year}"


# ---------------- GitHub (offizielle REST-API) ----------------

class GitHub:
    def __init__(self, e):
        self.url = f"{e.get('api', 'https://api.github.com')}/repos/{e['repo']}/contents/{e.get('datei', 'ranks.json')}"
        self.zweig = e.get("zweig", "main")
        token = TOKEN.read_text(encoding="utf-8").strip() if TOKEN.exists() else ""
        if not token or token.startswith("HIER"):
            raise SystemExit("token.txt fehlt oder ist leer. Siehe ANLEITUNG.txt, Schritt 3.")
        self.kopf = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                     "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "zkeven-ranks"}

    def _rufe(self, methode, url, daten=None):
        body = json.dumps(daten).encode() if daten is not None else None
        req = urllib.request.Request(url, data=body, method=methode, headers=self.kopf)
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode())

    def lesen(self):
        j = self._rufe("GET", f"{self.url}?ref={self.zweig}")
        return json.loads(base64.b64decode(j["content"]).decode("utf-8")), j["sha"]

    def schreiben(self, daten, sha, nachricht):
        text = json.dumps(daten, ensure_ascii=False, indent=2) + "\n"
        self._rufe("PUT", self.url, {"message": nachricht, "sha": sha, "branch": self.zweig,
                                    "content": base64.b64encode(text.encode("utf-8")).decode()})


def anwenden(daten, aenderung, e):
    """Wendet eine Aenderung auf ranks.json an. Gibt eine kurze Beschreibung zurueck."""
    modi, t = daten.setdefault("modes", {}), aenderung["zeit"]
    if aenderung["art"] == "match":
        teil = []
        modus = aenderung.get("modus")
        if modus and modus in modi and isinstance(modi[modus].get("mmr"), (int, float)):
            m = modi[modus]
            alt = m["mmr"]
            m["mmr"] = int(alt + (e["schritt"] if aenderung["sieg"] else -e["schritt"]))
            if isinstance(m.get("matches"), int):
                m["matches"] += 1
            daten["source"] = (f"Quelle: Rocket League Tracker, von Hand geprüft am {daten.get('geprueftAm', 'unbekannt')}. "
                               "Seitdem nach jedem Match geschätzt.")
            teil.append(f"{modus} {alt} → {m['mmr']}")
        k = daten.get("career")
        if aenderung.get("karriere") and isinstance(k, dict):
            for feld, wert in aenderung["karriere"].items():
                if isinstance(k.get(feld), int):
                    k[feld] += wert
            teil.append("Karriere +" + ", ".join(f"{v} {f}" for f, v in aenderung["karriere"].items() if v))
        if not teil:
            return None
        daten["updatedAt"] = t
        return "; ".join(teil)
    if aenderung["art"] == "setze":
        modus = aenderung["modus"]
        if modus not in modi:
            raise SystemExit(f"Unbekannter Modus {modus}. Möglich: {', '.join(modi)}")
        m = modi[modus]
        alt = m.get("mmr")
        m["mmr"] = aenderung["mmr"]
        if aenderung.get("rank"):
            m["rank"] = aenderung["rank"]
        if aenderung.get("div") is not None:
            m["div"] = aenderung["div"]
        if isinstance(m.get("peak"), int) and m["mmr"] > m["peak"]:
            m["peak"] = m["mmr"]
        daten["geprueftAm"] = datum_de(dt.datetime.fromisoformat(t))
        daten["source"] = f"Quelle: Rocket League Tracker, von Hand geprüft am {daten['geprueftAm']}."
        daten["updatedAt"] = t
        return f"{modus} von Hand: {alt} → {m['mmr']}"


def hochladen(gh, e, neue=None):
    """Laedt offene Aenderungen hoch. Bei Fehlern bleiben sie in offen.json."""
    offen = json.loads(OFFEN.read_text(encoding="utf-8")) if OFFEN.exists() else []
    if neue:
        offen.append(neue)
    if not offen:
        return True
    for versuch in range(3):
        try:
            daten, sha = gh.lesen()      # immer frisch: so zaehlen Korrekturen auf GitHub mit
            texte = [x for x in (anwenden(daten, a, e) for a in offen) if x]
            if texte:
                gh.schreiben(daten, sha, "Rocket League: " + "; ".join(texte))
                for x in texte:
                    log("Hochgeladen: " + x)
            OFFEN.unlink(missing_ok=True)
            return True
        except urllib.error.HTTPError as f:
            if f.code in (409, 422) and versuch < 2:
                continue  # Datei hat sich gerade geaendert, neu lesen
            grund = {401: "Token ungültig oder abgelaufen", 403: "Token darf nicht schreiben",
                     404: "Repo oder Datei nicht gefunden (Token-Rechte prüfen)"}.get(f.code, f"HTTP {f.code}")
            log(f"GitHub: {grund}. Ich versuche es später nochmal.")
            break
        except (urllib.error.URLError, TimeoutError, OSError) as f:
            log(f"Kein Internet oder GitHub nicht erreichbar ({f}). Ich versuche es später nochmal.")
            break
    OFFEN.write_text(json.dumps(offen, ensure_ascii=False, indent=1), encoding="utf-8")
    return False


# ---------------- Rocket League Stats API (offiziell, lokal) ----------------

def nachrichten(sock):
    """Liest JSON-Nachrichten aus dem TCP-Strom, egal wie sie zerteilt ankommen."""
    dec, puffer = json.JSONDecoder(), ""
    while True:
        stueck = sock.recv(65536)
        if not stueck:
            return
        puffer += stueck.decode("utf-8", errors="replace")
        while True:
            puffer = puffer.lstrip(" \r\n\t\x00")
            if not puffer:
                break
            try:
                obj, ende = dec.raw_decode(puffer)
            except json.JSONDecodeError:
                if len(puffer) > 5_000_000:
                    puffer = ""
                break
            puffer = puffer[ende:]
            if isinstance(obj, dict):
                daten = obj.get("Data")
                if isinstance(daten, str):
                    try:
                        daten = json.loads(daten)
                    except json.JSONDecodeError:
                        daten = {}
                yield obj.get("Event"), daten if isinstance(daten, dict) else {}


class Spiel:
    """Merkt sich pro Match die Playlist, zKevens Team und seine Werte."""

    def __init__(self, e):
        self.e = e
        self.namen = {n.lower() for n in e["spielername"]}
        self.matches = {}

    def ich(self, spieler):
        for s in spieler or []:
            if str(s.get("Name", "")).lower() in self.namen:
                return s
        return None

    def verarbeite(self, ereignis, d):
        guid = d.get("MatchGuid") or ""
        if ereignis == "UpdateState" and guid:
            m = self.matches.setdefault(guid, {})
            spiel = d.get("Game") or {}
            if isinstance(spiel.get("PlaylistId"), int):
                m["playlist"] = spiel["PlaylistId"]
            s = self.ich(d.get("Players"))
            if s:
                m["team"] = s.get("TeamNum")
                m["werte"] = {k: s.get(k, 0) for k in ("Goals", "Saves", "Assists")}
        elif ereignis == "MatchEnded" and guid:
            return self.ende(guid, d.get("WinnerTeamNum"))
        elif ereignis == "MatchDestroyed" and guid:
            m = self.matches.pop(guid, None)
            if m and not m.get("fertig"):
                log("Match verlassen, bevor es zu Ende war. Ich ändere nichts. "
                    "Falls es eine Ranked-Niederlage war, bitte später von Hand korrigieren.")
        return None

    def ende(self, guid, sieger):
        m = self.matches.setdefault(guid, {})
        if m.get("fertig"):
            return None
        m["fertig"] = True
        pl, team = m.get("playlist"), m.get("team")
        if pl is None or team is None or not isinstance(sieger, int):
            log(f"Match zu Ende, aber Playlist ({pl}) oder Team ({team}) unbekannt. Ich ändere nichts. "
                "Ist PacketSendRate in TAStatsAPI.ini größer als 0?")
            return None
        sieg = sieger == team
        modus = self.e["playlists"].get(pl)
        karriere = None
        if pl in self.e["karriere_playlists"] or modus:
            w = m.get("werte", {})
            karriere = {"wins": int(sieg), "goals": int(w.get("Goals", 0)),
                        "saves": int(w.get("Saves", 0)), "assists": int(w.get("Assists", 0))}
        log(f"Match zu Ende: Playlist {pl}{' (' + modus + ')' if modus else ' (nicht gewertet)'}, "
            f"{'gewonnen' if sieg else 'verloren'}.")
        if not modus and not karriere:
            return None
        return {"art": "match", "modus": modus, "sieg": sieg, "karriere": karriere,
                "zeit": jetzt().isoformat()}


def lauf():
    e = lade_einstellungen()
    gh = GitHub(e)
    spiel = Spiel(e)
    log(f"Läuft. Warte auf Rocket League (Port {e['port']}). Fenster offen lassen.")
    hochladen(gh, e)
    letzter_versuch = time.time()
    while True:
        try:
            with socket.create_connection(("127.0.0.1", e["port"]), timeout=5) as sock:
                sock.settimeout(60)
                log("Mit Rocket League verbunden.")
                try:
                    for ereignis, d in nachrichten(sock):
                        neu = spiel.verarbeite(ereignis, d)
                        if neu:
                            hochladen(gh, e, neu)
                        if OFFEN.exists() and time.time() - letzter_versuch > 300:
                            letzter_versuch = time.time()
                            hochladen(gh, e)
                except socket.timeout:
                    pass  # kein Match gerade, Verbindung neu aufbauen
                log("Verbindung zu Rocket League beendet.")
        except (ConnectionRefusedError, socket.timeout, OSError):
            pass  # Spiel laeuft nicht
        if OFFEN.exists() and time.time() - letzter_versuch > 300:
            letzter_versuch = time.time()
            hochladen(gh, e)
        time.sleep(5)


def setze(args):
    if len(args) < 2:
        raise SystemExit('So geht es: python rl_ranks.py setze 2v2 1834 "Grand Champion III" "Division III"')
    e = lade_einstellungen()
    if args[0] not in set(e["playlists"].values()):
        raise SystemExit(f"Unbekannter Modus {args[0]}. Möglich: {', '.join(e['playlists'].values())}")
    try:
        mmr = int(args[1])
    except ValueError:
        raise SystemExit(f"{args[1]} ist keine Zahl.")
    a = {"art": "setze", "modus": args[0], "mmr": mmr, "rank": args[2] if len(args) > 2 else None,
         "div": args[3] if len(args) > 3 else None, "zeit": jetzt().isoformat()}
    if not hochladen(GitHub(e), e, a):
        print("Noch nicht hochgeladen. Wird beim nächsten Start nachgeholt.")


def test():
    e = lade_einstellungen()
    gh = GitHub(e)
    try:
        daten, _ = gh.lesen()
        print("GitHub OK. Aktuelle Werte:", ", ".join(f"{k} {v.get('mmr')}" for k, v in daten["modes"].items()))
    except Exception as f:
        print("GitHub geht nicht:", f)
    try:
        socket.create_connection(("127.0.0.1", e["port"]), timeout=3).close()
        print("Rocket League Stats API erreichbar.")
    except OSError:
        print("Rocket League Stats API nicht erreichbar (Spiel aus oder nicht eingerichtet).")


if __name__ == "__main__":
    for strom in (sys.stdout, sys.stderr):
        try:
            strom.reconfigure(errors="replace")
        except Exception:
            pass
    befehl = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        if befehl == "setze":
            setze(sys.argv[2:])
        elif befehl == "test":
            test()
        else:
            lauf()
    except KeyboardInterrupt:
        log("Beendet.")
