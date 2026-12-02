/**
 * حالتِ مشترکِ میان‌برهای کاربر (بازنویسی‌ها، حالتِ ضبطِ کلید).
 * نمادهای اصلی: setKeyCapture()، isKeyCapture()، getOverrides()، setOverride()، resetOverrides()،
 * useOverrides()، useKeymap().
 * وابسته به: features/content/video/registry/keymap.ts، features/content/video/registry/types.ts.
 * استفاده می‌شود در: features/content/video/registry/index.ts،
 * features/content/video/registry/panels.tsx.
 */

import { useMemo, useSyncExternalStore } from "react";

import { KeyOverrides, Keymap, buildKeymap, loadOverrides, normalizeCombo, saveOverrides } from "./keymap";
import type { FeatureDef } from "./types";

/** حالتِ مشترکِ میان‌برهای کاربر (منو، جستجو، ویرایشگرِ میان‌برها و کنترلِ کیبورد همه از همین می‌خوانند) */
let overrides: KeyOverrides = loadOverrides();
const subs = new Set<() => void>();

/**
 * تابع «emit»: انتشار.
 * خروجی: نتیجهٔ subs.forEach().
 */
const emit = () => subs.forEach((f) => f());

/** وقتی ویرایشگرِ میان‌برها منتظرِ فشردنِ یک کلید است، میان‌برهای فضای کار نباید اجرا شوند */
let capturing = false;

/**
 * تابع «setKeyCapture»: تنظیمِ ضبطِ کلید.
 * ورودی: v: boolean.
 * خروجی: void.
 */
export const setKeyCapture = (v: boolean): void => {
  capturing = v;
};

/**
 * تابع «isKeyCapture»: بررسیِ اینکه ضبطِ کلید برقرار است یا نه (boolean).
 * خروجی: boolean.
 */
export const isKeyCapture = (): boolean => capturing;

/**
 * تابع «getOverrides»: دریافتِ بازنویسی.
 * خروجی: KeyOverrides.
 */
export const getOverrides = (): KeyOverrides => overrides;

/** combo: ترکیبِ تازه؛ "" = بدونِ میان‌بر؛ null = برگرداندن به پیش‌فرض */
export function setOverride(id: string, combo: string | null): void {
  const next = { ...overrides };
  if (combo === null) delete next[id];
  else next[id] = normalizeCombo(combo);
  overrides = next;
  saveOverrides(overrides);
  emit();
}

/**
 * تابع «resetOverrides»: بازنشانیِ بازنویسی.
 * خروجی: void.
 */
export function resetOverrides(): void {
  overrides = {};
  saveOverrides(overrides);
  emit();
}

/**
 * تابع «subscribe»: اشتراک در.
 * ورودی: f: () => void.
 */
const subscribe = (f: () => void) => {
  subs.add(f);
  return () => {
    subs.delete(f);
  };
};

/**
 * هوک React «useOverrides»: بازنویسی.
 * خروجی: KeyOverrides.
 * درونِ آن: useSyncExternalStore.
 */
export function useOverrides(): KeyOverrides {
  return useSyncExternalStore(subscribe, getOverrides, getOverrides);
}

/**
 * هوک React «useKeymap»: نقشهٔ کلید.
 * ورودی: features: FeatureDef[].
 * خروجی: Keymap.
 * درونِ آن: useMemo، useOverrides.
 */
export function useKeymap(features: FeatureDef[]): Keymap {
  const o = useOverrides();
  return useMemo(() => buildKeymap(features, o), [features, o]);
}
