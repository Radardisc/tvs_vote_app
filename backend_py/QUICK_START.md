# Quick Start Guide - New API Endpoints

## Setup

1. **Run the migration** to add the title field:
```bash
python run_alembic.py --env .env.local --command upgrade
```

2. **Start the server**:
```bash
ENV_FILE=.env.local uvicorn src.main:app --reload
```

3. **Access API docs**: http://localhost:8000/docs

## New Endpoints

All endpoints are at the root level (not `/api/v1/votes`):

### 1. Get Votes by Status
```
GET /votes?status={active|future|past}
```

**Example:**
```bash
curl "http://localhost:8000/votes?status=active"
```

### 2. Get Single Vote
```
GET /votes/{vote_uuid}
```

**Example:**
```bash
curl "http://localhost:8000/votes/123e4567-e89b-12d3-a456-426614174000"
```

### 3. Create Vote
```
POST /votes
Content-Type: application/json

{
  "title": "string",
  "type": "single_choice|multiple_choice|ranked_order|point_distribution",
  "start_time": "2025-01-01T00:00:00Z",
  "end_time": "2025-12-31T23:59:59Z",
  "options": { ... }
}
```

**Examples:**

**Single Choice:**
```bash
curl -X POST http://localhost:8000/votes \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Choose Your Favorite",
    "type": "single_choice",
    "start_time": "2025-01-01T00:00:00Z",
    "end_time": "2025-12-31T23:59:59Z",
    "options": {
      "options": ["Option A", "Option B", "Option C"]
    }
  }'
```

**Multiple Choice:**
```bash
curl -X POST http://localhost:8000/votes \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Select Up To 2",
    "type": "multiple_choice",
    "start_time": "2025-01-01T00:00:00Z",
    "end_time": "2025-12-31T23:59:59Z",
    "options": {
      "options": ["A", "B", "C", "D"],
      "maxSelections": 2
    }
  }'
```

**Ranked Order:**
```bash
curl -X POST http://localhost:8000/votes \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Rank Your Preferences",
    "type": "ranked_order",
    "start_time": "2025-01-01T00:00:00Z",
    "end_time": "2025-12-31T23:59:59Z",
    "options": {
      "options": ["First", "Second", "Third"],
      "mustRankAll": true
    }
  }'
```

**Point Distribution:**
```bash
curl -X POST http://localhost:8000/votes \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Allocate 100 Points",
    "type": "point_distribution",
    "start_time": "2025-01-01T00:00:00Z",
    "end_time": "2025-12-31T23:59:59Z",
    "options": {
      "options": ["Project A", "Project B", "Project C"],
      "totalPoints": 100,
      "maxPointsPerOption": 50
    }
  }'
```

### 4. Submit Vote
```
POST /votes/{vote_uuid}/submit
Content-Type: application/json

{
  "submission_data": { ... }
}
```

**Examples:**

**Single Choice:**
```bash
curl -X POST http://localhost:8000/votes/{VOTE_UUID}/submit \
  -H "Content-Type: application/json" \
  -d '{
    "submission_data": {
      "selection": "Option A"
    }
  }'
```

**Multiple Choice:**
```bash
curl -X POST http://localhost:8000/votes/{VOTE_UUID}/submit \
  -H "Content-Type: application/json" \
  -d '{
    "submission_data": {
      "selections": ["A", "C"]
    }
  }'
```

**Ranked Order:**
```bash
curl -X POST http://localhost:8000/votes/{VOTE_UUID}/submit \
  -H "Content-Type: application/json" \
  -d '{
    "submission_data": {
      "rankings": ["Second", "First", "Third"]
    }
  }'
```

**Point Distribution:**
```bash
curl -X POST http://localhost:8000/votes/{VOTE_UUID}/submit \
  -H "Content-Type: application/json" \
  -d '{
    "submission_data": {
      "points": {
        "Project A": 50,
        "Project B": 30,
        "Project C": 20
      }
    }
  }'
```

### 5. Vote Actions
```
POST /votes/{vote_uuid}/action
Content-Type: application/json

{
  "action": "preempt|cancel|delete"
}
```

**Preempt (end early and calculate results):**
```bash
curl -X POST http://localhost:8000/votes/{VOTE_UUID}/action \
  -H "Content-Type: application/json" \
  -d '{"action": "preempt"}'
```

**Cancel (cancel without results):**
```bash
curl -X POST http://localhost:8000/votes/{VOTE_UUID}/action \
  -H "Content-Type: application/json" \
  -d '{"action": "cancel"}'
```

**Delete (remove future vote):**
```bash
curl -X POST http://localhost:8000/votes/{VOTE_UUID}/action \
  -H "Content-Type: application/json" \
  -d '{"action": "delete"}'
```

## Response Format

All votes return this format:
```json
{
  "vote_uuid": "uuid-string",
  "title": "Vote Title",
  "type": "single_choice",
  "start_time": "2025-01-01T00:00:00Z",
  "end_time": "2025-12-31T23:59:59Z",
  "options": {
    "options": ["A", "B"]
  },
  "results": null
}
```

After votes are submitted and finalized:
```json
{
  "vote_uuid": "uuid-string",
  "title": "Vote Title",
  "type": "single_choice",
  "start_time": "2025-01-01T00:00:00Z",
  "end_time": "2025-12-31T23:59:59Z",
  "options": {
    "options": ["A", "B"]
  },
  "results": {
    "total_voters": 10,
    "options": {
      "A": { "votes": 6 },
      "B": { "votes": 4 }
    }
  }
}
```

## Testing Workflow

1. **Create an active vote** (start_time in past, end_time in future)
2. **Get active votes** to verify it appears
3. **Submit multiple votes** from different users
4. **Preempt the vote** to see results
5. **Get the vote** to see aggregated results

## Common Errors

### "Vote is not active"
- Vote must be between start_time and end_time
- Check the vote status with `GET /votes/{uuid}`

### "You have already voted"
- Each user can only vote once per vote
- Currently uses hardcoded user_id "test_user_123"

### "Invalid submission"
- Check vote type matches submission format
- Verify all selected options exist in vote options
- Check maxSelections for multiple choice
- Verify total points for point distribution

### "Vote not found or cannot be deleted"
- Delete only works on future votes
- Use cancel for active votes
- Use preempt to end and finalize active votes

## File Structure

```
src/
├── vote_types.py              # Vote type schemas and validation
├── results_calculator.py      # Results aggregation logic
├── db/
│   ├── models.py             # Updated with title field
│   └── queries.py            # New query functions
└── fast_api/
    ├── spec_vote_api.py      # NEW: Spec-compliant endpoints
    ├── vote_api.py           # OLD: Existing endpoints
    └── app.py                # Updated to include both routers
```

## Next Steps

1. **Add Authentication**: Uncomment authentication decorators and integrate Keycloak
2. **Test All Vote Types**: Try creating and submitting each type
3. **Frontend Integration**: Update frontend to use new endpoints
4. **Automated Tests**: Create pytest tests for all endpoints
