## V15 – Erweiterte ParaView-Visualisierung und Animationen

Die bestehende ParaView-Pipeline wurde um zusätzliche Visualisierungsmöglichkeiten für die rückwärtsgerichtete Stufe erweitert. Die numerische Berechnung mit Euler + CG sowie die exportierten CFD-Daten bleiben unverändert.

### Neue Visualisierungsfunktionen

- Drei übereinander angeordnete Ansichten für die Stufenhöhen h = 0,5 / 1,0 / 1,5.
- Synchronisierte Darstellung zum gleichen Simulationszeitpunkt.
- Heatmaps für Geschwindigkeitsbetrag und Druck.
- Automatische Glyph-Filter zur Darstellung der Geschwindigkeitsrichtung durch weiße Pfeile konstanter Länge.
- Automatische Contour-Filter mit 25 gemeinsamen Druckniveaus und grünen Isolinien.
- Einheitliche Kameraperspektiven und beschriftete Stufenhöhen.
- Verbesserte Lesbarkeit der Farbskalen.

### Start in ParaView

1. ParaView 5.12.1 öffnen.
2. View → Python Shell → Run Script auswählen.
3. `START_HIER_PARAVIEW_PIPELINE_SYNC.py` ausführen.
4. Falls erforderlich, den Datenordner `paraview_pipeline_sync` auswählen.

Die Darstellung startet automatisch in der 2D-Ansicht.

### Steuerung der Visualisierung

| Python-Shell-Befehl | Darstellung |
|---|---|
| `PV_MODUS("geschwindigkeit")` | Geschwindigkeitsbetrag als Heatmap |
| `PV_MODUS("druck")` | Druckverteilung als Heatmap |
| `PV_MODUS("glyph")` | Geschwindigkeitsbetrag mit Richtungspfeilen |
| `PV_MODUS("kontur")` | Druckverteilung mit Isolinien |
| `PV_MODUS("stromlinien")` | Stromlinien |
| `PV_MODUS("gesamt")` | Kombinierte Darstellung |
| `PV_KAMERA("2d")` | Zweidimensionale Ansicht |
| `PV_KAMERA("3d")` | Räumliche Ansicht der extrudierten 2D-Daten |
| `PV_ZEIT(5)` | Simulationszeitpunkt t = 5 |
| `PV_ANIMATION(400)` | Animation mit 400 Anzeigebildern |

### Fertige Animationen

Die folgenden MP4-Dateien befinden sich im Verzeichnis `animationen/`:

- [Geschwindigkeitsverteilung mit Glyphen](animationen/01_Geschwindigkeit.mp4)
- [Druckverteilung mit Isolinien](animationen/02_Druck.mp4)
- [Stromlinienvergleich](animationen/03_Stromlinien.mp4)

Export-Einstellungen:

| Eigenschaft | Einstellung |
|---|---|
| Auflösung | 1920 × 1080 Pixel |
| Bildrate | 25 fps |
| Anzahl der Bilder | 400 |
| Videodauer | 16 Sekunden |
| Simulationszeit | t = 0 bis t = 20 |
| Videoformat | MP4 (H.264) |

Die Animationen wurden zunächst als PNG-Bildsequenzen aus ParaView exportiert und anschließend mit FFmpeg in MP4-Dateien umgewandelt.

### Wissenschaftliche Einordnung

Die 400 Anzeigebilder entsprechen nicht 400 unabhängig berechneten CFD-Zuständen. Geschwindigkeits- und Druckfelder werden zwischen den gespeicherten numerischen Zuständen mit dem TemporalInterpolator interpoliert. Stromlinien und Rückströmungsgeometrien werden nicht künstlich zeitlich interpoliert.

Die räumliche Darstellung basiert weiterhin auf extrudierten zweidimensionalen CFD-Daten und stellt keine dreidimensionale Navier–Stokes-Simulation dar.

Die Visualisierung dient dem direkten Vergleich der Strömungsentwicklung bei unterschiedlichen Stufenhöhen. Dabei ist zu berücksichtigen, dass sich mit der Stufenhöhe auch die offene Einlasshöhe und der Einlassvolumenstrom ändern.


> **V14.2 / ParaView 5.12.1:** Falls beim Öffnen die Fehler `Stufenkörper.vtp` oder `invalid association string NONE` erscheinen, siehe [PARAVIEW_HATA_DUZELTMESI_V14_2.md](PARAVIEW_HATA_DUZELTMESI_V14_2.md). Nur das neue `START_HIER_PARAVIEW_3_HOEHEN.py` benutzen.

