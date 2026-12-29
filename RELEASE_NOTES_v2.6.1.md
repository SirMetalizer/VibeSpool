# 🚀 Release: VibeSpool v2.6.1 – Nachkalkulation, Drucker-Abschreibung, Kaufdatum & Speed-Create Update

Mit **VibeSpool v2.6.1** wird die Kostenkalkulation noch realistischer, die Spulen-Anlage deutlich schneller und die gesamte Oberfläche spürbar flüssiger!

---

## ✨ Die Highlights in Version 2.6.1

### 1. 🔄 Kaufmännische Nachkalkulation für Druckaufträge
* **Offene Aufträge auf Knopfdruck aktualisieren (`🔄 Offene neu kalkulieren`):** Ändern sich Strompreis, Verschleiß, Abschreibung, Marge oder Spulenpreise, lassen sich alle offenen Aufträge im Auftragsplaner in einem Rutsch neu kalkulieren – inkl. übersichtlicher Zusammenfassung der geänderten Kosten.
* **Historische Einnahmen geschützt:** Bereits als **Erledigt** markierte / verkaufte Aufträge im Archiv werden bei der Sammel-Neukalkulation garantiert **übersprungen**, sodass rückwirkend keine historischen Umsätze verfälscht werden.
* **Gezielte Einzel-Nachkalkulation (`🔄 Nachkalkulieren`):** Einzelne Aufträge lassen sich gezielt nachkalkulieren (bei erledigten Archiv-Aufträgen erst nach ausdrücklicher Sicherheitsabfrage; der erfasste Ist-Erlös bleibt stets unverändert).

### 2. 📉 Optionale Drucker-Abschreibung (AfA pro Druckstunde)
* **Vollständig optional (Standard: aus):** Unter **`⚙️ Optionen → 💰 Druckkosten-Rechner`** sowie **individuell pro Drucker** im Drucker-Editor können nun optional *Anschaffungspreis (€)*, *erwartete Nutzungsdauer (Druckstunden)* und *Abschreibung (€/h)* hinterlegt werden.
* **Automatische Berechnung oder Direkteingabe:** Werden Kaufpreis und Nutzungsdauer eingetragen (z. B. `1.000 € ÷ 2.500 Std = 0,40 €/h`), berechnet VibeSpool den Stundensatz live automatisch; alternativ kann direkt ein eigener `€/h`-Wert eingetragen werden. Bleibt das Feld leer oder `0`, wird keine Abschreibung berechnet oder angezeigt.
* **Durchgängig integriert:** Fließt einheitlich in **Auftragsplaner**, **Job-Abzug**, **Quick-Cost-Rechner**, **manuelle Druck-Buchung** und **Bambu Cloud-Abzug** ein.

### 3. 📅 Kaufdatum für Filamente
* **Neues Feld im Tab *Kaufmännisch*:** Inklusive **`📅`-Heute-Button**, um das aktuelle Datum mit einem Klick einzutragen.
* **Spalte in der Hauptübersicht:** Neue Spalte **`Kaufdatum`** direkt in der Filament-Tabelle (per Rechtsklick auf den Tabellenkopf frei ein-/ausblendbar) mit chronologischer Sortierung für sowohl `TT.MM.JJJJ` als auch `JJJJ-MM-TT`.
* **PDF-Bestandsexport:** `Kaufdatum` ist ab sofort auch als Spalte im PDF-Export auswählbar.

