
import json
import boto3
import uuid
import time
from decimal import Decimal
from boto3.dynamodb.conditions import Attr

dynamodb = boto3.resource("dynamodb")

trips_table = dynamodb.Table("Trips")
rooms_table = dynamodb.Table("Rooms")


def json_default(value):
    if isinstance(value, Decimal):
        if value % 1 == 0:
            return int(value)
        return float(value)
    raise TypeError


def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json"
        },
        "body": json.dumps(body, default=json_default)
    }


def lambda_handler(event, context):
    try:
        body = event.get("body", {})

        if isinstance(body, str):
            body = json.loads(body)

        if not isinstance(body, dict):
            return response(400, {"error": "Invalid request body"})

        trip_id = body.get("tripId")
        seats_total = body.get("seatsTotal", 4)

        if not trip_id:
            return response(400, {"error": "tripId is required"})

        if (
            isinstance(seats_total, bool)
            or not isinstance(seats_total, int)
            or seats_total < 2
            or seats_total > 4
        ):
            return response(
                400,
                {"error": "seatsTotal must be between 2 and 4"}
            )

        # Fetch trip
        trip_result = trips_table.get_item(
            Key={"tripId": trip_id}
        )

        trip = trip_result.get("Item")

        if not trip:
            return response(404, {"error": "Trip not found"})

        if str(trip.get("mode", "")).lower() != "cab":
            return response(
                400,
                {"error": "Rooms can only be created for cab trips"}
            )

        # Check existing roomId directly in Trips
        existing_room_id = trip.get("roomId")

        if existing_room_id:
            return response(
                200,
                {
                    "message": "Room already exists",
                    "roomId": existing_room_id
                }
            )

        # Check whether trip already belongs to a room
        scan_kwargs = {
            "FilterExpression": Attr("members").contains(trip_id),
            "ProjectionExpression": "roomId"
        }

        while True:
            result = rooms_table.scan(**scan_kwargs)

            if result.get("Items"):
                existing_room_id = result["Items"][0]["roomId"]

                # Repair Trips table if room exists but roomId is missing
                trips_table.update_item(
                    Key={"tripId": trip_id},
                    UpdateExpression="SET roomId = :roomId",
                    ExpressionAttributeValues={
                        ":roomId": existing_room_id
                    }
                )

                return response(
                    200,
                    {
                        "message": "Existing room linked to trip",
                        "roomId": existing_room_id
                    }
                )

            last_key = result.get("LastEvaluatedKey")

            if not last_key:
                break

            scan_kwargs["ExclusiveStartKey"] = last_key

        # Generate room ID
        room_id = "r" + uuid.uuid4().hex[:8]

        creator_name = trip.get("name", "Unknown")
        total_fare = Decimal(str(trip.get("totalFare", 0)))

        room = {
            "roomId": room_id,
            "creatorTripId": trip_id,
            "members": [trip_id],
            "memberNames": {
                trip_id: creator_name
            },
            "seatsTotal": seats_total,
            "seatsLeft": seats_total - 1,
            "totalFare": total_fare,
            "splitMode": "distance",
            "shares": {
                trip_id: total_fare
            },
            "from": trip.get("from", ""),
            "to": trip.get("to", ""),
            "date": trip.get("date", ""),
            "departureTime": trip.get("departureTime", ""),
            "pickupPoint": trip.get("pickupPoint", ""),
            "womenOnly": trip.get("womenOnly", False),
            "status": "open",
            "createdAt": int(time.time())
        }

        # Save room
        rooms_table.put_item(Item=room)

        # Link room to trip
        trips_table.update_item(
            Key={"tripId": trip_id},
            UpdateExpression="SET roomId = :roomId",
            ExpressionAttributeValues={
                ":roomId": room_id
            }
        )

        return response(
            201,
            {
                "message": "Room created and linked successfully",
                **room
            }
        )

    except Exception as error:
        print("createRoom error:", str(error))

        return response(
            500,
            {
                "error": "Internal server error",
                "details": str(error)
            }
        )