# V14 – Dreifacher ParaView-Höhenvergleich

**NEU:** In ParaView können jetzt **h = 0,5 / 1,0 / 1,5** gleichzeitig und mit gemeinsamem Simulationszeitpunkt angezeigt werden. 

**Start:** ParaView 5.12.1 → View → Python Shell → Run Script → `START_HIER_PARAVIEW_3_HOEHEN.py`. Die Daten sind bereits im Verzeichnis `paraview_3_hoehen_vergleich` vorhanden. Vollständige Anleitung: [`PARAVIEW_3_HOEHEN_ANLEITUNG_V14.md`](PARAVIEW_3_HOEHEN_ANLEITUNG_V14.md).

**Das bisherige V13-ParaView-Labormodell** (`START_HIER_PARAVIEW_EULER_CG.py`, `paraview_beispiel_t5`) ist unverändert erhalten. Die Python-Webanwendung startet wie bisher mit `python 00_pipeline.py`.

---

# Rückwärtsgerichtete Stufe – Euler + CG (V13)

## Ziel der Präsentation

**Nur ein einziges Verfahren wird vorgeführt:** explizites **Euler-Verfahren** für die zeitliche Aktualisierung der Geschwindigkeit und **CG (Conjugate Gradient)** für die Druck-Poisson-Gleichung. **Keine Euler/Adams–Bashforth- oder Drucklöserwahl** mehr. Die wissenschaftliche Frage lautet: *Wie verändern sich Geschwindigkeit, Druck und Rückströmung bei den Stufenhöhen h = 0,5 / 1,0 / 1,5?*

Die ursprünglichen numerischen Grundmodule des Projekts wurden beibehalten und für diesen einzelnen Verfahrensweg vereinfacht. Das Projekt ist eine numerische Studie, **keine Messung an einer realen Wasseranlage**.

## Installation und Start (Windows)

Im vollständig entpackten Ordner eine PowerShell oder CMD öffnen:

```powershell
python -m pip install -r requirements.txt
python 00_pipeline.py
```

Die Startseite wird unter **http://127.0.0.1:8765/** geöffnet. Alternativ **START_WEBSIMULATION.bat** ausführen. Auf jeder der **sechs** Diagrammseiten werden **drei Stufenhöhen gleichzeitig** gezeigt; die Höhe ist auf 0,5 / 1,0 / 1,5 festgelegt, statt per Schieberegler nur eine Höhe zu zeigen. Über der Grafik können passende **Vorlesungsvisualisierungen** (Heatmap, Kontur, farbige Pfeile, Stromlinien/Startpunkte) gewählt werden. Die drei Live-Simulationen laufen bei gleicher physikalischer Zeit, die Zeitkurve zeigt ebenfalls drei Linien. Im Abschnitt **„Alle 9 Messpunkte berechnen“** werden drei Höhen und drei feste Zeitpunkte untersucht: h = 0,5 / 1,0 / 1,5, jeweils t = 5 / 10 / 20. Die Ergebnisse können im CSV-Format exportiert werden. Jedes h beginnt bei t = 0; in der jeweiligen Simulation werden bei den drei Zeitpunkten Messwerte gespeichert. Die Live-Simulation bleibt unabhängig davon steuerbar.

Die sechs Diagramme: 1. Geschwindigkeitsbetrag; 2. Druckverteilung; 3. Stromlinien; 4. Wandschubspannung; 5. Wirbelstärke; 6. Druckverlauf.

### Wissenschaftliche Randbedingungen

- 2D, inkompressibel, laminar, `Re = 100`, `imax = 100`, `jmax = 20`, Kanal `L = 10`, `H = 2`, Stufenbeginn `x = 2`.
- Die Stufenhöhe ist eine **diskrete Geometrieeinstellung**, kein einstellbarer Drucklöser.
- Bei `h = 0,5 / 1,0 / 1,5` werden **jeweils neue Simulationen bei t = 0** gestartet.
- Mit zunehmender Stufenhöhe sinkt auch die **offene Einlasshöhe** von `1,5` über `1,0` auf `0,5`; der **Einlassvolumenstrom ist somit nicht konstant**. Das ist bei allen Aussagen zu berücksichtigen.
- Konvergenzkriterium der Druckgleichung: `||A p − b||∞ ≤ ε = 0,001`, höchstens `500` CG-Iterationen pro Zeitschritt. Das Ausbleiben der Druckkonvergenz wird markiert.
- Das **Druckresiduum** zeigt die numerische Genauigkeit der Drucklösung; es beweist weder den exakten physikalischen Druck noch die Stationarität der Strömung.
- Der Druck am Auslass dient als Referenz (`p = 0`). Negative Druckwerte relativ zu dieser Referenz sind prinzipiell möglich.
- Die PDF-Folien liefern Gleichungen, Randbedingungen und Verfahren; **keine vorgefertigten Messwerte für diese drei Höhen**.

