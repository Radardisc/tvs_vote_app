/**
 * Extracts the subdomain from the current window location
 *
 * Examples:
 * - utah.example.com -> "utah"
 * - brazil.voting.com -> "brazil"
 * - localhost:3000 -> "localhost" (for development)
 * - example.com -> "default"
 *
 * @returns {string} The extracted subdomain or "default"
 */
export const getSubdomain = () => {
  const hostname = window.location.hostname;

  // For localhost or IP addresses, return "localhost" for development
  if (hostname === 'localhost' || hostname.match(/^\d+\.\d+\.\d+\.\d+$/)) {
    return 'localhost';
  }

  // Split by dots and get first part
  const parts = hostname.split('.');

  // If only one part (like "localhost") or two parts (like "example.com"), return default
  if (parts.length <= 2) {
    return 'default';
  }

  // Return the first part as subdomain
  return parts[0];
};

/**
 * Gets the full hostname for display purposes
 *
 * @returns {string} The full hostname
 */
export const getHostname = () => {
  return window.location.hostname;
};
