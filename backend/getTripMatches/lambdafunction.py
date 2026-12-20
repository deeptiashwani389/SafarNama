
import json
import boto3
from decimal import Decimal
from boto3.dynamodb.conditions import Attr


# -----------------------------------
# AWS CONNECTION
# -----------------------------------

REGION = "ap-southeast-2"

dynamodb = boto3.resource(
    "dynamodb",
    region_name=REGION
)

trips_table = dynamodb.Table("Trips")


# -----------------------------------
# RESPONSE HELPERS
# -----------------------------------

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
            "Access-Control-Allow-Methods": "OPTIONS,GET"
        },
        "body": json.dumps(
            body,
            default=json_default
        )
    }


# -----------------------------------
# ROUTE HELPERS
# -----------------------------------

def normalize(value):
    if not isinstance(value, str):
        return ""

    return value.strip().lower()


def get_route(trip):

    stops = trip.get("stops", [])

    if not isinstance(stops, list):
        stops = []

    route = [normalize(trip.get("from", ""))]

    for stop in stops:
        normalized_stop = normalize(stop)

        if normalized_stop:
            route.append(normalized_stop)

    destination = normalize(trip.get("to", ""))

    if destination:
        route.append(destination)

    # Remove consecutive duplicate locations
    clean_route = []

    for location in route:
        if location and (
            not clean_route or
            clean_route[-1] != location
        ):
            clean_route.append(location)

    return clean_route


# -----------------------------------
# LONGEST COMMON CONTIGUOUS ROUTE
# -----------------------------------

def get_common_route(route1, route2):

    best_length = 0
    best_locations = []

    for i in range(len(route1)):

        for j in range(len(route2)):

            current = []
            x = i
            y = j

            while (
                x < len(route1)
                and y < len(route2)
                and route1[x] == route2[y]
            ):
                current.append(route1[x])

                x += 1
                y += 1

            if len(current) > best_length:
                best_length = len(current)
                best_locations = current

    return best_locations


# -----------------------------------
# PAGINATED TRIP SCAN
# -----------------------------------

def get_active_trips(date):

    trips = []

    filter_expression = (
        Attr("date").eq(date) &
        Attr("status").eq("active") &
        (
            Attr("reached").not_exists() |
            Attr("reached").eq(False)
        )
    )

    scan_response = trips_table.scan(
        FilterExpression=filter_expression
    )

    trips.extend(scan_response.get("Items", []))

    while "LastEvaluatedKey" in scan_response:

        scan_response = trips_table.scan(
            FilterExpression=filter_expression,
            ExclusiveStartKey=scan_response["LastEvaluatedKey"]
        )

        trips.extend(scan_response.get("Items", []))

    return trips


# -----------------------------------
# SAFE PUBLIC TRIP DATA
# -----------------------------------

def public_trip_data(trip):

    allowed_fields = [
        "tripId",
        "userId",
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
        "roomId",
        "status",
        "reached",
        "createdAt"
    ]

    return {
        key: trip[key]
        for key in allowed_fields
        if key in trip
    }


# -----------------------------------
# MAIN LAMBDA
# -----------------------------------

def lambda_handler(event, context):

    try:

        # 1. Get trip ID from URL

        path_params = event.get("pathParameters") or {}

        trip_id = (
            path_params.get("id")
            or path_params.get("tripId")
        )

        if not trip_id:
            return response(400, {
                "message": "Trip ID is required"
            })

        # 2. Fetch user's selected trip

        trip_response = trips_table.get_item(
            Key={
                "tripId": trip_id
            }
        )

        my_trip = trip_response.get("Item")

        if not my_trip:
            return response(404, {
                "message": "Trip not found"
            })

        if my_trip.get("status", "active") != "active":
            return response(400, {
                "message": "Cannot find matches for an inactive trip"
            })

        if my_trip.get("reached", False) is True:
            return response(400, {
                "message": "Trip has already been reached"
            })

        # 3. Get selected trip details

        my_user_id = my_trip.get("userId")
        my_date = my_trip.get("date")
        my_mode = normalize(my_trip.get("mode"))

        my_route = get_route(my_trip)

        if len(my_route) < 2:
            return response(400, {
                "message": "Invalid trip route"
            })

        # 4. Fetch active trips on same date

        all_trips = get_active_trips(my_date)

        matches = []

        # 5. Compare every candidate trip

        for candidate in all_trips:

            candidate_id = candidate.get("tripId")

            # Exclude selected trip
            if candidate_id == trip_id:
                continue

            # Exclude trips belonging to same user
            if candidate.get("userId") == my_user_id:
                continue

            # Same travel mode required
            if normalize(candidate.get("mode")) != my_mode:
                continue

            candidate_route = get_route(candidate)

            if len(candidate_route) < 2:
                continue

            # Find common continuous route
            common_locations = get_common_route(
                my_route,
                candidate_route
            )

            common_count = len(common_locations)

            # At least two common locations are required
            if common_count < 2:
                continue

            # Match percentage
            denominator = min(
                len(my_route),
                len(candidate_route)
            )

            percentage = round(
                (common_count / denominator) * 100,
                2
            )

            # Strictly greater than 50%
            if percentage <= 50:
                continue

            match_data = public_trip_data(candidate)

            match_data["matchingPercentage"] = percentage
            match_data["commonLocations"] = common_locations

            matches.append(match_data)

        # 6. Sort highest matching percentage first

        matches.sort(
            key=lambda item: (
                item["matchingPercentage"],
                item.get("createdAt", "")
            ),
            reverse=True
        )

        # 7. Success response

        return response(200, {
            "message": "Trip matches fetched successfully",
            "searchTripId": trip_id,
            "totalMatches": len(matches),
            "matches": matches
        })

    except Exception as e:

        print("GET TRIP MATCHES ERROR:", repr(e))

        return response(500, {
            "message": "Internal Server Error",
            "details": str(e)
        })
