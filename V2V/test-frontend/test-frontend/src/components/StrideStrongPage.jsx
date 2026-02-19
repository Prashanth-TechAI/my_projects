import { useEffect, useState, useRef, useCallback } from 'react'
import FloatingPaxAgent from './FloatingPaxAgent'
import { RoomEvent } from 'livekit-client'

function StrideStrongPage({ connectionDetails, room, onBack, onNavigationIntent }) {
  // View state: 'dashboard' | 'map' | 'goal-setup'
  const [currentView, setCurrentView] = useState('dashboard')
  
  // Session state
  const [sessionStatus, setSessionStatus] = useState('stopped') // 'stopped' | 'running' | 'paused'
  const [backendSessionState, setBackendSessionState] = useState(null)
  const [currentDistance, setCurrentDistance] = useState(0.0) // km
  const [currentPace, setCurrentPace] = useState(6.5) // min/km
  const [elapsedTime, setElapsedTime] = useState(0) // seconds
  const [currentSteps, setCurrentSteps] = useState(0)
  const [currentCalories, setCurrentCalories] = useState(0)
  
  // Flag to track if live coaching JSONs should be sent (only when goal is set)
  const [shouldSendLiveCoaching, setShouldSendLiveCoaching] = useState(false)
  const shouldSendLiveCoachingRef = useRef(false) // Use ref for immediate access in callbacks
  
  // Target state (null when not set)
  const [targetDistance, setTargetDistance] = useState(null) // stored in miles - null when not set
  const [targetPace, setTargetPace] = useState(null) // stored as min/mile - null when not set
  const [targetSteps, setTargetSteps] = useState(null)
  const [targetCalories, setTargetCalories] = useState(null)
  const [targetTime, setTargetTime] = useState(null) // seconds
  const [sessionType, setSessionType] = useState('running') // 'running' | 'workout'
  const [goalType, setGoalType] = useState('distance') // 'distance' | 'time' | 'calories' | 'steps'
  const [isMoving, setIsMoving] = useState(true)
  const [updateType, setUpdateType] = useState('pace_coaching_update')
  const [milestonesReached, setMilestonesReached] = useState([])
  const [lastMilestone, setLastMilestone] = useState(0.0)
  const [sessionSummary, setSessionSummary] = useState(null)
  const [showSummary, setShowSummary] = useState(false)
  const [notification, setNotification] = useState(null)
  
  // Map canvas refs
  const mapCanvasRef = useRef(null)
  const mapPathRef = useRef([]) // Store path points for drawing
  const mapAnimationRef = useRef(null)
  
  // Refs for intervals and state
  const intervalRef = useRef(null)
  const dataIntervalRef = useRef(null)
  const timerIntervalRef = useRef(null)
  const initialUpdateTimeoutRef = useRef(null)
  const sessionIdRef = useRef(null)
  const sessionStatusRef = useRef('stopped')
  const shouldSendUpdatesRef = useRef(false)
  const pauseStopTimestampRef = useRef(0)
  const currentDistanceRef = useRef(0.0)
  const elapsedTimeRef = useRef(0)
  const currentStepsRef = useRef(0)
  const currentPaceRef = useRef(6.5)
  const currentCaloriesRef = useRef(0)
  const updateCountRef = useRef(0)
  const pausedTimeRef = useRef(0)
  const targetUpdatesRef = useRef(10)
  
  // Extract device_id from participant identity
  const getDeviceId = () => {
    if (room && room.localParticipant && room.localParticipant.identity) {
      const identity = room.localParticipant.identity
      if (identity.includes('_device_')) {
        const parts = identity.split('_device_')
        if (parts.length === 2) {
          return parts[1]
        }
      }
    }
    return connectionDetails?.user?.deviceId || 'test-device-123'
  }
  
  const userId = connectionDetails?.user?.userId || 'test-user-123'

  // Generate running data
  const generateRandomRunningData = () => {
    if (updateCountRef.current === 0) {
      targetUpdatesRef.current = 10
    }
    
    const currentUpdate = updateCountRef.current + 1
    const totalUpdates = targetUpdatesRef.current
    const progressRatio = Math.min(currentUpdate / totalUpdates, 1.0)
    
    const timeIncrement = 30
    const newElapsedTime = elapsedTimeRef.current + timeIncrement
    const elapsedMinutes = newElapsedTime / 60.0
    
    let newDistance = 0
    let newSteps = 0
    let newCalories = 0
    
    // If no target set, use incremental values
    if (!targetDistance && !targetCalories && !targetTime && !targetSteps) {
      // No target - just increment gradually
      newDistance = currentDistanceRef.current + 0.1 // ~100m per 30s
      newSteps = currentStepsRef.current + 120 // ~120 steps per 30s
      newCalories = currentCaloriesRef.current + 7 // ~7 cal per 30s
    } else {
      // With target - calculate based on goal type
      // Note: targetDistance is in miles, but newDistance is calculated in km for internal use
      if (goalType === 'distance' && targetDistance) {
        // Convert targetDistance from miles to km for calculation
        const targetDistanceKm = targetDistance / 0.621371
        newDistance = Math.min(targetDistanceKm * progressRatio, targetDistanceKm)
      } else if (goalType === 'calories' && targetCalories) {
        newCalories = Math.min(targetCalories * progressRatio, targetCalories)
        const estimatedKm = (newCalories / 70)
        // Convert targetDistance from miles to km for comparison
        const targetDistanceKm = targetDistance ? targetDistance / 0.621371 : estimatedKm
        newDistance = Math.min(estimatedKm, targetDistanceKm)
      } else if (goalType === 'time' && targetTime) {
        const timeProgress = Math.min(targetTime * progressRatio, targetTime)
        // targetPace is in min/mile, convert to min/km for calculation
        const targetPaceMinPerKm = targetPace ? targetPace * 0.621371 : 7.0 // Default ~7 min/km
        const estimatedKm = timeProgress / (targetPaceMinPerKm * 60)
        // Convert targetDistance from miles to km for comparison
        const targetDistanceKm = targetDistance ? targetDistance / 0.621371 : estimatedKm
        newDistance = Math.min(estimatedKm, targetDistanceKm)
      } else if (goalType === 'steps' && targetSteps) {
        newSteps = Math.min(targetSteps * progressRatio, targetSteps)
        const estimatedKm = newSteps / 1300 // ~1300 steps per km
        // Convert targetDistance from miles to km for comparison
        const targetDistanceKm = targetDistance ? targetDistance / 0.621371 : estimatedKm
        newDistance = Math.min(estimatedKm, targetDistanceKm)
      }
      
      // Calculate other metrics proportionally
      if (goalType !== 'steps' && targetSteps) {
        newSteps = Math.min(targetSteps * progressRatio, targetSteps)
      } else if (goalType === 'steps') {
        // Steps already calculated above
    } else {
        newSteps = Math.floor(newDistance * 1300) // Estimate from distance
      }
      
      if (goalType !== 'calories' && targetCalories) {
        newCalories = Math.min(targetCalories * progressRatio, targetCalories)
      } else if (goalType === 'calories') {
        // Calories already calculated above
      } else {
        newCalories = Math.floor(newDistance * 70) // Estimate from distance
      }
    }
    
    // Calculate pace (min/mile) - convert distance to miles first
    const newDistanceMiles = newDistance * 0.621371 // Convert km to miles
    const newPace = elapsedMinutes > 0 && newDistanceMiles > 0 
      ? elapsedMinutes / newDistanceMiles 
      : (currentPaceRef.current / 0.621371) // Convert current pace from min/km to min/mile
    
    updateCountRef.current++
    
    return {
      current_distance_miles: newDistanceMiles,
      current_pace_min_per_mile: newPace,
      elapsed_time_seconds: newElapsedTime,
      current_steps: Math.floor(newSteps),
      current_calories: Math.floor(newCalories),
      is_moving: isMoving
    }
  }

  // Publish session control
  const publishSessionControl = async (session_intent) => {
    const deviceId = getDeviceId()
    const payload = {
      type: 'running_session_control',
      session_intent: session_intent,
      status: 'success',
      session_id: sessionIdRef.current,
      device_id: deviceId,
      user_id: userId
    }

    try {
      const encoder = new TextEncoder()
      const data = encoder.encode(JSON.stringify(payload))
      await room.localParticipant.publishData(data, { reliable: true })
      console.log(`📤 [SESSION_CONTROL] Published ${session_intent}:`, payload)
    } catch (error) {
      console.error(`❌ Error publishing session control (${session_intent}):`, error)
    }
  }

  // Publish running update - targets are null when not set
  const publishRunningUpdate = async (status = null) => {
    console.log('📤 [PUBLISH] ========== publishRunningUpdate CALLED ==========')
    console.log('📤 [PUBLISH] Input status parameter:', status)
    console.log('📤 [PUBLISH] Current sessionStatusRef:', sessionStatusRef.current)
    
    if (!room || !room.localParticipant) {
      console.warn('⚠️ [PUBLISH] Room not available, cannot publish running update')
      return
    }

    // Determine status from current session state
    let currentStatus = status
    if (status === null || status === 'active') {
      if (sessionStatusRef.current === 'running') {
        currentStatus = 'active'
      } else if (sessionStatusRef.current === 'paused') {
        currentStatus = 'pause'
      } else if (sessionStatusRef.current === 'stopped') {
        currentStatus = 'stop'
      } else {
        currentStatus = 'active'
      }
    }
    
    // Block if stopped
    if (currentStatus === 'stop' && sessionStatusRef.current === 'stopped') {
      console.log('⏹️ [PUBLISH] BLOCKED - session is stopped, not sending updates')
      return
    }
    
    // Block if trying to send active but session is not running
    if (currentStatus === 'active' && sessionStatusRef.current !== 'running') {
      console.log('⏸️ [PUBLISH] BLOCKED - trying to send active but session is:', sessionStatusRef.current)
      return
    }
    
    // Generate data based on current status
    let runningData
    if (currentStatus === 'active' && sessionStatusRef.current === 'running') {
      if (isMoving) {
        runningData = generateRandomRunningData()
      } else {
        // User is NOT moving - freeze progress (distance, steps, calories stay same)
        // Only time continues to increment - convert to miles
        const timeIncrement = 30 // 30 seconds per update
        const currentDistanceMiles = currentDistanceRef.current * 0.621371
        const currentPaceMinPerMile = currentPaceRef.current / 0.621371 // Convert pace from min/km to min/mile
        runningData = {
          current_distance_miles: currentDistanceMiles,  // Frozen - no change
          current_pace_min_per_mile: currentPaceMinPerMile,
          elapsed_time_seconds: elapsedTimeRef.current + timeIncrement,  // Time still increments
          current_steps: currentStepsRef.current,  // Frozen - no change
          current_calories: currentCaloriesRef.current,  // Frozen - no change
          is_moving: false
        }
      }
    } else {
      // Use current state for pause/stop (frozen metrics) - convert to miles
      const currentDistanceMiles = currentDistanceRef.current * 0.621371
      const currentPaceMinPerMile = currentPaceRef.current / 0.621371 // Convert pace from min/km to min/mile
      runningData = {
        current_distance_miles: currentDistanceMiles,
        current_pace_min_per_mile: currentPaceMinPerMile,
        elapsed_time_seconds: elapsedTimeRef.current,
        current_steps: currentStepsRef.current,
        current_calories: currentCaloriesRef.current,
        is_moving: sessionStatusRef.current === 'running'
      }
    }
    
    const deviceId = getDeviceId()
    
    // Build payload - targets are null when not set (not omitted)
    const payload = {
      type: 'pace_coaching_update',
      data: {
        device_id: deviceId,
        user_id: userId,
        session_id: sessionIdRef.current,
        session_type: sessionType,
        status: currentStatus,
        goal_type: goalType,
        is_moving: isMoving ? runningData.is_moving : false,
        current_progress: {
          current_steps: runningData.current_steps,
          current_distance_miles: runningData.current_distance_miles,
          current_time_seconds: runningData.elapsed_time_seconds,
          current_calories: runningData.current_calories
        },
        // Always include target fields, set to null when not set (already in miles)
        target_distance_miles: targetDistance,
        target_time: targetTime,
        target_calories: targetCalories,
        target_steps: targetSteps
      }
    }

    // Final check for active status
    if (status === 'active') {
      if (!shouldSendUpdatesRef.current) {
        console.log('⏸️ [PUBLISH] ❌ ABSOLUTE FINAL BLOCK - shouldSendUpdatesRef is false')
        return
      }
      if (sessionStatusRef.current !== 'running') {
        console.log('⏸️ [PUBLISH] ❌ ABSOLUTE FINAL BLOCK - session status is:', sessionStatusRef.current)
        return
      }
    }

    try {
      const encoder = new TextEncoder()
      const data = encoder.encode(JSON.stringify(payload))
      
      console.log('📤 [SENT] ========== SENDING JSON TO BACKEND ==========')
      console.log('📤 [SENT] Full payload:', JSON.stringify(payload, null, 2))
      console.log('📤 [SENT] Status:', currentStatus)
      
      // Send via WebRTC (LiveKit data channel)
      await room.localParticipant.publishData(data, { reliable: true })
      
      console.log(`📤 [SENT] ✅ Successfully published via WebRTC (status: ${currentStatus}):`, {
        device_id: deviceId,
        distance_miles: runningData.current_distance_miles,
        pace_min_per_mile: runningData.current_pace_min_per_mile,
        time: runningData.elapsed_time_seconds,
        steps: runningData.current_steps,
        calories: runningData.current_calories
      })
      
      // Update local state (convert miles back to km for internal storage)
      elapsedTimeRef.current = runningData.elapsed_time_seconds
      setElapsedTime(runningData.elapsed_time_seconds)
      
      if (isMoving) {
        // Convert miles back to km for internal storage
        currentDistanceRef.current = runningData.current_distance_miles / 0.621371
        currentPaceRef.current = runningData.current_pace_min_per_mile * 0.621371 // Convert pace back to min/km
      currentStepsRef.current = runningData.current_steps
        currentCaloriesRef.current = runningData.current_calories

        setCurrentDistance(runningData.current_distance_miles / 0.621371)
        setCurrentPace(runningData.current_pace_min_per_mile * 0.621371)
      setCurrentSteps(runningData.current_steps)
        setCurrentCalories(runningData.current_calories)
      }
    } catch (error) {
      console.error('❌ Error publishing running update:', error)
    }
  }

  // Start session
  const startSession = useCallback(async () => {
    console.log('✅ [BUTTON_START] ========== START SESSION BUTTON CLICKED ==========')
    
    if (!sessionIdRef.current) {
      sessionIdRef.current = `session_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`
    }
    
    shouldSendUpdatesRef.current = true
    pauseStopTimestampRef.current = 0
    updateCountRef.current = 0
    targetUpdatesRef.current = 10
    
    sessionStatusRef.current = 'running'
    setSessionStatus('running')
    
    // Reset metrics
    currentDistanceRef.current = 0.0
    elapsedTimeRef.current = 0
    currentStepsRef.current = 0
    currentCaloriesRef.current = 0
    currentPaceRef.current = 6.5
    
    setCurrentDistance(0.0)
    setElapsedTime(0)
    setCurrentSteps(0)
    setCurrentCalories(0)
    setCurrentPace(6.5)
    setMilestonesReached([])
    setLastMilestone(0.0)
    
    // Reset map path
    mapPathRef.current = []
    drawMap()
    
    // Start data update interval (30 seconds)
    if (dataIntervalRef.current) {
      clearInterval(dataIntervalRef.current)
    }
    dataIntervalRef.current = setInterval(() => {
      if (sessionStatusRef.current !== 'running') {
        return
      }
      
      // Check if target reached
      // Note: currentDistanceRef is in km, targetDistance is in miles - convert for comparison
      let targetReached = false
      if (goalType === 'distance' && targetDistance) {
        const targetDistanceKm = targetDistance / 0.621371 // Convert miles to km
        if (currentDistanceRef.current >= targetDistanceKm * 0.99) {
          targetReached = true
        }
      } else if (goalType === 'calories' && targetCalories && currentCaloriesRef.current >= targetCalories * 0.99) {
        targetReached = true
      } else if (goalType === 'steps' && targetSteps && currentStepsRef.current >= targetSteps * 0.99) {
        targetReached = true
      } else if (goalType === 'time' && targetTime && elapsedTimeRef.current >= targetTime * 0.99) {
        targetReached = true
      }
      
      if (targetReached) {
        console.log('🎯 Target reached! Stopping data updates.')
      clearInterval(dataIntervalRef.current)
      dataIntervalRef.current = null
        return
    }
    
      // Only send live coaching JSONs if shouldSendLiveCoaching is true
      if (shouldSendLiveCoachingRef.current) {
        // Use async IIFE to properly handle promise
        (async () => {
          try {
            await publishRunningUpdate('active')
            console.log('✅ [SESSION] Sent periodic "active" status via WebRTC (30s interval)')
          } catch (error) {
            console.error('❌ [SESSION] Error sending periodic active status:', error)
          }
        })()
      } else {
        console.log('⏭️ [SESSION] Skipping live coaching JSON - no goal set')
      }
    }, 30000)
    
    // Start timer interval (1 second)
    if (timerIntervalRef.current) {
      clearInterval(timerIntervalRef.current)
    }
    timerIntervalRef.current = setInterval(() => {
      if (sessionStatusRef.current === 'running') {
        setElapsedTime(prev => {
          const newTime = prev + 1
          elapsedTimeRef.current = newTime
          return newTime
        })
      }
    }, 1000)
    
    // Send initial updates only if live coaching is enabled
    if (shouldSendLiveCoachingRef.current) {
      // First send 'start' status
      await publishRunningUpdate('start')
      console.log('✅ [SESSION] Sent initial "start" status via WebRTC')
      
      // Immediately send first 'active' status (distance=0, time=0)
      // Wait a small delay to ensure start is processed first
      setTimeout(async () => {
        try {
          await publishRunningUpdate('active')
          console.log('✅ [SESSION] Sent first "active" status via WebRTC (distance=0, time=0) - first coaching update')
        } catch (error) {
          console.error('❌ [SESSION] Error sending first active status:', error)
        }
      }, 200)
    } else {
      console.log('✅ Running session started (NO live coaching - regular run tracking)')
  }
  }, [goalType, targetDistance, targetCalories, targetSteps, targetTime, isMoving, sessionType, publishRunningUpdate])

  // Pause session
  const pauseSession = async () => {
    pausedTimeRef.current = elapsedTimeRef.current
    shouldSendUpdatesRef.current = false
    sessionStatusRef.current = 'paused'
    setSessionStatus('paused')
    
    if (timerIntervalRef.current) {
      clearInterval(timerIntervalRef.current)
      timerIntervalRef.current = null
    }
    
    // Send pause update
    await publishRunningUpdate('pause')
    console.log('⏸️ Running session paused')
  }

  // Resume session
  const resumeSession = async () => {
    shouldSendUpdatesRef.current = true
    pauseStopTimestampRef.current = 0
    sessionStatusRef.current = 'running'
    setSessionStatus('running')
    
    // Restart timer
    if (timerIntervalRef.current) {
      clearInterval(timerIntervalRef.current)
    }
    timerIntervalRef.current = setInterval(() => {
      if (sessionStatusRef.current === 'running') {
        setElapsedTime(prev => {
          const newTime = prev + 1
          elapsedTimeRef.current = newTime
          return newTime
        })
      }
    }, 1000)
    
    // Restart data interval if needed
    if (!dataIntervalRef.current) {
    dataIntervalRef.current = setInterval(() => {
        if (sessionStatusRef.current !== 'running') {
          return
        }
        // Use async IIFE to properly handle promise
        (async () => {
          try {
            if (shouldSendLiveCoachingRef.current) {
              await publishRunningUpdate('active')
              console.log('✅ [SESSION] Sent periodic "active" status via WebRTC (resume - 30s interval)')
      }
          } catch (error) {
            console.error('❌ [SESSION] Error sending periodic active status:', error)
          }
        })()
      }, 30000)
    }
    
    await publishRunningUpdate('resume')
    console.log('▶️ Running session resumed')
  }

  // Stop session
  const stopSession = async () => {
    shouldSendUpdatesRef.current = false
    pauseStopTimestampRef.current = Date.now()
    sessionStatusRef.current = 'stopped'
    setSessionStatus('stopped')
    
    if (dataIntervalRef.current) {
      clearInterval(dataIntervalRef.current)
      dataIntervalRef.current = null
    }
    if (timerIntervalRef.current) {
      clearInterval(timerIntervalRef.current)
      timerIntervalRef.current = null
    }
    
    // Send stop update
    await publishRunningUpdate('stop')
    
    // Show summary
    const finalSummary = {
      finalSteps: currentSteps,
      finalDistance: currentDistance,
      finalTime: elapsedTime,
      finalPace: currentPace,
      finalCalories: currentCalories,
      targetSteps: targetSteps,
      targetDistance: targetDistance,
      targetCalories: targetCalories,
      targetTime: targetTime,
      sessionId: sessionIdRef.current
    }
    setSessionSummary(finalSummary)
    setShowSummary(true)
    
    // Reset after delay
    setTimeout(() => {
      setCurrentDistance(0.0)
      setElapsedTime(0)
      setCurrentSteps(0)
      setCurrentCalories(0)
      currentDistanceRef.current = 0.0
      elapsedTimeRef.current = 0
      currentStepsRef.current = 0
      currentCaloriesRef.current = 0
      setShowSummary(false)
      setSessionSummary(null)
      sessionIdRef.current = null
      mapPathRef.current = []
      drawMap()
    }, 5000)
    
    console.log('🛑 Running session stopped')
  }

  // Format time
  const formatTime = (seconds) => {
    const mins = Math.floor(seconds / 60)
    const secs = seconds % 60
    return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`
  }

  // Format pace
  const formatPace = (pace) => {
    if (!pace) return '--:--'
    const mins = Math.floor(pace)
    const secs = Math.floor((pace - mins) * 60)
    return `${mins}:${secs.toString().padStart(2, '0')}`
  }

  // Draw map on canvas
  const drawMap = useCallback(() => {
    const canvas = mapCanvasRef.current
    if (!canvas) return
    
    // Set canvas size based on container
    const container = canvas.parentElement
    if (container) {
      canvas.width = container.clientWidth
      canvas.height = container.clientHeight || 400
    }
    
    const ctx = canvas.getContext('2d')
    const width = canvas.width
    const height = canvas.height
    
    // Clear canvas
    ctx.clearRect(0, 0, width, height)
    
    // Draw background (light gray)
    ctx.fillStyle = '#f5f5f5'
    ctx.fillRect(0, 0, width, height)
    
    // Draw grid lines
    ctx.strokeStyle = '#e0e0e0'
    ctx.lineWidth = 1
    for (let i = 0; i < width; i += 50) {
      ctx.beginPath()
      ctx.moveTo(i, 0)
      ctx.lineTo(i, height)
      ctx.stroke()
    }
    for (let i = 0; i < height; i += 50) {
      ctx.beginPath()
      ctx.moveTo(0, i)
      ctx.lineTo(width, i)
      ctx.stroke()
    }
    
    // Draw path if running
    if (mapPathRef.current.length > 1 && sessionStatusRef.current === 'running') {
      ctx.strokeStyle = '#4A90E2'
      ctx.lineWidth = 3
      ctx.beginPath()
      ctx.moveTo(mapPathRef.current[0].x, mapPathRef.current[0].y)
      for (let i = 1; i < mapPathRef.current.length; i++) {
        ctx.lineTo(mapPathRef.current[i].x, mapPathRef.current[i].y)
      }
      ctx.stroke()
      
      // Draw current position
      const currentPos = mapPathRef.current[mapPathRef.current.length - 1]
      ctx.fillStyle = '#4A90E2'
      ctx.beginPath()
      ctx.arc(currentPos.x, currentPos.y, 8, 0, Math.PI * 2)
      ctx.fill()
      ctx.strokeStyle = '#fff'
      ctx.lineWidth = 2
      ctx.stroke()
    }
    
    // Draw start point
    if (mapPathRef.current.length > 0) {
      const startPos = mapPathRef.current[0]
      ctx.fillStyle = '#10b981'
      ctx.beginPath()
      ctx.arc(startPos.x, startPos.y, 6, 0, Math.PI * 2)
      ctx.fill()
    }
  }, [])

  // Initialize canvas on mount and when view changes to map
  useEffect(() => {
    if (currentView === 'map' && mapCanvasRef.current) {
      drawMap()
    }
  }, [currentView, drawMap])

  // Update map path when running
  useEffect(() => {
    if (sessionStatus === 'running' && mapCanvasRef.current && currentView === 'map') {
      const canvas = mapCanvasRef.current
      // Ensure canvas is sized
      const container = canvas.parentElement
      if (container) {
        canvas.width = container.clientWidth
        canvas.height = container.clientHeight || 400
      }
      const width = canvas.width
      const height = canvas.height
      
      // Initialize path if empty
      if (mapPathRef.current.length === 0) {
        mapPathRef.current = [{ x: width * 0.2, y: height * 0.5 }]
        drawMap()
      }
      
      // Add new point every second (simulate movement)
      const interval = setInterval(() => {
        if (sessionStatusRef.current === 'running') {
          const lastPoint = mapPathRef.current[mapPathRef.current.length - 1]
          const angle = Math.random() * Math.PI * 2
          const distance = 2 + Math.random() * 3
          const newPoint = {
            x: Math.max(10, Math.min(width - 10, lastPoint.x + Math.cos(angle) * distance)),
            y: Math.max(10, Math.min(height - 10, lastPoint.y + Math.sin(angle) * distance))
          }
          mapPathRef.current.push(newPoint)
          
          // Keep only last 500 points
          if (mapPathRef.current.length > 500) {
            mapPathRef.current.shift()
          }
          
          drawMap()
        }
      }, 1000)
      
      mapAnimationRef.current = interval
      
      return () => {
        if (interval) clearInterval(interval)
      }
    } else {
      if (mapAnimationRef.current) {
        clearInterval(mapAnimationRef.current)
        mapAnimationRef.current = null
      }
    }
  }, [sessionStatus, drawMap])
            
  // Handle session control from backend
  const handleSessionControlUpdate = useCallback((data) => {
    console.log('📥 [RECEIVED] ========== JSON RECEIVED FROM BACKEND ==========')
    console.log('📥 [RECEIVED] Full data:', JSON.stringify(data, null, 2))
    
    const { type, session_intent, running_session, status } = data
    
    if (type !== 'running_session_control') {
      return
    }
    
    if (status !== 'success' || !running_session) {
      return
    }
    
    // Show notification
    switch (session_intent) {
      case 'start_session':
        setNotification({
          type: 'start',
          message: 'Backend wants to start your running session. Please click "Start" button to begin.',
          sessionData: running_session
        })
        sessionIdRef.current = running_session.session_id
        break
      case 'pause_session':
        setNotification({
          type: 'pause',
          message: 'Backend wants to pause your running session. Please click "Pause" button to pause.',
          sessionData: running_session
        })
        break
      case 'resume_session':
        setNotification({
          type: 'resume',
          message: 'Backend wants to resume your running session. Please click "Resume" button to continue.',
          sessionData: running_session
        })
        break
      case 'stop_session':
        setNotification({
          type: 'stop',
          message: 'Backend wants to stop your running session. Please click "Stop" button to end the session.',
          sessionData: running_session
        })
        break
    }
  }, [])

  // Setup event listeners
  useEffect(() => {
    if (!room) return

    const handleDataReceived = (message, participant, kind, topic) => {
      try {
        const decoder = new TextDecoder()
        const messageText = decoder.decode(message)
        const data = JSON.parse(messageText)
        
        if (topic === 'running_session_control' || data.type === 'running_session_control') {
          handleSessionControlUpdate(data)
        }
      } catch (error) {
        console.error('❌ Error handling data:', error)
      }
    }

    room.on(RoomEvent.DataReceived, handleDataReceived)

    return () => {
      room.off(RoomEvent.DataReceived, handleDataReceived)
    }
  }, [room, handleSessionControlUpdate])

  // Sync refs with state
  useEffect(() => {
    shouldSendLiveCoachingRef.current = shouldSendLiveCoaching
  }, [shouldSendLiveCoaching])
  
  useEffect(() => {
    currentDistanceRef.current = currentDistance
  }, [currentDistance])
  useEffect(() => {
    elapsedTimeRef.current = elapsedTime
  }, [elapsedTime])
  useEffect(() => {
    currentStepsRef.current = currentSteps
  }, [currentSteps])
  useEffect(() => {
    currentCaloriesRef.current = currentCalories
  }, [currentCalories])

  // Notification debug
  useEffect(() => {
    if (notification) {
      console.log('🔔 [NOTIFICATION_UI] Notification state changed:', notification)
    }
  }, [notification])

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (dataIntervalRef.current) clearInterval(dataIntervalRef.current)
      if (timerIntervalRef.current) clearInterval(timerIntervalRef.current)
      if (mapAnimationRef.current) clearInterval(mapAnimationRef.current)
            }
  }, [])

  // Handle start from dashboard (no target) - NO live coaching JSONs
  const handleStartSession = () => {
    // Reset targets to null
    setTargetDistance(null)
    setTargetTime(null)
    setTargetCalories(null)
    setTargetSteps(null)
    setGoalType('distance')
    setShouldSendLiveCoaching(false) // NO live coaching for regular start
    shouldSendLiveCoachingRef.current = false // Update ref immediately
    setCurrentView('map')
  }

  // Handle start from goal setup (with targets) - WITH live coaching JSONs
  const handleStartWithGoal = () => {
    setShouldSendLiveCoaching(true) // Enable live coaching when goal is set
    shouldSendLiveCoachingRef.current = true // Update ref immediately
    setCurrentView('map')
    // Auto-start session after navigating to map
    setTimeout(async () => {
            if (sessionStatusRef.current === 'stopped') {
        await startSession()
            }
    }, 500)
        }

  // Handle navigation intents from App.jsx
  const handleNavigationAction = useCallback((action) => {
    console.log('🧭 [STRIDE] Navigation action received:', action)
    
    switch (action.action) {
      case 'navigate_dashboard':
        console.log('🧭 [STRIDE] Navigating to dashboard')
        setCurrentView('dashboard')
        break
        
      case 'navigate_goal_setup':
        console.log('🧭 [STRIDE] Navigating to goal-setup page')
        setCurrentView('goal-setup')
        break
        
      case 'pause_session':
        console.log('🧭 [STRIDE] Auto-pausing session')
        if (sessionStatus === 'running') {
          pauseSession()
        }
        break
        
      case 'resume_session':
        console.log('🧭 [STRIDE] Auto-resuming session')
        if (sessionStatus === 'paused') {
          resumeSession()
        }
        break
        
      case 'stop_session':
        console.log('🧭 [STRIDE] Auto-stopping session')
        if (sessionStatus === 'running' || sessionStatus === 'paused') {
          stopSession()
        }
        break
    }
  }, [sessionStatus, startSession, pauseSession, resumeSession, stopSession])

  // Register navigation handler with parent
  useEffect(() => {
    if (onNavigationIntent) {
      onNavigationIntent(handleNavigationAction)
    }
  }, [onNavigationIntent, handleNavigationAction])

  // Render Dashboard View
  const renderDashboard = () => (
    <div style={{
      minHeight: '100vh',
      background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
      padding: '20px'
    }}>
      <div style={{
        maxWidth: '600px',
        margin: '0 auto',
        paddingTop: '40px'
      }}>
      {/* Header */}
        <div style={{
          display: 'flex',
          alignItems: 'center',
          marginBottom: '40px',
          color: 'white'
        }}>
          <button
            onClick={onBack}
            style={{
              background: 'rgba(255, 255, 255, 0.2)',
              border: 'none',
              color: 'white',
              fontSize: '24px',
              padding: '8px 16px',
              borderRadius: '8px',
              cursor: 'pointer',
              marginRight: '16px'
            }}
          >
          ←
        </button>
          <h1 style={{ margin: 0, fontSize: '28px', fontWeight: '700' }}>
            🏃 Stride Strong
          </h1>
        </div>

        {/* Main Action Cards */}
        <div style={{
          display: 'grid',
          gridTemplateColumns: '1fr 1fr',
          gap: '20px',
          marginBottom: '40px'
        }}>
          {/* Start Session Card */}
          <div
            onClick={handleStartSession}
            style={{
              background: 'white',
              borderRadius: '16px',
              padding: '30px',
              cursor: 'pointer',
              boxShadow: '0 10px 30px rgba(0, 0, 0, 0.2)',
              transition: 'transform 0.2s, box-shadow 0.2s',
              textAlign: 'center'
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.transform = 'translateY(-5px)'
              e.currentTarget.style.boxShadow = '0 15px 40px rgba(0, 0, 0, 0.3)'
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.transform = 'translateY(0)'
              e.currentTarget.style.boxShadow = '0 10px 30px rgba(0, 0, 0, 0.2)'
            }}
          >
            <div style={{
              fontSize: '48px',
              marginBottom: '16px'
            }}>
              🏃
        </div>
            <h3 style={{
              margin: '0 0 8px 0',
              fontSize: '20px',
              color: '#333',
              fontWeight: '600'
            }}>
              Start Session
            </h3>
            <p style={{
              margin: 0,
              fontSize: '14px',
              color: '#666'
            }}>
              Begin running without a specific goal
            </p>
      </div>

          {/* Set Running Goal Card */}
          <div
            onClick={() => setCurrentView('goal-setup')}
            style={{
              background: 'white',
              borderRadius: '16px',
              padding: '30px',
              cursor: 'pointer',
              boxShadow: '0 10px 30px rgba(0, 0, 0, 0.2)',
              transition: 'transform 0.2s, box-shadow 0.2s',
              textAlign: 'center'
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.transform = 'translateY(-5px)'
              e.currentTarget.style.boxShadow = '0 15px 40px rgba(0, 0, 0, 0.3)'
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.transform = 'translateY(0)'
              e.currentTarget.style.boxShadow = '0 10px 30px rgba(0, 0, 0, 0.2)'
            }}
          >
            <div style={{
              fontSize: '48px',
              marginBottom: '16px'
            }}>
              🎯
            </div>
            <h3 style={{
              margin: '0 0 8px 0',
              fontSize: '20px',
              color: '#333',
              fontWeight: '600'
            }}>
              Set Running Goal
            </h3>
            <p style={{
              margin: 0,
              fontSize: '14px',
              color: '#666'
            }}>
              Set targets and track your progress
            </p>
          </div>
        </div>
      </div>
    </div>
  )

  // Render Goal Setup View
  const renderGoalSetup = () => (
    <div style={{
      minHeight: '100vh',
      background: '#f5f5f5',
      padding: '20px'
    }}>
      <div style={{
        maxWidth: '600px',
        margin: '0 auto',
        background: 'white',
        borderRadius: '16px',
        padding: '30px',
        boxShadow: '0 4px 6px rgba(0, 0, 0, 0.1)'
      }}>
        {/* Header */}
        <div style={{
          display: 'flex',
          alignItems: 'center',
          marginBottom: '30px'
        }}>
          <button
            onClick={() => setCurrentView('dashboard')}
            style={{
              background: '#f0f0f0',
              border: 'none',
              fontSize: '24px',
              padding: '8px 16px',
              borderRadius: '8px',
              cursor: 'pointer',
              marginRight: '16px'
            }}
          >
            ←
          </button>
          <h2 style={{ margin: 0, fontSize: '24px', fontWeight: '700' }}>
            Set Running Goal
          </h2>
          </div>
          
        {/* Session Type */}
        <div style={{ marginBottom: '24px' }}>
          <label style={{
            display: 'block',
            marginBottom: '8px',
            fontSize: '14px',
            fontWeight: '600',
            color: '#333'
          }}>
            Session Type
          </label>
          <select
            value={sessionType}
            onChange={(e) => setSessionType(e.target.value)}
            style={{
              width: '100%',
              padding: '12px',
              border: '2px solid #e0e0e0',
              borderRadius: '8px',
              fontSize: '16px'
            }}
          >
            <option value="running">Running</option>
            <option value="workout">Workout</option>
          </select>
          </div>
          
        {/* Goal Type */}
        <div style={{ marginBottom: '24px' }}>
          <label style={{
            display: 'block',
            marginBottom: '8px',
            fontSize: '14px',
            fontWeight: '600',
            color: '#333'
          }}>
            Goal Type
          </label>
          <select
            value={goalType}
            onChange={(e) => setGoalType(e.target.value)}
            style={{
              width: '100%',
              padding: '12px',
              border: '2px solid #e0e0e0',
              borderRadius: '8px',
              fontSize: '16px'
            }}
          >
            <option value="distance">Distance</option>
            <option value="time">Time</option>
            <option value="calories">Calories</option>
            <option value="steps">Steps</option>
          </select>
          </div>
          
        {/* Target Inputs */}
        {goalType === 'distance' && (
          <div style={{ marginBottom: '24px' }}>
            <label style={{
              display: 'block',
              marginBottom: '8px',
              fontSize: '14px',
              fontWeight: '600',
              color: '#333'
            }}>
              Target Distance (miles)
            </label>
            <input
              type="number"
              value={targetDistance || ''}
              onChange={(e) => setTargetDistance(e.target.value ? parseFloat(e.target.value) : null)}
              min="0"
              step="0.1"
              placeholder="Enter target distance"
              style={{
                width: '100%',
                padding: '12px',
                border: '2px solid #e0e0e0',
                borderRadius: '8px',
                fontSize: '16px'
              }}
            />
          </div>
        )}

        {goalType === 'time' && (
          <div style={{ marginBottom: '24px' }}>
            <label style={{
              display: 'block',
              marginBottom: '8px',
              fontSize: '14px',
              fontWeight: '600',
              color: '#333'
            }}>
              Target Time (seconds)
            </label>
            <input
              type="number"
              value={targetTime || ''}
              onChange={(e) => setTargetTime(e.target.value ? parseFloat(e.target.value) : null)}
              min="0"
              step="1"
              placeholder="Enter target time"
              style={{
                width: '100%',
                padding: '12px',
                border: '2px solid #e0e0e0',
                borderRadius: '8px',
                fontSize: '16px'
              }}
            />
        </div>
        )}

        {goalType === 'calories' && (
          <div style={{ marginBottom: '24px' }}>
            <label style={{
              display: 'block',
              marginBottom: '8px',
              fontSize: '14px',
              fontWeight: '600',
              color: '#333'
            }}>
              Target Calories
            </label>
              <input
                type="number"
              value={targetCalories || ''}
              onChange={(e) => setTargetCalories(e.target.value ? parseInt(e.target.value) : null)}
                min="0"
              placeholder="Enter target calories"
              style={{
                width: '100%',
                padding: '12px',
                border: '2px solid #e0e0e0',
                borderRadius: '8px',
                fontSize: '16px'
              }}
              />
            </div>
        )}

        {goalType === 'steps' && (
          <div style={{ marginBottom: '24px' }}>
            <label style={{
              display: 'block',
              marginBottom: '8px',
              fontSize: '14px',
              fontWeight: '600',
              color: '#333'
            }}>
              Target Steps
            </label>
              <input
                type="number"
              value={targetSteps || ''}
              onChange={(e) => setTargetSteps(e.target.value ? parseInt(e.target.value) : null)}
                min="0"
              placeholder="Enter target steps"
              style={{
                width: '100%',
                padding: '12px',
                border: '2px solid #e0e0e0',
                borderRadius: '8px',
                fontSize: '16px'
              }}
              />
            </div>
        )}

        {/* Target Pace */}
        <div style={{ marginBottom: '24px' }}>
          <label style={{
            display: 'block',
            marginBottom: '8px',
            fontSize: '14px',
            fontWeight: '600',
            color: '#333'
          }}>
            Target Pace (min/mile) - Optional
          </label>
              <input
                type="number"
            value={targetPace || ''}
            onChange={(e) => setTargetPace(e.target.value ? parseFloat(e.target.value) : null)}
                min="0"
            step="0.1"
            placeholder="Enter target pace (optional)"
            style={{
              width: '100%',
              padding: '12px',
              border: '2px solid #e0e0e0',
              borderRadius: '8px',
              fontSize: '16px'
            }}
              />
            </div>

        {/* Is Moving Toggle */}
        <div style={{ marginBottom: '30px' }}>
          <label style={{
            display: 'flex',
            alignItems: 'center',
            gap: '12px',
            fontSize: '14px',
            fontWeight: '600',
            color: '#333',
            cursor: 'pointer'
          }}>
            <input
              type="checkbox"
              checked={isMoving}
              onChange={(e) => setIsMoving(e.target.checked)}
              style={{
                width: '20px',
                height: '20px',
                cursor: 'pointer'
              }}
            />
            <span>Is Moving (for testing)</span>
          </label>
          </div>

        {/* Start Running Button */}
        <button
          onClick={handleStartWithGoal}
          style={{
            width: '100%',
            padding: '16px',
            background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
            color: 'white',
            border: 'none',
            borderRadius: '12px',
            fontSize: '18px',
            fontWeight: '600',
            cursor: 'pointer',
            boxShadow: '0 4px 6px rgba(0, 0, 0, 0.1)',
            transition: 'transform 0.2s'
          }}
          onMouseEnter={(e) => e.currentTarget.style.transform = 'scale(1.02)'}
          onMouseLeave={(e) => e.currentTarget.style.transform = 'scale(1)'}
        >
          Start Running
        </button>
      </div>
    </div>
  )

  // Render Map Running View
  const renderMapRunning = () => (
    <div style={{
      minHeight: '100vh',
      background: '#f5f5f5',
      display: 'flex',
      flexDirection: 'column'
    }}>
      {/* Header */}
      <div style={{
        background: 'white',
        padding: '16px 20px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        boxShadow: '0 2px 4px rgba(0, 0, 0, 0.1)'
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
          <button
            onClick={() => {
              if (sessionStatus === 'running' || sessionStatus === 'paused') {
                if (window.confirm('Stop session and return to dashboard?')) {
                  stopSession()
                  setCurrentView('dashboard')
                }
              } else {
                setCurrentView('dashboard')
              }
            }}
            style={{
              background: 'transparent',
              border: 'none',
              fontSize: '24px',
              cursor: 'pointer',
              padding: '4px 8px'
            }}
          >
            ←
          </button>
          <h2 style={{ margin: 0, fontSize: '20px', fontWeight: '600' }}>
            Start Session
          </h2>
        </div>
        <select
          value={sessionType}
          onChange={(e) => setSessionType(e.target.value)}
          disabled={sessionStatus === 'running' || sessionStatus === 'paused'}
          style={{
            padding: '8px 12px',
            border: '2px solid #e0e0e0',
            borderRadius: '8px',
            fontSize: '14px',
            cursor: sessionStatus === 'running' || sessionStatus === 'paused' ? 'not-allowed' : 'pointer'
          }}
        >
          <option value="running">Run</option>
          <option value="trail">Trail Run</option>
          <option value="walk">Walk</option>
          <option value="hike">Hike</option>
        </select>
      </div>

      {/* Notification Banner */}
      {notification && (
        <div style={{
          padding: '16px 20px',
          margin: '0 20px 20px 20px',
          background: notification.type === 'start' ? 'linear-gradient(135deg, #10b981, #059669)' :
                      notification.type === 'pause' ? 'linear-gradient(135deg, #f59e0b, #d97706)' :
                      notification.type === 'resume' ? 'linear-gradient(135deg, #3b82f6, #2563eb)' :
                      'linear-gradient(135deg, #ef4444, #dc2626)',
          color: 'white',
          borderRadius: '12px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          boxShadow: '0 4px 6px rgba(0, 0, 0, 0.1)'
        }}>
          <div style={{ flex: 1 }}>
            <div style={{ fontWeight: '600', marginBottom: '4px' }}>
              {notification.type === 'start' && '🏃 START SESSION REQUEST'}
              {notification.type === 'pause' && '⏸️ PAUSE SESSION REQUEST'}
              {notification.type === 'resume' && '▶️ RESUME SESSION REQUEST'}
              {notification.type === 'stop' && '🛑 STOP SESSION REQUEST'}
            </div>
            <div style={{ fontSize: '14px', opacity: 0.95 }}>
              {notification.message}
            </div>
          </div>
          <button
            onClick={() => setNotification(null)}
            style={{
              background: 'rgba(255, 255, 255, 0.2)',
              border: 'none',
              color: 'white',
              padding: '8px 12px',
              borderRadius: '6px',
              cursor: 'pointer',
              marginLeft: '16px'
            }}
          >
            ✕
          </button>
        </div>
      )}

      {/* Map Canvas */}
      <div style={{
        flex: 1,
        background: 'white',
        margin: '0 20px 20px 20px',
        borderRadius: '12px',
        overflow: 'hidden',
        boxShadow: '0 2px 4px rgba(0, 0, 0, 0.1)',
        position: 'relative',
        minHeight: '400px'
      }}>
        <canvas
          ref={(canvas) => {
            mapCanvasRef.current = canvas
            if (canvas) {
              // Set initial size
              const container = canvas.parentElement
              if (container) {
                canvas.width = container.clientWidth
                canvas.height = container.clientHeight || 400
              }
              // Draw initial map
              setTimeout(() => drawMap(), 50)
            }
          }}
          style={{
            width: '100%',
            height: '100%',
            display: 'block'
          }}
        />
      </div>

      {/* Metrics Grid */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(3, 1fr)',
        gap: '12px',
        padding: '0 20px 20px 20px'
      }}>
        <div style={{
          background: 'white',
          padding: '16px',
          borderRadius: '12px',
          textAlign: 'center',
          boxShadow: '0 2px 4px rgba(0, 0, 0, 0.1)'
        }}>
          <div style={{ fontSize: '12px', color: '#666', marginBottom: '4px' }}>Time</div>
          <div style={{ fontSize: '20px', fontWeight: '600', color: '#333' }}>
            {formatTime(elapsedTime)}
          </div>
        </div>
        <div style={{
          background: 'white',
          padding: '16px',
          borderRadius: '12px',
          textAlign: 'center',
          boxShadow: '0 2px 4px rgba(0, 0, 0, 0.1)'
        }}>
          <div style={{ fontSize: '12px', color: '#666', marginBottom: '4px' }}>Pace (Min)</div>
          <div style={{ fontSize: '20px', fontWeight: '600', color: '#333' }}>
            {formatPace(currentPace)}
          </div>
        </div>
        <div style={{
          background: 'white',
          padding: '16px',
          borderRadius: '12px',
          textAlign: 'center',
          boxShadow: '0 2px 4px rgba(0, 0, 0, 0.1)'
        }}>
          <div style={{ fontSize: '12px', color: '#666', marginBottom: '4px' }}>Distance (Mile)</div>
          <div style={{ fontSize: '20px', fontWeight: '600', color: '#333' }}>
            {(currentDistance * 0.621371).toFixed(2)}
          </div>
        </div>
        <div style={{
          background: 'white',
          padding: '16px',
          borderRadius: '12px',
          textAlign: 'center',
          boxShadow: '0 2px 4px rgba(0, 0, 0, 0.1)'
        }}>
          <div style={{ fontSize: '12px', color: '#666', marginBottom: '4px' }}>Steps</div>
          <div style={{ fontSize: '20px', fontWeight: '600', color: '#333' }}>
            {currentSteps}
          </div>
        </div>
        <div style={{
          background: 'white',
          padding: '16px',
          borderRadius: '12px',
          textAlign: 'center',
          boxShadow: '0 2px 4px rgba(0, 0, 0, 0.1)'
        }}>
          <div style={{ fontSize: '12px', color: '#666', marginBottom: '4px' }}>Calories (KCAL)</div>
          <div style={{ fontSize: '20px', fontWeight: '600', color: '#333' }}>
            {currentCalories}
          </div>
        </div>
        <div style={{
          background: 'white',
          padding: '16px',
          borderRadius: '12px',
          textAlign: 'center',
          boxShadow: '0 2px 4px rgba(0, 0, 0, 0.1)'
        }}>
          <div style={{ fontSize: '12px', color: '#666', marginBottom: '4px' }}>Status</div>
          <div style={{ fontSize: '20px', fontWeight: '600', color: '#333' }}>
            {sessionStatus === 'running' ? 'Active' : sessionStatus === 'paused' ? 'Paused' : 'Stopped'}
          </div>
        </div>
        </div>

        {/* Control Buttons */}
      <div style={{
        padding: '0 20px 20px 20px',
        display: 'flex',
        gap: '12px'
      }}>
          {sessionStatus === 'stopped' && (
          <button
            onClick={startSession}
            style={{
              flex: 1,
              padding: '16px',
              background: '#4A90E2',
              color: 'white',
              border: 'none',
              borderRadius: '12px',
              fontSize: '18px',
              fontWeight: '600',
              cursor: 'pointer',
              boxShadow: '0 4px 6px rgba(0, 0, 0, 0.1)'
            }}
          >
            Start
            </button>
          )}
          {sessionStatus === 'running' && (
            <>
            <button
              onClick={pauseSession}
              style={{
                flex: 1,
                padding: '16px',
                background: '#4A90E2',
                color: 'white',
                border: 'none',
                borderRadius: '12px',
                fontSize: '18px',
                fontWeight: '600',
                cursor: 'pointer',
                boxShadow: '0 4px 6px rgba(0, 0, 0, 0.1)'
              }}
            >
              Pause
              </button>
            <button
              onClick={stopSession}
              style={{
                flex: 1,
                padding: '16px',
                background: 'white',
                color: '#333',
                border: '2px solid #e0e0e0',
                borderRadius: '12px',
                fontSize: '18px',
                fontWeight: '600',
                cursor: 'pointer',
                boxShadow: '0 4px 6px rgba(0, 0, 0, 0.1)'
              }}
            >
              Finish
              </button>
            </>
          )}
          {sessionStatus === 'paused' && (
            <>
            <button
              onClick={resumeSession}
              style={{
                flex: 1,
                padding: '16px',
                background: '#4A90E2',
                color: 'white',
                border: 'none',
                borderRadius: '12px',
                fontSize: '18px',
                fontWeight: '600',
                cursor: 'pointer',
                boxShadow: '0 4px 6px rgba(0, 0, 0, 0.1)'
              }}
            >
              Resume
              </button>
            <button
              onClick={stopSession}
              style={{
                flex: 1,
                padding: '16px',
                background: 'white',
                color: '#333',
                border: '2px solid #e0e0e0',
                borderRadius: '12px',
                fontSize: '18px',
                fontWeight: '600',
                cursor: 'pointer',
                boxShadow: '0 4px 6px rgba(0, 0, 0, 0.1)'
              }}
            >
              Finish
              </button>
            </>
          )}
        </div>

      {/* Session Summary Modal */}
      {showSummary && sessionSummary && (
        <div
          onClick={() => setShowSummary(false)}
          style={{
            position: 'fixed',
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            background: 'rgba(0, 0, 0, 0.5)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 1000
          }}
        >
          <div
            onClick={(e) => e.stopPropagation()}
            style={{
              background: 'white',
              borderRadius: '16px',
              padding: '30px',
              maxWidth: '500px',
              width: '90%',
              boxShadow: '0 10px 30px rgba(0, 0, 0, 0.3)'
            }}
          >
            <h2 style={{ marginTop: 0 }}>🏃 Session Summary</h2>
            <div style={{ marginBottom: '16px' }}>
              <p><strong>Distance:</strong> {(sessionSummary.finalDistance * 0.621371).toFixed(2)} miles</p>
              <p><strong>Time:</strong> {formatTime(sessionSummary.finalTime)}</p>
              <p><strong>Steps:</strong> {sessionSummary.finalSteps.toLocaleString()}</p>
              <p><strong>Calories:</strong> {sessionSummary.finalCalories}</p>
        </div>
            <button
              onClick={() => setShowSummary(false)}
              style={{
                width: '100%',
                padding: '12px',
                background: '#4A90E2',
                color: 'white',
                border: 'none',
                borderRadius: '8px',
                fontSize: '16px',
                fontWeight: '600',
                cursor: 'pointer'
              }}
            >
              Close
            </button>
      </div>
        </div>
      )}
    </div>
  )

  // Main render
  return (
    <div className="stride-strong-page">
      {currentView === 'dashboard' && renderDashboard()}
      {currentView === 'goal-setup' && renderGoalSetup()}
      {currentView === 'map' && renderMapRunning()}

      {/* Floating PAX Agent */}
      {room && (
        <FloatingPaxAgent 
          room={room}
          connectionDetails={connectionDetails}
        />
      )}
    </div>
  )
}

export default StrideStrongPage
