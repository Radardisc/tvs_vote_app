"""
Unit tests for TVS Client with mocked HTTP responses.
Tests all TVS API interactions without requiring a running TVS instance.
"""

import pytest
from uuid import uuid4, UUID
import httpx
from pytest_httpx import HTTPXMock

from tvs_client import TVSClient, TVSClientConfig, get_tvs_client, close_tvs_client


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def tvs_config():
    """Provides a test TVS configuration"""
    config = TVSClientConfig()
    config.base_url = "http://test-tvs.example.com:8090"
    config.timeout = 10.0
    config.node_quorum_desired = 3
    config.node_quorum_minimum = 2
    return config


@pytest.fixture
async def tvs_client(tvs_config):
    """Provides a TVS client instance for testing"""
    client = TVSClient(tvs_config)
    yield client
    await client.close()


@pytest.fixture
def sample_vote_uuid():
    """Provides a sample vote UUID"""
    return uuid4()


# ============================================================================
# Configuration Tests
# ============================================================================

def test_tvs_config_defaults():
    """Test TVSClientConfig loads defaults correctly"""
    config = TVSClientConfig()

    assert config.base_url == "http://localhost:8090"  # Default from env or fallback
    assert config.timeout == 30.0  # From .env.test
    assert config.headers["Content-Type"] == "application/json"
    assert config.headers["Accept"] == "application/json"


def test_tvs_config_custom():
    """Test TVSClientConfig with custom values"""
    config = TVSClientConfig()
    config.base_url = "http://custom-tvs.example.com"
    config.timeout = 60.0
    config.node_quorum_desired = 5
    config.node_quorum_minimum = 3

    assert config.base_url == "http://custom-tvs.example.com"
    assert config.timeout == 60.0
    assert config.node_quorum_desired == 5
    assert config.node_quorum_minimum == 3


# ============================================================================
# start_vote Tests
# ============================================================================

@pytest.mark.asyncio
async def test_start_vote_success(tvs_client: TVSClient, httpx_mock: HTTPXMock):
    """Test starting a vote successfully"""
    expected_uuid = str(uuid4())

    httpx_mock.add_response(
        method="POST",
        url="http://test-tvs.example.com:8090/start_vote",
        json={
            "vote_uuid": expected_uuid,
            "quality": "Healthy"
        },
        status_code=200
    )

    result = await tvs_client.start_vote(
        vote_type="single_choice",
        vote_options={"options": ["Option A", "Option B", "Option C"]},
        duration_seconds=3600
    )

    assert result["vote_uuid"] == expected_uuid
    assert result["quality"] == "Healthy"


@pytest.mark.asyncio
async def test_start_vote_with_custom_quorums(tvs_client: TVSClient, httpx_mock: HTTPXMock):
    """Test starting a vote with custom quorum settings"""
    expected_uuid = str(uuid4())

    def check_request_body(request: httpx.Request):
        body = request.read().decode()
        import json
        data = json.loads(body)

        # Verify quorums are in the request
        assert data["vote_specification"]["selecting_node_quorum"]["desired"] == 5
        assert data["vote_specification"]["selecting_node_quorum"]["minimum"] == 3
        assert data["vote_specification"]["transaction_node_quorum"]["desired"] == 5
        assert data["vote_specification"]["transaction_node_quorum"]["minimum"] == 3

        return httpx.Response(
            status_code=200,
            json={"vote_uuid": expected_uuid, "quality": "Acceptable"}
        )

    httpx_mock.add_callback(check_request_body, url="http://test-tvs.example.com:8090/start_vote")

    result = await tvs_client.start_vote(
        vote_type="multiple_choice",
        vote_options={"options": ["A", "B", "C"], "maxSelections": 2},
        duration_seconds=7200,
        selecting_quorum={"desired": 5, "minimum": 3},
        transaction_quorum={"desired": 5, "minimum": 3}
    )

    assert result["vote_uuid"] == expected_uuid
    assert result["quality"] == "Acceptable"


@pytest.mark.asyncio
async def test_start_vote_insufficient_quality(tvs_client: TVSClient, httpx_mock: HTTPXMock):
    """Test starting a vote with insufficient node quality"""
    httpx_mock.add_response(
        method="POST",
        url="http://test-tvs.example.com:8090/start_vote",
        json={
            "vote_uuid": str(uuid4()),
            "quality": "Insufficient"
        },
        status_code=200
    )

    result = await tvs_client.start_vote(
        vote_type="ranked_order",
        vote_options={"options": ["Candidate 1", "Candidate 2"], "mustRankAll": True},
        duration_seconds=1800
    )

    assert result["quality"] == "Insufficient"


