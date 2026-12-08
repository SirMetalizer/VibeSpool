import json
import logging
import os
import threading
import time

from core.logic import calculate_net_weight
from core.utils import save_json

logger = logging.getLogger("vibespool.ha_mqtt")


def build_ha_mqtt_payload(inventory, spools):
    """Erstellt den Home-Assistant-Status-Payload aus Bestand und Leerspulen."""
    total_spools = 0
    total_net_weight = 0
    low_spools = []
    ams_data = {}

    for item in inventory:
        if item.get("type") == "VERBRAUCHT":
            continue
        total_spools += 1
        net = calculate_net_weight(item.get("weight_gross", "0"), item.get("spool_id", -1), spools, item.get("empty_weight"))
        total_net_weight += net

        if 0 < net < 100:
            low_spools.append({
                "id": item["id"],
                "name": f"{item.get('brand', '')} {item.get('color', '')}",
                "net": int(net),
                "loc": f"{item.get('type', '')} {item.get('loc_id', '')}",
            })

        loc_type = str(item.get("type", ""))
        if loc_type.startswith("AMS"):
            slot = str(item.get("loc_id", ""))
            ams_key = f"{loc_type.replace(' ', '_')}_Slot_{slot}"
            ams_data[ams_key] = {
                "id": item["id"],
                "name": f"{item.get('brand', '')} {item.get('color', '')}",
                "material": item.get("material", ""),
                "net": int(net),
            }

    return {
        "total_spools": total_spools,
        "total_weight_g": int(total_net_weight),
        "low_spools": low_spools,
        "low_spools_count": len(low_spools),
        "ams": ams_data,
    }


def broadcast_home_assistant_mqtt(app):
    """Sendet den aktuellen Bestandsstatus asynchron (mit Offline-Puffer) an Home Assistant via MQTT."""
    if not app.settings.get("mqtt_enable", False):
        return

    host = app.settings.get("mqtt_host", "")
    if not host:
        return

    payload = build_ha_mqtt_payload(app.inventory, app.spools)
    data_dir = getattr(app.data_manager, "base_dir", "")
    buffer_file = os.path.join(data_dir, "mqtt_buffer.json") if data_dir else "mqtt_buffer.json"

    save_json(buffer_file, payload)

    if getattr(app, "mqtt_retry_active", False):
        return

    def send_task():
        app.mqtt_retry_active = True
        try:
            import paho.mqtt.publish as publish

            port = int(app.settings.get("mqtt_port", "1883"))
            user = app.settings.get("mqtt_user", "")
            password = app.settings.get("mqtt_pass", "")
            auth = {"username": user, "password": password} if (user or password) else None

            while True:
                if not os.path.exists(buffer_file):
                    break
                try:
                    with open(buffer_file, "r", encoding="utf-8") as f:
                        current_payload = json.load(f)

                    publish.single(
                        topic="vibespool/state",
                        payload=json.dumps(current_payload),
                        hostname=host,
                        port=port,
                        auth=auth,  # type: ignore
                        retain=True,
                        client_id="VibeSpool_App",
                    )
                    os.remove(buffer_file)
                    break
                except Exception as e:
                    logger.warning("MQTT Broker nicht erreichbar, neuer Versuch in 30s: %s", e)
                    time.sleep(30)
        finally:
            app.mqtt_retry_active = False

    threading.Thread(target=send_task, daemon=True).start()
