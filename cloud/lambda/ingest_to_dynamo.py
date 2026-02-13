import json
import os
import boto3
from decimal import Decimal

# Clients and env config.
dynamodb = boto3.resource("dynamodb")
sns = boto3.client("sns")

TABLE_NAME = os.environ["TABLE_NAME"]
ALERTS_TOPIC_ARN = os.environ["ALERTS_TOPIC_ARN"]


# Convert floats because DynamoDB wants Decimal.
def _to_decimal(obj):
    if isinstance(obj, float):
        return Decimal(str(obj))
    if isinstance(obj, dict):
        return {k: _to_decimal(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_to_decimal(v) for v in obj]
    return obj


# Main Lambda handler called by IoT Rule.
def handler(event, context):
    # Open table.
    table = dynamodb.Table(TABLE_NAME)

    # Pull basic fields.
    thing = event.get("thingName", "UNKNOWN")
    ts = event.get("ts")
    if not ts:
        return {"ok": False, "error": "Missing ts"}

    # Save full telemetry event.
    item = _to_decimal(event)
    table.put_item(Item=item)

    # Check if this event should trigger alert email.
    risk_level = event.get("riskLevel", "")
    minutes_over = int(event.get("minutesOverThreshold", 0))

    # Send email when risk is very high or high for long enough.
    if risk_level == "SEVERE" or (risk_level in ("HIGH", "SEVERE") and minutes_over >= 30):
        msg = (
            f"[MoldGuard Alert]\n"
            f"Thing: {thing}\n"
            f"Time (UTC): {ts}\n"
            f"Risk: {event.get('riskLevel')} (score {event.get('riskScore')})\n"
            f"RH: {event.get('rh')}%\n"
            f"Temp: {event.get('tempC')}C\n"
            f"Dew Point: {event.get('dewPointC')}C\n"
            f"Advice: Turn on exhaust fan / open window / dry surfaces now."
        )
        sns.publish(
            TopicArn=ALERTS_TOPIC_ARN,
            Subject="MoldGuard: High Mold Risk Detected",
            Message=msg
        )

    # Tell caller success.
    return {"ok": True}
