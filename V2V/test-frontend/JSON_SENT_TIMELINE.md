# JSON Messages Sent - Complete Timeline

## Overview
This document shows **exactly** what JSON messages are sent from the frontend to the backend, and **when** they are sent.

---

## 1. Agent Switch JSON

### When is it sent?
- **Immediately** when ChatPage component mounts (user clicks on an agent)
- **After 2 seconds** (backup attempt)
- **After 3 seconds** (backup attempt)

### JSON Format:
```json
{
  "msg": "switch to pax",
  "is_need_welcome_message": true
}
```

### Agent-Specific Messages:

| Agent | JSON `msg` Field |
|-------|------------------|
| **PAX** | `"switch to pax"` |
| **SeedOil** | `"switch to seedoil"` |
| **Snapshot** | `"switch to snapshot"` |
| **TrueHealthAge** | `"switch to tha agent"` |
| **StrideStrong** | `"switch to stridestrong"` |

### How it's sent:
```javascript
// Topic: default (no explicit topic)
// Method: room.localParticipant.publishData(data, { reliable: true })
```

### Example Timeline:
```
00:00.000 - User clicks "PAX" button
00:00.000 - Frontend sends: { "msg": "switch to pax", "is_need_welcome_message": true }
00:02.000 - Frontend sends: { "msg": "switch to pax", "is_need_welcome_message": true } (backup)
00:03.000 - Frontend sends: { "msg": "switch to pax", "is_need_welcome_message": true } (backup)
```

### Console Logs:
```
🔄 [AGENT_SWITCH] ========== ATTEMPTING TO SEND AGENT SWITCH ==========
📤 [AGENT_SWITCH] Preparing to send payload: { msg: "switch to pax", is_need_welcome_message: true }
✅ [AGENT_SWITCH] publishData() completed successfully!
✅ [AGENT_SWITCH] JSON sent to backend (default topic)
```

---

## 2. Live Coaching JSON (StrideStrong Only)

### When is it sent?
- **When session starts** (user clicks "Start Running" with goal set)
- **Every 30 seconds** while session is running
- **When session is paused** (every 30 seconds)
- **When session is stopped** (once)

### JSON Format:
```json
{
  "type": "pace_coaching_update",
  "data": {
    "device_id": "test-device-123",
    "user_id": "test-user-123",
    "session_id": "session_1767098213500_5onqjvq55",
    "session_type": "running",
    "status": "active",
    "goal_type": "distance",
    "is_moving": true,
    "current_progress": {
      "current_steps": 2600,
      "current_distance_miles": 1.2427,
      "current_time_seconds": 900,
      "current_calories": 140
    },
    "target_distance_miles": 3.7282,
    "target_time": null,
    "target_calories": null,
    "target_steps": null
  }
}
```

### Status Values:
- `"start"` - Initial session start (sent once)
- `"active"` - Session running (sent every 30s)
- `"pause"` - Session paused (sent every 30s)
- `"resume"` - Session resumed (sent once)
- `"stop"` - Session stopped (sent once)

### Example Timeline:
```
00:00.000 - User clicks "Start Running" with goal
00:00.000 - Frontend sends: status="start" (distance=0, time=0)
00:00.200 - Frontend sends: status="active" (distance=0, time=0) - first coaching update
00:30.000 - Frontend sends: status="active" (distance=0.1 miles, time=30)
01:00.000 - Frontend sends: status="active" (distance=0.2 miles, time=60)
01:30.000 - Frontend sends: status="active" (distance=0.3 miles, time=90)
...
```

### How it's sent:
```javascript
// Topic: default (no explicit topic)
// Method: room.localParticipant.publishData(data, { reliable: true })
```

### Console Logs:
```
📤 [SESSION] ========== SENDING LIVE COACHING JSON ==========
📤 [SESSION] Status: active
📤 [SESSION] Payload: { type: "pace_coaching_update", data: { ... } }
✅ [SESSION] Live coaching JSON sent successfully
```

---

## 3. Text Message JSON (User Chat)

### When is it sent?
- **When user types a message** and presses Enter
- **When user clicks send button**

### JSON Format:
```json
{
  "text": "Hello, how are you?",
  "type": "user_message"
}
```

### How it's sent:
```javascript
// Topic: "lk.chat"
// Method: room.localParticipant.sendText(text, { topic: 'lk.chat' })
```

### Example Timeline:
```
00:00.000 - User types "Hello"
00:00.500 - User presses Enter
00:00.500 - Frontend sends: { "text": "Hello", "type": "user_message" }
```

