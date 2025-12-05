import React, { useState } from 'react';
import { ChevronDown, ChevronRight, AlertCircle, Clock } from 'lucide-react';
import {
  SingleChoiceView,
  MultipleChoiceView,
  RankedOrderView,
  PointDistributionView
} from './VoteTypeViews';

const VoteGrid = ({ votes, voteStatus, voteAdapter }) => {
  const [expandedRow, setExpandedRow] = useState(null);
  const [actionLoading, setActionLoading] = useState(null);

  const formatDateTime = (dateString) => {
    if (!dateString) return 'N/A';
    const date = new Date(dateString);
    return date.toLocaleString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  const formatType = (type) => {
    const typeMap = {
      'single_choice': 'Single Choice',
      'multiple_choice': 'Multiple Choice',
      'ranked_order': 'Ranked Order',
      'point_distribution': 'Point Distribution'
    };
    return typeMap[type] || type;
  };

  const getEndTimeStyle = () => {
    if (voteStatus === 'active') {
      return {
        containerClass: 'flex items-center space-x-2 text-orange-500',
        icon: <AlertCircle className="w-4 h-4" />,
        textClass: 'font-medium'
      };
    } else if (voteStatus === 'future') {
      return {
        containerClass: 'flex items-center space-x-2 text-blue-600',
        icon: <Clock className="w-4 h-4" />,
        textClass: 'font-normal'
      };
    } else {
      return {
        containerClass: 'text-gray-900',
        icon: null,
        textClass: 'font-normal'
      };
    }
  };

  const renderVoteTypeView = (vote) => {
    switch (vote.type) {
      case 'single_choice':
        return <SingleChoiceView options={vote.options} results={vote.results} />;
      case 'multiple_choice':
        return <MultipleChoiceView options={vote.options} results={vote.results} />;
      case 'ranked_order':
        return <RankedOrderView options={vote.options} results={vote.results} />;
      case 'point_distribution':
        return <PointDistributionView options={vote.options} results={vote.results} />;
      default:
        return <p className="text-gray-500 italic">Unknown vote type</p>;
    }
  };

  const handleRowClick = (vote_uuid) => {
    setExpandedRow(expandedRow === vote_uuid ? null : vote_uuid);
  };

  const handleAction = async (voteUuid, action, event) => {
    event.stopPropagation(); // Prevent row expansion
    setActionLoading(voteUuid);
    try {
      await voteAdapter.handleVoteAction(voteUuid, action);
      // TODO: Refresh the votes list after action
      alert(`Vote ${action}ed successfully`);
    } catch (error) {
      alert(`Failed to ${action} vote: ${error.message}`);
    } finally {
      setActionLoading(null);
    }
  };

  if (votes.length === 0) {
    return (
      <div className="bg-white rounded-lg shadow p-8 text-center text-gray-500">
        No votes to display
      </div>
    );
  }

  return (
    <div className="bg-white rounded-lg shadow overflow-hidden">
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-gray-200">
          <thead className="bg-gray-50">
            <tr>
              <th className="w-10 px-3 py-3"></th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                Start Time
              </th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                End Time
              </th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                Title
              </th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                Type
              </th>
              {voteStatus !== 'past' && (
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Actions
                </th>
              )}
            </tr>
          </thead>
          <tbody className="bg-white divide-y divide-gray-200">
            {votes.map((vote) => (
              <React.Fragment key={vote.vote_uuid}>
                <tr
                  onClick={() => handleRowClick(vote.vote_uuid)}
                  className="hover:bg-gray-50 cursor-pointer transition-colors"
                >
                  <td className="px-3 py-4 whitespace-nowrap text-gray-500">
                    {expandedRow === vote.vote_uuid ? (
                      <ChevronDown className="w-5 h-5" />
                    ) : (
                      <ChevronRight className="w-5 h-5" />
                    )}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                    {formatDateTime(vote.start_time)}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm">
                    <div className={getEndTimeStyle().containerClass}>
                      {getEndTimeStyle().icon}
                      <span className={getEndTimeStyle().textClass}>
                        {formatDateTime(vote.end_time)}
                      </span>
                    </div>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900">
                    {vote.title}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-600">
                    <span className="px-2 inline-flex text-xs leading-5 font-semibold rounded-full bg-blue-100 text-blue-800">
                      {formatType(vote.type)}
                    </span>
                  </td>
                  {voteStatus !== 'past' && (
                    <td className="px-6 py-4 whitespace-nowrap text-sm">
                      <div className="flex space-x-2">
                        {voteStatus === 'active' && (
                          <>
                            <button
                              onClick={(e) => {
                                e.stopPropagation();
                                window.location.href = `/cast_vote/${vote.vote_uuid}`;
                              }}
                              className="px-3 py-1 text-xs bg-blue-100 text-blue-700 rounded hover:bg-blue-200 transition-colors"
                            >
                              Cast Vote
                            </button>
                            <button
                              onClick={(e) => handleAction(vote.vote_uuid, 'preempt', e)}
                              disabled={actionLoading === vote.vote_uuid}
                              className="px-3 py-1 text-xs bg-orange-100 text-orange-700 rounded hover:bg-orange-200 disabled:opacity-50 transition-colors"
                            >
                              {actionLoading === vote.vote_uuid ? 'Loading...' : 'Preempt'}
                            </button>
                            <button
                              onClick={(e) => handleAction(vote.vote_uuid, 'cancel', e)}
                              disabled={actionLoading === vote.vote_uuid}
                              className="px-3 py-1 text-xs bg-red-100 text-red-700 rounded hover:bg-red-200 disabled:opacity-50 transition-colors"
                            >
                              {actionLoading === vote.vote_uuid ? 'Loading...' : 'Cancel'}
                            </button>
                          </>
                        )}
                        {voteStatus === 'future' && (
                          <button
                            onClick={(e) => handleAction(vote.vote_uuid, 'delete', e)}
                            disabled={actionLoading === vote.vote_uuid}
                            className="px-3 py-1 text-xs bg-red-100 text-red-700 rounded hover:bg-red-200 disabled:opacity-50 transition-colors"
                          >
                            {actionLoading === vote.vote_uuid ? 'Loading...' : 'Delete'}
                          </button>
                        )}
                      </div>
                    </td>
                  )}
                </tr>
                {expandedRow === vote.vote_uuid && (
                  <tr>
                    <td colSpan={voteStatus !== 'past' ? 6 : 5} className="px-6 py-4 bg-gray-50">
                      <div className="pl-8">
                        {renderVoteTypeView(vote)}
                      </div>
                    </td>
                  </tr>
                )}
              </React.Fragment>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};

export default VoteGrid;
