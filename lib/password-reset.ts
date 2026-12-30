export const PASSWORD_RESET_MIN_LENGTH = 12
export const PASSWORD_RESET_MAX_LENGTH = 128

export function passwordResetError(password: string, confirmPassword: string) {
  if (password.length < PASSWORD_RESET_MIN_LENGTH) {
    return `Password must be at least ${PASSWORD_RESET_MIN_LENGTH} characters.`
  }
  if (password.length > PASSWORD_RESET_MAX_LENGTH) {
    return `Password must be at most ${PASSWORD_RESET_MAX_LENGTH} characters.`
  }
  if (password !== confirmPassword) {
    return "Passwords do not match."
  }
  return null
}

export function buildPasswordResetPayload(email: string, newPassword: string) {
  return { email, new_password: newPassword }
}
