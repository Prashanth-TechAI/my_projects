import { useState, useEffect } from 'react'

const AGENT_TYPES = {
  PAX: 'Pax',
  SEEDOIL: 'Seed Oil Sleuth',
  SNAPSHOT: 'Health Snapshot',
  TRUEHEALTHAGE: 'True Health Age'
}

function AgentSwitcher({ connectionDetails, currentRoomType, room }) {
  // Initialize with 'PAX' as default if currentRoomType is null
  const [selectedAgent, setSelectedAgent] = useState(currentRoomType || 'PAX')
  const [isSwitching, setIsSwitching] = useState(false)

  // Update selectedAgent when currentRoomType changes
  useEffect(() => {
    if (currentRoomType) {
      setSelectedAgent(currentRoomType)
    }
  }, [currentRoomType])

  const switchAgent = async () => {
    if (!room) {
      alert('Not connected to room')
      return
    }

    // Safety check: ensure selectedAgent is not null
    if (!selectedAgent) {
      alert('Please select an agent first')
      return
    }

    setIsSwitching(true)
    
    try {
      // Map agent type to switch message format expected by backend
      let switchMessage = ''
      
      switch(selectedAgent) {
        case 'PAX':
        case 'GENERAL':
          switchMessage = 'switch to pax'
          break
        case 'SEEDOIL':
        case 'RAG':
          switchMessage = 'switch to seedoil'
          break
        case 'SNAPSHOT':
          switchMessage = 'switch to snapshot'
          break
        case 'TRUEHEALTHAGE':
          switchMessage = 'switch to tha agent'
          break
        default:
          // Safety check: only call toLowerCase if selectedAgent is not null
          if (selectedAgent) {
            switchMessage = `switch to ${selectedAgent.toLowerCase()}`
          } else {
            alert('Invalid agent selection')
            setIsSwitching(false)
            return
          }
      }
      
      // Send JSON payload that the agent expects
      const payload = {
        msg: switchMessage,
        type: "agent_switch",
        is_need_welcome_message: true
      }
      
      console.log(`Sending agent switch command:`, payload)
      
      const encoder = new TextEncoder()
      const data = encoder.encode(JSON.stringify(payload))
      await room.localParticipant.publishData(data, { reliable: true })
      
      console.log(`Agent switch request sent: ${AGENT_TYPES[selectedAgent] || selectedAgent}`)
      
      setTimeout(() => {
        setIsSwitching(false)
      }, 1500)
      
    } catch (error) {
      console.error('Error switching agent:', error)
      alert(`Failed to switch agent: ${error.message}`)
      setIsSwitching(false)
    }
  }

  return (
    <div style={{
      padding: '15px',
      background: '#fff3cd',
      borderBottom: '1px solid #ffc107',
      display: 'flex',
      gap: '10px',
      alignItems: 'center'
    }}>
      <span style={{ fontSize: '14px', fontWeight: '500' }}>Switch Agent:</span>
      <select
        value={selectedAgent || 'PAX'}  // Default to 'PAX' if null
        onChange={(e) => setSelectedAgent(e.target.value)}
        disabled={isSwitching}
        style={{
          padding: '8px 12px',
          border: '1px solid #ddd',
          borderRadius: '4px',
          fontSize: '14px'
        }}
      >
        {Object.entries(AGENT_TYPES).map(([key, label]) => (
          <option key={key} value={key}>{label}</option>
        ))}
      </select>
      <button
        onClick={switchAgent}
        disabled={isSwitching}
        style={{ padding: '8px 16px' }}
      >
        {isSwitching ? 'Switching...' : 'Switch'}
      </button>
      <span style={{ fontSize: '13px', color: '#666', marginLeft: 'auto' }}>
        Current: <strong>{currentRoomType ? AGENT_TYPES[currentRoomType] : 'None'}</strong>
      </span>
    </div>
  )
}

export default AgentSwitcher