@pytest.mark.asyncio
async def test_start_vote_server_error(tvs_client: TVSClient, httpx_mock: HTTPXMock):
    """Test starting a vote when server returns error"""
    httpx_mock.add_response(
        method="POST",
        url="http://test-tvs.example.com:8090/start_vote",
        json={"error": "Internal server error"},
        status_code=500
    )

    with pytest.raises(httpx.HTTPStatusError):
        await tvs_client.start_vote(
            vote_type="single_choice",
            vote_options={"options": ["A", "B"]},
            duration_seconds=3600
        )


@pytest.mark.asyncio
async def test_start_vote_validates_request_body(tvs_client: TVSClient, httpx_mock: HTTPXMock):
    """Test that start_vote sends correct request structure"""
    def validate_request(request: httpx.Request):
        body = request.read().decode()
        import json
        data = json.loads(body)

        # Verify structure matches TVS API schema
        assert "vote_specification" in data
        spec = data["vote_specification"]
        assert "selecting_node_quorum" in spec
        assert "transaction_node_quorum" in spec
        assert "vote_schema" in spec
        assert "vote_duration" in spec
        assert "vote_auth_scheme" in spec

        # Verify vote schema
        schema = spec["vote_schema"]
        assert schema["type"] == "point_distribution"
        assert schema["version"] == "1.0.0"
        assert "options" in schema["options"]
        assert schema["results"] is None

        # Verify duration format [seconds, nanoseconds]
        assert spec["vote_duration"] == [3600, 0]

        # Verify auth scheme
        assert spec["vote_auth_scheme"]["encoded_string"] == "header$X-Voter-Id"

        return httpx.Response(
            status_code=200,
            json={"vote_uuid": str(uuid4()), "quality": "Healthy"}
        )

    httpx_mock.add_callback(validate_request, url="http://test-tvs.example.com:8090/start_vote")

    await tvs_client.start_vote(
        vote_type="point_distribution",
        vote_options={
            "options": ["Project A", "Project B"],
            "totalPoints": 100
        },
        duration_seconds=3600
    )


# ============================================================================
# get_vote_info Tests
# ============================================================================

@pytest.mark.asyncio
async def test_get_vote_info_success(tvs_client: TVSClient, httpx_mock: HTTPXMock, sample_vote_uuid: UUID):
    """Test getting vote info successfully"""
    httpx_mock.add_response(
        method="GET",
        url=f"http://test-tvs.example.com:8090/vote/{sample_vote_uuid}",
        json={
            "vote_uuid": str(sample_vote_uuid),
            "status": "active",
            "vote_urls": {
                "node1": f"http://node1.example.com/cast_vote/{sample_vote_uuid}",
                "node2": f"http://node2.example.com/cast_vote/{sample_vote_uuid}",
                "node3": f"http://node3.example.com/cast_vote/{sample_vote_uuid}"
            }
        },
        status_code=200
    )

    result = await tvs_client.get_vote_info(sample_vote_uuid)

    assert result is not None
    assert result["vote_uuid"] == str(sample_vote_uuid)
    assert result["status"] == "active"
    assert "vote_urls" in result
    assert len(result["vote_urls"]) == 3


@pytest.mark.asyncio
async def test_get_vote_info_not_found(tvs_client: TVSClient, httpx_mock: HTTPXMock, sample_vote_uuid: UUID):
    """Test getting vote info when vote doesn't exist"""
    httpx_mock.add_response(
        method="GET",
        url=f"http://test-tvs.example.com:8090/vote/{sample_vote_uuid}",
        json={"error": "Vote not found"},
        status_code=404
    )

    result = await tvs_client.get_vote_info(sample_vote_uuid)

    assert result is None


@pytest.mark.asyncio
async def test_get_vote_info_server_error(tvs_client: TVSClient, httpx_mock: HTTPXMock, sample_vote_uuid: UUID):
    """Test getting vote info when server returns error"""
    httpx_mock.add_response(
        method="GET",
        url=f"http://test-tvs.example.com:8090/vote/{sample_vote_uuid}",
        json={"error": "Internal server error"},
        status_code=500
    )

    with pytest.raises(httpx.HTTPStatusError):
        await tvs_client.get_vote_info(sample_vote_uuid)


