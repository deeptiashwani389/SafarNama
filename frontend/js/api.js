
const API_BASE_URL =
  "https://76s8tjieo1.execute-api.ap-southeast-2.amazonaws.com";

async function request(path, options = {}) {
  const config = {
    method: options.method || "GET",
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {})
    }
  };

  if (options.body !== undefined) {
    config.body = JSON.stringify(options.body);
  }

  const response = await fetch(`${API_BASE_URL}${path}`, config);

  let data = {};

  try {
    data = await response.json();
  } catch {
    data = {};
  }

  if (!response.ok) {
    throw new Error(
      data.message ||
      data.error ||
      data.details ||
      `Request failed (${response.status})`
    );
  }

  return data;
}

const API = {
  // USER
  saveUser(payload) {
    return request("/users", {
      method: "POST",
      body: payload
    });
  },

  // TRIPS
  createTrip(payload) {
    return request("/trips", {
      method: "POST",
      body: payload
    });
  },

  listTrips() {
    return request("/trips");
  },

  searchTrips({ from, to, date, userId }) {
    const params = new URLSearchParams({
      from,
      to,
      date,
      userId
    });

    return request(`/search-trips?${params.toString()}`);
  },

  getMatches(tripId) {
    return request(
      `/trips/${encodeURIComponent(tripId)}/matches`
    );
  },

  getMyTrips(userId) {
    const params = new URLSearchParams({ userId });

    return request(`/my_trips?${params.toString()}`);
  },

  editTrip(tripId, payload) {
    return request(
      `/trips/${encodeURIComponent(tripId)}`,
      {
        method: "PATCH",
        body: payload
      }
    );
  },

  deleteTrip(tripId, userId) {
    const params = new URLSearchParams({ userId });

    return request(
      `/trips/${encodeURIComponent(tripId)}?${params.toString()}`,
      {
        method: "DELETE"
      }
    );
  },

  // ROOMS
  createRoom(tripId, seatsTotal) {
    return request("/rooms", {
      method: "POST",
      body: {
        tripId,
        seatsTotal
      }
    });
  },

  getRoom(roomId) {
    return request(
      `/rooms/${encodeURIComponent(roomId)}`
    );
  },

  joinRoom(roomId, userId) {
    return request(
      `/rooms/${encodeURIComponent(roomId)}/join`,
      {
        method: "POST",
        body: { userId }
      }
    );
  },

  leaveRoom(roomId, userId) {
    return request(
      `/rooms/${encodeURIComponent(roomId)}/leave`,
      {
        method: "POST",
        body: { userId }
      }
    );
  },

  reached(roomId, userId) {
    return request(
      `/rooms/${encodeURIComponent(roomId)}/reached`,
      {
        method: "POST",
        body: { userId }
      }
    );
  },

  // ROOM CHAT
  sendRoomMessage(roomId, userId, message) {
    return request(
      `/rooms/${encodeURIComponent(roomId)}/messages`,
      {
        method: "POST",
        body: {
          userId,
          message
        }
      }
    );
  },

  getRoomMessages(roomId, userId) {
    const params = new URLSearchParams({ userId });

    return request(
      `/rooms/${encodeURIComponent(roomId)}/messages?${params.toString()}`
    );
  }
};
