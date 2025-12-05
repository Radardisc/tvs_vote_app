/**
 * Vote Adapter Factory
 *
 * Returns the appropriate vote adapter based on Vite build mode:
 * - Development mode (npm run dev): MockVoteAdapter with test data
 * - Production mode (npm run build): ApiVoteAdapter with real API calls
 *
 * This ensures MockVoteAdapter is tree-shaken out of production builds.
 */

// Conditional imports based on Vite mode
// In production builds, the mock adapter won't be included
const isDevelopment = import.meta.env.MODE === 'development';

/**
 * Create the appropriate vote adapter based on build mode
 * @param {Function} getToken - Function to get authentication token (only needed for ApiVoteAdapter)
 * @returns {Object} Vote adapter instance
 */
export const createVoteAdapter = async (getToken) => {
  if (isDevelopment) {
    // Development: use mock data
    const { default: MockVoteAdapter } = await import('./mockVoteAdapter.js');
    console.log('[VoteAdapter] Using MockVoteAdapter (development mode)');
    return new MockVoteAdapter();
  } else {
    // Production: use real API
    const { default: ApiVoteAdapter } = await import('./apiVoteAdapter.js');
    console.log('[VoteAdapter] Using ApiVoteAdapter (production mode)');
    return new ApiVoteAdapter(getToken);
  }
};
