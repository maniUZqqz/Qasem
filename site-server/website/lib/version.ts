/**
 * نسخهٔ نرم‌افزار برای نشانِ فوتر از `/api/v1/version/`.
 * نمادهای اصلی: type SiteVersion، getVersion()، versionTitle().
 * وابسته به: lib/apiBase.ts.
 * استفاده می‌شود در: components/VersionBadge.tsx.
 */

/**
 * The software version, for the footer badge.
 *
 * One source of truth: the `VERSION` file at the project root, served by the
 * Django backend as `GET /api/v1/version/` (apps/common/versioning.py). The site
 * asks the API like every other piece of data here (see lib/api.ts) instead of
 * reading a file by path — a `fs` read of `../VERSION` makes Next's file tracer
 * pull the parent directory (the whole project, venv included) into the
 * standalone output, and it would not exist in the Docker image anyway.
 *
 * Same rule as the rest of the site: a dead backend, an old backend without the
 * endpoint, or a garbled answer all give `null` and the footer simply shows no
 * badge. It never fails a page or a build.
 *
 * `NM_VERSION_API_BASE` overrides the API address for this one call (used by the
 * smoke test, which points the build at a staging backend); in production it is
 * unset and the usual NEXT_PUBLIC_API_BASE applies.
 */
import { internalApiBase } from "./apiBase";

import { parseVersion, type SiteVersion } from "./versionFormat";

/** نوع و قالب‌بندیِ نسخه به `lib/versionFormat.ts` رفت تا مرورگر هم بتواند بی‌import کردنِ apiBase از آن‌ها استفاده کند؛ این‌جا برای سازگاری دوباره export می‌شوند. */
export { versionTitle, type SiteVersion } from "./versionFormat";

const BASE = process.env.NM_VERSION_API_BASE || internalApiBase();

/**
 * تابع «getVersion»: دریافتِ نسخه.
 * خروجی: Promise ⇐ Promise<SiteVersion | null>.
 * اثر جانبی: فراخوانی fetch {…}/api/v1/version/؛ زمان‌بندی (setTimeout).
 */
export async function getVersion(): Promise<SiteVersion | null> {
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 4000);
    const res = await fetch(`${BASE}/api/v1/version/`, {
      // Same window as the rest of the footer data; tagged so it can be expired on demand.
      next: { revalidate: 120, tags: ["version"] },
      signal: controller.signal,
    });
    clearTimeout(timer);
    if (!res.ok) return null;
    return parseVersion(await res.json());
  } catch {
    return null;
  }
}
