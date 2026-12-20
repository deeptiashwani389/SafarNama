# SafarSync DynamoDB Schema

AWS Region: ap-southeast-2

## Tables

### 1. Users
- Partition Key: userId (String)
- Stores user information.

### 2. Trips
- Partition Key: tripId (String)
- Stores posted trip details.

### 3. Rooms
- Partition Key: roomId (String)
- Stores room information and members.

### 4. UserTrips
- Partition Key: userId (String)
- Sort Key: tripId (String)
- Maps users to their trips.

### 5. RoomMessages
- Partition Key: roomId (String)
- Sort Key: messageId (String)
- Stores room chat messages.