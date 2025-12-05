// Mock data for active votes
const activeVotesData = [
  {
    vote_uuid: 'active-1',
    title: 'Choose Next Sprint Feature',
    type: 'single_choice',
    start_time: '2025-11-01T09:00:00Z',
    end_time: '2025-11-05T17:00:00Z',
    options: {
      options: ['Feature A', 'Feature B', 'Feature C']
    },
    results: null
  },
  {
    vote_uuid: 'active-2',
    title: 'Team Building Activities',
    type: 'multiple_choice',
    start_time: '2025-11-02T10:00:00Z',
    end_time: '2025-11-06T18:00:00Z',
    options: {
      options: ['Bowling', 'Escape Room', 'Cooking Class', 'Hiking'],
      maxSelections: 2
    },
    results: null
  },
  {
    vote_uuid: 'active-3',
    title: 'Technology Stack Ranking',
    type: 'ranked_order',
    start_time: '2025-11-01T14:00:00Z',
    end_time: '2025-11-04T17:00:00Z',
    options: {
      options: ['React', 'Vue', 'Angular', 'Svelte'],
      mustRankAll: true
    },
    results: null
  },
  {
    vote_uuid: 'active-4',
    title: 'Budget Allocation for Q4',
    type: 'point_distribution',
    start_time: '2025-11-02T08:00:00Z',
    end_time: '2025-11-05T17:00:00Z',
    options: {
      options: ['Marketing', 'Engineering', 'Sales', 'Operations'],
      totalPoints: 100,
      maxPointsPerOption: 60
    },
    results: null
  }
];

// Mock data for future votes
const futureVotesData = [
  {
    vote_uuid: 'future-1',
    title: 'Office Lunch Menu',
    type: 'point_distribution',
    start_time: '2025-11-10T12:00:00Z',
    end_time: '2025-11-17T17:00:00Z',
    options: {
      options: ['Pizza', 'Sushi', 'Burgers', 'Salads'],
      totalPoints: 100,
      maxPointsPerOption: 50
    },
    results: null
  },
  {
    vote_uuid: 'future-2',
    title: 'Conference to Attend',
    type: 'single_choice',
    start_time: '2025-11-15T09:00:00Z',
    end_time: '2025-11-22T17:00:00Z',
    options: {
      options: ['React Summit', 'JSConf', 'NodeConf', 'ViteConf']
    },
    results: null
  }
];

// Mock data for past votes
const pastVotesData = [
  {
    vote_uuid: 'past-1',
    title: 'Q4 Company Goals',
    type: 'ranked_order',
    start_time: '2025-10-15T09:00:00Z',
    end_time: '2025-10-25T17:00:00Z',
    options: {
      options: ['Revenue Growth', 'Customer Satisfaction', 'Product Innovation', 'Team Development'],
      mustRankAll: false
    },
    results: {
      total_voters: 45,
      options: {
        'Revenue Growth': {
          rank_distribution: {
            '1': 15,
            '2': 12,
            '3': 10,
            '4': 8
          }
        },
        'Customer Satisfaction': {
          rank_distribution: {
            '1': 18,
            '2': 14,
            '3': 8,
            '4': 5
          }
        },
        'Product Innovation': {
          rank_distribution: {
            '1': 8,
            '2': 11,
            '3': 15,
            '4': 11
          }
        },
        'Team Development': {
          rank_distribution: {
            '1': 4,
            '2': 8,
            '3': 12,
            '4': 21
          }
        }
      }
    }
  },
  {
    vote_uuid: 'past-2',
    title: 'Office Color Scheme',
    type: 'single_choice',
    start_time: '2025-10-20T10:00:00Z',
    end_time: '2025-10-27T17:00:00Z',
    options: {
      options: ['Blue & White', 'Green & Gray', 'Orange & Black']
    },
    results: {
      total_voters: 38,
      options: {
        'Blue & White': { votes: 22 },
        'Green & Gray': { votes: 11 },
        'Orange & Black': { votes: 5 }
      }
    }
  },
  {
    vote_uuid: 'past-3',
    title: 'Project Priorities',
    type: 'point_distribution',
    start_time: '2025-10-10T09:00:00Z',
    end_time: '2025-10-20T17:00:00Z',
    options: {
      options: ['Security Updates', 'Performance Optimization', 'New Features', 'Bug Fixes'],
      totalPoints: 100
    },
    results: {
      total_voters: 32,
      options: {
        'Security Updates': { points: 980 },
        'Performance Optimization': { points: 720 },
        'New Features': { points: 850 },
        'Bug Fixes': { points: 650 }
      }
    }
  }
];

/**
 * Mock Vote Adapter
 * Provides vote data through a consistent interface
 * Can be replaced with an API adapter later
 */
class MockVoteAdapter {
  /**
   * Get votes by status
   * @param {string} status - 'active', 'future', or 'past'
   * @returns {Promise<Array>} Array of vote objects
   */
  async getVotesByStatus(status) {
    // Simulate network delay
    await new Promise(resolve => setTimeout(resolve, 100));

    switch (status) {
      case 'active':
        return activeVotesData;
      case 'future':
        return futureVotesData;
      case 'past':
        return pastVotesData;
      default:
        throw new Error(`Invalid status: ${status}`);
    }
  }

  /**
   * Get a single vote by UUID
   * @param {string} voteUuid - The vote UUID
   * @returns {Promise<Object|null>} Vote object or null if not found
   */
  async getVoteByUuid(voteUuid) {
    await new Promise(resolve => setTimeout(resolve, 100));

    const allVotes = [...activeVotesData, ...futureVotesData, ...pastVotesData];
    return allVotes.find(vote => vote.vote_uuid === voteUuid) || null;
  }

  /**
   * Create a new vote
   * @param {Object} voteData - The vote data to create
   * @returns {Promise<Object>} The created vote object
   */
  async createVote(voteData) {
    await new Promise(resolve => setTimeout(resolve, 200));

    // In a real implementation, this would make an API call
    const newVote = {
      vote_uuid: `vote-${Date.now()}`,
      ...voteData,
      results: null
    };

    console.log('Mock: Created vote', newVote);
    return newVote;
  }

  /**
   * Submit a vote
   * @param {string} voteUuid - The vote UUID
   * @param {Object} voteSubmission - The user's vote submission
   * @returns {Promise<Object>} Submission confirmation
   */
  async submitVote(voteUuid, voteSubmission) {
    await new Promise(resolve => setTimeout(resolve, 200));

    console.log('Mock: Submitted vote', { voteUuid, voteSubmission });
    return {
      success: true,
      message: 'Vote submitted successfully'
    };
  }

  /**
   * Handle vote action (preempt, cancel, delete)
   * @param {string} voteUuid - The vote UUID
   * @param {string} action - The action to perform ('preempt', 'cancel', 'delete')
   * @returns {Promise<Object>} Action confirmation
   */
  async handleVoteAction(voteUuid, action) {
    await new Promise(resolve => setTimeout(resolve, 200));

    console.log('Mock: Vote action', { voteUuid, action });

    // In a real implementation, this would make an API call
    return {
      success: true,
      message: `Vote ${action}ed successfully`,
      action,
      voteUuid
    };
  }
}

export default MockVoteAdapter;
