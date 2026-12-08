import http.client
import json
import socket
from unittest.mock import MagicMock

from core.mobile_server import MOBILE_HTML, start_mobile_server


def _get_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _make_mobile_app():
    app = MagicMock()
    app.mobile_auth_token = "testtok99"
    app.inventory = [
        {
            "id": 10,
            "brand": "Bambu",
            "material": "PLA",
            "color": "Rot",
            "subtype": "Matte",
            "type": "REGAL",
            "loc_id": "Fach 1 - Slot 2",
            "weight_gross": 1000.0,
            "spool_id": 1,
            "capacity": 1000.0,
        },
        {
            "id": "PLA-02",
            "brand": "eSUN",
            "material": "PETG",
            "color": "Schwarz",
            "subtype": "Standard",
            "type": "Filamenttrockner",
            "loc_id": "-",
            "weight_gross": 750.0,
            "spool_id": 1,
            "capacity": 1000.0,
        },
        {
            "id": 99,
            "brand": "LeerMarke",
            "material": "PLA",
            "color": "Grau",
            "type": "VERBRAUCHT",
            "loc_id": "-",
            "weight_gross": 250.0,
            "spool_id": 1,
            "capacity": 1000.0,
        },
    ]
    app.spools = [{"id": 1, "name": "Bambu Reusable", "weight": 250}]
    app.settings = {
        "custom_locs": "Filamenttrockner",
        "shelves": "REGAL|2|2",
        "num_ams": 1,
    }
    app.check_location_collision.return_value = None
    # Execute root.after(0, fn) immediately in tests
    app.root.after.side_effect = lambda delay, fn: fn()
    return app


def test_mobile_html_security_and_pinned_cdns():
    assert ".innerHTML" not in MOBILE_HTML
    assert "html5-qrcode@2.3.8" in MOBILE_HTML
    assert "tesseract.js@4.1.1" in MOBILE_HTML
    assert "method: 'POST'" in MOBILE_HTML


def test_mobile_server_auth_post_action_weigh_search_and_dryer_swap():
    app = _make_mobile_app()
    port = _get_free_port()
    httpd = start_mobile_server(app, port=port)
    assert httpd is not None

    def req(method, path, body=None, token="testtok99"):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            headers = {}
            if token is not None:
                headers["X-VibeSpool-Token"] = token
            payload = None
            if body is not None:
                payload = json.dumps(body).encode("utf-8")
                headers["Content-Type"] = "application/json"
            conn.request(method, path, body=payload, headers=headers)
            resp = conn.getresponse()
            raw = resp.read().decode("utf-8")
            return resp.status, dict(resp.getheaders()), (json.loads(raw) if raw.startswith("{") else raw)
        finally:
            conn.close()

    try:
        # 1. Missing / wrong token -> 401
        status, _, _ = req("GET", "/scan?code=10", token=None)
        assert status == 401
        status, _, _ = req("GET", "/search?q=pla", token="wrong")
        assert status == 401
        status, _, _ = req("POST", "/action", {"id": "10", "action": "weigh", "val": "800"}, token=None)
        assert status == 401

        # 2. GET /action -> 405 Method Not Allowed
        status, _, _ = req("GET", "/action?id=10&action=usage&val=10")
        assert status == 405

        # 3. Authorized GET /scan returns Action-Mode payload + no wildcard CORS
        status, headers, data = req("GET", "/scan?code=10")
        assert status == 200
        assert "Access-Control-Allow-Origin" not in headers
        assert data["status"] == "ok"
        assert data["gross"] == 1000.0
        assert data["net"] == 750
        assert any(qa["val"] == "Filamenttrockner|-" for qa in data["quick_actions"])
        assert any(qa["val"] == "AMS 1|1" for qa in data["quick_actions"])

        # 4. Authorized GET /search excludes VERBRAUCHT and filters by query
        status, _, sdata = req("GET", "/search?q=pla+rot")
        assert status == 200
        assert [i["id"] for i in sdata["items"]] == [10]

        # 5. Authorized POST /action (weigh) calculates new gross/net and dispatches to app
        status, _, wdata = req("POST", "/action", {"id": "10", "action": "weigh", "val": "742.5"})
        assert status == 200
        assert wdata["status"] == "ok"
        assert wdata["gross"] == 742.5
        assert wdata["net"] == 492
        app.process_mobile_action.assert_called_with("10", "weigh", "742.5")

        # 6. Authorized POST /action (move to dryer) triggers Direct-Swap with existing dryer spool
        status, _, mdata = req("POST", "/action", {"id": "10", "action": "move", "val": "Filamenttrockner|-"})
        assert status == 200
        assert mdata["status"] == "ok"
        assert app.process_mobile_swap.call_count == 1
        swap_args = app.process_mobile_swap.call_args.args
        assert swap_args[0] == "10"
        assert swap_args[1] == "Filamenttrockner"
        assert swap_args[3]["id"] == "PLA-02"
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_filament_app_process_mobile_action_handles_int_ids_and_weigh():
    from filament_gui import FilamentApp

    dummy = MagicMock(spec=FilamentApp)
    dummy.inventory = [
        {"id": 10, "brand": "Bambu", "type": "LAGER", "loc_id": "-", "weight_gross": 1000.0},
    ]
    dummy.tree = MagicMock()
    dummy.tree.selection.return_value = ("10",)
    dummy.data_manager = MagicMock()

    # Pass string "10" for int ID 10 -> must match & update!
    FilamentApp.process_mobile_action(dummy, "10", "weigh", "750.5")
    assert dummy.inventory[0]["weight_gross"] == 750.5
    assert dummy._push_undo_snapshot.call_count == 1
    assert dummy.log_consumption.call_args.args[0] == 249.5
    assert dummy.data_manager.save_inventory.call_count == 1
    assert dummy.broadcast_mqtt.call_count == 1

    # Usage deduction
    FilamentApp.process_mobile_action(dummy, "10", "usage", "50.5")
    assert dummy.inventory[0]["weight_gross"] == 700.0
    assert dummy.log_consumption.call_args.args[0] == 50.5
