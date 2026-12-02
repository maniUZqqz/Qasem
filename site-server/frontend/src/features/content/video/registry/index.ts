/**
 * خروجیِ ثبتِ ویژگی‌ها: `ALL_PANELS`.
 * نمادهای اصلی: ALL_PANELS.
 * وابسته به: features/content/video/registry/new-panels.ts،
 * features/content/video/registry/panels.tsx، features/content/video/registry/types.ts،
 * features/content/video/registry/features.ts، features/content/video/registry/keymap.ts و 2 فایل
 * دیگر.
 * استفاده می‌شود در: features/content/video/manual/VideoWorkspace.tsx.
 */

import { NEW_PANELS } from "./new-panels";
import { CORE_PANELS } from "./panels";
import type { PanelDef } from "./types";

export { ALL_FEATURES, FEATURE_BY_ID } from "./features";
export { buildKeymap, comboOf, latinKey, normalizeCombo, prettyCombo, typingTarget } from "./keymap";
export type { Keymap } from "./keymap";
export { isKeyCapture, useKeymap } from "./keystore";
export { loadRecent, pushRecent, searchFeatures } from "./search";
export { MENUS } from "./types";
export type { FeatureDef, MenuId, PanelDef, WorkspaceApi } from "./types";

/**
 * ثابت «ALL_PANELS»: پنلِ همه — آرایه با 2 عنصر.
 */
export const ALL_PANELS: PanelDef[] = [...CORE_PANELS, ...NEW_PANELS];
