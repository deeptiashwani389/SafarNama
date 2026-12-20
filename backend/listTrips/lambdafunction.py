import json
import boto3
from boto3.dynamodb.conditions import Attr
from decimal import Decimal

dynamodb = boto3.resource("dynamodb")
trips_table = dynamodb.Table("Trips")


def json_default(value):
    if isinstance(value, Decimal):
        if value % 1 == 0:
            return int(value)
        return float(value)

    raise TypeError(f"Type {type(value)} not serializable")


def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type,Authorization",
            "Access-Control-Allow-Methods": "OPTIONS,GET"
        },
        "body": json.dumps(body, default=json_default)
    }


def lambda_handler(event, context):
    try:
        if event.get("httpMethod") == "OPTIONS":
            return response(200, {"message": "OK"})

        all_trips = []
        scan_kwargs = {}

        # Read all pages
        while True:
            result = trips_table.scan(**scan_kwargs)

            for trip in result.get("Items", []):
                # Old records without status are treated as active
                if trip.get("status", "active") == "active":
                    all_trips.append(trip)

            last_key = result.get("LastEvaluatedKey")

            if not last_key:
                break

            scan_kwargs["ExclusiveStartKey"] = last_key

        return response(200, {
            "count": len(all_trips),
            "trips": all_trips
        })

    except Exception as e:
        print("ListTrips error:", str(e))
        return response(500, {
            "error": "Unable to fetch trips",
            "details": str(e)
        })