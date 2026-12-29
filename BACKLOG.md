# 📋 VibeSpool Development Backlog

## ✅ Abgeschlossen (v2.6.1 - "Nachkalkulation, Abschreibung, Kaufdatum & Speed-Create Update")
- [x] **💶 Nachkalkulation & optionale Drucker-Abschreibung (AfA/h):** Optionale Abschreibung pro Druckstunde (global oder pro Drucker, automatisch berechnet aus Kaufpreis ÷ Nutzungsdauer oder direkt eintragbar) durchgängig in Auftragsplaner, Job-Abzug, Schnellrechner, Manuelle Buchung und Cloud-Sync integriert; neue Buttons **`🔄 Offene neu kalkulieren`** und **`🔄 Nachkalkulieren`** im Auftragsplaner aktualisieren offene Aufträge bei Preis-/Kostenänderungen, ohne abgeschlossene/verkaufte Aufträge rückwirkend zu verfälschen.
- [x] **📅 Kaufdatum für Filamente:** Neues Feld `Kaufdatum` inkl. `📅`-Heute-Button im Tab *Kaufmännisch*, chronologisch sortierbare und ein-/ausblendbare Spalte `Kaufdatum` in der Haupttabelle sowie auswählbare Spalte im PDF-Bestandsexport.
- [x] **⚡ Vereinfachtes Anlegen neuer Spulen & klares Leergewicht/Refill-Konzept:** Schnell-Vorlage (`⚡ Vorlage`) aus vorhandenem Bestand, Spulen-Dropdown jetzt inkl. Gramm-Anzeige (`(250g)`) und live synchronisiertem Leergewichts-Feld (eigene Zahl schaltet automatisch auf `— Eigenes Leergewicht —` um), `➕`-Direktzugang zur Spulen-Datenbank/Vorlagen (inkl. Doppelklick & Direkt-Anlage + Bugfix für `Speichern`), `🧮`-Rechner abgesichert, `🔄 Refill` inkl. Tooltip & Kennzeichnung in der Einkaufsliste, automatisches Brutto-Vollgewicht (`Kapazität + Leergewicht`), `📍 Frei`-Button sowie Stückzahl-Spinbox (`1–20`).
- [x] **🚀 Performance & Windows-Installer (`--onedir`):** `VibeSpool_Setup.exe` nutzt jetzt PyInstaller `--onedir` inkl. sauberer `_internal`-Aktualisierung (behebt `Failed to load Python DLL ... _MEI...` dauerhaft & startet 3–5× schneller; Auto-Updater unterscheidet intelligent zwischen Setup & Portable); zusätzlich `@lru_cache` für Farb-Parsing, O(1)-Dict-Lookup für Spulen-Leergewichte, Ausschluss der Logbuch-Historie aus der Omni-Suche, Single-Pass-Statusleiste und entschlackte Top-Level-Imports.

