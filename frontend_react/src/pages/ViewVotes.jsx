import React, { useState, useEffect } from 'react';
import VoteGrid from '../components/VoteGrid';

const ViewVotes = ({ voteAdapter }) => {
  const [activeTab, setActiveTab] = useState('active');
  const [votes, setVotes] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const tabs = [
    { id: 'active', label: 'Active Votes' },
    { id: 'future', label: 'Future Votes' },
    { id: 'past', label: 'Past Votes' }
  ];

  // Fetch votes when tab changes
  useEffect(() => {
    const fetchVotes = async () => {
      setLoading(true);
      setError(null);
      try {
        const data = await voteAdapter.getVotesByStatus(activeTab);
        setVotes(data);
      } catch (err) {
        setError(err.message || 'Failed to load votes');
        setVotes([]);
      } finally {
        setLoading(false);
      }
    };

    fetchVotes();
  }, [activeTab, voteAdapter]);

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-gray-800">View Votes</h1>

      {/* Tab Navigation */}
      <div className="border-b border-gray-200">
        <nav className="flex space-x-8">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`py-4 px-1 border-b-2 font-medium text-sm transition-colors ${
                activeTab === tab.id
                  ? 'border-blue-500 text-blue-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </nav>
      </div>

      {/* Loading State */}
      {loading && (
        <div className="bg-white rounded-lg shadow p-8 text-center text-gray-500">
          Loading votes...
        </div>
      )}

      {/* Error State */}
      {error && (
        <div className="bg-white rounded-lg shadow p-8 text-center text-red-600">
          Error: {error}
        </div>
      )}

      {/* Vote Grid */}
      {!loading && !error && (
        <VoteGrid votes={votes} voteStatus={activeTab} voteAdapter={voteAdapter} />
      )}
    </div>
  );
};

export default ViewVotes;
