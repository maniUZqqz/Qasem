/**
 * قالب‌بندیِ نسخه برای نشانِ فوتر — بخشِ «خالص» که هم سرور و هم مرورگر می‌توانند import کنند.
 * نمادهای اصلی: type SiteVersion، VERSION_RE، COMMIT_RE، parseVersion()، versionTitle().
 * استفاده می‌شود در: lib/version.ts (سمتِ سرور)، components/VersionLive.tsx (مرورگر).
 */

/**
 * Pure helpers for the footer version badge (sweep4, 2026-12-12).
 *
 * They live apart from `lib/version.ts` on purpose: that file imports `lib/apiBase.ts`, whose loopback default
 * (http://127.0.0.1:8000) must never reach the browser bundle (`scripts/check-static-no-localhost.mjs` fails the build if it does).
 * The live badge (`components/VersionLive.tsx`) runs in the visitor's browser and only needs the parsing and the title.
 */

/** نوعِ «SiteVersion»: پاسخِ /api/v1/version/ — شمارهٔ نسخه، زمانِ ساخت و هشِ کوتاهِ commit. */
export type SiteVersion = { version: string; built_at: string; commit: string };

/** «4.17» — شمارهٔ نسخهٔ معتبر. */
export const VERSION_RE = /^\d{1,3}\.\d{2,3}$/;
/** هشِ کوتاهِ commit. */
export const COMMIT_RE = /^[0-9a-f]{4,40}$/i;

/**
 * تابع «parseVersion»: پاسخِ خامِ `/api/v1/version/` را به SiteVersion تبدیل می‌کند؛ نامعتبر ⇒ null.
 * ورودی: data (هر مقدارِ JSON)؛ خروجی: SiteVersion | null. هیچ اثرِ جانبی ندارد.
 */
export function parseVersion(data: unknown): SiteVersion | null {
  const d = (data && typeof data === "object" ? data : {}) as Record<string, unknown>;
  const version = typeof d.version === "string" ? d.version.trim() : "";
  if (!VERSION_RE.test(version)) return null;
  const built = typeof d.built_at === "string" ? d.built_at.trim().slice(0, 40) : "";
  const commit = typeof d.commit === "string" && COMMIT_RE.test(d.commit.trim()) ? d.commit.trim().toLowerCase() : "";
  return { version, built_at: built, commit };
}

/** «ساخته‌شده: ۱۴۰۵/۰۸/۱۶ · commit abc1234» (fa) or «Built: 2026-11-07 · commit abc1234» (en). */
export function versionTitle(v: SiteVersion, locale: "fa" | "en"): string {
  const parts: string[] = [];
  const d = new Date(v.built_at);
  if (v.built_at && !Number.isNaN(d.getTime())) {
    try {
      const when =
        locale === "fa"
          ? d.toLocaleDateString("fa-IR", { year: "numeric", month: "2-digit", day: "2-digit", timeZone: "Asia/Tehran" })
          : d.toLocaleDateString("en-CA", { timeZone: "UTC" });
      parts.push(locale === "fa" ? `ساخته‌شده: ${when}` : `Built: ${when}`);
    } catch {
      /* no ICU data for the locale: skip the date */
    }
  }
  if (v.commit) parts.push(`commit ${v.commit}`);
  if (!parts.length) parts.push(locale === "fa" ? `نسخهٔ ${v.version}` : `Version ${v.version}`);
  return parts.join(" · ");
}