## ✅ Abgeschlossen (v2.6.0 - "The Cloud-Batch, Mobile Action-Mode & Dryer Pro Update")
- [x] **☁️ Cloud-Sammel-Abzug & Mehrfach-Ignorieren:** In der Cloud-Historie lassen sich nun beliebig viele Druckaufträge per Mehrfachauswahl (`Strg`/`Shift`, `Strg+A` oder `☑️ Alle offenen`) gleichzeitig abziehen (scrollbares Sammel-Smart-Match-Panel mit globalem Quellen-Override, Schutz gegen doppelten Abzug und Undo-Snapshot) oder gebündelt ignorieren.
- [x] **📱 Mobile Companion Action-Mode & Sicherheit:** Gehärteter Mobile-Server mit Session-Token im Verbindungs-QR-Code, `POST /action` statt `GET`, XSS-freier DOM-Erzeugung und gepinnten CDNs inkl. Offline-Fallback; neuer Action-Mode mit **⚖️ Schnell-Wiegen (Brutto-Gewicht)**, **⚡ 1-Tap-Buttons** (Trockner-Direkttausch, AMS 1–4, Lager, Leer), **📋 Bestandssuche** direkt am Handy sowie Fix für numerische Spulen-IDs in `process_mobile_action`.
- [x] **🔥 Trocknungs- & Feuchtigkeits-Tracker mit eigenen Defaults:** Frei konfigurierbare Material-Trocknungsprofile (Temperatur, Dauer, Intervall, Hygroskopie-Warnung) unter **`⚙️ Optionen → 🔥 Trocknung`** sowie direkt per *„⭐ Als neuen Standard speichern“* im Timer-Dialog; aktiver Trockner-Timer inkl. Abschluss-Toast, Live-Status im Formular und Hover-Tooltip im Regal-Visualisierer.
- [x] **🖱️ Massenbearbeitung, Regal-Parität & selektiver Label-PDF-Export:** Bulk-Actions bei Mehrfachauswahl in der Haupttabelle (ins Lager, getrocknet markieren, Einkaufsliste, als LEER, löschen, selektiver Etiketten-PDF-Export), Mehrfachauswahl + **`📑 Gewählte als PDF`** + Text-Kürzung (`…`) im Label Creator sowie Kontextmenü-Parität im Regal-Visualisierer (`⚖️ Schnell-Wiegen`, `🔥 In '<Trockner>' legen`, Trocknungs-Aktionen).
- [x] **⚡ Performance & Datensicherheit:** In-Memory-Caching für AMS-Snapshots inkl. konsistenter Ablage im aktiven `custom_db_path`, flackerfreies Analytics-Dashboard (`StatisticsDialog`) mit In-Place-Updates & erhaltenem aktivem Tab, automatisches tägliches Rolling-Backup (7 Tage in `backups/`) beim App-Start sowie optionaler Ausschluss sensibler Zugangsdaten (`🔒 Passwörter, Cloud-Token, API-Keys, Access-Codes`) im Backup-Export.
- [x] **🩹 Stabilitäts- & Bugfix-Paket:** Moonraker/Klipper-Sync wieder mit der echten `core.printer_sync`-Implementierung verbunden, atomares JSON-Speichern (`save_json` via `NamedTemporaryFile` + `fsync` + `os.replace`) überall umgesetzt, vollständiges Backup/Restore inkl. `projects.json`, `job_images/`, `custom_db_path` und Zip-Slip-Schutz, macOS-`windll`-Guard + Build-Assets, Bambu-OAuth-Callback gegen `/favicon.ico`-Abbrüche abgesichert, `ScrollableFrame`-Mausrad fensterbezogen begrenzt und Neustart-Bug bei *„Regale spalten“* (inkl. Auto-Heal) behoben.
- [x] **🏗️ Modularisierung, Hygiene & CI-Test-Gate:** Cloud-Sync (`core/cloud_sync_ui.py`), Inventar-PDF-Export (`core/pdf_exporter.py`), Auto-Updater (`core/updater.py`), Home-Assistant-MQTT (`core/ha_mqtt.py`), Trocknungs-Logik (`core/drying.py`) und rotierendes Logging (`core/logging_config.py`) ausgelagert, Altcode entfernt, Farb-Mappings in `core/colors.py` vereinheitlicht, `.gitignore` + `requirements.txt` / `requirements-dev.txt` ergänzt und `pytest` als automatisches CI-Gate in GitHub Actions aktiviert.

