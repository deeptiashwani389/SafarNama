
import json
import boto3
from decimal import Decimal
from boto3.dynamodb.conditions import Attr
from botocore.exceptions import ClientError

dynamodb = boto3.resource(
    "dynamodb",
    region_name="ap-southeast-2"
)

trips_table = dynamodb.Table("Trips")
rooms_table = dynamodb.Table("Rooms")
user_trips_table = dynamodb.Table("UserTrips")


def json_default(value):
    if isinstance(value, Decimal):
        if value % 1 == 0:
            return int(value)
        return float(value)


def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "*",
            "Access-Control-Allow-Methods": "DELETE,OPTIONS"
        },
        "body": json.dumps(body, default=json_default)
    }


def lambda_handler(event, context):

    try:
        if event.get("httpMethod") == "OPTIONS":
            return response(200, {"message": "OK"})

        path_params = event.get("pathParameters") or {}
        trip_id = path_params.get("id")

        if not trip_id:
            return response(400, {
                "message": "tripId is required"
            })

        body = event.get("body")

        if isinstance(body, str):
            body = json.loads(body) if body else {}
        elif not isinstance(body, dict):
            body = {}

        user_id = (
            (event.get("queryStringParameters") or {}).get("userId")
            or body.get("userId")
        )

        if not user_id:
            return response(400, {
                "message": "userId is required"
            })

        # 1. Fetch trip
        trip_result = trips_table.get_item(
            Key={"tripId": trip_id}
        )

        trip = trip_result.get("Item")

        if not trip:
            return response(404, {
                "message": "Trip not found"
            })

        # 2. Verify owner
        if trip.get("userId") != user_id:
            return response(403, {
                "message": "You are not authorized to delete this trip"
            })

        if trip.get("status") == "cancelled":
            return response(400, {
                "message": "Trip is already cancelled"
            })

        room_id = trip.get("roomId")

        # 3. Find room if roomId is missing on Trip
        if not room_id:
            room_result = rooms_table.scan(
                FilterExpression=Attr("creatorTripId").eq(trip_id)
            )
            rooms = room_result.get("Items", [])

            if rooms:
                room_id = rooms[0].get("roomId")

        cancelled_members = []

        # 4. If creator has a room, cancel room and memberships
        if room_id:

            room_result = rooms_table.get_item(
                Key={"roomId": room_id}
            )

            room = room_result.get("Item")

            if room:

                if room.get("creatorTripId") != trip_id:
                    return response(409, {
                        "message": "This trip is not the creator of the linked room"
                    })

                # Collect joined users
                joined_user_ids = room.get("joinedUserIds", [])

                # Also collect users from joinedMembers
                for member in room.get("joinedMembers", []):
                    if isinstance(member, dict):
                        joined_id = member.get("userId")
                        if joined_id:
                            joined_user_ids.append(joined_id)

                joined_user_ids = list(set(joined_user_ids))

                # Cancel each joined user's membership
                for joined_user_id in joined_user_ids:

                    try:
                        user_trips_table.update_item(
                            Key={
                                "userId": joined_user_id,
                                "tripId": trip_id
                            },
                            UpdateExpression="SET #s = :cancelled",
                            ExpressionAttributeNames={
                                "#s": "status"
                            },
                            ExpressionAttributeValues={
                                ":cancelled": "cancelled"
                            }
                        )

                        cancelled_members.append(joined_user_id)

                    except ClientError as e:
                        print(
                            "Membership update error:",
                            joined_user_id,
                            str(e)
                        )

                # Cancel room
                rooms_table.update_item(
                    Key={"roomId": room_id},
                    UpdateExpression="""
                        SET #s = :cancelled,
                            seatsLeft = :zero
                    """,
                    ExpressionAttributeNames={
                        "#s": "status"
                    },
                    ExpressionAttributeValues={
                        ":cancelled": "cancelled",
                        ":zero": 0
                    }
                )

        # 5. Cancel trip instead of physically deleting
        trips_table.update_item(
            Key={"tripId": trip_id},
            UpdateExpression="SET #s = :cancelled",
            ExpressionAttributeNames={
                "#s": "status"
            },
            ExpressionAttributeValues={
                ":cancelled": "cancelled"
            }
        )

        # 6. Cancel creator's UserTrips record
        user_trips_table.update_item(
            Key={
                "userId": user_id,
                "tripId": trip_id
            },
            UpdateExpression="SET #s = :cancelled",
            ExpressionAttributeNames={
                "#s": "status"
            },
            ExpressionAttributeValues={
                ":cancelled": "cancelled"
            }
        )

        return response(200, {
            "message": "Trip cancelled successfully",
            "tripId": trip_id,
            "roomId": room_id,
            "cancelledMembers": cancelled_members
        })

    except Exception as e:
        print("DeleteTrip Error:", str(e))

        return response(500, {
            "message": "Internal Server Error",
            "details": str(e)
        })