---

## 4. Navigation Intent JSON (From Backend to Frontend)

### When is it received?
- **When backend wants to navigate** (e.g., "go to seed oil")
- **When backend wants to trigger actions** (e.g., "start running session")

### JSON Format (Received from Backend):
```json
{
  "emotion": "Happy",
  "navigation_intent": "seed_oil",
  "transcription": "take me to seed oil",
  "static_message": "I get your interest—let's shift this to the seed oil chat so we can focus on it better."
}
```

### Navigation Intents:
- `"seed_oil"` - Navigate to SeedOil page
- `"stride"` - Navigate to Stride dashboard
- `"stride_start_session"` - Navigate to goal setup page
- `"stride_pause_session"` - Trigger pause button
- `"stride_resume_session"` - Trigger resume button
- `"stride_stop_session"` - Trigger stop button
- `"labs"` - Navigate to Labs page

### How it's received:
```javascript
// Topic: "additional_data"
// Event: RoomEvent.DataReceived
```

---

## Summary Table

| JSON Type | When Sent | Topic | Frequency |
|-----------|-----------|-------|-----------|
| **Agent Switch** | On ChatPage mount | default | 3 times (immediate, 2s, 3s) |
| **Live Coaching** | Session running | default | Every 30 seconds |
| **Text Message** | User sends message | "lk.chat" | On user action |
| **Navigation Intent** | Backend triggers | "additional_data" | On backend action |

---

## Complete Flow Example: Opening PAX Chat

### Timeline:
```
00:00.000 - User clicks "PAX" button on HomePage
00:00.000 - App.jsx: setCurrentPage('chat'), setSelectedAgent('PAX')
00:00.000 - ChatPage component mounts
00:00.000 - ChatPage useEffect runs
00:00.000 - Frontend sends: { "msg": "switch to pax", "is_need_welcome_message": true }
00:00.500 - Backend receives agent switch JSON
00:00.600 - Backend processes switch, creates PAX agent
00:00.700 - Backend sends confirmation: { "type": "agent_switched", "session_id": "...", "room_type": "PAX" }
00:00.800 - Frontend receives confirmation (topic: "agent_switch")
00:01.000 - Backend sends welcome message via transcription
00:01.100 - Frontend receives transcription and displays welcome message
00:02.000 - Frontend sends backup: { "msg": "switch to pax", "is_need_welcome_message": true }
00:03.000 - Frontend sends backup: { "msg": "switch to pax", "is_need_welcome_message": true }
```

---

## Complete Flow Example: Starting Stride Session

### Timeline:
```
00:00.000 - User clicks "Set Running Goal"
00:00.000 - User sets goal: distance = 5 miles
00:00.000 - User clicks "Start Running"
00:00.000 - Frontend sends: { type: "pace_coaching_update", data: { status: "start", ... } }
00:00.200 - Frontend sends: { type: "pace_coaching_update", data: { status: "active", ... } }
00:30.000 - Frontend sends: { type: "pace_coaching_update", data: { status: "active", distance: 0.1, ... } }
01:00.000 - Frontend sends: { type: "pace_coaching_update", data: { status: "active", distance: 0.2, ... } }
01:30.000 - Frontend sends: { type: "pace_coaching_update", data: { status: "active", distance: 0.3, ... } }
...
```

---

## Important Notes

1. **Agent Switch JSON** is sent **3 times** to ensure backend receives it
2. **Live Coaching JSON** is sent **every 30 seconds** while session is active
3. **Text Messages** are sent **on-demand** when user types
4. **Navigation Intents** are **received** from backend, not sent by frontend
5. All JSONs use **WebRTC data channel** (`publishData` or `sendText`)
6. **No HTTP requests** - everything is real-time via WebRTC

---

## Debugging

### To see what JSONs are being sent:

1. **Open browser console (F12)**
2. **Look for these log prefixes:**
   - `🔄 [AGENT_SWITCH]` - Agent switch JSON
   - `📤 [SESSION]` - Live coaching JSON
   - `📨 [DATA_RECEIVED]` - JSON received from backend
   - `📝 [TRANSCRIPTION]` - Transcription messages

3. **Check Network tab:**
   - WebRTC data channel messages
   - Look for `publishData` calls

### To verify JSON format:

All JSONs are logged in console with full payload:
```
✅ [AGENT_SWITCH] Payload: { msg: "switch to pax", is_need_welcome_message: true }
📤 [SESSION] Payload: { type: "pace_coaching_update", data: { ... } }
```

