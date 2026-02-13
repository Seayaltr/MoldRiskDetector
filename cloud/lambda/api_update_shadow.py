import json
import boto3

# IoT Data client and headers.
iot = boto3.client("iot-data")

ALLOWED_KEYS = {"alertRhThreshold", "severeRhThreshold", "minHighMinutes", "sampleSeconds"}
CORS_HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
}


# Validate and clean incoming desired settings.
def _validate_desired(desired):
    if not isinstance(desired, dict) or not desired:
        raise ValueError("desired must be a non-empty object")

    unknown = [k for k in desired.keys() if k not in ALLOWED_KEYS]
    if unknown:
        raise ValueError(f"Unsupported desired keys: {', '.join(unknown)}")

    cleaned = {}
    if "alertRhThreshold" in desired:
        v = float(desired["alertRhThreshold"])
        if v < 40 or v > 95:
            raise ValueError("alertRhThreshold must be between 40 and 95")
        cleaned["alertRhThreshold"] = v
    if "severeRhThreshold" in desired:
        v = float(desired["severeRhThreshold"])
        if v < 45 or v > 99:
            raise ValueError("severeRhThreshold must be between 45 and 99")
        cleaned["severeRhThreshold"] = v
    if "minHighMinutes" in desired:
        v = float(desired["minHighMinutes"])
        if v < 1 or v > 600:
            raise ValueError("minHighMinutes must be between 1 and 600")
        cleaned["minHighMinutes"] = v
    if "sampleSeconds" in desired:
        v = int(desired["sampleSeconds"])
        if v < 1 or v > 3600:
            raise ValueError("sampleSeconds must be between 1 and 3600")
        cleaned["sampleSeconds"] = v

    if "alertRhThreshold" in cleaned and "severeRhThreshold" in cleaned:
        if cleaned["severeRhThreshold"] <= cleaned["alertRhThreshold"]:
            raise ValueError("severeRhThreshold must be greater than alertRhThreshold")

    return cleaned


# Update the thing shadow desired state.
def handler(event, context):
    # Read JSON body and validate it.
    try:
        body = json.loads(event.get("body") or "{}")
        thing = body["thingName"]
        desired = _validate_desired(body["desired"])
    except Exception as ex:
        return {"statusCode": 400, "headers": CORS_HEADERS,
                "body": json.dumps({"error": str(ex)})}

    # Push desired settings into IoT shadow.
    payload = {"state": {"desired": desired}}
    iot.update_thing_shadow(
        thingName=thing,
        payload=json.dumps(payload).encode("utf-8")
    )

    # Return simple success.
    return {"statusCode": 200, "headers": CORS_HEADERS,
            "body": json.dumps({"ok": True})}
