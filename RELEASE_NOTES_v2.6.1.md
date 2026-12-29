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

### 4. ⚡ Vereinfachtes Anlegen neuer Filamente
* **⚡ Schnell-Vorlage (`Vorlage`):** Übernimmt Marke, Material, Effekt, Leerspule, Kapazität, Preis, Lieferant, Shop-Link und Temperaturen per Klick aus einer vorhandenen Spule im Bestand und setzt den Fokus direkt ins Farbfeld.
* **⚖️ Automatisches Brutto-Vollgewicht:** Beim Anlegen einer neuen Spule wird `Brutto = Kapazität + Leergewicht` automatisch berechnet, sobald Leerspule oder Kapazität gewählt werden – manuell eingetippte Waagenwerte werden dabei niemals überschrieben. Der Button `⚖️ Voll` berücksichtigt nun auch individuelle Einweg-Leergewichte.
* **📍 Nächster freier Platz:** Neuer **`📍 Frei`**-Button neben *Slot / Nr.* springt automatisch auf den nächsten freien Platz im gewählten Regal oder AMS.
* **Stückzahl-Anlage (`1–20`):** Neue kompakte Stückzahl-Spinbox direkt neben *Neu Hinzufügen* legt mehrere identische Spulen auf einmal mit fortlaufenden IDs und aufeinanderfolgenden freien Regalplätzen (inkl. gemeinsamem Undo-Schritt) an.

### 5. 🚀 Performance-Optimierungen
* **Schnelleres Tabellen-Rendering & Sortieren:** O(1)-Lookup-Map für Spulen-Leergewichte, `@lru_cache` für Farb-Parsing (`get_colors_from_text`), Single-Pass-Berechnung für Tabelle & Statusleiste sowie gecachte Treeview-Tag-Konfiguration.
* **Schnellere Live-Suche:** Die Omni-Suche schließt große Druck-Logbücher (`history`) aus, wodurch die Suche auch bei umfangreicher Historie flüssig bleibt.
* **Schnellerer Programmstart:** Ungenutzte Top-Level-Imports (`zipfile`, `http.server`, `socketserver`, `pystray`, `csv`, `qrcode`, `BambuCloudAPI`, `urllib.request`) aus `filament_gui.py` entfernt bzw. lazy geladen.
