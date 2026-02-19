# Live Coaching Data Sending Plan

## Overview
The frontend will send live coaching data **4-6 times** (randomly chosen per session) to reach the target goal. Once the target is reached, data sending stops automatically.

## How Many Times Will It Send?
- **Minimum**: 4 updates
- **Maximum**: 6 updates
- **Random**: Each session randomly selects 4, 5, or 6 updates
- **Interval**: 15 seconds between each update
- **First Update**: Sent 1 second after session starts

## Example Timeline (5 updates scenario)
- **T+0s**: Session starts
- **T+1s**: First `running_update` sent (Update 1/5)
- **T+16s**: Second `running_update` sent (Update 2/5)
- **T+31s**: Third `running_update` sent (Update 3/5)
- **T+46s**: Fourth `running_update` sent (Update 4/5)
- **T+61s**: Fifth `running_update` sent (Update 5/5) - **Target Reached**
- **T+76s**: No more updates (target reached, interval stopped)

## Example JSON Payloads

### Scenario: Distance Goal (Target: 5.0 km, 5 updates)

#### Update 1/5 (20% progress)
```json
{
  "type": "running_update",
  "agent_name": "stride_strong",
  "data": {
    "device_id": "device-123",
    "user_id": "user-123",
    "session_id": "session_123",
    "session_type": "running",
    "status": "active",
    "goal_type": "distance",
    "target_distance_km": 5.0,
    "target_steps": 50000,
    "target_pace_min_per_km": 7.0,
    "target_calories": 500,
    "current_distance_km": 1.0,
    "current_pace_min_per_km": 6.65,
    "elapsed_time_seconds": 15,
    "current_steps": 1400,
    "current_calories": 60,
    "is_moving": true,
    "current_progress": {
      "distance_percent": 20.0,
      "steps_percent": 2.8,
      "time_remaining_seconds": 280,
      "average_pace_min_per_km": 6.65,
      "current_speed_kmh": 9.02
    }
  }
}
```

#### Update 2/5 (40% progress)
```json
{
  "type": "running_update",
  "agent_name": "stride_strong",
  "data": {
    "device_id": "device-123",
    "user_id": "user-123",
    "session_id": "session_123",
    "session_type": "running",
    "status": "active",
    "goal_type": "distance",
    "target_distance_km": 5.0,
    "target_steps": 50000,
    "target_pace_min_per_km": 7.0,
    "target_calories": 500,
    "current_distance_km": 2.0,
    "current_pace_min_per_km": 6.70,
    "elapsed_time_seconds": 30,
    "current_steps": 2800,
    "current_calories": 120,
    "is_moving": true,
    "current_progress": {
      "distance_percent": 40.0,
      "steps_percent": 5.6,
      "time_remaining_seconds": 210,
      "average_pace_min_per_km": 6.70,
      "current_speed_kmh": 8.96
    }
  }
}
```

#### Update 3/5 (60% progress)
```json
{
  "type": "running_update",
  "agent_name": "stride_strong",
  "data": {
    "device_id": "device-123",
    "user_id": "user-123",
    "session_id": "session_123",
    "session_type": "running",
    "status": "active",
    "goal_type": "distance",
    "target_distance_km": 5.0,
    "target_steps": 50000,
    "target_pace_min_per_km": 7.0,
    "target_calories": 500,
    "current_distance_km": 3.0,
    "current_pace_min_per_km": 6.75,
    "elapsed_time_seconds": 45,
    "current_steps": 4200,
    "current_calories": 180,
    "is_moving": true,
    "current_progress": {
      "distance_percent": 60.0,
      "steps_percent": 8.4,
      "time_remaining_seconds": 140,
      "average_pace_min_per_km": 6.75,
      "current_speed_kmh": 8.89
    }
  }
}
```

#### Update 4/5 (80% progress)
```json
{
  "type": "running_update",
  "agent_name": "stride_strong",
  "data": {
    "device_id": "device-123",
    "user_id": "user-123",
    "session_id": "session_123",
    "session_type": "running",
    "status": "active",
    "goal_type": "distance",
    "target_distance_km": 5.0,
    "target_steps": 50000,
    "target_pace_min_per_km": 7.0,
    "target_calories": 500,
    "current_distance_km": 4.0,
    "current_pace_min_per_km": 6.80,
    "elapsed_time_seconds": 60,
    "current_steps": 5600,
    "current_calories": 240,
    "is_moving": true,
    "current_progress": {
      "distance_percent": 80.0,
      "steps_percent": 11.2,
      "time_remaining_seconds": 70,
      "average_pace_min_per_km": 6.80,
      "current_speed_kmh": 8.82
    }
  }
}
```

#### Update 5/5 (100% progress - TARGET REACHED)
```json
{
  "type": "running_update",
  "agent_name": "stride_strong",
  "data": {
    "device_id": "device-123",
    "user_id": "user-123",
    "session_id": "session_123",
    "session_type": "running",
    "status": "active",
    "goal_type": "distance",
    "target_distance_km": 5.0,
    "target_steps": 50000,
    "target_pace_min_per_km": 7.0,
    "target_calories": 500,
    "current_distance_km": 5.0,
    "current_pace_min_per_km": 6.85,
    "elapsed_time_seconds": 75,
    "current_steps": 7000,
    "current_calories": 300,
    "is_moving": true,
    "current_progress": {
      "distance_percent": 100.0,
      "steps_percent": 14.0,
      "time_remaining_seconds": 0,
      "average_pace_min_per_km": 6.85,
      "current_speed_kmh": 8.76
    }
  }
}
```

