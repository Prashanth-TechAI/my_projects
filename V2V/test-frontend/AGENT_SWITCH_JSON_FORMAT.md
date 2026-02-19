# Agent Switch JSON Format

## Frontend → Backend

### JSON Structure
```json
{
  "msg": "switch to pax",
  "is_need_welcome_message": true
}
```

**Important:** 
- ❌ DO NOT include `"type": "agent_switch"` field
- ✅ Backend expects ONLY `msg` and `is_need_welcome_message` fields

### Agent Switch Commands

#### 1. PAX (General Assistant)
```json
{
  "msg": "switch to pax",
  "is_need_welcome_message": true
}
```

#### 2. SeedOil
```json
{
  "msg": "switch to seedoil",
  "is_need_welcome_message": true
}
```

#### 3. Snapshot (Q&A)
```json
{
  "msg": "switch to snapshot",
  "is_need_welcome_message": true
}
```

#### 4. TrueHealthAge (THA)
```json
{
  "msg": "switch to tha agent",
  "is_need_welcome_message": true
}
```

#### 5. StrideStrong
```json
{
  "msg": "switch to stridestrong",
  "is_need_welcome_message": true
}
```

### How to Send

```javascript
const payload = {
  msg: "switch to pax",
  is_need_welcome_message: true
}

const encoder = new TextEncoder()
const data = encoder.encode(JSON.stringify(payload))

// Send without explicit topic (default topic)
await room.localParticipant.publishData(data, { reliable: true })
```

**Topic:** Send without explicit topic (backend accepts from ANY topic)

## Backend → Frontend

### Confirmation JSON

**Topic:** `"agent_switch"`

```json
{
  "type": "agent_switched",
  "session_id": "chat_session_1234567890_abc123",
  "room_type": "PAX"
}
```

### How to Receive

```javascript
room.on(RoomEvent.DataReceived, (payload, participant, topic) => {
  const decoder = new TextDecoder()
  const message = decoder.decode(payload)
  const data = JSON.parse(message)
  
  if (topic === 'agent_switch' && data.type === 'agent_switched') {
    console.log('Agent switched successfully!')
    console.log('Session ID:', data.session_id)
    console.log('Room Type:', data.room_type)
    // Welcome message will come via transcription
  }
})
```

## Complete Flow

1. **User clicks agent (e.g., SeedOil)**
2. **Frontend sends:**
   ```json
   {
     "msg": "switch to seedoil",
     "is_need_welcome_message": true
   }
   ```
   - Topic: default (no explicit topic)
   - Timing: Immediately, then 2s, then 3s (to ensure backend receives it)

3. **Backend processes:**
   - Detects "switch to seedoil"
   - Creates GeneralAssistantAgent
   - Sets room_type = "SEEDOIL"
   - Creates new session

4. **Backend responds:**
   ```json
   {
     "type": "agent_switched",
     "session_id": "chat_session_1234567890_xyz",
     "room_type": "SEEDOIL"
   }
   ```
   - Topic: `"agent_switch"`

5. **Backend sends welcome message:**
   - Via transcription (RoomEvent.TranscriptionReceived)
   - Frontend displays in chat

## Timing

- Send immediately (in case backend is ready)
- Send after 2 seconds (waiting for backend init)
- Send after 3 seconds (backup)

This ensures the backend receives the switch command even if timing varies.

