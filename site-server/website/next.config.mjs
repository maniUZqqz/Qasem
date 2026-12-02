/**
 * پیکربندیِ Next.js: خروجیِ standalone برای Docker، rewrite ِ `/api/*` به Django (فقط در توسعه؛ در
 * تولید nginx جلوتر است)، ریدایرکتِ نشانی‌های قدیمیِ `upmarket-vs-*` و تنظیمِ تصویر.
 * توسط فریم‌ورک Next.js بر پایهٔ نامِ فایل/مسیر بارگذاری می‌شود (import مستقیم ندارد).
 */

/** @type {import('next').NextConfig} */
const nextConfig = {
  // Standalone bundles the server plus only the dependencies it actually
  // traces, which is what the Docker runtime stage copies.
  output: "standalone",

  // Without this, Next guesses the tracing root by walking up looking for a
  // lockfile and can land several directories above the project — the output
  // then appears at .next/standalone/<those>/<dirs>/server.js instead of
  // .next/standalone/server.js, and the Dockerfile COPY finds nothing.
  outputFileTracingRoot: process.cwd(),
  reactStrictMode: true,
  // The panel and the API live on the Django side; the marketing site only
  // reads public endpoints (plans, showcase) so nothing here needs auth.
  async rewrites() {
    // Server-side address of Django (see lib/apiBase.ts). In production nginx
    // sends /api/ to Django before a request reaches Next; this rewrite only
    // serves requests that arrive here directly (development).
    const api = (process.env.INTERNAL_API_BASE || process.env.NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8000").replace(/\/+$/, "");
    return [{ source: "/api/:path*", destination: `${api}/api/:path*` }];
  },
  // Renamed with the rebrand (UpMarket -> NMarketing): old links, shares and
  // search results for /compare/upmarket-vs-* must keep landing on the page.
  async redirects() {
    const slugs = ["marketing-agency", "freelancer", "doing-it-yourself"];
    return slugs.flatMap((s) => [
      { source: `/compare/upmarket-vs-${s}`, destination: `/compare/nmarketing-vs-${s}`, permanent: true },
      { source: `/fa/compare/upmarket-vs-${s}`, destination: `/compare/nmarketing-vs-${s}`, permanent: true },
      { source: `/en/compare/upmarket-vs-${s}`, destination: `/en/compare/nmarketing-vs-${s}`, permanent: true },
    ]);
  },
  images: { remotePatterns: [{ protocol: "http", hostname: "127.0.0.1" }] },
};
export default nextConfig;
