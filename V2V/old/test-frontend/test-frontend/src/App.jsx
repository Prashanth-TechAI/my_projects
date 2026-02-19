import { useState, useEffect } from 'react'
import ConnectionPage from './components/ConnectionPage'
import HomePage from './components/HomePage'
import ChatPage from './components/ChatPage'
import './App.css'

function App() {
  // Page state: 'connection' | 'home' | 'chat'
  const [currentPage, setCurrentPage] = useState('connection')
  
  // Connection state
  const [connectionDetails, setConnectionDetails] = useState(null)
  const [baseUrl, setBaseUrl] = useState('')
  
  // Agent state
  const [selectedAgent, setSelectedAgent] = useState(null) // null | 'PAX' | 'SEEDOIL' | 'SNAPSHOT' | 'TRUEHEALTHAGE'
  const [livekitRoom, setLivekitRoom] = useState(null) // Connected room from ConnectionPage
  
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
    setSelectedAgent(agent)
    setCurrentPage('chat') // Go to Chat Screen (room is already connected, no delay!)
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
      
      {currentPage === 'chat' && connectionDetails && selectedAgent && livekitRoom && (
        <ChatPage 
          connectionDetails={connectionDetails}
          agentType={selectedAgent}
          chatHistory={chatHistories[selectedAgent] || []}
          onBack={handleBackToHome}
          room={livekitRoom} // Pass already-connected room (no new connection!)
          onChatHistoryUpdate={(messages) => handleChatHistoryUpdate(selectedAgent, messages)}
        />
      )}
    </div>
  )
}

export default App