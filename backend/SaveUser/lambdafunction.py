
import json
import boto3
import os
from datetime import datetime, timezone

dynamodb = boto3.resource("dynamodb")
users_table = dynamodb.Table(os.environ.get("USERS_TABLE", "Users"))


def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type",
            "Access-Control-Allow-Methods": "OPTIONS,POST"
        },
        "body": json.dumps(body)
    }


def lambda_handler(event, context):
    try:
        if event.get("httpMethod") == "OPTIONS":
            return response(200, {"message": "OK"})

        body = event.get("body") or {}
        if isinstance(body, str):
            body = json.loads(body)

        user_id = str(body.get("userId", "")).strip().lower()
        name = str(body.get("name", "")).strip()
        email = str(body.get("email", "")).strip().lower()
        gender = str(body.get("gender", "")).strip().lower()

        if not user_id or not name or not email or not gender:
            return response(400, {
                "message": "userId, name, email and gender are required"
            })

        if gender not in ["male", "female", "undisclosed"]:
            return response(400, {
                "message": "Invalid gender value"
            })

        if user_id != email:
            return response(400, {
                "message": "userId must match the normalized email"
            })

        now = datetime.now(timezone.utc).isoformat()

        users_table.update_item(
            Key={"userId": user_id},
            UpdateExpression=(
                "SET #n = :name, email = :email, "
                "gender = :gender, updatedAt = :updatedAt, "
                "createdAt = if_not_exists(createdAt, :createdAt)"
            ),
            ExpressionAttributeNames={
                "#n": "name"
            },
            ExpressionAttributeValues={
                ":name": name,
                ":email": email,
                ":gender": gender,
                ":updatedAt": now,
                ":createdAt": now
            }
        )

        return response(200, {
            "message": "User saved successfully",
            "user": {
                "userId": user_id,
                "name": name,
                "email": email,
                "gender": gender
            }
        })

    except Exception as e:
        print("SaveUser error:", str(e))
        return response(500, {
            "message": "Unable to save user",
            "details": str(e)
        })
