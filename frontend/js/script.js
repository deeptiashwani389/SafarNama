
const $ = (id) => document.getElementById(id);

const state = {
  user: null,
  currentTripId: null,
  currentRoomId: null,
  currentRoom: null,
  editingTripId: null,
  tripCache: {}
};

const screenIds = {
  login: "loginScreen",
  dashboard: "dashboardScreen",
  search: "searchScreen",
  matches: "matchesScreen",
  myTrips: "myTripsScreen",
  room: "roomScreen",
  success: "successScreen"
};


// -----------------------------
// BASIC HELPERS
// -----------------------------

function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>"']/g, char => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#039;"
  })[char]);
}

function showToast(message) {
  const toast = $("toast");

  if (!toast) {
    console.log(message);
    return;
  }

  toast.textContent = message;
  toast.classList.remove("hidden");

  clearTimeout(showToast.timer);

  showToast.timer = setTimeout(() => {
    toast.classList.add("hidden");
  }, 3500);
}

function showScreen(name) {
  Object.entries(screenIds).forEach(([key, id]) => {
    const element = $(id);

    if (element) {
      element.classList.toggle("hidden", key !== name);
    }
  });

  if ($("mainNav")) {
    $("mainNav").classList.toggle("hidden", name === "login");
  }

  window.scrollTo({ top: 0, behavior: "smooth" });

  if (name === "myTrips") {
    loadMyTrips();
  }
}

function normalizeGender(gender) {
  return String(gender || "").trim().toLowerCase();
}

function isWomenOnly(trip) {
  return trip?.womenOnly === true ||
    trip?.womenOnly === "true";
}

function getArray(result) {
  if (Array.isArray(result)) return result;
  if (Array.isArray(result?.trips)) return result.trips;
  if (Array.isArray(result?.matches)) return result.matches;
  if (Array.isArray(result?.items)) return result.items;
  return [];
}

function getTripObject(item) {
  return item?.trip || item;
}

function getTripId(trip) {
  return (
    trip?.tripId ||
    trip?.id ||
    trip?.creatorTripId ||
    null
  );
}

function addCancelEditButton() {
  if ($("cancelEditBtn")) return;

  const button = document.createElement("button");

  button.type = "button";
  button.id = "cancelEditBtn";
  button.className = "btn btn-secondary full-btn";
  button.textContent = "Cancel Editing";

  button.addEventListener("click", () => {
    state.editingTripId = null;

    $("tripForm").reset();
    $("tripName").value = state.user?.name || "";

    $("postTripBtn").textContent = "Post Trip";

    button.remove();

    showToast("Editing cancelled.");
  });

  $("tripForm").appendChild(button);
}


// -----------------------------
// LOGIN
// -----------------------------

async function handleLogin(event) {
  event.preventDefault();

  const name = $("loginName").value.trim();
  const email = $("loginEmail").value.trim().toLowerCase();
  const gender = $("loginGender").value;

  if (!name || !email || !gender) {
    showToast("Please fill all details.");
    return;
  }

  const user = {
    userId: email,
    name,
    email,
    gender
  };

  const button = $("loginBtn");

  button.disabled = true;
  button.textContent = "Please wait...";

  try {
    await API.saveUser(user);

    state.user = user;

    localStorage.setItem(
      "safarsync_user",
      JSON.stringify(user)
    );

    $("welcomeHeading").textContent =
      `Welcome, ${user.name}!`;

    $("tripName").value = user.name;

    showScreen("dashboard");

    showToast("Welcome to SafarNama!");

  } catch (error) {
    console.error("Login error:", error);
    showToast(error.message || "Unable to save user.");

  } finally {
    button.disabled = false;
    button.textContent = "Continue";
  }
}

