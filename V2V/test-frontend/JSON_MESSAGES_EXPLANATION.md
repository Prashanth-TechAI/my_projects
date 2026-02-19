# JSON Messages Sent from Frontend to Backend

## Overview
The frontend sends **2 types of JSON messages** to the backend:

1. **`running_session_control`** - Minimal JSON for session control responses
2. **`running_update`** - Full JSON for live coaching updates

---

## 1. `running_session_control` JSON (Minimal Format)

### **When is it sent?**
✅ **ONLY when the backend sends a session control command to the frontend**

The frontend receives a `running_session_control` command from the backend (via voice commands like "start my session", "pause the session", etc.), and then **responds** with this minimal JSON.

### **JSON Format:**
```json
{
  "type": "running_session_control",
  "session_intent": "start_session" | "pause_session" | "resume_session" | "stop_session",
  "status": "success",
  "session_id": "running_device-123_1234567890",
  "device_id": "device-123",
  "user_id": "user-123"
}
```

### **Where in code:**
- Function: `publishSessionControl()` (line 148)
- Called from: `handleSessionControlUpdate()` (line 798)
- Trigger: When backend sends `running_session_control` command

### **Flow:**
1. User says "start my session" → Backend sends `running_session_control` with `session_intent: "start_session"`
2. Frontend receives it in `handleSessionControlUpdate()`
3. Frontend responds with minimal JSON above
4. Frontend then starts sending `running_update` JSON for live coaching

---

## 2. `running_update` JSON (Full Format for Live Coaching)

### **When is it sent?**
✅ **Every 30 seconds** when session is **running** and **not paused/stopped**

### **JSON Format:**
```json
{
  "type": "running_update",
  "agent_name": "stride_strong",
  "data": {
    "device_id": "device-123",
    "user_id": "user-123",
    "session_id": "running_device-123_1234567890",
    "session_type": "running",
    "status": "active",
    "goal_type": "distance",
    
    "target_distance_km": 6.0,
    "target_steps": 50000,
    "target_pace_min_per_km": 7.0,
    "target_calories": 500,
    
    "current_distance_km": 1.2,
    "current_pace_min_per_km": 6.97,
    "elapsed_time_seconds": 30,
    "current_steps": 1500,
    "current_calories": 75,
    "is_moving": true,
    
    "current_progress": {
      "distance_percent": 20.0,
      "steps_percent": 3.0,
      "time_remaining_seconds": 120,
      "average_pace_min_per_km": 6.97,
      "current_speed_kmh": 8.6
    }
  }
}
```

### **Where in code:**
- Function: `publishRunningUpdate()` (line 187)
- Called from:
  1. **Initial update**: After 1 second when session starts (line 853)
  2. **Periodic updates**: Every 30 seconds via `setInterval` (line 864-905)
  3. **Resume interval**: Every 30 seconds when session resumes (line 629)

### **Blocking Logic:**
The function has **multiple checks** to prevent sending when:
- Session is paused (`shouldSendUpdatesRef.current === false`)
- Session is stopped (`sessionStatusRef.current === 'stopped'`)
- Session is not running (`sessionStatusRef.current !== 'running'`)
- Pause/stop was called recently (within 60 seconds)

### **Flow:**
1. Backend sends `start_session` command
2. Frontend responds with minimal `running_session_control` JSON
3. Frontend starts sending `running_update` JSON:
   - **First update**: After 1 second
   - **Subsequent updates**: Every 30 seconds
4. When user says "pause" → Backend sends `pause_session` → Frontend responds with minimal JSON → **Stops sending `running_update`**
5. When user says "resume" → Backend sends `resume_session` → Frontend responds with minimal JSON → **Resumes sending `running_update` every 30 seconds**
6. When user says "stop" → Backend sends `stop_session` → Frontend responds with minimal JSON → **Stops sending `running_update`**

---

## Summary Table

| JSON Type | When Sent | Frequency | Purpose |
|-----------|-----------|-----------|---------|
| `running_session_control` | When backend sends session control command | Once per command | Confirm session control action |
| `running_update` | When session is running | Every 30 seconds | Live coaching updates |

---

## Important Notes:

1. **Manual button clicks** (Start/Pause/Resume/Stop buttons) **DO NOT** send any JSON - they only update local UI state
2. **Only voice commands** trigger backend → frontend → backend JSON flow
3. **`running_update` JSON is blocked** when session is paused or stopped
4. **Target distance**: 6 km
5. **Total updates to reach target**: 10 updates
6. **Update interval**: 30 seconds

