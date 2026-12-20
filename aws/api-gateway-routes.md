# SafarNama API Gateway Routes

## AWS Configuration

- Region: ap-southeast-2
- API Type: HTTP API

## User Routes

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /users | SaveUser |

## Trip Routes

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /trips | CreateTrip |
| GET | /trips | listTrips |
| GET | /trips/{id} | GetTrip |
| GET | /search-trips | SearchTrips |
| GET | /trips/{id}/matches | getTripmatches |
| GET | /my_trips | GetMyTrips |
| PATCH | /trips/{id} | EditTrip |
| PUT | /trips/{id} | UpdateTrip |
| DELETE | /trips/{id} | DeleteTrip |

## Room Routes

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /rooms | CreateRoom |
| GET | /rooms/{roomId} | getRoom |
| POST | /rooms/{roomId}/join | joinRoom |
| POST | /rooms/{roomId}/leave | leaveRoom |
| POST | /rooms/{roomId}/reached | reached |

## Trip Reached Routes

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /trips/{id}/reached | reached |

## Chat Routes

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /rooms/{roomId}/messages | GetRoomMessages |
| POST | /rooms/{roomId}/messages | SendRoomMessage |