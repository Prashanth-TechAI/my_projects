# Complete Flow Documentation - How ChatPage Works

## Overview
This document explains the **complete flow** of how ChatPage works from when you click an agent to when you can chat.

---

## 🎯 Complete Flow (Step by Step)

### Step 1: User Clicks Agent (e.g., "SeedOil")
**Location:** `App.jsx` - HomePage component

**What happens:**
```javascript
// User clicks "SeedOil" button
handleAgentSelect('SEEDOIL')  // Called in App.jsx
```

**Code:**
```javascript
const handleAgentSelect = (agent) => {
  console.log('🔄 [NAVIGATION] handleAgentSelect called with agent:', agent)
  setSelectedAgent(agent)      // Set agent to 'SEEDOIL'
  setCurrentPage('chat')        // Navigate to chat page
}
```

**Result:**
- `selectedAgent` state = `'SEEDOIL'`
- `currentPage` state = `'chat'`

---

### Step 2: App.jsx Renders ChatPage
**Location:** `App.jsx` - render function

**What happens:**
```javascript
// App.jsx checks conditions
{currentPage === 'chat' && connectionDetails && selectedAgent && livekitRoom ? (
  <ChatPage 
    existingRoom={livekitRoom}  // ← Passes the room here!
    agentType={selectedAgent}
    connectionDetails={connectionDetails}
    ...
  />
) : (
  <div>Error: Missing requirements</div>
)}
```

**What's being passed:**
- `existingRoom={livekitRoom}` - The LiveKit room object (already connected)
- `agentType={selectedAgent}` - The agent type ('SEEDOIL', 'PAX', etc.)
- `connectionDetails` - User/device info

**Console logs you'll see:**
```
🎨🎨🎨 [APP] ========== RENDERING CHAT PAGE ==========
🎨 [APP] Conditions: {
  currentPage: 'chat',
  hasConnectionDetails: true,
  selectedAgent: 'SEEDOIL',
  hasLivekitRoom: true,
  allConditionsMet: true
}
```

---

### Step 3: ChatPage Component Function Called
**Location:** `ChatPage.jsx` - Component function

**What happens:**
```javascript
function ChatPage({
  connectionDetails,
  existingRoom,    // ← Receives room here
  agentType,       // ← Receives 'SEEDOIL'
  ...
}) {
  // Component function executes
  console.log('🚀🚀🚀 [CHAT] ========== ChatPage FUNCTION CALLED ==========')
}
```

**Console logs you'll see:**
```
🚀🚀🚀 [CHAT] ========== ChatPage FUNCTION CALLED ==========
🚀 [CHAT] ChatPage component function called {
  hasConnectionDetails: true,
  hasExistingRoom: true,
  agentType: 'SEEDOIL',
  props: { connectionDetails, existingRoom, agentType },
  timestamp: '2026-01-02T...'
}
```

**State initialization:**
```javascript
const [room, setRoom] = useState(existingRoom)  // Initialize with prop
const [isConnected, setIsConnected] = useState(false)  // Will be set in useEffect
const [messages, setMessages] = useState(chatHistory)
// ... other state
```

---

### Step 4: useEffect Effects Run (3 Effects)

#### Effect 1: Room State Setup
**Location:** `ChatPage.jsx` - First useEffect

**What happens:**
```javascript
useEffect(() => {
  if (!existingRoom) {
    console.error('❌ [CHAT] No room provided')
    setIsConnected(false)
    return
  }
  
  setRoom(existingRoom)  // Update room state
  setIsConnected(true)   // Enable chat input
  
  // Check microphone
  const micEnabled = existingRoom.localParticipant.isMicrophoneEnabled
  setIsMicEnabled(micEnabled)
}, [existingRoom])
```

**Console logs:**
```
🔌 [CHAT] Effect 1 - Setting up room state
🔌 [CHAT] existingRoom prop: {
  exists: true,
  name: 'voice_assistant_room_1234',
  state: 'connected',
  connectionState: 'connected',
  hasLocalParticipant: true
}
✅ [CHAT] Room provided, setting up state
🔌 [CHAT] isConnected set to: true
🔌 [CHAT] Microphone status: false
```

**Result:**
- `room` state = `existingRoom` object
- `isConnected` = `true` (enables input)
- `isMicEnabled` = microphone status

---

#### Effect 2: Event Listeners Setup
**Location:** `ChatPage.jsx` - Second useEffect

