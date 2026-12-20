
import json
import boto3

from decimal import Decimal
from datetime import datetime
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

trips_table = dynamodb.Table("Trips")
rooms_table = dynamodb.Table("Rooms")
user_trips_table = dynamodb.Table("UserTrips")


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
            "Access-Control-Allow-Methods": "OPTIONS,PATCH"
        },
        "body": json.dumps(body, default=str)
    }


# -----------------------------------
# HELPERS
# -----------------------------------

def normalize(value):
    return str(value).strip().lower()


def get_route(from_place, stops, to_place):

    route = [normalize(from_place)]

    route.extend(
        normalize(stop) for stop in stops
    )

    route.append(normalize(to_place))

    return route


def find_creator_room(trip_id):

    scan_result = rooms_table.scan(
        FilterExpression=Attr("creatorTripId").eq(trip_id)
    )

    rooms = scan_result.get("Items", [])

    while "LastEvaluatedKey" in scan_result:

        scan_result = rooms_table.scan(
            FilterExpression=Attr("creatorTripId").eq(trip_id),
            ExclusiveStartKey=scan_result["LastEvaluatedKey"]
        )

        rooms.extend(scan_result.get("Items", []))

    return rooms[0] if rooms else None


# -----------------------------------
# MAIN LAMBDA
# -----------------------------------

