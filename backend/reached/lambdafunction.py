
import json
import boto3
from boto3.dynamodb.types import TypeSerializer
from botocore.exceptions import ClientError

REGION = "ap-southeast-2"

dynamodb = boto3.resource("dynamodb", region_name=REGION)
client = boto3.client("dynamodb", region_name=REGION)

rooms_table = dynamodb.Table("Rooms")
trips_table = dynamodb.Table("Trips")
user_trips_table = dynamodb.Table("UserTrips")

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


def av(value):
    return serializer.serialize(value)


def mark_reached(room_id, creator_trip, user_id):

    creator_trip_id = creator_trip["tripId"]
    creator_user_id = creator_trip.get("userId")

    is_creator = user_id == creator_user_id

    # Get membership record
    membership_result = user_trips_table.get_item(
        Key={
            "userId": user_id,
            "tripId": creator_trip_id
        }
    )

    membership = membership_result.get("Item")

    if not membership:
        return response(403, {
            "message": "You are not a member of this trip"
        })

    if membership.get("status") != "active":
        return response(400, {
            "message": "Your trip membership is not active"
        })

    if membership.get("reached") is True:
        return response(409, {
            "message": "You have already marked yourself as reached"
        })

    # Prepare transaction
    transactions = []

    # Update room only if room exists
    if room_id:

        room_result = rooms_table.get_item(
            Key={"roomId": room_id}
        )

        room = room_result.get("Item")

        if not room:
            return response(404, {
                "message": "Room not found"
            })

        if room.get("creatorTripId") != creator_trip_id:
            return response(400, {
                "message": "Room and trip do not match"
            })

        transactions.append({
            "Update": {
                "TableName": "Rooms",
                "Key": {
                    "roomId": av(room_id)
                },
                "UpdateExpression": (
                    "SET reachedUserIds = list_append("
                    "if_not_exists(reachedUserIds, :empty), :newUser)"
                ),
                "ConditionExpression": (
                    "attribute_not_exists(reachedUserIds) "
                    "OR NOT contains(reachedUserIds, :uid)"
                ),
                "ExpressionAttributeValues": {
                    ":empty": {"L": []},
                    ":newUser": {
                        "L": [{"S": user_id}]
                    },
                    ":uid": {"S": user_id}
                }
            }
        })

    # Creator's actual trip record
    if is_creator:
        transactions.append({
            "Update": {
                "TableName": "Trips",
                "Key": {
                    "tripId": av(creator_trip_id)
                },
                "UpdateExpression": "SET reached = :yes",
                "ConditionExpression": (
                    "attribute_not_exists(reached) OR reached = :no"
                ),
                "ExpressionAttributeValues": {
                    ":yes": {"BOOL": True},
                    ":no": {"BOOL": False}
                }
            }
        })

    # Update only this user's membership
    transactions.append({
        "Update": {
            "TableName": "UserTrips",
            "Key": {
                "userId": av(user_id),
                "tripId": av(creator_trip_id)
            },
            "UpdateExpression": "SET reached = :yes",
            "ConditionExpression": (
                "#st = :active "
                "AND (attribute_not_exists(reached) OR reached = :no)"
            ),
            "ExpressionAttributeNames": {
                "#st": "status"
            },
            "ExpressionAttributeValues": {
                ":yes": {"BOOL": True},
                ":no": {"BOOL": False},
                ":active": {"S": "active"}
            }
        }
    })

    client.transact_write_items(
        TransactItems=transactions
    )

    return response(200, {
        "message": "Reached status updated successfully",
        "roomId": room_id,
        "tripId": creator_trip_id,
        "userId": user_id,
        "role": "creator" if is_creator else "joined",
        "reached": True
    })


def lambda_handler(event, context):

    try:
        path_params = event.get("pathParameters") or {}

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

        # Route 1: POST /rooms/{roomId}/reached
        room_id = path_params.get("roomId")

        if room_id:

            room_result = rooms_table.get_item(
                Key={"roomId": room_id}
            )

            room = room_result.get("Item")

            if not room:
                return response(404, {
                    "message": "Room not found"
                })

            creator_trip_id = room.get("creatorTripId")

            if not creator_trip_id:
                return response(400, {
                    "message": "Creator trip ID missing"
                })

            trip_result = trips_table.get_item(
                Key={"tripId": creator_trip_id}
            )

            creator_trip = trip_result.get("Item")

            if not creator_trip:
                return response(404, {
                    "message": "Creator trip not found"
                })

            return mark_reached(
                room_id,
                creator_trip,
                user_id
            )

        # Route 2: POST /trips/{id}/reached
        trip_id = path_params.get("id")

        if trip_id:

            trip_result = trips_table.get_item(
                Key={"tripId": trip_id}
            )

            trip = trip_result.get("Item")

            if not trip:
                return response(404, {
                    "message": "Trip not found"
                })

            # Only trip owner can use this route
            if trip.get("userId") != user_id:
                return response(403, {
                    "message": "Only trip creator can mark this trip as reached"
                })

            if trip.get("status") != "active":
                return response(400, {
                    "message": "Trip is not active"
                })

            return mark_reached(
                trip.get("roomId"),
                trip,
                user_id
            )

        return response(400, {
            "message": "roomId or trip id is required"
        })

    except ClientError as e:

        error_code = e.response.get("Error", {}).get("Code", "")

        if error_code == "TransactionCanceledException":
            return response(409, {
                "message": "Reached update could not be completed",
                "details": "You may have already marked reached, or membership data changed."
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