**What happens:**
```javascript
useEffect(() => {
  if (!existingRoom) return
  
  // Register event listeners
  const handleDataReceived = (payload, participant, topic) => {
    // Handle messages from backend
  }
  
  const handleTranscription = (transcriptions) => {
    // Handle voice transcriptions
  }
  
  existingRoom.on(RoomEvent.DataReceived, handleDataReceived)
  existingRoom.on(RoomEvent.TranscriptionReceived, handleTranscription)
  // ... more listeners
  
  // Subscribe to existing audio tracks
  existingRoom.remoteParticipants.forEach((participant) => {
    participant.audioTrackPublications.forEach((publication) => {
      if (!publication.isSubscribed) {
        publication.setSubscribed(true)  // Subscribe to audio
      }
    })
  })
  
  return () => {
    // Cleanup listeners
    existingRoom.off(RoomEvent.DataReceived, handleDataReceived)
    // ... cleanup all
  }
}, [existingRoom, addMessage, addSystemMessage, handleSeedOilReportCTA])
```

**Console logs:**
```
🔊 [CHAT] Registering event listeners for room: voice_assistant_room_1234
👤 Checking remote participant: agent-abc123
🔊 Found audio publication: { participant: 'agent-abc123', trackSid: 'TR_xyz', isSubscribed: false }
🔊 Subscribing to existing audio track: TR_xyz
✅ [CHAT] Event listeners registered
```

**Result:**
- Event listeners registered for:
  - `DataReceived` - Receives JSON messages from backend
  - `TranscriptionReceived` - Receives voice transcriptions
  - `TrackSubscribed` - Receives audio tracks
  - `ParticipantConnected` - New participants joining
- Audio tracks subscribed
- Chat can now receive messages

---

#### Effect 3: Agent Switch JSON
**Location:** `ChatPage.jsx` - Third useEffect

**What happens:**
```javascript
useEffect(() => {
  if (!existingRoom || !agentType) return
  
  // Skip if already switched
  if (lastSwitchedAgentRef.current === agentType) {
    return
  }
  
  // Send agent switch JSON
  switchToAgent(existingRoom, agentType)
}, [agentType, existingRoom, switchToAgent])
```

**Console logs:**
```
🔄🔄🔄 [AGENT_SWITCH] ========== EFFECT 3 EXECUTING ==========
🔄 [AGENT_SWITCH] Effect dependencies: {
  hasExistingRoom: true,
  hasAgentType: true,
  existingRoomName: 'voice_assistant_room_1234',
  agentType: 'SEEDOIL',
  lastSwitchedAgent: null
}
🔄 [AGENT_SWITCH] ========== SENDING SWITCH TO SEEDOIL ==========
```

---

### Step 5: switchToAgent Function Executes
**Location:** `ChatPage.jsx` - switchToAgent function

**What happens:**
```javascript
const switchToAgent = async (livekitRoom, agentType) => {
  // Map agent type to backend format
  let switchMessage = ''
  switch(agentType) {
    case 'SEEDOIL': switchMessage = 'switch to seedoil'; break
    case 'PAX': switchMessage = 'switch to pax'; break
    // ...
  }
  
  // Create JSON payload
  const payload = {
    msg: switchMessage,  // "switch to seedoil"
    type: "agent_switch",
    is_need_welcome_message: true
  }
  
  // Encode and send
  const encoder = new TextEncoder()
  const dataBytes = encoder.encode(JSON.stringify(payload))
  
  // Send via WebRTC data channel
  await livekitRoom.localParticipant.publishData(dataBytes, { reliable: true })
}
```

**Console logs:**
```
🔄 [AGENT_SWITCH] ========== SENDING AGENT SWITCH ==========
🔄 [AGENT_SWITCH] Payload: { msg: "switch to seedoil", type: "agent_switch", is_need_welcome_message: true }
📤 [AGENT_SWITCH] ========== ABOUT TO CALL publishData ==========
📤 [AGENT_SWITCH] Data bytes length: 78
✅✅✅ [AGENT_SWITCH] ========== publishData() COMPLETED SUCCESSFULLY ==========
✅ [AGENT_SWITCH] JSON should now be in backend!
```

**JSON sent to backend:**
```json
{
  "msg": "switch to seedoil",
  "type": "agent_switch",
  "is_need_welcome_message": true
}
```

**How it's sent:**
- Via WebRTC data channel
- Using `room.localParticipant.publishData(data, { reliable: true })`
- No explicit topic (backend accepts from any topic)

---

### Step 6: Backend Receives and Processes
**Location:** Backend (Python)

**What happens:**
1. Backend receives JSON on data channel
2. Parses: `{ "msg": "switch to seedoil", ... }`
3. Switches agent to SeedOil
4. Sends confirmation JSON back
5. Sends welcome message via transcription

**Backend sends back:**
```json
{
  "type": "agent_switched",
  "session_id": "session_abc123",
  "room_type": "SEEDOIL"
}
```

---

### Step 7: Frontend Receives Backend Response
**Location:** `ChatPage.jsx` - handleDataReceived

