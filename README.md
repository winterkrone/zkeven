# zKeven. Ranks

Ranks von zKeven. in Rocket League und Valorant: https://winterkrone.github.io/zkeven/

- `index.html`: die Website mit vier Designs
- `ranks.json`: SSL-Grenzen, Season-Peak und Karriere-Werte (von Hand)
- `mmr_bestaetigt.json` im Branch `mmr-daten`: echte Rocket-League-MMR, lädt das PC-Programm hoch
- `valorant.json`: Valorant-Rank, wird automatisch aktualisiert
- `.github/workflows/valorant.yml` und `scripts/valorant.py`: holen den Valorant-Rank alle 10 Minuten. Dafür muss das Secret `HENRIK_KEY` gesetzt sein.

## pc-programm/

Läuft auf zKevens PC. Liest die Log-Datei von Rocket League (`Launch.log`) mit. Beim Start jeder
Ranked-Suche schreibt das Spiel dort die echte MMR hinein. Nur diese bestätigten Werte werden in den
Branch `mmr-daten` hochgeladen. Es wird nichts geschätzt. Der GitHub-Token liegt verschlüsselt nur
auf dem PC (`token.dat`) und nie im Repo. Anleitung: `pc-programm/ANLEITUNG.txt`.
