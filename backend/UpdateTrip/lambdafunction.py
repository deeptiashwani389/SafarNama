import json
import boto3
from datetime import datetime, timezone
from decimal import Decimal
from botocore.exceptions import ClientError

dynamodb = boto3.resource("dynamodb")
trips_table = dynamodb.Table("Trips")


ALLOWED_FIELDS = {
    "name",
    "from",
    "stops",
    "to",
    "date",
    "departureTime",
    "mode",
    "pickupPoint",
    "dropPoint",
    "luggage",
    "totalFare",
    "womenOnly",
    "emergencyEmail"
}

ROUTE_FIELDS = {
    "from",
    "stops",
    "to",
    "date",
    "departureTime",
    "mode"
}


def json_default(value):
    if isinstance(value, Decimal):
        if value % 1 == 0:
            return int(value)
        return float(value)

    raise TypeError(f"Type {type(value)} not serializable")


def get_body(event):
    body = event.get("body", {})

    if isinstance(body, str):
        return json.loads(body or "{}")

    return body or {}


def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type,Authorization",
            "Access-Control-Allow-Methods": "OPTIONS,PUT"
        },
        "body": json.dumps(body, default=json_default)
    }


def lambda_handler(event, context):
    try:
        if event.get("httpMethod") == "OPTIONS":
            return response(200, {"message": "OK"})

        path_params = event.get("pathParameters") or {}
        trip_id = path_params.get("tripId")

        if not trip_id:
            return response(400, {
                "error": "tripId is required in URL"
            })

        data = get_body(event)

        user_id = str(data.get("userId", "")).strip()

        if not user_id:
            return response(400, {
                "error": "userId is required"
            })

        updates = {
            key: value
            for key, value in data.items()
            if key in ALLOWED_FIELDS
        }

        if not updates:
            return response(400, {
                "error": "No valid fields provided for update"
            })

        # Validate stops
        if "stops" in updates:
            if not isinstance(updates["stops"], list):
                return response(400, {
                    "error": "stops must be a list"
                })

        # Validate date
        if "date" in updates:
            try:
                datetime.strptime(
                    updates["date"], "%Y-%m-%d"
                )
            except ValueError:
                return response(400, {
                    "error": "date must be in YYYY-MM-DD format"
                })

        # Fetch existing trip
        result = trips_table.get_item(
            Key={"tripId": trip_id}
        )

        trip = result.get("Item")

        if not trip:
            return response(404, {
                "error": "Trip not found"
            })

        # Only owner can edit
        if trip.get("userId") != user_id:
            return response(403, {
                "error": "You can only edit your own posted trip"
            })

        if trip.get("status", "active") != "active":
            return response(409, {
                "error": "Only active trips can be edited"
            })

        # Do not edit a trip already associated with a room
        if trip.get("roomId"):
            return response(409, {
                "error": "Trip cannot be edited after joining a room"
            })

        # Convert numeric fare
        if "totalFare" in updates:
            updates["totalFare"] = Decimal(
                str(updates["totalFare"])
            )

        # Optional emergency email:
        # Empty or null means remove the attribute
        remove_emergency_email = False

        if "emergencyEmail" in updates:
            email = updates["emergencyEmail"]

            if email is None or str(email).strip() == "":
                remove_emergency_email = True
                del updates["emergencyEmail"]

        now = datetime.now(timezone.utc).isoformat()

        updates["updatedAt"] = now

        expression_names = {}
        expression_values = {}
        set_parts = []

        for index, (key, value) in enumerate(updates.items()):
            name_key = f"#field{index}"
            value_key = f":value{index}"

            expression_names[name_key] = key
            expression_values[value_key] = value

            set_parts.append(
                f"{name_key} = {value_key}"
            )

        update_expression = "SET " + ", ".join(set_parts)

        if remove_emergency_email:
            update_expression += " REMOVE #emergencyEmail"
            expression_names["#emergencyEmail"] = "emergencyEmail"

        updated = trips_table.update_item(
            Key={"tripId": trip_id},
            UpdateExpression=update_expression,
            ConditionExpression=(
                "userId = :owner AND "
                "(attribute_not_exists(roomId) OR roomId = :empty)"
            ),
            ExpressionAttributeNames=expression_names,
            ExpressionAttributeValues={
                **expression_values,
                ":owner": user_id,
                ":empty": ""
            },
            ReturnValues="ALL_NEW"
        )

        return response(200, {
            "message": "Trip updated successfully",
            "trip": updated.get("Attributes", {})
        })

    except ClientError as e:
        print("DynamoDB error:", str(e))

        if e.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
            return response(409, {
                "error": "Trip ownership or room condition failed"
            })

        return response(500, {
            "error": "Database operation failed"
        })

    except Exception as e:
        print("UpdateTrip error:", str(e))
        return response(500, {
            "error": "Unable to update trip",
            "details": str(e)
        })