**What happens:**
```javascript
const handleDataReceived = (payload, participant, topic) => {
  const decoder = new TextDecoder()
  const message = decoder.decode(payload)
  const data = JSON.parse(message)
  
  // Handle agent switch confirmation
  if (topic === 'agent_switch' && data.type === 'agent_switched') {
    console.log('✅ [AGENT_SWITCH] Backend confirmed agent switch')
    addSystemMessage(`Successfully switched to ${data.room_type} agent`, 'success')
  }
}
```

**Console logs:**
```
📨 [DATA_RECEIVED] Message from backend: { topic: 'agent_switch', messagePreview: '{"type":"agent_switched"...' }
📨 [DATA_RECEIVED] Parsed JSON: { type: 'agent_switched', topic: 'agent_switch' }
✅ [AGENT_SWITCH] Backend confirmed agent switch
✅ [AGENT_SWITCH] Session ID: session_abc123
✅ [AGENT_SWITCH] Room Type: SEEDOIL
```

**Result:**
- System message appears: "Successfully switched to SEEDOIL agent"

---

### Step 8: Welcome Message Received
**Location:** `ChatPage.jsx` - handleTranscription

**What happens:**
```javascript
const handleTranscription = (transcriptions) => {
  transcriptions.forEach((transcription) => {
    const isAgent = transcription.participant?.identity?.includes('agent')
    
    if (transcription.final && transcription.text) {
      const messageText = transcription.text.trim()
      addMessage('agent', messageText)  // Add to chat
    }
  })
}
```

**Console logs:**
```
📝 [TRANSCRIPTION] Final message: {
  isAgent: true,
  messageLength: 45,
  preview: "Hello! Welcome to Seed Oil chat. How can I help..."
}
✅ [TRANSCRIPTION] Adding message to chat
```

**Result:**
- Welcome message appears in chat UI
- Audio plays (if audio track is subscribed)

---

### Step 9: User Can Now Chat

#### Option A: Text Input
**Location:** `ChatPage.jsx` - Input field

**What happens:**
```javascript
<input
  type="text"
  value={currentInput}
  onChange={(e) => setCurrentInput(e.target.value)}  // User types
  placeholder="Ask anything..."
  disabled={!existingRoom || !room}  // Enabled if room exists
  onKeyPress={(e) => {
    if (e.key === 'Enter') {
      sendTextMessage(currentInput)  // Send on Enter
    }
  }}
/>
```

**User types:** "Tell me about seed oils"
**User presses:** Enter

**Code executes:**
```javascript
const sendTextMessage = (text) => {
  if (!room || !text.trim()) return
  
  // Send via LiveKit text channel
  room.localParticipant.sendText(text.trim(), {
    topic: 'lk.chat'
  }).then(() => {
    addMessage('user', text)  // Add to chat UI
    setCurrentInput('')       // Clear input
  })
}
```

**Console logs:**
```
✅ Sent message: Tell me about seed oils
```

**Result:**
- Message appears in chat (right side, blue)
- Backend receives text via LiveKit
- Backend processes and responds

---

#### Option B: Voice Input
**Location:** `ChatPage.jsx` - Microphone button

**What happens:**
1. User clicks microphone button
2. `toggleMicrophone()` called
3. Microphone enabled: `room.localParticipant.setMicrophoneEnabled(true)`
4. User speaks
5. LiveKit captures audio
6. Backend receives audio
7. Backend transcribes and processes
8. Response comes back via transcription

**Console logs:**
```
🎤 Microphone enabled
📝 [TRANSCRIPTION] Final message: { isAgent: false, messageLength: 25, preview: "Tell me about seed oils" }
✅ [TRANSCRIPTION] Adding message to chat
```

---

## 📊 Complete Data Flow Diagram

```
User clicks "SeedOil"
    ↓
App.jsx: handleAgentSelect('SEEDOIL')
    ↓
App.jsx: setCurrentPage('chat')
    ↓
App.jsx: Renders <ChatPage existingRoom={livekitRoom} agentType="SEEDOIL" />
    ↓
ChatPage.jsx: Component function called
    ↓
ChatPage.jsx: Effect 1 - Sets up room state (setIsConnected(true))
    ↓
ChatPage.jsx: Effect 2 - Registers event listeners
    ↓
ChatPage.jsx: Effect 3 - Calls switchToAgent()
    ↓
ChatPage.jsx: switchToAgent() creates JSON
    ↓
ChatPage.jsx: publishData() sends JSON via WebRTC
    ↓
Backend: Receives JSON, switches agent
    ↓
Backend: Sends confirmation JSON back
    ↓
ChatPage.jsx: handleDataReceived() receives confirmation
    ↓
ChatPage.jsx: Shows "Successfully switched" message
    ↓
Backend: Sends welcome message via transcription
    ↓
ChatPage.jsx: handleTranscription() receives welcome
    ↓
ChatPage.jsx: addMessage('agent', welcomeText)
    ↓
UI: Welcome message appears in chat
    ↓
User: Can now type or speak
    ↓
User types: "Tell me about seed oils"
    ↓
ChatPage.jsx: sendTextMessage() called
    ↓
ChatPage.jsx: room.localParticipant.sendText() sends to backend
    ↓
Backend: Processes message, generates response
    ↓
Backend: Sends response via transcription
    ↓
ChatPage.jsx: handleTranscription() receives response
    ↓
UI: Response appears in chat
```

