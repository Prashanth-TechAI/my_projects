import { useEffect, useRef, useState, useCallback } from 'react'
import { RoomEvent, Track } from 'livekit-client'

function FloatingPaxAgent({ room, connectionDetails }) {
  const [isOpen, setIsOpen] = useState(false)
  const [isMicEnabled, setIsMicEnabled] = useState(false)
  const [isAgentSpeaking, setIsAgentSpeaking] = useState(false)
  const [transcriptionText, setTranscriptionText] = useState('')
  const [currentEmotion, setCurrentEmotion] = useState('Neutral')
  const [messages, setMessages] = useState([]) // Add messages state
  const [currentInput, setCurrentInput] = useState('') // Add input state
  const messagesEndRef = useRef(null) // For auto-scroll
  
  const audioElementRef = useRef(null)
  const eventListenersRegisteredRef = useRef(false)
  const audioPlayingRef = useRef(false)
  const processedWelcomeMessagesRef = useRef(new Set())
  const lastSwitchedAgentRef = useRef(null) // Track last switched agent

  // Emotion to emoji mapping
  const EMOTION_EMOJIS = {
    'Happy': '😊',
    'Sad': '😢',
    'Angry': '😠',
    'Surprised': '😲',
    'Neutral': '😐',
    'Excited': '🤩',
    'Concerned': '😟',
    'Calm': '😌',
    'Friendly': '😄',
    'Empathetic': '🤗',
    'Default': '💙'
  }

  const getAgentIcon = () => {
    const emotionEmoji = EMOTION_EMOJIS[currentEmotion] || EMOTION_EMOJIS['Default'] || '💙'
    return emotionEmoji
  }

  // Add message handler
  const addMessage = useCallback((role, text, metadata = null) => {
    setMessages(prev => {
      const isDuplicate = prev.some(msg => 
        msg.role === role && 
        msg.text === text && 
        Date.now() - new Date(msg.timestamp).getTime() < 5000
      )
      
      if (isDuplicate) {
        return prev
      }
      
      const newMessage = {
        id: Date.now() + Math.random(),
        role,
        text: String(text || '').trim(),
        metadata,
        timestamp: new Date().toLocaleTimeString()
      }
      return [...prev, newMessage]
    })
  }, [])

  // Detect stride/running keywords
  const detectStrideIntent = useCallback((text) => {
    const strideKeywords = [
      'stride', 'running', 'run', 'jog', 'jogging', 'fitness', 'workout', 
      'exercise', 'diet', 'diet plan', 'nutrition', 'pace', 'distance', 
      'steps', 'calories', 'coaching', 'coach', 'training', 'marathon'
    ]
    const lowerText = text.toLowerCase()
    return strideKeywords.some(keyword => lowerText.includes(keyword))
  }, [])

  // Switch to agent (PAX or StrideStrong based on intent)
  const switchToAgent = useCallback(async (agentType) => {
    if (lastSwitchedAgentRef.current === agentType) {
      return
    }
    
    lastSwitchedAgentRef.current = agentType
    
    try {
      let switchMessage = ''
      if (agentType === 'STRIDESTRONG') {
        switchMessage = 'switch to stride_strong'
      } else {
        switchMessage = 'switch to pax'
      }
      
      const payload = {
        msg: switchMessage,
        type: "agent_switch",
        is_need_welcome_message: false  // Changed from true to false - continue conversation
      }
      
      const encoder = new TextEncoder()
      const data = encoder.encode(JSON.stringify(payload))
      await room.localParticipant.publishData(data, { reliable: true })
      
      console.log(`✅ Switched to ${agentType} agent (Floating PAX)`)
    } catch (error) {
      console.error(`❌ Error switching to ${agentType}:`, error)
    }
  }, [room])

  // Send text message
  const sendTextMessage = useCallback((text) => {
    if (!room || !text || !text.trim()) return
  
    // Detect stride intent and switch agent if needed
    if (detectStrideIntent(text)) {
      console.log('🏃 Stride intent detected, switching to StrideStrong')
      switchToAgent('STRIDESTRONG')
    } else if (lastSwitchedAgentRef.current !== 'PAX') {
      // Switch back to PAX if not already
      switchToAgent('PAX')
    }
  
    try {
      room.localParticipant.sendText(text.trim(), {
        topic: 'lk.chat'
      }).then(() => {
        console.log('✅ Sent message:', text)
        addMessage('user', text)
        setCurrentInput('')
      }).catch((error) => {
        console.error('❌ Error sending message:', error)
      })
    } catch (error) {
      console.error('❌ Error sending message:', error)
    }
  }, [room, addMessage, detectStrideIntent, switchToAgent])

  // Handle form submit
  const handleSubmit = useCallback((e) => {
    e.preventDefault()
    if (currentInput.trim()) {
      sendTextMessage(currentInput)
    }
  }, [currentInput, sendTextMessage])

  // Auto-scroll to bottom - IMPROVED VERSION
  useEffect(() => {
    if (messagesEndRef.current && isOpen) {
      // Use setTimeout to ensure DOM is updated
      setTimeout(() => {
        messagesEndRef.current?.scrollIntoView({ 
          behavior: 'smooth',
          block: 'end'
        })
      }, 100)
    }
  }, [messages, transcriptionText, isOpen])

  // Also scroll when panel opens
  useEffect(() => {
    if (isOpen && messagesEndRef.current) {
      setTimeout(() => {
        messagesEndRef.current?.scrollIntoView({ 
          behavior: 'smooth',
          block: 'end'
        })
      }, 300)
    }
  }, [isOpen])

  // Setup LiveKit event listeners
  useEffect(() => {
    if (!room || eventListenersRegisteredRef.current) {
      return
    }

    // Transcription handler - add messages
    const handleTranscription = (transcriptions) => {
      transcriptions.forEach((transcription) => {
        try {
          const isAgent = transcription.participant?.identity?.includes('agent') || 
                         transcription.participant?.identity?.includes('Assistant')
          
          const role = isAgent ? 'agent' : 'user'
          
          if (!transcription.final && !isAgent) {
            setTranscriptionText(transcription.text || '')
          } else if (transcription.final && transcription.text) {
            const messageText = transcription.text.trim()
            if (isAgent && messageText.length > 50) {
              const messageKey = messageText.substring(0, 100)
              if (processedWelcomeMessagesRef.current.has(messageKey)) {
                return
              }
              processedWelcomeMessagesRef.current.add(messageKey)
              setTimeout(() => {
                processedWelcomeMessagesRef.current.delete(messageKey)
              }, 10000)
            }
            
            addMessage(role, messageText)
            if (!isAgent) {
              setTranscriptionText('')
            }
          }
        } catch (error) {
          console.error('❌ Error handling transcription:', error)
        }
      })
    }

    // Track subscribed handler (keep existing code)
    const handleTrackSubscribed = (track, publication, participant) => {
      try {
        if (track.kind === Track.Kind.Audio) {
          // ... existing code ...
          if (audioElementRef.current) {
            try {
              if (audioElementRef.current.pause) {
                audioElementRef.current.pause()
              }
              audioElementRef.current = null
            } catch (e) {
              console.warn('⚠️ Error cleaning up old audio element:', e)
            }
          }
          
          const audioElement = track.attach()
          
          const updatePlayingState = () => {
            if (audioElement && !audioElement.paused && !audioElement.ended && audioElement.currentTime > 0) {
              audioPlayingRef.current = true
              if (participant.identity.includes('agent')) {
                setIsAgentSpeaking(true)
              }
            } else {
              audioPlayingRef.current = false
              if (participant.identity.includes('agent')) {
                setIsAgentSpeaking(false)
              }
            }
          }
          
          audioElement.addEventListener('play', () => {
            audioPlayingRef.current = true
            if (participant.identity.includes('agent')) {
              setIsAgentSpeaking(true)
            }
          })
          
          audioElement.addEventListener('pause', () => {
            audioPlayingRef.current = false
            if (participant.identity.includes('agent')) {
              setIsAgentSpeaking(false)
            }
          })
          
          audioElement.addEventListener('ended', () => {
            audioPlayingRef.current = false
            if (participant.identity.includes('agent')) {
              setIsAgentSpeaking(false)
            }
          })
          
          audioElement.play().then(() => {
            audioPlayingRef.current = true
            if (participant.identity.includes('agent')) {
              setIsAgentSpeaking(true)
            }
          }).catch(e => {
            console.error('❌ Failed to play audio:', e)
            audioPlayingRef.current = false
            setIsAgentSpeaking(false)
            
            const enableAudio = () => {
              audioElement.play().then(() => {
                audioPlayingRef.current = true
                if (participant.identity.includes('agent')) {
                  setIsAgentSpeaking(true)
                }
              }).catch(err => {
                console.error('❌ Failed to play audio after interaction:', err)
                audioPlayingRef.current = false
                setIsAgentSpeaking(false)
              })
              document.removeEventListener('click', enableAudio)
              document.removeEventListener('touchstart', enableAudio)
            }
            document.addEventListener('click', enableAudio, { once: true })
            document.addEventListener('touchstart', enableAudio, { once: true })
          })
          
          audioElementRef.current = audioElement
          
          if (participant.identity.includes('agent')) {
            console.log('🔊 Agent audio track attached (Floating PAX)')
          }
        }
      } catch (error) {
        console.error('❌ Error handling track subscription:', error)
      }
    }

    // Track unsubscribed handler (keep existing code)
    const handleTrackUnsubscribed = (track, publication, participant) => {
      try {
        if (track.kind === Track.Kind.Audio && participant.identity.includes('agent')) {
          console.log('🔇 Audio track unsubscribed (Floating PAX):', {
            participant: participant.identity,
            trackId: track.sid
          })
          audioPlayingRef.current = false
          setIsAgentSpeaking(false)
          
          if (audioElementRef.current) {
            try {
              track.detach(audioElementRef.current)
              audioElementRef.current = null
            } catch (e) {
              console.warn('⚠️ Error detaching audio element:', e)
              audioElementRef.current = null
            }
          }
        }
      } catch (error) {
        console.error('❌ Error handling track unsubscription:', error)
      }
    }

    // Data received handler - handle agent messages
    const handleDataReceived = (payload, participant, topic) => {
      try {
        const decoder = new TextDecoder()
        const message = decoder.decode(payload)
        
        try {
          const data = JSON.parse(message)
          
          // Handle emotion updates
          if (topic === 'additional_data') {
            if (data.emotion) {
              setCurrentEmotion(data.emotion)
              console.log('😊 Agent emotion updated (Floating PAX):', data.emotion)
            }
            return
          }
          
          // Handle agent switched
          if (data.type === 'agent_switched') {
            return
          }
          
          // Handle structured messages
          if (data.type === 'message' || data.type === 'question') {
            const messageText = data.message || data.questionText || data.text || ''
            if (messageText && typeof messageText === 'string') {
              addMessage('agent', messageText, data)
            }
            return
          }
          
          // Handle generic text messages
          const messageText = data.text || data.msg || data.message || ''
          if (messageText && typeof messageText === 'string' && !messageText.includes('{') && !messageText.includes('[')) {
            addMessage('agent', messageText, data)
          }
        } catch (parseError) {
          // Not JSON, ignore
        }
      } catch (error) {
        console.error('❌ Error handling data:', error)
      }
    }

    // Register event listeners
    room.on(RoomEvent.DataReceived, handleDataReceived)
    room.on(RoomEvent.TranscriptionReceived, handleTranscription)
    room.on(RoomEvent.TrackSubscribed, handleTrackSubscribed)
    room.on(RoomEvent.TrackUnsubscribed, handleTrackUnsubscribed)
    
    // Subscribe to existing remote participant tracks
    room.remoteParticipants.forEach((participant) => {
      console.log('👤 Checking remote participant (Floating PAX):', participant.identity)
      participant.audioTrackPublications.forEach((publication) => {
        if (!publication.isSubscribed) {
          console.log('🔊 Subscribing to existing audio track (Floating PAX):', publication.trackSid)
          publication.setSubscribed(true)
        } else if (publication.track) {
          console.log('🔊 Found already-subscribed audio track, attaching (Floating PAX):', publication.trackSid)
          handleTrackSubscribed(publication.track, publication, participant)
        }
      })
    })
    
    // Listen for new participants joining
    room.on(RoomEvent.ParticipantConnected, (participant) => {
      console.log('👤 Participant connected (Floating PAX):', participant.identity)
      participant.audioTrackPublications.forEach((publication) => {
        if (!publication.isSubscribed && publication.kind === 'audio') {
          console.log('🔊 Subscribing to new participant audio track (Floating PAX):', publication.trackSid)
          publication.setSubscribed(true)
        }
      })
    })
    
    eventListenersRegisteredRef.current = true
    console.log('✅ Event listeners registered (Floating PAX)')

    // Check microphone status
    try {
      const micEnabled = room.localParticipant.isMicrophoneEnabled
      setIsMicEnabled(micEnabled || false)
    } catch (e) {
      console.warn('⚠️ Could not check mic status:', e)
      setIsMicEnabled(false)
    }

    // Cleanup
    return () => {
      if (audioElementRef.current) {
        try {
          if (audioElementRef.current.pause) {
            audioElementRef.current.pause()
          }
          audioElementRef.current = null
        } catch (e) {
          console.warn('⚠️ Error cleaning up audio element:', e)
        }
      }
    }
  }, [room, addMessage])

  // Enable microphone (push-to-talk)
  const enableMicrophone = useCallback(async () => {
    if (!room || isMicEnabled) return
    
    try {
      await room.localParticipant.setMicrophoneEnabled(true)
      setIsMicEnabled(true)
      console.log('🎤 Microphone enabled (push-to-talk)')
    } catch (error) {
      console.error('❌ Error enabling microphone:', error)
    }
  }, [room, isMicEnabled])

  // Disable microphone (release)
  const disableMicrophone = useCallback(async () => {
    if (!room || !isMicEnabled) return
    
    try {
      await room.localParticipant.setMicrophoneEnabled(false)
      setIsMicEnabled(false)
      console.log('🔇 Microphone disabled (released)')
    } catch (error) {
      console.error('❌ Error disabling microphone:', error)
    }
  }, [room, isMicEnabled])

  // Toggle microphone (click to toggle)
  const toggleMicrophone = useCallback(async () => {
    if (!room) return
    
    try {
      const newState = !isMicEnabled
      await room.localParticipant.setMicrophoneEnabled(newState)
      setIsMicEnabled(newState)
      console.log(`🎤 Microphone ${newState ? 'enabled' : 'disabled'} (toggle)`)
    } catch (error) {
      console.error('❌ Error toggling microphone:', error)
    }
  }, [room, isMicEnabled])

  // Handle mouse/touch down (start recording)
  const handleMicPress = useCallback((e) => {
    e.preventDefault()
    enableMicrophone()
  }, [enableMicrophone])

  // Handle mouse/touch up (stop recording)
  const handleMicRelease = useCallback((e) => {
    e.preventDefault()
    disableMicrophone()
  }, [disableMicrophone])

  // Open floating agent - switch to PAX initially
  const handleOpen = useCallback(() => {
    setIsOpen(true)
    switchToAgent('PAX')
  }, [switchToAgent])

  return (
    <>
      {/* Floating Button */}
      {!isOpen && (
        <button 
          className="floating-pax-button"
          onClick={handleOpen}
          aria-label="Open Floating PAX Agent"
          title="Click to talk with Floating PAX Agent"
        >
          <div className="floating-pax-logo">
            <svg width="40" height="40" viewBox="0 0 100 100" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path d="M50 15C50 15 20 30 20 55C20 75 35 90 50 95C65 90 80 75 80 55C80 30 50 15 50 15Z" fill="#00A8E8"/>
              <circle cx="38" cy="45" r="8" fill="white"/>
              <circle cx="62" cy="45" r="8" fill="white"/>
              <circle cx="38" cy="45" r="4" fill="#1A1A1A"/>
              <circle cx="62" cy="45" r="4" fill="#1A1A1A"/>
              <ellipse cx="50" cy="55" rx="3" ry="4" fill="#FF6B35"/>
              <path d="M35 65C35 65 42 72 50 72C58 72 65 65 65 65" stroke="white" strokeWidth="3" strokeLinecap="round"/>
            </svg>
          </div>
          {isAgentSpeaking && audioPlayingRef.current && (
            <span className="floating-pax-pulse"></span>
          )}
        </button>
      )}

      {/* Floating Panel with Chat */}
      {isOpen && (
        <div className="floating-pax-panel">
          <div className="floating-pax-header">
            <div className="floating-pax-title">
              <div className="floating-pax-logo-small">
                <svg width="24" height="24" viewBox="0 0 100 100" fill="none" xmlns="http://www.w3.org/2000/svg">
                  <path d="M50 15C50 15 20 30 20 55C20 75 35 90 50 95C65 90 80 75 80 55C80 30 50 15 50 15Z" fill="white"/>
                  <circle cx="38" cy="45" r="8" fill="#00A8E8"/>
                  <circle cx="62" cy="45" r="8" fill="#00A8E8"/>
                  <circle cx="38" cy="45" r="4" fill="#1A1A1A"/>
                  <circle cx="62" cy="45" r="4" fill="#1A1A1A"/>
                  <ellipse cx="50" cy="55" rx="3" ry="4" fill="#FF6B35"/>
                  <path d="M35 65C35 65 42 72 50 72C58 72 65 65 65 65" stroke="#00A8E8" strokeWidth="3" strokeLinecap="round"/>
                </svg>
              </div>
              Floating PAX Agent
            </div>
            <button 
              className="floating-pax-close"
              onClick={() => setIsOpen(false)}
              aria-label="Close Floating PAX Agent"
            >
              ×
            </button>
          </div>
          
          {/* Chat Messages Area */}
          <div className="floating-pax-messages">
            {messages.map((msg) => {
              if (msg.role === 'system') {
                return (
                  <div key={msg.id} className="floating-pax-system-message">
                    {msg.text}
                  </div>
                )
              }
              
              if (msg.role === 'agent') {
                return (
                  <div key={msg.id} className="floating-pax-message agent">
                    <div className="floating-pax-message-avatar">
                      <svg width="24" height="24" viewBox="0 0 100 100" fill="none" xmlns="http://www.w3.org/2000/svg">
                        <path d="M50 15C50 15 20 30 20 55C20 75 35 90 50 95C65 90 80 75 80 55C80 30 50 15 50 15Z" fill="#00A8E8"/>
                        <circle cx="38" cy="45" r="8" fill="white"/>
                        <circle cx="62" cy="45" r="8" fill="white"/>
                        <circle cx="38" cy="45" r="4" fill="#1A1A1A"/>
                        <circle cx="62" cy="45" r="4" fill="#1A1A1A"/>
                        <ellipse cx="50" cy="55" rx="3" ry="4" fill="#FF6B35"/>
                        <path d="M35 65C35 65 42 72 50 72C58 72 65 65 65 65" stroke="white" strokeWidth="3" strokeLinecap="round"/>
                      </svg>
                    </div>
                    <div className="floating-pax-message-bubble agent-bubble">{msg.text}</div>
                  </div>
                )
              }
              
              return (
                <div key={msg.id} className="floating-pax-message user">
                  <div className="floating-pax-message-bubble user-bubble">{msg.text}</div>
                  <div className="floating-pax-message-avatar">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                      <path d="M12 12C14.7614 12 17 9.76142 17 7C17 4.23858 14.7614 2 12 2C9.23858 2 7 4.23858 7 7C7 9.76142 9.23858 12 12 12Z" fill="#4A5568"/>
                      <path d="M12 14C7.58172 14 4 16.2386 4 19V22H20V19C20 16.2386 16.4183 14 12 14Z" fill="#4A5568"/>
                    </svg>
                  </div>
                </div>
              )
            })}
            
            {/* Transcription preview */}
            {transcriptionText && (
              <div className="floating-pax-message user">
                <div className="floating-pax-message-bubble user-bubble" style={{ opacity: 0.7, fontStyle: 'italic' }}>
                  {transcriptionText}...
                </div>
                <div className="floating-pax-message-avatar">
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                    <path d="M12 12C14.7614 12 17 9.76142 17 7C17 4.23858 14.7614 2 12 2C9.23858 2 7 4.23858 7 7C7 9.76142 9.23858 12 12 12Z" fill="#4A5568"/>
                    <path d="M12 14C7.58172 14 4 16.2386 4 19V22H20V19C20 16.2386 16.4183 14 12 14Z" fill="#4A5568"/>
                  </svg>
                </div>
              </div>
            )}
            
            {/* Typing indicator */}
            {isAgentSpeaking && audioPlayingRef.current && (
              <div className="floating-pax-message agent">
                <div className="floating-pax-message-avatar">
                  <svg width="24" height="24" viewBox="0 0 100 100" fill="none" xmlns="http://www.w3.org/2000/svg">
                    <path d="M50 15C50 15 20 30 20 55C20 75 35 90 50 95C65 90 80 75 80 55C80 30 50 15 50 15Z" fill="#00A8E8"/>
                    <circle cx="38" cy="45" r="8" fill="white"/>
                    <circle cx="62" cy="45" r="8" fill="white"/>
                    <circle cx="38" cy="45" r="4" fill="#1A1A1A"/>
                    <circle cx="62" cy="45" r="4" fill="#1A1A1A"/>
                    <ellipse cx="50" cy="55" rx="3" ry="4" fill="#FF6B35"/>
                    <path d="M35 65C35 65 42 72 50 72C58 72 65 65 65 65" stroke="white" strokeWidth="3" strokeLinecap="round"/>
                  </svg>
                </div>
                <div className="floating-pax-typing-indicator">
                  <span></span><span></span><span></span>
                </div>
              </div>
            )}
            
            <div ref={messagesEndRef} />
          </div>
          
          {/* Input Area */}
          <div className="floating-pax-input-area">
            <form onSubmit={handleSubmit} className="floating-pax-input-wrapper">
              <button
                type="button"
                onClick={toggleMicrophone}
                onMouseDown={handleMicPress}
                onMouseUp={handleMicRelease}
                onMouseLeave={handleMicRelease}
                onTouchStart={handleMicPress}
                onTouchEnd={handleMicRelease}
                className={`floating-pax-mic-button ${isMicEnabled ? 'enabled' : 'disabled'}`}
                title={isMicEnabled ? 'Release to stop recording' : 'Press and hold to speak, or click to toggle'}
              >
                {isMicEnabled ? '🎤' : '🔇'}
              </button>
              <input
                type="text"
                value={currentInput}
                onChange={(e) => setCurrentInput(e.target.value)}
                placeholder="Type a message..."
                className="floating-pax-input"
                maxLength={1000}
              />
              <button
                type="submit"
                disabled={!currentInput.trim()}
                className="floating-pax-send-button"
              >
                📤
              </button>
            </form>
            
            {/* Status */}
            <div className="floating-pax-status">
              <span className={`status-badge ${isMicEnabled ? 'mic-on' : 'mic-off'}`}>
                {isMicEnabled ? '🎤 Recording...' : '🔇 Mic OFF - Press & Hold to Speak'}
              </span>
              {isAgentSpeaking && audioPlayingRef.current && (
                <span className="status-badge speaking">🔊 Speaking...</span>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  )
}

export default FloatingPaxAgent