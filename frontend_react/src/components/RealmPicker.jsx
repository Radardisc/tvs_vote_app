import React, { useState, useEffect } from 'react';
import { AlertCircle } from 'lucide-react';

/**
 * RealmPicker Component
 * Displays available realms fetched from server and allows user to select one
 */
const RealmPicker = ({ onRealmSelect }) => {
  const realmsUrl = import.meta.env.VITE_REALMS_URL || '/realms.json';
  const [realms, setRealms] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedRealmId, setSelectedRealmId] = useState(null);
  const [searchQuery, setSearchQuery] = useState('');

  useEffect(() => {
    console.log('[RealmPicker] Loading realms from:', realmsUrl);
    // Fetch realms from server
    fetch(realmsUrl)
      .then(response => {
        if (!response.ok) {
          throw new Error(`Failed to load realms: ${response.statusText}`);
        }
        return response.json();
      })
      .then(data => {
        setRealms(data.realms || []);
        setLoading(false);
      })
      .catch(err => {
        console.error('Error loading realms:', err);
        setError(err.message);
        setLoading(false);
      });
  }, [realmsUrl]);

  const handleRealmClick = (realm) => {
    setSelectedRealmId(realm.id);
    onRealmSelect(realm);
  };

  // Filter realms based on search query
  const filteredRealms = realms.filter(realm => {
    if (!searchQuery) return true;
    const query = searchQuery.toLowerCase();
    return (
      realm.name.toLowerCase().includes(query) ||
      realm.description.toLowerCase().includes(query) ||
      realm.id.toLowerCase().includes(query)
    );
  });

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="text-center">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600 mx-auto"></div>
          <p className="mt-4 text-gray-600">Loading realms...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="max-w-md w-full bg-white shadow-lg rounded-lg p-6">
          <div className="flex items-center gap-3 text-red-600 mb-4">
            <AlertCircle className="w-6 h-6" />
            <h2 className="text-xl font-semibold">Error Loading Realms</h2>
          </div>
          <p className="text-gray-700">{error}</p>
          <button
            onClick={() => window.location.reload()}
            className="mt-4 w-full bg-blue-600 text-white py-2 px-4 rounded-md hover:bg-blue-700 transition-colors"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50 p-4">
      <div className="max-w-4xl w-full">
        <div className="text-center mb-8">
          <h1 className="text-3xl font-bold text-gray-900 mb-2">Select Your Realm</h1>
          <p className="text-gray-600">Choose the realm you want to authenticate with</p>
        </div>

        {/* Search Box */}
        <div className="mb-6">
          <input
            type="text"
            placeholder="Search realms by name or location..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full px-4 py-3 border-2 border-gray-300 rounded-lg focus:outline-none focus:border-blue-500 transition-colors text-lg"
          />
          {searchQuery && (
            <p className="mt-2 text-sm text-gray-600">
              Found {filteredRealms.length} realm{filteredRealms.length !== 1 ? 's' : ''}
            </p>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 max-h-[600px] overflow-y-auto pr-2">
          {filteredRealms.map((realm) => (
            <button
              key={realm.id}
              onClick={() => handleRealmClick(realm)}
              disabled={selectedRealmId === realm.id}
              className={`
                p-6 rounded-lg border-2 text-left transition-all
                ${selectedRealmId === realm.id
                  ? 'border-blue-600 bg-blue-50 cursor-wait'
                  : 'border-gray-200 bg-white hover:border-blue-400 hover:shadow-md'
                }
              `}
            >
              <div className="flex items-start gap-4">
                <div className="text-4xl">{realm.icon || '🔐'}</div>
                <div className="flex-1">
                  <h3 className="text-lg font-semibold text-gray-900 mb-1">
                    {realm.name}
                  </h3>
                  <p className="text-sm text-gray-600 mb-2">
                    {realm.description}
                  </p>
                  <p className="text-xs text-gray-500">
                    Realm: <code className="bg-gray-100 px-1 rounded">{realm.id}</code>
                  </p>
                </div>
              </div>
              {selectedRealmId === realm.id && (
                <div className="mt-4 flex items-center gap-2 text-blue-600">
                  <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-blue-600"></div>
                  <span className="text-sm">Connecting...</span>
                </div>
              )}
            </button>
          ))}
        </div>

        {filteredRealms.length === 0 && realms.length > 0 && (
          <div className="text-center py-12">
            <AlertCircle className="w-12 h-12 text-gray-400 mx-auto mb-4" />
            <p className="text-gray-600">No realms match your search</p>
            <button
              onClick={() => setSearchQuery('')}
              className="mt-4 text-blue-600 hover:text-blue-700 font-medium"
            >
              Clear search
            </button>
          </div>
        )}

        {realms.length === 0 && (
          <div className="text-center py-12">
            <AlertCircle className="w-12 h-12 text-gray-400 mx-auto mb-4" />
            <p className="text-gray-600">No realms available</p>
          </div>
        )}
      </div>
    </div>
  );
};

export default RealmPicker;
