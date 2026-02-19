function HomePage({ connectionDetails, onAgentSelect, onDisconnect }) {
    const AGENTS = [
      { id: 'PAX', name: 'PAX', icon: '💙', color: '#4A90E2' },
      { id: 'SEEDOIL', name: 'Seed Oil', icon: '🔍', color: '#10B981' },
      { id: 'SNAPSHOT', name: 'Health Snapshot', icon: '📸', color: '#8B5CF6' },
      { id: 'TRUEHEALTHAGE', name: 'True Health', icon: '⏰', color: '#F59E0B' }
    ]
  
    return (
      <div className="home-page">
        {/* Header */}
        <div className="home-header">
          <div className="header-icon profile-icon">👤</div>
          <div className="header-icon notification-icon">🔔</div>
        </div>
  
        {/* Main Content */}
        <div className="home-content">
          <div className="welcome-section">
            <div className="pax-logo">💙</div>
            <h2>Hello, I am PAX.</h2>
            <p>Welcome to Coach</p>
          </div>
        </div>
  
        {/* Bottom Navigation */}
        <div className="agents-grid">
          {AGENTS.map((agent) => (
            <button
              key={agent.id}
              className={`agent-button ${agent.id.toLowerCase()}`}
              onClick={() => onAgentSelect(agent.id)}
            >
              <div className="agent-icon">{agent.icon}</div>
              <div className="agent-name">{agent.name}</div>
            </button>
          ))}
        </div>
  
        {/* Hidden disconnect button for debugging */}
        <button 
          className="btn-disconnect-home" 
          onClick={onDisconnect}
          style={{ 
            position: 'absolute', 
            top: '20px', 
            right: '80px',
            padding: '8px 16px',
            background: '#FEE2E2',
            color: '#991B1B',
            border: '1px solid #FCA5A5',
            borderRadius: '8px',
            cursor: 'pointer',
            fontSize: '12px',
            fontWeight: '600'
          }}
        >
          Disconnect
        </button>
      </div>
    )
  }
  
  export default HomePage