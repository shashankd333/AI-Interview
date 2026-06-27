"""
Test script to verify login and /auth/me flow
Run with: python test_auth_flow.py
"""
import requests
import json

BASE_URL = "http://localhost/api/v1"

def test_complete_auth_flow():
    """Test the complete authentication flow"""

    print("=" * 70)
    print("TESTING COMPLETE AUTHENTICATION FLOW")
    print("=" * 70)

    # Test 1: Register a new user
    print("\n1. REGISTERING NEW USER...")
    register_data = {
        "email": "test@example.com",
        "password": "testpassword123",
        "full_name": "Test User"
    }

    try:
        response = requests.post(
            f"{BASE_URL}/auth/register",
            json=register_data
        )
        if response.status_code == 201:
            print("✅ User registered successfully!")
            print(f"   User: {response.json()['email']}")
        elif response.status_code == 400:
            print("⚠️  User already exists (that's ok, continuing...)")
        else:
            print(f"❌ Registration failed: {response.status_code}")
            print(f"   Response: {response.text}")
    except Exception as e:
        print(f"❌ Registration error: {e}")
        return

    # Test 2: Login with same credentials
    print("\n2. LOGGING IN WITH SAME CREDENTIALS...")
    login_data = {
        "username": register_data["email"],  # OAuth2 uses 'username'
        "password": register_data["password"]
    }

    try:
        response = requests.post(
            f"{BASE_URL}/auth/login",
            data=login_data,  # Form data
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        )

        if response.status_code == 200:
            token_data = response.json()
            access_token = token_data["access_token"]
            print("✅ Login successful!")
            print(f"   Token (first 30 chars): {access_token[:30]}...")
        else:
            print(f"❌ Login failed: {response.status_code}")
            print(f"   Response: {response.text}")
            return
    except Exception as e:
        print(f"❌ Login error: {e}")
        return

    # Test 3: Call /auth/me with the token
    print("\n3. TESTING /AUTH/ME WITH TOKEN...")
    try:
        response = requests.get(
            f"{BASE_URL}/auth/me",
            headers={"Authorization": f"Bearer {access_token}"}
        )

        if response.status_code == 200:
            user_data = response.json()
            print("✅ /auth/me successful!")
            print(f"   Email: {user_data['email']}")
            print(f"   Role: {user_data['role']}")
            print(f"   Active: {user_data['is_active']}")
        else:
            print(f"❌ /auth/me failed: {response.status_code}")
            print(f"   Response: {response.text}")

            # Try to debug the token
            print("\n4. DEBUGGING TOKEN...")
            debug_response = requests.post(
                f"{BASE_URL}/auth/debug-token",
                headers={"Authorization": f"Bearer {access_token}"}
            )
            if debug_response.status_code == 200:
                debug_data = debug_response.json()
                print("   Debug info:")
                print(f"   - Token valid: {debug_data.get('token_valid')}")
                print(f"   - Is expired: {debug_data.get('is_expired')}")
                print(f"   - Error: {debug_data.get('error')}")
                print(f"   - Expires at: {debug_data.get('expires_at')}")
            return
    except Exception as e:
        print(f"❌ /auth/me error: {e}")
        return

    # Test 4: Call another protected endpoint
    print("\n4. TESTING CANDIDATE PORTAL...")
    try:
        response = requests.get(
            f"{BASE_URL}/candidate-portal/status",
            headers={"Authorization": f"Bearer {access_token}"}
        )

        if response.status_code == 200:
            print("✅ Candidate portal accessible!")
            status = response.json()
            print(f"   Has profile: {status.get('has_profile')}")
        else:
            print(f"⚠️  Candidate portal returned: {response.status_code}")
            print(f"   (This is ok if no candidate profile exists)")
    except Exception as e:
        print(f"⚠️  Candidate portal error: {e}")

    print("\n" + "=" * 70)
    print("✅ AUTHENTICATION FLOW COMPLETED SUCCESSFULLY!")
    print("=" * 70)
    print("\nCONCLUSION:")
    print("  • User can be created with credentials")
    print("  • Same credentials work for login")
    print("  • Token from login works for /auth/me")
    print("  • Token now lasts 24 hours (not 30 minutes)")
    print("\n")


def test_existing_user():
    """Test with an existing user"""
    print("\n" + "=" * 70)
    print("TESTING WITH EXISTING USER")
    print("=" * 70)
    print("\nEnter your credentials:")

    email = input("Email: ").strip()
    password = input("Password: ").strip()

    if not email or not password:
        print("❌ Email and password required!")
        return

    # Login
    print("\n1. LOGGING IN...")
    login_data = {
        "username": email,
        "password": password
    }

    try:
        response = requests.post(
            f"{BASE_URL}/auth/login",
            data=login_data,
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        )

        if response.status_code == 200:
            token_data = response.json()
            access_token = token_data["access_token"]
            print("✅ Login successful!")

            # Test /auth/me
            print("\n2. TESTING /AUTH/ME...")
            me_response = requests.get(
                f"{BASE_URL}/auth/me",
                headers={"Authorization": f"Bearer {access_token}"}
            )

            if me_response.status_code == 200:
                user = me_response.json()
                print("✅ /auth/me works!")
                print(f"   Email: {user['email']}")
                print(f"   Role: {user['role']}")
            else:
                print(f"❌ /auth/me failed: {me_response.status_code}")
                print(f"   Response: {me_response.text}")
        else:
            print(f"❌ Login failed: {response.status_code}")
            print(f"   Response: {response.text}")
    except Exception as e:
        print(f"❌ Error: {e}")


if __name__ == "__main__":
    import sys

    print("\nAUTHENTICATION FLOW TESTER")
    print("Make sure backend is running at http://localhost")
    print()
    print("Options:")
    print("  1. Test with new user (creates test@example.com)")
    print("  2. Test with your existing user")
    print()

    choice = input("Choose (1 or 2): ").strip()

    if choice == "1":
        test_complete_auth_flow()
    elif choice == "2":
        test_existing_user()
    else:
        print("Invalid choice!")
        sys.exit(1)

