# Gap Analysis: Current Implementation vs API_SPEC.md

## Executive Summary

The current implementation has a **different architectural approach** than specified in API_SPEC.md. The existing system is built for **department-based vote management** with lifecycle tracking, while the spec requires a **simpler user-facing voting system** with vote submission and results.

**Gap Severity**: 🔴 **HIGH** - Major missing features and architectural differences

---

## 1. API Endpoints Comparison

### ✅ Partially Implemented

| Spec Endpoint | Current Endpoint | Status | Notes |
|--------------|------------------|--------|-------|
| `POST /votes` | `POST /api/v1/votes/create` | ⚠️ Different structure | Current version requires department_path, source, schema_version fields not in spec |
| `POST /votes/{uuid}/action` (cancel) | `POST /api/v1/votes/{vote_id}/cancel` | ⚠️ Partial | Only handles cancel, missing preempt/delete |

### ❌ Missing Endpoints

| Spec Endpoint | Status | Impact |
|--------------|--------|--------|
| `GET /votes?status={status}` | ❌ Not implemented | **HIGH** - Core feature for frontend |
| `GET /votes/{vote_uuid}` | ❌ Not implemented | **HIGH** - Core feature for frontend |
| `POST /votes/{vote_uuid}/submit` | ❌ Not implemented | **CRITICAL** - No vote submission system |
| `POST /votes/{vote_uuid}/action` (preempt/delete) | ❌ Not implemented | **MEDIUM** - Missing preempt and delete actions |

### 🔵 Extra Endpoints (Not in Spec)

Current implementation has these endpoints not specified:
- `POST /api/v1/votes/search/by-department` - Department-based search
- `GET /api/v1/votes/search/by-creator/{creator_id}` - Creator-based search
- `POST /api/v1/votes/search/by-month` - Monthly search

---

## 2. Data Model Comparison

### Current Implementation (Database Schema)

```python
# Two-table design with 1:1 relationship
VoteLifecycle:
  - id (UUID)
  - department_path (String)
  - scheduled_start (DateTime)
  - scheduled_end (DateTime)
  - actual_start (DateTime, nullable)
  - actual_end (DateTime, nullable)
  - cancelled_at (DateTime, nullable)
  - cancellation_source (String, nullable)
  - status (Enum: SCHEDULED/OPEN/CLOSED/CANCELLED)
  - created_by (String)
  - created_at (DateTime)
  - source (String)

Vote:
  - id (UUID)
  - external_id (UUID, nullable)
  - lifecycle_id (UUID, FK to VoteLifecycle)
  - schema_version (String)
  - vote_type (String)
  - vote_version_id (String)
  - vote_options (JSONB)
  - vote_results (JSONB, nullable)
  - vote_metadata (JSONB, nullable)
```

### API Spec Requirements

```json
{
  "vote_uuid": "UUID",
  "title": "string",
  "type": "single_choice|multiple_choice|ranked_order|point_distribution",
  "start_time": "ISO datetime",
  "end_time": "ISO datetime",
  "options": {
    // Type-specific structure
  },
  "results": null // or type-specific results
}
```

### Key Differences

| Feature | Current | Spec | Gap |
|---------|---------|------|-----|
| **Title field** | ❌ Missing | ✅ Required | Need to add title field |
| **Vote types** | Generic string | 4 specific types with schemas | Need validation and type-specific logic |
| **Status tracking** | Stored enum | Computed from time | Need to change status logic |
| **Department concept** | ✅ Core feature | ❌ Not in spec | Architectural difference |
| **Lifecycle tracking** | ✅ Complex tracking | ❌ Not in spec | Architectural difference |
| **Schema versioning** | ✅ Has version fields | ❌ Not in spec | Extra complexity |

---

## 3. Vote Types & Validation

### ❌ Missing: Vote Type Schemas

Current implementation stores `vote_type` as a string but doesn't enforce or validate the four required vote types:

**Required vote types from spec:**
1. **single_choice** - Select one option
2. **multiple_choice** - Select up to maxSelections
3. **ranked_order** - Rank options in order
4. **point_distribution** - Allocate points across options

**What's missing:**
- Type-specific validation logic
- Type-specific options structure enforcement
- Type-specific submission validation
- Type-specific results calculation

### Example Gap: Multiple Choice

**Spec requires:**
```json
{
  "options": ["Option 1", "Option 2", "Option 3"],
  "maxSelections": 2
}
```

**Current implementation:**
- Just stores generic JSONB, no validation
- No enforcement of maxSelections
- No structured options array

---

## 4. Vote Submission System

### ❌ CRITICAL GAP: No Vote Submission Tracking

**What's missing:**
1. **Vote submission endpoint** - `POST /votes/{vote_uuid}/submit` doesn't exist
2. **User voting records table** - No table to track who voted on what
3. **Duplicate prevention** - No mechanism to prevent users from voting twice
4. **Type-specific submission validation** - No validation for different vote types
5. **Results aggregation** - No logic to calculate results from submissions

**Current state:**
- There's a basic `/submit-option` endpoint in main.py (line 43-60)
- It's not vote-specific (no vote_uuid)
- No database persistence
- No validation

