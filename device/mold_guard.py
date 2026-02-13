import json
import math
import os
import signal
import time

# Set this to 1 to skip MQTT and just print data.
LOCAL_ONLY = os.environ.get("LOCAL_ONLY", "0") == "1"

from datetime import datetime, timezone

# Import AWS MQTT libs only when needed.
if not LOCAL_ONLY:
    from awscrt import io, mqtt
    from awsiot import mqtt_connection_builder
else:
    io = None
    mqtt = None
    mqtt_connection_builder = None

# Set this to 1 to use fake sensor values.
USE_MOCK = os.environ.get("USE_SENSEHAT_MOCK", "0") == "1"
if USE_MOCK:
    from sensehat_mock import SenseHatMock as SenseHat
else:
    from sense_hat import SenseHat

# This flag controls the main loop.
RUNNING = True

# Handle Ctrl+C and stop cleanly.
def handle_signal(sig, frame):
    global RUNNING
    RUNNING = False

signal.signal(signal.SIGINT, handle_signal)
signal.signal(signal.SIGTERM, handle_signal)


# Read JSON config file.
def load_config(path: str):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# Keep number inside a min/max range.
def clamp(v, lo, hi):
    return max(lo, min(hi, v))


# Calculate dew point from temp and humidity.
def dew_point_c(temp_c: float, rh: float) -> float:
    rh = clamp(rh, 1.0, 100.0)
    a = 17.62
    b = 243.12
    gamma = (a * temp_c / (b + temp_c)) + math.log(rh / 100.0)
    return (b * gamma) / (a - gamma)


# Turn readings into a simple 0-100 risk score.
def mold_risk_score(
    rh: float,
    minutes_over_threshold: float,
    dp_margin: float,
    alert_rh: float,
    severe_rh: float,
    min_high_minutes: float,
) -> int:
    # Humidity part.
    if rh < alert_rh:
        span = max(alert_rh - 50.0, 1.0)
        h = int(clamp((rh - 50.0) / span, 0, 1) * 30)  # 0..30
    elif rh < severe_rh:
        span = max(severe_rh - alert_rh, 1.0)
        h = 30 + int(clamp((rh - alert_rh) / span, 0, 1) * 45)  # 30..75
    else:
        h = 75 + int(clamp((rh - severe_rh) / 10.0, 0, 1) * 15)  # 75..90

    # Time-above-threshold part.
    mins_target = max(float(min_high_minutes), 1.0)
    d = int(clamp(minutes_over_threshold / mins_target, 0, 1) * 15)

    # Condensation part.
    if dp_margin < 1.0:
        c = 15
    elif dp_margin < 2.0:
        c = 10
    elif dp_margin < 3.5:
        c = 5
    else:
        c = 0

    return int(clamp(h + d + c, 0, 100))


# Convert score + thresholds into LOW/MODERATE/HIGH/SEVERE.
def risk_label(
    score: int,
    rh: float,
    minutes_over_threshold: float,
    alert_rh: float,
    severe_rh: float,
    min_high_minutes: float,
) -> str:
    if rh >= severe_rh and minutes_over_threshold >= max(5.0, min_high_minutes / 2.0):
        return "SEVERE"
    if rh >= alert_rh and minutes_over_threshold >= min_high_minutes:
        return "HIGH"
    if score >= 70:
        return "HIGH"
    if score >= 35:
        return "MODERATE"
    return "LOW"


# Build mutual-TLS MQTT connection.
def build_mqtt_connection(cfg):
    required = ["endpoint", "certPath", "keyPath", "caPath", "thingName"]
    missing = [k for k in required if not cfg.get(k)]
    if missing:
        raise ValueError(f"Missing config keys for MQTT mode: {', '.join(missing)}")

    event_loop_group = io.EventLoopGroup(1)
    host_resolver = io.DefaultHostResolver(event_loop_group)
    client_bootstrap = io.ClientBootstrap(event_loop_group, host_resolver)

    return mqtt_connection_builder.mtls_from_path(
        endpoint=cfg["endpoint"],
        cert_filepath=cfg["certPath"],
        pri_key_filepath=cfg["keyPath"],
        ca_filepath=cfg["caPath"],
        client_bootstrap=client_bootstrap,
        client_id=cfg["thingName"],
        clean_session=False,
        keep_alive_secs=30,
    )


# Send desired settings to thing shadow.
def shadow_update(mqtt_conn, thing_name: str, desired: dict, shadow_name=None):
    if mqtt_conn is None:
        return

    topic = f"$aws/things/{thing_name}/shadow/update"
    if shadow_name:
        topic = f"$aws/things/{thing_name}/shadow/name/{shadow_name}/update"

    payload = {"state": {"desired": desired}}
    mqtt_conn.publish(topic=topic, payload=json.dumps(payload), qos=mqtt.QoS.AT_LEAST_ONCE)


# Listen for shadow delta updates.
def shadow_subscribe_for_desired(mqtt_conn, thing_name: str, on_delta, shadow_name=None):
    if mqtt_conn is None:
        return

    topic = f"$aws/things/{thing_name}/shadow/update/delta"
    if shadow_name:
        topic = f"$aws/things/{thing_name}/shadow/name/{shadow_name}/update/delta"
    mqtt_conn.subscribe(topic=topic, qos=mqtt.QoS.AT_LEAST_ONCE, callback=on_delta)