### CSV-Ergebnis für drei Höhen

```powershell
python 00_pipeline.py --hoehen-csv ergebnisse/hoehenvergleich.csv --t 0.5
```

Die CSV enthält alle direkt berechneten Messgrößen inklusive **Volumenstrom**, **Druckresiduum**, **CG-Iterationen** und **Konvergenzstatus**.

## ParaView – 3D-Darstellung der echten Euler + CG-Ergebnisse

Der Ordner **`paraview_beispiel_t5/` enthält neue, tatsächlich mit Euler + CG berechnete CFD-Daten** für `h = 1,0` und `t = 0 bis 5` (11 gespeicherte CFD-Zeitpunkte). Keine früheren Euler+SOR-CFD-Daten werden als neue Ergebnisse ausgegeben. Die VTK-Daten enthalten Druck, Geschwindigkeitsvektor und Geschwindigkeitsbetrag.

ParaView 5.12.1 starten → **View → Python Shell → Run Script** → `START_HIER_PARAVIEW_EULER_CG.py` auswählen; ggf. den Ordner `paraview_beispiel_t5` angeben.

In der ParaView-Python-Shell:

```python
CFD_MODUS("geschwindigkeit")
CFD_MODUS("druck")
CFD_MODUS("stromlinien")
CFD_MODUS("gesamt")
```

Für ein Video (vorher die interaktive Wiedergabe anhalten):

```python
CFD_VIDEO()
```

**Achtung:** Der 3D-Kanal ist nur eine dreidimensionale **Darstellung der 2D-CFD-Ergebnisse**, keine dreidimensionale Navier–Stokes-Rechnung. Die z-Geschwindigkeit ist null und in z-Richtung werden dieselben 2D-Felder wiederholt. Die **601 Partikelbilder sind interpolierte Anzeigeframes**, keine 601 unabhängig gerechneten CFD-Zeitpunkte. Eine 60-s-Videodauer bei 10 fps ist eine Darstellungswahl und **keine 60 s physikalische Simulationszeit**.

Neue CFD-Zeitreihe selbst erzeugen (mit VTK-Paket):

```powershell
python -m pip install -r requirements-paraview.txt
python 00_pipeline.py --paraview --h 1.0 --t 5 --pv-frames 11 --pv-ausgabe paraview_ausgabe
```

Die neu exportierten Dateien können in ParaView direkt über `Kanal_Euler_CG_Zeitserie.pvd` und `Stromlinien_Euler_CG_Zeitserie.pvd` geöffnet werden. Für die vollständige Studioansicht gibt es das fertig vorbereitete Beispiel `paraview_beispiel_t5`.

## Technischer Aufbau

| Datei | Inhalt |
|---|---|
| `s01_parameter.py` | Modell, Gitter und zulässige Parameter (nur Euler + CG) |
| `s02_geometrie.py` | Kanal, Stufe und Fluidzellen |
| `s03_randbedingungen.py` | Einlass-/Auslass- und Wandbedingungen |
| `s04_impuls.py` | expliziter Euler-Schritt für die Geschwindigkeiten |
| `s05_druck.py` | Druck-Poisson-Matrix, CG und Druckkorrektur |
| `s06_simulation.py` | Zeitentwicklung und Druck-Konvergenzdiagnostik |
| `s07_auswertung.py` | Felder für Diagramme |
| `s08_einzelseite.py` | drei nebeneinander gezeichnete Diagramme je Seite |
| `s19_dozenten_visualisierung.py` | Visualisierungsvarianten nach `imshow`, `contour`, `quiver` und `streamplot` |
| `s17_messwerte.py` | Kennwerte und drei unabhängige Höhenrechnungen |
| `s18_web_einfach.py` | lokaler Webserver mit drei zeitlich synchronisierten Live-Simulationen |
| `s13_paraview_export.py` | 2D-Ergebnisse als extrudierte 3D-VTK-Felder |
| `s14_paraview_praesentation.py` | Kanalwände und Strömungslinien-Geometrie |
| `s16_kanal_v8.py` | 3D-Kanalgeometrie und interpolierte Partikelpositionen |
| `START_HIER_PARAVIEW_EULER_CG.py` | einfache ParaView-Präsentation mit der Laborkanalansicht |

