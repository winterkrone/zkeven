# zKeven. Ranks

Ranks von zKeven. in Rocket League und Valorant: https://winterkrone.github.io/zkeven/

- `index.html`: die Website mit vier Designs
- `ranks.json`: Rocket-League-Werte, werden von Hand eingetragen
- `valorant.json`: Valorant-Rank, wird automatisch aktualisiert
- `.github/workflows/valorant.yml` und `scripts/valorant.py`: holen den Valorant-Rank alle 10 Minuten. Dafür muss das Secret `HENRIK_KEY` gesetzt sein.

## pc-programm/

Läuft auf zKevens PC. Liest nach jedem Match die offizielle Rocket League Stats API
(lokal) und passt die MMR in `ranks.json` geschätzt an (±9 pro Ranked-Match).
Echte Werte vom Tracker trägt man mit `korrektur.bat` ein. Anleitung: `pc-programm/ANLEITUNG.txt`.
Der GitHub-Schlüssel steht nur in `token.txt` auf dem PC und nie im Repo.
