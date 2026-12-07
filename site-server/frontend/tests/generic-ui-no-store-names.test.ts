/**
 * نگهبانِ «رابطِ عمومی نامِ هیچ فروشگاهی را نمی‌داند» (۱۴۰۵/۰۹/۱۶): در frontend/src هیچ نامِ فروشگاه/برندِ مشخصی (چغر، اباوان، ABAone، Chagher) نیست؛
 * رفتارِ ویژهٔ یک برند با «بستهٔ برند» در سرور انتخاب می‌شود و رابط فقط داده را نشان می‌دهد. و: نامِ ماشینِ مالک هم در رابط نیست.
 *
 *   cd frontend && node_modules/.bin/esbuild tests/generic-ui-no-store-names.test.ts --bundle --platform=node --format=cjs --outfile=/tmp/generic-ui-no-store-names.test.cjs
 *   node /tmp/generic-ui-no-store-names.test.cjs
 */
import assert from "node:assert/strict";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";

const ROOT = resolve(process.cwd(), "src");        // از پوشهٔ frontend اجرا شود
const BAD = /چغر|اباوان|abaone|chagher|cheghar|DESKTOP-[A-Z0-9]{5,}/i;

/** همهٔ فایل‌های ts/tsx/css زیرِ یک پوشه (بازگشتی). */
function walk(dir: string, out: string[] = []): string[] {
  for (const name of readdirSync(dir)) {
    const full = join(dir, name);
    if (statSync(full).isDirectory()) walk(full, out);
    else if (/\.(tsx?|css)$/.test(name)) out.push(full);
  }
  return out;
}

const hits: string[] = [];
for (const file of walk(ROOT)) {
  readFileSync(file, "utf8").split("\n").forEach((line, i) => {
    if (BAD.test(line)) hits.push(`${file.slice(ROOT.length + 1)}:${i + 1}: ${line.trim().slice(0, 100)}`);
  });
}
assert.deepEqual(hits, [], "نامِ فروشگاه/برند یا ماشین در رابطِ عمومی:\n" + hits.join("\n"));
console.log("generic-ui-no-store-names: هیچ نامِ فروشگاه یا ماشینی در frontend/src نیست");
