# TVS Failure Handling

This document describes how the voting backend handles situations when the TVS (Transaction Voting Service) cluster is unavailable or not responding.

## Overview

The backend is designed to gracefully handle TVS unavailability with a **resilient retry strategy**. Core vote management operations continue to work even when TVS is down, and the background scheduler automatically retries failed operations once TVS becomes available again.

## Behavior When TVS is Unavailable

### 1. Vote Creation (`POST /votes`)

**When start_time is in the future:**
- ✅ Vote is created successfully in the database
- ✅ Returns HTTP 201 with vote data
- ✅ Vote stored with `tvs_sync_status = 'pending'`
- ✅ No TVS contact attempted yet
- 🔄 Scheduler will start vote on TVS at scheduled time

**When start_time is in the past/now (immediate start):**
- ✅ Vote is created successfully in the database
- ✅ Returns HTTP 201 with vote data
- ⚠️ Attempt to start on TVS fails (logged as error)
- ✅ Vote remains in `tvs_sync_status = 'pending'`
- 🔄 Scheduler will retry starting on TVS

**Result:** Vote creation NEVER fails due to TVS unavailability. The frontend gets a successful response and the vote is queued for TVS processing.

### 2. Vote Queries (`GET /votes`, `GET /votes/{uuid}`)

**Status:** ✅ Always works - data comes from local database

These operations are completely independent of TVS:
- List votes by status (active/future/past)
- Get individual vote details
- Results are based on local database state

### 3. Vote Actions (`POST /votes/{uuid}/action`)

| Action | TVS Required? | Behavior When TVS Down |
|--------|---------------|------------------------|
| **cancel** | Optional | ✅ Works - Cancels locally, TVS cancel attempt logged but not required |
| **delete** | No | ✅ Works - Pure database operation |
| **preempt** | Yes | ⚠️ May fail - Requires fetching results from TVS |

**Cancel behavior:**
- Vote is marked as cancelled in local database immediately
- Attempt to cancel on TVS (if started) is made but failure is tolerated
- User receives success response

**Delete behavior:**
- If vote hasn't started on TVS yet: Works perfectly (database-only operation)
- If vote is active: Converts to cancel (see cancel behavior above)

**Preempt behavior:**
- Requires communication with TVS to force vote completion and fetch results
- Will likely fail with 500 error if TVS is unavailable
- User should retry once TVS is back online

### 4. Vote Submission (`POST /votes/{uuid}/submit`)

**Status:** ⚠️ Requires TVS to be available

Vote submissions are forwarded directly to TVS for processing:
- If TVS is down, submission will fail
- User receives appropriate error response
- Frontend should display "Service temporarily unavailable" message

## Background Scheduler Retry Logic

The TVS scheduler (`src/tvs_scheduler.py`) runs continuously with three tasks:

### Task 1: Start Scheduled Votes

**Query:** `scheduled_start <= NOW() AND tvs_sync_status = 'pending'`

**Retry Strategy:**
- ♾️ **Unlimited retries**
- 🔄 Retries every `TVS_SYNC_INTERVAL_SECONDS` (default: 30 seconds)
- 📝 Errors logged but vote not marked as failed
- ✅ Automatically succeeds once TVS becomes available

**Rationale:** Starting a vote should eventually succeed. No reason to give up.

### Task 2: Fetch Vote URLs

**Query:** `tvs_sync_status = 'started' AND vote_urls IS NULL`

**Retry Strategy:**
- ♾️ **Unlimited retries**
- 🔄 Retries every `TVS_SYNC_INTERVAL_SECONDS` (default: 30 seconds)
- 📝 Errors logged but vote not marked as failed
- ✅ Automatically succeeds once TVS becomes available

**Rationale:** URLs will eventually become available once TVS responds.

### Task 3: Fetch Results

**Query:** `scheduled_end <= NOW() AND tvs_sync_status = 'urls_received'`

**Retry Strategy:**
- 🔢 **Limited retries**: `TVS_RESULT_MAX_RETRIES` (default: 10)
- 🔄 Retries every `TVS_SYNC_INTERVAL_SECONDS` (default: 30 seconds)
- 📊 Tracks retry count in `vote.sync_retry_count`
- ❌ After max retries, vote marked as `tvs_sync_status = 'failed'`

**Rationale:** After the vote ends, results should be available. If TVS fails repeatedly, something is seriously wrong, so mark as failed after reasonable attempts.

## Configuration

Configure TVS failure handling via environment variables:

```bash
# TVS Connection
TVS_API_URL=http://localhost:8090              # TVS cluster base URL
TVS_REQUEST_TIMEOUT=30.0                       # HTTP timeout in seconds

# Scheduler Settings
TVS_SYNC_INTERVAL_SECONDS=30                   # How often scheduler runs
TVS_RESULT_MAX_RETRIES=10                      # Max attempts to fetch results
```

### Recommended Settings for Production

