import os
import json
import boto3
from boto3.dynamodb.conditions import Key

dynamodb = boto3.resource("dynamodb")
TABLE_NAME = os.environ["TABLE_NAME"]

def handler(event, context):
    table = dynamodb.Table(TABLE_NAME)
    qs = event.get("queryStringParameters") or {}
    thing = qs.get("thingName")
    if not thing:
        return {"statusCode": 400, "headers": {"Content-Type": "application/json"},
                "body": '{"error":"thingName is required"}'}

    resp = table.query(
        KeyConditionExpression=Key("thingName").eq(thing),
        ScanIndexForward=False,
        Limit=1
    )
    items = resp.get("Items", [])
    return {"statusCode": 200, "headers": {"Content-Type": "application/json"},
            "body": json.dumps(items[0], default=str) if items else "{}"}