## ✅ Abgeschlossen (v2.5.1 - "The Dryer, Cloud-Source & Performance Update")
- [x] **🔥 Filamenttrockner & Externe Spulen im Cloud-Sync:** Direkte Quellen-Auswahl (`🖨️ Drucker / Material-Quelle`) im Smart-Match-Dialog inkl. automatischem Geräte-Gedächtnis (`cloud_device_map`). Erkennt Druckjobs von Druckern ohne AMS (oder mit Slot `254`/`255`) automatisch als externen Spulendruck und schlägt die passende Spule aus dem Trockner vor (inkl. Zeitmaschinen-Historie für `EXT_<Ort>`).
- [x] **📌 Angeheftete Trockner im Regal-Visualisierer:** Die Option *"🤖 AMS & Trockner oben fixieren"* heftet neben den AMS-Einheiten nun auch alle benutzerdefinierten Lagerorte (z. B. `Filamenttrockner`) oben im Regal-Fenster an – für direktes Drag & Drop ohne Scrollen.
- [x] **🖱️ Rechtsklick-Direkttausch & Schnell-Wiegen:** Neue Kontextmenü-Aktionen *"🔥 In '<Trockner>' legen (Direkt-Tausch)"* (tauscht die bisherige Spule im Trockner automatisch auf den alten Regalplatz zurück) und *"⚖️ Schnell-Wiegen (Brutto-Gewicht)"*.
- [x] **⚡ Performance-Turbo & Stabilität:** In-Memory Icon-Caching (`_ICON_CACHE`) für sofortiges Tabellen-Rendering, 150ms Search-Debouncing beim Tippen, flackerfreies Teil-Update (`update_slot_widget`) inkl. Scroll-Erhalt beim Drag & Drop im Regal-Visualisierer, Thread-Safety im Mobile-Server (inkl. Trockner-Direkttausch am Handy) und Bereinigung doppelter Speicher-/UI-Aufrufe.
- [x] **🎨 UX, Dark-Mode & Komfort:** Theme-sensitives Highlighting für Nachbestell-Warnungen (`alert`), Prozentanzeige beim Restgewicht in der Tabelle (`640g (64%)`), aufklappbare Sektion für Kalibrierungs-/Slicer-Felder in der linken Seitenleiste (`CollapsibleFrame`), Live-Statusleiste am unteren Tabellenrand (aktive Spulen, Gesamtgewicht in kg, Lagerwert in €, Einkaufsliste), direkter `↩️`-Undo-Button in der oberen Leiste sowie globale Tastenkürzel (`Strg+F` Suche, `Strg+N` Neu, `Strg+S` Speichern, `Strg+Z` Undo-Stack, `Entf` Löschen, `F5` Refresh).
- [x] **🛡️ Auto-Updater & PyInstaller Isolation Fix:** Bereinigung aller `_MEI`/`PYI`/`TCL_LIBRARY`-Umgebungsvariablen und `_MEI`-Pfad-Einträge beim Start des Updaters sowie deterministisches Pillow-Packaging im GitHub-Actions-Build (verhindert `Security validation failure` und `ImportError: The _imaging extension was built for another version of Pillow`).
- [x] **📂 Projektbaum-Übersichtlichkeit:** Beim Öffnen der Projektverwaltung und Projektauswahl sind standardmäßig nur die Oberordner sichtbar (Unterordner eingeklappt).

## ✅ Abgeschlossen (v2.5.0 - "The Multi-Select & Auto-Updater Patch")
- [x] **🖱️ Mehrfachauswahl im Projektplaner:** Mehrere Druckaufträge gleichzeitig per `Strg`/`Shift` auswählen, verschieben oder löschen.
- [x] **⚡ Verbesserter Auto-Updater:** Zuverlässige Erkennung und Ausführung von Setup-Installern (`VibeSpool_Setup.exe`) und Standalone-Binaries.

## ✅ Abgeschlossen (v2.3.0 - "The Custom Label & Project Module Update")
- [x] **🏷️ Eigene Label-Größe & dynamische Skalierung:** Breite und Höhe in mm im Label Creator konfigurierbar, inklusive proportionaler Skalierung (Schriften und QR-Code), automatischer Orientierungsanpassung (Horizontal/Vertikal) und verzerrungsfreier Live-Vorschau.
- [x] **👁️ System-Vorschau für Labels:** Neues Feature zum schnellen Öffnen eines hochauflösenden Label-Entwurfs direkt im Standard-Bildbetrachter des Betriebssystems vor dem Drucken.
- [x] **📄 DPI-korrekter PDF-Export:** Skaliert Labelraster im DIN A4-Export auf 300 DPI und Rollen-Labels im 1-Label-pro-Seite Modus auf exakte Millimeter-Abmessungen via 254.0 DPI (10px/mm).
- [x] **📂 Globaler Druckverlauf / Projektverwaltung:** Modular aktivierbare Projektverwaltung zur Organisation von Druckaufträgen in Gruppen, Ordnern und Unterordnern (z. B. `Litophane / runde`). Muss in den Optionen erst aktiviert werden. Standardmäßig sind keine Projekte aktiv. 
- [x] **📊 Aggregierte Projekt-Statistiken:** Rekursive Aufsummierung von Auftragsanzahl, Filamentgewicht, Druckzeit und Kosten/Umsatz direkt im Projekt-Fenster und in einem neuen "Projekte"-Tab innerhalb des Finanz-Dashboard.

## ✅ Abgeschlossen (v2.2.2 - "The Search & Custom ID Patch")
- [x] **🧮 Quick-Cost Alphanumeric-ID-Fix:** Die Preisermittlung funktioniert nun auch bei selbst angelegten, alphanumerischen Spulen-IDs (z. B. `PLA-01`) fehlerfrei durch Umstellung der Regex-Filterung auf einen flexiblen Split-Mechanismus.
- [x] **🔍 Suchfunktion im Quick-Cost Rechner:** Spulenauswahl über ein neues, integriertes Suchfeld oberhalb des Dropdowns filtern, statt durch lange Listen scrollen zu müssen.
- [x] **🔍 Suchfunktion im Auftragsplaner:** Spulen in der Spulen-Auswahl für neue Aufträge über ein Suchfeld filtern und per Enter-Taste direkt zum Auftrag hinzufügen.

