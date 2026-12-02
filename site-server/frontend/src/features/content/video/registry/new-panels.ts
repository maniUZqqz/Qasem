/**
 * پنجره‌های شناورِ دورِ چهارم (`NEW_PANELS`).
 * نمادهای اصلی: NEW_PANELS.
 * وابسته به: features/content/video/registry/r4-panels.tsx،
 * features/content/video/registry/types.ts.
 * استفاده می‌شود در: features/content/video/registry/index.ts.
 */

import { R4_PANELS } from "./r4-panels";
import type { PanelDef } from "./types";

/** پنجره‌های شناورِ دورِ چهارم (مانیتورِ منبع، نشانگرها، گرافِ کلیدفریم…) */
export const NEW_PANELS: PanelDef[] = [...R4_PANELS];
