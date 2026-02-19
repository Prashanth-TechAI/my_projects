import { useState, useEffect } from 'react'

function HomePage({ connectionDetails, onAgentSelect, onDisconnect }) {
  const [emotion, setEmotion] = useState('happy')
  
  // Emotion cycling effect
  useEffect(() => {
    const emotionCycle = () => {
      return setInterval(() => {
        if (Math.random() > 0.7) {
          setEmotion('blink')
          setTimeout(() => setEmotion('happy'), 200)
        } else if (Math.random() > 0.85) {
          setEmotion('thinking')
          setTimeout(() => setEmotion('happy'), 1500)
        }
      }, 3000)
    }

    const interval = emotionCycle()
    return () => clearInterval(interval)
  }, [])

  const renderPaxHeart = (size = 180) => {
    const eyeY = emotion === 'blink' ? 155 : 145
    const eyeHeight = emotion === 'blink' ? 8 : 40
    const mouthPath = emotion === 'thinking' 
      ? 'M185 220 Q200 225 215 220' 
      : 'M175 220 Q200 235 225 220'

    return (
      <svg width={size} height={size} viewBox="0 0 400 400" style={{ filter: `drop-shadow(0 ${size/30}px ${size/15}px rgba(0, 165, 227, 0.3))` }}>
        <defs>
          <linearGradient id="heartGradient" x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stopColor="#00B8E6" />
            <stop offset="100%" stopColor="#0088CC" />
          </linearGradient>
        </defs>
        <path 
          d="M200 350 C150 320 80 250 80 180 C80 130 115 100 150 100 C175 100 190 115 200 130 C210 115 225 100 250 100 C285 100 320 130 320 180 C320 250 250 320 200 350 Z" 
          fill="url(#heartGradient)" 
        />
        <ellipse cx="150" cy={eyeY} rx="35" ry={eyeHeight} fill="white" />
        <ellipse cx="250" cy={eyeY} rx="35" ry={eyeHeight} fill="white" />
        {emotion !== 'blink' && (
          <>
            <circle cx="155" cy="150" r="18" fill="#1a1a1a" />
            <circle cx="160" cy="145" r="8" fill="white" />
            <circle cx="245" cy="150" r="18" fill="#1a1a1a" />
            <circle cx="250" cy="145" r="8" fill="white" />
          </>
        )}
        <path d="M140 175 Q145 170 150 175" stroke="#0088CC" strokeWidth="8" strokeLinecap="round" fill="none" />
        <path d="M240 175 Q245 170 250 175" stroke="#0088CC" strokeWidth="8" strokeLinecap="round" fill="none" />
        <ellipse cx="200" cy="195" rx="12" ry="15" fill="#FF9800" />
        <path d={mouthPath} stroke="white" strokeWidth="10" strokeLinecap="round" fill="none" />
      </svg>
    )
  }

  // Icon components matching the mobile app design
  const SeedOilIcon = ({ size = 64 }) => (
    <svg width={size} height={size} viewBox="0 0 100 100">
      <defs>
        <linearGradient id="seedGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#10B981" />
          <stop offset="100%" stopColor="#059669" />
        </linearGradient>
      </defs>
      <circle cx="50" cy="50" r="45" fill="url(#seedGrad)" />
      <circle cx="50" cy="35" r="12" fill="white" opacity="0.9" />
      <ellipse cx="50" cy="55" rx="18" ry="25" fill="white" opacity="0.9" />
      <path d="M50 30 Q40 45 50 60 Q60 45 50 30" fill="#059669" />
    </svg>
  )

  const SnapshotIcon = ({ size = 64 }) => (
    <svg width={size} height={size} viewBox="0 0 100 100">
      <defs>
        <linearGradient id="snapGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#8B5CF6" />
          <stop offset="100%" stopColor="#7C3AED" />
        </linearGradient>
      </defs>
      <circle cx="50" cy="50" r="45" fill="url(#snapGrad)" />
      <rect x="25" y="30" width="50" height="40" rx="5" fill="white" opacity="0.3" />
      <circle cx="50" cy="50" r="15" fill="white" opacity="0.9" />
      <circle cx="50" cy="50" r="10" fill="url(#snapGrad)" />
      <circle cx="70" cy="35" r="4" fill="white" opacity="0.9" />
    </svg>
  )

  const TrueHealthIcon = ({ size = 64 }) => (
    <svg width={size} height={size} viewBox="0 0 100 100">
      <defs>
        <linearGradient id="healthGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#F59E0B" />
          <stop offset="100%" stopColor="#D97706" />
        </linearGradient>
      </defs>
      <circle cx="50" cy="50" r="45" fill="url(#healthGrad)" />
      <circle cx="50" cy="50" r="35" stroke="white" strokeWidth="4" fill="none" opacity="0.9" />
      <path d="M50 25 L50 50 L65 60" stroke="white" strokeWidth="4" strokeLinecap="round" fill="none" opacity="0.9" />
    </svg>
  )

  const StrideStrongIcon = ({ size = 64 }) => (
    <svg width={size} height={size} viewBox="0 0 100 100">
      <defs>
        <linearGradient id="strideGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#EF4444" />
          <stop offset="100%" stopColor="#DC2626" />
        </linearGradient>
      </defs>
      <circle cx="50" cy="50" r="45" fill="url(#strideGrad)" />
      <circle cx="45" cy="30" r="8" fill="white" opacity="0.9" />
      <path d="M45 38 L45 55 L35 70" stroke="white" strokeWidth="5" strokeLinecap="round" fill="none" opacity="0.9" />
      <path d="M45 50 L60 45 L65 60" stroke="white" strokeWidth="5" strokeLinecap="round" fill="none" opacity="0.9" />
      <path d="M45 55 L55 75" stroke="white" strokeWidth="5" strokeLinecap="round" fill="none" opacity="0.9" />
    </svg>
  )

  const getAgentIcon = (id, size) => {
    switch(id) {
      case 'PAX': return renderPaxHeart(size)
      case 'SEEDOIL': return <SeedOilIcon size={size} />
      case 'SNAPSHOT': return <SnapshotIcon size={size} />
      case 'TRUEHEALTHAGE': return <TrueHealthIcon size={size} />
      case 'STRIDESTRONG': return <StrideStrongIcon size={size} />
      default: return null
    }
  }

  return (
    <div style={{
      minHeight: '100vh',
      background: 'white',
      display: 'flex',
      flexDirection: 'column',
      fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
      position: 'relative'
    }}>
      {/* Header */}
      <div style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        padding: '20px 40px',
        borderBottom: '1px solid #f0f0f0'
      }}>
        <div style={{ width: '40px' }}></div>
        <div style={{
          fontSize: '17px',
          fontWeight: '600',
          color: '#1a1a1a'
        }}>Home Page</div>
        <div style={{ display: 'flex', gap: '12px' }}>
          <button style={{
            width: '40px',
            height: '40px',
            borderRadius: '50%',
            border: 'none',
            background: '#f8f9fa',
            cursor: 'pointer',
            fontSize: '18px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            transition: 'all 0.2s'
          }}>
            🔔
          </button>
          <button style={{
            width: '40px',
            height: '40px',
            borderRadius: '50%',
            border: 'none',
            background: '#f8f9fa',
            cursor: 'pointer',
            fontSize: '18px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            transition: 'all 0.2s'
          }}>
            👤
          </button>
        </div>
      </div>

      {/* Main Content */}
      <div style={{
        flex: 1,
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '60px 20px 40px',
        maxWidth: '700px',
        margin: '0 auto',
        width: '100%'
      }}>
        {/* Animated Pax Heart */}
        <div style={{
          marginBottom: '40px',
          animation: 'floatAnimation 3s ease-in-out infinite'
        }}>
          {renderPaxHeart(200)}
        </div>

        {/* Welcome Text */}
        <h1 style={{
          fontSize: '28px',
          fontWeight: '600',
          color: '#1a1a1a',
          margin: '0 0 12px 0',
          textAlign: 'center'
        }}>
          Hello, I am PAX.
        </h1>
        <p style={{
          fontSize: '16px',
          color: '#6b7280',
          margin: '0 0 60px 0',
          textAlign: 'center'
        }}>
          Welcome to Coach
        </p>

        {/* Bottom Icons Navigation - 5 icons in a row */}
        <div style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          gap: '24px',
          width: '100%',
          maxWidth: '600px'
        }}>
          {/* Seed Oil */}
          <button
            onClick={() => onAgentSelect('SEEDOIL')}
            style={{
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              gap: '8px',
              background: 'transparent',
              border: 'none',
              cursor: 'pointer',
              transition: 'all 0.3s',
              padding: '8px'
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.transform = 'scale(1.1)'
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.transform = 'scale(1)'
            }}
          >
            <SeedOilIcon size={56} />
            <span style={{
              fontSize: '12px',
              fontWeight: '500',
              color: '#6b7280',
              marginTop: '4px'
            }}>Seed Oil</span>
          </button>

          {/* Health Snapshot */}
          <button
            onClick={() => onAgentSelect('SNAPSHOT')}
            style={{
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              gap: '8px',
              background: 'transparent',
              border: 'none',
              cursor: 'pointer',
              transition: 'all 0.3s',
              padding: '8px'
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.transform = 'scale(1.1)'
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.transform = 'scale(1)'
            }}
          >
            <SnapshotIcon size={56} />
            <span style={{
              fontSize: '12px',
              fontWeight: '500',
              color: '#6b7280',
              marginTop: '4px'
            }}>Snapshot</span>
          </button>

          {/* PAX - Center, Larger */}
          <button
            onClick={() => onAgentSelect('PAX')}
            style={{
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              gap: '8px',
              background: 'transparent',
              border: 'none',
              cursor: 'pointer',
              transition: 'all 0.3s',
              padding: '8px'
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.transform = 'scale(1.1)'
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.transform = 'scale(1)'
            }}
          >
            <div style={{
              width: '80px',
              height: '80px',
              borderRadius: '50%',
              background: 'linear-gradient(135deg, #00A5E3 0%, #0088CC 100%)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              boxShadow: '0 8px 24px rgba(0, 165, 227, 0.4)',
              position: 'relative'
            }}>
              {renderPaxHeart(56)}
            </div>
            <span style={{
              fontSize: '13px',
              fontWeight: '600',
              color: '#00A5E3',
              marginTop: '4px'
            }}>PAX</span>
          </button>

          {/* True Health Age */}
          <button
            onClick={() => onAgentSelect('TRUEHEALTHAGE')}
            style={{
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              gap: '8px',
              background: 'transparent',
              border: 'none',
              cursor: 'pointer',
              transition: 'all 0.3s',
              padding: '8px'
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.transform = 'scale(1.1)'
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.transform = 'scale(1)'
            }}
          >
            <TrueHealthIcon size={56} />
            <span style={{
              fontSize: '12px',
              fontWeight: '500',
              color: '#6b7280',
              marginTop: '4px'
            }}>True Health</span>
          </button>

          {/* StrideStrong */}
          <button
            onClick={() => onAgentSelect('STRIDESTRONG')}
            style={{
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              gap: '8px',
              background: 'transparent',
              border: 'none',
              cursor: 'pointer',
              transition: 'all 0.3s',
              padding: '8px'
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.transform = 'scale(1.1)'
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.transform = 'scale(1)'
            }}
          >
            <StrideStrongIcon size={56} />
            <span style={{
              fontSize: '12px',
              fontWeight: '500',
              color: '#6b7280',
              marginTop: '4px'
            }}>StrideStrong</span>
          </button>
        </div>

        {/* Continue Button */}
        <button
          onClick={() => onAgentSelect('PAX')}
          style={{
            width: '100%',
            maxWidth: '500px',
            marginTop: '60px',
            padding: '16px 32px',
            fontSize: '16px',
            fontWeight: '600',
            color: 'white',
            background: 'linear-gradient(135deg, #00A5E3 0%, #0088CC 100%)',
            border: 'none',
            borderRadius: '30px',
            cursor: 'pointer',
            transition: 'all 0.3s',
            boxShadow: '0 4px 16px rgba(0, 165, 227, 0.3)',
            fontFamily: 'inherit'
          }}
          onMouseEnter={(e) => {
            e.target.style.transform = 'translateY(-2px)'
            e.target.style.boxShadow = '0 6px 20px rgba(0, 165, 227, 0.4)'
          }}
          onMouseLeave={(e) => {
            e.target.style.transform = 'translateY(0)'
            e.target.style.boxShadow = '0 4px 16px rgba(0, 165, 227, 0.3)'
          }}
        >
          Continue
        </button>
      </div>

      {/* Disconnect Button */}
      <button 
        onClick={onDisconnect}
        style={{ 
          position: 'absolute', 
          top: '20px', 
          left: '20px',
          padding: '8px 16px',
          background: '#fee2e2',
          color: '#991b1b',
          border: '2px solid #fca5a5',
          borderRadius: '8px',
          cursor: 'pointer',
          fontSize: '13px',
          fontWeight: '600',
          fontFamily: 'inherit',
          transition: 'all 0.2s'
        }}
      >
        Disconnect
      </button>

      <style>{`
        @keyframes floatAnimation {
          0%, 100% {
            transform: translateY(0px);
          }
          50% {
            transform: translateY(-12px);
          }
        }
      `}</style>
    </div>
  )
}

export default HomePage