# TFS Vote Application - API Specification

## Overview

This document specifies the API contract for the TFS Vote Application backend. The frontend is a React application that uses an adapter pattern to interact with the backend API.

## Base Configuration

- **Backend URL**: Configured via `VITE_BACKEND_URL` environment variable (default: `http://localhost:8000`)
- **Authentication**: Bearer token authentication using Keycloak
- **Content Type**: `application/json`

## Authentication

All API requests must include:
- **Header**: `Authorization: Bearer ${token}`
- **Header**: `Content-Type: application/json`

Token is obtained from Keycloak authentication provider:
- **Keycloak URL**: `http://localhost:8080`
- **Realm**: `tfs_user`
- **Client ID**: `tfs_user_web_app`

## Vote Types

The system supports four vote types, each with specific options and results structures:

### 1. Single Choice
**Type ID**: `single_choice`

**Options Structure**:
```json
{
  "options": ["Option 1", "Option 2", "Option 3"]
}
```

**Submission Format**:
```json
{
  "selection": "Option 1"
}
```

**Results Structure**:
```json
{
  "total_voters": 38,
  "options": {
    "Option 1": { "votes": 22 },
    "Option 2": { "votes": 11 },
    "Option 3": { "votes": 5 }
  }
}
```

### 2. Multiple Choice
**Type ID**: `multiple_choice`

**Options Structure**:
```json
{
  "options": ["Option 1", "Option 2", "Option 3", "Option 4"],
  "maxSelections": 2
}
```

**Submission Format**:
```json
{
  "selections": ["Option 1", "Option 3"]
}
```

**Results Structure**:
```json
{
  "total_voters": 42,
  "options": {
    "Option 1": { "votes": 25 },
    "Option 2": { "votes": 18 },
    "Option 3": { "votes": 22 },
    "Option 4": { "votes": 15 }
  }
}
```

### 3. Ranked Order
**Type ID**: `ranked_order`

**Options Structure**:
```json
{
  "options": ["Option 1", "Option 2", "Option 3", "Option 4"],
  "mustRankAll": true
}
```
- `mustRankAll`: boolean - if true, user must rank all options; if false, partial ranking is allowed

**Submission Format**:
```json
{
  "rankings": ["Option 2", "Option 1", "Option 4", "Option 3"]
}
```
- Array is ordered from highest rank (1st) to lowest rank

**Results Structure**:
```json
{
  "total_voters": 45,
  "options": {
    "Option 1": {
      "rank_distribution": {
        "1": 15,
        "2": 12,
        "3": 10,
        "4": 8
      }
    },
    "Option 2": {
      "rank_distribution": {
        "1": 18,
        "2": 14,
        "3": 8,
        "4": 5
      }
    }
  }
}
```

### 4. Point Distribution
**Type ID**: `point_distribution`

**Options Structure**:
```json
{
  "options": ["Option 1", "Option 2", "Option 3", "Option 4"],
  "totalPoints": 100,
  "maxPointsPerOption": 50
}
```
- `totalPoints`: required - total points user must allocate
- `maxPointsPerOption`: optional - maximum points that can be assigned to any single option

**Submission Format**:
```json
{
  "points": {
    "Option 1": 30,
    "Option 2": 25,
    "Option 3": 25,
    "Option 4": 20
  }
}
```

**Results Structure**:
```json
{
  "total_voters": 32,
  "options": {
    "Option 1": { "points": 980 },
    "Option 2": { "points": 720 },
    "Option 3": { "points": 850 },
    "Option 4": { "points": 650 }
  }
}
```

## Vote Object Structure

### Complete Vote Object
```json
{
  "vote_uuid": "unique-uuid-string",
  "title": "Vote Title",
  "type": "single_choice|multiple_choice|ranked_order|point_distribution",
  "start_time": "2025-11-01T09:00:00Z",
  "end_time": "2025-11-05T17:00:00Z",
  "options": {
    // Type-specific options structure (see above)
  },
  "results": null  // or results structure if vote is complete
}
```

