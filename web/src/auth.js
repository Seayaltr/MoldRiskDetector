import { Amplify } from "aws-amplify";
import { signIn, signOut, fetchAuthSession, getCurrentUser } from "aws-amplify/auth";

// Initialize Amplify with Cognito ids from .env.
export function configureAuth() {
  Amplify.configure({
    Auth: {
      Cognito: {
        userPoolId: import.meta.env.VITE_USER_POOL_ID,
        userPoolClientId: import.meta.env.VITE_USER_POOL_CLIENT_ID
      }
    }
  });
}

// Login using email + password.
export async function login(email, password) {
  return signIn({ username: email, password });
}

// Logout current user.
export async function logout() {
  return signOut();
}

// Return logged-in user or null.
export async function whoami() {
  try {
    const u = await getCurrentUser();
    return u;
  } catch {
    return null;
  }
}

// Get JWT ID token for API calls.
export async function getIdToken() {
  const session = await fetchAuthSession();
  return session.tokens?.idToken?.toString();
}
