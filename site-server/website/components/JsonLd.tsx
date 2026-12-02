/**
 * درجِ بلوک‌های داده‌ساختارِ JSON-LD.
 * نمادهای اصلی: default JsonLd().
 * استفاده می‌شود در: app/[locale]/about/page.tsx، app/[locale]/blog/[slug]/page.tsx،
 * app/[locale]/blog/category/[slug]/page.tsx، app/[locale]/blog/page.tsx و 25 فایل دیگر.
 */

/** Renders one or more structured-data blocks. */
export default function JsonLd({ data }: { data: unknown | unknown[] }) {
  const blocks = Array.isArray(data) ? data : [data];
  return (
    <>
      {blocks.map((block, i) => (
        <script
          key={i}
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(block) }}
        />
      ))}
    </>
  );
}
