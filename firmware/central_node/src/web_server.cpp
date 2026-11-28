#include "web_server.h"

#include <Arduino.h>
#include <ArduinoJson.h>
#include <WebServer.h>
#include <cmath>
#include <string.h>

#include "config.h"
#include "espnow_rx.h"
#include "ota_service.h"
#include "relay_ctrl.h"
#include "wifi_manager.h"
#include "gh_validation.h"

static WebServer server(80);

// Control page served from flash. The API key is entered by the user and kept
// in localStorage, so it is not embedded in the HTML.
// TODO(A): polish the UI (Vietnamese labels, better mobile layout).
static const char INDEX_HTML[] PROGMEM = R"HTML(
<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Smart Storage - YoloUNO</title>
<style>
  :root { color-scheme: light dark; }
  body { font-family: system-ui, Arial, sans-serif; margin: 0; padding: 16px; background: #0f172a; color: #e2e8f0; }
  h1 { font-size: 20px; margin: 0 0 12px; }
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 10px; }
  .card { background: #1e293b; border-radius: 10px; padding: 12px; }
  .label { font-size: 12px; text-transform: uppercase; letter-spacing: .05em; color: #94a3b8; }
  .value { font-size: 24px; font-weight: 700; margin-top: 4px; }
  .row { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 16px; }
  button { border: 0; border-radius: 8px; padding: 10px 16px; font-size: 14px; font-weight: 600; cursor: pointer; }
  .on { background: #22c55e; color: #052e16; }
  .off { background: #ef4444; color: #450a0a; }
  input { background: #1e293b; color: #e2e8f0; border: 1px solid #334155; border-radius: 8px; padding: 8px; width: 220px; }
  .muted { color: #94a3b8; font-size: 12px; margin-top: 16px; }
</style>
</head>
<body>
  <h1>Smart Storage &mdash; YoloUNO</h1>
  <div class="grid">
    <div class="card"><div class="label">Temperature</div><div class="value"><span id="temperature">--</span> &deg;C</div></div>
    <div class="card"><div class="label">Humidity</div><div class="value"><span id="humidity">--</span> %RH</div></div>
    <div class="card"><div class="label">Soil moisture</div><div class="value"><span id="soil_moisture">--</span> %</div></div>
    <div class="card"><div class="label">Sensor node</div><div class="value" id="node_online">--</div></div>
    <div class="card"><div class="label">Fan</div><div class="value" id="fan">--</div></div>
    <div class="card"><div class="label">Pump</div><div class="value" id="pump">--</div></div>
  </div>

  <div class="row">
    <button class="on" onclick="cmd('fan', true)">Fan ON</button>
    <button class="off" onclick="cmd('fan', false)">Fan OFF</button>
    <button class="on" onclick="cmd('pump', true)">Pump ON</button>
    <button class="off" onclick="cmd('pump', false)">Pump OFF</button>
  </div>

  <div class="row">
    <input id="apiKey" type="password" placeholder="X-API-Key" autocomplete="off">
    <button class="on" onclick="saveKey()">Save key</button>
  </div>

  <p class="muted">
    fw <span id="fw_version">--</span> &middot; seq <span id="seq">--</span> &middot;
    age <span id="node_age_s">--</span>s &middot; RSSI <span id="wifi_rssi">--</span> dBm &middot;
    uptime <span id="uptime_s">--</span>s
  </p>

<script>
  const fields = ['temperature','humidity','soil_moisture','seq','node_age_s','wifi_rssi','uptime_s'];
  const apiKeyInput = document.getElementById('apiKey');
  apiKeyInput.value = localStorage.getItem('gh_api_key') || '';
  let refreshing = false;
  let lastFresh = 0;
  function show(value) { return value === null || value === undefined ? '--' : value; }

  function saveKey() {
    localStorage.setItem('gh_api_key', apiKeyInput.value);
    alert('Saved API key in this browser.');
  }

  async function refresh() {
    if (refreshing) return;
    refreshing = true;
    try {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 2500);
      let res;
      try { res = await fetch('/api/state', { cache: 'no-store', signal: controller.signal }); }
      finally { clearTimeout(timer); }
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const s = await res.json();
      lastFresh = Date.now();
      for (const f of fields) {
        const el = document.getElementById(f);
        if (el) el.textContent = show(s[f]);
      }
      document.getElementById('fw_version').textContent = s.fw_version;
      document.getElementById('fan').textContent = s.fan ? 'ON' : 'OFF';
      document.getElementById('pump').textContent = s.pump ? 'ON' : 'OFF';
      document.getElementById('node_online').textContent = s.node_online ? 'ONLINE' : 'OFFLINE';
    } catch (e) {
      console.error(e);
      document.getElementById('node_online').textContent = 'HTTP ERROR';
      for (const f of ['temperature','humidity','soil_moisture']) document.getElementById(f).textContent = '--';
    } finally {
      refreshing = false;
    }
  }

  async function cmd(device, on) {
    try {
      const res = await fetch('/api/cmd', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-API-Key': apiKeyInput.value },
        body: JSON.stringify({ device: device, on: on })
      });
      const body = await res.json();
      if (!res.ok || body.ok !== true) alert('Command failed: ' + JSON.stringify(body));
      refresh();
    } catch (e) {
      alert('Command failed: ' + e);
    }
  }

  refresh();
  setInterval(() => {
    if (Date.now() - lastFresh > 5000) document.getElementById('node_online').textContent = 'STALE';
    refresh();
  }, 2000);
</script>
</body>
</html>
)HTML";

// GET /api/state - full implementation of the JSON contract in PROTOCOL.md 5.2.
static void handle_state() {
  GhSensorPacket pkt;
  uint32_t age_ms = 0;
  bool have = espnow_rx_get(pkt, age_ms);
  bool online = have && age_ms < NODE_OFFLINE_MS;

  JsonDocument doc;
  // Contract decision (docs/DECISIONS.md): while the sensor node is offline,
  // measurement fields are JSON null - never 0 - so RuleChain/AI cannot act on
  // fake "dry soil" or "0 degC" values.
  bool dht_ok = have && (pkt.status & GH_STATUS_DHT_OK) &&
                gh_dht_valid(pkt.temperature, pkt.humidity);
  if (online && dht_ok) {
    doc["temperature"] = pkt.temperature;
    doc["humidity"] = pkt.humidity;
  } else {
    doc["temperature"] = nullptr;
    doc["humidity"] = nullptr;
  }

  if (online && have && (pkt.status & GH_STATUS_SOIL_OK) &&
      gh_soil_valid(pkt.soil_raw, pkt.soil_pct)) {
    doc["soil_moisture"] = pkt.soil_pct;
  } else {
    doc["soil_moisture"] = nullptr;
  }

  doc["fan"] = relay_get(DEV_FAN);
  doc["pump"] = relay_get(DEV_PUMP);
  doc["node_online"] = online;
  doc["node_age_s"] = have ? (age_ms / 1000UL) : 0;
  doc["seq"] = have ? pkt.seq : 0;
  doc["fw_version"] = ota_fw_version();
  doc["ota_state"] = ota_status_str();
  doc["ota_error"] = ota_error_str_current();
  doc["wifi_rssi"] = wifi_rssi();
  doc["uptime_s"] = millis() / 1000UL;

  String out;
  serializeJson(doc, out);
  server.sendHeader("Cache-Control", "no-store");
  server.send(200, "application/json", out);
}

// POST /api/cmd - skeleton with the core validation in place.
static void handle_cmd() {
  if (ota_is_updating()) {
    server.send(503, "application/json", "{\"ok\":false,\"error\":\"ota_in_progress\"}");
    return;
  }

  if (!server.hasHeader("X-API-Key") || server.header("X-API-Key") != API_KEY) {
    // TODO(A): constant-time comparison is overkill on a LAN demo, but avoid
    // logging the received key.
    server.send(401, "application/json", "{\"ok\":false,\"error\":\"unauthorized\"}");
    return;
  }

  if (server.arg("plain").length() > 256) {
    server.send(400, "application/json", "{\"ok\":false,\"error\":\"bad_json\"}");
    return;
  }
  JsonDocument doc;
  DeserializationError err = deserializeJson(doc, server.arg("plain"));
  if (err || !doc.is<JsonObject>()) {
    server.send(400, "application/json", "{\"ok\":false,\"error\":\"bad_json\"}");
    return;
  }

  const char* device = doc["device"] | "";
  if (!doc["on"].is<bool>()) {
    server.send(400, "application/json", "{\"ok\":false,\"error\":\"bad_on\"}");
    return;
  }
  bool on = doc["on"].as<bool>();

  bool ok = false;
  if (strcmp(device, "fan") == 0) {
    ok = relay_set(DEV_FAN, on);
  } else if (strcmp(device, "pump") == 0) {
    ok = relay_set(DEV_PUMP, on);
  } else {
    server.send(400, "application/json", "{\"ok\":false,\"error\":\"bad_device\"}");
    return;
  }

  if (!ok) {
    // Pins are still -1 (not verified on the YoloUNO pinout).
    server.send(503, "application/json",
                "{\"ok\":false,\"error\":\"relay_disabled\"}");
    return;
  }

  // TODO(A): record a command log (source, device, result) if needed for demo.
  JsonDocument res;
  res["ok"] = true;
  res["fan"] = relay_get(DEV_FAN);
  res["pump"] = relay_get(DEV_PUMP);
  String out;
  serializeJson(res, out);
  server.send(200, "application/json", out);
}

static void handle_root() {
  server.send_P(200, "text/html", INDEX_HTML);
}

static void handle_not_found() {
  if (server.uri().startsWith("/api/")) {
    server.send(404, "application/json", "{\"ok\":false,\"error\":\"not_found\"}");
  } else {
    server.send(404, "text/plain", "not found");
  }
}

void web_server_begin() {
  const char* headers[] = {"X-API-Key"};
  server.collectHeaders(headers, 1);
  server.on("/", HTTP_GET, handle_root);
  server.on("/api/state", HTTP_GET, handle_state);
  server.on("/api/cmd", HTTP_POST, handle_cmd);
  server.onNotFound(handle_not_found);
  server.begin();
  Serial.println("[web] server started on port 80");
}

void web_server_handle() {
  server.handleClient();
}
