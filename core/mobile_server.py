import http.server
import json
import logging
import re
import secrets
import socket
import threading
from urllib.parse import parse_qs, urlparse

from core.logic import calculate_net_weight, parse_shelves_string

logger = logging.getLogger("vibespool.mobile_server")


def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


MOBILE_HTML = """<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <title>VibeSpool Companion</title>
    <script src="https://unpkg.com/html5-qrcode@2.3.8/html5-qrcode.min.js" defer></script>
    <script src="https://cdn.jsdelivr.net/npm/tesseract.js@4.1.1/dist/tesseract.min.js" defer></script>
    <style>
        * { box-sizing: border-box; }
        body { background-color: #1c1c1e; color: #f5f5f7; font-family: -apple-system, 'Segoe UI', sans-serif; margin: 0; padding: 0; }
        .header { background: #141416; padding: 14px 16px; box-shadow: 0 2px 6px rgba(0,0,0,0.45); display: flex; justify-content: space-between; align-items: center; }
        h1 { font-size: 19px; margin: 0; color: #0a84ff; }
        .badge-secure { font-size: 12px; color: #34c759; background: rgba(52,199,89,0.15); padding: 4px 8px; border-radius: 999px; }

        .tabs { display: flex; background: #2c2c2e; border-bottom: 1px solid #3a3a3c; }
        .tab-btn { flex: 1; padding: 13px 6px; background: none; border: none; color: #aeaeb2; font-size: 13px; font-weight: 600; cursor: pointer; border-bottom: 3px solid transparent; }
        .tab-btn.active { color: #ffffff; border-bottom: 3px solid #0a84ff; }

        .content { padding: 16px; max-width: 560px; margin: 0 auto; }
        .tab-content { display: none; }
        .tab-content.active { display: block; }

        .card { background: #2c2c2e; padding: 14px; border-radius: 12px; margin-bottom: 14px; text-align: left; }
        .btn-scan { display: block; text-align: center; background-color: #0a84ff; color: white; font-size: 17px; font-weight: 700; padding: 15px 20px; border-radius: 12px; cursor: pointer; box-shadow: 0 4px 10px rgba(0,0,0,0.3); width: 100%; }
        .btn-scan:active { background-color: #0066cc; }
        input[type="file"] { display: none; }

        #status { margin-bottom: 14px; padding: 12px 14px; border-radius: 10px; background: #2c2c2e; font-weight: 600; display: none; white-space: pre-line; text-align: left; }
        .success { background: #248a3d !important; color: white; }
        .error { background: #c9342b !important; color: white; }

        #auth-gate { display: none; }
        #dashboard { display: none; }

        .dash-title { color: #0a84ff; font-size: 18px; margin: 0 0 6px 0; font-weight: 700; }
        .dash-meta { font-size: 14px; color: #d1d1d6; margin-bottom: 12px; line-height: 1.5; }
        .section-lbl { font-size: 12px; text-transform: uppercase; letter-spacing: 0.5px; color: #aeaeb2; margin: 12px 0 6px 0; font-weight: 700; }

        .control-group { margin-bottom: 10px; display: flex; gap: 8px; }
        .control-group input, .control-group select { flex: 1; min-width: 0; padding: 11px 12px; font-size: 15px; border-radius: 8px; border: 1px solid #48484a; background: #1c1c1e; color: white; }
        .btn-action { padding: 11px 14px; font-size: 14px; font-weight: 700; border: none; border-radius: 8px; color: white; cursor: pointer; white-space: nowrap; }
        .btn-blue { background: #0a84ff; }
        .btn-red { background: #d9534f; }
        .btn-green { background: #28a745; }
        .btn-orange { background: #e67e22; }
        .btn-gray { background: #48484a; }

        .quick-grid { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 10px; }
        .quick-btn { flex: 1 1 calc(50% - 8px); min-width: 110px; padding: 11px 8px; font-size: 13px; font-weight: 700; border: none; border-radius: 8px; color: white; cursor: pointer; text-align: center; }

        .search-item { background: #1c1c1e; border: 1px solid #3a3a3c; border-radius: 10px; padding: 11px 12px; margin-bottom: 8px; cursor: pointer; display: flex; justify-content: space-between; align-items: center; gap: 10px; }
        .search-item:active { background: #3a3a3c; }
        .search-name { font-weight: 700; font-size: 14px; color: #ffffff; }
        .search-sub { font-size: 12px; color: #aeaeb2; margin-top: 3px; }
        .search-weight { font-weight: 700; font-size: 14px; color: #0a84ff; white-space: nowrap; }

        #btn-reset { width: 100%; padding: 14px; background: #48484a; color: white; font-size: 16px; font-weight: 700; border: none; border-radius: 10px; margin-top: 12px; cursor: pointer; }
        .instruction-box { background: #2c2c2e; padding: 16px; border-radius: 12px; text-align: left; line-height: 1.55; margin-bottom: 14px; border-left: 4px solid #0a84ff; }
        .instruction-box ol { padding-left: 20px; margin: 8px 0; }
    </style>
</head>
<body>
    <div class="header">
        <h1 id="main-title">📱 VibeSpool Companion</h1>
        <span class="badge-secure" id="auth-badge">🔒 Verbunden</span>
    </div>

    <div class="tabs" id="tab-container">
        <button class="tab-btn active" id="btn-tab-scan" onclick="switchTab('scan')">🔍 Scannen</button>
        <button class="tab-btn" id="btn-tab-search" onclick="switchTab('search')">📋 Bestand</button>
        <button class="tab-btn" id="btn-tab-new" onclick="switchTab('new')">➕ Barcode</button>
    </div>

    <div class="content">
        <div id="status"></div>

        <div id="auth-gate" class="card">
            <p style="margin-top:0; font-weight:700;">🔒 Zugriffs-Token erforderlich</p>
            <p style="font-size:13px; color:#aeaeb2;">Scanne den QR-Code in VibeSpool unter <b>📱 Handy</b> oder gib den angezeigten Session-Token ein:</p>
            <div class="control-group">
                <input type="text" id="input-token" placeholder="Session-Token">
                <button class="btn-action btn-blue" onclick="saveManualToken()">Verbinden</button>
            </div>
        </div>

        <div id="tab-scan" class="tab-content active">
            <label class="btn-scan" id="scan-trigger-1">
                📷 Etikett / QR scannen
                <input type="file" class="qr-input-file" accept="image/*" capture="environment">
            </label>

            <div class="card" style="margin-top: 14px;">
                <div class="section-lbl" style="margin-top:0;">ID oder Barcode manuell eingeben</div>
                <div class="control-group" style="margin-bottom:0;">
                    <input type="text" id="manual-id" placeholder="z.B. 42 oder PLA-01">
                    <button class="btn-action btn-green" onclick="searchManual()">Öffnen</button>
                </div>
            </div>
        </div>

        <div id="tab-search" class="tab-content">
            <div class="card">
                <div class="section-lbl" style="margin-top:0;">Bestand durchsuchen (auch offline im WLAN)</div>
                <div class="control-group" style="margin-bottom:0;">
                    <input type="text" id="inv-search-input" placeholder="Marke, Material, Farbe, Ort..." oninput="debouncedInventorySearch()">
                    <button class="btn-action btn-blue" onclick="runInventorySearch()">Suchen</button>
                </div>
            </div>
            <div id="search-results"></div>
        </div>

        <div id="tab-new" class="tab-content">
            <div class="instruction-box">
                <strong style="color:white; font-size: 16px;">Hersteller-Barcode an PC senden:</strong>
                <ol style="color:#d1d1d6; font-size:14px;">
                    <li>Klicke am PC in VibeSpool auf <b>Neu</b> oder wähle eine Spule.</li>
                    <li>Scanne oder tippe hier den Strichcode der Verpackung ein.</li>
                </ol>
                <p style="color:#34c759; font-weight:700; margin:6px 0 0 0; font-size:14px;">👉 Der Code erscheint direkt im Barcode-Feld am PC!</p>
            </div>

            <label class="btn-scan" id="scan-trigger-2" style="background-color: #28a745;">
                📷 Barcode scannen
                <input type="file" class="qr-input-file" accept="image/*" capture="environment">
            </label>

            <div class="card" style="margin-top: 14px;">
                <div class="section-lbl" style="margin-top:0;">Code manuell abtippen</div>
                <div class="control-group" style="margin-bottom:0;">
                    <input type="text" id="manual-barcode" placeholder="z.B. 69532145...">
                    <button class="btn-action btn-green" onclick="submitManualBarcode()">Senden</button>
                </div>
            </div>
        </div>

        <div id="dashboard" class="card">
            <h3 class="dash-title" id="dash-title">Spule</h3>
            <div class="dash-meta" id="dash-meta"></div>
            <input type="hidden" id="current-id">

            <div class="section-lbl">⚡ 1-Tap Schnell-Umbuchung</div>
            <div class="quick-grid" id="quick-actions-grid"></div>

            <div class="section-lbl">⚖️ Schnell-Wiegen (Brutto-Gewicht auf Waage)</div>
            <div class="control-group">
                <input type="number" step="0.1" id="val-weigh" placeholder="Brutto in g (z.B. 742)">
                <button class="btn-action btn-blue" onclick="sendAction('weigh')">Wiegen</button>
            </div>

            <div class="section-lbl">➖ Verbrauch abziehen</div>
            <div class="control-group">
                <input type="number" step="0.1" id="val-usage" placeholder="Verbrauch in g (z.B. 45)">
                <button class="btn-action btn-red" onclick="sendAction('usage')">Abziehen</button>
            </div>

            <div class="section-lbl">📍 Anderer Regalplatz / Ort</div>
            <div class="control-group">
                <select id="val-loc"></select>
                <button class="btn-action btn-green" onclick="sendAction('move')">Umbuchen</button>
            </div>

            <button id="btn-reset" onclick="resetUI()">↩️ Zurück / Nächste Spule</button>
        </div>

        <div id="reader-hidden" style="display:none;"></div>
    </div>

    <script>
        const fileInputs = document.querySelectorAll('.qr-input-file');
        const statusDiv = document.getElementById('status');
        let currentTab = 'scan';
        let searchTimer = null;
        let authToken = '';

        function initToken() {
            const params = new URLSearchParams(window.location.search);
            const urlToken = (params.get('token') || '').trim();
            if (urlToken) {
                authToken = urlToken;
                try { sessionStorage.setItem('vibespool_token', urlToken); } catch (e) {}
            } else {
                try { authToken = (sessionStorage.getItem('vibespool_token') || '').trim(); } catch (e) {}
            }
            updateAuthUI();
        }

        function updateAuthUI() {
            const gate = document.getElementById('auth-gate');
            const badge = document.getElementById('auth-badge');
            if (!authToken) {
                gate.style.display = 'block';
                badge.textContent = '🔓 Token fehlt';
                badge.style.color = '#ff9f0a';
            } else {
                gate.style.display = 'none';
                badge.textContent = '🔒 Verbunden';
                badge.style.color = '#34c759';
            }
        }

        function saveManualToken() {
            const val = document.getElementById('input-token').value.trim();
            if (!val) return showStatus('Bitte einen gültigen Token eingeben.', 'error');
            authToken = val;
            try { sessionStorage.setItem('vibespool_token', val); } catch (e) {}
            updateAuthUI();
            hideStatus();
        }

        function apiHeaders(extra) {
            const h = Object.assign({}, extra || {});
            if (authToken) h['X-VibeSpool-Token'] = authToken;
            return h;
        }

        function showStatus(msg, cls) {
            statusDiv.style.display = 'block';
            statusDiv.className = cls || '';
            statusDiv.textContent = msg;
        }

        function hideStatus() {
            statusDiv.style.display = 'none';
            statusDiv.className = '';
            statusDiv.textContent = '';
        }

        function switchTab(tabId) {
            currentTab = tabId;
            ['scan', 'search', 'new'].forEach(t => {
                document.getElementById('tab-' + t).classList.remove('active');
                document.getElementById('tab-' + t).style.display = 'none';
                document.getElementById('btn-tab-' + t).classList.remove('active');
            });
            document.getElementById('dashboard').style.display = 'none';
            document.getElementById('tab-container').style.display = 'flex';

            const activeEl = document.getElementById('tab-' + tabId);
            activeEl.classList.add('active');
            activeEl.style.display = 'block';
            document.getElementById('btn-tab-' + tabId).classList.add('active');
            hideStatus();

            if (tabId === 'search') {
                runInventorySearch();
            }
        }

        function resetUI() {
            document.getElementById('dashboard').style.display = 'none';
            document.getElementById('tab-container').style.display = 'flex';
            switchTab(currentTab);
            document.getElementById('manual-id').value = '';
            document.getElementById('manual-barcode').value = '';
        }

        function renderSpoolDashboard(data) {
            ['scan', 'search', 'new'].forEach(t => {
                document.getElementById('tab-' + t).style.display = 'none';
            });
            document.getElementById('tab-container').style.display = 'none';
            hideStatus();

            document.getElementById('dashboard').style.display = 'block';
            document.getElementById('dash-title').textContent = '#' + data.id + ' ' + data.name;
            updateDashboardMeta(data.gross, data.net, data.location, data.pct);
            document.getElementById('current-id').value = String(data.id);
            document.getElementById('val-weigh').value = data.gross !== undefined ? String(data.gross) : '';
            document.getElementById('val-usage').value = '';

            // 1-Tap Schnellaktionen sicher per DOM-Nodes aufbauen (XSS-frei)
            const quickGrid = document.getElementById('quick-actions-grid');
            quickGrid.replaceChildren();
            (data.quick_actions || []).forEach(qa => {
                const btn = document.createElement('button');
                btn.type = 'button';
                btn.className = 'quick-btn ' + (qa.style || 'btn-blue');
                btn.textContent = qa.label;
                btn.addEventListener('click', () => sendAction('move', qa.val));
                quickGrid.appendChild(btn);
            });

            // Dropdown sicher per DOM-Nodes aufbauen (XSS-frei)
            const select = document.getElementById('val-loc');
            select.replaceChildren();
            const defaultOpt = document.createElement('option');
            defaultOpt.value = '';
            defaultOpt.textContent = '-- Neuen Ort wählen --';
            select.appendChild(defaultOpt);

            (data.locs || []).forEach(l => {
                const opt = document.createElement('option');
                opt.value = l.val;
                opt.textContent = l.label;
                select.appendChild(opt);
            });
        }

        function updateDashboardMeta(gross, net, location, pct) {
            const meta = document.getElementById('dash-meta');
            const pctTxt = (pct !== undefined && pct !== null) ? (' (' + pct + '%)') : '';
            meta.textContent = 'Rest (Netto): ' + net + ' g' + pctTxt + '  |  Brutto: ' + gross + ' g  |  Ort: ' + (location || '-');
        }

        function handleUnauthorized() {
            authToken = '';
            try { sessionStorage.removeItem('vibespool_token'); } catch (e) {}
            updateAuthUI();
            showStatus('🔒 Session-Token ungültig oder fehlt. Bitte QR-Code am PC neu scannen.', 'error');
        }

        function fetchDataFromServer(scanCode) {
            showStatus('Sende Anfrage an PC...', '');

            fetch('/scan?code=' + encodeURIComponent(scanCode), { headers: apiHeaders() })
                .then(response => {
                    if (response.status === 401) { handleUnauthorized(); return null; }
                    return response.json();
                })
                .then(data => {
                    if (!data) return;
                    if (data.status === 'ok') {
                        renderSpoolDashboard(data);
                    } else if (data.status === 'inserted') {
                        showStatus(data.msg, 'success');
                        setTimeout(resetUI, 2500);
                    } else {
                        showStatus('Fehler: ' + data.msg, 'error');
                    }
                }).catch(() => {
                    showStatus('Netzwerkfehler zum PC.', 'error');
                });
        }

        function debouncedInventorySearch() {
            clearTimeout(searchTimer);
            searchTimer = setTimeout(runInventorySearch, 180);
        }

        function runInventorySearch() {
            const q = document.getElementById('inv-search-input').value.trim();
            fetch('/search?q=' + encodeURIComponent(q), { headers: apiHeaders() })
                .then(response => {
                    if (response.status === 401) { handleUnauthorized(); return null; }
                    return response.json();
                })
                .then(data => {
                    if (!data) return;
                    const container = document.getElementById('search-results');
                    container.replaceChildren();
                    const items = data.items || [];
                    if (items.length === 0) {
                        const empty = document.createElement('div');
                        empty.className = 'card';
                        empty.style.color = '#aeaeb2';
                        empty.textContent = 'Keine passenden aktiven Spulen gefunden.';
                        container.appendChild(empty);
                        return;
                    }
                    items.forEach(item => {
                        const row = document.createElement('div');
                        row.className = 'search-item';
                        row.addEventListener('click', () => fetchDataFromServer(String(item.id)));

                        const left = document.createElement('div');
                        const title = document.createElement('div');
                        title.className = 'search-name';
                        title.textContent = '#' + item.id + ' ' + item.brand + ' ' + item.material + ' ' + item.color;
                        const sub = document.createElement('div');
                        sub.className = 'search-sub';
                        sub.textContent = '📍 ' + item.location;
                        left.appendChild(title);
                        left.appendChild(sub);

                        const right = document.createElement('div');
                        right.className = 'search-weight';
                        right.textContent = item.net + ' g';

                        row.appendChild(left);
                        row.appendChild(right);
                        container.appendChild(row);
                    });
                }).catch(() => {
                    showStatus('Netzwerkfehler bei der Bestandssuche.', 'error');
                });
        }

        function searchManual() {
            const val = document.getElementById('manual-id').value.trim();
            if (!val) return showStatus('Bitte eine ID eingeben!', 'error');
            fetchDataFromServer(val);
        }

        function submitManualBarcode() {
            const val = document.getElementById('manual-barcode').value.trim();
            if (!val) return showStatus('Bitte einen Barcode eingeben!', 'error');
            fetchDataFromServer(val);
        }

        function sendAction(actionType, explicitVal) {
            const id = document.getElementById('current-id').value;
            let val = explicitVal !== undefined ? explicitVal : '';

            if (actionType === 'usage') {
                val = document.getElementById('val-usage').value.trim();
                if (!val) return showStatus('Bitte Verbrauch in Gramm eingeben!', 'error');
            } else if (actionType === 'weigh') {
                val = document.getElementById('val-weigh').value.trim();
                if (!val) return showStatus('Bitte Brutto-Gewicht eingeben!', 'error');
            } else if (actionType === 'move') {
                if (!val) val = document.getElementById('val-loc').value;
                if (!val) return showStatus('Bitte einen Zielort auswählen!', 'error');
            }

            fetch('/action', {
                method: 'POST',
                headers: apiHeaders({ 'Content-Type': 'application/json' }),
                body: JSON.stringify({ id: id, action: actionType, val: val })
            })
                .then(res => {
                    if (res.status === 401) { handleUnauthorized(); return null; }
                    return res.json();
                })
                .then(data => {
                    if (!data) return;
                    if (data.status === 'ok') {
                        showStatus('✅ ' + (data.msg || 'Erfolgreich gespeichert!'), 'success');
                        if (actionType === 'usage') document.getElementById('val-usage').value = '';
                        if (data.net !== undefined && data.gross !== undefined) {
                            updateDashboardMeta(data.gross, data.net, data.location, data.pct);
                            document.getElementById('val-weigh').value = String(data.gross);
                        }
                    } else {
                        showStatus('⚠️ ' + (data.msg || 'Aktion abgelehnt.'), 'error');
                    }
                }).catch(() => {
                    showStatus('Netzwerkfehler beim Speichern.', 'error');
                });
        }

        async function performOCR(imageCanvas) {
            if (typeof Tesseract === 'undefined') {
                showStatus('Kein QR/Barcode erkannt (Offline-Modus: OCR nicht verfügbar – bitte ID manuell eingeben oder Tab "Bestand" nutzen).', 'error');
                return;
            }
            showStatus('Kein Barcode erkannt. Prüfe gedruckten Text (OCR)...', '');
            try {
                const result = await Tesseract.recognize(imageCanvas, 'deu+eng', {
                    logger: m => {
                        if (m.status === 'recognizing') {
                            showStatus('OCR Analyse: ' + Math.round(m.progress * 100) + '%', '');
                        }
                    }
                });

                const fullText = result.data.text || '';
                const match = fullText.match(/(?:VibeSpool\\s*(?:ID|1D|lD|I0)?|\\b(?:ID|1D|lD|I0))\\s*[:=_\\-\\.]*\\s*([a-zA-Z0-9-]+)/i);

                if (match && match[1]) {
                    const foundId = match[1].trim();
                    showStatus('Text erkannt: ID ' + foundId + ' - Lade Daten...', '');
                    fetchDataFromServer(foundId);
                } else {
                    showStatus('Kein Strichcode/QR oder VibeSpool-Text gefunden.\\n\\nKamera las:\\n' + fullText.trim(), 'error');
                }
            } catch (e) {
                showStatus('Fehler bei der Texterkennung.', 'error');
            }
        }

        fileInputs.forEach(input => {
            input.addEventListener('change', e => {
                if (e.target.files.length === 0) return;
                const file = e.target.files[0];

                if (typeof Html5Qrcode === 'undefined') {
                    showStatus('Offline-Modus: Kamera-Decoder nicht geladen. Nutze bitte manuelle ID oder den Tab "📋 Bestand".', 'error');
                    e.target.value = '';
                    return;
                }

                showStatus('Bild wird analysiert (Suche Strichcode / QR)...', '');
                const html5QrCode = new Html5Qrcode('reader-hidden');
                html5QrCode.scanFile(file, true)
                    .then(decodedText => {
                        showStatus('Code erkannt! (' + decodedText + ')', 'success');
                        fetchDataFromServer(decodedText);
                    })
                    .catch(() => {
                        const reader = new FileReader();
                        reader.onload = function(event) {
                            const img = new Image();
                            img.onload = function() {
                                const canvas = document.createElement('canvas');
                                let w = img.width, h = img.height;
                                if (w > h && w > 800) { h *= 800 / w; w = 800; }
                                else if (h > 800) { w *= 800 / h; h = 800; }
                                canvas.width = w; canvas.height = h;
                                canvas.getContext('2d').drawImage(img, 0, 0, w, h);
                                performOCR(canvas);
                            };
                            img.src = event.target.result;
                        };
                        reader.readAsDataURL(file);
                    });

                e.target.value = '';
            });
        });

        initToken();
    </script>
</body>
</html>
"""


