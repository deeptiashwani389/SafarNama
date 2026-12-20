
import json
import boto3
from boto3.dynamodb.types import TypeSerializer
from botocore.exceptions import ClientError

REGION = "ap-southeast-2"

dynamodb = boto3.resource("dynamodb", region_name=REGION)
client = boto3.client("dynamodb", region_name=REGION)

rooms_table = dynamodb.Table("Rooms")
trips_table = dynamodb.Table("Trips")

serializer = TypeSerializer()


def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*"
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
        # 1. Get roomId
        path_params = event.get("pathParameters") or {}
        room_id = path_params.get("roomId")

        if not room_id:
            return response(400, {
                "message": "roomId is required"
            })

        # 2. Get userId
        body = event.get("body")

        if isinstance(body, str):
            body = json.loads(body)
        elif body is None:
            body = {}

        user_id = body.get("userId")

        if not user_id:
            return response(400, {
                "message": "userId is required"
            })

        # 3. Fetch room
        room_result = rooms_table.get_item(
            Key={"roomId": room_id}
        )

        room = room_result.get("Item")

        if not room:
            return response(404, {
                "message": "Room not found"
            })

        # 4. Check room status
        if room.get("status") not in ["open", "active"]:
            return response(400, {
                "message": "Room is not active"
            })

        # 5. Check creator
        creator_trip_id = room.get("creatorTripId")

        if not creator_trip_id:
            return response(400, {
                "message": "Creator trip not found in room"
            })

        creator_result = trips_table.get_item(
            Key={"tripId": creator_trip_id}
        )

        creator_trip = creator_result.get("Item")

        if not creator_trip:
            return response(404, {
                "message": "Creator trip not found"
            })

        # Creator cannot leave through this endpoint
        if creator_trip.get("userId") == user_id:
            return response(400, {
                "message": "Creator cannot leave their own room. Delete or cancel the posted trip instead."
            })

        # 6. Find joined user index
        joined_user_ids = room.get("joinedUserIds", [])
        joined_members = room.get("joinedMembers", [])

        if user_id not in joined_user_ids:
            return response(404, {
                "message": "You are not a member of this room"
            })

        user_index = joined_user_ids.index(user_id)

        # Find matching member detail index
        member_index = None

        for index, member in enumerate(joined_members):
            if isinstance(member, dict) and member.get("userId") == user_id:
                member_index = index
                break

        # 7. Build update expression
        update_expression = (
            "SET seatsLeft = seatsLeft + :one "
            "REMOVE joinedUserIds[" + str(user_index) + "]"
        )

        if member_index is not None:
            update_expression += (
                ", joinedMembers[" + str(member_index) + "]"
            )

        # 8. Update room and membership atomically
        client.transact_write_items(
            TransactItems=[
                {
                    "Update": {
                        "TableName": "Rooms",
                        "Key": {
                            "roomId": {"S": room_id}
                        },
                        "UpdateExpression": update_expression,
                        "ConditionExpression": (
                            "contains(joinedUserIds, :uid) "
                            "AND (#st = :open OR #st = :active)"
                        ),
                        "ExpressionAttributeNames": {
                            "#st": "status"
                        },
                        "ExpressionAttributeValues": {
                            ":uid": {"S": user_id},
                            ":one": {"N": "1"},
                            ":open": {"S": "open"},
                            ":active": {"S": "active"}
                        }
                    }
                },
                {
                    "Update": {
                        "TableName": "UserTrips",
                        "Key": {
                            "userId": {"S": user_id},
                            "tripId": {"S": creator_trip_id}
                        },
                        "UpdateExpression": (
                            "SET #st = :cancelled"
                        ),
                        "ConditionExpression": (
                            "roomId = :rid AND #st = :active"
                        ),
                        "ExpressionAttributeNames": {
                            "#st": "status"
                        },
                        "ExpressionAttributeValues": {
                            ":cancelled": {"S": "cancelled"},
                            ":active": {"S": "active"},
                            ":rid": {"S": room_id}
                        }
                    }
                }
            ]
        )

        # 9. Fetch updated room
        updated_room = rooms_table.get_item(
            Key={"roomId": room_id}
        ).get("Item", {})

        total_members = (
            len(updated_room.get("members", []))
            + len(updated_room.get("joinedUserIds", []))
        )

        return response(200, {
            "message": "Room left successfully",
            "roomId": room_id,
            "userId": user_id,
            "totalMembers": total_members,
            "availableSeats": int(updated_room.get("seatsLeft", 0))
        })

    except ClientError as e:

        error_code = e.response.get("Error", {}).get("Code", "")

        if error_code == "TransactionCanceledException":
            return response(409, {
                "message": "Could not leave room",
                "details": "Membership may already be cancelled or room data may have changed. Please fetch the room again."
            })

        return response(500, {
            "message": "Database operation failed",
            "details": e.response.get("Error", {}).get("Message", str(e))
        })

    except Exception as e:
        return response(500, {
            "message": "Internal Server Error",
            "details": str(e)
        })