---

## 🔍 Key Points

### 1. Room Object Flow
- **App.jsx** has `livekitRoom` state (from ConnectionPage)
- **App.jsx** passes it as `existingRoom` prop to ChatPage
- **ChatPage** receives it and stores in `room` state
- **ChatPage** uses `room` for all LiveKit operations

### 2. Agent Switch JSON
- **Sent when:** Agent changes or page loads
- **Format:** `{ "msg": "switch to seedoil", "type": "agent_switch", "is_need_welcome_message": true }`
- **Method:** `room.localParticipant.publishData(data, { reliable: true })`
- **Topic:** None (backend accepts from any topic)

### 3. Event Listeners
- **DataReceived:** Receives JSON messages (agent switch confirmation, etc.)
- **TranscriptionReceived:** Receives voice transcriptions (user & agent speech)
- **TrackSubscribed:** Receives audio tracks (agent voice)
- **ParticipantConnected:** New participants joining

### 4. Chat Input
- **Enabled when:** `existingRoom && room` (both must exist)
- **Text input:** User types, presses Enter, `sendTextMessage()` called
- **Voice input:** User clicks mic, speaks, transcription received

### 5. Message Flow
- **User → Backend:** `room.localParticipant.sendText(text, { topic: 'lk.chat' })`
- **Backend → User:** Via `TranscriptionReceived` event (voice) or `DataReceived` (JSON)

---

## 🐛 Common Issues & Solutions

### Issue: "No room provided" Error
**Symptom:** Red error banner appears
**Cause:** `existingRoom` prop is null/undefined
**Solution:** Check App.jsx - is `livekitRoom` state set? Is it passed correctly?

### Issue: Input is Disabled
**Symptom:** Can't type in chat box
**Cause:** `disabled={!existingRoom || !room}` - one of these is null
**Solution:** Check Effect 1 - is `setRoom(existingRoom)` being called?

### Issue: No Agent Switch JSON Sent
**Symptom:** Backend doesn't receive switch JSON
**Cause:** Effect 3 not running or `switchToAgent` failing
**Solution:** Check console logs - look for `🔄🔄🔄 [AGENT_SWITCH]` logs

### Issue: No Welcome Message
**Symptom:** Chat opens but no welcome message
**Cause:** Transcription not received or not processed
**Solution:** Check `handleTranscription` - is it registered? Check backend logs

---

## ✅ Success Indicators

When everything works, you should see:

1. **Console logs in order:**
   - `🚀🚀🚀 [CHAT] ========== ChatPage FUNCTION CALLED ==========`
   - `🔌 [CHAT] Setting up room state`
   - `🔊 [CHAT] Registering event listeners`
   - `🔄🔄🔄 [AGENT_SWITCH] ========== EFFECT 3 EXECUTING ==========`
   - `✅✅✅ [AGENT_SWITCH] ========== publishData() COMPLETED SUCCESSFULLY ==========`
   - `📨 [DATA_RECEIVED] Message from backend`
   - `✅ [AGENT_SWITCH] Backend confirmed agent switch`
   - `📝 [TRANSCRIPTION] Final message`
   - `✅ [TRANSCRIPTION] Adding message to chat`

2. **UI elements:**
   - No red error banner
   - Chat input is enabled (can type)
   - Microphone button is clickable
   - Welcome message appears
   - Can send messages and get responses

3. **Backend logs:**
   - Receives agent switch JSON
   - Sends confirmation JSON
   - Sends welcome message

---

## 📝 Summary

**Complete flow:**
1. User clicks agent → App.jsx navigates to chat
2. ChatPage receives room prop → Sets up state
3. Event listeners registered → Can receive messages
4. Agent switch JSON sent → Backend switches agent
5. Backend confirms → Shows success message
6. Welcome message received → Appears in chat
7. User can chat → Text or voice input works

**Key files:**
- `App.jsx` - Navigation and room management
- `ChatPage.jsx` - Chat UI and LiveKit integration
- Backend - Agent switching and message processing

**Key functions:**
- `handleAgentSelect()` - Navigation
- `switchToAgent()` - Send agent switch JSON
- `sendTextMessage()` - Send text to backend
- `handleTranscription()` - Receive voice messages
- `handleDataReceived()` - Receive JSON messages

