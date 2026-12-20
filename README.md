<div align="center">

# SafarNama

**Your journey, made better.**
A serverless ride-sharing and travel-companion web app for matching routes, sharing cab rooms, and coordinating trips together.

🌐 **Live Demo:** [SafarNama – Open Application](https://final-i0q9ao.amplify.app/)

<p>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-f59e0b?style=flat-square" alt="MIT License" /></a>
  <img src="https://img.shields.io/badge/Frontend-HTML%20%7C%20CSS%20%7C%20JS-10263f?style=flat-square" alt="Frontend: HTML, CSS, JavaScript" />
  <img src="https://img.shields.io/badge/Backend-Python%20AWS%20Lambda-3776ab?style=flat-square&logo=awslambda&logoColor=white" alt="Backend: Python AWS Lambda" />
  <img src="https://img.shields.io/badge/API-Amazon%20API%20Gateway-ff4f8b?style=flat-square&logo=amazonapigateway&logoColor=white" alt="Amazon API Gateway" />
  <img src="https://img.shields.io/badge/Database-Amazon%20DynamoDB-4053d6?style=flat-square&logo=amazondynamodb&logoColor=white" alt="Amazon DynamoDB" />
</p>

<p>
  <a href="#features">Features</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#getting-started">Getting Started</a> ·
  <a href="#api-reference">API Reference</a> ·
  <a href="#demo-video">Demo</a> ·
  <a href="#contributors">Contributors</a>
</p>

</div>

---

**SafarNama** helps travelers find compatible companions heading the same way. Publish a journey with intermediate stops, search along route segments, discover matching trips, join shared cab rooms with live seat tracking, chat with fellow travelers, and mark yourself as reached on arrival — all built on a lightweight static frontend powered by a serverless **AWS Lambda**, **API Gateway**, and **DynamoDB** backend.

## Contents

- [Features](#features)
- [Architecture](#architecture)
- [Project structure](#project-structure)
- [Getting started](#getting-started)
- [AWS deployment](#aws-deployment)
- [Configuration](#configuration)
- [Using the application](#using-the-application)
- [API reference](#api-reference)
- [Data model](#data-model)
- [Matching and search rules](#matching-and-search-rules)
- [Room lifecycle](#room-lifecycle)
- [Testing](#testing)
- [Implementation notes and limitations](#implementation-notes-and-limitations)
- [Development guide](#development-guide)
- [Project screenshots](#project-screenshots)
- [Demo video](#demo-video)
- [Future enhancements](#future-enhancements)
- [Contributors](#contributors)
- [License](#license)

## Features

- **Profile entry** — Enter a name, email and self-declared gender. The frontend saves the profile through the API and remembers the entered profile in browser storage.
- **Trip publishing** — Enter an origin, destination, optional intermediate stops, date, departure time, travel mode, pickup and drop points, luggage level, optional fare and emergency email. A trip can be marked Women Only.
- **Trip search** — Search by origin, destination and date. A search can use intermediate stops if they appear in the correct order on a trip.
- **Trip matching** — Find other active trips on the same date and with the same travel mode. The matching handler scores the longest shared contiguous sequence of route locations.
- **Trip management** — View posted and joined trips, edit a posted trip, or cancel it. Cancellation changes stored status and can also cancel a linked room.
- **Cab rooms** — A cab trip can have a room with two to four total seats. The frontend requests a four-seat room after posting a cab trip.
- **Room participation** — Join an open room, see members and available seats, leave a joined room, or mark yourself as reached.
- **Room chat** — Read recent messages, send a message of up to 1,000 characters, and refresh the message list manually.

## Architecture

### 1. System overview

The browser communicates with the application through the API. API Gateway invokes the Lambda handler for each route, and the handlers read or write DynamoDB records. The email test function is separate from the frontend workflow.

```mermaid
flowchart LR
    U[Traveler] --> B[Web browser]
    B -->|HTTPS and JSON| A[Amazon API Gateway]
    A --> L[Python AWS Lambda functions]
    L --> D[(Amazon DynamoDB)]
    E[Standalone email test Lambda] --> S[Amazon SES]
```

### 2. Application components

The frontend contains the screens and API client. The backend is organized into individual handlers for profiles, trips, rooms and messages. The handlers share the DynamoDB tables shown below.

```mermaid
flowchart TB
    subgraph Frontend
        UI[HTML and CSS screens]
        JS[JavaScript state and event handlers]
        API[JavaScript API client]
        UI <--> JS
        JS <--> API
    end
    API <-->|JSON requests and responses| GW[API Gateway HTTP API]
    subgraph Backend
        P[Profile handler]
        T[Trip and matching handlers]
        R[Room and arrival handlers]
        M[Message handlers]
    end
    GW --> P
    GW --> T
    GW --> R
    GW --> M
    subgraph Storage
        USERS[(Users)]
        TRIPS[(Trips)]
        UT[(UserTrips)]
        ROOMS[(Rooms)]
        MSG[(RoomMessages)]
    end
    P --> USERS
    T --> TRIPS
    T --> UT
    T --> ROOMS
    R --> ROOMS
    R --> TRIPS
    R --> UT
    R --> USERS
    M --> MSG
    M --> ROOMS
    M --> TRIPS
    M --> USERS
```

### 3. Cab posting and joining

This sequence shows the main requests when one traveler posts a cab trip and another joins its room. Room creation is a separate request after the trip is saved.

```mermaid
sequenceDiagram
    actor A as Trip creator
    actor B as Joining traveler
    participant UI as Browser UI
    participant API as API Gateway
    participant L as Lambda handlers
    participant DB as DynamoDB
    A->>UI: Post cab trip
    UI->>API: POST /trips
    API->>L: Create trip
    L->>DB: Save trip and posted membership
    DB-->>L: Saved
    L-->>API: Trip ID
    API-->>UI: Trip created
    UI->>API: POST /rooms
    API->>L: Create room
    L->>DB: Save room and link trip
    L-->>API: Room ID
    API-->>UI: Room created
    B->>UI: Search and choose trip
    UI->>API: POST /rooms/{roomId}/join
    API->>L: Join room
    L->>DB: Update seats and membership
    L-->>API: Join result
    API-->>UI: Room details available
```

### 4. Data relationships

These are logical relationships between records. DynamoDB stores each table separately and the application uses IDs to connect them.

```mermaid
flowchart LR
    U[(Users)] -->|userId| UT[(UserTrips)]
    UT -->|tripId| T[(Trips)]
    U -->|creator userId| T
    T -->|roomId| R[(Rooms)]
    R -->|creatorTripId| T
    R -->|roomId| M[(RoomMessages)]
    U -->|senderId| M
```

The diagrams use Mermaid syntax. View them in a Markdown renderer with Mermaid support to see the visual diagrams. The labels and connections remain readable as source in other editors.


## Project structure

~~~text
SafarNama/
  aws/
    api-gateway-routes.md
    deployment-guide.md
    dynamodb-schema.md
  backend/
    createRoom/lambdafunction.py
    createTrip/lambdafunction.py
    DeleteTrip/lambdafunction.py
    EditTrip/lambdafundtion.py
    GetMyTrips/lambdafunction.py
    getRoom/lambdafunction.py
    GetRoomMessages/lambdafunction.py
    GetTrip/lambdafunction.py
    getTripMatches/lambdafunction.py
    joinRoom/lambdafunction.py
    leaveRoom/lambdafunction.py
    listTrips/lambdafunction.py
    reached/lambdafunction.py
    SaveUser/lambdafunction.py
    SearchTrips/lambdafunction.py
    sendemail/lambdafunction.py
    SendRoomMessage/lambdafunction.py
    UpdateTrip/lambdafunction.py
  frontend/
    index.html
    style.css
    js/
      api.js
      script.js
~~~

| File or directory | Purpose |
| --- | --- |
| `frontend/index.html` | Page structure, forms, navigation and screen containers. |
| `frontend/style.css` | Visual styling, layout, buttons, cards and responsive presentation. |
| `frontend/js/api.js` | API base URL, JSON request helper and endpoint methods. |
| `frontend/js/script.js` | Screen state, event handling, rendering and user workflows. |
| `backend/` | Separate Python handler directories for individual Lambda functions. |
| `aws/` | Existing route, deployment and table notes. |

The archive uses mixed capitalization in directory names. The edit file is named `lambdafundtion.py` as supplied. Keep that spelling in mind when choosing a Lambda handler entry point.

## Getting started

### Prerequisites

- A modern browser with JavaScript and browser storage enabled.
- A local static web server. Python 3 can serve the frontend using its built-in HTTP server.
- An AWS environment with API Gateway, Lambda and DynamoDB for end-to-end use.
- Python and the AWS SDK for Python, `boto3`, for running or packaging the Lambda code outside the managed Lambda runtime.

The supplied project does not include a package manifest, infrastructure template or local database emulator configuration. The frontend has no build step in the supplied files.

### Run in Visual Studio Code

1. Extract `SafarNama1.zip` using **Extract All** in File Explorer.
2. Open VS Code and select **File → Open Folder**. Choose the extracted `SafarNama` folder containing `frontend`, `backend` and `aws`.
3. Select **Terminal → New Terminal**. The terminal should open in the project folder. Run `dir` to confirm that the three folders are visible.
4. Make sure Python 3 is installed. On Windows, check it with

~~~powershell
py --version
~~~

5. Start the frontend server

~~~powershell
py -m http.server 8000 --directory frontend
~~~

If `py` is unavailable but `python` works, use

~~~powershell
python -m http.server 8000 --directory frontend
~~~

6. Open [http://localhost:8000](http://localhost:8000) in your browser. Keep the terminal running while using the site.
7. To stop the server, focus the terminal and press **Ctrl+C**.

The frontend uses the API URL in `frontend/js/api.js`. Profile saving, trips and rooms require a working deployed backend. See [AWS deployment](#aws-deployment) for the backend setup. If port 8000 is already in use, substitute another port such as 8001 in the command and browser address.


### Run the frontend locally

1. Extract the archive and open a terminal in the `SafarNama` directory.
2. Set `API_BASE_URL` in `frontend/js/api.js` to the base URL of your deployed API. The included value points to an existing API in `ap-southeast-2`. Use an endpoint you have permission to use.
3. Start a static server from the project directory.

~~~sh
python -m http.server 8000 --directory frontend
~~~

4. Open [http://localhost:8000](http://localhost:8000).
5. Enter a profile and continue. The initial profile submission requires a functioning `POST /users` route.

The server command serves only the frontend. The Python files under `backend/` are Lambda handlers and do not start a local API by themselves. Stop the server with Ctrl+C.

### Frontend configuration

The API wrapper expects a base URL without a trailing slash because each method supplies a path beginning with `/`.

~~~js
const API_BASE_URL = "https://YOUR_API_BASE_URL";
~~~

Replace the example with the actual base URL, including a stage path if the deployed API requires one. The browser must be able to reach the API and receive responses for the frontend origin.

## AWS deployment

The included notes identify `ap-southeast-2` as the intended region and an HTTP API as the API type. Some handlers explicitly set this region and others use the AWS runtime's default region. Deploying in a different region requires updating the relevant application configuration and ensuring the tables are available there.

### 1. Create the tables

Create the five DynamoDB tables described in [Data model](#data-model), using the exact key names and string key types. The handlers use additional attributes that do not need to be declared as table keys.

### 2. Prepare the Lambda functions

Create one Lambda function per handler directory used by your routes. Package each handler as its own Python module. For the files named `lambdafunction.py`, the entry point is `lambdafunction.lambda_handler`. For `EditTrip/lambdafundtion.py`, use `lambdafundtion.lambda_handler` or rename the file and update the entry point accordingly.

Each function needs access to the DynamoDB tables and operations it uses. The separate email example also needs SES access and a sender configured for your SES environment. Set the runtime region and table names consistently with the code.

### 3. Connect API Gateway

Create an HTTP API and integrate the routes in [API reference](#api-reference) with their corresponding functions. Use matching path parameter names. The supplied handlers do not all use the same name for a trip identifier, so reconcile the parameter mapping before deploying the routes.

Configure the API's browser cross-origin behavior for the frontend origin and the methods and headers used by the application. Some handlers return cross-origin headers themselves and others omit them. Verify browser requests and preflight behavior against the deployed API.

### 4. Publish and verify

Deploy the API, copy its invoke base URL into `frontend/js/api.js`, and serve the frontend. Check profile saving, trip posting, search, room creation, joining, chat, leaving and reached status using test data. See [Testing](#testing) for a suggested sequence.

## Configuration

| Setting | Location | Behavior |
| --- | --- | --- |
| API base URL | `frontend/js/api.js` | Prefix for all frontend requests. |
| AWS region | Several Python handlers | Many explicitly use `ap-southeast-2`. Others use the runtime default. |
| Table names | Python handlers | Most use `Users`, `Trips`, `UserTrips`, `Rooms` and `RoomMessages` directly. |
| `USERS_TABLE` | SaveUser and joinRoom | Overrides the default Users table in those handlers. |
| `ROOMS_TABLE` | joinRoom | Overrides the default Rooms table for joining. |
| `TRIPS_TABLE` | joinRoom | Overrides the default Trips table for joining. |
| `safarsync_user` | Browser localStorage | Stores the entered user profile for restoring the UI on reload. |

Table overrides are only effective in handlers that read the corresponding environment variable. If table names change, update all functions that use them.

## Using the application

### Enter a profile

On the welcome screen, enter a full name and email, select Female, Male or Prefer not to say, and select Continue. The frontend trims and lowercases the email and uses it as the user ID. SaveUser stores the profile and updates an existing record for the same ID. The browser restores the profile on reload. Logout clears the stored browser profile and returns to the welcome screen.

### Post a trip

1. Open Dashboard and fill in the origin and destination.
2. Add intermediate stops in travel order, separated by commas, if applicable.
3. Select a date, departure time and travel mode. The available choices are cab, bus, train and other.
4. Enter pickup and drop points and select a luggage level.
5. Optionally enter a total fare and emergency email. The interface displays fares with the ₹ symbol.
6. Select Women Only if applicable, then select Post Trip.

A success screen appears after the trip is created. For cab trips the frontend also requests a room with four seats. If room creation fails, the trip can still be saved. Check My Trips before trying to post it again.

### Search and join

1. Open Search Trips.
2. Enter the starting location, destination and travel date.
3. Select Search Trips to display matching route segments.
4. Select Join Room on a result with a room ID. A successful join opens the room details.

Only cab trips can have rooms created by the included createRoom handler. A search result without a room ID cannot be joined through the current interface.

### Find compatible trips

Use Find Matches after posting a trip or from its card in My Trips. The match endpoint compares the selected trip with other active trips. The results are ordered by match percentage and then creation time. The frontend renders matches as trip cards with a join action.

The Dashboard shortcut uses the current trip ID held in browser memory. After a page reload, use the trip card in My Trips to select a trip again.

### Manage trips

My Trips separates posted and joined journeys. Posted trip cards offer Edit, Cancel Trip and Find Matches, and show Open Room when a room ID is available. Editing loads the trip into the dashboard form. Cancel Trip asks for confirmation and calls the cancellation endpoint. Joined cards offer Open Room and Leave Room when the room ID is present.

### Use a room

Open a room to see its ID, status, seats left and members. The room screen displays recent messages and provides a message input, Send and Refresh Messages. Pressing Enter in the input also sends a message. Use I Reached to record arrival. A joined member can leave the room after confirming the action. The creator should cancel the posted trip to end the room.

## API reference

All paths below are relative to the API base URL. The route notes use `{id}` for trip paths. Individual handlers may expect a different path parameter name, as noted below.

| Method | Path | Handler | Purpose |
| --- | --- | --- | --- |
| POST | `/users` | SaveUser | Create or update a profile. |
| POST | `/trips` | createTrip | Publish a trip and its posted membership. |
| GET | `/trips` | listTrips | List active trips. |
| GET | `/trips/{id}` | GetTrip in route notes | Intended trip detail route. The included file contains update logic. |
| GET | `/search-trips` | SearchTrips | Search by route and optional date. |
| GET | `/trips/{id}/matches` | getTripMatches | Find compatible trips. |
| GET | `/my_trips` | GetMyTrips | Return posted and joined memberships with trip details. |
| PATCH | `/trips/{id}` | EditTrip | Edit an active posted trip. |
| PUT | `/trips/{id}` | UpdateTrip | Update allowed fields on an active trip without a linked room. |
| DELETE | `/trips/{id}` | DeleteTrip | Cancel a posted trip. |
| POST | `/trips/{id}/reached` | reached | Mark the trip creator as reached. |
| POST | `/rooms` | createRoom | Create or return the linked cab room. |
| GET | `/rooms/{roomId}` | getRoom | Retrieve room information and member details. |
| POST | `/rooms/{roomId}/join` | joinRoom | Join an open room. |
| POST | `/rooms/{roomId}/leave` | leaveRoom | Leave a joined room. |
| POST | `/rooms/{roomId}/reached` | reached | Mark the current room participant as reached. |
| GET | `/rooms/{roomId}/messages` | GetRoomMessages | Read the latest room messages. |
| POST | `/rooms/{roomId}/messages` | SendRoomMessage | Send a room message. |

The frontend uses PATCH for editing. The PUT handler is a separate implementation with different room restrictions. For DELETE, the frontend passes `userId` in the query string. The route notes do not include a route for the standalone SES test handler.

### Profile example

~~~json
{
  "userId": "alex@example.com",
  "name": "Alex",
  "email": "alex@example.com",
  "gender": "undisclosed"
}
~~~

POST to `/users`. The accepted gender values are `male`, `female` and `undisclosed`. SaveUser requires the normalized user ID to match the normalized email. A successful response contains a `message` and a `user` object.

### Create trip example

~~~json
{
  "userId": "alex@example.com",
  "name": "Alex",
  "from": "Delhi",
  "to": "Jaipur",
  "stops": ["Gurugram", "Neemrana"],
  "date": "2027-01-15",
  "departureTime": "09:30",
  "mode": "cab",
  "pickupPoint": "City centre",
  "dropPoint": "Railway station",
  "luggage": "light",
  "totalFare": 1800,
  "womenOnly": false,
  "emergencyEmail": "contact@example.com"
}
~~~

POST to `/trips`. The handler requires `userId`, `name`, `from`, `to`, `date`, `departureTime` and `mode`. Stops must be a list of nonempty strings. The date uses YYYY-MM-DD. The route cannot repeat a location after trimming and lowercasing. Fare must be finite and nonnegative. The response includes `tripId` and `trip`. A duplicate active route on the same date for the same user can return 409.

### Search and match

~~~text
GET /search-trips?from=Delhi&to=Neemrana&date=2027-01-15&userId=alex%40example.com
GET /trips/{id}/matches
GET /my_trips?userId=alex%40example.com
~~~

Search requires distinct origin and destination values. Date and user ID are optional in the handler, although the frontend supplies both. The search response contains `totalTrips` and `trips`. Matches return `searchTripId`, `totalMatches` and `matches`. My Trips returns a `trips` array whose records include a `role` of `posted` or `joined`.

### Edit and cancel

PATCH `/trips/{id}` with the user ID and fields to change.

~~~json
{
  "userId": "alex@example.com",
  "departureTime": "10:00",
  "totalFare": 1900
}
~~~

EditTrip checks the posted membership and active status. It can synchronize selected route and fare fields to a linked room. Its response includes `roomUpdated` and `sharesRecalculationRequired`. An empty emergency email removes that attribute. The separate PUT handler rejects trips with a linked room.

~~~text
DELETE /trips/{id}?userId=alex%40example.com
~~~

DeleteTrip changes the trip status to `cancelled`. It also attempts to cancel the creator's linked room and associated joined memberships.

### Rooms and messages

Create a room with POST `/rooms`.

~~~json
{
  "tripId": "TRIP_ID",
  "seatsTotal": 4
}
~~~

The total seat count must be an integer from 2 to 4. The creator occupies one seat. An existing linked room may be returned instead of creating another room.

Join, leave and reached operations accept a body containing the user ID.

~~~json
{
  "userId": "alex@example.com"
}
~~~

Send a message with POST `/rooms/{roomId}/messages`.

~~~json
{
  "userId": "alex@example.com",
  "message": "I will be at the pickup point at 9:15."
}
~~~

Read messages with `GET /rooms/{roomId}/messages?userId=alex%40example.com`. The handler returns up to the latest 50 messages in chronological order. The frontend supports manual refresh.

### Response conventions

Handlers return API Gateway-style objects with `statusCode`, `headers` and a JSON-encoded `body`. The HTTP client receives the decoded JSON payload. Common outcomes include 200 for a successful read or update, 201 for creation, 400 for invalid input or state, 403 for a disallowed operation, 404 for a missing record, 409 for a conflict, and 500 for an internal failure. Error text may be in `message`, `error` or `details`.

## Data model

| Table | Partition key | Sort key | Main use |
| --- | --- | --- | --- |
| Users | `userId` (String) | None | Profile name, email, gender and timestamps. |
| Trips | `tripId` (String) | None | Route, schedule, mode, fare, room link and trip state. |
| UserTrips | `userId` (String) | `tripId` (String) | Posted and joined membership records. |
| Rooms | `roomId` (String) | None | Creator trip, seats, member lists, status and fare shares. |
| RoomMessages | `roomId` (String) | `messageId` (String) | Sender, message text and timestamp. |

### Users

SaveUser writes `name`, `email`, `gender`, `createdAt` and `updatedAt`. The original creation timestamp is preserved on subsequent saves.

### Trips

A new trip receives a UUID `tripId`. Its attributes include `userId`, `name`, `from`, `to`, `stops`, `date`, `departureTime`, `pickupPoint`, `dropPoint`, `luggage`, `mode`, `totalFare`, `womenOnly`, `roomId`, `status` and `reached`. The optional `emergencyEmail` is stored when provided. New trips start with `status = active` and `reached = false`.

### UserTrips

A posted record links the creator to a trip with `role = posted`. A joined record links a participant to the creator's trip with `role = joined` and a room ID. Membership status is used to exclude cancelled memberships from My Trips. Reached status is also tracked per membership.

### Rooms

A room records `creatorTripId`, `members`, `memberNames`, `seatsTotal`, `seatsLeft`, `totalFare`, `shares`, `splitMode`, route information and `status`. The creator starts in the room's member list. Joining adds the participant to `joinedUserIds` and `joinedMembers` and decreases available seats. The initial room has `splitMode = distance` and assigns the initial fare share to the creator.

### RoomMessages

Messages contain `roomId`, `messageId`, `senderId`, `senderName`, `message` and `createdAt`. The message ID combines a millisecond timestamp and UUID, allowing a descending key query for recent messages.

## Matching and search rules

### Route search

Search normalizes location strings by trimming whitespace and converting to lowercase. It builds an ordered route from the origin, stops and destination. A result is included when both requested locations occur and the destination comes after the origin. For example, a route Delhi → Gurugram → Neemrana → Jaipur can satisfy a Gurugram → Jaipur search.

The handler scans active trips that have not been reached, filters by date when supplied, excludes the requesting user's own trips when a user ID is supplied, and sorts results by creation time, newest first.

### Compatibility matching

The match handler requires a selected trip that exists, is active and has not been reached. Candidate trips must be on the same date, active, not reached, owned by another user and use the same normalized travel mode.

The handler builds normalized routes and removes consecutive duplicate locations. It finds the longest common contiguous sequence, requires at least two shared locations, and calculates the score as follows.

~~~text
percentage = shared contiguous locations / shorter route length * 100
~~~

The percentage is rounded to two decimal places and must be strictly greater than 50. Results include `matchingPercentage` and `commonLocations` and are sorted by score, then creation time. The calculation uses location names and their order. It does not calculate geographic distance or compare departure times.

## Room lifecycle

1. **Create** — createRoom checks that the trip exists and is a cab trip. It returns an existing room when linked or found, or creates an open room and links it to the trip.
2. **Join** — joinRoom checks the profile, room and creator trip, verifies eligibility for Women Only trips, prevents duplicate joining and checks seat availability. A transaction updates the room and writes a joined membership.
3. **Chat** — the message handler checks the room and participant, then stores the message. Messages are limited to 1,000 characters.
4. **Leave** — leaveRoom removes the joined participant from room lists, increases seats left and changes the membership status to cancelled. The creator cannot leave through this operation.
5. **Reach** — reached records arrival in the user's membership and room. For the creator it also updates the trip's reached flag. Repeat updates can return a conflict.
6. **Cancel** — DeleteTrip marks the trip cancelled and, when it finds the creator's room, marks the room cancelled and sets seats left to zero.

## Testing

Use a test deployment and test profiles for operations that write data. A useful manual acceptance sequence is

1. Enter two different profiles in separate browser sessions.
2. Post a cab trip with a date, route and fare. Verify the success screen and the room in My Trips.
3. Search from the second profile using the same route and date. Also test a route segment using intermediate stops.
4. Post a compatible trip from the second profile and use Find Matches. Check that the selected trip is excluded and the expected shared route appears.
5. Join the first room. Verify that seats left decreases and the joined trip appears under My Trips.
6. Send a message from each participant and refresh messages. Check empty and over-length message handling.
7. Mark a participant as reached. Check the member display and behavior on a repeated attempt.
8. Leave a room as a joined participant and verify the seat count and My Trips listing.
9. Edit an active posted trip and inspect any linked room details. Cancel a test trip and verify the cancelled state.
10. Check Women Only behavior with profiles using the supported gender values, and check a full room and duplicate join attempt.

For handler-level tests, API Gateway events commonly supply `body` as a JSON string, `pathParameters` for IDs and `queryStringParameters` for query values. For example, a search event can contain

~~~json
{
  "queryStringParameters": {
    "from": "Delhi",
    "to": "Jaipur",
    "date": "2027-01-15",
    "userId": "alex@example.com"
  }
}
~~~

A handler invoked against AWS can read or modify the configured tables. Use test tables or mocked DynamoDB responses when running repeatable automated tests. No automated test suite is included in the archive.

## Implementation notes and limitations

- The project is branded SafarNama in the interface. Some AWS notes and the browser storage key use the name SafarSync.
- The supplied `GetTrip/lambdafunction.py` has the same contents as `UpdateTrip/lambdafunction.py`. It does not implement the read-only trip detail behavior described by the GET route. A corresponding GET handler is needed if that route is used.
- The route notes use `{id}` for trip paths. EditTrip reads `id`, while UpdateTrip reads `tripId`. Match the configured path parameter to the handler. Other handlers should be checked against their own event field names.
- The frontend's Dashboard Find Matches shortcut depends on a trip ID held in memory. My Trips provides a per-trip alternative.
- Rooms are created automatically only for new cab posts in the frontend. A trip can be saved even when the subsequent room request fails.
- The two update handlers have different behavior. EditTrip can update selected linked room fields, while UpdateTrip rejects a linked room. If a fare changes after other members join, EditTrip can signal that shares need recalculation.
- The room stores a distance split mode, but the included code does not provide a complete geographic fare calculation workflow.
- The frontend uses self-declared profile information and a browser-stored user ID. The supplied files do not include a separate sign-in provider or identity verification flow.
- The chat interface uses request-based refresh. No live message subscription is included.
- Several trip operations scan the Trips table. Scan work can grow with the amount of stored data.
- The standalone sendemail handler is an SES test function. No frontend integration or API route for it is provided.
- The archive contains source files and notes. It does not establish the current state or availability of the referenced AWS deployment.

## Development guide

### Change the interface

Edit `frontend/index.html` for screen markup and form fields. Add or adjust styles in `frontend/style.css`. Update event handlers, rendering and state in `frontend/js/script.js`. Keep element IDs consistent with the JavaScript lookups.

### Change an API operation

1. Locate the relevant method in `frontend/js/api.js` and the corresponding handler under `backend/`.
2. Update the request and response fields together with the UI that consumes them.
3. Check the API Gateway route and path parameter names.
4. Check the DynamoDB keys and attributes used by the handler.
5. Exercise success, missing-input, missing-record and conflict cases in a test environment.

### Add a handler

Place the Python module in its own backend directory, expose a `lambda_handler(event, context)` entry point, and return an API Gateway-compatible response. Add the corresponding route and update the route notes. If the frontend needs the operation, add a method to the API wrapper and connect it to the relevant screen.

### Debug common problems

| Symptom | What to check |
| --- | --- |
| Profile submission fails | API base URL, POST /users integration, required profile fields and Users table availability. |
| Browser cannot load data | API reachability, browser cross-origin response behavior and the HTTP response in browser developer tools. |
| Trip posts but no room appears | Confirm the mode is cab and check the separate createRoom response. |
| Search returns no trips | Check date, spelling and location order, active status, reached state and whether the result belongs to the current user. |
| Matches are empty | Check same-date and same-mode candidates, distinct owners and the contiguous route threshold. |
| Join fails | Check room status, seats left, existing membership, profile and Women Only eligibility. |
| Messages do not appear | Check the room ID, user membership, message length and the refresh response. |
| My Trips is empty | Check the user ID and active UserTrips records, then verify the associated Trips records exist. |
| Edit fails | Check the selected update route, path parameter name, active status and linked room behavior. |

For Lambda failures, inspect the function's logs and the returned status and message. Confirm that the deployed handler name matches the module filename and that the expected tables exist in the configured region.

## Project screenshots

Add your screenshots to a folder such as `docs/screenshots/` in the project root, then replace the image paths below with your filenames. The paths are relative to this README. If you keep the README outside the project root, adjust the paths accordingly.

### Welcome screen

![SafarNama welcome screen](docs/screenshots/welcome.png)

### Dashboard and trip form

![SafarNama dashboard and post trip form](docs/screenshots/dashboard.png)

### Search results

![SafarNama trip search results](docs/screenshots/search.png)

### My Trips and matches

![SafarNama My Trips](docs/screenshots/my-trips.png)

![SafarNama trip matches](docs/screenshots/matches.png)

### Room details and chat

![SafarNama room details and chat](docs/screenshots/room-chat.png)

## Demo video

Add a walkthrough video showing the main SafarNama flows (profile entry, posting a cab trip, searching routes, matching, joining a room, chat, and marking arrival).

- **Watch demo:** `[SafarNama Demo Video](https://YOUR_DEMO_VIDEO_LINK)` *(replace with your YouTube, Google Drive, or Loom link)*
- **Local file option:** Place a short MP4 recording at `docs/demo/safarnama-demo.mp4` and link to it here, or upload/drag the MP4 directly into GitHub's README editor to embed an inline video player.

## Future enhancements

The following ideas are possible next steps. They are not implemented in the supplied project.

| Enhancement | Expected benefit |
| --- | --- |
| Map-based route selection | Help travelers choose recognizable pickup points, stops and destinations. |
| Trip reminders | Notify participants about upcoming departures and changes to a joined trip. |
| Live chat updates | Show new room messages automatically without manual refresh. |
| Fare splitting | Calculate and display each participant's share using a defined fare-splitting method. |
| Ratings and feedback | Let participants share feedback after a completed journey. |
| Accessibility improvements | Expand keyboard navigation, screen-reader support and readable interface states. |
| More automated tests | Cover trip creation, matching, room capacity, cancellations and message workflows. |

## Contributors

- **shreyansh94** — [@shreyansh94](https://github.com/shreyansh94)
- **Deepti Ashwani** — [@deeptiashwani389](https://github.com/deeptiashwani389)
- **Lakshita Kaushik** — [@Lakshita-Kaushik](https://github.com/Lakshita-Kaushik)
- **Pallav Sahay** — [@PallavSahay](https://github.com/PallavSahay)

## License

This project is licensed under the [MIT License](LICENSE).


## Project status

This README describes the files in the SafarNama repository. Deployment and live API behavior have not been verified in this document.
