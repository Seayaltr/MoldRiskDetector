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


# Return telemetry rows between start and end time.
def handler(event, context):
    # Open table and read query params.
    table = dynamodb.Table(TABLE_NAME)
    qs = event.get("queryStringParameters") or {}
    thing = qs.get("thingName")
    start = qs.get("start")
    end = qs.get("end")

    # All params are required.
    if not thing or not start or not end:
        return {"statusCode": 400, "headers": CORS_HEADERS,
                "body": json.dumps({"error":"thingName,start,end are required"})}

    # Query rows in ascending time order.
    resp = table.query(
        KeyConditionExpression=
            Key("thingName").eq(thing) &
            Key("ts").between(start, end),
        ScanIndexForward=True
    )

    # Return JSON list.
    return {"statusCode": 200, "headers": CORS_HEADERS,
            "body": json.dumps(resp.get("Items", []), default=str)}