function restoreUser() {
  try {
    const savedUser = localStorage.getItem("safarsync_user");

    if (!savedUser) {
      showScreen("login");
      return;
    }

    state.user = JSON.parse(savedUser);

    if (!state.user?.userId) {
      localStorage.removeItem("safarsync_user");
      showScreen("login");
      return;
    }

    $("welcomeHeading").textContent =
      `Welcome, ${state.user.name}!`;

    $("tripName").value = state.user.name;

    showScreen("dashboard");

  } catch (error) {
    console.error("Restore user error:", error);
    showScreen("login");
  }
}

function logout() {
  localStorage.removeItem("safarsync_user");

  state.user = null;
  state.currentTripId = null;
  state.currentRoomId = null;
  state.currentRoom = null;
  state.editingTripId = null;
  state.tripCache = {};

  showScreen("login");

  showToast("Logged out successfully.");
}


// -----------------------------
// TRIP CARD
// -----------------------------

function tripCardHTML(trip, options = {}) {
  const tripId = getTripId(trip);

  const name = trip.name || "Traveler";
  const womenOnly = isWomenOnly(trip);
  const mode = trip.mode || "cab";

  const from = trip.from || "Not specified";
  const to = trip.to || "Not specified";
  const date = trip.date || "Not specified";
  const time = trip.departureTime || "Not specified";

  const pickup = trip.pickupPoint || "Not specified";
  const drop = trip.dropPoint || "Not specified";
  const luggage = trip.luggage || "Not specified";

  const fare = trip.totalFare != null
    ? `₹${escapeHTML(trip.totalFare)}`
    : "Not specified";

  const roomId = trip.roomId || trip.activeRoomId || "";

  let actions = "";

  if (options.type === "posted") {
    actions = `
      <button class="btn btn-secondary edit-trip-btn"
        data-trip-id="${escapeHTML(tripId)}">Edit</button>

      <button class="btn btn-danger cancel-trip-btn"
        data-trip-id="${escapeHTML(tripId)}">Cancel Trip</button>

      <button class="btn btn-secondary find-trip-matches-btn"
        data-trip-id="${escapeHTML(tripId)}">Find Matches</button>
    `;

    if (roomId) {
      actions += `
        <button class="btn btn-primary open-room-btn"
          data-room-id="${escapeHTML(roomId)}">Open Room</button>
      `;
    }
  }

  // Joined trip card: Open Room + Leave Room
  if (options.type === "joined") {
    actions = roomId
      ? `
        <button class="btn btn-primary open-room-btn"
          data-room-id="${escapeHTML(roomId)}">
          Open Room
        </button>

        <button class="btn btn-danger leave-room-btn"
          data-room-id="${escapeHTML(roomId)}">
          Leave Room
        </button>
      `
      : `<p class="muted">No room available.</p>`;
  }

  if (options.type === "search") {
    actions = `
      <button class="btn btn-primary join-room-btn"
        data-room-id="${escapeHTML(roomId)}"
        data-trip-id="${escapeHTML(tripId)}"
        data-women-only="${womenOnly}">Join Room</button>
    `;
  }

  return `
    <div class="panel trip-card">
      <div class="trip-card-heading">
        <h3>${escapeHTML(name)}</h3>
        ${womenOnly ? `<span class="badge">Women Only</span>` : ""}
      </div>

      <div class="trip-route">
        <strong>${escapeHTML(from)}</strong>
        <span>→</span>
        <strong>${escapeHTML(to)}</strong>
      </div>

      <p><strong>Date:</strong> ${escapeHTML(date)}</p>
      <p><strong>Departure:</strong> ${escapeHTML(time)}</p>
      <p><strong>Mode:</strong> ${escapeHTML(mode)}</p>
      <p><strong>Pickup:</strong> ${escapeHTML(pickup)}</p>
      <p><strong>Drop:</strong> ${escapeHTML(drop)}</p>
      <p><strong>Luggage:</strong> ${escapeHTML(luggage)}</p>
      <p><strong>Total Fare:</strong> ${fare}</p>

      <div class="trip-card-actions">
        ${actions}
      </div>
    </div>
  `;
}


// -----------------------------
// POST / UPDATE TRIP
// -----------------------------

