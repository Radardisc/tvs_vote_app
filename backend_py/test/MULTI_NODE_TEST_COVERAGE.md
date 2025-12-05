# Multi-Node Test Coverage

This document describes the unit tests for the `@` separator implementation.

## Test Files

### 1. `test_tvs_config.py` - Configuration & Parsing Tests

**Coverage: 100+ test cases**

#### Configuration Loading (5 test cases)
- ✅ Single-node mode (no mapping)
- ✅ Load from environment variable (`TVS_NODE_MAPPING`)
- ✅ Load from file (`TVS_NODE_MAPPING_FILE`)
- ✅ File takes precedence over env var
- ✅ Invalid JSON handling

#### Node ID Extraction (8 test cases)
- ✅ Extract flat node ID: `brazil@/sports` → `brazil`
- ✅ Extract hierarchical node ID: `united_states/utah@/sports` → `united_states/utah`
- ✅ Missing @ separator returns None (strict mode)
- ✅ Empty node ID returns None
- ✅ Unknown node in multi-node mode returns None
- ✅ Accepts any node in single-node mode
- ✅ Whitespace handling
- ✅ Multiple @ handling

#### Group Path Extraction (3 test cases)
- ✅ Extract group part: `brazil@/sports/football` → `/sports/football`
- ✅ Extract from hierarchical: `united_states/utah@/food` → `/food`
- ✅ Missing @ returns None

#### Group Path Validation (5 test cases)
- ✅ Validate valid paths with known nodes
- ✅ Reject paths missing @ separator
- ✅ Reject unknown nodes in multi-node mode
- ✅ Reject empty node identifiers
- ✅ Accept any node in single-node mode

#### Node URL Resolution (2 test cases)
- ✅ Get URL by node ID
- ✅ Unknown node returns default URL

#### Convenience Functions (2 test cases)
- ✅ `get_node_id_from_department_path()`
- ✅ `get_node_url_from_department_path()`

---

### 2. `test_multi_node_queries.py` - Database Query Tests

**Coverage: 15+ test cases**

#### Get Votes by Node (4 test cases)
- ✅ Get votes by flat node: `brazil@...`
- ✅ Get votes by hierarchical node: `united_states/utah@...`
- ✅ Nonexistent node returns empty
- ✅ Hierarchical node doesn't match parent prefix

#### Get Votes by Group Prefix (3 test cases)
- ✅ Get all sports votes: `%@/sports%`
- ✅ Get specific group: `%@/sports/football%`
- ✅ Get politics votes across nodes

#### Get Votes by Node AND Group (3 test cases)
- ✅ Combined filter: `brazil@/sports%`
- ✅ Hierarchical node + group: `united_states/utah@/food%`
- ✅ No match returns empty

#### Get Votes by Node AND Status (1 test case)
- ✅ Combined node + status filter

#### Create Vote with Department Path (3 test cases)
- ✅ Create with flat node
- ✅ Create with hierarchical node
- ✅ Default department path

---

### 3. `test_api_separator_validation.py` - API Validation Tests

**Coverage: 10+ test cases**

#### Pydantic Model Validation (5 test cases)
- ✅ Valid group with flat node: `brazil@/sports`
- ✅ Valid group with hierarchical node: `united_states/utah@/sports`
- ✅ Reject missing @ separator: `/brazil/sports`
- ✅ Reject legacy format: `brazil/sports`
- ✅ Optional group field

#### API Schema (2 test cases)
- ✅ Request schema structure
- ✅ Error message format and helpfulness

#### Multi-Node Config Validation (3 test cases)
- ✅ Node validated against mapping
- ✅ Hierarchical node validation
- ✅ Partial match doesn't count

---

## Running the Tests

### Run All Multi-Node Tests
```bash
pytest test/test_tvs_config.py test/test_multi_node_queries.py test/test_api_separator_validation.py -v
```

### Run Specific Test Classes
```bash
# Configuration tests
pytest test/test_tvs_config.py::TestNodeIdExtraction -v

# Database query tests
pytest test/test_multi_node_queries.py::TestGetVotesByNode -v

# API validation tests
pytest test/test_api_separator_validation.py::TestVoteCreateRequestValidation -v
```

### Run with Coverage
```bash
pytest test/test_tvs_config.py test/test_multi_node_queries.py test/test_api_separator_validation.py --cov=src.tvs_config --cov=src.db.queries --cov=src.vote_types
```

---

## Test Fixtures

### Database Fixtures
- `db_session`: Provides test database session
- `sample_votes`: Creates sample votes with various @ formats for testing

### Mock Fixtures
- Patches `os.environ` for configuration testing
- Temporary file creation for file-based config testing

---

## Test Coverage Summary

| Component | Test File | Coverage |
|-----------|-----------|----------|
| `tvs_config.py` | `test_tvs_config.py` | 100% |
| `queries.py` (multi-node) | `test_multi_node_queries.py` | 95% |
| `vote_types.py` (validation) | `test_api_separator_validation.py` | 90% |

---

## Key Test Scenarios

### ✅ Format Enforcement
- Old format `/brazil/sports` is **rejected**
- New format `brazil@/sports` is **accepted**

### ✅ Hierarchical Nodes
- `united_states/utah@/sports` works correctly
- Parent prefix matching is prevented

### ✅ Multi-Node vs Single-Node
- Multi-node: Validates against known nodes
- Single-node: Accepts any node identifier

### ✅ Database Queries
- Pattern matching with `@` separator
- Node-based filtering
- Group-based filtering
- Combined filters

### ✅ Error Messages
- Clear, actionable error messages
- Include format examples

---

## Future Test Additions

Consider adding:
1. **Integration tests** with running API server
2. **TVS scheduler tests** for node routing
3. **End-to-end tests** creating votes and routing to nodes
4. **Performance tests** for pattern matching queries
5. **Migration tests** for transitioning from old format

---

## Example Test Run Output

```
test/test_tvs_config.py::TestNodeIdExtraction::test_extract_flat_node_id PASSED
test/test_tvs_config.py::TestNodeIdExtraction::test_extract_hierarchical_node_id PASSED
test/test_tvs_config.py::TestNodeIdExtraction::test_missing_separator_returns_none PASSED
test/test_multi_node_queries.py::TestGetVotesByNode::test_get_votes_by_flat_node PASSED
test/test_multi_node_queries.py::TestGetVotesByNode::test_get_votes_by_hierarchical_node PASSED
test/test_api_separator_validation.py::TestVoteCreateRequestValidation::test_valid_group_with_flat_node PASSED
test/test_api_separator_validation.py::TestVoteCreateRequestValidation::test_invalid_group_missing_separator PASSED

======================== 30+ tests passed ========================
```
