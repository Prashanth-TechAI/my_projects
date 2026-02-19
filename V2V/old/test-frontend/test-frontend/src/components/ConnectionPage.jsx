import { useState } from 'react'
import { Room } from 'livekit-client'

function ConnectionPage({ onConnectionSuccess }) {
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState(null)
  
  // Backend FastAPI URL - load from localStorage
  const [backendUrl, setBackendUrl] = useState(() => {
    return localStorage.getItem('backend_api_url') || 'http://localhost:8000'
  })
  
  // Connection headers
  const [deviceId, setDeviceId] = useState('test-device-123')
  const [timezone, setTimezone] = useState('America/New_York')
  const [deviceType, setDeviceType] = useState('2')
  const [firebaseToken, setFirebaseToken] = useState('')
  
  // User data
  const [userId, setUserId] = useState('test-user-123')
  const [firstName, setFirstName] = useState('Test')
  const [lastName, setLastName] = useState('User')
  const [userEmail, setUserEmail] = useState('test@example.com')
  
  // Auth token
  const [authToken, setAuthToken] = useState('')

  const generateTestToken = () => {
    const timestamp = Date.now()
    const tokenData = {
      userId: userId,
      firstName: firstName,
      lastName: lastName,
      email: userEmail,
      deviceId: deviceId,
      timestamp: timestamp
    }
    const tokenString = btoa(JSON.stringify(tokenData))
    setAuthToken(`test-token-${tokenString}`)
  }

  const connect = async () => {
    setIsLoading(true)
    setError(null)

    try {
      // Validate Backend URL
      if (!backendUrl || backendUrl.trim() === '') {
        setError('Backend API URL is required')
        setIsLoading(false)
        return
      }

      // Auto-generate token if empty
      if (!authToken || authToken.trim() === '') {
        generateTestToken()
        await new Promise(resolve => setTimeout(resolve, 100))
      }
      
      if (!deviceId || deviceId.trim() === '') {
        setError('Device ID is required')
        setIsLoading(false)
        return
      }
      
      if (!timezone || timezone.trim() === '') {
        setError('Timezone is required')
        setIsLoading(false)
        return
      }

      const tokenToUse = authToken || `test-token-${btoa(JSON.stringify({ userId, deviceId, timestamp: Date.now() }))}`

      const headers = {
        'device_id': deviceId,
        'timezone': timezone,
        'device_type': deviceType,
        'Authorization': `Bearer ${tokenToUse}`,
        'is-guest-user': '0',
      }

      if (firebaseToken && firebaseToken.trim() !== '') {
        headers['firebase_token'] = firebaseToken
      }

      // Call Backend FastAPI URL for connection details
      const apiUrl = backendUrl.replace(/\/$/, '') // Remove trailing slash
      const response = await fetch(`${apiUrl}/api/connection-details`, {
        method: 'GET',
        headers,
      })

      const data = await response.json()

      if (data.code === 200) {
        // Save Backend URL to localStorage
        localStorage.setItem('backend_api_url', backendUrl)
        
        // NOW CONNECT TO LIVEKIT ROOM IMMEDIATELY
        const connectionDetails = data.data
        const livekitRoom = new Room()
        
        try {
          // Connect to LiveKit room
          await livekitRoom.connect(connectionDetails.serverUrl, connectionDetails.participantToken)
          console.log('✅ Connected to LiveKit room')
          
          // Enable microphone
          try {
            await livekitRoom.localParticipant.setMicrophoneEnabled(true)
            console.log('✅ Microphone enabled')
          } catch (micError) {
            console.warn('⚠️ Microphone error:', micError)
            // Don't fail connection if mic fails
          }
          
          // Pass connection details AND connected room to parent
          onConnectionSuccess(connectionDetails, backendUrl, livekitRoom)
        } catch (livekitError) {
          console.error('❌ LiveKit connection error:', livekitError)
          setError(`Failed to connect to LiveKit: ${livekitError.message}`)
          setIsLoading(false)
          // Clean up room if connection failed
          try {
            livekitRoom.disconnect()
          } catch (e) {
            // Ignore cleanup errors
          }
        }
      } else {
        setError(`Connection failed: ${data.message || 'Unknown error'}`)
        setIsLoading(false)
      }
    } catch (err) {
      console.error('❌ Connection error:', err)
      setError(`Error: ${err.message}`)
      setIsLoading(false)
    }
  }

  return (
    <div className="connection-page">
      <div className="connection-card">
        <div className="connection-header">
          <div className="connection-logo">💙</div>
          <h1>Coach</h1>
          <p>Enter your backend API URL and connection details to Connect the Coach Application</p>
        </div>

        <div className="connection-form">
          {/* Backend API URL */}
          <div className="form-group">
            <label>Backend API URL <span className="required">*</span></label>
            <input
              type="text"
              value={backendUrl}
              onChange={(e) => setBackendUrl(e.target.value)}
              placeholder="http://localhost:8000"
              disabled={isLoading}
            />
            <small style={{ fontSize: '12px', color: 'var(--gray-500)', marginTop: '4px' }}>
              FastAPI backend URL where all APIs are hosted
            </small>
          </div>

          {/* User Information */}
          <div className="form-group">
            <label>User ID <span className="required">*</span></label>
            <input
              type="text"
              value={userId}
              onChange={(e) => setUserId(e.target.value)}
              placeholder="test-user-123"
              disabled={isLoading}
            />
          </div>

          <div className="form-group">
            <label>First Name</label>
            <input
              type="text"
              value={firstName}
              onChange={(e) => setFirstName(e.target.value)}
              placeholder="Test"
              disabled={isLoading}
            />
          </div>

          <div className="form-group">
            <label>Last Name</label>
            <input
              type="text"
              value={lastName}
              onChange={(e) => setLastName(e.target.value)}
              placeholder="User"
              disabled={isLoading}
            />
          </div>

          <div className="form-group">
            <label>Email</label>
            <input
              type="email"
              value={userEmail}
              onChange={(e) => setUserEmail(e.target.value)}
              placeholder="test@example.com"
              disabled={isLoading}
            />
          </div>

          {/* Connection Settings */}
          <div className="form-group">
            <label>Device ID <span className="required">*</span></label>
            <input
              type="text"
              value={deviceId}
              onChange={(e) => setDeviceId(e.target.value)}
              placeholder="test-device-123"
              disabled={isLoading}
            />
          </div>

          <div className="form-group">
            <label>Timezone <span className="required">*</span></label>
            <input
              type="text"
              value={timezone}
              onChange={(e) => setTimezone(e.target.value)}
              placeholder="America/New_York"
              disabled={isLoading}
            />
          </div>

          <div className="form-group">
            <label>Device Type</label>
            <select 
              value={deviceType} 
              onChange={(e) => setDeviceType(e.target.value)}
              disabled={isLoading}
            >
              <option value="1">iOS</option>
              <option value="2">Android</option>
            </select>
          </div>

          <div className="form-group">
            <label>Firebase Token <span className="optional">(optional)</span></label>
            <input
              type="text"
              value={firebaseToken}
              onChange={(e) => setFirebaseToken(e.target.value)}
              placeholder="firebase_token"
              disabled={isLoading}
            />
          </div>

          <div className="form-group">
            <label>JWT Token <span className="optional">(auto-generated if empty)</span></label>
            <div style={{ display: 'flex', gap: '10px' }}>
              <input
                type="text"
                value={authToken}
                onChange={(e) => setAuthToken(e.target.value)}
                placeholder="Will auto-generate on connect"
                disabled={isLoading}
                style={{ flex: 1 }}
              />
              <button
                type="button"
                onClick={generateTestToken}
                disabled={isLoading}
                className="btn-generate"
                style={{ padding: '14px 20px', whiteSpace: 'nowrap' }}
              >
                🔑 Generate
              </button>
            </div>
          </div>

          {/* Connect Button */}
          <button 
            onClick={connect} 
            disabled={isLoading} 
            className="btn-connect"
          >
            {isLoading ? (
              <>
                <span className="spinner"></span>
                Connecting...
              </>
            ) : (
              <>
                <span>🔌</span>
                Connect
              </>
            )}
          </button>

          {error && <div className="error-message">{error}</div>}
        </div>
      </div>
    </div>
  )
}

export default ConnectionPage