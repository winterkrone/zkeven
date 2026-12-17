#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RL MMR-Leser
============

Liest die echte Rocket-League-MMR aus der Log-Datei des Spiels (Launch.log).

Bei jedem Suchstart schreibt Rocket League den Wert für die gesuchte Playlist ins Log.
Dieses Programm übernimmt NUR diese bestätigten Werte. Es schätzt nichts und rechnet
nichts dazu. Die Werte landen in mmr_bestaetigt.json und werden, wenn eingerichtet,
für die Website auf GitHub hochgeladen (eigener Branch, nur Werte des eingetragenen Kontos).

Befehle:
  py rl_mmr_leser.py                         live mitlesen (Fenster offen lassen)
  py rl_mmr_leser.py --einmal                alle Logs einmal lesen, Tabelle zeigen, Ende
  py rl_mmr_leser.py zuordnen 34 heatseeker  Playlist-Nummer einem Modus zuordnen
  py rl_mmr_leser.py --ordner "C:\\...\\Logs"  anderen Log-Ordner verwenden
  py rl_mmr_leser.py --ohne-upload           nichts hochladen
  py rl_mmr_leser.py --still                 unsichtbar im Hintergrund (Autostart), Ausgabe in protokoll.txt
  py rl_mmr_leser.py --stoppen               Hintergrund-Programm beenden
