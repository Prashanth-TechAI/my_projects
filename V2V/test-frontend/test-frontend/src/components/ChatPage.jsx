import { useEffect, useRef, useState, useCallback } from 'react'
import { Room, RoomEvent, Track } from 'livekit-client'
import ChatHistoryModal from './ChatHistoryModal'

const AGENT_INFO = {
  PAX: { name: 'PAX', icon: '💙', color: '#4A90E2' },
  SEEDOIL: { name: 'Seed Oil', icon: '🔍', color: '#10B981' },
  SNAPSHOT: { name: 'Health Snapshot', icon: '📸', color: '#8B5CF6' },
  TRUEHEALTHAGE: { name: 'True Health', icon: '⏰', color: '#F59E0B' }
}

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

function ChatPage({ 
  connectionDetails, 
  agentType, 
  onBack, 
  room: existingRoom, // Room is already connected from ConnectionPage
  chatHistory = [],
  onChatHistoryUpdate,
  navigationMessage,
  onNavigationMessageShown
}) {
  // VERY FIRST LOG - If this doesn't appear, component isn't being called
  console.log('🚀🚀🚀 [CHAT] ========== ChatPage FUNCTION CALLED ==========')
  console.log('🚀 [CHAT] ChatPage component function called', {
    hasConnectionDetails: !!connectionDetails,
    hasExistingRoom: !!existingRoom,
    agentType: agentType,
    props: { connectionDetails, existingRoom, agentType },
    timestamp: new Date().toISOString()
  })
  
  // CRITICAL: Always render something - never return undefined/null
  // This ensures the component is visible even if there are errors
  
  // Check for critical props immediately
  if (!connectionDetails) {
    console.error('💥💥💥 [CHAT] CRITICAL: connectionDetails is missing!')
    console.error('💥 [CHAT] This will prevent chat from working!')
  }
  if (!existingRoom) {
    console.error('💥💥💥 [CHAT] CRITICAL: existingRoom is missing!')
    console.error('💥 [CHAT] This will prevent chat from working!')
    console.error('💥 [CHAT] Check App.jsx - is livekitRoom being passed?')
  }
  if (!agentType) {
    console.error('💥💥💥 [CHAT] CRITICAL: agentType is missing!')
    console.error('💥 [CHAT] This will prevent agent switching!')
  }

  // CRITICAL: If room is missing, show error but still render
  if (!existingRoom) {
    console.error('💥 [CHAT] RENDERING ERROR STATE - NO ROOM PROVIDED')
  }
  
  const [room, setRoom] = useState(existingRoom)
  const [messages, setMessages] = useState(chatHistory)
  const [isConnected, setIsConnected] = useState(false)
  const [transcriptionText, setTranscriptionText] = useState('')
  const [isMicEnabled, setIsMicEnabled] = useState(false)
  const [isAgentSpeaking, setIsAgentSpeaking] = useState(false)
  const [currentInput, setCurrentInput] = useState('')
  const [currentEmotion, setCurrentEmotion] = useState('Neutral')
  const messagesEndRef = useRef(null)
  const audioElementRef = useRef(null)
  const lastSwitchedAgentRef = useRef(null) // Track last switched agent to prevent duplicates
  const eventListenersRegisteredRef = useRef(false) // Track if listeners are registered
  const isSwitchingRef = useRef(false) // Track if switch is in progress
  const processedWelcomeMessagesRef = useRef(new Set()) // Track processed welcome messages to prevent duplicates
  const audioPlayingRef = useRef(false) // Track if audio is actually playing

  // Add new state for chat history modal
  const [showChatHistoryModal, setShowChatHistoryModal] = useState(false)
  const [chatHistoryType, setChatHistoryType] = useState(null) // 'chat' or 'seed_oil'

  const agentInfo = AGENT_INFO[agentType] || AGENT_INFO.PAX

  // Restore chat history when agent changes
  useEffect(() => {
    if (chatHistory && chatHistory.length > 0) {
      setMessages(chatHistory)
    } else {
      setMessages([])
    }
  }, [agentType])

  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  // Update parent component whenever messages change
  useEffect(() => {
    if (onChatHistoryUpdate && messages.length > 0) {
      onChatHistoryUpdate(messages)
    }
  }, [messages, onChatHistoryUpdate])

  // Message handlers with useCallback for stability
  const addMessage = useCallback((role, text, metadata = null) => {
    setMessages(prev => {
      // Check if this exact message already exists (prevent duplicates)
      const isDuplicate = prev.some(msg => 
        msg.role === role && 
        msg.text === text && 
        Date.now() - new Date(msg.timestamp).getTime() < 5000 // Within 5 seconds
      )
      
      if (isDuplicate) {
        console.log('⏭️ Skipping duplicate message:', text.substring(0, 50))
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

  const addSystemMessage = useCallback((text, type = 'info') => {
    const newMessage = {
      id: Date.now() + Math.random(),
      role: 'system',
      text: String(text || ''),
      type,
      timestamp: new Date().toLocaleTimeString()
    }
    setMessages(prev => [...prev, newMessage])
  }, [])

  // Handle navigation message from parent (moved after addSystemMessage definition)
  useEffect(() => {
    if (navigationMessage) {
      console.log('📨 [CHAT] Adding navigation message:', navigationMessage)
      addSystemMessage(navigationMessage, 'info')
      if (onNavigationMessageShown) {
        onNavigationMessageShown()
      }
    }
  }, [navigationMessage, addSystemMessage, onNavigationMessageShown])

  const handleSeedOilReportCTA = useCallback((data) => {
    const ctaMessage = {
      id: Date.now() + Math.random(),
      role: 'agent',
      text: 'Your seed oil report is ready!',
      timestamp: new Date().toLocaleTimeString(),
      cta: {
        type: 'seed_oil_report',
        reportId: data.report_id,
        sessionId: data.session_id,
        userId: data.user_id,
        label: 'View Seed Oil Report',
        action: 'view_report'
      }
    }
    setMessages(prev => [...prev, ctaMessage])
  }, [])

  const handleCTAClick = useCallback((cta) => {
    console.log('CTA clicked:', cta)
    if (cta.type === 'seed_oil_report') {
      addSystemMessage(`Opening seed oil report: ${cta.reportId || 'N/A'}`)
      // TODO: Add navigation logic here
      // window.location.href = `/seed-oil-report/${cta.reportId}`
    }
  }, [addSystemMessage])

  // Get agent icon based on current emotion
  const getAgentIcon = useCallback(() => {
    const emotionEmoji = EMOTION_EMOJIS[currentEmotion] || EMOTION_EMOJIS['Default'] || agentInfo.icon
    return emotionEmoji
  }, [currentEmotion, agentInfo.icon])

  // Agent switch function - only send if agent actually changed
  const switchToAgent = useCallback(async (livekitRoom, agentType) => {
    console.log('🔄🔄🔄 [AGENT_SWITCH] ========== switchToAgent FUNCTION CALLED ==========')
    console.log('🔄 [AGENT_SWITCH] Parameters:', {
      hasRoom: !!livekitRoom,
      roomName: livekitRoom?.name,
      roomState: livekitRoom?.state,
      agentType: agentType,
      lastSwitched: lastSwitchedAgentRef.current,
      isSwitching: isSwitchingRef.current
    })

    // Prevent duplicate switches - check BEFORE setting ref
    if (lastSwitchedAgentRef.current === agentType || isSwitchingRef.current) {
      console.log(`⏭️ [AGENT_SWITCH] Skipping duplicate agent switch for ${agentType} (already switched or switching)`)
      return
    }

    console.log('✅ [AGENT_SWITCH] Proceeding with agent switch...')
    // Set refs IMMEDIATELY (synchronously) to prevent race conditions
    isSwitchingRef.current = true
    lastSwitchedAgentRef.current = agentType

    try {
      if (!livekitRoom || !livekitRoom.localParticipant) {
        console.error('❌❌❌ [AGENT_SWITCH] Cannot switch agent: room or participant missing')
        console.error('❌ [AGENT_SWITCH] Room:', livekitRoom)
        console.error('❌ [AGENT_SWITCH] Local participant:', livekitRoom?.localParticipant)
        isSwitchingRef.current = false
        lastSwitchedAgentRef.current = null
        return
      }

      let switchMessage = ''
      switch(agentType) {
        case 'PAX':
          switchMessage = 'switch to pax'
          break
        case 'SEEDOIL':
          switchMessage = 'switch to seedoil'
          break
        case 'SNAPSHOT':
          switchMessage = 'switch to snapshot'
          break
        case 'TRUEHEALTHAGE':
          switchMessage = 'switch to tha agent'
          break
        default:
          switchMessage = `switch to ${String(agentType).toLowerCase()}`
      }
      
      const payload = {
        msg: switchMessage,
        type: "agent_switch",
        is_need_welcome_message: true
      }
      
      console.log('📤 [AGENT_SWITCH] ========== SENDING AGENT SWITCH JSON ==========')
      console.log('📤 [AGENT_SWITCH] Payload:', payload)
      console.log('📤 [AGENT_SWITCH] Room:', livekitRoom.name)
      console.log('📤 [AGENT_SWITCH] Local participant:', livekitRoom.localParticipant.identity)
      
      const encoder = new TextEncoder()
      const data = encoder.encode(JSON.stringify(payload))
      console.log('📤 [AGENT_SWITCH] Data bytes length:', data.length)
      console.log('📤 [AGENT_SWITCH] About to call publishData...')
      
      await livekitRoom.localParticipant.publishData(data, { reliable: true })
      
      console.log('✅✅✅ [AGENT_SWITCH] ========== publishData() COMPLETED SUCCESSFULLY ==========')
      console.log(`✅ [AGENT_SWITCH] Agent switch request sent: ${agentType}`)
      console.log(`✅ [AGENT_SWITCH] JSON should now be in backend!`)
      
      // Reset switching flag after a short delay to allow backend processing
      setTimeout(() => {
        isSwitchingRef.current = false
      }, 1000)
    } catch (error) {
      console.error('❌❌❌ [AGENT_SWITCH] ERROR switching agent:', error)
      console.error('❌ [AGENT_SWITCH] Error message:', error.message)
      console.error('❌ [AGENT_SWITCH] Error stack:', error.stack)
      // Reset refs on error so we can retry
      lastSwitchedAgentRef.current = null
      isSwitchingRef.current = false
      addSystemMessage(`Failed to switch agent: ${error.message}`, 'error')
    }
  }, [addSystemMessage])

  // Main effect: Room is already connected, just set up event listeners
  useEffect(() => {
    console.log('🔌🔌🔌 [CHAT] ========== MAIN useEffect EXECUTING ==========')
    console.log('🔌 [CHAT] Props check:', {
      hasConnectionDetails: !!connectionDetails,
      hasExistingRoom: !!existingRoom,
      agentType: agentType,
      existingRoomName: existingRoom?.name,
      existingRoomState: existingRoom?.state
    })

    if (!connectionDetails || !existingRoom) {
      console.error('❌❌❌ [CHAT] CRITICAL: Missing connectionDetails or existingRoom!')
      console.error('❌ [CHAT] connectionDetails:', connectionDetails)
      console.error('❌ [CHAT] existingRoom:', existingRoom)
      return
    }

    const livekitRoom = existingRoom
    console.log('✅ [CHAT] Room exists, setting up...')
    setRoom(livekitRoom)
    setIsConnected(true)
    
    // Check microphone status from existing room
    try {
      const micEnabled = livekitRoom.localParticipant.isMicrophoneEnabled
      setIsMicEnabled(micEnabled || false)
    } catch (e) {
      console.warn('⚠️ Could not check mic status:', e)
      setIsMicEnabled(false)
    }

    // Register event listeners ONLY ONCE
    if (!eventListenersRegisteredRef.current) {
      console.log('🔊 [CHAT] Registering event listeners (first time)')
      // Data received handler
      const handleDataReceived = (payload, participant, topic) => {
      try {
        const decoder = new TextDecoder()
        const message = decoder.decode(payload)
        console.log('📨 Data received:', { message: message.substring(0, 100), topic })
        
        try {
          const data = JSON.parse(message)
          
          // Handle emotion updates (don't add as message)
          if (topic === 'additional_data') {
            if (data.emotion) {
              setCurrentEmotion(data.emotion)
              console.log('😊 Agent emotion updated:', data.emotion)
            }
            return // Don't add emotion data as a message
          }
          
          // Handle seed oil report CTA
          if (topic === 'seed_oil_data' || topic === 'seed_oil_report') {
            if (data.navigation_intent === 'seed_oil_report') {
              handleSeedOilReportCTA(data)
              return
            }
          }
          
          // Handle agent switched (from backend confirmation)
          if (data.type === 'agent_switched') {
            // Don't add system message for every switch confirmation to avoid duplicates
            // The welcome message will come via transcription/conversation_item_added
            return
          }
          
          // Handle session revived
          if (data.type === 'session_revived') {
            addSystemMessage(`Session restored: ${data.message_count || 0} messages`)
            return
          }
          
          // Handle structured messages (True Health Age, etc.)
          if (data.type === 'message' || data.type === 'question') {
            const messageText = data.message || data.questionText || data.text || ''
            if (messageText && typeof messageText === 'string') {
              addMessage('agent', messageText, {
                ...data,
                hasCTA: data.navigation_intent === 'seed_oil_report' || !!data.report_id
              })
            }
            return
          }
          
          // Handle generic data messages (only if it's text, not raw JSON)
          const messageText = data.text || data.msg || data.message || ''
          if (messageText && typeof messageText === 'string' && !messageText.includes('{') && !messageText.includes('[')) {
            addMessage('agent', messageText, data)
          }
        } catch (parseError) {
          // If it's not JSON, check if it's plain text
          if (message && typeof message === 'string' && !message.startsWith('{') && !message.startsWith('[')) {
            // Only add if it looks like a real message, not raw data
            if (message.length < 500 && !message.includes('\\n') && !message.includes('\\"')) {
              addSystemMessage(`System: ${message}`)
            }
          }
        }
      } catch (error) {
        console.error('❌ Error handling data:', error)
      }
    }

      // Transcription handler - handles both user and agent speech
      const handleTranscription = (transcriptions) => {
        transcriptions.forEach((transcription) => {
          try {
            const isAgent = transcription.participant?.identity?.includes('agent') || 
                           transcription.participant?.identity?.includes('Assistant')
            
            const role = isAgent ? 'agent' : 'user'
            
            if (!transcription.final && !isAgent) {
              setTranscriptionText(transcription.text || '')
            } else if (transcription.final && transcription.text) {
              // Deduplicate welcome messages
              const messageText = transcription.text.trim()
              if (isAgent && messageText.length > 50) {
                // Check if this is a welcome message we've already processed
                const messageKey = messageText.substring(0, 100)
                if (processedWelcomeMessagesRef.current.has(messageKey)) {
                  console.log('⏭️ Skipping duplicate welcome message')
                  return
                }
                processedWelcomeMessagesRef.current.add(messageKey)
                // Clean up old entries after 10 seconds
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

      // Track subscribed handler - EXACTLY like old working code
      const handleTrackSubscribed = (track, publication, participant) => {
      try {
        if (track.kind === Track.Kind.Audio) {
          console.log('🔊 Audio track subscribed:', {
            participant: participant.identity,
            trackId: track.sid,
            isAgent: participant.identity.includes('agent')
          })
          
          // Clean up old audio element if exists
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
          
          // Attach audio track to audio element for playback
          const audioElement = track.attach()
          
          // Listen for play/pause events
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
          
          // Try to play immediately
          audioElement.play().then(() => {
            audioPlayingRef.current = true
            if (participant.identity.includes('agent')) {
              setIsAgentSpeaking(true)
            }
          }).catch(e => {
            console.warn('⚠️ Audio autoplay prevented:', e.message)
            audioPlayingRef.current = false
            setIsAgentSpeaking(false)
            addSystemMessage('🔊 Click anywhere to enable audio', 'info')
            
            // Enable audio on next user interaction
            const enableAudio = () => {
              audioElement.play().then(() => {
                audioPlayingRef.current = true
                if (participant.identity.includes('agent')) {
                  setIsAgentSpeaking(true)
                }
              }).catch(err => {
                console.error('❌ Failed to play audio after interaction:', err)
              })
              document.removeEventListener('click', enableAudio)
              document.removeEventListener('touchstart', enableAudio)
            }
            document.addEventListener('click', enableAudio, { once: true })
            document.addEventListener('touchstart', enableAudio, { once: true })
          })
          
          // Store audio element
          audioElementRef.current = audioElement
          
          if (participant.identity.includes('agent')) {
            console.log('🔊 Agent audio track attached')
          }
        }
      } catch (error) {
        console.error('❌ Error handling track subscription:', error)
      }
    }

      // Track unsubscribed handler
      const handleTrackUnsubscribed = (track, publication, participant) => {
      try {
        if (track.kind === Track.Kind.Audio && participant.identity.includes('agent')) {
          console.log('🔇 Audio track unsubscribed:', {
            participant: participant.identity,
            trackId: track.sid
          })
          audioPlayingRef.current = false
          setIsAgentSpeaking(false)
          
          // Clean up audio element if it exists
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

      // Register event listeners ONCE
      livekitRoom.on(RoomEvent.DataReceived, handleDataReceived)
      livekitRoom.on(RoomEvent.TranscriptionReceived, handleTranscription)
      livekitRoom.on(RoomEvent.TrackSubscribed, handleTrackSubscribed)
      livekitRoom.on(RoomEvent.TrackUnsubscribed, handleTrackUnsubscribed)
      
      // CRITICAL FIX: Subscribe to existing remote participant tracks
      // The room is already connected, so tracks might already be published
      livekitRoom.remoteParticipants.forEach((participant) => {
        console.log('👤 Checking remote participant:', participant.identity)
        participant.audioTrackPublications.forEach((publication) => {
          console.log('🔊 Found audio publication:', {
            participant: participant.identity,
            trackSid: publication.trackSid,
            isSubscribed: publication.isSubscribed,
            hasTrack: !!publication.track
          })
          
          if (!publication.isSubscribed) {
            // Subscribe to the track
            console.log('🔊 Subscribing to existing audio track:', publication.trackSid)
            publication.setSubscribed(true)
          } else if (publication.track) {
            // Track is already subscribed, manually trigger handler
            console.log('🔊 Found already-subscribed audio track, attaching:', publication.trackSid)
            handleTrackSubscribed(publication.track, publication, participant)
          }
        })
      })
      
      // Also listen for new participants joining
      livekitRoom.on(RoomEvent.ParticipantConnected, (participant) => {
        console.log('👤 Participant connected:', participant.identity)
        // Subscribe to their audio tracks
        participant.audioTrackPublications.forEach((publication) => {
          if (!publication.isSubscribed && publication.kind === 'audio') {
            console.log('🔊 Subscribing to new participant audio track:', publication.trackSid)
            publication.setSubscribed(true)
          }
        })
      })
      
      eventListenersRegisteredRef.current = true
      console.log('✅ Event listeners registered')
    }

    // Note: Agent switching is now handled in a separate useEffect below
    // This ensures it runs immediately when agentType changes, like FloatingPaxAgent

    // Cleanup function
    return () => {
      // Clean up audio element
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
      
      // Only reset flag if room actually changed
      if (livekitRoom !== existingRoom) {
        eventListenersRegisteredRef.current = false
        lastSwitchedAgentRef.current = null
        isSwitchingRef.current = false
      }
    }
  }, [connectionDetails, agentType, existingRoom, addMessage, addSystemMessage, handleSeedOilReportCTA, switchToAgent])

  // Separate useEffect for agent switching - runs immediately when agentType changes (like FloatingPaxAgent)
  useEffect(() => {
    console.log('🔄🔄🔄 [AGENT_SWITCH] ========== AGENT SWITCH useEffect EXECUTING ==========')
    console.log('🔄 [AGENT_SWITCH] Dependencies:', {
      hasExistingRoom: !!existingRoom,
      agentType: agentType,
      lastSwitched: lastSwitchedAgentRef.current,
      isSwitching: isSwitchingRef.current
    })

    if (!existingRoom || !agentType) {
      console.log('⏭️ [AGENT_SWITCH] Skipping - missing room or agent type')
      return
    }

    // Reset refs when agentType changes to force switch (like FloatingPaxAgent)
    if (lastSwitchedAgentRef.current !== agentType) {
      console.log('✅✅✅ [AGENT_SWITCH] Agent type changed - switching immediately!')
      console.log('✅ [AGENT_SWITCH] From:', lastSwitchedAgentRef.current, 'To:', agentType)
      
      // Reset switching flag to allow new switch
      isSwitchingRef.current = false
      
      // Call switchToAgent directly (like FloatingPaxAgent does)
      switchToAgent(existingRoom, agentType).catch(err => {
        console.error('❌ [AGENT_SWITCH] Error in switchToAgent:', err)
      })
    } else {
      console.log('⏭️ [AGENT_SWITCH] Already switched to', agentType, '- skipping')
    }
  }, [agentType, existingRoom, switchToAgent])

  // Send text message
  const sendTextMessage = useCallback((text) => {
    if (!room || !text || !text.trim()) return
  
    try {
      room.localParticipant.sendText(text.trim(), {
        topic: 'lk.chat'
      }).then(() => {
        console.log('✅ Sent message:', text)
        addMessage('user', text)
        setCurrentInput('')
      }).catch((error) => {
        console.error('❌ Error sending message:', error)
        addSystemMessage(`Failed to send: ${error.message}`, 'error')
      })
    } catch (error) {
      console.error('❌ Error sending message:', error)
      addSystemMessage(`Failed to send: ${error.message}`, 'error')
    }
  }, [room, addMessage, addSystemMessage])
  
  // Toggle microphone
  const toggleMicrophone = useCallback(async () => {
    if (!room) return
    
    try {
      const newState = !isMicEnabled
      await room.localParticipant.setMicrophoneEnabled(newState)
      setIsMicEnabled(newState)
      addSystemMessage(newState ? '🎤 Microphone enabled' : '🎤 Microphone disabled')
    } catch (error) {
      console.error('❌ Error toggling microphone:', error)
      addSystemMessage(`Microphone error: ${error.message}`, 'error')
    }
  }, [room, isMicEnabled, addSystemMessage])

  // Form submit handler
  const handleSubmit = useCallback((e) => {
    e.preventDefault()
    if (currentInput.trim()) {
      sendTextMessage(currentInput)
    }
  }, [currentInput, sendTextMessage])

  // Handle chat history button click
  const handleChatHistoryClick = (type = 'chat') => {
    setChatHistoryType(type)
    setShowChatHistoryModal(true)
  }

  // Handle session selection from modal
  const handleSessionSelect = useCallback((sessionId, messages) => {
    console.log(`✅ Loading session ${sessionId} with ${messages.length} messages`)
    // Replace current messages with selected session messages
    setMessages(messages)
    // Update parent component
    if (onChatHistoryUpdate) {
      onChatHistoryUpdate(messages)
    }
    addSystemMessage(`Loaded chat history: ${messages.length} messages`, 'info')
  }, [onChatHistoryUpdate, addSystemMessage])

  // Get baseUrl from connectionDetails or localStorage
  const baseUrl = connectionDetails?.baseUrl || localStorage.getItem('backend_api_url') || 'http://localhost:8000'
  const userId = connectionDetails?.user?.userId

  // Map agent types to backend chat_room_type values
  const agentToRoomType = {
    'PAX': 'PAX',
    'SEEDOIL': 'SEEDOIL',
    'SNAPSHOT': 'SNAPSHOT',
    'TRUEHEALTHAGE': 'TRUEHEALTHAGE'
  }

  // Determine chat room type for history
  const getChatRoomType = () => {
    if (chatHistoryType === 'seed_oil') {
      return 'SEEDOIL' // For seed oil specific history
    }
    return agentToRoomType[agentType] || agentType
  }

  // Log props but don't block rendering
  console.log('✅ [CHAT] ChatPage props received:', {
    hasConnectionDetails: !!connectionDetails,
    hasExistingRoom: !!existingRoom,
    agentType: agentType,
    existingRoom: existingRoom ? { name: existingRoom.name, state: existingRoom.state } : null
  })

  console.log('🎨 [CHAT] Rendering ChatPage component', {
    agentType,
    hasRoom: !!room,
    isConnected,
    messageCount: messages.length,
    agentInfo: agentInfo.name
  })

  // Always render - never return null or undefined
  return (
    <div className="chat-page" style={{ minHeight: '100vh', background: '#f9fafb', display: 'flex', flexDirection: 'column' }}>
      {/* Header */}
      <div className="chat-header">
        <button className="back-button" onClick={onBack} aria-label="Go back">
          ←
        </button>
        <div className="chat-header-title">
          <span 
            className="agent-emotion-icon" 
            style={{ 
              fontSize: '24px',
              transition: 'transform 0.3s ease',
              display: 'inline-block',
              animation: currentEmotion !== 'Neutral' ? 'emotionPulse 1s ease-in-out' : 'none'
            }}
            role="img"
            aria-label={`Agent emotion: ${currentEmotion}`}
          >
            {getAgentIcon()}
          </span>
          {' '}
          {agentInfo.name}
        </div>
        
        {/* Chat History Button(s) */}
        <div className="chat-header-actions">
          <button 
            className="chat-history-button"
            onClick={() => handleChatHistoryClick('chat')}
            aria-label="Chat History"
            title="Chat History"
          >
            📜
          </button>
          
          {/* Show Seed Oil History button only for SEEDOIL agent */}
          {agentType === 'SEEDOIL' && (
            <button 
              className="chat-history-button"
              onClick={() => handleChatHistoryClick('seed_oil')}
              aria-label="Seed Oil History"
              title="Seed Oil History"
            >
              🔍
            </button>
          )}
        </div>
        
        <div className="header-icon" role="button" tabIndex={0} aria-label="User profile">
          👤
        </div>
        <div className="header-icon" role="button" tabIndex={0} aria-label="Notifications">
          🔔
        </div>
      </div>

      {/* Messages Container */}
      <div className="messages-container">
        {messages.map((msg) => {
          // System messages
          if (msg.role === 'system') {
            return (
              <div 
                key={msg.id} 
                className={`system-message ${msg.type === 'error' ? 'error' : ''}`}
                role="status"
                aria-live="polite"
              >
                {msg.text}
              </div>
            )
          }

          // AGENT MESSAGES - LEFT SIDE, WHITE BACKGROUND
          if (msg.role === 'agent') {
            return (
              <div key={msg.id} className="message agent">
                <div className="message-avatar" role="img" aria-label="Agent avatar">
                  {getAgentIcon()}
                </div>
                <div className="message-wrapper">
                  <div className="message-content">
                    {msg.text}
                  </div>
                  
                  {/* CTA buttons */}
                  {msg.cta && (
                    <div className="cta-container">
                      <button 
                        className="cta-button"
                        onClick={() => handleCTAClick(msg.cta)}
                        aria-label={msg.cta.label || 'View Report'}
                      >
                        {msg.cta.label || 'View Report'}
                      </button>
                    </div>
                  )}
                  
                  {/* Metadata CTAs */}
                  {msg.metadata?.navigation_intent === 'seed_oil_report' && msg.metadata?.report_id && (
                    <div className="cta-container">
                      <button 
                        className="cta-button"
                        onClick={() => handleCTAClick({
                          type: 'seed_oil_report',
                          reportId: msg.metadata.report_id,
                          sessionId: msg.metadata.session_id,
                          userId: msg.metadata.user_id,
                          label: 'View Seed Oil Report',
                          action: 'view_report'
                        })}
                        aria-label="View Seed Oil Report"
                      >
                        View Seed Oil Report
                      </button>
                    </div>
                  )}
                  
                  <div className="message-time">
                    {msg.timestamp}
                  </div>
                </div>
              </div>
            )
          }

          // USER MESSAGES - RIGHT SIDE, BLUE BACKGROUND
          return (
            <div key={msg.id} className="message user">
              <div className="message-wrapper">
                <div className="message-content">
                  {msg.text}
                </div>
                <div className="message-time">
                  {msg.timestamp}
                </div>
              </div>
              <div className="message-avatar" role="img" aria-label="User avatar">
                👤
              </div>
            </div>
          )
        })}
        
        {/* Transcription preview */}
        {transcriptionText && (
          <div className="message user">
            <div className="message-wrapper">
              <div className="message-content" style={{ opacity: 0.7, fontStyle: 'italic' }}>
                {transcriptionText}...
              </div>
            </div>
            <div className="message-avatar">👤</div>
          </div>
        )}

        {/* Typing indicator - ONLY show when audio is actually playing */}
        {isAgentSpeaking && audioPlayingRef.current && (
          <div className="message agent">
            <div className="message-avatar">{getAgentIcon()}</div>
            <div className="message-wrapper">
              <div className="typing-indicator">
                <div className="typing-dots">
                  <span className="typing-dot"></span>
                  <span className="typing-dot"></span>
                  <span className="typing-dot"></span>
                </div>
              </div>
            </div>
          </div>
        )}
        
        <div ref={messagesEndRef} />
      </div>

      {/* Input Area */}
      <div className="chat-input-container">
        <form onSubmit={handleSubmit} className="chat-input-wrapper">
          <button
            type="button"
            onClick={toggleMicrophone}
            disabled={!isConnected}
            className={`mic-button ${isMicEnabled ? 'enabled' : 'disabled'}`}
            aria-label={isMicEnabled ? 'Disable microphone' : 'Enable microphone'}
          >
            {isMicEnabled ? '🎤' : '🔇'}
          </button>
          <input
            type="text"
            value={currentInput}
            onChange={(e) => setCurrentInput(e.target.value)}
            placeholder="Ask anything..."
            disabled={!isConnected}
            className="chat-input"
            aria-label="Message input"
            maxLength={1000}
          />
          <button
            type="submit"
            disabled={!isConnected || !currentInput.trim()}
            className="send-button"
            aria-label="Send message"
          >
            📤
          </button>
        </form>
        
        <div className="mic-status">
          {isConnected && (
            <>
              <span className={`status-badge ${isMicEnabled ? 'mic-on' : 'mic-off'}`}>
                {isMicEnabled ? '🎤 Mic ON' : '🔇 Mic OFF'}
              </span>
              {isAgentSpeaking && audioPlayingRef.current && (
                <span className="status-badge speaking">
                  🔊 Agent Speaking...
                </span>
              )}
            </>
          )}
        </div>
      </div>

      {/* Chat History Modal */}
      {userId && (
        <ChatHistoryModal
          isOpen={showChatHistoryModal}
          onClose={() => setShowChatHistoryModal(false)}
          agentType={agentType}
          userId={userId}
          baseUrl={baseUrl}
          chatRoomType={getChatRoomType()}
          onSessionSelect={handleSessionSelect}
        />
      )}
    </div>
  )
}

export default ChatPage