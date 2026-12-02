/**
 * ویژگی‌های دورِ چهارم (`NEW_FEATURES`).
 * نمادهای اصلی: NEW_FEATURES.
 * وابسته به: features/content/video/registry/r4-edit.ts،
 * features/content/video/registry/r5-features.ts، features/content/video/registry/r6-features.ts،
 * features/content/video/registry/r4-settings.ts، features/content/video/registry/types.ts.
 * استفاده می‌شود در: features/content/video/registry/features.ts.
 */

import { EDIT_FEATURES } from "./r4-edit";
import { R5_FEATURES } from "./r5-features";
import { R6_FEATURES } from "./r6-features";
import { SETTINGS_FEATURES } from "./r4-settings";
import type { FeatureDef } from "./types";

/**
 * ویژگی‌هایی که در دورِ چهارم افزوده شدند. هر ناحیه فایلِ خودش را دارد و این‌جا یک‌جا جمع می‌شود
 * تا ثبتِ ویژگیِ تازه فقط یک خط تغییر در این فایل باشد.
 */
export const NEW_FEATURES: FeatureDef[] = [...SETTINGS_FEATURES, ...EDIT_FEATURES, ...R5_FEATURES, ...R6_FEATURES];