## Bezug zur Vorlesung

- **ModSim03**, S. 6 (Kontinuitäts- und Impulsgleichungen), S. 20–25 (Diskretisierung, Gitter und Randbedingungen).
- **ModSim05**, S. 17 (Flow over step: Kanal `10 × 2`, `Re=100`, Vorgaben zur Stufe); die Vorlesung nutzt in diesem Beispiel u. a. SOR. Dieses Projekt untersucht **stattdessen bewusst CG** für die Druckgleichung.
- **ModSim06**, S. 18–24 (CG / Konjugierte Gradienten).

Zur Vorführung: **Geometrie → Euler-Impulsschritt → CG-Druckschritt → Geschwindigkeit/Druck/Stromlinien → Höhenstudie**. Bei `t = 0,5` wird die frühe Entwicklung gezeigt; späterer Vergleich ist eine **eigene neue Simulation**.

## Versionshinweis

V10 entfernt die frühere zweite Zeitmethode, die sechs Methoden-Kombinationen und den numerischen Paarvergleich aus der Benutzeroberfläche und den aktiv genutzten Modulen. Die V9.3-Version bleibt im alten ZIP erhalten. Der neue ParaView-Beispielordner enthält neu gerechnete **Euler + CG**-Werte.


## V10.1: Prüfung der Rückströmungsfläche

Die ursprüngliche `Rückströmungsfläche` umfasst alle Zellen hinter der Stufe mit `uₓ < 0` und misst **nicht** die Fläche eines einzelnen Wirbels. Neu ist zusätzlich die `Deutliche Rückströmungsfläche` für `uₓ < −0,01 · U_ref`. Der Code für die physikalische Simulation wurde nicht verändert. Echte unabhängige Berechnungen für `t = 0,5`, `t = 5` und `t = 10` finden sich im Ordner `validierung_t0_5_t5_t10/`. Dort liegen auch Diagramme und der wissenschaftliche Ergebnisbericht.


## V11: Zeit-Höhen-Matrix (3 Höhen × 3 Zeitpunkte)

Die neue Parametertabelle ordnet die Messwerte in **drei Hauptspalten** `h = 0,5`, `h = 1,0`, `h = 1,5`. Jede Hauptspalte enthält `t = 5`, `t = 10`, `t = 20`. Die Tabelle ist horizontal scrollbar auf kleinen Bildschirmen; alle sechs Diagrammseiten zeigen dieselbe Parametertabelle.

- **Alle 9 Messpunkte berechnen:** startet **drei** unabhängige Euler+CG-Simulationen, je Stufenhöhe von t=0 bis t=20. Messwerte werden bei t=5, t=10, t=20 gespeichert. Die Simulation wird zwischen diesen Zeitpunkten *fortgesetzt* statt dreimal neu gestartet.
- **Fortschritt:** zeigt laufende Simulation, erreichte Zeit und abgeschlossene Messpunkte (0/9 bis 9/9). Zwischenstände sind keine fertigen Werte.
- **CSV exportieren:** neun Zeilen mit h, t, Geschwindigkeit, Druck, Rückströmung und numerischer Kontrolle. Nur nach erfolgreichem Abschluss aktiviert.
- **Verlauf über die Simulationszeit:** drei farbige Kurven (h=0,5/1,0/1,5), auswählbare Messgrößen, x-Achse t=5/10/20.
- Die Spalten **Numerische Kontrolle** enthalten u. a. Druckresiduum, Druckiterationen und relative Massenbilanzabweichung. Konvergenzfehler werden gekennzeichnet.

**Zeitlicher Rechenweg – V11.1 korrigiert:** Mikro-Zeitschritte an t=5, 10 und 20 werden vermieden: Wenn der verbleibende Zeitraum etwas größer als ein normaler Schritt ist, werden die letzten zwei Schritte gleichmäßig verteilt. So entstehen bei t=10 wesentlich robustere Druckwerte, ohne die gewählte Euler/CG-Methode, das Gitter oder die nominelle Drucktoleranz zu verändern. Der genaue Grund und die Nachrechnungen stehen in `DRUCK_PRUEFUNG_V11_1.md`. Messwerte können weiterhin geringfügig von eigenständigen t=10-Läufen abweichen. Eine Gitter-/Zeitschritt-Konvergenzstudie wurde nicht durchgeführt.

