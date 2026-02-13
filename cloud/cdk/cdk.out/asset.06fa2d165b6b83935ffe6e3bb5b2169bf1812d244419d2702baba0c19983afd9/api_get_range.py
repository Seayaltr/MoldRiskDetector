import os
import json
import boto3

dynamodb = boto3.resource("dynamodb")
TABLE_NAME = os.environ["TABLE_NAME"]

def handler(event, context):
    table = dynamodb.Table(TABLE_NAME)
    qs = event.get("queryStringParameters") or {}
    thing = qs.get("thingName")
    start = qs.get("start")  # ISO string
    end = qs.get("end")      # ISO string

    if not thing or not start or not end:
        return {"statusCode": 400, "headers": {"Content-Type": "application/json"},
                "body": json.dumps({"error":"thingName,start,end are required"})}

    resp = table.query(
        KeyConditionExpression=
            boto3.dynamodb.conditions.Key("thingName").eq(thing) &
            boto3.dynamodb.conditions.Key("ts").between(start, end),
        ScanIndexForward=True
    )

    return {"statusCode": 200, "headers": {"Content-Type": "application/json"},
            "body": json.dumps(resp.get("Items", []), default=str)}