# Main device app loop.
def main():
    # Load config from env path or local file.
    default_cfg_path = os.path.join(os.path.dirname(__file__), "config.json")
    cfg_path = os.environ.get("MOLD_GUARD_CONFIG", default_cfg_path)
    cfg = load_config(cfg_path)

    # Init sensor device.
    sense = SenseHat()
    sense.clear()

    # Runtime settings (can be changed by shadow).
    runtime = {
        "alertRhThreshold": 70.0,
        "severeRhThreshold": 80.0,
        "minHighMinutes": 30,
        "sampleSeconds": int(cfg.get("sampleSeconds", 60))
    }
    runtime["alertRhThreshold"] = float(cfg.get("alertRhThreshold", runtime["alertRhThreshold"]))
    runtime["severeRhThreshold"] = float(cfg.get("severeRhThreshold", runtime["severeRhThreshold"]))
    runtime["minHighMinutes"] = float(cfg.get("minHighMinutes", runtime["minHighMinutes"]))

    # Tracks how long RH has stayed high.
    minutes_over_threshold = 0.0

    # Called when cloud pushes new desired settings.
    def on_shadow_delta(topic, payload, dup, qos, retain, **kwargs):
        nonlocal runtime
        try:
            if isinstance(payload, (bytes, bytearray)):
                payload = payload.decode("utf-8")
            msg = json.loads(payload)
            desired = msg.get("state", {})
            for k in ["alertRhThreshold", "severeRhThreshold", "minHighMinutes", "sampleSeconds"]:
                if k in desired:
                    runtime[k] = float(desired[k]) if k != "sampleSeconds" else int(desired[k])
            print(f"[SHADOW] Updated runtime config: {runtime}")
        except Exception as e:
            print(f"[SHADOW] Failed to parse delta: {e}")

    # Connect MQTT unless running local-only mode.
    mqtt_conn = None
    publish_topic = cfg.get("publishTopic", "moldguard/telemetry")
    if not LOCAL_ONLY:
        mqtt_conn = build_mqtt_connection(cfg)
        print("[MQTT] Connecting...")
        mqtt_conn.connect().result()
        print("[MQTT] Connected.")

        shadow_subscribe_for_desired(
            mqtt_conn,
            cfg["thingName"],
            on_shadow_delta,
            shadow_name=cfg.get("shadowName")
        )
        # Send current runtime values once so cloud has defaults.
        shadow_update(
            mqtt_conn,
            cfg["thingName"],
            desired=runtime,
            shadow_name=cfg.get("shadowName")
        )
    else:
        print("[LOCAL_ONLY] MQTT disabled. Printing telemetry only.")

    last_tick = time.time()
    while RUNNING:
        now = time.time()
        if now - last_tick < runtime["sampleSeconds"]:
            time.sleep(0.2)
            continue
        last_tick = now

        # Read sensor values.
        temp_c = float(sense.get_temperature())
        rh = float(sense.get_humidity())
        pressure = float(sense.get_pressure())

        dp = dew_point_c(temp_c, rh)
        dp_margin = temp_c - dp

        # Update "minutes over threshold".
        elapsed_minutes = max(float(runtime["sampleSeconds"]) / 60.0, 1.0 / 60.0)
        if rh >= runtime["alertRhThreshold"]:
            minutes_over_threshold += elapsed_minutes
        else:
            minutes_over_threshold = max(0.0, minutes_over_threshold - elapsed_minutes / 2.0)

        # Build risk values.
        score = mold_risk_score(
            rh,
            minutes_over_threshold,
            dp_margin,
            float(runtime["alertRhThreshold"]),
            float(runtime["severeRhThreshold"]),
            float(runtime["minHighMinutes"]),
        )
        label = risk_label(
            score,
            rh,
            minutes_over_threshold,
            float(runtime["alertRhThreshold"]),
            float(runtime["severeRhThreshold"]),
            float(runtime["minHighMinutes"]),
        )

        # Show warning on LED when high risk.
        if label in ("HIGH", "SEVERE"):
            sense.show_letter("!", text_colour=[255, 0, 0])
        else:
            sense.clear()

        # Build telemetry payload.
        payload = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "thingName": cfg["thingName"],
            "tempC": round(temp_c, 2),
            "rh": round(rh, 2),
            "pressurehPa": round(pressure, 2),
            "dewPointC": round(dp, 2),
            "dpMarginC": round(dp_margin, 2),
            "minutesOverThreshold": round(minutes_over_threshold, 2),
            "riskScore": int(score),
            "riskLevel": label,
            "thresholds": {
                "alertRhThreshold": float(runtime["alertRhThreshold"]),
                "severeRhThreshold": float(runtime["severeRhThreshold"]),
                "minHighMinutes": float(runtime["minHighMinutes"]),
            },
        }

        # Publish or print, depending on mode.
        if LOCAL_ONLY:
            print("[LOCAL]", json.dumps(payload))
        else:
            mqtt_conn.publish(
                topic=publish_topic,
                payload=json.dumps(payload),
                qos=mqtt.QoS.AT_LEAST_ONCE
            )
            print("[PUB]", payload)

    # Disconnect cleanly.
    if mqtt_conn:
        print("[MQTT] Disconnecting...")
        mqtt_conn.disconnect().result()
    print("Bye.")


if __name__ == "__main__":
    # Start app.
    main()
