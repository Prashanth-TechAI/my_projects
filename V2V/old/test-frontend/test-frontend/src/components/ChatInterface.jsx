import { useEffect, useRef, useState } from 'react'
import { Room, RoomEvent, Track } from 'livekit-client'

function ChatInterface({ connectionDetails, onRoomReady, onRoomTypeChanged }) {
  const [room, setRoom] = useState(null)
  const [messages, setMessages] = useState([])
  const [isConnected, setIsConnected] = useState(false)
  const [transcriptionText, setTranscriptionText] = useState('')
  const [isMicEnabled, setIsMicEnabled] = useState(false)
  const [isAgentSpeaking, setIsAgentSpeaking] = useState(false)
  const messagesEndRef = useRef(null)
  const audioElementRef = useRef(null)

  useEffect(() => {
    if (!connectionDetails) return

    const livekitRoom = new Room()
    setRoom(livekitRoom)

    // Connect to room
    livekitRoom
      .connect(connectionDetails.serverUrl, connectionDetails.participantToken)
      .then(async () => {
        console.log('Connected to LiveKit room')
        setIsConnected(true)
        addSystemMessage('Connected to LiveKit room')
        
        // Enable microphone
        try {
          await livekitRoom.localParticipant.setMicrophoneEnabled(true)
          setIsMicEnabled(true)
          addSystemMessage('🎤 Microphone enabled - you can speak now')
          console.log('Microphone enabled successfully')
        } catch (micError) {
          console.error('Failed to enable microphone:', micError)
          addSystemMessage(`⚠️ Microphone error: ${micError.message}`, 'error')
        }
        
        // Notify parent component that room is ready
        if (onRoomReady) {
          onRoomReady(livekitRoom)
        }
      })
      .catch((error) => {
        console.error('Failed to connect:', error)
        addSystemMessage(`Connection error: ${error.message}`, 'error')
      })

    // Listen for data messages (session info, history, agent switch notifications)
    livekitRoom.on(RoomEvent.DataReceived, (payload, participant) => {
      const decoder = new TextDecoder()
      const message = decoder.decode(payload)
      console.log('Data received from agent:', message)
      
      try {
        const data = JSON.parse(message)
        
        // Handle different message types
        if (data.type === 'agent_switched') {
          addSystemMessage(`Agent switched to ${data.room_type} (Session: ${data.session_id})`)
          // Update parent component's roomType state
          if (onRoomTypeChanged) {
            onRoomTypeChanged(data.room_type)
          }
        } else if (data.type === 'session_revived') {
          addSystemMessage(`Session revived: ${data.message_count} messages loaded`)
        } else {
          // Generic data message
          addMessage('agent', data.text || data.msg || message, data)
        }
      } catch {
        addSystemMessage(`Raw data: ${message}`)
      }
    })

    // Listen for transcriptions (both user and agent speech)
    livekitRoom.on(RoomEvent.TranscriptionReceived, (transcriptions) => {
      transcriptions.forEach((transcription) => {
        console.log('Transcription:', transcription)
        
        // Determine if this is from the user or agent based on participant
        const isAgent = transcription.participant?.identity?.includes('agent') || 
                       transcription.participant?.identity?.includes('Assistant')
        
        const role = isAgent ? 'agent' : 'user'
        
        // Show interim transcription only for user (not agent)
        if (!transcription.final && !isAgent) {
          setTranscriptionText(transcription.text)
        } else if (transcription.final) {
          // Add final transcription as a message
          addMessage(role, transcription.text)
          if (!isAgent) {
            setTranscriptionText('')
          }
        }
      })
    })

    // Listen for agent state changes
    livekitRoom.on(RoomEvent.ParticipantConnected, (participant) => {
      console.log('Participant connected:', participant.identity)
      if (participant.identity.includes('agent')) {
        addSystemMessage(`Agent joined: ${participant.identity}`)
      }
    })

    livekitRoom.on(RoomEvent.ParticipantDisconnected, (participant) => {
      console.log('Participant disconnected:', participant.identity)
      if (participant.identity.includes('agent')) {
        addSystemMessage(`Agent left: ${participant.identity}`)
      }
    })
    
    // Listen for audio tracks (agent speaking)
    livekitRoom.on(RoomEvent.TrackPublished, (publication, participant) => {
      console.log('Track published:', publication.kind, 'from', participant.identity)
      if (publication.kind === 'audio' && participant.identity.includes('agent')) {
        console.log('🔊 Agent is speaking...')
      }
    })
    
    // Listen for track subscriptions (to play agent audio)
    livekitRoom.on(RoomEvent.TrackSubscribed, (track, publication, participant) => {
      console.log('Track subscribed:', track.kind, 'from', participant.identity)
      
      if (track.kind === Track.Kind.Audio) {
        // Attach audio track to audio element for playback
        const audioElement = track.attach()
        audioElement.play().catch(e => {
          console.error('Failed to play audio:', e)
          addSystemMessage('Click anywhere to enable audio playback', 'error')
        })
        audioElementRef.current = audioElement
        console.log('🔊 Audio track attached and playing')
        
        if (participant.identity.includes('agent')) {
          setIsAgentSpeaking(true)
          addSystemMessage('🔊 Agent is speaking...')
        }
      }
    })
    
    // Listen for track unsubscribed
    livekitRoom.on(RoomEvent.TrackUnsubscribed, (track, publication, participant) => {
      console.log('Track unsubscribed:', track.kind, 'from', participant.identity)
      if (track.kind === Track.Kind.Audio && participant.identity.includes('agent')) {
        setIsAgentSpeaking(false)
      }
    })

    return () => {
      livekitRoom.disconnect()
      setIsConnected(false)
    }
  }, [connectionDetails])

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const addMessage = (role, text, metadata = null) => {
    setMessages((prev) => [
      ...prev,
      {
        id: Date.now() + Math.random(),
        role,
        text,
        metadata,
        timestamp: new Date().toLocaleTimeString()
      }
    ])
  }

  const addSystemMessage = (text, type = 'info') => {
    setMessages((prev) => [
      ...prev,
      {
        id: Date.now() + Math.random(),
        role: 'system',
        text,
        type,
        timestamp: new Date().toLocaleTimeString()
      }
    ])
  }

  const sendTextMessage = (text) => {
    if (!room || !text.trim()) return
  
    // Use LiveKit's native sendText() method (same as LiveKit Playground and original app)
    // This automatically creates conversation items that the agent processes
    try {
      // Use sendText() method which automatically creates conversation items
      // The topic 'lk.chat' is the standard topic for chat messages
      room.localParticipant.sendText(text, {
        topic: 'lk.chat'  // Standard LiveKit chat topic
      }).then(() => {
        console.log('Sent chat message via LiveKit sendText:', text)
        addMessage('user', text)
      }).catch((error) => {
        console.error('Error sending chat message:', error)
        addSystemMessage(`Failed to send message: ${error.message}`, 'error')
      })
    } catch (error) {
      console.error('Error sending chat message:', error)
      addSystemMessage(`Failed to send message: ${error.message}`, 'error')
    }
  }
  
  const toggleMicrophone = async () => {
    if (!room) return
    
    try {
      const newState = !isMicEnabled
      await room.localParticipant.setMicrophoneEnabled(newState)
      setIsMicEnabled(newState)
      addSystemMessage(newState ? '🎤 Microphone enabled' : '🎤 Microphone disabled')
    } catch (error) {
      console.error('Error toggling microphone:', error)
      addSystemMessage(`Microphone error: ${error.message}`, 'error')
    }
  }

  return (
    <div style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
      <div style={{
        flex: 1,
        overflowY: 'auto',
        padding: '20px',
        display: 'flex',
        flexDirection: 'column',
        gap: '12px'
      }}>
        {messages.map((msg) => (
          <div
            key={msg.id}
            style={{
              alignSelf: msg.role === 'user' ? 'flex-end' : msg.role === 'system' ? 'center' : 'flex-start',
              maxWidth: msg.role === 'system' ? '100%' : '70%',
              padding: msg.role === 'system' ? '8px 12px' : '12px 16px',
              borderRadius: '8px',
              background: 
                msg.role === 'user' ? '#0066cc' : 
                msg.role === 'system' ? (msg.type === 'error' ? '#f8d7da' : '#e9ecef') : 
                '#f1f3f5',
              color: msg.role === 'user' ? 'white' : msg.type === 'error' ? '#721c24' : '#333',
              fontSize: msg.role === 'system' ? '12px' : '14px',
              fontStyle: msg.role === 'system' ? 'italic' : 'normal',
              wordWrap: 'break-word'
            }}
          >
            <div>{msg.text}</div>
            <div style={{
              fontSize: '11px',
              marginTop: '4px',
              opacity: 0.7
            }}>
              {msg.timestamp}
            </div>
            {msg.metadata && (
              <details style={{ marginTop: '8px', fontSize: '11px' }}>
                <summary>Metadata</summary>
                <pre style={{ marginTop: '4px', overflow: 'auto' }}>
                  {JSON.stringify(msg.metadata, null, 2)}
                </pre>
              </details>
            )}
          </div>
        ))}
        
        {transcriptionText && (
          <div style={{
            alignSelf: 'flex-end',
            maxWidth: '70%',
            padding: '12px 16px',
            borderRadius: '8px',
            background: '#cce5ff',
            color: '#004085',
            fontSize: '14px',
            fontStyle: 'italic'
          }}>
            {transcriptionText}...
          </div>
        )}
        
        <div ref={messagesEndRef} />
      </div>

      <div style={{
        padding: '20px',
        borderTop: '1px solid #dee2e6',
        background: 'white'
      }}>
        <form
          onSubmit={(e) => {
            e.preventDefault()
            const input = e.target.elements.message
            sendTextMessage(input.value)
            input.value = ''
          }}
          style={{ display: 'flex', gap: '10px' }}
        >
          <button
            type="button"
            onClick={toggleMicrophone}
            disabled={!isConnected}
            style={{ 
              padding: '12px 16px',
              background: isMicEnabled ? '#28a745' : '#dc3545',
              fontSize: '18px'
            }}
            title={isMicEnabled ? 'Disable microphone' : 'Enable microphone'}
          >
            {isMicEnabled ? '🎤' : '🔇'}
          </button>
          <input
            name="message"
            type="text"
            placeholder="Type a message..."
            disabled={!isConnected}
            style={{
              flex: 1,
              padding: '12px',
              border: '1px solid #ddd',
              borderRadius: '4px',
              fontSize: '14px'
            }}
          />
          <button
            type="submit"
            disabled={!isConnected}
            style={{ padding: '12px 24px' }}
          >
            Send
          </button>
        </form>
        <div style={{ 
          marginTop: '10px', 
          fontSize: '11px', 
          color: '#666',
          textAlign: 'center',
          lineHeight: '1.4'
        }}>
          {isConnected ? (
            <>
              <div style={{ 
                display: 'flex', 
                alignItems: 'center', 
                justifyContent: 'center', 
                gap: '15px',
                marginBottom: '5px'
              }}>
                <span style={{ 
                  color: isMicEnabled ? '#28a745' : '#dc3545',
                  fontWeight: 'bold'
                }}>
                  {isMicEnabled ? '🎤 Mic ON' : '🎤 Mic OFF'}
                </span>
                {isAgentSpeaking && (
                  <span style={{ 
                    color: '#0066cc',
                    fontWeight: 'bold',
                    animation: 'pulse 1.5s infinite'
                  }}>
                    🔊 Agent Speaking...
                  </span>
                )}
              </div>
              <div style={{ fontSize: '10px', color: '#999' }}>
                Speak into your microphone or type messages below
              </div>
            </>
          ) : (
            'Connecting to voice chat...'
          )}
        </div>
      </div>
    </div>
  )
}

export default ChatInterface

