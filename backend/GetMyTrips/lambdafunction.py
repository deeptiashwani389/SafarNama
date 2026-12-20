
import json
import boto3

from decimal import Decimal
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

# -----------------------------------
# AWS CONNECTION
# -----------------------------------

REGION = "ap-southeast-2"

dynamodb = boto3.resource(
    "dynamodb",
    region_name=REGION
)

user_trips_table = dynamodb.Table("UserTrips")
trips_table = dynamodb.Table("Trips")


# -----------------------------------
# JSON SERIALIZER
# -----------------------------------

def json_default(value):

    if isinstance(value, Decimal):
        if value % 1 == 0:
            return int(value)

        return float(value)

    return str(value)


# -----------------------------------
# RESPONSE
# -----------------------------------

def response(status_code, body):

    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "*",
            "Access-Control-Allow-Methods": "OPTIONS,GET"
        },
        "body": json.dumps(body, default=json_default)
    }


# -----------------------------------
# MAIN LAMBDA
# -----------------------------------

def lambda_handler(event, context):

    try:

        # 1. Get userId

        query_params = event.get(
            "queryStringParameters"
        ) or {}

        user_id = query_params.get("userId")

        if not user_id:
            path_params = event.get(
                "pathParameters"
            ) or {}

            user_id = path_params.get("userId")

        if not user_id:
            return response(400, {
                "error": "userId is required"
            })

        user_id = str(user_id).strip()

        # 2. Fetch all UserTrips records

        user_trip_records = []

        result = user_trips_table.query(
            KeyConditionExpression=Key("userId").eq(user_id)
        )

        user_trip_records.extend(
            result.get("Items", [])
        )

        while "LastEvaluatedKey" in result:

            result = user_trips_table.query(
                KeyConditionExpression=Key("userId").eq(user_id),
                ExclusiveStartKey=result["LastEvaluatedKey"]
            )

            user_trip_records.extend(
                result.get("Items", [])
            )

        # 3. Fetch trip details

        my_trips = []

        for user_trip in user_trip_records:

            trip_id = user_trip.get("tripId")

            if not trip_id:
                continue

            # Skip cancelled memberships
            membership_status = user_trip.get(
                "status", "active"
            )

            if membership_status != "active":
                continue

            trip_result = trips_table.get_item(
                Key={"tripId": trip_id}
            )

            trip = trip_result.get("Item")

            if not trip:
                continue

            # Copy trip so membership fields don't modify
            # the original DynamoDB item.

            trip = dict(trip)

            # 4. Add membership details

            trip["role"] = user_trip.get(
                "role", "joined"
            )

            trip["membershipStatus"] = membership_status

            trip["membershipCreatedAt"] = user_trip.get(
                "createdAt", ""
            )

            trip["roomId"] = user_trip.get(
                "roomId",
                trip.get("roomId", "")
            )

            # Indicate whether this is a posted or joined trip

            trip["isJoinedTrip"] = (
                trip["role"] == "joined"
            )

            my_trips.append(trip)

        # 5. Sort trips

        my_trips.sort(
            key=lambda x: (
                x.get("date", ""),
                x.get("departureTime", "")
            )
        )

        # 6. Return response

        return response(200, {
            "message": "My trips fetched successfully",
            "userId": user_id,
            "totalTrips": len(my_trips),
            "trips": my_trips
        })

    except ClientError as e:

        print("DYNAMODB ERROR:", e.response)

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
