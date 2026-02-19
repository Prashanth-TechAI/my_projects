import { useState, useEffect } from 'react'
import { Room } from 'livekit-client'

function ConnectionPage({ onConnectionSuccess }) {
  const [showSplash, setShowSplash] = useState(true)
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

  // Splash screen effect
  useEffect(() => {
    const timer = setTimeout(() => {
      setShowSplash(false)
    }, 500)
    return () => clearTimeout(timer)
  }, [])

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
      const apiUrl = backendUrl.replace(/\/$/, '')
      const response = await fetch(`${apiUrl}/api/connection-details`, {
        method: 'GET',
        headers,
      })

      const data = await response.json()

      if (data.code === 200) {
        localStorage.setItem('backend_api_url', backendUrl)
        
        const connectionDetails = data.data
        const livekitRoom = new Room()
        
        try {
          await livekitRoom.connect(connectionDetails.serverUrl, connectionDetails.participantToken)
          console.log('✅ Connected to LiveKit room')
          
          try {
            await livekitRoom.localParticipant.setMicrophoneEnabled(true)
            console.log('✅ Microphone enabled')
          } catch (micError) {
            console.warn('⚠️ Microphone error:', micError)
          }
          
          onConnectionSuccess(connectionDetails, backendUrl, livekitRoom)
        } catch (livekitError) {
          console.error('❌ LiveKit connection error:', livekitError)
          setError(`Failed to connect to LiveKit: ${livekitError.message}`)
          setIsLoading(false)
          try {
            livekitRoom.disconnect()
          } catch (e) {}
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

  if (showSplash) {
    return (
      <div style={{
        position: 'fixed',
        inset: 0,
        background: 'linear-gradient(135deg, #00A5E3 0%, #0088CC 100%)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        zIndex: 9999,
        animation: 'fadeOut 0.3s ease-in-out 0.2s forwards'
      }}>
        <div style={{
          width: '200px',
          height: '200px',
          background: 'white',
          borderRadius: '50px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          boxShadow: '0 20px 60px rgba(0,0,0,0.3)',
          animation: 'scaleIn 0.3s ease-out'
        }}>
          <svg width="140" height="140" viewBox="0 0 400 400">
            <defs>
              <linearGradient id="heartGrad" x1="0%" y1="0%" x2="0%" y2="100%">
                <stop offset="0%" stopColor="#00B8E6" />
                <stop offset="100%" stopColor="#0088CC" />
              </linearGradient>
            </defs>
            <path d="M200 350 C150 320 80 250 80 180 C80 130 115 100 150 100 C175 100 190 115 200 130 C210 115 225 100 250 100 C285 100 320 130 320 180 C320 250 250 320 200 350 Z" 
                  fill="url(#heartGrad)" />
            <ellipse cx="150" cy="145" rx="35" ry="40" fill="white" />
            <ellipse cx="250" cy="145" rx="35" ry="40" fill="white" />
            <circle cx="155" cy="150" r="18" fill="#1a1a1a" />
            <circle cx="245" cy="150" r="18" fill="#1a1a1a" />
            <circle cx="160" cy="145" r="8" fill="white" />
            <circle cx="250" cy="145" r="8" fill="white" />
            <path d="M140 175 Q145 170 150 175" stroke="#0088CC" strokeWidth="8" strokeLinecap="round" fill="none" />
            <path d="M240 175 Q245 170 250 175" stroke="#0088CC" strokeWidth="8" strokeLinecap="round" fill="none" />
            <ellipse cx="200" cy="195" rx="12" ry="15" fill="#FF9800" />
            <path d="M175 220 Q200 235 225 220" stroke="white" strokeWidth="10" strokeLinecap="round" fill="none" />
          </svg>
        </div>
        <style>{`
          @keyframes fadeOut {
            from { opacity: 1; }
            to { opacity: 0; visibility: hidden; }
          }
          @keyframes scaleIn {
            from { transform: scale(0.8); opacity: 0; }
            to { transform: scale(1); opacity: 1; }
          }
        `}</style>
      </div>
    )
  }

  return (
    <div style={{
      minHeight: '100vh',
      background: 'linear-gradient(135deg, #f5f7fa 0%, #e8eef5 100%)',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      padding: '40px 20px',
      fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
    }}>
      <div style={{
        width: '100%',
        maxWidth: '900px',
        background: 'white',
        borderRadius: '24px',
        boxShadow: '0 20px 60px rgba(0, 140, 204, 0.12)',
        overflow: 'hidden',
        animation: 'slideIn 0.4s ease-out'
      }}>
        {/* Header */}
        <div style={{
          background: 'linear-gradient(135deg, #00A5E3 0%, #0088CC 100%)',
          padding: '48px 60px',
          color: 'white',
          textAlign: 'center',
          position: 'relative',
          overflow: 'hidden'
        }}>
          <div style={{
            position: 'absolute',
            top: '-50px',
            right: '-50px',
            width: '200px',
            height: '200px',
            background: 'rgba(255,255,255,0.1)',
            borderRadius: '50%'
          }}></div>
          <div style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            gap: '20px',
            marginBottom: '16px',
            position: 'relative'
          }}>
            <div style={{
              width: '80px',
              height: '80px',
              background: 'white',
              borderRadius: '20px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              boxShadow: '0 8px 24px rgba(0,0,0,0.15)'
            }}>
              <svg width="56" height="56" viewBox="0 0 400 400">
                <defs>
                  <linearGradient id="hGrad" x1="0%" y1="0%" x2="0%" y2="100%">
                    <stop offset="0%" stopColor="#00B8E6" />
                    <stop offset="100%" stopColor="#0088CC" />
                  </linearGradient>
                </defs>
                <path d="M200 350 C150 320 80 250 80 180 C80 130 115 100 150 100 C175 100 190 115 200 130 C210 115 225 100 250 100 C285 100 320 130 320 180 C320 250 250 320 200 350 Z" 
                      fill="url(#hGrad)" />
                <ellipse cx="150" cy="145" rx="35" ry="40" fill="white" />
                <ellipse cx="250" cy="145" rx="35" ry="40" fill="white" />
                <circle cx="155" cy="150" r="18" fill="#1a1a1a" />
                <circle cx="245" cy="150" r="18" fill="#1a1a1a" />
                <circle cx="160" cy="145" r="8" fill="white" />
                <circle cx="250" cy="145" r="8" fill="white" />
                <path d="M140 175 Q145 170 150 175" stroke="#0088CC" strokeWidth="8" strokeLinecap="round" fill="none" />
                <path d="M240 175 Q245 170 250 175" stroke="#0088CC" strokeWidth="8" strokeLinecap="round" fill="none" />
                <ellipse cx="200" cy="195" rx="12" ry="15" fill="#FF9800" />
                <path d="M175 220 Q200 235 225 220" stroke="white" strokeWidth="10" strokeLinecap="round" fill="none" />
              </svg>
            </div>
            <h1 style={{
              fontSize: '42px',
              fontWeight: '700',
              margin: 0,
              letterSpacing: '-0.5px'
            }}>PAX</h1>
          </div>
          <p style={{
            fontSize: '18px',
            margin: 0,
            opacity: 0.95,
            fontWeight: '400'
          }}>Connect to your coaching session</p>
        </div>

        {/* Form */}
        <div style={{ padding: '48px 60px' }}>
          <div style={{
            display: 'grid',
            gridTemplateColumns: '1fr 1fr',
            gap: '24px'
          }}>
            {/* Backend URL - Full Width */}
            <div style={{ gridColumn: '1 / -1' }}>
              <label style={{
                display: 'block',
                fontSize: '14px',
                fontWeight: '600',
                color: '#333',
                marginBottom: '8px'
              }}>
                Backend API URL <span style={{ color: '#00A5E3' }}>*</span>
              </label>
              <input
                type="text"
                value={backendUrl}
                onChange={(e) => setBackendUrl(e.target.value)}
                placeholder="http://localhost:8000"
                disabled={isLoading}
                style={{
                  width: '100%',
                  padding: '14px 16px',
                  fontSize: '15px',
                  border: '2px solid #e0e7ef',
                  borderRadius: '12px',
                  outline: 'none',
                  transition: 'all 0.2s',
                  fontFamily: 'inherit'
                }}
                onFocus={(e) => e.target.style.borderColor = '#00A5E3'}
                onBlur={(e) => e.target.style.borderColor = '#e0e7ef'}
              />
              <small style={{ fontSize: '13px', color: '#64748b', marginTop: '6px', display: 'block' }}>
                FastAPI backend URL where all APIs are hosted
              </small>
            </div>

            {/* User Information */}
            <div>
              <label style={{
                display: 'block',
                fontSize: '14px',
                fontWeight: '600',
                color: '#333',
                marginBottom: '8px'
              }}>
                User ID <span style={{ color: '#00A5E3' }}>*</span>
              </label>
              <input
                type="text"
                value={userId}
                onChange={(e) => setUserId(e.target.value)}
                placeholder="test-user-123"
                disabled={isLoading}
                style={{
                  width: '100%',
                  padding: '14px 16px',
                  fontSize: '15px',
                  border: '2px solid #e0e7ef',
                  borderRadius: '12px',
                  outline: 'none',
                  transition: 'all 0.2s',
                  fontFamily: 'inherit'
                }}
                onFocus={(e) => e.target.style.borderColor = '#00A5E3'}
                onBlur={(e) => e.target.style.borderColor = '#e0e7ef'}
              />
            </div>

            <div>
              <label style={{
                display: 'block',
                fontSize: '14px',
                fontWeight: '600',
                color: '#333',
                marginBottom: '8px'
              }}>First Name</label>
              <input
                type="text"
                value={firstName}
                onChange={(e) => setFirstName(e.target.value)}
                placeholder="Test"
                disabled={isLoading}
                style={{
                  width: '100%',
                  padding: '14px 16px',
                  fontSize: '15px',
                  border: '2px solid #e0e7ef',
                  borderRadius: '12px',
                  outline: 'none',
                  transition: 'all 0.2s',
                  fontFamily: 'inherit'
                }}
                onFocus={(e) => e.target.style.borderColor = '#00A5E3'}
                onBlur={(e) => e.target.style.borderColor = '#e0e7ef'}
              />
            </div>

            <div>
              <label style={{
                display: 'block',
                fontSize: '14px',
                fontWeight: '600',
                color: '#333',
                marginBottom: '8px'
              }}>Last Name</label>
              <input
                type="text"
                value={lastName}
                onChange={(e) => setLastName(e.target.value)}
                placeholder="User"
                disabled={isLoading}
                style={{
                  width: '100%',
                  padding: '14px 16px',
                  fontSize: '15px',
                  border: '2px solid #e0e7ef',
                  borderRadius: '12px',
                  outline: 'none',
                  transition: 'all 0.2s',
                  fontFamily: 'inherit'
                }}
                onFocus={(e) => e.target.style.borderColor = '#00A5E3'}
                onBlur={(e) => e.target.style.borderColor = '#e0e7ef'}
              />
            </div>

            <div>
              <label style={{
                display: 'block',
                fontSize: '14px',
                fontWeight: '600',
                color: '#333',
                marginBottom: '8px'
              }}>Email</label>
              <input
                type="email"
                value={userEmail}
                onChange={(e) => setUserEmail(e.target.value)}
                placeholder="test@example.com"
                disabled={isLoading}
                style={{
                  width: '100%',
                  padding: '14px 16px',
                  fontSize: '15px',
                  border: '2px solid #e0e7ef',
                  borderRadius: '12px',
                  outline: 'none',
                  transition: 'all 0.2s',
                  fontFamily: 'inherit'
                }}
                onFocus={(e) => e.target.style.borderColor = '#00A5E3'}
                onBlur={(e) => e.target.style.borderColor = '#e0e7ef'}
              />
            </div>

            {/* Connection Settings */}
            <div>
              <label style={{
                display: 'block',
                fontSize: '14px',
                fontWeight: '600',
                color: '#333',
                marginBottom: '8px'
              }}>
                Device ID <span style={{ color: '#00A5E3' }}>*</span>
              </label>
              <input
                type="text"
                value={deviceId}
                onChange={(e) => setDeviceId(e.target.value)}
                placeholder="test-device-123"
                disabled={isLoading}
                style={{
                  width: '100%',
                  padding: '14px 16px',
                  fontSize: '15px',
                  border: '2px solid #e0e7ef',
                  borderRadius: '12px',
                  outline: 'none',
                  transition: 'all 0.2s',
                  fontFamily: 'inherit'
                }}
                onFocus={(e) => e.target.style.borderColor = '#00A5E3'}
                onBlur={(e) => e.target.style.borderColor = '#e0e7ef'}
              />
            </div>

            <div>
              <label style={{
                display: 'block',
                fontSize: '14px',
                fontWeight: '600',
                color: '#333',
                marginBottom: '8px'
              }}>
                Timezone <span style={{ color: '#00A5E3' }}>*</span>
              </label>
              <input
                type="text"
                value={timezone}
                onChange={(e) => setTimezone(e.target.value)}
                placeholder="America/New_York"
                disabled={isLoading}
                style={{
                  width: '100%',
                  padding: '14px 16px',
                  fontSize: '15px',
                  border: '2px solid #e0e7ef',
                  borderRadius: '12px',
                  outline: 'none',
                  transition: 'all 0.2s',
                  fontFamily: 'inherit'
                }}
                onFocus={(e) => e.target.style.borderColor = '#00A5E3'}
                onBlur={(e) => e.target.style.borderColor = '#e0e7ef'}
              />
            </div>

            <div>
              <label style={{
                display: 'block',
                fontSize: '14px',
                fontWeight: '600',
                color: '#333',
                marginBottom: '8px'
              }}>Device Type</label>
              <select 
                value={deviceType} 
                onChange={(e) => setDeviceType(e.target.value)}
                disabled={isLoading}
                style={{
                  width: '100%',
                  padding: '14px 16px',
                  fontSize: '15px',
                  border: '2px solid #e0e7ef',
                  borderRadius: '12px',
                  outline: 'none',
                  transition: 'all 0.2s',
                  fontFamily: 'inherit',
                  backgroundColor: 'white'
                }}
                onFocus={(e) => e.target.style.borderColor = '#00A5E3'}
                onBlur={(e) => e.target.style.borderColor = '#e0e7ef'}
              >
                <option value="1">iOS</option>
                <option value="2">Android</option>
              </select>
            </div>

            <div style={{ gridColumn: '1 / -1' }}>
              <label style={{
                display: 'block',
                fontSize: '14px',
                fontWeight: '600',
                color: '#333',
                marginBottom: '8px'
              }}>
                Firebase Token <span style={{ color: '#64748b', fontWeight: '400' }}>(optional)</span>
              </label>
              <input
                type="text"
                value={firebaseToken}
                onChange={(e) => setFirebaseToken(e.target.value)}
                placeholder="firebase_token"
                disabled={isLoading}
                style={{
                  width: '100%',
                  padding: '14px 16px',
                  fontSize: '15px',
                  border: '2px solid #e0e7ef',
                  borderRadius: '12px',
                  outline: 'none',
                  transition: 'all 0.2s',
                  fontFamily: 'inherit'
                }}
                onFocus={(e) => e.target.style.borderColor = '#00A5E3'}
                onBlur={(e) => e.target.style.borderColor = '#e0e7ef'}
              />
            </div>

            <div style={{ gridColumn: '1 / -1' }}>
              <label style={{
                display: 'block',
                fontSize: '14px',
                fontWeight: '600',
                color: '#333',
                marginBottom: '8px'
              }}>
                JWT Token <span style={{ color: '#64748b', fontWeight: '400' }}>(auto-generated if empty)</span>
              </label>
              <div style={{ display: 'flex', gap: '12px' }}>
                <input
                  type="text"
                  value={authToken}
                  onChange={(e) => setAuthToken(e.target.value)}
                  placeholder="Will auto-generate on connect"
                  disabled={isLoading}
                  style={{
                    flex: 1,
                    padding: '14px 16px',
                    fontSize: '15px',
                    border: '2px solid #e0e7ef',
                    borderRadius: '12px',
                    outline: 'none',
                    transition: 'all 0.2s',
                    fontFamily: 'inherit'
                  }}
                  onFocus={(e) => e.target.style.borderColor = '#00A5E3'}
                  onBlur={(e) => e.target.style.borderColor = '#e0e7ef'}
                />
                <button
                  type="button"
                  onClick={generateTestToken}
                  disabled={isLoading}
                  style={{
                    padding: '14px 28px',
                    fontSize: '15px',
                    fontWeight: '600',
                    color: '#0088CC',
                    background: '#e8f5fa',
                    border: '2px solid #0088CC',
                    borderRadius: '12px',
                    cursor: 'pointer',
                    transition: 'all 0.2s',
                    whiteSpace: 'nowrap',
                    fontFamily: 'inherit'
                  }}
                  onMouseEnter={(e) => {
                    e.target.style.background = '#0088CC'
                    e.target.style.color = 'white'
                  }}
                  onMouseLeave={(e) => {
                    e.target.style.background = '#e8f5fa'
                    e.target.style.color = '#0088CC'
                  }}
                >
                  🔑 Generate
                </button>
              </div>
            </div>
          </div>

          {/* Connect Button */}
          <button 
            onClick={connect} 
            disabled={isLoading}
            style={{
              width: '100%',
              marginTop: '32px',
              padding: '18px',
              fontSize: '16px',
              fontWeight: '600',
              color: 'white',
              background: isLoading ? '#94c5e0' : 'linear-gradient(135deg, #00A5E3 0%, #0088CC 100%)',
              border: 'none',
              borderRadius: '12px',
              cursor: isLoading ? 'not-allowed' : 'pointer',
              transition: 'all 0.3s',
              boxShadow: '0 4px 16px rgba(0, 165, 227, 0.3)',
              fontFamily: 'inherit',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: '10px'
            }}
            onMouseEnter={(e) => {
              if (!isLoading) {
                e.target.style.transform = 'translateY(-2px)'
                e.target.style.boxShadow = '0 6px 20px rgba(0, 165, 227, 0.4)'
              }
            }}
            onMouseLeave={(e) => {
              e.target.style.transform = 'translateY(0)'
              e.target.style.boxShadow = '0 4px 16px rgba(0, 165, 227, 0.3)'
            }}
          >
            {isLoading ? (
              <>
                <span style={{
                  width: '20px',
                  height: '20px',
                  border: '3px solid rgba(255,255,255,0.3)',
                  borderTopColor: 'white',
                  borderRadius: '50%',
                  animation: 'spin 0.8s linear infinite'
                }}></span>
                Connecting...
              </>
            ) : (
              <>
                <span style={{ fontSize: '20px' }}>🔌</span>
                Connect to Pax Coach
              </>
            )}
          </button>

          {error && (
            <div style={{
              marginTop: '20px',
              padding: '16px',
              background: '#fee',
              border: '2px solid #fcc',
              borderRadius: '12px',
              color: '#c33',
              fontSize: '14px',
              fontWeight: '500'
            }}>
              {error}
            </div>
          )}
        </div>
      </div>

      <style>{`
        @keyframes slideIn {
          from {
            opacity: 0;
            transform: translateY(20px);
          }
          to {
            opacity: 1;
            transform: translateY(0);
          }
        }
        @keyframes spin {
          to { transform: rotate(360deg); }
        }
      `}</style>
    </div>
  )
}

export default ConnectionPage