**Required database schema (missing):**
```python
VoteSubmission:  # ❌ This table doesn't exist
  - id (UUID)
  - vote_id (UUID, FK)
  - user_id (String)
  - submission_data (JSONB)  # Type-specific submission
  - submitted_at (DateTime)
  - UNIQUE constraint on (vote_id, user_id)
```

---

## 5. Results Calculation

### ⚠️ Partial Implementation

**Current state:**
- `vote_results` field exists in Vote model (JSONB)
- Has `update_vote_results()` function in queries.py (line 64-77)
- ❌ No logic to calculate results from submissions
- ❌ No type-specific results aggregation

**Required (missing):**
1. **Single choice results**: Count votes per option
2. **Multiple choice results**: Count votes per option (can exceed total_voters)
3. **Ranked order results**: Calculate rank distribution per option
4. **Point distribution results**: Sum points per option

**Example gap:**
- Spec requires `total_voters` field in results
- Current implementation has no concept of tracking total voters

---

## 6. Vote Actions System

### ⚠️ Partial Implementation

| Action | Current | Spec | Status |
|--------|---------|------|--------|
| **Cancel** | ✅ Implemented | ✅ Required | Works but different endpoint |
| **Preempt** | ❌ Not implemented | ✅ Required | End vote early + finalize results |
| **Delete** | ❌ Not implemented | ✅ Required | Delete future votes |

**Spec requirement:**
```
POST /votes/{vote_uuid}/action
Body: { "action": "preempt|cancel|delete" }
```

**Current:**
```
POST /api/v1/votes/{vote_id}/cancel
Body: { "cancellation_source": "string" }
```

**Missing logic:**
- **Preempt**: Should finalize results when ending early
- **Delete**: Should only work on future votes, permanent deletion
- **Unified action endpoint**: Spec uses one endpoint for all actions

---

## 7. Status Calculation

### ⚠️ Different Approach

**Current implementation:**
- Status stored as enum in database: `SCHEDULED/OPEN/CLOSED/CANCELLED`
- Updated via lifecycle transitions
- Complex: tracks actual_start, actual_end, cancelled_at

**Spec requirement:**
- Status computed from current time vs start_time/end_time:
  - `active`: current_time >= start_time AND current_time < end_time
  - `future`: current_time < start_time
  - `past`: current_time >= end_time

**Gap:**
- Need to add computed status logic for GET endpoints
- Current status enum doesn't map directly to active/future/past
- CANCELLED status is separate from time-based status

---

## 8. Authentication & Authorization

### ✅ Implemented (Keycloak)

**Current implementation:**
- Keycloak token validation working (src/kc_api.py)
- Bearer token authentication configured
- Has `verify_token` dependency in main.py

**Gap:**
- Token validation not applied to vote API endpoints (see vote_api.py line 51, 77, 88, 101, 110 - commented out)
- Need to extract user_id from token for vote submission tracking

---

## 9. Response Format Differences

### Current API Response Format

```python
# POST /api/v1/votes/create returns:
{"id": "uuid-string"}

# Search endpoints return:
[VoteLifecycle objects with nested Vote]
```

### Spec Response Format

```json
{
  "vote_uuid": "uuid",
  "title": "string",
  "type": "single_choice",
  "start_time": "ISO datetime",
  "end_time": "ISO datetime",
  "options": {},
  "results": null
}
```

**Gap:** Response serialization needs complete rewrite to match spec format.

---

## 10. Validation Rules

### ❌ Missing Validation

**Vote Creation Validation (from spec):**
- ❌ Title required (field doesn't exist)
- ❌ Type must be one of 4 types
- ❌ end_time > start_time
- ❌ options.options array must have at least 2 items
- ❌ Type-specific validation (maxSelections, mustRankAll, totalPoints, etc.)

**Vote Submission Validation (from spec):**
- ❌ Vote must be in "active" status
- ❌ User can only vote once per vote
- ❌ Type-specific validation for each vote type

**Current state:** Basic Pydantic validation on request models, but no business logic validation.

---

## 11. Missing Features Summary

### Critical (Blocks frontend integration)
1. ❌ Vote submission endpoint and system
2. ❌ User voting tracking (prevent duplicates)
3. ❌ GET /votes?status={status} endpoint
4. ❌ GET /votes/{vote_uuid} endpoint
5. ❌ Title field in vote model
6. ❌ Type-specific vote validation
7. ❌ Results calculation from submissions

### High Priority
8. ❌ Vote type schemas and validation (4 types)
9. ❌ Time-based status calculation
10. ❌ Preempt and delete actions
11. ❌ Response format matching spec
12. ❌ Error response format standardization

### Medium Priority
13. ⚠️ Apply authentication to all endpoints
14. ⚠️ Unified action endpoint (currently separate cancel endpoint)
15. ⚠️ Proper validation error messages

---

## 12. Architectural Decisions Needed

### Decision 1: Department Support
**Question:** Should we maintain department-based features?
- **Current:** Department_path is core to data model
- **Spec:** No mention of departments

**Options:**
- A) Remove department support (align with spec)
- B) Keep departments as optional/additional feature
- C) Map departments to metadata field