**Kommandozeilenexport:**

```powershell
python 00_pipeline.py --zeitmatrix-csv beispielwerte_zeitmatrix/neue_zeitmatrix.csv
```

Die neun neu berechneten Beispielwerte befinden sich auch in `beispielwerte_zeitmatrix/zeit_hoehen_matrix_h05_h10_h15_t5_t10_t20.csv`.

**Wissenschaftliche Grenzen:** Der offene Einlass und der Volumenstrom ändern sich mit h. Rückströmungsfläche = Summe der Fluidzellen hinter der Stufe mit negativer horizontaler Geschwindigkeit; **keine isolierte Wirbelfläche**. Konvergierte Drucklösungen beweisen **nicht**, dass die Strömung stationär oder durch Experimente validiert ist. Die 3D-ParaView-Szene basiert weiterhin auf extrudierten 2D-CFD-Feldern; ihr bereitgestelltes Beispiel `paraview_beispiel_t5` bleibt erhalten und ist **nicht automatisch** eine Darstellung des neuen t=20-Experiments.

Dateien mit Änderungen: `s17_messwerte.py`, `s18_web_einfach.py`, `webseite/einzelseite.html`, `webseite/steuerung.js`, `webseite/stil.css`, `00_pipeline.py`, `tests/test_zeit_hoehen_matrix_v11.py`.


## V11.1 – Korrektur der Druckauswertung

Die frühere Zwischenstopp-Berechnung konnte am Messzeitpunkt einen extrem kleinen letzten Zeitschritt erzeugen und dadurch auffällige Druckwerte liefern. **Dieser Fehler wurde in `s06_simulation.py` korrigiert.** Das Euler+CG-Verfahren und die Parameter bleiben erhalten. Die neun Ergebniswerte wurden neu exportiert. Bitte ältere V11-CSV/Tabellen durch die neue Datei im Ordner `beispielwerte_zeitmatrix/` ersetzen. Die dokumentierten Zahlen und die Reproduktionsprüfung befinden sich in `DRUCK_PRUEFUNG_V11_1.md`.


## V13: Dozentenvisualisierungen und drei synchronisierte Live-Höhen

Alle sechs Diagrammseiten enthalten weiterhin h = 0,5 / 1,0 / 1,5 gleichzeitig. Die gemeinsame Live-Steuerung verwendet nun eine für alle drei numerischen Fälle sichere Schrittweite, sodass **die jeweils drei Abbildungen zum selben Simulationszeitpunkt** gehören. Das Rechenverfahren bleibt Euler + CG.

- `01 Geschwindigkeitsbetrag`: Heatmap, Heatmap mit farbigen Geschwindigkeitspfeilen (`quiver`).
- `02 Druckverteilung`: Heatmap, Heatmap + Isolinien, `contourf` + `contour`.
- `03 Stromlinien`: normale Linien, farbig, Startpunkte, Linien + Glyphen oder nur Glyphen.
- `04 Wandschubspannung`: die bestehende fachlich geeignete Wandlinienansicht bleibt.
- `05 Wirbelstärke`: Heatmap und Konturlinien.
- `06 Druckverlauf`: die bestehende fachlich geeignete Liniengrafik bleibt.

Es werden **nur Darstellungsprinzipien**, nicht die `.dat`-Fremddaten des Dozenten verwendet. Dessen Originaldateien sind separat in `dozentenbeispiele_unveraendert/` abgelegt.

**Bitte lesen:** `BERICHT_ABGLEICH_DOZENT_V13.md` und `AENDERUNGEN_V13.md`. Die ParaView-Dateien einschließlich `paraview_beispiel_t5/` und deren Hilfsskripte wurden nicht verändert.

## V14.3 – ParaView-Animation mit 400 Bildern

Im Drei-Höhen-Skript `START_HIER_PARAVIEW_3_HOEHEN.py` ist die Wiedergabe nun auf **Sequence / 400 Bilder / t = 0..20** eingestellt. Geschwindigkeit und Druck werden auf zeitlich konstanten Gittern mit dem ParaView-`TemporalInterpolator` geglättet. Die 8 CFD-Zeitpunkte bleiben unverändert; dynamisch unterschiedliche Stromlinien- und Rückströmungsgeometrien werden nicht künstlich interpoliert. Die 400 Frames sind eine **Visualisierung**, keine 400 numerischen Euler+CG-Läufe. Alle Einzelheiten stehen in `PARAVIEW_ANIMATION_400_BILDER_V14_3.md`.