# ============================================================================
# get_vote_results Tests
# ============================================================================

@pytest.mark.asyncio
async def test_get_vote_results_success(tvs_client: TVSClient, httpx_mock: HTTPXMock, sample_vote_uuid: UUID):
    """Test getting vote results successfully"""
    httpx_mock.add_response(
        method="GET",
        url=f"http://test-tvs.example.com:8090/results/{sample_vote_uuid}",
        json={
            "vote_uuid": str(sample_vote_uuid),
            "status": "completed",
            "results": {
                "total_voters": 10,
                "options": {
                    "Option A": 6,
                    "Option B": 4
                }
            }
        },
        status_code=200
    )

    result = await tvs_client.get_vote_results(sample_vote_uuid)

    assert result is not None
    assert result["status"] == "completed"
    assert result["results"]["total_voters"] == 10
    assert result["results"]["options"]["Option A"] == 6


@pytest.mark.asyncio
async def test_get_vote_results_not_available(tvs_client: TVSClient, httpx_mock: HTTPXMock, sample_vote_uuid: UUID):
    """Test getting results when vote hasn't completed yet"""
    httpx_mock.add_response(
        method="GET",
        url=f"http://test-tvs.example.com:8090/results/{sample_vote_uuid}",
        json={"error": "Results not available yet"},
        status_code=404
    )

    result = await tvs_client.get_vote_results(sample_vote_uuid)

    assert result is None


@pytest.mark.asyncio
async def test_get_vote_results_server_error(tvs_client: TVSClient, httpx_mock: HTTPXMock, sample_vote_uuid: UUID):
    """Test getting results when server returns error"""
    httpx_mock.add_response(
        method="GET",
        url=f"http://test-tvs.example.com:8090/results/{sample_vote_uuid}",
        json={"error": "Internal server error"},
        status_code=500
    )

    with pytest.raises(httpx.HTTPStatusError):
        await tvs_client.get_vote_results(sample_vote_uuid)


# ============================================================================
# cancel_vote Tests
# ============================================================================

@pytest.mark.asyncio
async def test_cancel_vote_success(tvs_client: TVSClient, httpx_mock: HTTPXMock, sample_vote_uuid: UUID):
    """Test cancelling a vote successfully"""
    httpx_mock.add_response(
        method="PUT",
        url=f"http://test-tvs.example.com:8090/cancel_vote/{sample_vote_uuid}",
        json={"status": "cancelled"},
        status_code=200
    )

    result = await tvs_client.cancel_vote(sample_vote_uuid)

    assert result is True


@pytest.mark.asyncio
async def test_cancel_vote_not_found(tvs_client: TVSClient, httpx_mock: HTTPXMock, sample_vote_uuid: UUID):
    """Test cancelling a vote that doesn't exist"""
    httpx_mock.add_response(
        method="PUT",
        url=f"http://test-tvs.example.com:8090/cancel_vote/{sample_vote_uuid}",
        json={"error": "Vote not found"},
        status_code=404
    )

    result = await tvs_client.cancel_vote(sample_vote_uuid)

    assert result is False


@pytest.mark.asyncio
async def test_cancel_vote_invalid_state(tvs_client: TVSClient, httpx_mock: HTTPXMock, sample_vote_uuid: UUID):
    """Test cancelling a vote that's not in cancellable state"""
    httpx_mock.add_response(
        method="PUT",
        url=f"http://test-tvs.example.com:8090/cancel_vote/{sample_vote_uuid}",
        json={"error": "Vote already completed"},
        status_code=400
    )

    result = await tvs_client.cancel_vote(sample_vote_uuid)

    assert result is False


@pytest.mark.asyncio
async def test_cancel_vote_server_error(tvs_client: TVSClient, httpx_mock: HTTPXMock, sample_vote_uuid: UUID):
    """Test cancelling vote when server returns error"""
    httpx_mock.add_response(
        method="PUT",
        url=f"http://test-tvs.example.com:8090/cancel_vote/{sample_vote_uuid}",
        json={"error": "Internal server error"},
        status_code=500
    )

    with pytest.raises(httpx.HTTPStatusError):
        await tvs_client.cancel_vote(sample_vote_uuid)


# ============================================================================
# preempt_vote Tests
# ============================================================================

