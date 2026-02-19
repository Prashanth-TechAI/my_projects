import { useState, useEffect, useCallback } from 'react'
import { RoomEvent } from 'livekit-client'
import ConnectionPage from './components/ConnectionPage'
import HomePage from './components/HomePage'
import ChatPage from './components/ChatPage'
import StrideStrongPage from './components/StrideStrongPage'
import './App.css'

function App() {
  // Page state: 'connection' | 'home' | 'chat' | 'stridestrong' | 'seedoil' | 'labs' | 'tha'
  const [currentPage, setCurrentPage] = useState('connection')
  
  // Connection state
  const [connectionDetails, setConnectionDetails] = useState(null)
  const [baseUrl, setBaseUrl] = useState('')
  
  // Agent state
  const [selectedAgent, setSelectedAgent] = useState(null) // null | 'PAX' | 'SEEDOIL' | 'SNAPSHOT' | 'TRUEHEALTHAGE'
  const [livekitRoom, setLivekitRoom] = useState(null) // Connected room from ConnectionPage
  
  // Navigation intent handler - exposed to child components
  const [navigationIntentHandler, setNavigationIntentHandler] = useState(null)
  
  // Chat histories for each agent (preserved when switching)
  const [chatHistories, setChatHistories] = useState({
    PAX: [],
    SEEDOIL: [],
    SNAPSHOT: [],
    TRUEHEALTHAGE: []
  })
  
  // Handle successful connection (room is already connected)
  const handleConnectionSuccess = (details, url, room) => {
    setConnectionDetails(details)
    setBaseUrl(url)
    setLivekitRoom(room) // Store the already-connected room
    setCurrentPage('home') // Go to Home Page
  }
  
  // Handle agent selection from Home Page
  const handleAgentSelect = (agent) => {
    console.log('🔄🔄🔄 [NAVIGATION] ========== AGENT SELECTED ==========')
    console.log('🔄 [NAVIGATION] handleAgentSelect called with agent:', agent, {
      hasConnectionDetails: !!connectionDetails,
      hasLivekitRoom: !!livekitRoom,
      currentPage: currentPage,
      selectedAgent: selectedAgent
    })
    console.log('🔄 [NAVIGATION] LiveKit room details:', {
      room: livekitRoom,
      roomName: livekitRoom?.name,
      roomState: livekitRoom?.state,
      hasLocalParticipant: !!livekitRoom?.localParticipant
    })
    
    if (agent === 'STRIDESTRONG') {
      console.log('🔄 [NAVIGATION] Navigating to StrideStrong page')
      setCurrentPage('stridestrong') // Go to StrideStrong Page
    } else {
      console.log('🔄 [NAVIGATION] Setting selectedAgent to:', agent, 'and navigating to chat')
      // Set both state values - order matters for React
      setSelectedAgent(agent)
      setCurrentPage('chat') // Go to Chat Screen (room is already connected, no delay!)
      
      // Log after state update (will show in next render)
      setTimeout(() => {
        console.log('🔄 [NAVIGATION] State after update:', {
          currentPage: 'chat (should be)',
          selectedAgent: agent,
          hasConnectionDetails: !!connectionDetails,
          hasLivekitRoom: !!livekitRoom
        })
      }, 0)
    }
  }
  
  // Handle back to Home Page from Chat Screen
  const handleBackToHome = () => {
    setCurrentPage('home')
    // Chat history is already saved in chatHistories state
  }
  
  // Handle chat history update (from ChatPage)
  const handleChatHistoryUpdate = (agent, messages) => {
    setChatHistories(prev => ({
      ...prev,
      [agent]: messages
    }))
  }
  
  // Disconnect handler
  const handleDisconnect = () => {
    // Disconnect LiveKit room
    if (livekitRoom) {
      try {
        livekitRoom.disconnect()
        console.log('✅ Disconnected from LiveKit room')
      } catch (error) {
        console.error('❌ Error disconnecting:', error)
      }
    }
    
    setConnectionDetails(null)
    setSelectedAgent(null)
    setLivekitRoom(null)
    setCurrentPage('connection')
    // Clear chat histories
    setChatHistories({
      PAX: [],
      SEEDOIL: [],
      SNAPSHOT: [],
      TRUEHEALTHAGE: []
    })
  }

  // Store navigation data for displaying static messages
  const [navigationData, setNavigationData] = useState(null)
  
  // Handle navigation intents from backend
  const handleNavigationIntent = useCallback((navigationIntent, staticMessage) => {
    console.log('🧭 [NAVIGATION] Received navigation intent:', navigationIntent, 'static message:', staticMessage)
    
    if (!navigationIntent || navigationIntent === '') {
      return
    }
    
    // Store navigation data for showing static message in chat
    if (staticMessage) {
      setNavigationData({ intent: navigationIntent, message: staticMessage })
    }
    
    // Handle navigation based on intent
    switch (navigationIntent) {
      case 'seed_oil':
      case 'seedoil':
        console.log('🧭 [NAVIGATION] Navigating to Seed Oil page')
        setSelectedAgent('SEEDOIL')
        setCurrentPage('chat')
        break
        
      case 'stride':
        console.log('🧭 [NAVIGATION] Navigating to Stride dashboard')
        setCurrentPage('stridestrong')
        // Notify StrideStrongPage to show dashboard
        if (navigationIntentHandler) {
          navigationIntentHandler({ intent: 'stride', action: 'navigate_dashboard' })
        }
        break
        
      case 'stride_start_session':
        console.log('🧭 [NAVIGATION] Navigating to Stride goal-setup page')
        setCurrentPage('stridestrong')
        // Notify StrideStrongPage to navigate to goal-setup page
        if (navigationIntentHandler) {
          navigationIntentHandler({ intent: 'stride_start_session', action: 'navigate_goal_setup' })
        }
        break
        
      case 'stride_pause_session':
        console.log('🧭 [NAVIGATION] Pausing Stride session')
        if (navigationIntentHandler) {
          navigationIntentHandler({ intent: 'stride_pause_session', action: 'pause_session' })
        }
        break
        
      case 'stride_resume_session':
        console.log('🧭 [NAVIGATION] Resuming Stride session')
        if (navigationIntentHandler) {
          navigationIntentHandler({ intent: 'stride_resume_session', action: 'resume_session' })
        }
        break
        
      case 'stride_stop_session':
        console.log('🧭 [NAVIGATION] Stopping Stride session')
        if (navigationIntentHandler) {
          navigationIntentHandler({ intent: 'stride_stop_session', action: 'stop_session' })
        }
        break
        
      case 'labs':
        console.log('🧭 [NAVIGATION] Navigating to Labs page')
        // TODO: Implement Labs page navigation
        // setCurrentPage('labs')
        break
        
      case 'truehealthage':
      case 'tha':
        console.log('🧭 [NAVIGATION] Navigating to THA page')
        setSelectedAgent('TRUEHEALTHAGE')
        setCurrentPage('chat')
        break
        
      default:
        console.log('🧭 [NAVIGATION] Unknown navigation intent:', navigationIntent)
    }
  }, [navigationIntentHandler])

  // Listen for navigation intents from additional_data topic
  useEffect(() => {
    if (!livekitRoom) {
      console.log('🔌 [NAVIGATION] No livekitRoom, skipping listener setup')
      return
    }

    const handleDataReceived = (message, participant, kind, topic) => {
      try {
        // Only process additional_data topic - don't interfere with other data
        if (topic !== 'additional_data') {
          return // Let other handlers process other topics
        }
        
        const decoder = new TextDecoder()
        const messageText = decoder.decode(message)
        const data = JSON.parse(messageText)
        
        console.log('📨 [NAVIGATION] Received data on additional_data topic:', data)
        
        // Check for navigation_intent
        if (data.navigation_intent && data.navigation_intent !== '') {
          console.log('📨 [NAVIGATION] Navigation intent found:', data.navigation_intent)
          handleNavigationIntent(data.navigation_intent, data.static_message)
        }
      } catch (error) {
        console.error('❌ [NAVIGATION] Error processing navigation data:', error)
        // Don't throw - let other data handlers continue
      }
    }

    console.log('🔌 [NAVIGATION] Setting up additional_data listener (non-blocking)')
    livekitRoom.on(RoomEvent.DataReceived, handleDataReceived)

    return () => {
      console.log('🔌 [NAVIGATION] Removing additional_data listener')
      livekitRoom.off(RoomEvent.DataReceived, handleDataReceived)
    }
  }, [livekitRoom, handleNavigationIntent])

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (livekitRoom) {
        try {
          livekitRoom.disconnect()
        } catch (error) {
          // Ignore cleanup errors
        }
      }
    }
  }, [livekitRoom])

  return (
    <div className="app">
      {currentPage === 'connection' && (
        <ConnectionPage 
          onConnectionSuccess={handleConnectionSuccess}
        />
      )}
      
      {currentPage === 'home' && connectionDetails && livekitRoom && (
        <HomePage 
          connectionDetails={connectionDetails}
          onAgentSelect={handleAgentSelect}
          onDisconnect={handleDisconnect}
        />
      )}
      
      {currentPage === 'chat' && (
        <>
          {console.log('🎨🎨🎨 [APP] ========== RENDERING CHAT PAGE ==========')}
          {console.log('🎨 [APP] Conditions:', {
            currentPage: currentPage,
            hasConnectionDetails: !!connectionDetails,
            selectedAgent: selectedAgent,
            hasLivekitRoom: !!livekitRoom,
            allConditionsMet: !!(connectionDetails && selectedAgent && livekitRoom)
          })}
          
          {connectionDetails && selectedAgent && livekitRoom ? (
            <ChatPage 
              key={selectedAgent} // Force re-render when agent changes
              connectionDetails={connectionDetails}
              agentType={selectedAgent}
              chatHistory={chatHistories[selectedAgent] || []}
              onBack={handleBackToHome}
              existingRoom={livekitRoom} // Pass already-connected room (no new connection!)
              onChatHistoryUpdate={(messages) => handleChatHistoryUpdate(selectedAgent, messages)}
              navigationMessage={navigationData?.message}
              onNavigationMessageShown={() => setNavigationData(null)}
            />
          ) : (
            <div style={{
              minHeight: '100vh',
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              background: '#f5f5f5',
              padding: '20px'
            }}>
              {console.log('⚠️ [APP] Showing error screen - missing required props')}
              <h2 style={{ color: '#ef4444', marginBottom: '16px' }}>⚠️ Cannot Load Chat</h2>
              <p style={{ marginBottom: '8px', color: '#666' }}>Missing required data:</p>
              <ul style={{ textAlign: 'left', marginBottom: '20px' }}>
                <li>Connection: {connectionDetails ? '✓' : '✗ MISSING'}</li>
                <li>Agent: {selectedAgent || '✗ MISSING'}</li>
                <li>Room: {livekitRoom ? '✓' : '✗ MISSING'}</li>
              </ul>
              <button 
                onClick={handleBackToHome}
                style={{
                  padding: '12px 24px',
                  background: '#4A90E2',
                  color: 'white',
                  border: 'none',
                  borderRadius: '8px',
                  cursor: 'pointer',
                  fontSize: '16px'
                }}
              >
                Go Back
              </button>
            </div>
          )}
        </>
      )}
      
      {/* Debug info */}
      {process.env.NODE_ENV === 'development' && (
        <div style={{
          position: 'fixed',
          bottom: '10px',
          right: '10px',
          background: 'rgba(0,0,0,0.7)',
          color: 'white',
          padding: '8px',
          borderRadius: '4px',
          fontSize: '12px',
          zIndex: 99999
        }}>
          Page: {currentPage}<br/>
          Agent: {selectedAgent || 'none'}<br/>
          Room: {livekitRoom ? '✓' : '✗'}<br/>
          Connection: {connectionDetails ? '✓' : '✗'}
        </div>
      )}
      
      {currentPage === 'stridestrong' && connectionDetails && livekitRoom && (
        <StrideStrongPage 
          connectionDetails={connectionDetails}
          room={livekitRoom}
          onBack={handleBackToHome}
          onNavigationIntent={(handler) => setNavigationIntentHandler(() => handler)}
        />
      )}
    </div>
  )
}

export default App