def _build_spool_payload(app_inst, item):
    spool_id = item["id"]
    custom_locs = [x.strip() for x in app_inst.settings.get("custom_locs", "").split(",") if x.strip()]
    num_ams = int(app_inst.settings.get("num_ams", 1) or 0)

    # 1-Tap Schnellaktionen (Trockner, AMS 1..N, Lager, Leer)
    quick_actions = []
    for c_loc in custom_locs:
        quick_actions.append({"label": f"🔥 {c_loc}", "val": f"{c_loc}|-", "style": "btn-orange"})
    for a in range(1, min(num_ams, 2) + 1):
        for s in range(1, 5):
            quick_actions.append({"label": f"🤖 AMS {a}-{s}", "val": f"AMS {a}|{s}", "style": "btn-blue"})
    quick_actions.append({"label": "📦 Ins Lager", "val": "LAGER|-", "style": "btn-green"})
    quick_actions.append({"label": "🚮 Als LEER", "val": "VERBRAUCHT|-", "style": "btn-red"})

    locs = [
        {"label": "📦 Ins LAGER", "val": "LAGER|-"},
        {"label": "🚮 Als LEER markieren", "val": "VERBRAUCHT|-"},
    ]
    for c_loc in custom_locs:
        locs.append({"label": f"🔥 {c_loc} (Direkt-Tausch)", "val": f"{c_loc}|-"})

    parsed_shelves = parse_shelves_string(app_inst.settings.get("shelves", "REGAL|4|8"))
    lbl_r = app_inst.settings.get("label_row", "Fach")
    lbl_c = app_inst.settings.get("label_col", "Slot")
    all_names = app_inst.settings.get("shelf_names_v2", {})
    is_double = app_inst.settings.get("double_depth", False)

    for sh in parsed_shelves:
        name = sh["name"]
        s_names = all_names.get(name, {})
        for r in range(1, sh["rows"] + 1):
            row_n = s_names.get(str(r), f"{lbl_r} {r}")
            for c in range(1, sh["cols"] + 1):
                if is_double:
                    locs.append({"label": f"{name} {row_n} - {lbl_c} {c} (V)", "val": f"{name}|{row_n} - {lbl_c} {c} (V)"})
                    locs.append({"label": f"{name} {row_n} - {lbl_c} {c} (H)", "val": f"{name}|{row_n} - {lbl_c} {c} (H)"})
                else:
                    locs.append({"label": f"{name} {row_n} - {lbl_c} {c}", "val": f"{name}|{row_n} - {lbl_c} {c}"})

    for a in range(1, num_ams + 1):
        for s in range(1, 5):
            locs.append({"label": f"AMS {a} Slot {s}", "val": f"AMS {a}|{s}"})

    gross_val = round(float(str(item.get("weight_gross", "0")).replace(",", ".") or 0.0), 1)
    net_w = calculate_net_weight(gross_val, item.get("spool_id", -1), app_inst.spools, item.get("empty_weight"))
    try:
        cap = float(item.get("capacity", 1000) or 1000)
        pct = max(0, int(round((net_w / cap) * 100))) if cap > 0 else 0
    except (ValueError, TypeError):
        pct = 0
    loc_disp = f"{item.get('type', '')} {item.get('loc_id', '')}".strip()

    return {
        "status": "ok",
        "id": spool_id,
        "name": f"{item.get('brand', '')} {item.get('material', '')} {item.get('color', '')}".strip(),
        "gross": gross_val,
        "net": int(net_w),
        "pct": pct,
        "location": loc_disp,
        "quick_actions": quick_actions,
        "locs": locs,
    }


class MobileScannerHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_json(self, status_code, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _is_authorized(self, query_params=None):
        expected = getattr(self.server, "auth_token", None)
        if not expected:
            return True
        provided = (self.headers.get("X-VibeSpool-Token") or "").strip()
        if not provided and query_params:
            provided = (query_params.get("token", [""])[0] or "").strip()
        return secrets.compare_digest(provided, expected)

    def do_GET(self):
        try:
            parsed_path = urlparse(self.path)
            query = parse_qs(parsed_path.query)

            if parsed_path.path == "/favicon.ico":
                self.send_response(204)
                self.end_headers()
                return

            if parsed_path.path == "/":
                body = MOBILE_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return

            if parsed_path.path == "/action":
                self._send_json(405, {"status": "error", "msg": "Bitte POST /action verwenden."})
                return

            if not self._is_authorized(query):
                self._send_json(401, {"status": "error", "msg": "Ungültiger oder fehlender Session-Token."})
                return

            app_inst = getattr(self.server, "app_instance", None)

            if parsed_path.path == "/scan":
                code = query.get("code", [""])[0]
                response_data = {"status": "error", "msg": "Spule nicht in der Datenbank."}

                if code and app_inst:
                    clean_code = code.strip()
                    inv_snapshot = list(app_inst.inventory)

                    item = next(
                        (i for i in inv_snapshot if str(i.get("barcode", "")).strip().lower() == clean_code.lower() and clean_code != ""),
                        None,
                    )
                    if not item:
                        match = re.search(r"(?:ID|1D|lD|VibeSpool)[\s:=_\-\.]*([a-zA-Z0-9-]+)", clean_code, re.IGNORECASE)
                        extracted_id = match.group(1) if match else clean_code
                        item = next((i for i in inv_snapshot if str(i.get("id")) == str(extracted_id)), None)

                    if item:
                        app_inst.root.after(0, lambda c=code: app_inst.process_mobile_scan(c))
                        response_data = _build_spool_payload(app_inst, item)
                    else:
                        app_inst.root.after(0, lambda c=clean_code: app_inst.process_unknown_scan(c))
                        response_data = {
                            "status": "inserted",
                            "msg": f"✅ Barcode erfolgreich am PC eingetragen!\n\n[{clean_code}]",
                        }

                self._send_json(200, response_data)
                return

            if parsed_path.path == "/search":
                q = (query.get("q", [""])[0] or "").strip().lower()
                words = q.split() if q else []
                results = []
                if app_inst:
                    for item in list(app_inst.inventory):
                        if item.get("type") == "VERBRAUCHT":
                            continue
                        haystack = " ".join(
                            str(item.get(k, "")) for k in ("id", "brand", "material", "color", "subtype", "type", "loc_id", "barcode")
                        ).lower()
                        if words and not all(w in haystack for w in words):
                            continue
                        net_w = calculate_net_weight(
                            item.get("weight_gross", "0"), item.get("spool_id", -1), app_inst.spools, item.get("empty_weight")
                        )
                        color_clean = re.sub(r"\s*\(\s*#[0-9a-fA-F]{6}\s*\)", "", str(item.get("color", ""))).strip()
                        results.append({
                            "id": item.get("id"),
                            "brand": item.get("brand", ""),
                            "material": item.get("material", ""),
                            "color": color_clean,
                            "location": f"{item.get('type', '')} {item.get('loc_id', '')}".strip(),
                            "net": int(net_w),
                        })
                        if len(results) >= 40:
                            break
                self._send_json(200, {"status": "ok", "items": results})
                return

            self._send_json(404, {"status": "error", "msg": "Endpunkt nicht gefunden."})

        except Exception as e:
            logger.exception("Webserver GET-Fehler abgefangen")
            try:
                self._send_json(500, {"status": "error", "msg": f"VibeSpool Server Fehler: {e}"})
            except Exception:
                pass

    def do_POST(self):
        try:
            parsed_path = urlparse(self.path)
            query = parse_qs(parsed_path.query)

            if not self._is_authorized(query):
                self._send_json(401, {"status": "error", "msg": "Ungültiger oder fehlender Session-Token."})
                return

            if parsed_path.path != "/action":
                self._send_json(404, {"status": "error", "msg": "Endpunkt nicht gefunden."})
                return

            content_length = int(self.headers.get("Content-Length", "0") or 0)
            if content_length <= 0 or content_length > 65536:
                self._send_json(400, {"status": "error", "msg": "Ungültige Anfragegröße."})
                return

            raw_body = self.rfile.read(content_length)
            try:
                body = json.loads(raw_body.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                self._send_json(400, {"status": "error", "msg": "Ungültiges JSON-Format."})
                return

            spool_id = str(body.get("id", "")).strip()
            action = str(body.get("action", "")).strip()
            val = str(body.get("val", "")).strip()

            app_inst = getattr(self.server, "app_instance", None)
            if not (app_inst and spool_id and action):
                self._send_json(400, {"status": "error", "msg": "Unvollständige Aktionsdaten."})
                return

            inv_snapshot = list(app_inst.inventory)
            item = next((i for i in inv_snapshot if str(i.get("id")) == spool_id), None)
            if not item:
                self._send_json(404, {"status": "error", "msg": f"Spule #{spool_id} nicht gefunden."})
                return

            curr_gross = float(str(item.get("weight_gross", "0")).replace(",", ".") or 0.0)
            new_gross = curr_gross
            new_loc_disp = f"{item.get('type', '')} {item.get('loc_id', '')}".strip()

            if action == "move" and "|" in val:
                target_type, target_loc = val.split("|", 1)
                custom_locs = [x.strip() for x in app_inst.settings.get("custom_locs", "").split(",") if x.strip()]
                if target_type in custom_locs:
                    existing_custom = next(
                        (i for i in inv_snapshot if i.get("type") == target_type and str(i.get("id")) != spool_id),
                        None,
                    )
                    if existing_custom:
                        app_inst.root.after(0, lambda s=spool_id, tt=target_type, tl=target_loc, ec=existing_custom: app_inst.process_mobile_swap(s, tt, tl, ec))
                        msg = f"Direkt-Tausch mit #{existing_custom.get('id')} in {target_type}!"
                    else:
                        app_inst.root.after(0, lambda s=spool_id, a=action, v=val: app_inst.process_mobile_action(s, a, v))
                        msg = f"In {target_type} umgebucht!"
                    new_loc_disp = f"{target_type} {target_loc}".strip()
                else:
                    col = app_inst.check_location_collision(target_type, target_loc, ignore_id=spool_id)
                    if col and target_type.startswith("AMS"):
                        app_inst.root.after(0, lambda s=spool_id, tt=target_type, tl=target_loc, c=col: app_inst.process_mobile_swap(s, tt, tl, c))
                        msg = f"Quick-Swap in {target_type} Slot {target_loc}!"
                        new_loc_disp = f"{target_type} {target_loc}".strip()
                    elif col:
                        self._send_json(
                            409,
                            {
                                "status": "error",
                                "msg": f"Platz bereits belegt durch #{col['id']} {col.get('brand', '')} {col.get('color', '')}",
                            },
                        )
                        return
                    else:
                        app_inst.root.after(0, lambda s=spool_id, a=action, v=val: app_inst.process_mobile_action(s, a, v))
                        msg = f"Umgebucht nach {target_type} {target_loc}!"
                        new_loc_disp = f"{target_type} {target_loc}".strip()

            elif action == "usage":
                try:
                    used = float(val.replace(",", "."))
                except ValueError:
                    self._send_json(400, {"status": "error", "msg": "Ungültiges Gewicht."})
                    return
                if used <= 0:
                    self._send_json(400, {"status": "error", "msg": "Verbrauch muss größer als 0 g sein."})
                    return
                new_gross = round(max(0.0, curr_gross - used), 1)
                app_inst.root.after(0, lambda s=spool_id, a=action, v=val: app_inst.process_mobile_action(s, a, v))
                msg = f"{used:.1f}g abgezogen!"

            elif action == "weigh":
                try:
                    weighed = float(val.replace(",", "."))
                except ValueError:
                    self._send_json(400, {"status": "error", "msg": "Ungültiges Brutto-Gewicht."})
                    return
                if weighed < 0:
                    self._send_json(400, {"status": "error", "msg": "Gewicht darf nicht negativ sein."})
                    return
                new_gross = round(weighed, 1)
                app_inst.root.after(0, lambda s=spool_id, a=action, v=val: app_inst.process_mobile_action(s, a, v))
                msg = f"Brutto-Gewicht auf {new_gross:.1f}g gesetzt!"

            else:
                self._send_json(400, {"status": "error", "msg": f"Unbekannte Aktion: {action}"})
                return

            new_net = calculate_net_weight(new_gross, item.get("spool_id", -1), app_inst.spools, item.get("empty_weight"))
            try:
                cap = float(item.get("capacity", 1000) or 1000)
                pct = max(0, int(round((new_net / cap) * 100))) if cap > 0 else 0
            except (ValueError, TypeError):
                pct = 0

            self._send_json(
                200,
                {
                    "status": "ok",
                    "msg": msg,
                    "gross": new_gross,
                    "net": int(new_net),
                    "pct": pct,
                    "location": new_loc_disp,
                },
            )

        except Exception as e:
            logger.exception("Webserver POST-Fehler abgefangen")
            try:
                self._send_json(500, {"status": "error", "msg": f"VibeSpool Server Fehler: {e}"})
            except Exception:
                pass


def start_mobile_server(app_inst, port=8289):
    handler = MobileScannerHandler
    try:
        http.server.ThreadingHTTPServer.allow_reuse_address = True
        httpd = http.server.ThreadingHTTPServer(("", port), handler)
        token = getattr(app_inst, "mobile_auth_token", None) or secrets.token_urlsafe(6)
        setattr(app_inst, "mobile_auth_token", token)
        setattr(httpd, "app_instance", app_inst)
        setattr(httpd, "auth_token", token)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        return httpd
    except Exception as e:
        logger.warning("Mobile-Webserver konnte nicht starten: %s", e)
        return None