## ✅ Abgeschlossen (v2.2.0 - "The Multi-Printer, Custom Location & Smart-Match Update")
- [x] **🤖 Multi-Drucker-Verwaltung:** Dynamische Liste von Druckern (Bambu Lab & Klipper) in den Einstellungen anlegen, bearbeiten und löschen.
- [x] **🔌 AMS- & Spulen-Zuordnung pro Drucker:** Zuweisung von globalen AMS-Einheiten an bestimmte Drucker sowie Definition eines standardmäßigen Lagerorts (z. B. `P1S 2 Extern`) für die externe Spule.
- [x] **🧠 Intelligenteres Smart-Match (Cloud & Live-Sync):** Automatische und fehlerfreie Zuweisung von Druckjobs zu dem jeweiligen Drucker und seinen Slots (behebt die falsche Anzeige von `AMS 64 Slot 4` für die externe Spule `255`).
- [x] **🏠 Visualisierung leerer Zusatz-Orte:** Benutzerdefinierte Lagerorte werden im Regal-Visualisierer nun immer angezeigt (auch wenn sie leer sind), um Drag & Drop dorthin zu ermöglichen.
- [x] **🔄 Quick-Swap-Erweiterung:** Quick-Swap-Dialog um alle benutzerdefinierten Orte und das globale LAGER erweitert, ohne unerwünschte Spulenverdrängung bei unbeschränkten Zielen.
- [x] **⚡ Druckerspezifische Strom- & Verschleißkosten:** Konfiguration von Watt und Verschleiß pro Drucker im Settings-Editor, die prioritär im Smart-Match-Abzug verwendet werden.
- [x] **🖱️ Drag & Drop Auto-Scroll-Fix:** Robuster Scroll-Check im ShelfVisualizer und direktes Ausblenden des Vorschaufensters, um clunky Verhalten zu beheben.
- [x] **📋 Drucker-Auswahl & Kalkulation bei Aufträgen:** Auswahl des Druckers in der Warteschlange zur präzisen Kostenschätzung und zum verbrauchsabhängigen Abzug.
- [x] **🧮 Drucker-Auswahl im Quick-Cost Rechner:** Live-Kalkulation der Kosten basierend auf druckerspezifischen Parametern direkt im Schnellrechner.
- [x] **📊 Globale Druckhistorie-Aggregation:** Automatische Zusammenführung und Berechnung der tatsächlichen Druckkosten über alle Drucker hinweg.
- [x] **🧮 Quick-Cost Spulenpreis-Fix:** Zuverlässige Übernahme des Spulenpreises bei String-ID-Spulen.
- [x] **📋 Job-Abzug Layout-Fix:** Scrollbare Ansicht und sichtbare Buttons im Dialog "Erledigt & Abziehen".

## ✅ Abgeschlossen (v2.1.2 - "The Slicer, Time Split & Dashboard Filter Update")
- [x] **⏱️ Stunden/Minuten-Eingabe:** Präzise Eingabe von Stunden und Minuten bei Druckzeiten im Auftragsplaner und Job-Abzug (keine reinen Dezimalzahlen mehr).
- [x] **📂 3MF-Slicer-Import:** Direktes Auslesen der Druckzeit und des Filamentgewichts aus `.3mf`-Dateien (Metadata/slice_info.config von Bambu/OrcaSlicer) mit neuem verständlichen Hinweis bei unsliced Modelldateien.
- [x] **📊 Responsive Analytics & Dashboard-Filter:** Filter-Bar für Hersteller, Material und Farbe im Analytics-Dashboard. KPIs, Verbrauchs-Diagramm und globale Historie reagieren live auf Filter. 4 neue Tabs (Material, Hersteller, Farbe, Detailliert).
- [x] **🎨 Farb-Mapping & Modifikator-Shading:** Sofortige Konvertierung von eingegebenen Hexcodes (z.B. `#FFFF00`) in Farbnamen. Dynamische Berechnung von Farb-Schattierungen (z.B. dunkelblau, hellgrün, jadeweiß, silk rot) zur Vermeidung von unerwünschten zweifarbigen Spulen-Darstellungen.

