# Testing Checklist for ChatPage Fix

## Quick Test (2 minutes)

### Test 1: PAX Agent Chat
- [ ] Click "PAX" or "Continue" button
- [ ] Page navigates to chat interface
- [ ] See "Successfully switched to PAX agent" message
- [ ] Hear/see welcome message from agent
- [ ] Speak "Hello" into microphone
- [ ] See your transcribed message appear
- [ ] Get agent response (text + audio)

**Expected Console Logs:**
```
🔌 [CHAT] Setting up room state
🔊 [CHAT] Registering event listeners
✅ [CHAT] Event listeners registered
🔄 [AGENT_SWITCH] Sending switch to: PAX
✅✅✅ [AGENT_SWITCH] publishData() COMPLETED SUCCESSFULLY
📨 [DATA_RECEIVED] Message from backend
✅ [AGENT_SWITCH] Backend confirmed agent switch
📝 [TRANSCRIPTION] Final message
✅ [TRANSCRIPTION] Adding message to chat
```

### Test 2: SeedOil Agent Chat
- [ ] Click "SeedOil" button from home
- [ ] Page navigates to SeedOil chat
- [ ] See "Successfully switched to SEEDOIL agent" message
- [ ] Get SeedOil welcome message
- [ ] Chat works (speak and get responses)

### Test 3: Agent Switching
- [ ] Start in PAX chat (working)
- [ ] Go back to home
- [ ] Click "SeedOil"
- [ ] Chat switches to SeedOil immediately
- [ ] Chat works in SeedOil
- [ ] Go back to home
- [ ] Click "PAX" again
- [ ] Chat switches back to PAX
- [ ] Chat still works

**Success Criteria:** Chat works immediately after every agent switch, no delays or blank pages.

## Detailed Test (5 minutes)

### Test 4: All Agents
- [ ] PAX agent works
- [ ] SeedOil agent works
- [ ] Snapshot agent works
- [ ] TrueHealthAge agent works
- [ ] StrideStrong agent works

### Test 5: Chat Features
- [ ] Voice input (microphone capture)
- [ ] Voice transcription (see your words)
- [ ] Agent audio playback (hear responses)
- [ ] Agent speaking indicator (visual feedback)
- [ ] Text input (type and send)
- [ ] Microphone toggle (mute/unmute)
- [ ] Chat history persists when switching agents

### Test 6: Floating PAX
- [ ] Navigate to any agent (e.g., SeedOil)
- [ ] Floating PAX button appears
- [ ] Click floating PAX button
- [ ] Floating chat opens
- [ ] Can chat with PAX in floating mode
- [ ] Close floating PAX
- [ ] Returns to previous agent
- [ ] Previous agent chat still works

### Test 7: Navigation
- [ ] Automatic navigation from voice commands works
- [ ] "Navigate to seed oil" → goes to SeedOil
- [ ] "Navigate to stride" → goes to StrideStrong
- [ ] "Start running session" → goes to Stride goal setup
- [ ] Navigation messages appear in chat

## Edge Cases

### Test 8: Rapid Agent Switching
- [ ] Quickly switch between PAX → SeedOil → PAX → SeedOil
- [ ] No errors in console
- [ ] Chat works after rapid switching
- [ ] No duplicate welcome messages

### Test 9: Audio Autoplay
- [ ] First time opening chat, may need to click to enable audio
- [ ] See "🔊 Click anywhere to enable audio" message if needed
- [ ] After clicking, audio plays automatically
- [ ] Audio continues to work after first click

### Test 10: Room Reconnection
- [ ] Start in PAX chat
- [ ] Disconnect internet briefly
- [ ] Reconnect internet
- [ ] Chat should reconnect
- [ ] Chat functionality resumes

## What to Look For

### ✅ Good Signs
- Console logs appear in order (setup → register → switch → confirm)
- No errors in console (red text)
- Smooth navigation between agents
- Chat responds quickly (< 2 seconds)
- Audio plays clearly
- Messages appear immediately

### ❌ Bad Signs (Report These!)
- Blank chat page
- No console logs after clicking agent
- Errors in console (red text)
- "Cannot read property of undefined" errors
- Agent switch JSON never sent (no 📤 logs)
- No welcome message after switching
- Chat doesn't respond to voice/text
- Audio doesn't play

## Debugging Commands

If something doesn't work, check these in browser console:

```javascript
// Check if room is connected
window.room

// Check current agent
document.querySelector('[data-agent]')?.dataset?.agent

// Check event listeners (should see DataReceived, TranscriptionReceived, etc.)
window.room?._events

// Manual agent switch test
const payload = { msg: "switch to pax", type: "agent_switch", is_need_welcome_message: true }
const encoder = new TextEncoder()
const data = encoder.encode(JSON.stringify(payload))
await window.room.localParticipant.publishData(data, { reliable: true })
console.log('Manual switch sent!')
```

## Expected Behavior After Fix

| Action | Before Fix | After Fix |
|--------|-----------|-----------|
| Click agent | Blank page, no chat | Chat opens immediately ✅ |
| Speak to agent | No transcription | Transcription appears ✅ |
| Agent response | No audio/text | Audio plays + text appears ✅ |
| Switch agents | May not work | Always works ✅ |
| Event listeners | Not registered | Always registered ✅ |
| Console logs | Few or none | Complete flow visible ✅ |

## Report Issues

If you find any issues, provide:
1. Which test failed
2. Console logs (copy all text)
3. Screenshot of the page
4. Steps to reproduce

## Success! 🎉

If all tests pass:
- ✅ ChatPage is working correctly
- ✅ Agent switching is reliable
- ✅ Chat functionality is stable
- ✅ Event listeners are properly set up
- ✅ Audio playback works
- ✅ Voice transcription works

You can now use the app normally!