### Vote Status Categories

Votes are categorized by time:
- **Active**: `current_time >= start_time AND current_time < end_time`
- **Future**: `current_time < start_time`
- **Past**: `current_time >= end_time`

## API Endpoints

### 1. Get Votes by Status

**Endpoint**: `GET /votes?status={status}`

**Parameters**:
- `status`: Required - one of `active`, `future`, `past`

**Response**: `200 OK`
```json
[
  {
    "vote_uuid": "uuid-1",
    "title": "Vote Title",
    "type": "single_choice",
    "start_time": "2025-11-01T09:00:00Z",
    "end_time": "2025-11-05T17:00:00Z",
    "options": { /* type-specific */ },
    "results": null
  }
]
```

**Frontend Usage**:
```javascript
await voteAdapter.getVotesByStatus('active')
```

### 2. Get Vote by UUID

**Endpoint**: `GET /votes/{vote_uuid}`

**Parameters**:
- `vote_uuid`: Vote UUID in path

**Response**: `200 OK`
```json
{
  "vote_uuid": "uuid-1",
  "title": "Vote Title",
  "type": "single_choice",
  "start_time": "2025-11-01T09:00:00Z",
  "end_time": "2025-11-05T17:00:00Z",
  "options": { /* type-specific */ },
  "results": null
}
```

**Response**: `404 Not Found` if vote not found

**Frontend Usage**:
```javascript
await voteAdapter.getVoteByUuid(voteUuid)
```

### 3. Create Vote

**Endpoint**: `POST /votes`

**Request Body**:
```json
{
  "title": "Vote Title",
  "type": "single_choice|multiple_choice|ranked_order|point_distribution",
  "start_time": "2025-11-01T12:00:00Z",
  "end_time": "2025-11-01T13:00:00Z",
  "options": {
    // Type-specific options structure
  }
}
```

**Response**: `201 Created`
```json
{
  "vote_uuid": "new-uuid",
  "title": "Vote Title",
  "type": "single_choice",
  "start_time": "2025-11-01T12:00:00Z",
  "end_time": "2025-11-01T13:00:00Z",
  "options": { /* type-specific */ },
  "results": null
}
```

**Frontend Usage**:
```javascript
await voteAdapter.createVote({
  title: "My Vote",
  type: "single_choice",
  start_time: "2025-11-01T12:00:00Z",
  end_time: "2025-11-01T13:00:00Z",
  options: {
    options: ["Option 1", "Option 2"]
  }
})
```

### 4. Submit Vote

**Endpoint**: `POST /votes/{vote_uuid}/submit`

**Parameters**:
- `vote_uuid`: Vote UUID in path

**Request Body** (varies by vote type):
```json
// Single choice
{
  "selection": "Option 1"
}

// Multiple choice
{
  "selections": ["Option 1", "Option 2"]
}

// Ranked order
{
  "rankings": ["Option 2", "Option 1", "Option 3"]
}

// Point distribution
{
  "points": {
    "Option 1": 50,
    "Option 2": 30,
    "Option 3": 20
  }
}
```

**Response**: `200 OK`
```json
{
  "success": true,
  "message": "Vote submitted successfully"
}
```

**Frontend Usage**:
```javascript
await voteAdapter.submitVote(voteUuid, {
  selection: "Option 1"
})
```

### 5. Vote Actions (Preempt, Cancel, Delete)

**Endpoint**: `POST /votes/{vote_uuid}/action`

**Parameters**:
- `vote_uuid`: Vote UUID in path

**Request Body**:
```json
{
  "action": "preempt|cancel|delete"
}
```

**Actions**:
- `preempt`: End an active vote early and finalize results
- `cancel`: Cancel an active vote without finalizing results
- `delete`: Delete a future vote that hasn't started

**Response**: `200 OK`
```json
{
  "success": true,
  "message": "Vote preempted successfully",
  "action": "preempt",
  "voteUuid": "uuid-1"
}
```