async function handlePostTrip(event) {
  event.preventDefault();

  if (!state.user) {
    showToast("Please login first.");
    return;
  }

  const from = $("tripFrom").value.trim();
  const to = $("tripTo").value.trim();
  const date = $("tripDate").value;
  const departureTime = $("tripTime").value;
  const fareValue = $("tripFare").value.trim();

  if (!from || !to || !date || !departureTime) {
    showToast("Please fill all required fields.");
    return;
  }

  if (
    fareValue !== "" &&
    (
      !Number.isFinite(Number(fareValue)) ||
      Number(fareValue) < 0
    )
  ) {
    showToast("Please enter a valid fare.");
    return;
  }

  const payload = {
    userId: state.user.userId,
    name: $("tripName").value.trim() || state.user.name,
    from,
    to,

    stops: $("tripStops").value
      .split(",")
      .map(stop => stop.trim())
      .filter(Boolean),

    date,
    departureTime,
    mode: $("tripMode").value,
    pickupPoint: $("tripPickup").value.trim(),
    dropPoint: $("tripDrop").value.trim(),
    luggage: $("tripLuggage").value,
    womenOnly: $("tripWomenOnly").checked,
    emergencyEmail: $("tripEmergencyEmail").value.trim()
  };

  if (fareValue !== "") {
    payload.totalFare = Number(fareValue);
  }

  const button = $("postTripBtn");
  const isEditing = Boolean(state.editingTripId);

  button.disabled = true;
  button.textContent = isEditing ? "Updating..." : "Posting...";

  try {
    if (isEditing) {
      const tripId = state.editingTripId;

      await API.editTrip(tripId, payload);

      state.editingTripId = null;

      $("tripForm").reset();
      $("tripName").value = state.user.name;

      $("cancelEditBtn")?.remove();

      button.textContent = "Post Trip";

      showToast("Trip updated successfully!");
      showScreen("myTrips");

    } else {
      const result = await API.createTrip(payload);

      const createdTrip = result.trip || result.item || result;
      const tripId = getTripId(createdTrip);

      state.currentTripId = tripId || result.tripId || null;

      if (payload.mode === "cab" && state.currentTripId) {
        try {
          const roomResult = await API.createRoom(
            state.currentTripId,
            4
          );

          const room = roomResult.room || roomResult;
          state.currentRoomId = room.roomId || null;

        } catch (roomError) {
          console.error("Room creation error:", roomError);

          showToast(
            "Trip posted, but room could not be created: " +
            roomError.message
          );
        }
      }

      $("tripForm").reset();
      $("tripName").value = state.user.name;

      showScreen("success");
    }

  } catch (error) {
    console.error("Save trip error:", error);
    showToast(error.message || "Unable to save trip.");

  } finally {
    button.disabled = false;
    button.textContent = state.editingTripId
      ? "Update Trip"
      : "Post Trip";
  }
}


// -----------------------------
// EDIT TRIP
// -----------------------------

function editTrip(tripId) {
  const trip = state.tripCache[tripId];

  if (!trip) {
    showToast("Trip details not found. Refresh My Trips and try again.");
    return;
  }

  if (trip.status && trip.status !== "active") {
    showToast("Only active trips can be edited.");
    return;
  }

  state.editingTripId = tripId;

  $("tripName").value = trip.name || state.user.name;
  $("tripFrom").value = trip.from || "";
  $("tripTo").value = trip.to || "";

  $("tripStops").value = Array.isArray(trip.stops)
    ? trip.stops.join(", ")
    : "";

  $("tripDate").value = trip.date || "";
  $("tripTime").value = trip.departureTime || "";
  $("tripMode").value = trip.mode || "cab";
  $("tripPickup").value = trip.pickupPoint || "";
  $("tripDrop").value = trip.dropPoint || "";
  $("tripLuggage").value = trip.luggage || "";

  $("tripFare").value = trip.totalFare != null
    ? trip.totalFare
    : "";

  $("tripEmergencyEmail").value = trip.emergencyEmail || "";
  $("tripWomenOnly").checked = isWomenOnly(trip);

  $("postTripBtn").textContent = "Update Trip";

  addCancelEditButton();

  showScreen("dashboard");

  $("tripForm").scrollIntoView({
    behavior: "smooth",
    block: "start"
  });

  showToast("Trip details loaded. Make your changes and update.");
}


