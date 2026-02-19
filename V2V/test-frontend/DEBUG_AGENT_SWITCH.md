# Debug Agent Switch - What to Check

## When You Click on an Agent (PAX, SeedOil, etc.)

### 1. Open Browser Console (F12)

### 2. Expected Logs (in order):

#### A. ChatPage Initialization
```
🔌 [CHAT] ========== ChatPage useEffect STARTED ==========
🔌 [CHAT] Props check: { hasConnectionDetails: true, hasExistingRoom: true, agentType: "PAX", ... }
✅ [CHAT] Room object received: { roomState: "connected", roomName: "voice_assistant_room_1234", ... }
✅ [CHAT] State updated - room and isConnected set
```

**If you see ❌ errors here:**
- Missing props (connectionDetails or existingRoom)
- Room not connected
- **Fix:** Check App.jsx - ensure room is passed correctly

#### B. Agent Switch Attempt (3 times: immediate, 2s, 3s)
```
🔄 [AGENT_SWITCH] Sending agent switch immediately (in case backend is ready)
🔄 [AGENT_SWITCH] ========== ATTEMPTING TO SEND AGENT SWITCH ==========
🔄 [AGENT_SWITCH] Target agent: PAX
🔄 [AGENT_SWITCH] Room exists: true
🔄 [AGENT_SWITCH] Room details: { name: "...", state: "connected", hasLocalParticipant: true }
🔄 [AGENT_SWITCH] Calling switchToAgent...
```

**If you see ❌ errors here:**
- `Cannot send - room is null/undefined!` → Room not passed correctly
- `Cannot send - localParticipant is null!` → Room not fully initialized
- **Fix:** Check timing or room connection

#### C. Payload Preparation
```
📤 [AGENT_SWITCH] Preparing to send payload: { msg: "switch to pax", is_need_welcome_message: true }
📤 [AGENT_SWITCH] Encoded data length: 62
📤 [AGENT_SWITCH] Room local participant: EXISTS
```

**If you see ❌ errors here:**
- `Room local participant: NULL` → Room not ready
- **Fix:** Increase delay before sending

#### D. Publish Data
```
✅ [AGENT_SWITCH] publishData() completed successfully!
✅ [AGENT_SWITCH] JSON sent to backend (default topic)
✅ [AGENT_SWITCH] Payload: { msg: "switch to pax", is_need_welcome_message: true }
✅ [AGENT_SWITCH] switchToAgent completed successfully!
```

**If you see ❌ errors here:**
- `publishData() failed: ...` → WebRTC error
- **Fix:** Check network, room connection, or LiveKit issues

#### E. Backend Confirmation (should arrive within 1-2 seconds)
```
📨 [DATA_RECEIVED] Message from backend: { topic: "agent_switch", ... }
📨 [DATA_RECEIVED] Parsed JSON: { type: "agent_switched", topic: "agent_switch" }
✅ [AGENT_SWITCH] ========== BACKEND CONFIRMED AGENT SWITCH ==========
✅ [AGENT_SWITCH] Session ID: chat_session_1234567890_abc
✅ [AGENT_SWITCH] Room Type: PAX
```

**If you DON'T see this:**
- Backend didn't receive the JSON
- Backend didn't process it
- Backend didn't send confirmation
- **Check:** Backend logs for data_received events

#### F. Welcome Message (via transcription)
```
📝 [TRANSCRIPTION] Received: { isAgent: true, isFinal: true, textLength: 120, ... }
📝 [TRANSCRIPTION] Final message: { isAgent: true, messageLength: 120, preview: "Hi there! I'm PAX..." }
✅ [TRANSCRIPTION] Adding message to chat
```

**If you DON'T see this:**
- Backend didn't send welcome message
- Transcription not working
- **Check:** Backend logs for TTS/transcription

## Common Issues

### Issue 1: No logs at all
**Problem:** ChatPage not rendering
**Fix:** Check App.jsx navigation logic

### Issue 2: Logs stop at "Room exists: false"
**Problem:** Room not passed to ChatPage
**Fix:** Check App.jsx - ensure `existingRoom={livekitRoom}` prop

### Issue 3: Logs stop at "localParticipant: NULL"
**Problem:** Room not fully connected
**Fix:** Wait longer before opening chat, or increase delay

### Issue 4: publishData() fails
**Problem:** WebRTC/LiveKit error
**Fix:** Check network, room state, LiveKit connection

### Issue 5: No backend confirmation
**Problem:** Backend not receiving or processing JSON
**Fix:** 
1. Check backend logs for `data_received` events
2. Verify JSON format matches backend expectations
3. Check if backend is listening for data

### Issue 6: No welcome message
**Problem:** Backend not sending transcription
**Fix:**
1. Check if `is_need_welcome_message: true` in JSON
2. Check backend logs for TTS generation
3. Verify transcription events are working

## Backend Logs to Check

When frontend sends agent switch, backend should show:
```
[MSG] Room data received - Topic: <empty or default>
Received message from participant: user_test-user-123_device_test-device-123
Message content: {"msg":"switch to pax","is_need_welcome_message":true}
[AGENT_SWITCH] Detected agent switch command: switch to pax
[AGENT_SWITCH] Switching to agent: PAX
[AGENT_SWITCH] is_need_welcome_message: True
```

If you don't see these logs:
- Frontend JSON not reaching backend
- Check network/WebRTC connection
- Verify room is connected on both sides

