
import json
import boto3
import uuid

from decimal import Decimal
from datetime import datetime
from boto3.dynamodb.types import TypeSerializer
from boto3.dynamodb.conditions import Attr
from botocore.exceptions import ClientError


# -----------------------------------
# AWS CONNECTION
# -----------------------------------

REGION = "ap-southeast-2"

dynamodb = boto3.resource(
    "dynamodb",
    region_name=REGION
)

dynamodb_client = boto3.client(
    "dynamodb",
    region_name=REGION
)

trips_table = dynamodb.Table("Trips")
user_trips_table = dynamodb.Table("UserTrips")

serializer = TypeSerializer()


# -----------------------------------
# RESPONSE HELPER
# -----------------------------------

def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "*",
            "Access-Control-Allow-Methods": "OPTIONS,POST"
        },
        "body": json.dumps(body, default=json_default)
    }


def json_default(value):
    if isinstance(value, Decimal):
        if value % 1 == 0:
            return int(value)
        return float(value)

    return str(value)


# -----------------------------------
# HELPERS
# -----------------------------------

def serialize_item(item):
    return {
        key: serializer.serialize(value)
        for key, value in item.items()
    }


def normalize(value):
    return str(value).strip().lower()


def get_existing_user_trips(user_id):

    existing_trips = []

    scan_response = trips_table.scan(
        FilterExpression=Attr("userId").eq(user_id)
    )

    existing_trips.extend(
        scan_response.get("Items", [])
    )

    while "LastEvaluatedKey" in scan_response:

        scan_response = trips_table.scan(
            FilterExpression=Attr("userId").eq(user_id),
            ExclusiveStartKey=scan_response["LastEvaluatedKey"]
        )

        existing_trips.extend(
            scan_response.get("Items", [])
        )

    return existing_trips


def make_route(start, stops, end):

    route = [normalize(start)]

    for stop in stops:
        route.append(normalize(stop))

    route.append(normalize(end))

    return route


# -----------------------------------
# MAIN LAMBDA
# -----------------------------------

def lambda_handler(event, context):

    try:

        # 1. Read body

        body = event.get("body", event)

        if isinstance(body, str):
            body = json.loads(body)

        if not isinstance(body, dict):
            return response(400, {
                "error": "Invalid request body"
            })

        # 2. Required fields

        required_fields = [
            "userId",
            "name",
            "from",
            "to",
            "date",
            "departureTime",
            "mode"
        ]

        missing = [
            field for field in required_fields
            if not body.get(field)
        ]

        if missing:
            return response(400, {
                "error": "Missing required fields",
                "missingFields": missing
            })

        user_id = str(body["userId"]).strip()

        if not user_id:
            return response(400, {
                "error": "Invalid userId"
            })

        # 3. Validate date

        try:
            datetime.strptime(
                body["date"],
                "%Y-%m-%d"
            )
        except (ValueError, TypeError):
            return response(400, {
                "error": "Date must be YYYY-MM-DD"
            })

        # 4. Validate route

        stops = body.get("stops", [])

        if not isinstance(stops, list):
            return response(400, {
                "error": "stops must be a list"
            })

        if not all(isinstance(stop, str) and stop.strip() for stop in stops):
            return response(400, {
                "error": "Every stop must be a non-empty string"
            })

        start = str(body["from"]).strip()
        end = str(body["to"]).strip()

        if not start or not end:
            return response(400, {
                "error": "Origin and destination are required"
            })

        new_route = make_route(start, stops, end)

        if len(set(new_route)) != len(new_route):
            return response(400, {
                "error": "Route cannot contain duplicate locations"
            })

        # 5. Duplicate check
        # Only trips belonging to SAME user are checked.

        existing_trips = get_existing_user_trips(user_id)

        print("NEW USER ID:", repr(user_id))
        print("NEW ROUTE:", new_route)
        print("NEW DATE:", body["date"])
        print("EXISTING USER TRIPS:", json.dumps(
            existing_trips,
            default=json_default
        ))

        for existing in existing_trips:

            # Ignore cancelled or inactive trips
            if existing.get("status", "active") != "active":
                continue

            # Ignore reached trips
            if existing.get("reached", False) is True:
                continue

            # Same date required
            if existing.get("date") != body["date"]:
                continue

            # Defensive ownership check
            if str(existing.get("userId", "")).strip() != user_id:
                continue

            old_stops = existing.get("stops", [])

            if not isinstance(old_stops, list):
                old_stops = []

            old_route = make_route(
                existing.get("from", ""),
                old_stops,
                existing.get("to", "")
            )

            print(
                "COMPARING ROUTES:",
                old_route,
                new_route
            )

            if old_route == new_route:

                return response(409, {
                    "error": "You already have an active trip on this route and date",
                    "userId": user_id,
                    "existingTripId": existing.get("tripId")
                })

        # 6. Validate fare

        try:
            total_fare = Decimal(
                str(body.get("totalFare", 0))
            )
        except Exception:
            return response(400, {
                "error": "Invalid totalFare"
            })

        if not total_fare.is_finite() or total_fare < 0:
            return response(400, {
                "error": "Invalid totalFare"
            })

        # 7. Generate ID

        trip_id = str(uuid.uuid4())
        now = datetime.utcnow().isoformat()

        # 8. Create Trips item

        trip = {
            "tripId": trip_id,
            "userId": user_id,
            "name": str(body["name"]).strip(),
            "from": start,
            "to": end,
            "stops": stops,
            "date": body["date"],
            "departureTime": str(body["departureTime"]).strip(),
            "pickupPoint": str(body.get("pickupPoint", "")).strip(),
            "dropPoint": str(body.get("dropPoint", "")).strip(),
            "luggage": str(body.get("luggage", "medium")),
            "mode": str(body["mode"]).strip(),
            "totalFare": total_fare,
            "womenOnly": bool(body.get("womenOnly", False)),
            "roomId": "",
            "status": "active",
            "reached": False,
            "createdAt": now,
            "updatedAt": now
        }

        # 9. Optional emergency email

        emergency_email = str(
            body.get("emergencyEmail", "")
        ).strip()

        if emergency_email:
            trip["emergencyEmail"] = emergency_email

        # 10. UserTrips item

        user_trip = {
            "userId": user_id,
            "tripId": trip_id,
            "role": "posted",
            "status": "active",
            "createdAt": now
        }

        # 11. Serialize

        serialized_trip = serialize_item(trip)
        serialized_user_trip = serialize_item(user_trip)

        # 12. Transaction

        transaction_items = [
            {
                "Put": {
                    "TableName": "Trips",
                    "Item": serialized_trip,
                    "ConditionExpression": "attribute_not_exists(tripId)"
                }
            },
            {
                "Put": {
                    "TableName": "UserTrips",
                    "Item": serialized_user_trip,
                    "ConditionExpression": (
                        "attribute_not_exists(userId) AND "
                        "attribute_not_exists(tripId)"
                    )
                }
            }
        ]

        dynamodb_client.transact_write_items(
            TransactItems=transaction_items
        )

        # 13. Success

        return response(201, {
            "message": "Trip created successfully",
            "tripId": trip_id,
            "trip": trip
        })

    except ClientError as e:

        print(
            "DYNAMODB ERROR:",
            json.dumps(e.response, default=json_default)
        )

        return response(500, {
            "error": "Database operation failed",
            "details": e.response.get(
                "Error", {}
            ).get("Message", str(e))
        })

    except Exception as e:

        print("UNEXPECTED ERROR:", repr(e))

        return response(500, {
            "error": "Internal Server Error",
            "details": str(e)
        })
