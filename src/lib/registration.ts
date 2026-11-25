export const duplicateEmailMessage =
  "Email này đã được đăng ký. Vui lòng đăng nhập hoặc sử dụng email khác.";

type SignupResult = {
  error: { code?: string; message: string } | null;
  data: { user: { identities?: unknown[] } | null; session: unknown };
};

// Supabase can conceal an existing confirmed account behind a successful
// response with no identities. Never present that response as a new account.
export function validateSignup(result: SignupResult) {
  if (result.error) {
    if (
      ["user_already_exists", "email_exists"].includes(result.error.code || "") ||
      /already (registered|exists)/i.test(result.error.message)
    ) throw new Error(duplicateEmailMessage);
    throw new Error(result.error.message);
  }
  if (result.data.user?.identities?.length === 0)
    throw new Error(duplicateEmailMessage);
  if (!result.data.user)
    throw new Error("Chưa xác nhận được kết quả đăng ký. Vui lòng thử lại.");
}