@pytest.mark.asyncio
async def test_preempt_vote_success(tvs_client: TVSClient, httpx_mock: HTTPXMock, sample_vote_uuid: UUID):
    """Test preempting a vote successfully"""
    httpx_mock.add_response(
        method="PUT",
        url=f"http://test-tvs.example.com:8090/preempt_vote/{sample_vote_uuid}",
        json={"status": "preempted"},
        status_code=200
    )

    result = await tvs_client.preempt_vote(sample_vote_uuid)

    assert result is True


@pytest.mark.asyncio
async def test_preempt_vote_not_found(tvs_client: TVSClient, httpx_mock: HTTPXMock, sample_vote_uuid: UUID):
    """Test preempting a vote that doesn't exist"""
    httpx_mock.add_response(
        method="PUT",
        url=f"http://test-tvs.example.com:8090/preempt_vote/{sample_vote_uuid}",
        json={"error": "Vote not found"},
        status_code=404
    )

    result = await tvs_client.preempt_vote(sample_vote_uuid)

    assert result is False


@pytest.mark.asyncio
async def test_preempt_vote_invalid_state(tvs_client: TVSClient, httpx_mock: HTTPXMock, sample_vote_uuid: UUID):
    """Test preempting a vote that's not in active state"""
    httpx_mock.add_response(
        method="PUT",
        url=f"http://test-tvs.example.com:8090/preempt_vote/{sample_vote_uuid}",
        json={"error": "Vote not active"},
        status_code=400
    )

    result = await tvs_client.preempt_vote(sample_vote_uuid)

    assert result is False


@pytest.mark.asyncio
async def test_preempt_vote_server_error(tvs_client: TVSClient, httpx_mock: HTTPXMock, sample_vote_uuid: UUID):
    """Test preempting vote when server returns error"""
    httpx_mock.add_response(
        method="PUT",
        url=f"http://test-tvs.example.com:8090/preempt_vote/{sample_vote_uuid}",
        json={"error": "Internal server error"},
        status_code=500
    )

    with pytest.raises(httpx.HTTPStatusError):
        await tvs_client.preempt_vote(sample_vote_uuid)


# ============================================================================
# Vote List Tests
# ============================================================================

@pytest.mark.asyncio
async def test_get_active_votes(tvs_client: TVSClient, httpx_mock: HTTPXMock):
    """Test getting list of active votes"""
    httpx_mock.add_response(
        method="GET",
        url="http://test-tvs.example.com:8090/votes/active",
        json=[
            {"vote_uuid": str(uuid4()), "status": "active", "started_at": "2025-01-01T00:00:00Z"},
            {"vote_uuid": str(uuid4()), "status": "active", "started_at": "2025-01-01T01:00:00Z"}
        ],
        status_code=200
    )

    result = await tvs_client.get_active_votes()

    assert isinstance(result, list)
    assert len(result) == 2
    assert all(v["status"] == "active" for v in result)


@pytest.mark.asyncio
async def test_get_active_votes_empty(tvs_client: TVSClient, httpx_mock: HTTPXMock):
    """Test getting active votes when none exist"""
    httpx_mock.add_response(
        method="GET",
        url="http://test-tvs.example.com:8090/votes/active",
        json=[],
        status_code=200
    )

    result = await tvs_client.get_active_votes()

    assert isinstance(result, list)
    assert len(result) == 0


@pytest.mark.asyncio
async def test_get_completed_votes(tvs_client: TVSClient, httpx_mock: HTTPXMock):
    """Test getting list of completed votes"""
    httpx_mock.add_response(
        method="GET",
        url="http://test-tvs.example.com:8090/votes/completed",
        json=[
            {"vote_uuid": str(uuid4()), "status": "completed", "completed_at": "2025-01-01T00:00:00Z"},
            {"vote_uuid": str(uuid4()), "status": "completed", "completed_at": "2025-01-01T01:00:00Z"},
            {"vote_uuid": str(uuid4()), "status": "completed", "completed_at": "2025-01-01T02:00:00Z"}
        ],
        status_code=200
    )

    result = await tvs_client.get_completed_votes()

    assert isinstance(result, list)
    assert len(result) == 3
    assert all(v["status"] == "completed" for v in result)


@pytest.mark.asyncio
async def test_get_cancelled_votes(tvs_client: TVSClient, httpx_mock: HTTPXMock):
    """Test getting list of cancelled votes"""
    httpx_mock.add_response(
        method="GET",
        url="http://test-tvs.example.com:8090/votes/cancelled",
        json=[
            {"vote_uuid": str(uuid4()), "status": "cancelled"}
        ],
        status_code=200
    )

    result = await tvs_client.get_cancelled_votes()

    assert isinstance(result, list)
    assert len(result) == 1
    assert result[0]["status"] == "cancelled"