### Decision 2: Lifecycle Complexity
**Question:** Keep complex lifecycle tracking?
- **Current:** Separate VoteLifecycle table with actual_start, actual_end, etc.
- **Spec:** Simple time-based status

**Options:**
- A) Simplify to match spec (remove lifecycle table)
- B) Keep lifecycle but hide from API
- C) Expose lifecycle as advanced features

### Decision 3: Schema Versioning
**Question:** Keep schema_version, vote_version_id fields?
- **Current:** Has version tracking
- **Spec:** No versioning

**Options:**
- A) Remove versioning (align with spec)
- B) Keep in database, hide from API
- C) Map to metadata

### Decision 4: External ID
**Question:** Keep external_id field?
- **Current:** Supports external system integration
- **Spec:** No external_id

**Options:**
- A) Remove (align with spec)
- B) Keep for future integration
- C) Map to metadata

---

## 13. Effort Estimation

### High Effort (Major Development)
- **Vote submission system** - 5-8 hours
  - Create VoteSubmission model
  - Implement submission endpoint
  - Add duplicate prevention
  - Type-specific submission validation

- **Results calculation** - 4-6 hours
  - Implement 4 different aggregation algorithms
  - Results calculation triggers
  - Type-specific results formatting

- **Vote type schemas** - 3-5 hours
  - Define Pydantic models for 4 types
  - Validation logic per type
  - Option structure validation
  - Submission structure validation

### Medium Effort
- **New GET endpoints** - 2-3 hours
  - GET /votes?status={status}
  - GET /votes/{vote_uuid}
  - Response serialization

- **Status calculation** - 2-3 hours
  - Time-based status logic
  - Integration with existing status enum

- **Action system** - 2-3 hours
  - Unified action endpoint
  - Preempt logic (finalize results)
  - Delete logic (future votes only)

### Low Effort
- **Add title field** - 1 hour (migration + model update)
- **Apply authentication** - 1 hour
- **Error format standardization** - 1-2 hours

### Total Estimated Effort: 20-30 hours

---

## 14. Migration Path Recommendations

### Option A: Clean Slate (Recommended if possible)
**Pros:**
- Cleaner implementation matching spec
- Faster development
- Less technical debt

**Cons:**
- Lose existing features (departments, lifecycle tracking)
- Need data migration if production data exists

**Steps:**
1. Create new branch
2. Redesign database schema to match spec
3. Implement all missing endpoints
4. Migrate/archive old system

### Option B: Incremental Addition
**Pros:**
- Keep existing features
- Less risky
- Gradual rollout

**Cons:**
- More complex codebase
- Maintain two systems
- Higher technical debt

**Steps:**
1. Add new endpoints alongside old ones
2. Add VoteSubmission table
3. Implement vote type validation
4. Build results calculation
5. Gradually deprecate old endpoints

### Option C: Hybrid Approach
**Pros:**
- Balance between clean and incremental
- Can preserve some existing features

**Cons:**
- Requires careful architectural planning

**Steps:**
1. Add title field to existing Vote model
2. Add VoteSubmission table
3. Implement missing endpoints
4. Map departments to vote_metadata
5. Keep lifecycle table but simplify API responses

---

## 15. Immediate Next Steps

### Phase 1: Foundation (Week 1)
1. **Decision making**: Decide on architectural approach (A/B/C above)
2. **Add title field**: Migration + model update
3. **Create VoteSubmission model**: Database schema
4. **Implement GET endpoints**: Basic vote retrieval

### Phase 2: Core Features (Week 2)
5. **Vote type validation**: Pydantic models for 4 types
6. **Submission endpoint**: POST /votes/{uuid}/submit
7. **Duplicate prevention**: User voting tracking
8. **Status calculation**: Time-based logic

### Phase 3: Advanced Features (Week 3)
9. **Results calculation**: All 4 vote type algorithms
10. **Action system**: Preempt and delete
11. **Response serialization**: Match spec format
12. **Validation & errors**: Comprehensive validation

### Phase 4: Polish (Week 4)
13. **Apply authentication**: All endpoints
14. **Error handling**: Standardized format
15. **Testing**: Integration tests
16. **Documentation**: API docs update

---

## Conclusion

The current implementation has a **solid foundation** with:
- ✅ Database setup with SQLAlchemy
- ✅ Keycloak authentication
- ✅ FastAPI framework
- ✅ Alembic migrations

However, it's missing **critical frontend-facing features**:
- ❌ Vote submission system (most critical)
- ❌ Results calculation
- ❌ Vote type validation
- ❌ Time-based status queries

**Recommendation:** Proceed with **Option C (Hybrid Approach)** to preserve existing work while adding spec-required features. This balances development speed with code quality.

**Priority order:**
1. Vote submission system (critical blocker)
2. GET endpoints for frontend (critical blocker)
3. Vote type validation (high priority)
4. Results calculation (high priority)
5. Everything else (medium/low priority)
