import React, { useState } from 'react';
import { Eye, PlusCircle, Home, User, Globe, AlertTriangle, Users } from 'lucide-react';
import { useAuth } from '../auth';
import { useConfig } from '../config/ConfigContext';
import ViewVotes from './ViewVotes';
import CreateVote from './CreateVote';
import GroupSelector from '../components/GroupSelector';

const Dashboard = ({ voteAdapter }) => {
  const { user, logout } = useAuth();
  const { regionName, subdomain, error } = useConfig();
  const [activeView, setActiveView] = useState('vote');

  // Check if user has vote-creator role
  const canCreateVote = user?.roles?.includes('vote-creator');

  const menuItems = [
    { id: 'vote', label: 'View Votes', icon: Eye },
    // Only show Create Vote if user has vote-creator role
    ...(canCreateVote ? [{ id: 'create-vote', label: 'Create Vote', icon: PlusCircle }] : []),
    { id: 'groups', label: 'My Groups', icon: Users },
  ];

  const handleLogout = () => {
    logout();
  };

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Top Navbar */}
      <nav className="bg-blue-600 text-white shadow-lg">
        <div className="px-6">
          <div className="flex justify-between items-center h-16">
            {/* Left - Title and Environment/Region */}
            <div className="flex items-center space-x-4">
              <div className="flex items-center space-x-2">
                <Home className="w-5 h-5" />
                <span className="text-xl font-bold">votesys.io</span>
              </div>
              <div className="h-6 w-px bg-blue-400"></div>
              <div className="flex items-center space-x-2">
                <Globe className="w-4 h-4" />
                <span className="text-sm font-medium">{regionName}</span>
              </div>
            </div>

            {/* Right - Username and Logout */}
            <div className="flex items-center space-x-4">
              <div className="flex items-center space-x-2">
                <User className="w-5 h-5" />
                <span className="font-medium">{user?.username || 'User'}</span>
              </div>
              <button
                onClick={handleLogout}
                className="px-4 py-2 bg-blue-700 hover:bg-blue-800 rounded-md transition-colors font-medium"
              >
                Logout
              </button>
            </div>
          </div>
        </div>
      </nav>

      {/* Config Error Warning */}
      {error && (
        <div className="bg-yellow-50 border-b border-yellow-200">
          <div className="max-w-7xl mx-auto px-4 py-3">
            <div className="flex items-center space-x-2 text-yellow-800">
              <AlertTriangle className="w-5 h-5" />
              <span className="text-sm">
                <strong>Warning:</strong> Using fallback configuration. Backend config endpoint unavailable.
              </span>
            </div>
          </div>
        </div>
      )}

      <div className="flex">
        {/* Left Sidebar */}
        <div className="w-64 bg-blue-500 min-h-screen shadow-lg">
          <nav className="p-4">
            {menuItems.map((item) => {
              const Icon = item.icon;
              return (
                <button
                  key={item.id}
                  onClick={() => setActiveView(item.id)}
                  className={`w-full flex items-center space-x-3 px-4 py-3 mb-2 rounded-lg transition-colors ${
                    activeView === item.id
                      ? 'bg-blue-700 text-white'
                      : 'text-white hover:bg-blue-600'
                  }`}
                >
                  <Icon className="w-5 h-5" />
                  <span className="font-medium">{item.label}</span>
                </button>
              );
            })}
          </nav>
        </div>

        {/* Main Content Area */}
        <div className="flex-1 p-8">
          {activeView === 'vote' && <ViewVotes voteAdapter={voteAdapter} />}
          {activeView === 'create-vote' && canCreateVote && <CreateVote voteAdapter={voteAdapter} />}
          {activeView === 'groups' && <GroupSelector />}
        </div>
      </div>
    </div>
  );
};

export default Dashboard;
