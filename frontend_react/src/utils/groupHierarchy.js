/**
 * Utilities for working with hierarchical group paths
 *
 * Group format: /x/y/z hierarchical paths
 * Examples:
 * - /australia/victoria/ballarat/council/elections
 * - /sports/football/teams/ManUnited
 * - /dev/test/votes
 *
 * Note: Groups are mapped to nodes via backend config file.
 * The frontend treats groups as simple hierarchical paths.
 */

/**
 * Parse a group path into its components
 *
 * @param {string} groupPath - Full group path (e.g., "/australia/victoria/ballarat")
 * @returns {Object} { fullPath: string, segments: string[] }
 */
export const parseGroupPath = (groupPath) => {
  if (!groupPath || typeof groupPath !== 'string') {
    return { fullPath: '', segments: [] };
  }

  // Remove leading/trailing slashes and split into segments
  const cleanPath = groupPath.replace(/^\/+|\/+$/g, '');
  const segments = cleanPath ? cleanPath.split('/').filter(Boolean) : [];

  return {
    fullPath: groupPath,
    segments: segments,
  };
};

/**
 * Build a hierarchical tree structure from flat group list
 *
 * @param {Array<Object>} groups - Array of group objects with { value, label, description }
 * @returns {Object} Tree structure organized by hierarchy
 */
export const buildGroupTree = (groups) => {
  const tree = {};

  if (!Array.isArray(groups)) {
    return tree;
  }

  groups.forEach(group => {
    const { segments } = parseGroupPath(group.value);

    // Create a combined key for the top level (e.g., "australia", "sports")
    const topLevel = segments[0] || 'other';

    if (!tree[topLevel]) {
      tree[topLevel] = {
        name: topLevel,
        fullPath: '/' + topLevel,
        children: {},
        groups: [],
      };
    }

    // Navigate/create the hierarchy
    let current = tree[topLevel];
    let currentPath = '/' + topLevel;

    // Process remaining segments
    for (let i = 1; i < segments.length; i++) {
      const segment = segments[i];
      currentPath += '/' + segment;

      if (!current.children[segment]) {
        current.children[segment] = {
          name: segment,
          fullPath: currentPath,
          children: {},
          groups: [],
        };
      }
      current = current.children[segment];
    }

    // Add the group to this level
    current.groups.push({
      ...group,
      parsed: parseGroupPath(group.value),
    });
  });

  return tree;
};

/**
 * Flatten tree structure back to group list
 *
 * @param {Object} tree - Tree structure
 * @returns {Array<string>} Flat list of group paths
 */
export const flattenTree = (tree) => {
  const result = [];

  const traverse = (node) => {
    if (node.groups) {
      node.groups.forEach(g => result.push(g.value));
    }
    if (node.children) {
      Object.values(node.children).forEach(traverse);
    }
  };

  Object.values(tree).forEach(traverse);
  return result;
};

/**
 * Check if a group path matches a wildcard pattern
 *
 * Examples:
 * - matchesWildcard("/australia/victoria/ballarat/council/elections", "/australia/*") -> true
 * - matchesWildcard("/sports/football/teams/ManUnited", "/sports/football/*") -> true
 * - matchesWildcard("/dev/test/votes", "/dev/*") -> true
 *
 * @param {string} groupPath - Group path to test
 * @param {string} pattern - Wildcard pattern (* matches any segment or remaining path)
 * @returns {boolean} True if path matches pattern
 */
export const matchesWildcard = (groupPath, pattern) => {
  // Split pattern and path into segments
  const patternParts = pattern.split('/').filter(Boolean);
  const { segments: pathParts } = parseGroupPath(groupPath);

  // Pattern must not be longer than path (unless ending with *)
  if (patternParts.length > pathParts.length && patternParts[patternParts.length - 1] !== '*') {
    return false;
  }

  // Match each segment
  for (let i = 0; i < patternParts.length; i++) {
    const patternPart = patternParts[i];
    const pathPart = pathParts[i];

    if (patternPart === '*') {
      // Wildcard matches anything
      return true;
    }

    if (patternPart !== pathPart) {
      return false;
    }
  }

  return true;
};

/**
 * Get all groups that match a wildcard pattern
 *
 * @param {Array<Object>} groups - Available groups
 * @param {string} pattern - Wildcard pattern
 * @returns {Array<Object>} Matching groups
 */
export const getMatchingGroups = (groups, pattern) => {
  return groups.filter(g => matchesWildcard(g.value, pattern));
};

/**
 * Group items by their top-level category
 *
 * @param {Array<Object>} groups - Array of group objects
 * @returns {Object} Groups organized by top-level category
 */
export const groupByCategory = (groups) => {
  const categories = {};

  if (!Array.isArray(groups)) {
    return categories;
  }

  groups.forEach(group => {
    const { segments } = parseGroupPath(group.value);
    const topLevel = segments[0] || 'other';

    if (!categories[topLevel]) {
      categories[topLevel] = [];
    }

    categories[topLevel].push(group);
  });

  return categories;
};

/**
 * Format a group path for display (make it human-readable)
 *
 * @param {string} groupPath - Group path (e.g., "/australia/victoria/ballarat")
 * @returns {string} Formatted display string (e.g., "Australia › Victoria › Ballarat")
 */
export const formatGroupPath = (groupPath) => {
  const { segments } = parseGroupPath(groupPath);

  // Capitalize and format segments
  const formatSegment = (seg) => {
    return seg
      .split(/[-_]/)
      .map(word => word.charAt(0).toUpperCase() + word.slice(1))
      .join(' ');
  };

  return segments.map(formatSegment).join(' › ');
};

/**
 * Get breadcrumb trail for a group path
 *
 * @param {string} groupPath - Group path (e.g., "/australia/victoria/ballarat")
 * @returns {Array<Object>} Array of breadcrumb items { label, path, isLast }
 */
export const getGroupBreadcrumbs = (groupPath) => {
  const { segments } = parseGroupPath(groupPath);

  const breadcrumbs = [];
  let currentPath = '';

  segments.forEach((segment, index) => {
    currentPath += '/' + segment;
    breadcrumbs.push({
      label: segment,
      path: currentPath,
      isLast: index === segments.length - 1,
    });
  });

  return breadcrumbs;
};
