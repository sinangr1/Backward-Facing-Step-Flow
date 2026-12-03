# Synchronisierte CFD-Ergebnisse für ParaView

Alle drei unabhängigen Höhenläufe stammen aus exakt demselben `s17_messwerte.hoehen_zeitstudie()`-Berechnungsweg wie die Web-Tabelle. Die drei Vergleichszeitpunkte t=5/10/20 werden daher numerisch gleich berechnet; der Zwischenschnappschuss speichert nur vorhandene Solverzustände, ohne neue Zielzeitpunkte im Integrator einzuführen.

Cell Data enthält `Druck` = `pressure`, `Geschwindigkeit` = `veloc`, `Geschwindigkeitsbetrag` = `speed`, `Wirbelstaerke` und `Rueckstroemung_Xnegativ`.

Das Dozentenbeispiel `op_low` ist eine 3D-Berechnung mit anderen Variablen; `temperature` wird hier nicht ausgegeben, da unser Solver keine Temperaturgleichung löst.

Der Mittelwert der Geschwindigkeit wird aus den Geschwindigkeitsbeträgen der FLUIDZELLEN auf dem ORIGINALEN 2D-Netz berechnet. Die ParaView-Extration ist nur eine Wiederholung entlang z mit w=0. Nicht die interpolierten Point-Data-Werte, sondern die Cell-Data-Felder sind für einen mathematisch genauen Vergleich der Mittelwerte zu verwenden.

400 Bilder im ParaView-Player sind eine Darstellung. Die CFD-Zwischenwerte sind in dieser Ausgabe echte Solverzustände; zwischen ihnen kann das Renderprogramm interpolieren (keine zusätzlichen CFD-Rechnungen).

Die Rechenzeit hängt von der Hardware sowie dem Exportaufwand ab und ist NICHT exakt mit einer separat gestarteten Web-Berechnung identisch.