// -----------------------------
// CANCEL TRIP
// -----------------------------

async function cancelTrip(tripId) {
  if (!tripId || !state.user) {
    showToast("Trip or user information missing.");
    return;
  }

  if (!confirm(
    "Are you sure you want to cancel this trip?\n\nThis action cannot be undone."
  )) return;

  try {
    await API.deleteTrip(tripId, state.user.userId);

    delete state.tripCache[tripId];

    showToast("Trip cancelled successfully!");

    await loadMyTrips();

  } catch (error) {
    console.error("Cancel trip error:", error);
    showToast(error.message || "Unable to cancel trip.");
  }
}


// -----------------------------
// SEARCH TRIPS
// -----------------------------

async function handleSearch(event) {
  event.preventDefault();

  const from = $("searchFrom").value.trim();
  const to = $("searchTo").value.trim();
  const date = $("searchDate").value;

  if (!from || !to || !date) {
    showToast("Enter starting point, destination and date.");
    return;
  }

  const button = $("searchBtn");

  button.disabled = true;
  button.textContent = "Searching...";

  $("searchResults").innerHTML =
    `<p class="muted">Searching trips...</p>`;

  try {
    const result = await API.searchTrips({
      from,
      to,
      date,
      userId: state.user.userId
    });

    const trips = getArray(result);

    $("searchCount").textContent =
      `${trips.length} trip(s) found`;

    if (!trips.length) {
      $("searchResults").innerHTML =
        `<p class="muted">No matching trips found.</p>`;
      return;
    }

    $("searchResults").innerHTML = trips
      .map(trip => tripCardHTML(trip, { type: "search" }))
      .join("");

  } catch (error) {
    console.error("Search error:", error);

    $("searchResults").innerHTML =
      `<p class="muted">Unable to load trips: ${escapeHTML(error.message)}</p>`;

  } finally {
    button.disabled = false;
    button.textContent = "Search Trips";
  }
}


// -----------------------------
// FIND MATCHES
// -----------------------------

async function loadMatches(tripId) {
  if (!tripId) {
    showToast("Trip ID not found.");
    return;
  }

  state.currentTripId = tripId;

  showScreen("matches");

  $("matchesList").innerHTML =
    `<p class="muted">Finding compatible trips...</p>`;

  try {
    const result = await API.getMatches(tripId);
    const matches = getArray(result);

    if (!matches.length) {
      $("matchesList").innerHTML =
        `<p class="muted">No compatible matches found yet.</p>`;
      return;
    }

    $("matchesList").innerHTML = matches
      .map(trip => tripCardHTML(trip, { type: "search" }))
      .join("");

  } catch (error) {
    console.error("Matches error:", error);

    $("matchesList").innerHTML =
      `<p class="muted">Unable to load matches: ${escapeHTML(error.message)}</p>`;
  }
}


// -----------------------------
// MY TRIPS
// -----------------------------

