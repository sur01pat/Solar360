import { createCognitoAuth } from "amazon-cognito-identity-js"

const memory = new Map<string, string>()

const memoryStorage = {
  async getItem(key: string): Promise<string | null> {
    return memory.get(key) ?? null
  },
  async setItem(key: string, value: string): Promise<void> {
    memory.set(key, value)
  },
  async removeItem(key: string): Promise<void> {
    memory.delete(key)
  },
}

export const cognitoAuth = createCognitoAuth({
  userPoolId: import.meta.env.VITE_COGNITO_USER_POOL_ID,
  clientId: import.meta.env.VITE_COGNITO_CLIENT_ID,
  region: import.meta.env.VITE_COGNITO_REGION,
  tokenStorage: memoryStorage,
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