**After Update 5/5**: No more updates sent (target reached, interval cleared)

---

### Scenario: Calories Goal (Target: 500 calories, 4 updates)

#### Update 1/4 (25% progress)
```json
{
  "type": "running_update",
  "agent_name": "stride_strong",
  "data": {
    "device_id": "device-123",
    "user_id": "user-123",
    "session_id": "session_123",
    "session_type": "running",
    "status": "active",
    "goal_type": "calories",
    "target_distance_km": 5.0,
    "target_steps": 50000,
    "target_pace_min_per_km": 7.0,
    "target_calories": 500,
    "current_distance_km": 0.89,
    "current_pace_min_per_km": 6.65,
    "elapsed_time_seconds": 15,
    "current_steps": 1250,
    "current_calories": 125,
    "is_moving": true,
    "current_progress": {
      "distance_percent": 17.8,
      "steps_percent": 2.5,
      "time_remaining_seconds": 225,
      "average_pace_min_per_km": 6.65,
      "current_speed_kmh": 9.02
    }
  }
}
```

#### Update 4/4 (100% progress - TARGET REACHED)
```json
{
  "type": "running_update",
  "agent_name": "stride_strong",
  "data": {
    "device_id": "device-123",
    "user_id": "user-123",
    "session_id": "session_123",
    "session_type": "running",
    "status": "active",
    "goal_type": "calories",
    "target_distance_km": 5.0,
    "target_steps": 50000,
    "target_pace_min_per_km": 7.0,
    "target_calories": 500,
    "current_distance_km": 3.57,
    "current_pace_min_per_km": 6.85,
    "elapsed_time_seconds": 60,
    "current_steps": 5000,
    "current_calories": 500,
    "is_moving": true,
    "current_progress": {
      "distance_percent": 71.4,
      "steps_percent": 10.0,
      "time_remaining_seconds": 0,
      "average_pace_min_per_km": 6.85,
      "current_speed_kmh": 8.76
    }
  }
}
```

---

### Scenario: Steps Goal (Target: 10000 steps, 6 updates)

#### Update 1/6 (16.67% progress)
```json
{
  "type": "running_update",
  "agent_name": "stride_strong",
  "data": {
    "device_id": "device-123",
    "user_id": "user-123",
    "session_id": "session_123",
    "session_type": "running",
    "status": "active",
    "goal_type": "speed",
    "target_distance_km": 5.0,
    "target_steps": 10000,
    "target_pace_min_per_km": 7.0,
    "target_calories": 500,
    "current_distance_km": 1.19,
    "current_pace_min_per_km": 6.65,
    "elapsed_time_seconds": 15,
    "current_steps": 1667,
    "current_calories": 71,
    "is_moving": true,
    "current_progress": {
      "distance_percent": 23.8,
      "steps_percent": 16.67,
      "time_remaining_seconds": 315,
      "average_pace_min_per_km": 6.65,
      "current_speed_kmh": 9.02
    }
  }
}
```

#### Update 6/6 (100% progress - TARGET REACHED)
```json
{
  "type": "running_update",
  "agent_name": "stride_strong",
  "data": {
    "device_id": "device-123",
    "user_id": "user-123",
    "session_id": "session_123",
    "session_type": "running",
    "status": "active",
    "goal_type": "speed",
    "target_distance_km": 5.0,
    "target_steps": 10000,
    "target_pace_min_per_km": 7.0,
    "target_calories": 500,
    "current_distance_km": 7.14,
    "current_pace_min_per_km": 6.85,
    "elapsed_time_seconds": 90,
    "current_steps": 10000,
    "current_calories": 428,
    "is_moving": true,
    "current_progress": {
      "distance_percent": 142.8,
      "steps_percent": 100.0,
      "time_remaining_seconds": 0,
      "average_pace_min_per_km": 6.85,
      "current_speed_kmh": 8.76
    }
  }
}
```

## Key Features

1. **Progressive Updates**: Each update increments progress linearly (1/N, 2/N, 3/N, ..., N/N)
2. **Goal Type Aware**: Different calculations for distance, calories, and steps goals
3. **Auto-Stop**: Stops sending when target reaches 99% (to account for rounding)
4. **Realistic Data**: Pace varies slightly (±5%) for realism
5. **Consistent Timing**: 15 seconds between updates (except first update at 1 second)

## Testing Target Success Functionality

To test target success:
1. Start a session with a specific goal (distance/calories/steps)
2. Watch console logs: `🎯 Target will be reached in X updates`
3. Monitor updates: `📊 [UPDATE X/Y] Progress: Z%`
4. Verify final update reaches 100% progress
5. Confirm: `🎯 Target reached! Stopping data updates.`
6. Backend should receive target success notification

