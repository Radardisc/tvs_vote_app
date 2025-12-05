"""
TVS Client - Handles communication with the Transaction Voting Service (TVS) cluster.

This module provides functions to interact with the TVS API for:
- Starting votes on the distributed cluster
- Fetching vote information and URLs
- Retrieving vote results
- Cancelling and preempting votes
"""

import os
import httpx
from typing import Optional, Dict, Any
from uuid import UUID
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class TVSClientConfig:
    """Configuration for TVS API client"""

    def __init__(self):
        self.base_url = os.getenv('TVS_API_URL', 'http://localhost:8090')
        self.timeout = float(os.getenv('TVS_REQUEST_TIMEOUT', '10.0'))
        self.node_quorum_desired = int(os.getenv('TVS_NODE_QUORUM_DESIRED', '3'))
        self.node_quorum_minimum = int(os.getenv('TVS_NODE_QUORUM_MINIMUM', '3'))

    @property
    def headers(self) -> Dict[str, str]:
        return {
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }


class TVSClient:
    """Client for interacting with TVS cluster API"""

    def __init__(self, config: Optional[TVSClientConfig] = None, base_url: Optional[str] = None):
        """
        Initialize TVS client.

        Args:
            config: Client configuration (optional)
            base_url: Override base URL for multi-node support (optional)
                     If provided, this takes precedence over config.base_url
        """
        self.config = config or TVSClientConfig()

        # Allow override of base_url for multi-node support
        effective_base_url = base_url or self.config.base_url

        self.client = httpx.AsyncClient(
            base_url=effective_base_url,
            timeout=self.config.timeout,
            headers=self.config.headers
        )

    async def close(self):
        """Close the HTTP client"""
        await self.client.aclose()

    async def start_vote(
        self,
        vote_type: str,
        vote_options: Dict[str, Any],
        duration_seconds: int,
        auth_scheme: str = "header$X-Voter-Id",
        selecting_quorum: Optional[Dict[str, int]] = None,
        transaction_quorum: Optional[Dict[str, int]] = None
    ) -> Dict[str, Any]:
        """
        Start a new vote on the TVS cluster.

        Args:
            vote_type: Type of vote (single_choice, multiple_choice, ranked_order, point_distribution)
            vote_options: Vote options structure (depends on vote_type)
            duration_seconds: Vote duration in seconds
            auth_scheme: Authentication scheme string (recommended: read from TVS_AUTH_SCHEME env var)
            selecting_quorum: Node quorum for selection (default: from config)
            transaction_quorum: Node quorum for transactions (default: from config)

        Returns:
            Dict with 'vote_uuid' (str) and 'quality' (str: Healthy/Acceptable/Insufficient/Failed)

        Raises:
            httpx.HTTPStatusError: If the request fails
        """
        if selecting_quorum is None:
            selecting_quorum = {
                "desired": self.config.node_quorum_desired,
                "minimum": self.config.node_quorum_minimum
            }

        if transaction_quorum is None:
            transaction_quorum = {
                "desired": self.config.node_quorum_desired,
                "minimum": self.config.node_quorum_minimum
            }

        request_body = {
            "vote_specification": {
                "selecting_node_quorum": selecting_quorum,
                "transaction_node_quorum": transaction_quorum,
                "vote_schema": {
                    "type": vote_type,
                    "version": "1.0.0",
                    "options": vote_options,
                    "results": None
                },
                "vote_duration": [duration_seconds, 0],  # [seconds, nanoseconds]
                "vote_auth_scheme": {
                    "encoded_string": auth_scheme
                }
            }
        }

        logger.info(f"Starting vote on TVS: type={vote_type}, duration={duration_seconds}s")

        response = await self.client.post("/start_vote", json=request_body)
        response.raise_for_status()

        result = response.json()
        logger.info(f"Vote started on TVS: uuid={result.get('vote_uuid')}, quality={result.get('quality')}")

        return result

    async def get_vote_info(self, vote_uuid: UUID) -> Optional[Dict[str, Any]]:
        """
        Get detailed information about a vote from TVS.

        Args:
            vote_uuid: UUID of the vote

        Returns:
            Dict with vote information including 'vote_urls' if available, or None if not found
        """
        try:
            response = await self.client.get(f"/vote/{vote_uuid}")
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                logger.warning(f"Vote not found on TVS: {vote_uuid}")
                return None
            raise

    async def get_vote_results(self, vote_uuid: UUID) -> Optional[Dict[str, Any]]:
        """
        Get results for a completed vote from TVS.

        Args:
            vote_uuid: UUID of the vote

        Returns:
            Dict with vote results including 'status' and 'results', or None if not available
        """
        try:
            response = await self.client.get(f"/results/{vote_uuid}")
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                logger.warning(f"Results not available yet for vote: {vote_uuid}")
                return None
            raise

    async def cancel_vote(self, vote_uuid: UUID) -> bool:
        """
        Cancel an active vote on TVS.

        Args:
            vote_uuid: UUID of the vote to cancel

        Returns:
            True if successful, False if vote not found or not in correct state
        """
        try:
            response = await self.client.put(f"/cancel_vote/{vote_uuid}")
            response.raise_for_status()
            logger.info(f"Vote cancelled on TVS: {vote_uuid}")
            return True
        except httpx.HTTPStatusError as e:
            if e.response.status_code in [400, 404]:
                logger.warning(f"Cannot cancel vote on TVS: {vote_uuid} - {e.response.status_code}")
                return False
            raise

    async def preempt_vote(self, vote_uuid: UUID) -> bool:
        """
        Preempt (force early completion) of an active vote on TVS.

        Args:
            vote_uuid: UUID of the vote to preempt

        Returns:
            True if successful, False if vote not found or not in correct state
        """
        try:
            response = await self.client.put(f"/preempt_vote/{vote_uuid}")
            response.raise_for_status()
            logger.info(f"Vote preempted on TVS: {vote_uuid}")
            return True
        except httpx.HTTPStatusError as e:
            if e.response.status_code in [400, 404]:
                logger.warning(f"Cannot preempt vote on TVS: {vote_uuid} - {e.response.status_code}")
                return False
            raise

    async def get_active_votes(self) -> list[Dict[str, Any]]:
        """Get list of all active votes on TVS"""
        response = await self.client.get("/votes/active")
        response.raise_for_status()
        return response.json()

    async def get_completed_votes(self) -> list[Dict[str, Any]]:
        """Get list of all completed votes on TVS"""
        response = await self.client.get("/votes/completed")
        response.raise_for_status()
        return response.json()

    async def get_cancelled_votes(self) -> list[Dict[str, Any]]:
        """Get list of all cancelled votes on TVS"""
        response = await self.client.get("/votes/cancelled")
        response.raise_for_status()
        return response.json()


