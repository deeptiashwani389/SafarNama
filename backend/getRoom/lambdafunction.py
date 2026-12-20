import json
import boto3
from decimal import Decimal

dynamodb = boto3.resource("dynamodb", region_name="ap-southeast-2")

rooms_table = dynamodb.Table("Rooms")
trips_table = dynamodb.Table("Trips")


def json_default(value):
    if isinstance(value, Decimal):
        if value % 1 == 0:
            return int(value)
        return float(value)
    return str(value)


def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "*",
            "Access-Control-Allow-Methods": "GET,OPTIONS"
        },
        "body": json.dumps(body, default=json_default)
    }


def lambda_handler(event, context):

    try:
        method = (
            event.get("httpMethod")
            or event.get("requestContext", {}).get("http", {}).get("method")
        )

        if method == "OPTIONS":
            return response(200, {"message": "OK"})

        room_id = (
            event.get("pathParameters", {}).get("roomId")
            if event.get("pathParameters")
            else None
        )

        if not room_id:
            return response(400, {"message": "roomId is required"})

        room = rooms_table.get_item(
            Key={"roomId": room_id}
        ).get("Item")

        if not room:
            return response(404, {"message": "Room not found"})

        member_details = []
        seen_trip_ids = set()
        seen_user_ids = set()

        # Creator ko bhi ensure karo ki member list mein ho
        trip_ids = list(room.get("members", []))

        creator_trip_id = room.get("creatorTripId")

        if creator_trip_id and creator_trip_id not in trip_ids:
            trip_ids.insert(0, creator_trip_id)

        # Trip post karne wale sabhi members
        for trip_id in trip_ids:

            if trip_id in seen_trip_ids:
                continue

            seen_trip_ids.add(trip_id)

            trip = trips_table.get_item(
                Key={"tripId": trip_id}
            ).get("Item")

            if not trip:
                continue

            user_id = str(trip.get("userId", "")).strip()

            if user_id and user_id in seen_user_ids:
                continue

            if user_id:
                seen_user_ids.add(user_id)

            member_details.append({
                "tripId": trip_id,
                "userId": user_id,
                "name": trip.get("name", "Unknown"),
                "from": trip.get("from"),
                "to": trip.get("to"),
                "mode": trip.get("mode"),
                "date": trip.get("date"),
                "departureTime": trip.get("departureTime"),
                "pickupPoint": trip.get("pickupPoint"),
                "dropPoint": trip.get("dropPoint"),
                "role": (
                    "creator"
                    if trip_id == creator_trip_id
                    else "member"
                ),
                "reached": trip.get("reached", False)
            })

        # JoinRoom se aaye members
        joined_user_ids = room.get("joinedUserIds", [])
        joined_members = room.get("joinedMembers", [])

        joined_member_map = {}

        for member in joined_members:

            if isinstance(member, dict) and member.get("userId"):
                uid = str(member["userId"]).strip()
                joined_member_map[uid] = member

        reached_user_ids = {
            str(uid).strip()
            for uid in room.get("reachedUserIds", [])
        }

        for user_id in joined_user_ids:

            user_id = str(user_id).strip()

            if user_id in seen_user_ids:
                continue

            joined_info = joined_member_map.get(user_id, {})

            member_details.append({
                "userId": user_id,
                "name": joined_info.get("name", "Unknown"),
                "role": "joined",
                "reached": user_id in reached_user_ids,
                "joinedAt": joined_info.get("joinedAt")
            })

            seen_user_ids.add(user_id)

        room["memberDetails"] = member_details
        room["memberUserIds"] = list(seen_user_ids)
        room["totalMembers"] = len(member_details)
        room["joinedUserCount"] = len(joined_user_ids)

        return response(200, {
            "message": "Room fetched successfully",
            "room": room
        })

    except Exception as e:
        print("GetRoom Error:", str(e))

        return response(500, {
            "message": "Internal Server Error",
            "details": str(e)
        })