import { useState } from 'react';
import { RealmContext } from './RealmContext';
import RealmPicker from '../../components/RealmPicker';

/**
 * User Selected Realm Provider
 * Allows users to manually select their realm from a server-provided list
 * Selection is NOT persisted - users must select realm on each visit
 */
const UserSelectedRealmProvider = ({ children }) => {
  const [selectedRealm, setSelectedRealm] = useState(null);

  const handleRealmSelect = (realm) => {
    console.log('[UserSelectedRealmProvider] User selected realm:', realm.id);
    setSelectedRealm(realm);
  };

  // Show realm picker if no realm is selected
  if (!selectedRealm) {
    return <RealmPicker onRealmSelect={handleRealmSelect} />;
  }

  // Provide realm configuration to children
  const realmConfig = {
    realm: selectedRealm.id,
    keycloakUrl: selectedRealm.keycloakUrl,
    clientId: selectedRealm.clientId,
    strategy: 'user-selected'
  };

  return (
    <RealmContext.Provider value={realmConfig}>
      {children}
    </RealmContext.Provider>
  );
};

export default UserSelectedRealmProvider;
