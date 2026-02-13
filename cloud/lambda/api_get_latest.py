import os
import json
import boto3
from boto3.dynamodb.conditions import Key

# DynamoDB handle and API headers.
dynamodb = boto3.resource("dynamodb")
TABLE_NAME = os.environ["TABLE_NAME"]
CORS_HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
}


# Return the newest telemetry item for one thing.
def handler(event, context):
    # Open table and read query params.
    table = dynamodb.Table(TABLE_NAME)
    qs = event.get("queryStringParameters") or {}
    thing = qs.get("thingName")

    # thingName is required.
    if not thing:
        return {"statusCode": 400, "headers": CORS_HEADERS,
                "body": '{"error":"thingName is required"}'}

    # Read latest row by sorting newest first.
    resp = table.query(
        KeyConditionExpression=Key("thingName").eq(thing),
        ScanIndexForward=False,
        Limit=1
    )
    items = resp.get("Items", [])

    # Return JSON object or empty object.
    return {"statusCode": 200, "headers": CORS_HEADERS,
            "body": json.dumps(items[0], default=str) if items else "{}"}
