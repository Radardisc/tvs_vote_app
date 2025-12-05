import React, { useState } from 'react';
import { Plus, X, Calendar, Globe } from 'lucide-react';
import { useConfig } from '../config/ConfigContext';

const CreateVote = ({ voteAdapter }) => {
  const { availableGroups, regionName, subdomain } = useConfig();
  const [voteType, setVoteType] = useState('single_choice');
  const [title, setTitle] = useState('');
  const [group, setGroup] = useState(availableGroups[0]?.value || '');
  const [options, setOptions] = useState(['', '']);
  const [startDate, setStartDate] = useState('');
  const [startTime, setStartTime] = useState('12:00');
  const [endDate, setEndDate] = useState('');
  const [endTime, setEndTime] = useState('13:00');

  // Type-specific fields
  const [maxSelections, setMaxSelections] = useState(2);
  const [mustRankAll, setMustRankAll] = useState(false);
  const [totalPoints, setTotalPoints] = useState(100);
  const [maxPointsPerOption, setMaxPointsPerOption] = useState('');

  // Loading and error states
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(false);

  const voteTypes = [
    { value: 'single_choice', label: 'Single Choice' },
    { value: 'multiple_choice', label: 'Multiple Choice' },
    { value: 'ranked_order', label: 'Ranked Order' },
    { value: 'point_distribution', label: 'Point Distribution' }
  ];

  const handleAddOption = () => {
    setOptions([...options, '']);
  };

  const handleRemoveOption = (index) => {
    if (options.length > 2) {
      setOptions(options.filter((_, i) => i !== index));
    }
  };

  const handleOptionChange = (index, value) => {
    const newOptions = [...options];
    newOptions[index] = value;
    setOptions(newOptions);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setSuccess(false);

    try {
      // Build vote data object based on type
      const voteData = {
        title,
        type: voteType,
        group: group,
        start_time: `${startDate}T${startTime}:00Z`,
        end_time: `${endDate}T${endTime}:00Z`,
        options: {
          options: options.filter(opt => opt.trim() !== '')
        }
      };

      // Add type-specific fields
      if (voteType === 'multiple_choice') {
        voteData.options.maxSelections = maxSelections;
      } else if (voteType === 'ranked_order') {
        voteData.options.mustRankAll = mustRankAll;
      } else if (voteType === 'point_distribution') {
        voteData.options.totalPoints = totalPoints;
        if (maxPointsPerOption) {
          voteData.options.maxPointsPerOption = parseInt(maxPointsPerOption);
        }
      }

      await voteAdapter.createVote(voteData);
      setSuccess(true);

      // Reset form
      setTitle('');
      setGroup(availableGroups[0]?.value || '');
      setOptions(['', '']);
      setStartDate('');
      setEndDate('');
    } catch (err) {
      setError(err.message || 'Failed to create vote');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-4xl">
      <h1 className="text-2xl font-bold text-gray-800 mb-6">Create New Vote</h1>

      <form onSubmit={handleSubmit} className="space-y-8">
        {/* Vote Title */}
        <div className="bg-white rounded-lg shadow-md p-6">
          <h2 className="text-lg font-semibold text-gray-800 mb-4">Vote Title</h2>
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Enter vote title..."
            className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
            required
          />
        </div>

        {/* Group/Node Selection */}
        <div className="bg-white rounded-lg shadow-md p-6">
          <h2 className="text-lg font-semibold text-gray-800 mb-4 flex items-center space-x-2">
            <Globe className="w-5 h-5" />
            <span>Group & Node</span>
          </h2>

          <div className="mb-4">
            <div className="text-sm text-gray-600 mb-2">
              Region: <span className="font-semibold text-gray-800">{regionName}</span>
              <span className="ml-2 text-xs text-gray-500">({subdomain})</span>
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Select Voting Group
            </label>
            <select
              value={group}
              onChange={(e) => setGroup(e.target.value)}
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              required
            >
              {availableGroups.map((grp) => (
                <option key={grp.value} value={grp.value}>
                  {grp.label}
                </option>
              ))}
            </select>
            {availableGroups.find(g => g.value === group)?.description && (
              <p className="mt-2 text-sm text-gray-600">
                {availableGroups.find(g => g.value === group).description}
              </p>
            )}
            <p className="mt-2 text-xs text-gray-500 font-mono">
              {group}
            </p>
          </div>
        </div>

        {/* Vote Type & Options Section */}
        <div className="bg-white rounded-lg shadow-md p-6">
          <h2 className="text-lg font-semibold text-gray-800 mb-4">Vote Type & Options</h2>

          {/* Vote Type Dropdown */}
          <div className="mb-6">
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Vote Type
            </label>
            <select
              value={voteType}
              onChange={(e) => setVoteType(e.target.value)}
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
            >
              {voteTypes.map((type) => (
                <option key={type.value} value={type.value}>
                  {type.label}
                </option>
              ))}
            </select>
          </div>

          {/* Type-Specific Configuration */}
          {voteType === 'multiple_choice' && (
            <div className="mb-6">
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Maximum Selections
              </label>
              <input
                type="number"
                min="1"
                max={options.length}
                value={maxSelections}
                onChange={(e) => setMaxSelections(parseInt(e.target.value))}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              />
            </div>
          )}

          {voteType === 'ranked_order' && (
            <div className="mb-6">
              <label className="flex items-center space-x-2">
                <input
                  type="checkbox"
                  checked={mustRankAll}
                  onChange={(e) => setMustRankAll(e.target.checked)}
                  className="w-4 h-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500"
                />
                <span className="text-sm font-medium text-gray-700">
                  Voters must rank all options
                </span>
              </label>
            </div>
          )}

          {voteType === 'point_distribution' && (
            <div className="space-y-4 mb-6">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Total Points to Distribute
                </label>
                <input
                  type="number"
                  min="1"
                  value={totalPoints}
                  onChange={(e) => setTotalPoints(parseInt(e.target.value))}
                  className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Max Points Per Option (optional)
                </label>
                <input
                  type="number"
                  min="1"
                  value={maxPointsPerOption}
                  onChange={(e) => setMaxPointsPerOption(e.target.value)}
                  placeholder="Leave empty for no limit"
                  className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                />
              </div>
            </div>
          )}

          {/* Options Grid */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Options
            </label>
            <div className="space-y-2">
              {options.map((option, index) => (
                <div key={index} className="flex items-center space-x-2">
                  <input
                    type="text"
                    value={option}
                    onChange={(e) => handleOptionChange(index, e.target.value)}
                    placeholder={`Option ${index + 1}`}
                    className="flex-1 px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                    required
                  />
                  {options.length > 2 && (
                    <button
                      type="button"
                      onClick={() => handleRemoveOption(index)}
                      className="p-2 text-red-600 hover:bg-red-50 rounded-lg transition-colors"
                    >
                      <X className="w-5 h-5" />
                    </button>
                  )}
                </div>
              ))}
            </div>
            <button
              type="button"
              onClick={handleAddOption}
              className="mt-3 flex items-center space-x-2 px-4 py-2 text-blue-600 hover:bg-blue-50 rounded-lg transition-colors"
            >
              <Plus className="w-5 h-5" />
              <span>Add Option</span>
            </button>
          </div>
        </div>

        {/* Schedule Section */}
        <div className="bg-white rounded-lg shadow-md p-6">
          <h2 className="text-lg font-semibold text-gray-800 mb-4 flex items-center space-x-2">
            <Calendar className="w-5 h-5" />
            <span>Schedule</span>
          </h2>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* Start Date/Time */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Start Date
              </label>
              <input
                type="date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                required
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Start Time
              </label>
              <input
                type="time"
                value={startTime}
                onChange={(e) => setStartTime(e.target.value)}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                required
              />
            </div>

            {/* End Date/Time */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                End Date
              </label>
              <input
                type="date"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                required
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                End Time
              </label>
              <input
                type="time"
                value={endTime}
                onChange={(e) => setEndTime(e.target.value)}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                required
              />
            </div>
          </div>
        </div>

        {/* Success Message */}
        {success && (
          <div className="bg-green-50 border border-green-200 text-green-700 px-4 py-3 rounded-lg">
            Vote created successfully!
          </div>
        )}

        {/* Error Message */}
        {error && (
          <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-lg">
            Error: {error}
          </div>
        )}

        {/* Submit Button */}
        <div className="flex justify-end space-x-4">
          <button
            type="button"
            className="px-6 py-2 border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 transition-colors"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={loading}
            className={`px-6 py-2 rounded-lg transition-colors ${
              loading
                ? 'bg-blue-300 cursor-not-allowed text-white'
                : 'bg-blue-600 text-white hover:bg-blue-700'
            }`}
          >
            {loading ? 'Creating...' : 'Create Vote'}
          </button>
        </div>
      </form>
    </div>
  );
};

export default CreateVote;
