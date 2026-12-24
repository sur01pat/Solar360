import { cognitoAuth } from "./cognito"

export async function signIn(email: string, password: string) {
  return cognitoAuth.signIn({
    username: email.trim(),
    password,
  })
}

export async function signOut(): Promise<void> {
  await cognitoAuth.signOut()
}

export async function getCurrentSession() {
  return cognitoAuth.fetchAuthSession()
}

export async function getCurrentUser() {
  return cognitoAuth.getCurrentUser()
}

export async function requestPasswordReset(email: string) {
  return cognitoAuth.resetPassword({
    username: email.trim(),
  })
}

export async function confirmPasswordReset(
  email: string,
  code: string,
  newPassword: string,
): Promise<void> {
  await cognitoAuth.confirmResetPassword({
    username: email.trim(),
    confirmationCode: code.trim(),
    newPassword,
  })
}
