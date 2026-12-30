/**
 * پیوندِ «قوانین» و «حریم خصوصی» (صفحه‌های سایتِ عمومی)؛ فقط پیوند، بدونِ تیک یا شرطِ پذیرش.
 * نمادهای اصلی: default LegalLinks().
 * استفاده می‌شود در: features/auth/LoginPage.tsx، features/auth/RegisterPage.tsx، features/account/SupportPage.tsx.
 */
export default function LegalLinks() {
  return (
    <p className="mt-4 flex justify-center gap-4 text-xs" style={{ color: "var(--text-3)" }}>
      <a className="hover:underline" href="/terms" target="_blank" rel="noopener">شرایط استفاده</a>
      <a className="hover:underline" href="/privacy-policy" target="_blank" rel="noopener">حریم خصوصی</a>
    </p>
  );
}
