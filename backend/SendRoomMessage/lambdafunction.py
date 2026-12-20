
import json
import boto3
import uuid
import time
from datetime import datetime, timezone

REGION = "ap-southeast-2"

dynamodb = boto3.resource("dynamodb", region_name=REGION)

rooms_table = dynamodb.Table("Rooms")
trips_table = dynamodb.Table("Trips")
users_table = dynamodb.Table("Users")
messages_table = dynamodb.Table("RoomMessages")


def response(status, body):
    return {
        "statusCode": status,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type",
            "Access-Control-Allow-Methods": "OPTIONS,POST"
        },
        "body": json.dumps(body)
    }


def lambda_handler(event, context):

    if event.get("httpMethod") == "OPTIONS":
        return response(200, {"message": "CORS OK"})

    try:
        room_id = (event.get("pathParameters") or {}).get("roomId")

        body = json.loads(event.get("body") or "{}")

        user_id = (body.get("userId") or "").strip().lower()
        message = (body.get("message") or "").strip()

        if not room_id or not user_id or not message:
            return response(400, {
                "message": "roomId, userId and message are required"
            })

        if len(message) > 1000:
            return response(400, {
                "message": "Message cannot exceed 1000 characters"
            })

        # Get room
        room_result = rooms_table.get_item(
            Key={"roomId": room_id}
        )
        room = room_result.get("Item")

        if not room:
            return response(404, {"message": "Room not found"})

        if room.get("status") not in ["open", "active"]:
            return response(400, {"message": "Room is not active"})

        # Check whether sender is the creator
        creator_trip_id = room.get("creatorTripId")
        creator = trips_table.get_item(
            Key={"tripId": creator_trip_id}
        ).get("Item", {})

        is_creator = (
            str(creator.get("userId", "")).strip().lower() == user_id
        )

        # Check whether sender is a joined member
        joined_ids = [
            str(uid).strip().lower()
            for uid in room.get("joinedUserIds", [])
        ]

        is_joined_member = user_id in joined_ids

        if not is_creator and not is_joined_member:
            return response(403, {
                "message": "You are not a member of this room"
            })

        # Get sender name from Users table
        user = users_table.get_item(
            Key={"userId": user_id}
        ).get("Item", {})

        sender_name = user.get("name", "User")

        # Create chronologically sortable message ID
        now = datetime.now(timezone.utc)
        message_id = f"{int(time.time() * 1000)}#{uuid.uuid4()}"

        message_item = {
            "roomId": room_id,
            "messageId": message_id,
            "senderId": user_id,
            "senderName": sender_name,
            "message": message,
            "createdAt": now.isoformat()
        }

        messages_table.put_item(Item=message_item)

        return response(201, {
            "message": "Message sent successfully",
            "chatMessage": message_item
        })

    except Exception as e:
        print("ERROR:", str(e))
        return response(500, {
            "message": "Internal server error",
            "details": str(e)
        })
