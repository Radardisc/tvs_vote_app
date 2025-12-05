import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { ArrowLeft, Circle, CheckSquare, ListOrdered, Coins } from 'lucide-react';

const CastVote = ({ voteAdapter }) => {
  const { voteUuid } = useParams();
  const navigate = useNavigate();

  const [vote, setVote] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  // Voting state
  const [selectedOption, setSelectedOption] = useState('');
  const [selectedOptions, setSelectedOptions] = useState([]);
  const [rankedOptions, setRankedOptions] = useState([]);
  const [pointAllocation, setPointAllocation] = useState({});

  useEffect(() => {
    const fetchVote = async () => {
      setLoading(true);
      setError(null);
      try {
        const voteData = await voteAdapter.getVoteByUuid(voteUuid);
        if (!voteData) {
          setError('Vote not found');
        } else {
          setVote(voteData);
          // Initialize voting state based on type
          if (voteData.type === 'point_distribution') {
            const initialPoints = {};
            voteData.options.options.forEach(opt => {
              initialPoints[opt] = 0;
            });
            setPointAllocation(initialPoints);
          }
        }
      } catch (err) {
        setError(err.message || 'Failed to load vote');
      } finally {
        setLoading(false);
      }
    };

    fetchVote();
  }, [voteUuid, voteAdapter]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);

    try {
      let submission;
      switch (vote.type) {
        case 'single_choice':
          submission = { selection: selectedOption };
          break;
        case 'multiple_choice':
          submission = { selections: selectedOptions };
          break;
        case 'ranked_order':
          submission = { rankings: rankedOptions };
          break;
        case 'point_distribution':
          submission = { points: pointAllocation };
          break;
        default:
          throw new Error('Unknown vote type');
      }

      await voteAdapter.submitVote(voteUuid, submission);
      alert('Vote submitted successfully!');
      navigate('/');
    } catch (err) {
      alert(`Failed to submit vote: ${err.message}`);
    } finally {
      setSubmitting(false);
    }
  };

  const toggleMultipleChoice = (option) => {
    if (selectedOptions.includes(option)) {
      setSelectedOptions(selectedOptions.filter(opt => opt !== option));
    } else {
      if (selectedOptions.length < vote.options.maxSelections) {
        setSelectedOptions([...selectedOptions, option]);
      }
    }
  };

  const handleRankDrag = (draggedOption, targetOption) => {
    const newRanked = [...rankedOptions];
    const draggedIndex = newRanked.indexOf(draggedOption);
    const targetIndex = newRanked.indexOf(targetOption);

    if (draggedIndex !== -1) {
      newRanked.splice(draggedIndex, 1);
      newRanked.splice(targetIndex, 0, draggedOption);
    } else {
      newRanked.splice(targetIndex, 0, draggedOption);
    }

    setRankedOptions(newRanked);
  };

  const addToRanking = (option) => {
    if (!rankedOptions.includes(option)) {
      setRankedOptions([...rankedOptions, option]);
    }
  };

  const removeFromRanking = (option) => {
    setRankedOptions(rankedOptions.filter(opt => opt !== option));
  };

  const updatePoints = (option, points) => {
    const newAllocation = { ...pointAllocation };
    const numPoints = parseInt(points) || 0;

    // Check max points per option
    if (vote.options.maxPointsPerOption && numPoints > vote.options.maxPointsPerOption) {
      return;
    }

    newAllocation[option] = numPoints;
    setPointAllocation(newAllocation);
  };

  const getTotalPoints = () => {
    return Object.values(pointAllocation).reduce((sum, points) => sum + points, 0);
  };

  const canSubmit = () => {
    if (submitting) return false;

    switch (vote?.type) {
      case 'single_choice':
        return selectedOption !== '';
      case 'multiple_choice':
        return selectedOptions.length > 0 && selectedOptions.length <= vote.options.maxSelections;
      case 'ranked_order':
        if (vote.options.mustRankAll) {
          return rankedOptions.length === vote.options.options.length;
        }
        return rankedOptions.length > 0;
      case 'point_distribution':
        return getTotalPoints() === vote.options.totalPoints;
      default:
        return false;
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="text-center text-gray-500">Loading vote...</div>
      </div>
    );
  }

  if (error || !vote) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="bg-white rounded-lg shadow-md p-8 max-w-md">
          <div className="text-center text-red-600 mb-4">
            Error: {error || 'Vote not found'}
          </div>
          <button
            onClick={() => navigate('/')}
            className="w-full px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
          >
            Go Back
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50 py-8">
      <div className="max-w-3xl mx-auto px-4">
        {/* Back Button */}
        <button
          onClick={() => navigate('/')}
          className="flex items-center space-x-2 text-gray-600 hover:text-gray-800 mb-6"
        >
          <ArrowLeft className="w-5 h-5" />
          <span>Back to Dashboard</span>
        </button>

        {/* Vote Info */}
        <div className="bg-white rounded-lg shadow-md p-6 mb-6">
          <h1 className="text-2xl font-bold text-gray-800 mb-2">{vote.title}</h1>
          <p className="text-sm text-gray-600">
            {vote.type === 'single_choice' && 'Select one option'}
            {vote.type === 'multiple_choice' && `Select up to ${vote.options.maxSelections} options`}
            {vote.type === 'ranked_order' && (vote.options.mustRankAll ? 'Rank all options' : 'Rank options')}
            {vote.type === 'point_distribution' && `Distribute ${vote.options.totalPoints} points`}
          </p>
        </div>

        {/* Voting Form */}
        <form onSubmit={handleSubmit} className="bg-white rounded-lg shadow-md p-6">
          {/* Single Choice */}
          {vote.type === 'single_choice' && (
            <div className="space-y-3">
              {vote.options.options.map((option, index) => (
                <label
                  key={index}
                  className="flex items-center space-x-3 p-4 border rounded-lg cursor-pointer hover:bg-gray-50 transition-colors"
                >
                  <input
                    type="radio"
                    name="vote"
                    value={option}
                    checked={selectedOption === option}
                    onChange={(e) => setSelectedOption(e.target.value)}
                    className="w-4 h-4 text-blue-600"
                  />
                  <Circle className="w-5 h-5 text-gray-400" />
                  <span className="text-gray-700">{option}</span>
                </label>
              ))}
            </div>
          )}

          {/* Multiple Choice */}
          {vote.type === 'multiple_choice' && (
            <div className="space-y-3">
              <p className="text-sm text-gray-600 mb-4">
                Selected: {selectedOptions.length} / {vote.options.maxSelections}
              </p>
              {vote.options.options.map((option, index) => (
                <label
                  key={index}
                  className="flex items-center space-x-3 p-4 border rounded-lg cursor-pointer hover:bg-gray-50 transition-colors"
                >
                  <input
                    type="checkbox"
                    checked={selectedOptions.includes(option)}
                    onChange={() => toggleMultipleChoice(option)}
                    disabled={!selectedOptions.includes(option) && selectedOptions.length >= vote.options.maxSelections}
                    className="w-4 h-4 text-blue-600"
                  />
                  <CheckSquare className="w-5 h-5 text-gray-400" />
                  <span className="text-gray-700">{option}</span>
                </label>
              ))}
            </div>
          )}

          {/* Ranked Order */}
          {vote.type === 'ranked_order' && (
            <div className="space-y-6">
              <div>
                <h3 className="font-semibold text-gray-800 mb-3">Your Ranking</h3>
                <div className="space-y-2">
                  {rankedOptions.length === 0 ? (
                    <p className="text-gray-500 italic p-4 border border-dashed rounded-lg text-center">
                      Click options below to rank them
                    </p>
                  ) : (
                    rankedOptions.map((option, index) => (
                      <div key={option} className="flex items-center space-x-3 p-3 bg-blue-50 border border-blue-200 rounded-lg">
                        <div className="flex items-center justify-center w-8 h-8 rounded-full bg-blue-600 text-white text-sm font-semibold">
                          {index + 1}
                        </div>
                        <span className="flex-1 text-gray-700">{option}</span>
                        <button
                          type="button"
                          onClick={() => removeFromRanking(option)}
                          className="text-red-600 hover:text-red-800 text-sm"
                        >
                          Remove
                        </button>
                      </div>
                    ))
                  )}
                </div>
              </div>

              <div>
                <h3 className="font-semibold text-gray-800 mb-3">Available Options</h3>
                <div className="space-y-2">
                  {vote.options.options
                    .filter(opt => !rankedOptions.includes(opt))
                    .map((option, index) => (
                      <button
                        key={option}
                        type="button"
                        onClick={() => addToRanking(option)}
                        className="w-full text-left p-3 border rounded-lg hover:bg-gray-50 transition-colors"
                      >
                        <ListOrdered className="w-5 h-5 inline mr-2 text-gray-400" />
                        <span className="text-gray-700">{option}</span>
                      </button>
                    ))}
                </div>
              </div>
            </div>
          )}

          {/* Point Distribution */}
          {vote.type === 'point_distribution' && (
            <div className="space-y-4">
              <div className="flex justify-between items-center p-4 bg-blue-50 border border-blue-200 rounded-lg">
                <span className="font-semibold text-gray-800">Total Points:</span>
                <span className={`font-bold ${getTotalPoints() === vote.options.totalPoints ? 'text-green-600' : 'text-red-600'}`}>
                  {getTotalPoints()} / {vote.options.totalPoints}
                </span>
              </div>

              {vote.options.options.map((option, index) => (
                <div key={index} className="flex items-center space-x-4 p-4 border rounded-lg">
                  <Coins className="w-5 h-5 text-gray-400" />
                  <span className="flex-1 text-gray-700">{option}</span>
                  <input
                    type="number"
                    min="0"
                    max={vote.options.maxPointsPerOption || vote.options.totalPoints}
                    value={pointAllocation[option] || 0}
                    onChange={(e) => updatePoints(option, e.target.value)}
                    className="w-24 px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                  />
                  <span className="text-gray-500 text-sm">pts</span>
                </div>
              ))}

              {vote.options.maxPointsPerOption && (
                <p className="text-sm text-gray-600">
                  Max {vote.options.maxPointsPerOption} points per option
                </p>
              )}
            </div>
          )}

          {/* Submit Button */}
          <div className="mt-6 flex justify-end space-x-4">
            <button
              type="button"
              onClick={() => navigate('/')}
              className="px-6 py-2 border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={!canSubmit()}
              className={`px-6 py-2 rounded-lg transition-colors ${
                canSubmit()
                  ? 'bg-blue-600 text-white hover:bg-blue-700'
                  : 'bg-gray-300 text-gray-500 cursor-not-allowed'
              }`}
            >
              {submitting ? 'Submitting...' : 'Submit Vote'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default CastVote;
