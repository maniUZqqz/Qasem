/**
 * ساعتِ ویرایشگر بیرون از state ِ React (`Clock`، `useClockTime`، `useClockPlaying`).
 * نمادهای اصلی: class Clock، useClockTime()، useClockPlaying().
 * استفاده می‌شود در: features/tools/up3d/scene/SceneEditorPage.tsx،
 * features/tools/up3d/scene/SceneTimeline.tsx، features/tools/up3d/scene/Viewport.tsx،
 * features/tools/up3d/scene/objects.tsx.
 */

import { useSyncExternalStore } from "react";

/**
 * زمانِ ویرایشگر (ثانیه) بیرون از state ِ React: نما هر فریم مستقیم از `clock.t` می‌خواند (بی‌رندرِ دوباره)،
 * و فقط چیزهای کوچک (خطِ زمان، ساعت) با `useClockTime` مشترک می‌شوند.
 */
export class Clock {
  t = 0;
  playing = false;
  private ls = new Set<() => void>();

  set = (t: number) => {
    if (t === this.t) return;
    this.t = t;
    this.ls.forEach((f) => f());
  };

  setPlaying = (p: boolean) => {
    this.playing = p;
    this.ls.forEach((f) => f());
  };

  subscribe = (f: () => void) => {
    this.ls.add(f);
    return () => {
      this.ls.delete(f);
    };
  };

  getT = () => this.t;
  getPlaying = () => this.playing;
}

/**
 * هوک React «useClockTime»: زمانِ ساعت.
 * ورودی: clock: Clock.
 * خروجی: number.
 * درونِ آن: useSyncExternalStore.
 */
export function useClockTime(clock: Clock): number {
  return useSyncExternalStore(clock.subscribe, clock.getT);
}

/**
 * هوک React «useClockPlaying»: playing ساعت.
 * ورودی: clock: Clock.
 * خروجی: boolean.
 * درونِ آن: useSyncExternalStore.
 */
export function useClockPlaying(clock: Clock): boolean {
  return useSyncExternalStore(clock.subscribe, clock.getPlaying);
}