**Frontend Usage**:
```javascript
await voteAdapter.handleVoteAction(voteUuid, 'preempt')
```

## Frontend Adapter Interface

The frontend uses a `MockVoteAdapter` class that should be replaced with a real API adapter. The interface is:

```javascript
class VoteAdapter {
  async getVotesByStatus(status) {
    // status: 'active' | 'future' | 'past'
    // Returns: Array of vote objects
  }

  async getVoteByUuid(voteUuid) {
    // Returns: Vote object or null
  }

  async createVote(voteData) {
    // Returns: Created vote object
  }

  async submitVote(voteUuid, voteSubmission) {
    // Returns: { success: boolean, message: string }
  }

  async handleVoteAction(voteUuid, action) {
    // action: 'preempt' | 'cancel' | 'delete'
    // Returns: { success: boolean, message: string, action: string, voteUuid: string }
  }
}
```

## Validation Rules

### Vote Creation Validation
- `title`: Required, non-empty string
- `type`: Required, must be one of the four supported types
- `start_time`: Required, ISO 8601 datetime string
- `end_time`: Required, ISO 8601 datetime string, must be after start_time
- `options.options`: Required array with at least 2 options

**Type-specific validation**:
- **Multiple Choice**: `maxSelections` must be >= 1 and <= number of options
- **Ranked Order**: `mustRankAll` is boolean
- **Point Distribution**: `totalPoints` must be > 0, `maxPointsPerOption` (if present) must be > 0 and <= totalPoints

### Vote Submission Validation
- Vote must be in "active" status (current time between start_time and end_time)
- User can only vote once per vote (backend should track this)

**Type-specific validation**:
- **Single Choice**: Must select exactly one option that exists in vote options
- **Multiple Choice**: Must select 1 to maxSelections options, all must exist in vote options
- **Ranked Order**: If mustRankAll is true, must rank all options; otherwise at least 1 option. All ranked options must exist in vote options. No duplicates.
- **Point Distribution**: Total points must equal totalPoints exactly. If maxPointsPerOption is set, no option can exceed it. All options must exist in vote options.

## Error Responses

All error responses should follow this format:

```json
{
  "error": "Error message",
  "status": 400,
  "details": {
    // Optional additional error details
  }
}
```

**Common HTTP Status Codes**:
- `400 Bad Request`: Invalid input data
- `401 Unauthorized`: Missing or invalid authentication token
- `404 Not Found`: Resource not found
- `409 Conflict`: Vote already submitted by user
- `500 Internal Server Error`: Server error

## Example Mock Data

See `src/services/mockVoteAdapter.js` for complete example data for all vote types and statuses.

### Active Vote Examples
1. Single Choice: "Choose Next Sprint Feature"
2. Multiple Choice: "Team Building Activities" (max 2 selections)
3. Ranked Order: "Technology Stack Ranking" (must rank all)
4. Point Distribution: "Budget Allocation for Q4" (100 points, max 60 per option)

### Future Vote Examples
1. Point Distribution: "Office Lunch Menu" (100 points, max 50 per option)
2. Single Choice: "Conference to Attend"

### Past Vote Examples (with results)
1. Ranked Order: "Q4 Company Goals" (with rank_distribution)
2. Single Choice: "Office Color Scheme" (with vote counts)
3. Point Distribution: "Project Priorities" (with point totals)

## Implementation Notes

1. **Time Handling**: All times are in UTC (ISO 8601 format with Z suffix)
2. **UUID Generation**: Backend should generate unique UUIDs for new votes
3. **User Tracking**: Backend must track which users have voted on which votes to prevent duplicate voting
4. **Results Calculation**: Results should be calculated and stored when a vote transitions to "past" status or is preempted
5. **Keycloak Integration**: Use Keycloak token validation for authentication
6. **CORS**: Backend must allow requests from frontend origin (configure for development: `http://localhost:3000`)
