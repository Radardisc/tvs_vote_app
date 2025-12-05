import React, { useState } from 'react';
import { Circle, CheckSquare, ListOrdered, Coins, BarChart3 } from 'lucide-react';

// Single Choice View
export const SingleChoiceView = ({ options, results }) => {
  const [activeTab, setActiveTab] = useState('results');

  const renderResults = () => {
    const total = results.total_voters;
    return (
      <div className="space-y-3">
        <div className="flex items-center justify-between text-gray-700 mb-3">
          <div className="flex items-center space-x-2">
            <BarChart3 className="w-5 h-5" />
            <span className="font-semibold">Single Choice Results</span>
          </div>
          <span className="text-sm text-gray-500">{total} voter{total !== 1 ? 's' : ''}</span>
        </div>
        <div className="space-y-2">
          {options.options.map((option, index) => {
            const votes = results.options[option]?.votes || 0;
            const percentage = total > 0 ? ((votes / total) * 100).toFixed(1) : 0;
            return (
              <div key={index} className="p-3 bg-white rounded border border-gray-200">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-gray-700 font-medium">{option}</span>
                  <span className="text-sm text-gray-600">{votes} vote{votes !== 1 ? 's' : ''} ({percentage}%)</span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-2">
                  <div
                    className="bg-blue-600 h-2 rounded-full transition-all"
                    style={{ width: `${percentage}%` }}
                  ></div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    );
  };

  const renderOptions = () => {
    return (
      <div className="space-y-3">
        <div className="flex items-center space-x-2 text-gray-700 mb-3">
          <Circle className="w-5 h-5" />
          <span className="font-semibold">Single Choice</span>
          <span className="text-sm text-gray-500">- Select one option</span>
        </div>
        <div className="space-y-2">
          {options.options.map((option, index) => (
            <div key={index} className="flex items-center space-x-3 p-2 bg-white rounded border border-gray-200">
              <Circle className="w-4 h-4 text-gray-400" />
              <span className="text-gray-700">{option}</span>
            </div>
          ))}
        </div>
      </div>
    );
  };

  if (results) {
    return (
      <div className="space-y-4">
        {/* Tab Navigation */}
        <div className="border-b border-gray-200">
          <nav className="flex space-x-4">
            <button
              onClick={() => setActiveTab('results')}
              className={`py-2 px-1 border-b-2 font-medium text-sm transition-colors ${
                activeTab === 'results'
                  ? 'border-blue-500 text-blue-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700'
              }`}
            >
              Results
            </button>
            <button
              onClick={() => setActiveTab('options')}
              className={`py-2 px-1 border-b-2 font-medium text-sm transition-colors ${
                activeTab === 'options'
                  ? 'border-blue-500 text-blue-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700'
              }`}
            >
              Options
            </button>
          </nav>
        </div>

        {/* Tab Content */}
        <div>
          {activeTab === 'results' ? renderResults() : renderOptions()}
        </div>
      </div>
    );
  }

  return renderOptions();
};

// Multiple Choice View
export const MultipleChoiceView = ({ options, results }) => {
  const [activeTab, setActiveTab] = useState('results');

  const renderResults = () => {
    const total = results.total_voters;
    return (
      <div className="space-y-3">
        <div className="flex items-center justify-between text-gray-700 mb-3">
          <div className="flex items-center space-x-2">
            <BarChart3 className="w-5 h-5" />
            <span className="font-semibold">Multiple Choice Results</span>
          </div>
          <span className="text-sm text-gray-500">{total} voter{total !== 1 ? 's' : ''}</span>
        </div>
        <div className="space-y-2">
          {options.options.map((option, index) => {
            const votes = results.options[option]?.votes || 0;
            const percentage = total > 0 ? ((votes / total) * 100).toFixed(1) : 0;
            return (
              <div key={index} className="p-3 bg-white rounded border border-gray-200">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-gray-700 font-medium">{option}</span>
                  <span className="text-sm text-gray-600">{votes} vote{votes !== 1 ? 's' : ''} ({percentage}%)</span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-2">
                  <div
                    className="bg-green-600 h-2 rounded-full transition-all"
                    style={{ width: `${percentage}%` }}
                  ></div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    );
  };

  const renderOptions = () => {
    return (
      <div className="space-y-3">
        <div className="flex items-center space-x-2 text-gray-700 mb-3">
          <CheckSquare className="w-5 h-5" />
          <span className="font-semibold">Multiple Choice</span>
          <span className="text-sm text-gray-500">
            - Select up to {options.maxSelections} option{options.maxSelections > 1 ? 's' : ''}
          </span>
        </div>
        <div className="space-y-2">
          {options.options.map((option, index) => (
            <div key={index} className="flex items-center space-x-3 p-2 bg-white rounded border border-gray-200">
              <CheckSquare className="w-4 h-4 text-gray-400" />
              <span className="text-gray-700">{option}</span>
            </div>
          ))}
        </div>
      </div>
    );
  };

  if (results) {
    return (
      <div className="space-y-4">
        {/* Tab Navigation */}
        <div className="border-b border-gray-200">
          <nav className="flex space-x-4">
            <button
              onClick={() => setActiveTab('results')}
              className={`py-2 px-1 border-b-2 font-medium text-sm transition-colors ${
                activeTab === 'results'
                  ? 'border-blue-500 text-blue-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700'
              }`}
            >
              Results
            </button>
            <button
              onClick={() => setActiveTab('options')}
              className={`py-2 px-1 border-b-2 font-medium text-sm transition-colors ${
                activeTab === 'options'
                  ? 'border-blue-500 text-blue-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700'
              }`}
            >
              Options
            </button>
          </nav>
        </div>

        {/* Tab Content */}
        <div>
          {activeTab === 'results' ? renderResults() : renderOptions()}
        </div>
      </div>
    );
  }

  return renderOptions();
};

// Ranked Order View
export const RankedOrderView = ({ options, results }) => {
  const [activeTab, setActiveTab] = useState('results');

  const renderResults = () => {
    const total = results.total_voters;
    return (
      <div className="space-y-3">
        <div className="flex items-center justify-between text-gray-700 mb-3">
          <div className="flex items-center space-x-2">
            <BarChart3 className="w-5 h-5" />
            <span className="font-semibold">Ranked Order Results</span>
          </div>
          <span className="text-sm text-gray-500">{total} voter{total !== 1 ? 's' : ''}</span>
        </div>
        <div className="space-y-3">
          {options.options.map((option, index) => {
            const rankDist = results.options[option]?.rank_distribution || {};
            const ranks = Object.keys(rankDist).sort((a, b) => parseInt(a) - parseInt(b));
            return (
              <div key={index} className="p-3 bg-white rounded border border-gray-200">
                <div className="font-medium text-gray-700 mb-2">{option}</div>
                <div className="space-y-1">
                  {ranks.map(rank => {
                    const count = rankDist[rank];
                    const percentage = total > 0 ? ((count / total) * 100).toFixed(1) : 0;
                    return (
                      <div key={rank} className="flex items-center space-x-2 text-sm">
                        <span className="text-gray-500 w-16">Rank #{rank}:</span>
                        <div className="flex-1 flex items-center space-x-2">
                          <div className="flex-1 bg-gray-200 rounded-full h-1.5">
                            <div
                              className="bg-purple-600 h-1.5 rounded-full"
                              style={{ width: `${percentage}%` }}
                            ></div>
                          </div>
                          <span className="text-gray-600 w-20 text-right">{count} ({percentage}%)</span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    );
  };

  const renderOptions = () => {
    return (
      <div className="space-y-3">
        <div className="flex items-center space-x-2 text-gray-700 mb-3">
          <ListOrdered className="w-5 h-5" />
          <span className="font-semibold">Ranked Order</span>
          <span className="text-sm text-gray-500">
            - {options.mustRankAll ? 'Rank all options' : 'Rank options (partial ranking allowed)'}
          </span>
        </div>
        <div className="space-y-2">
          {options.options.map((option, index) => (
            <div key={index} className="flex items-center space-x-3 p-2 bg-white rounded border border-gray-200">
              <div className="flex items-center justify-center w-6 h-6 rounded-full bg-blue-100 text-blue-700 text-xs font-semibold">
                {index + 1}
              </div>
              <span className="text-gray-700">{option}</span>
            </div>
          ))}
        </div>
      </div>
    );
  };

  if (results) {
    return (
      <div className="space-y-4">
        {/* Tab Navigation */}
        <div className="border-b border-gray-200">
          <nav className="flex space-x-4">
            <button
              onClick={() => setActiveTab('results')}
              className={`py-2 px-1 border-b-2 font-medium text-sm transition-colors ${
                activeTab === 'results'
                  ? 'border-blue-500 text-blue-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700'
              }`}
            >
              Results
            </button>
            <button
              onClick={() => setActiveTab('options')}
              className={`py-2 px-1 border-b-2 font-medium text-sm transition-colors ${
                activeTab === 'options'
                  ? 'border-blue-500 text-blue-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700'
              }`}
            >
              Options
            </button>
          </nav>
        </div>

        {/* Tab Content */}
        <div>
          {activeTab === 'results' ? renderResults() : renderOptions()}
        </div>
      </div>
    );
  }

  return renderOptions();
};

// Point Distribution View
export const PointDistributionView = ({ options, results }) => {
  const [activeTab, setActiveTab] = useState('results');

  const renderResults = () => {
    const total = results.total_voters;
    const totalPointsAllocated = Object.values(results.options).reduce((sum, opt) => sum + opt.points, 0);
    const maxPoints = Math.max(...Object.values(results.options).map(opt => opt.points));

    return (
      <div className="space-y-3">
        <div className="flex items-center justify-between text-gray-700 mb-3">
          <div className="flex items-center space-x-2">
            <BarChart3 className="w-5 h-5" />
            <span className="font-semibold">Point Distribution Results</span>
          </div>
          <span className="text-sm text-gray-500">{total} voter{total !== 1 ? 's' : ''} • {totalPointsAllocated} pts total</span>
        </div>
        <div className="space-y-2">
          {options.options.map((option, index) => {
            const points = results.options[option]?.points || 0;
            const percentage = maxPoints > 0 ? ((points / maxPoints) * 100).toFixed(1) : 0;
            return (
              <div key={index} className="p-3 bg-white rounded border border-gray-200">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-gray-700 font-medium">{option}</span>
                  <span className="text-sm text-gray-600">{points} points</span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-2">
                  <div
                    className="bg-amber-600 h-2 rounded-full transition-all"
                    style={{ width: `${percentage}%` }}
                  ></div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    );
  };

  const renderOptions = () => {
    return (
      <div className="space-y-3">
        <div className="flex items-center space-x-2 text-gray-700 mb-3">
          <Coins className="w-5 h-5" />
          <span className="font-semibold">Point Distribution</span>
          <span className="text-sm text-gray-500">
            - Distribute {options.totalPoints} point{options.totalPoints > 1 ? 's' : ''}
            {options.maxPointsPerOption && ` (max ${options.maxPointsPerOption} per option)`}
          </span>
        </div>
        <div className="space-y-2">
          {options.options.map((option, index) => (
            <div key={index} className="flex items-center justify-between p-2 bg-white rounded border border-gray-200">
              <div className="flex items-center space-x-3">
                <Coins className="w-4 h-4 text-gray-400" />
                <span className="text-gray-700">{option}</span>
              </div>
              <span className="text-sm text-gray-500">0 / {options.totalPoints} pts</span>
            </div>
          ))}
        </div>
        <div className="mt-3 p-2 bg-blue-50 rounded border border-blue-200">
          <span className="text-sm text-blue-700">
            Total Points: 0 / {options.totalPoints}
          </span>
        </div>
      </div>
    );
  };

  if (results) {
    return (
      <div className="space-y-4">
        {/* Tab Navigation */}
        <div className="border-b border-gray-200">
          <nav className="flex space-x-4">
            <button
              onClick={() => setActiveTab('results')}
              className={`py-2 px-1 border-b-2 font-medium text-sm transition-colors ${
                activeTab === 'results'
                  ? 'border-blue-500 text-blue-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700'
              }`}
            >
              Results
            </button>
            <button
              onClick={() => setActiveTab('options')}
              className={`py-2 px-1 border-b-2 font-medium text-sm transition-colors ${
                activeTab === 'options'
                  ? 'border-blue-500 text-blue-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700'
              }`}
            >
              Options
            </button>
          </nav>
        </div>

        {/* Tab Content */}
        <div>
          {activeTab === 'results' ? renderResults() : renderOptions()}
        </div>
      </div>
    );
  }

  return renderOptions();
};