# ============================================================================
# Client Lifecycle Tests
# ============================================================================

@pytest.mark.asyncio
async def test_client_close(tvs_config):
    """Test closing the client properly"""
    client = TVSClient(tvs_config)
    assert client.client is not None
    assert client.client.is_closed is False

    await client.close()
    # Verify client is closed using the is_closed property
    assert client.client.is_closed is True


@pytest.mark.asyncio
async def test_singleton_get_tvs_client():
    """Test singleton pattern for get_tvs_client"""
    # Clean up any existing singleton
    await close_tvs_client()

    client1 = get_tvs_client()
    client2 = get_tvs_client()

    assert client1 is client2
    assert client1 is not None

    # Clean up
    await close_tvs_client()


@pytest.mark.asyncio
async def test_singleton_close_tvs_client():
    """Test closing the singleton client"""
    await close_tvs_client()  # Ensure clean state

    client = get_tvs_client()
    assert client is not None

    await close_tvs_client()

    # Getting again should create a new instance
    new_client = get_tvs_client()
    assert new_client is not None
    assert new_client is not client

    # Clean up
    await close_tvs_client()


# ============================================================================
# Integration-like Tests (Complex Scenarios)
# ============================================================================

@pytest.mark.asyncio
async def test_full_vote_workflow(tvs_client: TVSClient, httpx_mock: HTTPXMock):
    """Test complete workflow: start -> get info -> get results"""
    vote_uuid = str(uuid4())

    # 1. Start vote
    httpx_mock.add_response(
        method="POST",
        url="http://test-tvs.example.com:8090/start_vote",
        json={"vote_uuid": vote_uuid, "quality": "Healthy"},
        status_code=200
    )

    # 2. Get vote info (URLs available)
    httpx_mock.add_response(
        method="GET",
        url=f"http://test-tvs.example.com:8090/vote/{vote_uuid}",
        json={
            "vote_uuid": vote_uuid,
            "status": "active",
            "vote_urls": {"node1": f"http://node1.example.com/cast_vote/{vote_uuid}"}
        },
        status_code=200
    )

    # 3. Get results
    httpx_mock.add_response(
        method="GET",
        url=f"http://test-tvs.example.com:8090/results/{vote_uuid}",
        json={
            "vote_uuid": vote_uuid,
            "status": "completed",
            "results": {"total_voters": 5, "options": {"A": 3, "B": 2}}
        },
        status_code=200
    )

    # Execute workflow
    start_result = await tvs_client.start_vote("single_choice", {"options": ["A", "B"]}, 3600)
    assert start_result["vote_uuid"] == vote_uuid

    info_result = await tvs_client.get_vote_info(UUID(vote_uuid))
    assert info_result["status"] == "active"
    assert "vote_urls" in info_result

    results = await tvs_client.get_vote_results(UUID(vote_uuid))
    assert results["status"] == "completed"
    assert results["results"]["total_voters"] == 5


@pytest.mark.asyncio
async def test_retry_pattern_for_urls(tvs_client: TVSClient, httpx_mock: HTTPXMock):
    """Test retrying to get vote URLs (simulates scheduler polling)"""
    vote_uuid = str(uuid4())

    # First call: URLs not available yet
    httpx_mock.add_response(
        method="GET",
        url=f"http://test-tvs.example.com:8090/vote/{vote_uuid}",
        json={"vote_uuid": vote_uuid, "status": "active", "vote_urls": None},
        status_code=200
    )

    # Second call: URLs now available
    httpx_mock.add_response(
        method="GET",
        url=f"http://test-tvs.example.com:8090/vote/{vote_uuid}",
        json={
            "vote_uuid": vote_uuid,
            "status": "active",
            "vote_urls": {"node1": "http://node1.example.com/cast_vote/123"}
        },
        status_code=200
    )

    # First attempt
    result1 = await tvs_client.get_vote_info(UUID(vote_uuid))
    assert result1["vote_urls"] is None

    # Second attempt (after delay)
    result2 = await tvs_client.get_vote_info(UUID(vote_uuid))
    assert result2["vote_urls"] is not None
    assert "node1" in result2["vote_urls"]
