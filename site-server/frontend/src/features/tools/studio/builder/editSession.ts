/**
 * «ذخیرهٔ حینِ نوشتن»: تایمرها و کلاسِ `EditSession` برای ذخیرهٔ تأخیری.
 * نمادهای اصلی: type Timers، DEBOUNCE_MS، MAX_WAIT_MS، class EditSession، browserTimers().
 * استفاده می‌شود در: features/tools/studio/builder/canvas.ts، frontend/tests/site-autosave.test.ts.
 */

/**
 * «ذخیرهٔ حینِ نوشتن»: هر بار که کاربر روی بوم تایپ می‌کند، بعد از ۶۰۰ میلی‌ثانیه مکث (و دست‌کم هر ۵ ثانیه، حتی اگر مکثی نباشد)
 * متنِ در حالِ نوشتن به سند می‌رسد، بی‌این‌که ویرایش تمام شود؛ پس بازکردنِ دوباره یا بستنِ زبانه چیزی را از دست نمی‌دهد.
 * زمان‌سنج تزریق می‌شود تا آزمون بی‌مرورگر بدود.
 */
export type Timers = {
  set: (fn: () => void, ms: number) => number;
  clear: (id: number) => void;
  now: () => number;
};

/**
 * ثابتِ عددی «DEBOUNCE_MS» = 600: debounce میلی‌ثانیه.
 */
export const DEBOUNCE_MS = 600;

/**
 * ثابتِ عددی «MAX_WAIT_MS» = 5000: میلی‌ثانیهٔ انتظارِ بیشینه.
 */
export const MAX_WAIT_MS = 5000;

/**
 * کلاس «EditSession»: نشستِ ویرایش.
 * متدها: input، fire، flushNow، cancel.
 */
export class EditSession {
  private timer: number | null = null;
  private firstAt = 0;

  /**
   * متدِ EditSession.constructor: constructor.
   * ورودی: flush: () => void، t: Timers، debounceMs?: number، maxWaitMs?: number.
   * خروجی: بدون مقدار.
   */
  constructor(
    private readonly flush: () => void,
    private readonly t: Timers,
    readonly debounceMs: number = DEBOUNCE_MS,
    readonly maxWaitMs: number = MAX_WAIT_MS,
  ) {}

  /** هر رویدادِ `input`. */
  input(): void {
    const now = this.t.now();
    if (this.firstAt === 0) this.firstAt = now;
    if (this.timer !== null) this.t.clear(this.timer);
    const left = Math.max(0, this.firstAt + this.maxWaitMs - now);
    this.timer = this.t.set(() => this.fire(), Math.min(this.debounceMs, left));
  }

  /**
   * متدِ EditSession.fire: fire.
   * خروجی: void.
   */
  private fire(): void {
    this.timer = null;
    this.firstAt = 0;
    this.flush();
  }

  /** همین حالا (مثلاً هنگامِ بستنِ زبانه). */
  flushNow(): void {
    this.cancel();
    this.flush();
  }

  /**
   * متدِ EditSession.cancel: لغو.
   * خروجی: void.
   */
  cancel(): void {
    if (this.timer !== null) this.t.clear(this.timer);
    this.timer = null;
    this.firstAt = 0;
  }

  /**
   * متدِ EditSession.pending: در انتظار.
   * خروجی: boolean.
   */
  get pending(): boolean {
    return this.timer !== null;
  }
}

/**
 * تابع «browserTimers»: timers مرورگر.
 * خروجی: Timers.
 * اثر جانبی: زمان‌بندی (setTimeout).
 */
export function browserTimers(): Timers {
  return {
    set: (fn, ms) => window.setTimeout(fn, ms),
    clear: (id) => window.clearTimeout(id),
    now: () => Date.now(),
  };
}
