"""
Diagnostic script to test Keycloak configuration.

This helps identify what roles and permissions are needed for group management.
"""

import requests
import os
from dotenv import load_dotenv
import json

load_dotenv('.env.local', override=True)

KEYCLOAK_URL = os.getenv('KEYCLOAK_URL')
KEYCLOAK_REALM = os.getenv('KEYCLOAK_REALM')
KEYCLOAK_CLIENT_ID = os.getenv('KEYCLOAK_CLIENT_ID')
KEYCLOAK_CLIENT_SECRET = os.getenv('KEYCLOAK_CLIENT_SECRET')

print("=" * 80)
print("KEYCLOAK CONFIGURATION DIAGNOSTIC")
print("=" * 80)
print(f"Keycloak URL: {KEYCLOAK_URL}")
print(f"Realm: {KEYCLOAK_REALM}")
print(f"Client ID: {KEYCLOAK_CLIENT_ID}")
print(f"Client Secret: {'*' * 20}{KEYCLOAK_CLIENT_SECRET[-4:] if KEYCLOAK_CLIENT_SECRET else 'NONE'}")
print()

# Test 1: Client credentials grant
print("=" * 80)
print("TEST 1: Service Account (Client Credentials Grant)")
print("=" * 80)

token_url = f"{KEYCLOAK_URL}/realms/{KEYCLOAK_REALM}/protocol/openid-connect/token"
payload = {
    'client_id': KEYCLOAK_CLIENT_ID,
    'client_secret': KEYCLOAK_CLIENT_SECRET,
    'grant_type': 'client_credentials'
}

try:
    response = requests.post(token_url, data=payload, timeout=10)
    print(f"Status: {response.status_code}")

    if response.status_code == 200:
        token_data = response.json()
        access_token = token_data['access_token']
        print("✅ SUCCESS: Got service account token!")
        print(f"Token (first 50 chars): {access_token[:50]}...")

        # Decode token to see what's in it
        import jwt
        decoded = jwt.decode(access_token, options={"verify_signature": False})
        print(f"\nToken claims:")
        print(f"  - Subject (client ID): {decoded.get('azp')}")
        print(f"  - Client ID: {decoded.get('clientId')}")

        # Check for resource_access (client roles)
        if 'resource_access' in decoded:
            print(f"\n  Resource Access:")
            for client, data in decoded['resource_access'].items():
                print(f"    {client}:")
                if 'roles' in data:
                    for role in data['roles']:
                        print(f"      - {role}")

        # Try to use the token to access Admin API
        print("\n" + "=" * 80)
        print("TEST 2: Admin API Access with Service Account Token")
        print("=" * 80)

        admin_url = f"{KEYCLOAK_URL}/admin/realms/{KEYCLOAK_REALM}/users"
        headers = {'Authorization': f'Bearer {access_token}'}

        admin_response = requests.get(admin_url, headers=headers, timeout=10)
        print(f"GET /admin/realms/{KEYCLOAK_REALM}/users")
        print(f"Status: {admin_response.status_code}")

        if admin_response.status_code == 200:
            users = admin_response.json()
            print(f"✅ SUCCESS: Can access Admin API!")
            print(f"Found {len(users)} users in realm")
        elif admin_response.status_code == 403:
            print("❌ FORBIDDEN: Service account doesn't have necessary roles")
            print("\nTo fix this:")
            print("1. Go to Keycloak Admin Console")
            print(f"2. Navigate to: Clients → {KEYCLOAK_CLIENT_ID}")
            print("3. Go to 'Service account roles' tab")
            print("4. Click 'Assign role'")
            print("5. Filter by 'realm-management' client")
            print("6. Assign these roles:")
            print("   - manage-users")
            print("   - view-users")
            print("   - query-users")
            print("   - (if available) manage-groups or view-groups")
        else:
            print(f"❌ ERROR: {admin_response.status_code}")
            print(admin_response.text[:500])

    elif response.status_code == 401:
        print("❌ UNAUTHORIZED: Client credentials grant failed")
        print("\nPossible issues:")
        print("1. Service Account is NOT enabled for this client")
        print("2. Client secret is incorrect")
        print("\nTo fix this:")
        print("1. Go to Keycloak Admin Console")
        print(f"2. Navigate to: Clients → {KEYCLOAK_CLIENT_ID}")
        print("3. Go to 'Settings' tab")
        print("4. Set 'Client authentication' to ON")
        print("5. Under 'Authentication flow', check 'Service accounts roles'")
        print("6. Click Save")
        print("7. Go to 'Credentials' tab to verify the client secret")

        print("\nResponse:")
        print(response.text)

    else:
        print(f"❌ ERROR: {response.status_code}")
        print(response.text)

except Exception as e:
    print(f"❌ EXCEPTION: {e}")

# Test 3: User login (to get user ID for testing)
print("\n" + "=" * 80)
print("TEST 3: Test User Login")
print("=" * 80)

test_username = "python_dev_test_user"
test_password = "python_dev_test_user"

user_payload = {
    'client_id': KEYCLOAK_CLIENT_ID,
    'grant_type': 'password',
    'username': test_username,
    'password': test_password
}

if KEYCLOAK_CLIENT_SECRET:
    user_payload['client_secret'] = KEYCLOAK_CLIENT_SECRET

try:
    user_response = requests.post(token_url, data=user_payload, timeout=10)
    print(f"Status: {user_response.status_code}")

    if user_response.status_code == 200:
        user_token_data = user_response.json()
        user_token = user_token_data['access_token']
        print(f"✅ SUCCESS: User logged in!")

        # Decode to get user ID
        import jwt
        decoded = jwt.decode(user_token, options={"verify_signature": False})
        user_id = decoded.get('sub')
        username = decoded.get('preferred_username')

        print(f"User ID (sub): {user_id}")
        print(f"Username: {username}")
        print(f"\nUse this user ID in tests: {user_id}")

    else:
        print(f"❌ FAILED: Could not login test user")
        print(f"Make sure user '{test_username}' exists with password '{test_password}'")
        print(response.text[:500])

except Exception as e:
    print(f"❌ EXCEPTION: {e}")

print("\n" + "=" * 80)
print("SUMMARY")
print("=" * 80)
print("\nTo enable group management, you need:")
print("1. ✓ Client created in Keycloak")
print("2. ? Service Account enabled for client (Client authentication = ON)")
print("3. ? Service Account Roles assigned:")
print("   - manage-users (REQUIRED for managing user group memberships)")
print("   - view-users (REQUIRED for viewing users)")
print("   - query-users (optional)")
print("   - manage-groups (may not exist in your Keycloak version)")
print("\nRun this script to verify configuration:")
print("  python test/diagnose_keycloak.py")
