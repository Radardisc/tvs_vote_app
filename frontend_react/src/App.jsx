import './App.css';
import React, { useState, useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AlertCircle } from 'lucide-react';
import { AuthProvider, useAuth } from './auth';
import { RealmProvider } from './auth/realm';
import { ConfigProvider } from './config/ConfigContext';
import Dashboard from './pages/Dashboard';
import CastVote from './pages/CastVote';
import { createVoteAdapter } from './services/voteAdapter';

const AppContent = () => {
  const { authenticated, loading, getToken } = useAuth();
  const [voteAdapter, setVoteAdapter] = useState(null);
  const [adapterLoading, setAdapterLoading] = useState(true);

  // Initialize vote adapter based on build mode
  useEffect(() => {
    const initAdapter = async () => {
      try {
        const adapter = await createVoteAdapter(getToken);
        setVoteAdapter(adapter);
      } catch (error) {
        console.error('[App] Failed to initialize vote adapter:', error);
      } finally {
        setAdapterLoading(false);
      }
    };

    initAdapter();
  }, [getToken]);

  if (loading || adapterLoading) {
    return (
      <div className="flex items-center justify-center min-h-screen bg-gray-100">
        <div className="p-8 bg-white rounded shadow-md">
          <AlertCircle className="w-16 h-16 mx-auto mb-4 text-blue-500" />
          <p className="text-center text-gray-600">
            {loading ? 'Authenticating...' : 'Initializing...'}
          </p>
        </div>
      </div>
    );
  }

  if (!authenticated) {
    return (
      <div className="flex items-center justify-center min-h-screen bg-gray-100">
        <div className="p-8 bg-white rounded shadow-md">
          <AlertCircle className="w-16 h-16 mx-auto mb-4 text-red-500" />
          <p className="text-center text-gray-600">Not authenticated</p>
        </div>
      </div>
    );
  }

  if (!voteAdapter) {
    return (
      <div className="flex items-center justify-center min-h-screen bg-gray-100">
        <div className="p-8 bg-white rounded shadow-md">
          <AlertCircle className="w-16 h-16 mx-auto mb-4 text-red-500" />
          <p className="text-center text-gray-600">Failed to initialize vote adapter</p>
        </div>
      </div>
    );
  }

  return (
    <Routes>
      <Route path="/" element={<Dashboard voteAdapter={voteAdapter} />} />
      <Route path="/cast_vote/:voteUuid" element={<CastVote voteAdapter={voteAdapter} />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
};

const App = () => {
  return (
    <ConfigProvider>
      <RealmProvider>
        <AuthProvider>
          <BrowserRouter>
            <AppContent />
          </BrowserRouter>
        </AuthProvider>
      </RealmProvider>
    </ConfigProvider>
  );
};

export default App;