# Singleton instance
_tvs_client: Optional[TVSClient] = None


def get_tvs_client() -> TVSClient:
    """Get or create the singleton TVS client instance"""
    global _tvs_client
    if _tvs_client is None:
        _tvs_client = TVSClient()
    return _tvs_client


async def close_tvs_client():
    """Close the singleton TVS client"""
    global _tvs_client
    if _tvs_client is not None:
        await _tvs_client.close()
        _tvs_client = None


# Multi-node support functions

def get_tvs_client_for_node(node_id: str) -> TVSClient:
    """
    Get a TVS client configured for a specific node.

    This function creates a new client instance for routing requests to a specific
    TVS node based on the node mapping configuration.

    Args:
        node_id: Node identifier (e.g., 'brazil', 'usa', 'europe')

    Returns:
        TVSClient instance configured for the specified node

    Raises:
        ValueError: If node_id is not found in node mapping

    Example:
        >>> client = get_tvs_client_for_node('brazil')
        >>> # Client now routes to http://brazil.tvs.com:8090
        >>> result = await client.start_vote(...)
        >>> await client.close()
    """
    from tvs_config import get_tvs_node_config

    node_config = get_tvs_node_config()
    node_url = node_config.get_node_url(node_id)

    if not node_url:
        raise ValueError(f"Unknown TVS node identifier: {node_id}")

    logger.info(f"Creating TVS client for node '{node_id}': {node_url}")
    return TVSClient(base_url=node_url)


def get_tvs_client_for_vote(vote) -> TVSClient:
    """
    Get a TVS client for a specific vote based on its department_path.

    Uses prefix-based routing to determine which TVS node should handle the vote.

    Args:
        vote: Vote model instance with department_path attribute

    Returns:
        TVSClient instance configured for the vote's node, or default client
        if department_path doesn't have a matching route

    Example:
        >>> vote = Vote(department_path="/brazil/sports/football", ...)
        >>> client = get_tvs_client_for_vote(vote)
        >>> # Client routes to brazil node based on /brazil prefix
        >>> await client.start_vote(...)
        >>> await client.close()
    """
    from tvs_vote_node_mapping import get_node_mapping

    if not hasattr(vote, 'department_path') or not vote.department_path:
        logger.warning(f"Vote {vote.id} has no department_path, using default client")
        return get_tvs_client()

    # Get node mapping
    try:
        mapping = get_node_mapping()
        node_config = mapping.get_node_for_vote(vote.department_path)

        if node_config:
            logger.info(
                f"Routing vote {vote.id} to node '{node_config.node_id}' "
                f"(matched prefix '{node_config.prefix}' in '{vote.department_path}')"
            )
            # Create client with node's address
            return TVSClient(base_url=node_config.node_address)
        else:
            logger.warning(
                f"No node route found for department_path '{vote.department_path}', "
                f"using default client"
            )
            return get_tvs_client()
    except Exception as e:
        logger.error(f"Error getting node mapping for vote {vote.id}: {e}")
        return get_tvs_client()


def get_node_url_for_vote(vote) -> str:
    """
    Get the TVS node URL for a specific vote.

    Uses prefix-based routing to determine the node address.

    Args:
        vote: Vote model instance with department_path attribute

    Returns:
        Node URL string
    """
    from tvs_vote_node_mapping import get_node_mapping

    if not hasattr(vote, 'department_path') or not vote.department_path:
        return TVSClientConfig().base_url

    try:
        mapping = get_node_mapping()
        node_config = mapping.get_node_for_vote(vote.department_path)

        if node_config:
            return node_config.node_address
        else:
            return TVSClientConfig().base_url
    except Exception as e:
        logger.error(f"Error getting node URL for vote {vote.id}: {e}")
        return TVSClientConfig().base_url