async function loadMyTrips() {
  if (!state.user) return;

  $("postedTripsList").innerHTML =
    `<p class="muted">Loading...</p>`;

  $("joinedTripsList").innerHTML =
    `<p class="muted">Loading...</p>`;

  try {
    const result = await API.getMyTrips(state.user.userId);

    console.log("MY TRIPS API RESPONSE:", result);

    let posted = Array.isArray(result.postedTrips)
      ? result.postedTrips
      : [];

    let joined = Array.isArray(result.joinedTrips)
      ? result.joinedTrips
      : [];

    if (
      !posted.length &&
      !joined.length &&
      Array.isArray(result.trips)
    ) {
      posted = result.trips.filter(item => item.role === "posted");
      joined = result.trips.filter(item => item.role === "joined");
    }

    state.tripCache = {};

    posted.forEach(item => {
      const trip = getTripObject(item);
      const id = getTripId(trip);

      if (id) state.tripCache[id] = trip;
    });

    $("postedTripsList").innerHTML = posted.length
      ? posted.map(item =>
          tripCardHTML(getTripObject(item), { type: "posted" })
        ).join("")
      : `<p class="muted">You have not posted any trips.</p>`;

    $("joinedTripsList").innerHTML = joined.length
      ? joined.map(item =>
          tripCardHTML(getTripObject(item), { type: "joined" })
        ).join("")
      : `<p class="muted">You have not joined any trips.</p>`;

  } catch (error) {
    console.error("My Trips error:", error);

    $("postedTripsList").innerHTML =
      `<p class="muted">Unable to load posted trips: ${escapeHTML(error.message)}</p>`;

    $("joinedTripsList").innerHTML =
      `<p class="muted">Unable to load joined trips.</p>`;
  }
}


// -----------------------------
// JOIN ROOM
// -----------------------------

async function joinRoom(roomId, tripId) {
  if (!roomId) {
    showToast("No room is available for this trip.");
    return;
  }

  const joinButton = document.querySelector(
    `.join-room-btn[data-room-id="${CSS.escape(roomId)}"]`
  );

  const womenOnly = joinButton?.dataset.womenOnly === "true";

  if (
    womenOnly &&
    normalizeGender(state.user?.gender) !== "female"
  ) {
    showToast("This is a Women Only trip. You cannot join.");
    return;
  }

  try {
    await API.joinRoom(roomId, state.user.userId);

    state.currentRoomId = roomId;

    showToast("You joined the room successfully.");

    await openRoom(roomId);

  } catch (error) {
    console.error("Join room error:", error);
    showToast(error.message || "Unable to join room.");
  }
}


// -----------------------------
// ROOM CHAT
// -----------------------------

function formatMessageTime(dateValue) {
  if (!dateValue) return "";

  let date;

  if (typeof dateValue === "number") {
    date = new Date(
      dateValue < 1000000000000
        ? dateValue * 1000
        : dateValue
    );
  } else {
    date = new Date(dateValue);
  }

  if (Number.isNaN(date.getTime())) return "";

  return date.toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit"
  });
}

async function loadRoomMessages() {
  const container = $("roomChatMessages");

  if (!container || !state.currentRoomId || !state.user) {
    return;
  }

  try {
    const result = await API.getRoomMessages(
      state.currentRoomId,
      state.user.userId
    );

    if (!container.isConnected) return;

    const messages = Array.isArray(result.messages)
      ? result.messages
      : [];

    if (!messages.length) {
      container.innerHTML = `
        <p style="color:#64748b;text-align:center;padding:20px;">
          No messages yet. Start the conversation!
        </p>
      `;
      return;
    }

    container.innerHTML = messages.map(msg => {
      const senderId = String(
        msg.senderId || msg.userId || ""
      ).trim().toLowerCase();

      const currentUserId = String(
        state.user.userId || ""
      ).trim().toLowerCase();

      const isMine = senderId === currentUserId;

      const senderName = isMine
        ? "You"
        : (msg.senderName || msg.name || "Member");

      const messageText = msg.message || msg.text || "";

      return `
        <div style="
          display:flex;
          flex-direction:column;
          align-items:${isMine ? "flex-end" : "flex-start"};
          margin:12px 0;
          width:100%;
        ">
          <div style="
            max-width:80%;
            min-width:120px;
            padding:12px 15px;
            border-radius:14px;
            background:${isMine ? "#d47b1e" : "#263b55"};
            color:#ffffff;
            overflow-wrap:anywhere;
            box-shadow:0 2px 6px rgba(0,0,0,0.12);
          ">
            <div style="
              font-size:12px;
              font-weight:700;
              margin-bottom:6px;
              color:#ffffff;
            ">
              ${escapeHTML(senderName)}
            </div>

            <div style="
              white-space:pre-wrap;
              color:#ffffff;
              font-size:14px;
              line-height:1.5;
            ">${escapeHTML(messageText)}</div>

            <div style="
              font-size:10px;
              text-align:right;
              margin-top:7px;
              color:#e2e8f0;
            ">
              ${escapeHTML(
                formatMessageTime(msg.createdAt || msg.timestamp)
              )}
            </div>
          </div>
        </div>
      `;
    }).join("");

    container.scrollTop = container.scrollHeight;

  } catch (error) {
    console.error("Load room messages error:", error);

    if (container.isConnected) {
      container.innerHTML = `
        <p style="color:#dc2626;padding:12px;">
          Unable to load messages: ${escapeHTML(error.message)}
        </p>
      `;
    }
  }
}

