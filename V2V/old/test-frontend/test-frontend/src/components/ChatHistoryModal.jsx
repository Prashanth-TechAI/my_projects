import { useState, useEffect } from 'react'

function ChatHistoryModal({ 
  isOpen, 
  onClose, 
  agentType, 
  userId, 
  baseUrl, 
  chatRoomType,
  onSessionSelect 
}) {
  const [sessions, setSessions] = useState([])
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState(null)

  // Map agent types to backend chat_room_type values
  const agentToRoomType = {
    'PAX': 'PAX',
    'SEEDOIL': 'SEEDOIL',
    'SNAPSHOT': 'SNAPSHOT',
    'TRUEHEALTHAGE': 'TRUEHEALTHAGE'
  }

  // Fetch chat history when modal opens
  useEffect(() => {
    if (isOpen && userId && baseUrl) {
      fetchChatHistory()
    }
  }, [isOpen, userId, baseUrl, chatRoomType])

  const fetchChatHistory = async () => {
    setIsLoading(true)
    setError(null)
    
    try {
      const roomType = chatRoomType || agentToRoomType[agentType] || agentType
      const apiUrl = baseUrl.replace(/\/$/, '') // Remove trailing slash
      const url = `${apiUrl}/api/chat-history/${userId}?chat_room_type=${roomType}&limit=50&offset=0`
      
      console.log(`📥 Fetching chat history: ${url}`)
      
      const response = await fetch(url, {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json'
        }
      })
      
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`)
      }
      
      const result = await response.json()

      // DEBUG: Log the full response to see what fields are available
      console.log('📋 Full API Response:', JSON.stringify(result, null, 2))
      if (result.data && result.data.sessions && result.data.sessions.length > 0) {
        console.log('📋 First Session Object:', JSON.stringify(result.data.sessions[0], null, 2))
      }
      
      if (result.code === 200 && result.data && result.data.sessions) {
        // Extract sessions - use ONLY the title field from API response
        const sessionsList = result.data.sessions.map(session => ({
          session_id: session.session_id,
          title: session.title || 'Untitled Chat', // Only use title field, no fallbacks
          created_at: session.created_at,
          updated_at: session.updated_at || session.ended_at || session.created_at,
          message_count: session.messages ? session.messages.length : 0,
          chat_room_type: session.chat_room_type
        }))
        
        // Sort by updated_at (most recent first)
        sessionsList.sort((a, b) => {
          const timeA = new Date(a.updated_at || a.created_at).getTime()
          const timeB = new Date(b.updated_at || b.created_at).getTime()
          return timeB - timeA
        })
        
        console.log(`✅ Loaded ${sessionsList.length} sessions`)
        setSessions(sessionsList)
      } else {
        setSessions([])
        console.warn('⚠️ Unexpected response format:', result)
      }
    } catch (err) {
      console.error('❌ Error fetching chat history:', err)
      setError(err.message || 'Failed to load chat history')
      setSessions([])
    } finally {
      setIsLoading(false)
    }
  }

  const handleSessionClick = async (sessionId) => {
    try {
      // Fetch messages for this session
      const apiUrl = baseUrl.replace(/\/$/, '')
      const url = `${apiUrl}/api/chat-sessions/${sessionId}/messages`
      
      console.log(`📥 Loading session messages: ${url}`)
      
      const response = await fetch(url, {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json'
        }
      })
      
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`)
      }
      
      const result = await response.json()
      
      if (result.code === 200 && result.data && result.data.messages) {
        // Convert backend messages to frontend format
        const messages = result.data.messages.map(msg => ({
          id: msg.message_id || `msg_${Date.now()}_${Math.random()}`,
          role: msg.role === 'assistant' ? 'agent' : msg.role,
          text: msg.content || '',
          metadata: msg.metadata || null,
          timestamp: msg.created_at 
            ? new Date(msg.created_at).toLocaleTimeString() 
            : new Date().toLocaleTimeString()
        }))
        
        // Sort messages by timestamp (oldest first)
        messages.sort((a, b) => {
          const timeA = new Date(a.timestamp).getTime()
          const timeB = new Date(b.timestamp).getTime()
          return timeA - timeB
        })
        
        console.log(`✅ Loaded ${messages.length} messages for session ${sessionId}`)
        
        // Call parent callback with session messages
        onSessionSelect(sessionId, messages)
        onClose() // Close modal
      } else {
        throw new Error('Invalid response format')
      }
    } catch (err) {
      console.error('❌ Error loading session messages:', err)
      setError(err.message || 'Failed to load session messages')
    }
  }

  if (!isOpen) return null

  return (
    <div className="chat-history-modal-overlay" onClick={onClose}>
      <div className="chat-history-modal" onClick={(e) => e.stopPropagation()}>
        <div className="chat-history-modal-header">
          <h2>Chat History</h2>
          <button className="chat-history-modal-close" onClick={onClose}>
            ✕
          </button>
        </div>
        
        <div className="chat-history-modal-content">
          {isLoading && (
            <div className="chat-history-loading">
              <div className="typing-dots">
                <span className="typing-dot"></span>
                <span className="typing-dot"></span>
                <span className="typing-dot"></span>
              </div>
              <p>Loading chat history...</p>
            </div>
          )}
          
          {error && (
            <div className="chat-history-error">
              <p>❌ {error}</p>
              <button onClick={fetchChatHistory}>Retry</button>
            </div>
          )}
          
          {!isLoading && !error && sessions.length === 0 && (
            <div className="chat-history-empty">
              <p>No chat history found</p>
            </div>
          )}
          
          {!isLoading && !error && sessions.length > 0 && (
            <div className="chat-history-list">
              {sessions.map((session) => {
                const sessionDate = new Date(session.updated_at || session.created_at)
                const formattedDate = sessionDate.toLocaleDateString('en-US', { 
                  month: 'short', 
                  day: 'numeric', 
                  year: 'numeric' 
                })
                const formattedTime = sessionDate.toLocaleTimeString('en-US', { 
                  hour: '2-digit', 
                  minute: '2-digit' 
                })
                
                return (
                  <div 
                    key={session.session_id} 
                    className="chat-history-item"
                    onClick={() => handleSessionClick(session.session_id)}
                  >
                    <div className="chat-history-item-title">
                      {session.title}
                    </div>
                    <div className="chat-history-item-meta">
                      <span>{session.message_count} messages</span>
                      <span>•</span>
                      <span>{formattedDate}</span>
                      <span>•</span>
                      <span>{formattedTime}</span>
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

export default ChatHistoryModal
