/**
 * API Vote Adapter
 * Makes real API calls to the backend server
 * Implements the same interface as MockVoteAdapter for easy swapping
 */

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8000';

class ApiVoteAdapter {
  constructor(getToken) {
    this.getToken = getToken;
  }

  /**
   * Get authorization headers with bearer token
   * @returns {Object} Headers object with Authorization
   */
  async getAuthHeaders() {
    const token = await this.getToken();
    return {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${token}`
    };
  }

  /**
   * Get votes by status
   * @param {string} status - 'active', 'future', or 'past'
   * @returns {Promise<Array>} Array of vote objects
   */
  async getVotesByStatus(status) {
    const headers = await this.getAuthHeaders();
    const response = await fetch(
      `${BACKEND_URL}/api/v1/votes?status=${status}`,
      {
        method: 'GET',
        headers
      }
    );

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || `Failed to fetch votes: ${response.status}`);
    }

    return await response.json();
  }

  /**
   * Get a single vote by UUID
   * @param {string} voteUuid - The vote UUID
   * @returns {Promise<Object|null>} Vote object or null if not found
   */
  async getVoteByUuid(voteUuid) {
    const headers = await this.getAuthHeaders();
    const response = await fetch(
      `${BACKEND_URL}/api/v1/votes/${voteUuid}`,
      {
        method: 'GET',
        headers
      }
    );

    if (response.status === 404) {
      return null;
    }

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || `Failed to fetch vote: ${response.status}`);
    }

    return await response.json();
  }

  /**
   * Create a new vote
   * @param {Object} voteData - The vote data to create
   * @returns {Promise<Object>} The created vote object
   */
  async createVote(voteData) {
    const headers = await this.getAuthHeaders();
    const response = await fetch(
      `${BACKEND_URL}/api/v1/votes`,
      {
        method: 'POST',
        headers,
        body: JSON.stringify(voteData)
      }
    );

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || `Failed to create vote: ${response.status}`);
    }

    return await response.json();
  }

  /**
   * Submit a vote
   * @param {string} voteUuid - The vote UUID
   * @param {Object} voteSubmission - The user's vote submission
   * @returns {Promise<Object>} Submission confirmation
   */
  async submitVote(voteUuid, voteSubmission) {
    const headers = await this.getAuthHeaders();
    const response = await fetch(
      `${BACKEND_URL}/api/v1/votes/${voteUuid}/submit`,
      {
        method: 'POST',
        headers,
        body: JSON.stringify({ submission_data: voteSubmission })
      }
    );

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || `Failed to submit vote: ${response.status}`);
    }

    return await response.json();
  }

  /**
   * Handle vote action (preempt, cancel, delete)
   * @param {string} voteUuid - The vote UUID
   * @param {string} action - The action to perform ('preempt', 'cancel', 'delete')
   * @returns {Promise<Object>} Action confirmation
   */
  async handleVoteAction(voteUuid, action) {
    const headers = await this.getAuthHeaders();
    const response = await fetch(
      `${BACKEND_URL}/api/v1/votes/${voteUuid}/action`,
      {
        method: 'POST',
        headers,
        body: JSON.stringify({ action })
      }
    );

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || `Failed to perform action: ${response.status}`);
    }

    return await response.json();
  }
}

export default ApiVoteAdapter;