async function sendRoomMessage() {
  const input = $("roomChatInput");
  const button = $("roomChatSendBtn");

  if (
    !input ||
    !button ||
    !state.currentRoomId ||
    !state.user
  ) {
    return;
  }

  const message = input.value.trim();

  if (!message) {
    showToast("Please type a message.");
    return;
  }

  if (message.length > 1000) {
    showToast("Message cannot exceed 1000 characters.");
    return;
  }

  button.disabled = true;

  const originalText = button.textContent;
  button.textContent = "Sending...";

  try {
    await API.sendRoomMessage(
      state.currentRoomId,
      state.user.userId,
      message
    );

    input.value = "";

    await loadRoomMessages();

  } catch (error) {
    console.error("Send room message error:", error);
    showToast(error.message || "Unable to send message.");

  } finally {
    button.disabled = false;
    button.textContent = originalText || "Send";
    input.focus();
  }
}


// -----------------------------
// ROOM MEMBERS
// -----------------------------

function getRoomMembersHTML(room) {
  let members = Array.isArray(room.memberDetails)
    ? room.memberDetails
    : [];

  if (!members.length) {
    const tripMembers = Array.isArray(room.members)
      ? room.members
      : [];

    const joinedMembers = Array.isArray(room.joinedMembers)
      ? room.joinedMembers
      : [];

    const memberNames = room.memberNames || {};

    members = [
      ...tripMembers.map(member => {
        if (typeof member === "object") return member;

        return {
          tripId: member,
          name: memberNames[member] || "Member",
          role: member === room.creatorTripId ? "creator" : "member"
        };
      }),

      ...joinedMembers
    ];
  }

  const uniqueMembers = [];
  const seen = new Set();

  members.forEach(member => {
    const id = String(
      member.userId || member.tripId || member.name || ""
    ).toLowerCase();

    if (id && seen.has(id)) return;

    if (id) seen.add(id);

    uniqueMembers.push(member);
  });

  if (!uniqueMembers.length) {
    return `<p class="muted">No members found.</p>`;
  }

  return uniqueMembers.map(member => {
    const name = member.name || "Member";
    const role = member.role || "member";
    const reached = member.reached === true;

    return `
      <div class="room-member" style="
        display:flex;
        justify-content:space-between;
        align-items:center;
        gap:12px;
        padding:10px 12px;
        margin:8px 0;
        border:1px solid rgba(128,128,128,0.2);
        border-radius:10px;
      ">
        <div>
          <strong>${escapeHTML(name)}</strong>
          <div style="font-size:12px;color:#94a3b8;margin-top:3px;">
            ${escapeHTML(role === "creator" ? "Trip Creator" : "Member")}
          </div>
        </div>

        <span style="
          font-size:12px;
          color:${reached ? "#16a34a" : "#64748b"};
        ">
          ${reached ? "Reached" : "On journey"}
        </span>
      </div>
    `;
  }).join("");
}


// -----------------------------
// OPEN ROOM
// -----------------------------

