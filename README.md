# TRIORD R3D-trac

**Farming Simulator 25 · Windows und macOS · Einzelspieler · Version 1.1.1.0**

[Mod-ZIP herunterladen](https://github.com/r3d42-git/FS25_R3DTrac/releases/download/v1.1.1/FS25_R3DTrac.zip) · [Bebilderte Anleitung (PDF)](docs/R3D-trac.pdf) · [Release v1.1.1](https://github.com/r3d42-git/FS25_R3DTrac/releases/tag/v1.1.1) · [Alle R3D-Mods für LS25](https://github.com/r3d42-git/R3D-FS25-Mods)

![R3D-trac mit TRIORD-Schild unter dem Seitenfenster](docs/images/TRIORD.png)

Im Shop findest du das Fahrzeug unter **Marken → T → TRIORD**. An beiden Türen sitzt unter dem Seitenfenster ein rotes Emaille-Schild. Der R3D-trac-Schriftzug auf der Haube und die silberne Triquetta am Kühlergrill bleiben erhalten.

Der R3D-trac verbindet eine kantige Mittelkabine und analoge Instrumente mit einem Antrieb, der auf Last, Schlupf und Steigung reagiert. Beim Grubbern schaltet er bei Bedarf den Allrad zu. Zieht ein schwerer Anhänger das Tempo am Berg unter 15 km/h, kann die Automatik zusätzlich beide Achsen sperren.

**Ab 118.500 € · 178 bis 320 PS · 65 km/h vorwärts · 22 km/h rückwärts · 390 l Diesel · 45 l AdBlue**

## Installation

Unter **Installiert** findest du jetzt Preis, Motorvarianten, Höchstgeschwindigkeit und Ausstattung.

1. Lade unter [Releases](https://github.com/r3d42-git/FS25_R3DTrac/releases/latest) die Datei **FS25_R3DTrac.zip** herunter. Die von GitHub erzeugten Archive „Source code“ enthalten nur die Projektdateien.
2. Beende das Spiel. Kopiere die ZIP **ungeöffnet** in den aktiven LS25-Ordner `mods`. Ersetze eine frühere gleichnamige Datei.
3. Starte LS25 und aktiviere **R3D-trac** bei der Modauswahl für deinen Spielstand.
4. Öffne im Shop **Fahrzeuge → Mittelgroße Traktoren** und suche nach **TRIORD R3D-trac**.

Antrieb, HUD und Sound sind enthalten. Du brauchst weder eine zusätzliche Fahrzeugmod noch ein DLC. Der Fahrzeugstand wurde im Einzelspieler erprobt. Der Mehrspielermodus ist deaktiviert.

## Bedienung

Der Traktor startet in **AUTO** mit offenen Differenzialen. Die Ziffern liegen auf dem **Nummernblock**. Auf kompakten Tastaturen kannst du in der LS25-Tastenbelegung nach „R3D-trac“ suchen und die drei Aktionen neu belegen.

| Tasten | Funktion |
| --- | --- |
| Rechte Strg + Num 9 | Allrad zwischen AUTO → EIN → AUS → AUTO umschalten |
| Rechte Strg + Num 7 | Vorderachssperre ein- oder ausschalten |
| Rechte Strg + Num 8 | Hinterachssperre ein- oder ausschalten |

**Bei 15 km/h ist Schluss, solange ein Differenzial gesperrt ist.** Zum manuellen Sperren auf höchstens 15 km/h abbremsen. Für freie Fahrt beide Sperren lösen. Die manuelle Vorderachssperre erzwingt Allrad und blockiert die Moduswahl, bis du sie löst.

### Die Anzeige neben dem Tacho

| Heckantrieb in AUTO | Allrad unter Last | Beide Sperren am Berg |
| --- | --- | --- |
| ![4×2 mit offenen Sperren](docs/images/HUD-Acker.png) | ![Grüner 4×4-Antrieb](docs/images/HUD-Allrad.png) | ![Bergautomatik mit gelben Schlössern](docs/images/HUD-Anstieg.png) |

**4×2** bedeutet Heckantrieb, **4×4** aktiven Allrad. Die grüne Vorderachse zeigt, dass sie mitzieht. Oben siehst du die Vorderachse, unten die Hinterachse. Geschlossene Schlösser markieren gesperrte Achsen. Die Balken zeigen Motorlast und Schlupf, die Zahl am Bergsymbol die Steigung. Die Anzeige skaliert mit dem Spiel-HUD.

### Wann greift die Automatik ein?

- **Auf dem Acker** schaltet AUTO den Allrad zu, wenn die Motorlast 2,5 Sekunden lang über 90 % liegt oder ein Hinterrad mehr als 10 % Schlupf hat. Bei Schlupf reagiert das System sofort.
- **Zurück auf Heckantrieb** geht es nach fünf Sekunden mit weniger als 75 % Last und weniger als 8 % Schlupf. Beide Bedingungen müssen gleichzeitig erfüllt sein.
- **Bergauf** schaltet AUTO bei offenen Sperren Allrad und beide Sperren ein, wenn du 1,5 Sekunden lang vorwärts unter 15 km/h fährst, die Steigung mindestens 6 % beträgt und mindestens 85 % Motorlast anliegen.
- **An der Kuppe** öffnen sich die automatisch gesetzten Sperren nach drei Sekunden unter 3 % Steigung, auch unter hoher Last. Manuell gesetzte Sperren bleiben aktiv.
- **Selbst eingreifen** kannst du mit Num 7 oder Num 8 und rechter Strg-Taste. Löst du eine automatisch gesetzte Sperre, bleibt die automatische Zuschaltung für diesen Anstieg aus.

Das Fahrwerk wechselt zwischen 15 und 32 km/h stufenlos von der weicheren Feldabstimmung zur strafferen Straßenabstimmung. Für die Lenkung stehen Vorderachslenkung, Allradlenkung und Hundegang nach links oder rechts zur Wahl.

## Motor und Lackierung

| Variante | Leistung | Aufpreis | Preis ohne Extras |
| --- | ---: | ---: | ---: |
| R3D-trac180 | 178 PS | 0 € | 118.500 € |
| R3D-trac210 | 210 PS | 5.000 € | 123.500 € |
| R3D-trac235 | 235 PS | 8.500 € | 127.000 € |
| R3D-trac320 | 320 PS | 31.500 € | 150.000 € |

Die Nummer auf beiden Seiten der Motorhaube folgt der Motorwahl. Alle sechs Lackierungen sind ohne Aufpreis erhältlich. **Silberdistel** ist voreingestellt.

| Silberdistel | Hellgrün / Dunkelgrün | Schwarz |
| --- | --- | --- |
| ![Silberdistel](docs/images/Silberdistel.jpg) | ![Hellgrün mit dunkelgrünen Akzenten](docs/images/Trac320.jpg) | ![Schwarz](docs/images/Schwarz.jpg) |
| **Creme / Rot** | **Kommunal** | **Blau / Weiß** |
| ![Creme mit roten Kotflügeln](docs/images/CremeRot.jpg) | ![Kommunal in Orange und Schwarz](docs/images/Kommunal.jpg) | ![Blau mit weißen Felgen](docs/images/Blau.jpg) |

## Gewichte und Bereifung

| Frontgewicht mit Zugmaul | Heckgewicht mit Trapezausschnitt |
| --- | --- |
| ![Frontgewicht mit 1.500 kg](docs/images/Front1500.jpg) | ![Heckgewicht mit 1.500 kg](docs/images/Heck1500.jpg) |

Für ein Frontgerät wähle **3-Punkt**. Ein festes Frontgewicht ersetzt das Hubwerk und hat ein Zugmaul für Deichseln vom Typ `trailer`. Das Heckgewicht sitzt auf der Plattform. Der Ausschnitt für den Heckdreipunkt bleibt frei.

Vorne und hinten sind unabhängig **500, 1.000 oder 1.500 kg** für jeweils **1.000, 2.000 oder 3.000 €** erhältlich. Serienmäßig kommt der Traktor mit Frontdreipunkt und ohne Heckgewicht. Neun Reifenkonfigurationen decken Standard-, Breit-, Flotations-, Pflege-, Zwillings- und Kommunalbereifung ab.

## Kabine, Licht und Wetter

![Fahrerplatz mit Triquetta, Rundinstrumenten und mechanischen Hebeln](docs/images/Cockpit.jpg)

Das Dreispeichenlenkrad trägt die Triquetta. Mit dem Fahrlicht leuchten Instrumente, Radio und Schalterbeschriftungen. Für Warnlicht kannst du Rundumleuchten sowie LED-Blitzer am Kühlergrill, an den Kotflügeln oder an beiden Positionen wählen. Für Lichtschein in der Umgebung muss die entsprechende Rundumleuchten-Option in den Spieleinstellungen aktiv sein.

Bei Regen wischen die Scheibenwischer die Tropfen aus dem Sichtfeld. Auf der Karosserie werden Nässe, Schmutz und Lackverschleiß sichtbar. Die Innenverkleidung bleibt sauber.

## Mitwirkende und Lizenz

**R3D42** hat Aufbau, Kabine, Ausstattung, Antriebssteuerung, HUD und Fahrzeugabstimmung entwickelt. Die Bilder zeigen Studioansichten und HUD-Beispiele.

- **GIANTS Software** liefert die technische Basis des Fastrac 4220 aus LS22 sowie gemeinsam genutzte Inhalte des LS25-Grundspiels.
- **[FD] Vassili_K98 / Farming Dud’s** hat das Sound-Prefab OM366 erstellt. Die Aufnahmen stammen von einem MB-trac 1600 mit OM366-Turbodiesel.

Kostenlose, inoffizielle Mod von R3D42 für Farming Simulator 25. GIANTS Software ist weder Herausgeber noch für diese Mod verantwortlich. [Nutzungsbedingungen von GIANTS Software](https://www.farming-simulator.com/termsAndConditions.php?country=de&lang=de)

Der eigene Quellcode von R3D42 steht unter der [GNU General Public License, Version 3](LICENSE) (`GPL-3.0-only`). Dazu gehören die Lua-Skripte, der eigene Wischer-Shader, Modellgeneratoren, Build-Skripte und Tests. Der Code wird ohne Gewähr bereitgestellt. Ausgenommen sind GIANTS-Inhalte, das OM366-Soundset und sonstige Beiträge Dritter. Für diese gelten die Bedingungen der jeweiligen Rechteinhaber.

## Für Entwickler

Für den ZIP-Bau brauchst du Python ab 3.10 und die spielbare ZIP aus dem Release **v1.1.1** als Quelle für die integrierten Modell-, Textur- und Sounddateien. Bewahre die Eingabe außerhalb von `build/` auf.

```sh
python3 build.py /pfad/zur/FS25_R3DTrac.zip
luajit mods/trac320/check_drive.lua mods/trac320/R3DDrive.lua
luajit mods/trac320/check_wipe.lua mods/trac320/R3DWipe.lua
```

Der Packer prüft die Ressourcen anhand von [SHA-256-Prüfsummen](resources.json). Er ergänzt die [Fahrzeugdateien](mod) sowie die Skripte und den Shader aus [mods/trac320](mods/trac320) und schreibt `build/FS25_R3DTrac.zip`. Die Lua-Tests lassen sich mit LuaJIT separat ausführen.

Der Modellbau über [mods/trac320/build.py](mods/trac320/build.py) erzeugt das Grundmodell in Feldwerk. Die Türschilder und die endgültige Position der Shopvorschau sind im Release-Paket ergänzt. Er benötigt den Feldwerk-Checkout mit Shapes-Codec, Blender, Python mit Pillow, Rust, LuaJIT, die originalen LS22-Fahrzeugdaten, LS25-Daten mit Prüfschemata und das OM366-Prefab. Diese externen Werkzeuge und Ausgangsdaten sind im Repository nicht enthalten.