**For stable networks:**
```bash
TVS_REQUEST_TIMEOUT=30.0
TVS_SYNC_INTERVAL_SECONDS=30
TVS_RESULT_MAX_RETRIES=10
```

**For unstable networks:**
```bash
TVS_REQUEST_TIMEOUT=60.0          # Longer timeout for slow connections
TVS_SYNC_INTERVAL_SECONDS=60      # Less aggressive retry frequency
TVS_RESULT_MAX_RETRIES=20         # More patient with results
```

**For development/testing:**
```bash
TVS_REQUEST_TIMEOUT=10.0          # Fail fast for quick feedback
TVS_SYNC_INTERVAL_SECONDS=10      # Quick retry for faster testing
TVS_RESULT_MAX_RETRIES=5          # Fewer retries for faster test failures
```

## Error Messages and Logging

### Logs When TVS is Unavailable

**Vote Creation (immediate start failed):**
```
ERROR: Failed to start vote <uuid> on TVS immediately: <error details>
INFO: Vote <uuid> will be picked up by scheduler
```

**Scheduler Retries:**
```
ERROR: Failed to start vote <uuid> on TVS: <error details>
ERROR: Failed to fetch URLs for vote <uuid>: <error details>
ERROR: Failed to fetch results for vote <uuid>: <error details>
ERROR: Max retries exceeded for vote <uuid>, marking as failed
```

### User-Facing Error Responses

When TVS operations fail at the API level:

**Vote Submission (TVS required):**
```json
{
  "detail": {
    "error": "Service temporarily unavailable",
    "status": 503,
    "details": {
      "message": "Unable to reach voting service. Please try again later."
    }
  }
}
```

**Preempt (TVS required):**
```json
{
  "detail": {
    "error": "Error performing action",
    "status": 500,
    "details": {
      "message": "Failed to preempt vote on TVS: Connection refused"
    }
  }
}
```

## Recovery Scenarios

### Scenario 1: TVS Down During Vote Creation

1. User creates vote with immediate start time
2. Backend saves vote to database (✅ Success)
3. Backend tries to start on TVS (❌ Fails)
4. User receives HTTP 201 success response
5. Vote shows in list as "active" (based on time, not TVS status)
6. Scheduler retries starting vote every 30 seconds
7. Once TVS comes back online, scheduler successfully starts vote
8. Vote URLs become available
9. Users can now submit votes

**Downtime Impact:** Vote creation succeeds, but voting cannot happen until TVS is back online.

### Scenario 2: TVS Down During Active Vote

1. Vote is running on TVS
2. TVS cluster goes down
3. Users cannot submit votes (submissions fail)
4. Vote end time passes
5. Scheduler tries to fetch results (fails, retries)
6. After 10 retries (5 minutes with default settings), vote marked as failed
7. Admin can manually resolve or restart vote

**Downtime Impact:** Active vote becomes unavailable, results may be lost if TVS doesn't recover.

### Scenario 3: Temporary Network Glitch

1. Brief network interruption (< 30 seconds)
2. One or two scheduler cycles fail
3. Network recovers
4. Next scheduler cycle succeeds
5. Vote lifecycle continues normally

**Downtime Impact:** Minimal - automatic recovery with no data loss.

## Monitoring and Alerting

### Health Check Indicators

Monitor these metrics to detect TVS issues:

1. **Scheduler Errors:** Count of failed TVS API calls
2. **Pending Votes:** Number of votes stuck in 'pending' status
3. **Failed Votes:** Votes marked as `tvs_sync_status = 'failed'`
4. **Retry Counts:** Average `sync_retry_count` for active votes

### Recommended Alerts

**Critical:**
- TVS unreachable for > 5 minutes
- More than 3 votes marked as 'failed' in last hour
- Any vote with `sync_retry_count > 5`

**Warning:**
- TVS response time > 10 seconds
- More than 10 votes in 'pending' status
- Scheduler cycle taking > 60 seconds

## Testing

Run the TVS failure handling tests:

```bash
ENV_FILE=.env.test pytest test/fast_api/test_tvs_unavailable.py -v
```

These tests verify:
- Vote creation succeeds when TVS is down
- Vote queries work without TVS
- Cancel and delete operations tolerate TVS failures
- Scheduler behavior is properly documented

## Summary

**Key Principles:**

1. ✅ **Never block vote creation** - Always return success to user
2. 🔄 **Retry aggressively** - Network issues are often temporary
3. 📝 **Log everything** - Make failures visible for debugging
4. ⏱️ **Be patient** - Except for results (limited retries)
5. 💾 **Database is source of truth** - Not TVS

**User Experience:**

When TVS is unavailable:
- Users can still create and manage votes
- Vote metadata is always accessible
- Actual voting requires TVS to be online
- System automatically recovers when TVS comes back

**Operations:**

- Monitor scheduler logs for TVS connection errors
- Failed votes may require manual intervention
- Consider increasing retry limits for unreliable networks
- TVS should be highly available in production