async function openRoom(roomId) {
  if (!roomId) {
    showToast("Room ID not found.");
    return;
  }

  state.currentRoomId = roomId;

  showScreen("room");

  $("roomDetails").innerHTML =
    `<p class="muted">Loading room...</p>`;

  // Hide the existing static Leave Room button while loading
  const leaveButton = $("leaveRoomBtn");

  if (leaveButton) {
    leaveButton.classList.add("hidden");
    leaveButton.dataset.roomId = roomId;
  }

  try {
    const result = await API.getRoom(roomId);
    const room = result.room || result;

    state.currentRoom = room;

    const currentUserId = String(
      state.user?.userId || ""
    ).trim().toLowerCase();

    const memberDetails = Array.isArray(room.memberDetails)
      ? room.memberDetails
      : [];

    const isCreator = memberDetails.some(member =>
      String(member.role || "").toLowerCase() === "creator" &&
      String(member.userId || "").trim().toLowerCase() === currentUserId
    );

    const isJoinedMember = memberDetails.some(member =>
      String(member.userId || "").trim().toLowerCase() === currentUserId
    );

    // Only show the existing static Leave Room button to joined members.
    // Creator will not see it.
    if (leaveButton) {
      leaveButton.dataset.roomId = roomId;

      leaveButton.classList.toggle(
        "hidden",
        isCreator || !isJoinedMember
      );
    }

    const membersHTML = getRoomMembersHTML(room);

    $("roomDetails").innerHTML = `
      <h2>Room Information</h2>

      <p class="trip-detail">
        <strong>Room ID:</strong>
        ${escapeHTML(room.roomId || roomId)}
      </p>

      <p class="trip-detail">
        <strong>Status:</strong>
        ${escapeHTML(room.status || "open")}
      </p>

      <p class="trip-detail">
        <strong>Seats left:</strong>
        ${escapeHTML(room.seatsLeft ?? "N/A")}
      </p>

      <h3>Joined Members (${memberDetails.length})</h3>

      <div class="room-members-list">
        ${membersHTML}
      </div>

      <hr>

      <div class="room-chat">
        <h3>Room Chat</h3>

        <div
          id="roomChatMessages"
          class="chat-messages"
          style="
            height:280px;
            overflow-y:auto;
            padding:12px;
            margin:12px 0;
            border:1px solid rgba(128,128,128,0.25);
            border-radius:10px;
            background:#ffffff;
          "
        >
          <p class="muted">Loading messages...</p>
        </div>

        <div style="
          display:flex;
          gap:10px;
          align-items:center;
        ">
          <input
            type="text"
            id="roomChatInput"
            placeholder="Type your message..."
            maxlength="1000"
            autocomplete="off"
            style="flex:1;min-width:0;"
          >

          <button
            type="button"
            id="roomChatSendBtn"
            class="btn btn-primary"
          >
            Send
          </button>
        </div>

        <button
          type="button"
          id="roomChatRefreshBtn"
          class="btn btn-secondary"
          style="margin-top:10px;"
        >
          Refresh Messages
        </button>
      </div>
    `;

    await loadRoomMessages();

  } catch (error) {
    console.error("Get room error:", error);

    if (leaveButton) {
      leaveButton.classList.add("hidden");
    }

    $("roomDetails").innerHTML = `
      <p class="muted">
        Unable to load room:
        ${escapeHTML(error.message)}
      </p>
    `;
  }
}


// -----------------------------
// LEAVE ROOM
// -----------------------------

async function leaveRoomById(roomId) {
  if (!roomId || !state.user) {
    showToast("Room or user information missing.");
    return;
  }

  const confirmed = confirm(
    "Are you sure you want to leave this room?"
  );

  if (!confirmed) return;

  const button = document.querySelector(
    `.leave-room-btn[data-room-id="${CSS.escape(roomId)}"]`
  ) || (
    $("leaveRoomBtn")?.dataset.roomId === roomId
      ? $("leaveRoomBtn")
      : null
  );

  if (button) {
    button.disabled = true;
    button.textContent = "Leaving...";
  }

  try {
    await API.leaveRoom(
      roomId,
      state.user.userId
    );

    if (state.currentRoomId === roomId) {
      state.currentRoomId = null;
      state.currentRoom = null;
    }

    showToast("You left the room successfully.");

    // Refresh joined and posted trips
    await loadMyTrips();

    if (
      $("roomScreen") &&
      !$("roomScreen").classList.contains("hidden")
    ) {
      showScreen("myTrips");
    }

  } catch (error) {
    console.error("Leave room error:", error);

    showToast(error.message || "Unable to leave room.");

    if (button) {
      button.disabled = false;
      button.textContent = "Leave Room";
    }
  }
}

