# zKeven. Ranks

Ranks von zKeven. in Rocket League und sein Elden-Ring-Fortschritt: https://winterkrone.github.io/zkeven/

- `index.html`: die Website mit vier Designs
- `ranks.json`: SSL-Grenzen, Season-Peak, Karriere-Werte und Elden Ring (`"elden": {"bosse": 3, "gesamt": 64}`), alles von Hand
- `mmr_bestaetigt.json` im Branch `mmr-daten`: echte Rocket-League-MMR, lädt das PC-Programm hoch
- `elden.json` im Branch `mmr-daten`: besiegte Elden-Ring-Bosse. Ändern über die Knöpfe im Elden-Ring-Kasten: einmal `…/zkeven/#admin` öffnen und einen GitHub-Token (nur dieses Repo, Contents: Read and write) einfügen. Der Token bleibt nur im Browser dieses Geräts.

## pc-programm/

Läuft auf zKevens PC. Liest die Log-Datei von Rocket League (`Launch.log`) mit. Beim Start jeder
Ranked-Suche schreibt das Spiel dort die echte MMR hinein. Nur diese bestätigten Werte werden in den
Branch `mmr-daten` hochgeladen. Es wird nichts geschätzt. Der GitHub-Token liegt verschlüsselt nur
auf dem PC (`token.dat`) und nie im Repo. Anleitung: `pc-programm/ANLEITUNG.txt`.
