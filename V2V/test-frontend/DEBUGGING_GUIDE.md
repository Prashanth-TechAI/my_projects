# Debugging Guide - ChatPage Not Working

## Quick Diagnostic Steps

### Step 1: Check Browser Console
Open browser console (F12) and look for these logs when you click an agent:

**Expected logs (in order):**
```
🎨🎨🎨 [APP] ========== RENDERING CHAT PAGE ==========
🚀🚀🚀 [CHAT] ========== ChatPage FUNCTION CALLED ==========
🔌 [CHAT] Setting up room state
🔊 [CHAT] Registering event listeners
🔄🔄🔄 [AGENT_SWITCH] ========== EFFECT 3 EXECUTING ==========
🔄 [AGENT_SWITCH] Sending switch to: PAX
📤 [AGENT_SWITCH] ========== ABOUT TO CALL publishData ==========
✅✅✅ [AGENT_SWITCH] ========== publishData() COMPLETED SUCCESSFULLY ==========
```

### Step 2: Check for Errors
Look for **RED errors** in console:
- `❌❌❌ [CHAT] CRITICAL: existingRoom is missing!`
- `❌❌❌ [AGENT_SWITCH] Room is null/undefined!`
- `❌❌❌ [AGENT_SWITCH] Local participant is null/undefined!`

### Step 3: Check Visual Error Banner
If you see a **RED banner** at the top of the chat page saying:
> ❌ CRITICAL ERROR: No room provided to ChatPage!

This means `existingRoom` prop is not being passed from App.jsx.

## Common Issues & Fixes

### Issue 1: No Console Logs at All
**Symptom:** No logs appear when clicking agent
**Cause:** Component isn't rendering
**Fix:** Check App.jsx - is `currentPage === 'chat'` being set?

### Issue 2: "existingRoom is missing" Error
**Symptom:** Red error in console + red banner on page
**Cause:** `livekitRoom` is null in App.jsx
**Fix:** 
1. Check if connection was successful
2. Check if `handleConnectionSuccess` was called
3. Check if `livekitRoom` state is set in App.jsx

### Issue 3: "Local participant is null/undefined"
**Symptom:** Agent switch logs appear but fail
**Cause:** Room exists but not fully connected
**Fix:**
1. Wait a few seconds after connection
2. Check room state: `room.state === 'connected'`
3. Check connection state: `room.connectionState === 'connected'`

### Issue 4: No JSON Sent to Backend
**Symptom:** All logs appear but backend doesn't receive JSON
**Cause:** `publishData` is failing silently
**Fix:**
1. Check for errors in console after `publishData` call
2. Verify room is connected: `room.state === 'connected'`
3. Check network tab for WebRTC data channel errors

## Manual Diagnostic Commands

Run these in browser console (F12) to check state:

```javascript
// 1. Check if ChatPage is rendering
console.log('Current page:', document.querySelector('[data-testid="chat-page"]') ? 'ChatPage rendered' : 'ChatPage NOT rendered')

// 2. Check App.jsx state (if accessible)
// Open React DevTools and check App component state:
// - currentPage should be 'chat'
// - selectedAgent should be 'PAX' (or other agent)
// - livekitRoom should be a Room object (not null)

// 3. Check if room exists in ChatPage
// In React DevTools, find ChatPage component and check:
// - existingRoom prop should be a Room object
// - agentType prop should be 'PAX' (or other agent)

// 4. Manual agent switch test (if room exists)
const room = window.room || document.querySelector('[data-room]')?.__reactInternalInstance
if (room) {
  const payload = { msg: "switch to pax", type: "agent_switch", is_need_welcome_message: true }
  const encoder = new TextEncoder()
  const data = encoder.encode(JSON.stringify(payload))
  room.localParticipant.publishData(data, { reliable: true })
    .then(() => console.log('✅ Manual switch sent!'))
    .catch(err => console.error('❌ Manual switch failed:', err))
} else {
  console.error('❌ No room found!')
}
```

## What to Check in App.jsx

1. **Is `livekitRoom` being set?**
   ```javascript
   // In App.jsx, check:
   console.log('livekitRoom state:', livekitRoom)
   ```

2. **Is `handleConnectionSuccess` being called?**
   ```javascript
   // In ConnectionPage, after connection:
   onConnectionSuccess(connectionDetails, baseUrl, room)
   ```

3. **Is `currentPage` being set to 'chat'?**
   ```javascript
   // In handleAgentSelect:
   setCurrentPage('chat')
   ```

4. **Is ChatPage being rendered?**
   ```javascript
   // In App.jsx render:
   {currentPage === 'chat' && connectionDetails && selectedAgent && livekitRoom ? (
     <ChatPage existingRoom={livekitRoom} ... />
   ) : (
     <div>Error: Missing requirements</div>
   )}
   ```

## Expected Flow

1. User clicks "PAX" button
2. `handleAgentSelect('PAX')` called in App.jsx
3. `setSelectedAgent('PAX')` and `setCurrentPage('chat')` called
4. App.jsx renders ChatPage with `existingRoom={livekitRoom}`
5. ChatPage component function called
6. useEffect runs:
   - Effect 1: Sets up room state
   - Effect 2: Registers event listeners
   - Effect 3: Sends agent switch JSON
7. Agent switch JSON sent via `publishData`
8. Backend receives JSON and responds
9. Welcome message appears in chat

## If Nothing Works

1. **Check browser console for ANY errors** (red text)
2. **Check React DevTools** - is ChatPage component in the tree?
3. **Check Network tab** - are WebRTC connections active?
4. **Check if connection was successful** - did you see "Connected" message?
5. **Try refreshing the page** and connecting again
6. **Check if FloatingPaxAgent works** - if it does, compare the code

## Report Back

When reporting the issue, provide:
1. **Screenshot of browser console** (all logs)
2. **Screenshot of the page** (showing error banner if any)
3. **Which agent you clicked** (PAX, SeedOil, etc.)
4. **What you see** (blank page? error message? nothing?)
5. **First console log you see** (copy the first log that appears)

This will help identify exactly where the flow is breaking.