### 4. ⚡ Vereinfachtes Anlegen neuer Filamente & klares Spulen-/Leergewicht-/Refill-Konzept
* **⚡ Schnell-Vorlage (`Vorlage`):** Übernimmt Marke, Material, Effekt, Leerspule, Kapazität, Preis, Lieferant, Shop-Link und Temperaturen per Klick aus einer vorhandenen Spule im Bestand und setzt den Fokus direkt ins Farbfeld.
* **🧵 Transparente Leerspule & automatische Leergewichts-Erkennung:** Das Spulen-Dropdown zeigt das Leergewicht jetzt direkt an (z. B. `1 - Bambu Lab (Reusable) (250g)`), und das Feld daneben zeigt immer exakt das aktive Leergewicht in Gramm. Tippst du bei einer neuen Spule ohne gewählte Leerspule direkt das Gewicht von der Waage ein (z. B. `1222 g` bei `1000 g` Inhalt), berechnet VibeSpool das Leergewicht (`222 g`) live automatisch! Tippst du selbst eine Zahl ins `g`-Feld ein, springt das Dropdown automatisch auf `— Eigenes —`, sodass dein Wert sofort zählt und nie wieder ignoriert wird.
* **➕ Direktzugang zu 250+ Spulen-Vorlagen & Bugfix:** Der neue `➕`-Button neben dem Leergewicht öffnet direkt die Spulen-Datenbank (inkl. Übernahme von Marke & eigenem Gewicht). Im Vorlagen-Picker lassen sich Spulen jetzt per Doppelklick oder `➕ Direkt anlegen` in einem Schritt speichern, und der Bug beim Bearbeiten bestehender Leerspulen (`Speichern`) wurde behoben.
* **🔄 Verständliches Refill-Handling:** Klarer Tooltip an `🔄 Refill` sowie automatische Kennzeichnung als `(🔄 Refill)` in der Einkaufsliste (und im CSV-Export), damit beim Nachkaufen sofort klar ist, dass ein Refill reicht.
* **⚖️ Automatisches Brutto-Vollgewicht & abgesicherter `🧮`-Rechner:** Beim Anlegen einer neuen Spule wird `Brutto = Kapazität + Leergewicht` automatisch berechnet, ohne manuell eingetippte Waagenwerte zu überschreiben. Der Button `⚖️ Voll` und das Speichern bei leerem Brutto berücksichtigen jetzt auch eigene Leergewichte korrekt, und `🧮` (*Leergewicht aus neuer, voller Spule errechnen*) ist sauber gegen Überschreiben abgesichert.
* **📍 Smarter `📍 Frei`-Button & Stückzahl-Anlage (`1–20`):** Der neue **`📍 Frei`**-Button neben *Slot / Nr.* sucht den nächsten freien Platz im gewählten Regal/AMS (wechselt bei `LAGER` sogar automatisch ins erste Regal mit freiem Platz, blättert bei erneutem Klick weiter und bestätigt die Wahl per Toast). Die kompakte Stückzahl-Spinbox neben *Neu Hinzufügen* legt mehrere identische Spulen auf fortlaufende IDs und freie Plätze in einem Schritt an.
* **✅ Klare Speicher-Bestätigung & Tooltip-Fix:** Beim Anlegen und Bearbeiten einer Spule erscheint nun ein Bestätigungs-Toast mit ID & Lagerort und die Tabelle scrollt automatisch zur entsprechenden Zeile. Zudem wurde ein Tkinter-Bug behoben, durch den Tooltips an Dropdown-Feldern hängen bleiben konnten.

### 5. 🚀 Performance & Windows-Stabilität (Fix für `Failed to load Python DLL`)
* **Windows-Setup jetzt als `--onedir` (kein `%TEMP%\_MEI...` mehr!):** `VibeSpool_Setup.exe` installiert ab sofort alle DLLs fest in das Programmverzeichnis (`_internal\`), statt bei jedem Start 100 MB in `%TEMP%\_MEI...` zu entpacken. Das behebt die Windows-Fehlermeldung *„Failed to load Python DLL ... \_MEI...\python311.dll“* dauerhaft, verhindert Virenscanner-Fehlalarme und beschleunigt den Programmstart um das 3–5-fache! *(Eine portable Ein-Datei-`VibeSpool_Win.exe` bleibt weiterhin als Zusatz-Download im Release verfügbar; der Auto-Updater wählt automatisch das passende Paket.)*
* **Schnelleres Tabellen-Rendering & Sortieren:** O(1)-Lookup-Map für Spulen-Leergewichte, `@lru_cache` für Farb-Parsing (`get_colors_from_text`), Single-Pass-Berechnung für Tabelle & Statusleiste sowie gecachte Treeview-Tag-Konfiguration.
* **Schnellere Live-Suche:** Die Omni-Suche schließt große Druck-Logbücher (`history`) aus, wodurch die Suche auch bei umfangreicher Historie flüssig bleibt.
* **Schnellerer Programmstart:** Ungenutzte Top-Level-Imports (`zipfile`, `http.server`, `socketserver`, `pystray`, `csv`, `qrcode`, `BambuCloudAPI`, `urllib.request`) aus `filament_gui.py` entfernt bzw. lazy geladen.
