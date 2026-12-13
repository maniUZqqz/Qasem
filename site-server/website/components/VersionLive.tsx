"use client";
/**
 * نشانِ نسخهٔ فوتر که در مرورگر **تازه** می‌شود (sweep4، ۱۴۰۵/۰۹/۲۱).
 * نمادهای اصلی: default VersionLive().
 * وابسته به: lib/versionFormat.ts، lib/publicApi.ts.
 * استفاده می‌شود در: components/VersionBadge.tsx.
 */

/**
 * The footer version badge, refreshed in the visitor's browser.
 *
 * Why: the page HTML is prerendered (ISR); `bump-version.sh` raises VERSION *after* the website was built, so the badge in the static HTML was
 * always one patch behind (v 4.16 while /api/v1/version/ said 4.17 - the lofix verifier saw it). The server component still renders the
 * version it knew (good for the first paint and for crawlers); this client part asks `/api/v1/version/` once on mount (relative, same origin:
 * nginx sends /api/ to Django) and replaces the text when the answer is a different valid version. A dead or garbled answer changes nothing.
 */
import { useEffect, useState } from "react";

import { publicApiUrl } from "@/lib/publicApi";
import { parseVersion, versionTitle, type SiteVersion } from "@/lib/versionFormat";

/**
 * کامپوننتِ «VersionLive»: آنکور «v4.17» گوشهٔ فوتر؛ props: initial (نسخهٔ لحظهٔ ساختِ صفحه یا null)، locale، panelUrl، style (همان سبکِ سرور).
 * اثر جانبی: یک fetch به `/api/v1/version/` پس از mount (no-store).
 */
export default function VersionLive({
  initial,
  locale,
  panelUrl,
  style,
}: {
  initial: SiteVersion | null;
  locale: "fa" | "en";
  panelUrl: string;
  style: React.CSSProperties;
}) {
  const [v, setV] = useState<SiteVersion | null>(initial);
  useEffect(() => {
    let alive = true;
    fetch(publicApiUrl("/api/v1/version/"), { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        const fresh = parseVersion(data);
        if (alive && fresh) setV((old) => (old && old.version === fresh.version && old.commit === fresh.commit ? old : fresh));
      })
      .catch(() => {
        /* backend down: keep what the page was built with */
      });
    return () => {
      alive = false;
    };
  }, []);
  if (!v) return null;
  return (
    <a
      className="ver-badge"
      href={`${panelUrl}/changelog`}
      title={versionTitle(v, locale)}
      aria-label={locale === "fa" ? `نسخهٔ ${v.version} — چه چیزی تازه است` : `Version ${v.version} — what's new`}
      style={style}
    >
      v{v.version}
    </a>
  );
}