def lambda_handler(event, context):

    try:

        # 1. Read trip ID

        path_params = event.get("pathParameters") or {}

        trip_id = path_params.get("id")

        if not trip_id:
            return response(400, {
                "error": "Trip ID is required in URL"
            })

        # 2. Read body

        body = event.get("body", {})

        if isinstance(body, str):
            body = json.loads(body) if body else {}

        if not isinstance(body, dict):
            return response(400, {
                "error": "Invalid request body"
            })

        # 3. Get user ID

        user_id = body.get("userId")

        if not user_id:
            return response(400, {
                "error": "userId is required"
            })

        user_id = str(user_id).strip()

        # 4. Fetch trip

        trip_result = trips_table.get_item(
            Key={"tripId": trip_id}
        )

        existing_trip = trip_result.get("Item")

        if not existing_trip:
            return response(404, {
                "error": "Trip not found"
            })

        # 5. Ownership check

        if str(existing_trip.get("userId", "")) != user_id:
            return response(403, {
                "error": "You cannot edit another user's trip"
            })

        # 6. Verify UserTrips membership

        membership_result = user_trips_table.get_item(
            Key={
                "userId": user_id,
                "tripId": trip_id
            }
        )

        membership = membership_result.get("Item")

        if not membership:
            return response(403, {
                "error": "Trip membership not found"
            })

        if membership.get("role") != "posted":
            return response(403, {
                "error": "Only trips posted by you can be edited"
            })

        if membership.get("status", "active") != "active":
            return response(400, {
                "error": "This trip is not active"
            })

        if existing_trip.get("status", "active") != "active":
            return response(400, {
                "error": "Only active trips can be edited"
            })

        # 7. Allowed fields

        allowed_fields = {
            "name",
            "from",
            "to",
            "stops",
            "date",
            "departureTime",
            "pickupPoint",
            "dropPoint",
            "luggage",
            "mode",
            "totalFare",
            "womenOnly",
            "emergencyEmail"
        }

        updates = {
            key: value
            for key, value in body.items()
            if key in allowed_fields
        }

        if not updates:
            return response(400, {
                "error": "No valid fields provided for update"
            })

        # 8. Validate string fields

        for field in [
            "name",
            "from",
            "to",
            "mode",
            "departureTime",
            "pickupPoint",
            "dropPoint"
        ]:

            if field in updates:

                if (
                    not isinstance(updates[field], str)
                    or not updates[field].strip()
                ):
                    return response(400, {
                        "error": field + " must be a non-empty string"
                    })

                updates[field] = updates[field].strip()

        # 9. Validate stops

        if "stops" in updates:

            if not isinstance(updates["stops"], list):
                return response(400, {
                    "error": "stops must be a list"
                })

            if not all(
                isinstance(stop, str) and stop.strip()
                for stop in updates["stops"]
            ):
                return response(400, {
                    "error": "Every stop must be a non-empty string"
                })

            updates["stops"] = [
                stop.strip() for stop in updates["stops"]
            ]

        # 10. Validate date

        if "date" in updates:

            try:
                datetime.strptime(
                    updates["date"],
                    "%Y-%m-%d"
                )

            except (ValueError, TypeError):
                return response(400, {
                    "error": "Date must be in YYYY-MM-DD format"
                })

        # 11. Validate totalFare

        if "totalFare" in updates:

            try:
                fare = Decimal(str(updates["totalFare"]))

                if not fare.is_finite() or fare < 0:
                    raise ValueError()

                updates["totalFare"] = fare

            except Exception:
                return response(400, {
                    "error": "Invalid totalFare"
                })

        # 12. Validate womenOnly

        if "womenOnly" in updates:

            if not isinstance(updates["womenOnly"], bool):
                return response(400, {
                    "error": "womenOnly must be true or false"
                })

        # 13. Validate emergencyEmail

        if "emergencyEmail" in updates:

            if not isinstance(updates["emergencyEmail"], str):
                return response(400, {
                    "error": "emergencyEmail must be a string"
                })

            updates["emergencyEmail"] = updates["emergencyEmail"].strip()

        # 14. Build updated trip

        updated_trip = dict(existing_trip)
        updated_trip.update(updates)

        # 15. Duplicate route/date check

        new_route = get_route(
            updated_trip.get("from", ""),
            updated_trip.get("stops", []),
            updated_trip.get("to", "")
        )

        scan_result = trips_table.scan(
            FilterExpression=Attr("userId").eq(user_id)
        )

        all_user_trips = scan_result.get("Items", [])

        while "LastEvaluatedKey" in scan_result:

            scan_result = trips_table.scan(
                FilterExpression=Attr("userId").eq(user_id),
                ExclusiveStartKey=scan_result["LastEvaluatedKey"]
            )

            all_user_trips.extend(
                scan_result.get("Items", [])
            )

        for other_trip in all_user_trips:

            if other_trip.get("tripId") == trip_id:
                continue

            if other_trip.get("status", "active") != "active":
                continue

            if other_trip.get("date") != updated_trip.get("date"):
                continue

            other_route = get_route(
                other_trip.get("from", ""),
                other_trip.get("stops", []),
                other_trip.get("to", "")
            )

            if other_route == new_route:
                return response(409, {
                    "error": "You already have another active trip on this route and date"
                })

        # 16. Find linked room

        room_id = existing_trip.get("roomId")
        room = None

        if room_id:

            room_result = rooms_table.get_item(
                Key={"roomId": room_id}
            )

            room = room_result.get("Item")

        else:

            room = find_creator_room(trip_id)

            if room:
                room_id = room.get("roomId")

        if room:

            if room.get("creatorTripId") != trip_id:
                return response(409, {
                    "error": "Linked room does not belong to this trip"
                })

            if room.get("status") not in ["open", "active"]:
                return response(409, {
                    "error": "Cannot edit a trip linked to a cancelled or inactive room"
                })

        # 17. Build Trip update expression

        set_expressions = []
        remove_expressions = []

        expression_names = {}
        expression_values = {}

        for index, (field, value) in enumerate(updates.items()):

            name_key = "#field" + str(index)

            expression_names[name_key] = field

            if field == "emergencyEmail" and value == "":
                remove_expressions.append(name_key)
                continue

            value_key = ":value" + str(index)

            set_expressions.append(
                name_key + " = " + value_key
            )

            expression_values[value_key] = value

        expression_names["#updatedAt"] = "updatedAt"

        expression_values[":updatedAt"] = datetime.utcnow().isoformat()

        set_expressions.append(
            "#updatedAt = :updatedAt"
        )

        update_expression = "SET " + ", ".join(set_expressions)

        if remove_expressions:
            update_expression += (
                " REMOVE " + ", ".join(remove_expressions)
            )

        # 18. Update Trips table

        update_result = trips_table.update_item(
            Key={"tripId": trip_id},

            UpdateExpression=update_expression,

            ConditionExpression=(
                "userId = :ownerId AND #tripStatus = :activeStatus"
            ),

            ExpressionAttributeNames={
                **expression_names,
                "#tripStatus": "status"
            },

            ExpressionAttributeValues={
                **expression_values,
                ":ownerId": user_id,
                ":activeStatus": "active"
            },

            ReturnValues="ALL_NEW"
        )

        updated_trip_result = update_result.get("Attributes", {})

        # 19. Synchronize linked Room

        room_updated = False
        shares_recalculation_required = False

        if room:

            room_updates = {}

            sync_fields = [
                "from",
                "to",
                "stops",
                "date",
                "departureTime",
                "pickupPoint",
                "dropPoint",
                "womenOnly"
            ]

            for field in sync_fields:

                if field in updates:
                    room_updates[field] = updates[field]

            # Sync fare
            if "totalFare" in updates:

                room_updates["totalFare"] = updates["totalFare"]

                joined_user_ids = room.get("joinedUserIds", [])

                # If creator is the only member, update creator share.
                # If other members exist, retain their distance-based
                # shares because exact distances are not available here.

                if (
                    len(joined_user_ids) == 0
                    and len(room.get("members", [])) <= 1
                ):

                    shares = dict(room.get("shares", {}))

                    shares[trip_id] = updates["totalFare"]

                    room_updates["shares"] = shares

                else:
                    shares_recalculation_required = True

            if room_updates:

                room_set_expressions = []
                room_names = {}
                room_values = {}

                for index, (field, value) in enumerate(room_updates.items()):

                    name_key = "#rfield" + str(index)
                    value_key = ":rvalue" + str(index)

                    room_names[name_key] = field
                    room_values[value_key] = value

                    room_set_expressions.append(
                        name_key + " = " + value_key
                    )

                room_names["#roomStatus"] = "status"

                rooms_table.update_item(
                    Key={"roomId": room_id},

                    UpdateExpression=(
                        "SET " + ", ".join(room_set_expressions)
                    ),

                    ConditionExpression=(
                        "creatorTripId = :creatorTripId "
                        "AND (#roomStatus = :open OR #roomStatus = :active)"
                    ),

                    ExpressionAttributeNames=room_names,

                    ExpressionAttributeValues={
                        **room_values,
                        ":creatorTripId": trip_id,
                        ":open": "open",
                        ":active": "active"
                    }
                )

                room_updated = True

        # 20. Success response

        return response(200, {
            "message": "Trip updated successfully",
            "trip": updated_trip_result,
            "roomId": room_id,
            "roomUpdated": room_updated,
            "sharesRecalculationRequired": shares_recalculation_required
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