async function leaveCurrentRoom() {
  const roomId =
    $("leaveRoomBtn")?.dataset.roomId ||
    state.currentRoomId;

  await leaveRoomById(roomId);
}


// -----------------------------
// REACHED
// -----------------------------

async function markReached() {
  if (!state.currentRoomId || !state.user) {
    showToast("Room not found.");
    return;
  }

  try {
    await API.reached(
      state.currentRoomId,
      state.user.userId
    );

    showToast("Your reached status has been updated.");

    await openRoom(state.currentRoomId);

  } catch (error) {
    console.error("Reached error:", error);
    showToast(error.message || "Unable to update reached status.");
  }
}


// -----------------------------
// EVENT LISTENERS
// -----------------------------

$("loginForm")?.addEventListener("submit", handleLogin);

$("tripForm")?.addEventListener("submit", handlePostTrip);

$("searchForm")?.addEventListener("submit", handleSearch);

$("refreshMyTripsBtn")?.addEventListener(
  "click",
  loadMyTrips
);

$("logoutBtn")?.addEventListener(
  "click",
  logout
);

// Existing static Leave Room button
$("leaveRoomBtn")?.addEventListener(
  "click",
  leaveCurrentRoom
);

$("reachedBtn")?.addEventListener(
  "click",
  markReached
);

$("dashboardMatchesBtn")?.addEventListener(
  "click",
  () => {
    if (!state.currentTripId) {
      showToast("Post a trip first to find matches.");
      return;
    }

    loadMatches(state.currentTripId);
  }
);


// Navigation
document.addEventListener("click", event => {
  const navButton = event.target.closest("[data-screen]");

  if (navButton) {
    const screen = navButton.dataset.screen;

    if (screenIds[screen]) {
      showScreen(screen);
    }
  }
});


// Room chat controls
document.addEventListener("click", async event => {
  if (event.target.closest("#roomChatSendBtn")) {
    await sendRoomMessage();
    return;
  }

  if (event.target.closest("#roomChatRefreshBtn")) {
    await loadRoomMessages();
  }
});

document.addEventListener("keydown", async event => {
  if (
    event.target.id === "roomChatInput" &&
    event.key === "Enter"
  ) {
    event.preventDefault();
    await sendRoomMessage();
  }
});


// Dynamic card buttons
document.addEventListener("click", async event => {

  // Leave Room from joined trip card
  const leaveButton = event.target.closest(".leave-room-btn");

  if (leaveButton) {
    await leaveRoomById(leaveButton.dataset.roomId);
    return;
  }

  const joinButton = event.target.closest(".join-room-btn");

  if (joinButton) {
    await joinRoom(
      joinButton.dataset.roomId,
      joinButton.dataset.tripId
    );
    return;
  }

  const roomButton = event.target.closest(".open-room-btn");

  if (roomButton) {
    await openRoom(roomButton.dataset.roomId);
    return;
  }

  const editButton = event.target.closest(".edit-trip-btn");

  if (editButton) {
    editTrip(editButton.dataset.tripId);
    return;
  }

  const cancelButton = event.target.closest(".cancel-trip-btn");

  if (cancelButton) {
    await cancelTrip(cancelButton.dataset.tripId);
    return;
  }

  const matchesButton =
    event.target.closest(".find-trip-matches-btn");

  if (matchesButton) {
    await loadMatches(matchesButton.dataset.tripId);
  }
});


// -----------------------------
// INITIALIZE
// -----------------------------

restoreUser();