"""

import base64
import glob
import json
import math
import os
import re
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

ORDNER = os.path.dirname(os.path.abspath(__file__))
EINSTELLUNGEN = os.path.join(ORDNER, "einstellungen.json")
AUSGABE = os.path.join(ORDNER, "mmr_bestaetigt.json")
TOKEN_TXT = os.path.join(ORDNER, "token.txt")
TOKEN_DAT = os.path.join(ORDNER, "token.dat")
GITHUB_API = os.environ.get("RL_GITHUB_API", "https://api.github.com")
PROTOKOLL = os.path.join(ORDNER, "protokoll.txt")
SPERR_PORT = 47231  # nur lokal: sorgt dafür, dass das Programm nur einmal läuft
STOPP = threading.Event()

STANDARD = {
    "konto_name": "",
    "github": {"repo": "", "branch": "mmr-daten", "datei": "mmr_bestaetigt.json"},
    "modi": ["1v1", "2v2", "3v3", "hoops", "rumble", "dropshot", "snowday", "heatseeker"],
    "playlists": {
        "10": "1v1",
        "11": "2v2",
        "13": "3v3",
        "27": "hoops",
        "28": "rumble",
        "29": "dropshot",
        "30": "snowday",
    },
    "ignorieren": [1, 2, 3, 4, 6, 8, 9],
}

NAMEN = {
    "1v1": "Duel 1v1", "2v2": "Doubles 2v2", "3v3": "Standard 3v3", "hoops": "Hoops",
    "rumble": "Rumble", "dropshot": "Dropshot", "snowday": "Snowday", "heatseeker": "Heatseeker",
}

# Zeilen, die Rocket League beim Suchstart schreibt
ZEILE_KONTO = re.compile(r"HandleLocalPlayerLoginStatusChanged PlayerName=(.*?) PlayerID=\S+ "
                         r"LoginStatus=LS_LoggedIn IsPrimary=True")
ZEILE_WERT = re.compile(r"Matchmaking: Pre-divide PartyLeaderMMR: (-?\d+(?:\.\d+)?)")
ZEILE_START = re.compile(r"Matchmaking: StartMatchmaking at (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) "
                         r".*? for playlists ([\d, ]+)")
ZEILE_ENDE = re.compile(r"PreferredPlaylists\.Length=\((\d+)\) Party\.GetOrderedPartyMemberIDs\(\)\.Length=\((\d+)\)")


def log(text):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {text}", flush=True)


def json_laden(pfad, standard):
    try:
        with open(pfad, encoding="utf-8-sig") as f:
            return json.load(f)
    except FileNotFoundError:
        return standard
    except json.JSONDecodeError as e:
        raise SystemExit(f"{os.path.basename(pfad)} ist kaputt (Zeile {e.lineno}). Bitte prüfen.")


def json_speichern(pfad, daten):
    tmp = pfad + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(daten, f, ensure_ascii=False, indent=2)
    os.replace(tmp, pfad)


def einstellungen_laden():
    e = json_laden(EINSTELLUNGEN, None)
    if e is None:
        json_speichern(EINSTELLUNGEN, STANDARD)
        e = json.loads(json.dumps(STANDARD))
    for k, v in STANDARD.items():
        e.setdefault(k, v)
    return e


def dokumente_ordner():
    """Echter Dokumente-Ordner unter Windows (auch wenn er zu OneDrive umgeleitet ist)."""
    if os.name == "nt":
        try:
            import ctypes
            puffer = ctypes.create_unicode_buffer(260)
            if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, puffer) == 0:
                return puffer.value
        except Exception:
            pass
    return os.path.join(os.path.expanduser("~"), "Documents")


def log_ordner_finden(argument=None):
    kandidaten = [argument] if argument else [
        os.path.join(dokumente_ordner(), "My Games", "Rocket League", "TAGame", "Logs"),
        os.path.join(os.path.expanduser("~"), "Documents", "My Games", "Rocket League", "TAGame", "Logs"),
        os.path.join(os.path.expanduser("~"), "OneDrive", "Documents", "My Games", "Rocket League", "TAGame", "Logs"),
        os.path.join(os.path.expanduser("~"), "OneDrive", "Dokumente", "My Games", "Rocket League", "TAGame", "Logs"),
    ]
    for k in kandidaten:
        if k and os.path.isdir(k):
            return k
    raise SystemExit("Log-Ordner von Rocket League nicht gefunden. Mit --ordner \"Pfad\" angeben.")


# ---------------------------------------------------------------- Auswertung

class Auswerter:
    """Baut aus den Log-Zeilen eines Suchstarts einen bestätigten Wert zusammen."""

    def __init__(self):
        self.konto = None
        self.offen = None

    def zeile(self, text):
        """Gibt ein Ergebnis zurück, wenn ein Suchstart komplett ist, sonst None."""
        if "LoginStatusChanged" in text:
            m = ZEILE_KONTO.search(text)
            if m:
                self.konto = m.group(1)
            return None
        if "Matchmaking:" not in text and "PreferredPlaylists" not in text:
            return None
        m = ZEILE_WERT.search(text)
        if m:
            self.offen = {"mu": float(m.group(1))}
            return None
        if self.offen is None:
            return None
        m = ZEILE_START.search(text)
        if m:
            self.offen["zeit"] = m.group(1)
            self.offen["playlists"] = [int(x) for x in re.split(r"[,\s]+", m.group(2).strip()) if x]
            return None
        m = ZEILE_ENDE.search(text)
        if m and "zeit" in self.offen:
            o, self.offen = self.offen, None
            ergebnis = {
                "zeit": datetime.strptime(o["zeit"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc),
                "playlists": o["playlists"],
                "party": int(m.group(2)),
                "konto": self.konto,
            }
            if len(o["playlists"]) != 1 or int(m.group(1)) != 1:
                ergebnis["fehler"] = "mehrere Playlists gleichzeitig gesucht"
            elif not (o["mu"] > 0 and math.isfinite(o["mu"])):
                ergebnis["fehler"] = "kein gültiger Wert"
            else:
                ergebnis["playlist"] = o["playlists"][0]
                ergebnis["mmr_genau"] = round(o["mu"] * 20 + 100, 1)
            return ergebnis
        return None


# ---------------------------------------------------------------- Speicher

class Speicher:
    def __init__(self, e):
        self.e = e
        alt = json_laden(AUSGABE, {})
        # intern nach Playlist-Nummer gespeichert, damit spätere Zuordnungen rückwirkend gelten
        self.werte = {str(k): v for k, v in (alt.get("_nach_playlist") or {}).items()}
        self.konto = alt.get("konto")
        self.geaendert = False

    def uebernehmen(self, erg):
        """Gibt True zurück, wenn der Wert neu ist."""
        pl = str(erg["playlist"])
        zeit = erg["zeit"].strftime("%Y-%m-%dT%H:%M:%SZ")
        alt = self.werte.get(pl)
        if alt and alt["bestaetigt_am"] >= zeit:
            return False
        self.werte[pl] = {"mmr_genau": erg["mmr_genau"], "bestaetigt_am": zeit, "party": erg["party"],
                          "konto": erg["konto"]}
        self.konto = erg["konto"] or self.konto
        self.geaendert = True
        return True

    def modus_von(self, playlist):
        return self.e["playlists"].get(str(playlist))

    def ausgabe(self):
        modi = {m: None for m in self.e["modi"]}
        unbekannt = {}
        for pl, w in self.werte.items():
            modus = self.modus_von(pl)
            eintrag = {
                "playlist": int(pl),
                "mmr": int(math.floor(w["mmr_genau"] + 0.5)),
                "mmr_genau": w["mmr_genau"],
                "bestaetigt_am": w["bestaetigt_am"],
                "party": w["party"],
            }
            if modus:
                eintrag["name"] = NAMEN.get(modus, modus)
                modi[modus] = eintrag
            else:
                unbekannt[pl] = eintrag
        return {
            "format": 1,
            "quelle": "Launch.log (Rocket League), nur bestätigte Werte beim Suchstart",
            "konto": self.konto,
            "aktualisiert": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "modi": modi,
            "unbekannte_playlists": unbekannt,
            "_nach_playlist": self.werte,
        }

    def speichern(self):
        if self.geaendert:
            json_speichern(AUSGABE, self.ausgabe())
            self.geaendert = False

    def oeffentlich(self):
        """Nur das, was auf die Website darf: Werte des eingetragenen Kontos, keine IDs, keine Party-Infos."""
        name = self.e.get("konto_name", "").strip().lower()
        modi = {m: None for m in self.e["modi"]}
        for pl, w in self.werte.items():
            modus = self.modus_von(pl)
            if not modus or (w.get("konto") or "").strip().lower() != name:
                continue
            modi[modus] = {
                "name": NAMEN.get(modus, modus),
                "mmr": int(math.floor(w["mmr_genau"] + 0.5)),
                "mmr_genau": w["mmr_genau"],
                "bestaetigt_am": w["bestaetigt_am"],
            }
        zeiten = [v["bestaetigt_am"] for v in modi.values() if v]
        return {
            "format": 1,
            "quelle": "Rocket League Launch.log, nur bestätigte Werte beim Suchstart",
            "spieler": self.e.get("konto_name", ""),
            "zuletzt_bestaetigt": max(zeiten) if zeiten else None,
            "modi": modi,
        }


# ---------------------------------------------------------------- GitHub-Upload

def _dpapi(daten, verschluesseln):
    """Windows-Datenschutz (DPAPI): nur dieses Windows-Konto kann den Token wieder lesen."""
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    puffer = ctypes.create_string_buffer(daten, len(daten))
    rein, raus = BLOB(len(daten), ctypes.cast(puffer, ctypes.POINTER(ctypes.c_char))), BLOB()
    crypt32, kernel32 = ctypes.windll.crypt32, ctypes.windll.kernel32
    funktion = crypt32.CryptProtectData if verschluesseln else crypt32.CryptUnprotectData
    if not funktion(ctypes.byref(rein), None, None, None, None, 0x1, ctypes.byref(raus)):
        raise OSError("Windows-Datenschutz fehlgeschlagen")
    try:
        return ctypes.string_at(raus.pbData, raus.cbData)
    finally:
        kernel32.LocalFree(raus.pbData)


def token_laden():
    """token.txt wird beim ersten Start verschlüsselt (token.dat) und danach gelöscht."""
    if os.name == "nt":
        if os.path.exists(TOKEN_TXT):
            klar = open(TOKEN_TXT, encoding="utf-8-sig").read().strip()
            if klar:
                with open(TOKEN_DAT, "wb") as f:
                    f.write(_dpapi(klar.encode(), True))
                os.remove(TOKEN_TXT)
                log("GitHub-Token verschlüsselt gespeichert (token.dat), token.txt gelöscht.")
        if os.path.exists(TOKEN_DAT):
            with open(TOKEN_DAT, "rb") as f:
                return _dpapi(f.read(), False).decode()
        return None
    if os.path.exists(TOKEN_TXT):  # nur zum Testen außerhalb von Windows
        return open(TOKEN_TXT, encoding="utf-8-sig").read().strip() or None
    return None


class Uploader:
    def __init__(self, e, speicher):
        self.e, self.speicher = e, speicher
        self.gh = e["github"]
        self.token = None
        self.grund = None
        self.zuletzt = None      # Inhalt des letzten erfolgreichen Uploads
        self.naechster = 0.0     # frühester nächster Versuch
        self.branch_ok = False

    def bereit(self):
        if not self.e.get("konto_name", "").strip():
            self.grund = "konto_name in einstellungen.json ist leer"
        elif not self.gh.get("repo"):
            self.grund = "github.repo in einstellungen.json ist leer"
        else:
            try:
                self.token = token_laden()
            except OSError as f:
                self.grund = f"Token nicht lesbar ({f})"
                return False
            self.grund = None if self.token else "kein GitHub-Token (token.txt anlegen, siehe ANLEITUNG)"
        return self.grund is None

    def _anfrage(self, methode, pfad, daten=None):
        url = f"{GITHUB_API}/repos/{self.gh['repo']}{pfad}"
        req = urllib.request.Request(url, method=methode, data=json.dumps(daten).encode() if daten else None)
        req.add_header("Authorization", f"Bearer {self.token}")
        req.add_header("Accept", "application/vnd.github+json")
        req.add_header("X-GitHub-Api-Version", "2022-11-28")
        req.add_header("User-Agent", "rl-mmr-leser")
        if daten:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as f:
            try:
                return f.code, json.loads(f.read() or b"{}")
            except ValueError:
                return f.code, {}

    def _branch(self):
        status, _ = self._anfrage("GET", f"/branches/{self.gh['branch']}")
        if status == 200:
            return
        if status != 404:
            raise RuntimeError(self._fehlertext(status))
        status, repo = self._anfrage("GET", "")
        if status != 200:
            raise RuntimeError(self._fehlertext(status))
        status, ref = self._anfrage("GET", f"/git/ref/heads/{repo['default_branch']}")
        if status != 200:
            raise RuntimeError(self._fehlertext(status))
        status, _ = self._anfrage("POST", "/git/refs", {"ref": f"refs/heads/{self.gh['branch']}",
                                                         "sha": ref["object"]["sha"]})
        if status not in (200, 201):
            raise RuntimeError(self._fehlertext(status))
        log(f"GitHub-Branch '{self.gh['branch']}' angelegt.")

    @staticmethod
    def _fehlertext(status):
        return {401: "Token ungültig oder abgelaufen", 403: "Token darf nicht schreiben",
                404: "Repo nicht gefunden (Token-Rechte prüfen)"}.get(status, f"GitHub antwortet {status}")

    def schritt(self):
        """Lädt hoch, wenn sich die öffentlichen Werte geändert haben."""
        if self.token is None or time.time() < self.naechster:
            return
        daten = self.speicher.oeffentlich()
        if daten == self.zuletzt:
            return
        try:
            if not self.branch_ok:
                self._branch()
                self.branch_ok = True
            pfad = f"/contents/{self.gh['datei']}"
            status, alt = self._anfrage("GET", f"{pfad}?ref={self.gh['branch']}")
            if status == 200 and alt.get("content"):
                try:
                    if json.loads(base64.b64decode(alt["content"])) == daten:
                        self.zuletzt = daten  # schon aktuell
                        return
                except ValueError:
                    pass
            elif status not in (200, 404):
                raise RuntimeError(self._fehlertext(status))
            inhalt = json.dumps(daten, ensure_ascii=False, indent=2).encode("utf-8")
            body = {"message": "Bestätigte MMR", "branch": self.gh["branch"],
                    "content": base64.b64encode(inhalt).decode()}
            if status == 200 and alt.get("sha"):
                body["sha"] = alt["sha"]
            status, antwort = self._anfrage("PUT", pfad, body)
            if status == 409 or status == 422:
                self.naechster = time.time() + 5  # Datei hat sich gerade geändert: gleich nochmal
                return
            if status not in (200, 201):
                raise RuntimeError(self._fehlertext(status))
            self.zuletzt = daten
            log("Website-Daten auf GitHub aktualisiert.")
        except (RuntimeError, urllib.error.URLError, OSError, KeyError) as f:
            log(f"Upload fehlgeschlagen: {f}. Neuer Versuch in 1 Minute.")
            self.naechster = time.time() + 60


# ---------------------------------------------------------------- Lesen

GESEHENE_KONTEN = set()


def melden(erg, speicher, e, leise=False):
    if erg is None:
        return
    if erg.get("konto"):
        GESEHENE_KONTEN.add(erg["konto"])
    name = e.get("konto_name", "").strip()
    if name and (erg["konto"] or "").strip().lower() != name.lower():
        if not leise:
            log(f"Suche von Konto \"{erg['konto'] or 'unbekannt'}\" übersprungen. "
                f"In einstellungen.json steht \"{name}\" (muss genau gleich geschrieben sein).")
        return  # anderes Konto eingeloggt
    lokal = erg["zeit"].astimezone().strftime("%d.%m. %H:%M")
    if "fehler" in erg:
        if not leise:
            log(f"Suche {lokal}: {erg['fehler']}, kein eindeutiger Wert.")
        return
    pl = erg["playlist"]
    if pl in e["ignorieren"]:
        return  # Casual, Training usw.
    neu = speicher.uebernehmen(erg)
    if not neu or leise:
        return
    modus = speicher.modus_von(pl)
    party = f", Party {erg['party']}" if erg["party"] > 1 else ""
    if modus:
        log(f"{NAMEN.get(modus, modus)}: {erg['mmr_genau']} MMR bestätigt (Suche {lokal}{party})")
    else:
        log(f"Unbekannte Playlist {pl}: {erg['mmr_genau']} MMR (Suche {lokal}{party}).")
        log(f"  Wenn das Ranked Heatseeker war:  py rl_mmr_leser.py zuordnen {pl} heatseeker")
        log(f"  War es Casual oder ein Event:   py rl_mmr_leser.py zuordnen {pl} ignorieren")


def datei_lesen(pfad, speicher, e, leise):
    a = Auswerter()
    with open(pfad, encoding="latin-1", errors="replace") as f:
        for z in f:
            melden(a.zeile(z), speicher, e, leise)


class LiveLeser:
    """Liest neue Zeilen aus Launch.log. Erkennt, wenn das Spiel eine neue Log-Datei anfängt."""

    def __init__(self, pfad, speicher, e):
        self.pfad, self.speicher, self.e = pfad, speicher, e
        self.pos, self.kopf, self.rest = 0, None, ""
        self.auswerter = Auswerter()

    def _kopf(self):
        try:
            with open(self.pfad, "rb") as f:
                return f.readline(200)
        except OSError:
            return None

    def schritt(self):
        try:
            groesse = os.path.getsize(self.pfad)
        except OSError:
            return
        kopf = self._kopf()
        if kopf != self.kopf or groesse < self.pos:  # neue Log-Datei (Spiel neu gestartet)
            self.kopf, self.pos, self.rest = kopf, 0, ""
            self.auswerter = Auswerter()
        if groesse == self.pos:
            return
        with open(self.pfad, "rb") as f:
            f.seek(self.pos)
            daten = f.read(8 * 1024 * 1024)
            self.pos = f.tell()
        text = self.rest + daten.decode("latin-1")
        zeilen = text.split("\n")
        self.rest = zeilen.pop()  # letzte Zeile evtl. noch unvollständig
        for z in zeilen:
            melden(self.auswerter.zeile(z), self.speicher, self.e)
        self.speicher.speichern()


def tabelle(speicher):
    aus = speicher.ausgabe()
    print()
    print(f"Konto: {aus['konto'] or 'unbekannt'}")
    name = speicher.e.get("konto_name", "").strip()
    andere = sorted(k for k in GESEHENE_KONTEN if k.strip().lower() != name.lower())
    if name and andere:
        print(f"  Achtung: Im Log stehen Suchen von {', '.join(repr(k) for k in andere)},")
        print(f"  eingetragen ist aber {name!r}. Diese Suchen werden nicht gezählt.")
    for modus, w in aus["modi"].items():
        name = NAMEN.get(modus, modus)
        if w:
            zeit = datetime.strptime(w["bestaetigt_am"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).astimezone()
            print(f"  {name:<14} {w['mmr']:>5} MMR   bestätigt {zeit:%d.%m. %H:%M}")
        else:
            print(f"  {name:<14}     –        noch kein bestätigter Wert")
    for pl, w in aus["unbekannte_playlists"].items():
        print(f"  Playlist {pl:<5} {w['mmr']:>5} MMR   (noch keinem Modus zugeordnet)")
    print()


def befehl_zuordnen(e, args):
    if len(args) != 2 or not args[0].isdigit():
        raise SystemExit("So geht's:  py rl_mmr_leser.py zuordnen 34 heatseeker")
    pl, modus = args[0], args[1].lower()
    if modus == "ignorieren":
        e["playlists"].pop(pl, None)
        if int(pl) not in e["ignorieren"]:
            e["ignorieren"].append(int(pl))
    else:
        if modus not in e["modi"]:
            e["modi"].append(modus)
        e["playlists"] = {k: v for k, v in e["playlists"].items() if v != modus}
        e["playlists"][pl] = modus
        if int(pl) in e["ignorieren"]:
            e["ignorieren"].remove(int(pl))
    json_speichern(EINSTELLUNGEN, e)
    s = Speicher(e)
    if modus == "ignorieren":
        s.werte.pop(pl, None)
    s.geaendert = True
    s.speichern()
    print(f"Playlist {pl} -> {modus}. Gespeichert.")


def einzige_instanz():
    """Belegt einen lokalen Port. Klappt das nicht, läuft das Programm schon."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
        s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    try:
        s.bind(("127.0.0.1", SPERR_PORT))
    except OSError:
        s.close()
        return None
    s.listen(2)

    def warten():
        while not STOPP.is_set():
            try:
                c, _ = s.accept()
                with c:
                    if c.recv(16).startswith(b"stop"):
                        STOPP.set()
            except OSError:
                return

    threading.Thread(target=warten, daemon=True).start()
    return s


