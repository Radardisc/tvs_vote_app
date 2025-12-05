import React, { useState, useEffect } from 'react';
import { ChevronRight, ChevronDown, Users, CheckCircle, XCircle, Loader, Search } from 'lucide-react';
import { useAuth } from '../auth';
import { useConfig } from '../config/ConfigContext';
import { getUserGroups, updateUserGroups } from '../services/groupService';
import { groupByCategory, formatGroupPath, matchesWildcard } from '../utils/groupHierarchy';

/**
 * GroupSelector Component
 *
 * Displays available groups in a hierarchical tree structure
 * Allows users to select/deselect groups they want to be members of
 * Supports wildcard patterns for batch selection (e.g., sports/football/*)
 */
const GroupSelector = () => {
  const { getToken } = useAuth();
  const { availableGroups } = useConfig();

  const [userGroups, setUserGroups] = useState([]);
  const [selectedGroups, setSelectedGroups] = useState(new Set());
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [successMessage, setSuccessMessage] = useState(null);
  const [searchTerm, setSearchTerm] = useState('');
  const [expandedCategories, setExpandedCategories] = useState(new Set());

  /**
   * Normalize group path by removing leading slash
   * Server returns groups with leading /, but config groups don't have it
   */
  const normalizeGroupPath = (groupPath) => {
    return groupPath.startsWith('/') ? groupPath.substring(1) : groupPath;
  };

  // Load user's current groups on mount
  useEffect(() => {
    loadUserGroups();
  }, []);

  const loadUserGroups = async () => {
    try {
      setLoading(true);
      setError(null);
      const groups = await getUserGroups(getToken);
      // Normalize groups by removing leading slashes
      const normalizedGroups = groups.map(normalizeGroupPath);
      setUserGroups(normalizedGroups);
      setSelectedGroups(new Set(normalizedGroups));
    } catch (err) {
      console.error('Failed to load user groups:', err);
      setError('Failed to load your current groups. ' + err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleSave = async () => {
    try {
      setSaving(true);
      setError(null);
      setSuccessMessage(null);

      const groupsArray = Array.from(selectedGroups);
      const result = await updateUserGroups(getToken, groupsArray);

      setUserGroups(groupsArray);
      setSuccessMessage(result.message || 'Groups updated successfully!');

      // Clear success message after 3 seconds
      setTimeout(() => setSuccessMessage(null), 3000);
    } catch (err) {
      console.error('Failed to update groups:', err);
      setError('Failed to update groups. ' + err.message);
    } finally {
      setSaving(false);
    }
  };

  const handleCancel = () => {
    // Reset to original user groups
    setSelectedGroups(new Set(userGroups));
    setError(null);
    setSuccessMessage(null);
  };

  const toggleGroup = (groupValue) => {
    const newSelected = new Set(selectedGroups);
    if (newSelected.has(groupValue)) {
      newSelected.delete(groupValue);
    } else {
      newSelected.add(groupValue);
    }
    setSelectedGroups(newSelected);
  };

  const toggleCategory = (category) => {
    const newExpanded = new Set(expandedCategories);
    if (newExpanded.has(category)) {
      newExpanded.delete(category);
    } else {
      newExpanded.add(category);
    }
    setExpandedCategories(newExpanded);
  };

  const selectAllInCategory = (category, groups) => {
    const newSelected = new Set(selectedGroups);
    groups.forEach(g => newSelected.add(normalizeGroupPath(g.value)));
    setSelectedGroups(newSelected);
  };

  const deselectAllInCategory = (category, groups) => {
    const newSelected = new Set(selectedGroups);
    groups.forEach(g => newSelected.delete(normalizeGroupPath(g.value)));
    setSelectedGroups(newSelected);
  };

  const handleWildcardSelect = (pattern) => {
    const newSelected = new Set(selectedGroups);
    availableGroups
      .filter(g => matchesWildcard(g.value, pattern))
      .forEach(g => newSelected.add(normalizeGroupPath(g.value)));
    setSelectedGroups(newSelected);
  };

  // Only show groups from config (availableGroups)
  // User groups not in config are ignored
  // Group available groups by category
  const categorizedGroups = groupByCategory(availableGroups);

  // Filter groups by search term
  const filteredCategories = Object.entries(categorizedGroups).reduce((acc, [category, groups]) => {
    if (!searchTerm) {
      acc[category] = groups;
      return acc;
    }

    const filteredGroups = groups.filter(g => {
      const searchLower = searchTerm.toLowerCase();
      return (
        g.value.toLowerCase().includes(searchLower) ||
        g.label.toLowerCase().includes(searchLower) ||
        g.description?.toLowerCase().includes(searchLower)
      );
    });

    if (filteredGroups.length > 0) {
      acc[category] = filteredGroups;
    }

    return acc;
  }, {});

  // Auto-expand categories when searching
  useEffect(() => {
    if (searchTerm) {
      setExpandedCategories(new Set(Object.keys(filteredCategories)));
    }
  }, [searchTerm]);

  const hasChanges = JSON.stringify(Array.from(selectedGroups).sort()) !== JSON.stringify(userGroups.sort());

  if (loading) {
    return (
      <div className="flex items-center justify-center p-8">
        <Loader className="w-8 h-8 animate-spin text-blue-500" />
        <span className="ml-3 text-gray-600">Loading groups...</span>
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto">
      <div className="bg-white rounded-lg shadow-md">
        {/* Header */}
        <div className="border-b border-gray-200 p-6">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center">
              <Users className="w-6 h-6 text-blue-500 mr-3" />
              <h2 className="text-2xl font-bold text-gray-800">My Groups</h2>
            </div>
            <div className="text-sm text-gray-600">
              {selectedGroups.size} of {availableGroups.length} selected
            </div>
          </div>

          {/* Search */}
          <div className="relative">
            <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-5 h-5 text-gray-400" />
            <input
              type="text"
              placeholder="Search groups..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
        </div>

        {/* Messages */}
        {error && (
          <div className="m-4 p-4 bg-red-50 border border-red-200 rounded-md flex items-start">
            <XCircle className="w-5 h-5 text-red-500 mr-3 mt-0.5" />
            <div className="text-red-700 text-sm">{error}</div>
          </div>
        )}

        {successMessage && (
          <div className="m-4 p-4 bg-green-50 border border-green-200 rounded-md flex items-start">
            <CheckCircle className="w-5 h-5 text-green-500 mr-3 mt-0.5" />
            <div className="text-green-700 text-sm">{successMessage}</div>
          </div>
        )}

        {/* Groups List */}
        <div className="p-6">
          {Object.keys(filteredCategories).length === 0 ? (
            <div className="text-center py-8 text-gray-500">
              {searchTerm ? 'No groups match your search.' : 'No groups available.'}
            </div>
          ) : (
            <div className="space-y-4">
              {Object.entries(filteredCategories).map(([category, groups]) => {
                const isExpanded = expandedCategories.has(category);
                const allSelected = groups.every(g => selectedGroups.has(normalizeGroupPath(g.value)));
                const someSelected = groups.some(g => selectedGroups.has(normalizeGroupPath(g.value))) && !allSelected;

                return (
                  <div key={category} className="border border-gray-200 rounded-md">
                    {/* Category Header */}
                    <div className="bg-gray-50 p-4 flex items-center justify-between">
                      <button
                        onClick={() => toggleCategory(category)}
                        className="flex items-center flex-1 text-left hover:text-blue-600 transition-colors"
                      >
                        {isExpanded ? (
                          <ChevronDown className="w-5 h-5 mr-2" />
                        ) : (
                          <ChevronRight className="w-5 h-5 mr-2" />
                        )}
                        <span className="font-semibold text-lg capitalize">{category}</span>
                        <span className="ml-2 text-sm text-gray-500">({groups.length})</span>
                      </button>

                      <div className="flex gap-2">
                        <button
                          onClick={() => selectAllInCategory(category, groups)}
                          className="px-3 py-1 text-xs bg-blue-500 text-white rounded hover:bg-blue-600 transition-colors"
                          disabled={allSelected}
                        >
                          Select All
                        </button>
                        <button
                          onClick={() => deselectAllInCategory(category, groups)}
                          className="px-3 py-1 text-xs bg-gray-500 text-white rounded hover:bg-gray-600 transition-colors"
                          disabled={!someSelected && !allSelected}
                        >
                          Deselect All
                        </button>
                      </div>
                    </div>

                    {/* Groups in Category */}
                    {isExpanded && (
                      <div className="p-2">
                        {groups.map(group => {
                          const normalizedValue = normalizeGroupPath(group.value);
                          const isSelected = selectedGroups.has(normalizedValue);

                          return (
                            <label
                              key={group.value}
                              className="flex items-start p-3 hover:bg-gray-50 rounded cursor-pointer transition-colors"
                            >
                              <input
                                type="checkbox"
                                checked={isSelected}
                                onChange={() => toggleGroup(normalizedValue)}
                                className="mt-1 mr-3 w-4 h-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500"
                              />
                              <div className="flex-1">
                                <div className="font-medium text-gray-900">{group.label}</div>
                                {group.description && (
                                  <div className="text-sm text-gray-600 mt-1">{group.description}</div>
                                )}
                                <div className="text-xs text-gray-400 mt-1 font-mono">{group.value}</div>
                              </div>
                            </label>
                          );
                        })}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Action Buttons */}
        <div className="border-t border-gray-200 p-6 bg-gray-50">
          <div className="flex items-center justify-between">
            <div className="text-sm text-gray-600">
              {hasChanges ? (
                <span className="text-orange-600 font-medium">You have unsaved changes</span>
              ) : (
                <span>No changes</span>
              )}
            </div>

            <div className="flex gap-3">
              <button
                onClick={handleCancel}
                disabled={!hasChanges || saving}
                className="px-4 py-2 text-gray-700 bg-white border border-gray-300 rounded-md hover:bg-gray-50 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={handleSave}
                disabled={!hasChanges || saving}
                className="px-6 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors flex items-center"
              >
                {saving ? (
                  <>
                    <Loader className="w-4 h-4 mr-2 animate-spin" />
                    Saving...
                  </>
                ) : (
                  'Save Changes'
                )}
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Help Text */}
      <div className="mt-4 p-4 bg-blue-50 border border-blue-200 rounded-md">
        <h3 className="font-semibold text-blue-900 mb-2">About Groups</h3>
        <p className="text-sm text-blue-800">
          Select the groups you want to be a member of. Groups determine which voting sessions you can participate in.
          Changes are saved to your account and will take effect immediately.
        </p>
      </div>
    </div>
  );
};

export default GroupSelector;