## ✅ Abgeschlossen (v2.1.1 - "The Planner, Quick Cost & Visualizer Update")
- [x] **📝 Flexibler Auftragsplaner:** Zuweisung mehrerer Spulen mit individueller Grammvorgabe und geplanter Druckzeit sowie Live-Preisanzeige. Pre-fill beim anschließenden Abzug.
- [x] **🧮 Multi-Spool Quick Cost:** Der Schnellrechner unterstützt nun beliebig viele Spulenzeilen.
- [x] **🤖 AMS Pinning:** Optionale Fixierung der AMS-Einheiten am oberen Fensterrand im Regal-Visualisierer (persistiert in Einstellungen).
- [x] **📊 Finanz-Grouping:** Kombinierte Aggregations-Ansichten (z.B. Marke & Farbe) im Bestands-Dashboard.

## ✅ Abgeschlossen (v2.0.3 - "The Time Machine & Security Update")
- [x] **🔐 Sicherer Browser-Login (OAuth2):** Umstellung der Bambu-API auf den offiziellen MakerWorld-Login via Webbrowser (Port 8080 Listener).
- [x] **🕰️ Smart AMS Memory:** Hintergrund-Snapshots der AMS-Belegung in `ams_snapshots.json`. Cloud-Syncs suchen nun nach historischen AMS-Belegungen.
- [x] **📝 Print-Queue Flexibilität:** Aufträge können nun als "Erledigt" markiert werden, ohne dass Filament aus dem Lager abgezogen wird.
- [x] **📦 Professionelles Windows Setup:** Umstellung der portablen `.exe` auf einen echten Windows-Installer (via Inno Setup) inkl. Startmenü-Einträgen und Desktop-Icon.
- [x] **🌈 Rainbow-Farben:** Dynamisches Generieren von 6-farbigen Icons für Spulen mit dem Namen "Rainbow" oder "Regenbogen".

## ✅ Abgeschlossen (v2.0.1 - "The Pop-up Killer & Print Queue Update")
- [x] **UX-EVALUATION & Refactoring:** Pop-up-Fenster in dynamische, verschiebbare Side-Panels (PanedWindow) umgebaut, um die "Pop-up-Flut" zu stoppen.
- [x] **Lager-Logik (Grid-Naming V2):** Raster-basiertes Naming für Regal-Fächer UND Slots inkl. magischer Hintergrund-Umbuchung von Spulen.
- [x] **📝 Auftrags-Planer (Print Queue & MES):** Neues Planungs-Tool für kommende Drucke. Zuweisung von Kunde/Titel, Modell-Links, Spulen und Notizen.
- [x] **BUGFIX:** Nozzle- und Bed-Temp Felder verdoppeln ihre Werte beim Laden nicht mehr.
- [x] **UX-FIX:** Systematische Prüfung aller Pop-up-Fenster: Buttons hart an den unteren Rand gekoppelt.

## ✅ Abgeschlossen (v2.0.0 - "The Cost Center & Enterprise Update")
- [x] **Globales Cost Center:** Vollständige Historie aller Drucke.
- [x] **Gewerbe-Kalkulation (Marge & Verschleiß):** Berechnung von Maschinenabnutzung und Marge.
- [x] **Auto-Heal & Retro-Fit:** Einträge in der Historie können nachträglich bearbeitet werden.
- [x] **Individuelles Leergewicht (Einweg-Spulen)**
- [x] **Omni-Live-Suche**
- [x] **🧮 Quick-Cost Rechner**

## 🚀 Priorität 1: Next Steps (v2.6+)
- [ ] **📚 Globale Filament-Datenbank (Bake-in):** Integrierte Datenbank für bekannte Hersteller-Filamente, die per Klick (inkl. Leergewicht, Drucktemperaturen und Shop-Link) ins eigene Lager kopiert werden können (z. B. kompatibel mit dem offenen SpoolmanDB-Format inkl. optionalem 1-Klick-Update über GitHub).
- [ ] **🎨 Custom Label Designer:** Baukasten zum freien Gestalten von Etiketten (Logos hinzufügen, Schriftarten ändern, benutzerdefinierte Felder, Drucker-Presets wie Brother/Niimbot/Dymo).

## 🔮 Langzeit-Vision (v3.0)
- [ ] **📂 3MF Deep-Dive FTP Parsing:** Automatisches Auslesen der Gewichte pro Slot direkt vom Drucker-Speicher.