import json
import boto3
from boto3.dynamodb.conditions import Key

REGION = "ap-southeast-2"

dynamodb = boto3.resource("dynamodb", region_name=REGION)

rooms_table = dynamodb.Table("Rooms")
trips_table = dynamodb.Table("Trips")
messages_table = dynamodb.Table("RoomMessages")


def response(status, body):
    return {
        "statusCode": status,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type",
            "Access-Control-Allow-Methods": "OPTIONS,GET"
        },
        "body": json.dumps(body, default=str)
    }


def lambda_handler(event, context):

    method = (
        event.get("httpMethod")
        or event.get("requestContext", {}).get("http", {}).get("method")
    )

    if method == "OPTIONS":
        return response(200, {"message": "CORS OK"})

    try:
        room_id = (event.get("pathParameters") or {}).get("roomId")

        params = event.get("queryStringParameters") or {}
        user_id = (params.get("userId") or "").strip().lower()

        if not room_id or not user_id:
            return response(400, {
                "message": "roomId and userId are required"
            })

        room = rooms_table.get_item(
            Key={"roomId": room_id}
        ).get("Item")

        if not room:
            return response(404, {"message": "Room not found"})

        is_member = False

        # 1. Check creator trip
        creator_trip_id = room.get("creatorTripId")

        if creator_trip_id:
            creator = trips_table.get_item(
                Key={"tripId": creator_trip_id}
            ).get("Item") or {}

            creator_user_id = str(
                creator.get("userId", "")
            ).strip().lower()

            if creator_user_id == user_id:
                is_member = True

        # 2. Check joinedUserIds
        joined_ids = {
            str(uid).strip().lower()
            for uid in room.get("joinedUserIds", [])
        }

        if user_id in joined_ids:
            is_member = True

        # 3. Check joinedMembers objects
        for member in room.get("joinedMembers", []):

            if not isinstance(member, dict):
                continue

            member_user_id = str(
                member.get("userId", "")
            ).strip().lower()

            if member_user_id == user_id:
                is_member = True
                break

        # 4. Check users whose trips are stored in room.members
        for trip_id in room.get("members", []):

            if is_member:
                break

            trip = trips_table.get_item(
                Key={"tripId": str(trip_id)}
            ).get("Item") or {}

            trip_user_id = str(
                trip.get("userId", "")
            ).strip().lower()

            if trip_user_id == user_id:
                is_member = True
                break

        if not is_member:
            return response(403, {
                "message": "You are not a member of this room"
            })

        # Fetch latest 50 messages
        result = messages_table.query(
            KeyConditionExpression=Key("roomId").eq(room_id),
            ScanIndexForward=False,
            Limit=50
        )

        messages = result.get("Items", [])
        messages.reverse()

        return response(200, {
            "message": "Messages fetched successfully",
            "roomId": room_id,
            "totalMessages": len(messages),
            "messages": messages
        })

    except Exception as e:
        print("GetRoomMessages ERROR:", str(e))

        return response(500, {
            "message": "Internal server error",
            "details": str(e)
        })