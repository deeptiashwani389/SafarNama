
import json
import boto3
from decimal import Decimal
from boto3.dynamodb.conditions import Attr
from datetime import datetime

dynamodb = boto3.resource(
    "dynamodb",
    region_name="ap-southeast-2"
)

trips_table = dynamodb.Table("Trips")


def json_default(value):
    if isinstance(value, Decimal):
        if value % 1 == 0:
            return int(value)
        return float(value)

    return str(value)


def normalize(value):
    if not isinstance(value, str):
        return ""
    return value.strip().lower()


def lambda_handler(event, context):
    try:
        params = event.get("queryStringParameters") or {}

        origin = normalize(params.get("from"))
        destination = normalize(params.get("to"))
        date = params.get("date")
        user_id = params.get("userId")

        # Origin and destination are required
        if not origin or not destination:
            return {
                "statusCode": 400,
                "headers": {
                    "Content-Type": "application/json"
                },
                "body": json.dumps({
                    "message": "Both from and to are required"
                })
            }

        if origin == destination:
            return {
                "statusCode": 400,
                "headers": {
                    "Content-Type": "application/json"
                },
                "body": json.dumps({
                    "message": "Origin and destination cannot be same"
                })
            }

        # Validate date if provided
        if date:
            try:
                datetime.strptime(date, "%Y-%m-%d")
            except ValueError:
                return {
                    "statusCode": 400,
                    "headers": {
                        "Content-Type": "application/json"
                    },
                    "body": json.dumps({
                        "message": "Date must be in YYYY-MM-DD format"
                    })
                }

        # Fetch active trips
        filter_expression = (
            Attr("status").eq("active") &
            (Attr("reached").not_exists() | Attr("reached").eq(False))
        )

        if date:
            filter_expression = (
                filter_expression & Attr("date").eq(date)
            )

        response = trips_table.scan(
            FilterExpression=filter_expression
        )

        all_trips = response.get("Items", [])

        # Handle pagination
        while "LastEvaluatedKey" in response:
            response = trips_table.scan(
                FilterExpression=filter_expression,
                ExclusiveStartKey=response["LastEvaluatedKey"]
            )
            all_trips.extend(response.get("Items", []))

        matching_trips = []

        for trip in all_trips:

            # Exclude user's own trips
            if user_id and trip.get("userId") == user_id:
                continue

            trip_origin = normalize(trip.get("from"))
            trip_destination = normalize(trip.get("to"))

            stops = trip.get("stops", [])
            if not isinstance(stops, list):
                stops = []

            normalized_stops = [
                normalize(stop) for stop in stops
            ]

            # Check whether destination is reachable
            # through the trip's route
            route = [trip_origin] + normalized_stops + [trip_destination]

            if origin not in route or destination not in route:
                continue

            origin_index = route.index(origin)
            destination_index = route.index(destination)

            # Destination must come after origin
            if destination_index <= origin_index:
                continue

            matching_trips.append(trip)

        # Sort by creation time (newest first)
        matching_trips.sort(
            key=lambda x: x.get("createdAt", ""),
            reverse=True
        )

        return {
            "statusCode": 200,
            "headers": {
                "Content-Type": "application/json",
                "Access-Control-Allow-Origin": "*"
            },
            "body": json.dumps({
                "message": "Trips fetched successfully",
                "totalTrips": len(matching_trips),
                "trips": matching_trips
            }, default=json_default)
        }

    except Exception as e:
        print("SEARCH TRIPS ERROR:", str(e))

        return {
            "statusCode": 500,
            "headers": {
                "Content-Type": "application/json",
                "Access-Control-Allow-Origin": "*"
            },
            "body": json.dumps({
                "message": "Internal Server Error"
            })
        }
