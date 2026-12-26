import { createCognitoAuth, localStorageAdapter } from "amazon-cognito-identity-js"


export const cognitoAuth = createCognitoAuth({
  userPoolId: import.meta.env.VITE_COGNITO_USER_POOL_ID,
  clientId: import.meta.env.VITE_COGNITO_CLIENT_ID,
  region: import.meta.env.VITE_COGNITO_REGION,
  tokenStorage: localStorageAdapter,
  tokenRefreshThreshold: 60,
})

export async function getIdToken(forceRefresh = false): Promise<string | null> {
  try {
    const session = await cognitoAuth.fetchAuthSession({ forceRefresh })
    return session.tokens?.idToken?.toString() ?? null
  } catch {
    // No active session or refresh failure: continue without a token.
    return null
  }
}
