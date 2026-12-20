
import json
import boto3
import os
from datetime import datetime, timezone
from boto3.dynamodb.types import TypeSerializer

dynamodb = boto3.resource("dynamodb")
client = boto3.client("dynamodb")
serializer = TypeSerializer()

rooms_table = dynamodb.Table(os.environ.get("ROOMS_TABLE", "Rooms"))
trips_table = dynamodb.Table(os.environ.get("TRIPS_TABLE", "Trips"))
users_table = dynamodb.Table(os.environ.get("USERS_TABLE", "Users"))

USER_TRIPS_TABLE = os.environ.get("USER_TRIPS_TABLE", "UserTrips")


def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type",
            "Access-Control-Allow-Methods": "OPTIONS,POST"
        },
        "body": json.dumps(body, default=str)
    }


def serialize_item(item):
    return {
        key: serializer.serialize(value)
        for key, value in item.items()
    }


def lambda_handler(event, context):
    try:
        if event.get("httpMethod") == "OPTIONS":
            return response(200, {"message": "OK"})

        path_params = event.get("pathParameters") or {}
        room_id = path_params.get("roomId")

        body = event.get("body") or {}
        if isinstance(body, str):
            body = json.loads(body)

        user_id = str(body.get("userId", "")).strip().lower()

        if not room_id or not user_id:
            return response(400, {
                "message": "roomId and userId are required"
            })

        # 1. Fetch joining user's profile
        user_result = users_table.get_item(
            Key={"userId": user_id}
        )
        user = user_result.get("Item")

        if not user:
            return response(404, {
                "message": "User profile not found. Please login again."
            })

        gender = str(user.get("gender", "")).lower()

        # 2. Fetch room
        room_result = rooms_table.get_item(
            Key={"roomId": room_id}
        )
        room = room_result.get("Item")

        if not room:
            return response(404, {
                "message": "Room not found"
            })

        if room.get("status") != "open":
            return response(400, {
                "message": "This room is not open for joining"
            })

        creator_trip_id = room.get("creatorTripId")

        if not creator_trip_id:
            return response(400, {
                "message": "Room has no creator trip"
            })

        # 3. Fetch creator's trip
        trip_result = trips_table.get_item(
            Key={"tripId": creator_trip_id}
        )
        creator_trip = trip_result.get("Item")

        if not creator_trip:
            return response(404, {
                "message": "Creator trip not found"
            })

        if creator_trip.get("status") != "active":
            return response(400, {
                "message": "This trip is not active"
            })

        # 4. Creator cannot join their own room
        if str(creator_trip.get("userId", "")).lower() == user_id:
            return response(400, {
                "message": "You cannot join your own room"
            })

        # 5. Women Only validation
        women_only = creator_trip.get("womenOnly", False)

        if women_only is True and gender != "female":
            return response(403, {
                "message": "This is a Women Only trip. You are not eligible to join."
            })

        # 6. Prevent duplicate joining
        joined_user_ids = room.get("joinedUserIds", [])

        if user_id in joined_user_ids:
            return response(409, {
                "message": "You have already joined this room"
            })

        seats_left = int(room.get("seatsLeft", 0))

        if seats_left <= 0:
            return response(400, {
                "message": "No seats available in this room"
            })

        now = datetime.now(timezone.utc).isoformat()

        joined_member = {
            "userId": user_id,
            "name": user.get("name", ""),
            "email": user.get("email", ""),
            "gender": gender,
            "joinedAt": now
        }

        user_trip_item = {
            "userId": user_id,
            "tripId": creator_trip_id,
            "role": "joined",
            "status": "active",
            "roomId": room_id,
            "createdAt": now
        }

        # 7. Update room and UserTrips atomically
        client.transact_write_items(
            TransactItems=[
                {
                    "Update": {
                        "TableName": rooms_table.name,
                        "Key": serialize_item({
                            "roomId": room_id
                        }),
                        "UpdateExpression": (
                            "SET seatsLeft = seatsLeft - :one, "
                            "joinedUserIds = list_append("
                            "if_not_exists(joinedUserIds, :emptyList), :userList), "
                            "joinedMembers = list_append("
                            "if_not_exists(joinedMembers, :emptyList), :memberList)"
                        ),
                        "ConditionExpression": (
                            "#status = :open "
                            "AND seatsLeft > :zero "
                            "AND (attribute_not_exists(joinedUserIds) "
                            "OR NOT contains(joinedUserIds, :userId))"
                        ),
                        "ExpressionAttributeNames": {
                            "#status": "status"
                        },
                        "ExpressionAttributeValues": serialize_item({
                            ":one": 1,
                            ":zero": 0,
                            ":open": "open",
                            ":userId": user_id,
                            ":userList": [user_id],
                            ":memberList": [joined_member],
                            ":emptyList": []
                        })
                    }
                },
                {
                    "Put": {
                        "TableName": USER_TRIPS_TABLE,
                        "Item": serialize_item(user_trip_item),
                        "ConditionExpression": (
                            "attribute_not_exists(userId) "
                            "AND attribute_not_exists(tripId)"
                        )
                    }
                }
            ]
        )

        return response(200, {
            "message": "Joined room successfully",
            "roomId": room_id,
            "tripId": creator_trip_id,
            "seatsLeft": seats_left - 1
        })

    except client.exceptions.TransactionCanceledException as e:
        print("Join transaction cancelled:", str(e))
        return response(409, {
            "message": "Unable to join. Room may be full or you may have already joined."
        })

    except Exception as e:
        print("JoinRoom error:", str(e))
        return response(500, {
            "message": "Database operation failed",
            "details": str(e)
        })