def befehl_stoppen():
    try:
        with socket.create_connection(("127.0.0.1", SPERR_PORT), timeout=3) as c:
            c.sendall(b"stop")
        print("Hintergrund-Programm wird beendet.")
    except OSError:
        print("Es läuft gerade kein Hintergrund-Programm.")


def still_machen():
    """Ohne Fenster: alle Ausgaben in protokoll.txt (wird bei über 1 MB neu angefangen)."""
    try:
        if os.path.getsize(PROTOKOLL) > 1_000_000:
            os.replace(PROTOKOLL, PROTOKOLL + ".alt")
    except OSError:
        pass
    f = open(PROTOKOLL, "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = f


def main():
    args = sys.argv[1:]
    if "--still" in args or sys.stdout is None:
        still_machen()
    e = einstellungen_laden()
    if args and args[0] == "zuordnen":
        return befehl_zuordnen(e, args[1:])
    if "--stoppen" in args:
        return befehl_stoppen()
    ordner_arg = None
    if "--ordner" in args:
        i = args.index("--ordner")
        ordner_arg = args[i + 1] if i + 1 < len(args) else None
    sperre = None
    if "--einmal" not in args:
        sperre = einzige_instanz()
        if sperre is None:
            log("Das Programm läuft schon (z. B. im Hintergrund per Autostart). Neue Werte stehen in protokoll.txt.")
            log("Zum Beenden: autostart-entfernen.bat oder  py rl_mmr_leser.py --stoppen")
            return
    while True:
        try:
            ordner = log_ordner_finden(ordner_arg)
            break
        except SystemExit as f:
            if "--still" not in args:
                raise
            log(f"{f} Neuer Versuch in 1 Minute.")
            if STOPP.wait(60):
                return
    speicher = Speicher(e)

    # ältere Sitzungen (Backups) einmal leise einlesen, dann Launch.log
    backups = sorted(glob.glob(os.path.join(ordner, "Launch-backup-*.log")), key=os.path.getmtime)
    for b in backups:
        datei_lesen(b, speicher, e, leise=True)
    aktuell = os.path.join(ordner, "Launch.log")

    if "--einmal" in args:
        if os.path.exists(aktuell):
            datei_lesen(aktuell, speicher, e, leise=True)
        speicher.geaendert = True
        speicher.speichern()
        tabelle(speicher)
        return

    log(f"Lese {aktuell}")
    leser = LiveLeser(aktuell, speicher, e)
    # Stand bis jetzt leise übernehmen, danach jede neue Suche melden
    if os.path.exists(aktuell):
        leser.kopf = leser._kopf()
        a = Auswerter()
        with open(aktuell, "rb") as f:
            daten = f.read()
        leser.pos = len(daten)
        text = daten.decode("latin-1")
        zeilen = text.split("\n")
        leser.rest = zeilen.pop()
        for z in zeilen:
            melden(a.zeile(z), speicher, e, leise=True)
        leser.auswerter = a
    speicher.geaendert = True
    speicher.speichern()
    tabelle(speicher)
    uploader = Uploader(e, speicher)
    if "--ohne-upload" in args:
        log("Upload ausgeschaltet (--ohne-upload).")
        uploader.token = None
    elif uploader.bereit():
        log(f"Upload aktiv: nur bestätigte Werte von {e['konto_name']} -> {e['github']['repo']}"
            f" (Branch {e['github']['branch']}).")
    else:
        log(f"Upload aus: {uploader.grund}. Werte werden nur lokal gespeichert.")
    log("Warte auf neue Suchen ... (Fenster offen lassen, Strg+C beendet)")
    try:
        while not STOPP.is_set():
            leser.schritt()
            uploader.schritt()
            STOPP.wait(2)
    except KeyboardInterrupt:
        pass
    speicher.speichern()
    log("Beendet.")


if __name__ == "__main__":
    main()
