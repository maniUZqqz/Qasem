/**
 * فهرستِ واحدِ همهٔ ویژگی‌های ادیتور (`ALL_FEATURES`، `FEATURE_BY_ID`) برای منو، جست‌وجو و میان‌بر.
 * نمادهای اصلی: ALL_FEATURES، FEATURE_BY_ID.
 * وابسته به: features/content/video/registry/core-edit.ts،
 * features/content/video/registry/core-ui.ts، features/content/video/registry/new-features.ts،
 * features/content/video/registry/types.ts.
 * استفاده می‌شود در: features/content/video/registry/index.ts،
 * features/content/video/registry/panels.tsx، frontend/tests/video-r4-registry.test.ts.
 */

import { CORE_EDIT } from "./core-edit";
import { CORE_UI } from "./core-ui";
import { NEW_FEATURES } from "./new-features";
import type { FeatureDef } from "./types";

/**
 * فهرستِ واحدِ همهٔ ویژگی‌های ادیتور. منوی کامل، جستجوی ابزار (Ctrl+K) و ویرایشگرِ میان‌برها همه از همین ساخته می‌شوند.
 * ترتیب: همان که در منو دیده می‌شود (ورودی‌های هر منو به ترتیبِ ثبت می‌آیند).
 */
export const ALL_FEATURES: FeatureDef[] = [...CORE_EDIT, ...CORE_UI, ...NEW_FEATURES];

/**
 * ثابت «FEATURE_BY_ID»: ویژگی بر اساس شناسه.
 */
export const FEATURE_BY_ID: Map<string, FeatureDef> = new Map(ALL_FEATURES.map((f) => [f.id, f]));
