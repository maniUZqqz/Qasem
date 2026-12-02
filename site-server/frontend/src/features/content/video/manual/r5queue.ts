/**
 * صفِ چندخروجی (ریلز، یوتیوب، تلگرام …) و قالب‌ها.
 * نمادهای اصلی: type QState، type QItem، type Choice، type SendResult، FORMAT_CHOICES،
 * choicesFrom()، groupChoices()، makeQueue()، ….
 * استفاده می‌شود در: features/content/video/registry/r5-queuepanel.tsx،
 * frontend/tests/video-r5-queue.test.ts.
 */

/**
 * صفِ چندخروجی: چند خروجی (ریلز، یوتیوب، تلگرام، GIF، فقط صدا…) را یک‌جا انتخاب می‌کنید و یکی‌یکی به صفِ رندرِ سرور می‌روند.
 * سرور هم‌زمان حداکثر ۳ رندر را در صف می‌پذیرد؛ این‌جا هر خروجی تا جا باز شود منتظر می‌ماند و خطای یکی بقیه را نمی‌ایستاند.
 * منطقِ خالص (بدونِ React)؛ آزمون: tests/video-r5-queue.test.ts.
 */
export type QState = "wait" | "sending" | "sent" | "failed" | "cancelled";

/**
 * نوع داده «QItem».
 * فیلدها (5): key، title، override، state، message?.
 */
export type QItem = { key: string; title: string; override: Record<string, unknown>; state: QState; message?: string };

/**
 * نوع داده «Choice».
 * فیلدها (4): key، title، group، override.
 */
export type Choice = { key: string; title: string; group: string; override: Record<string, unknown> };

/**
 * نوع «SendResult» = { ok: true } | { ok: false; full?: boolean; message: string }.
 */
export type SendResult = { ok: true } | { ok: false; full?: boolean; message: string };

/**
 * ثابت «FORMAT_CHOICES»: قالب‌بندیِ گزینه — آرایه با 3 عنصر.
 */
export const FORMAT_CHOICES: Choice[] = [
  { key: "fmt:gif", title: "GIF متحرک", group: "خروجی‌های ویژه", override: { format: "gif" } },
  { key: "fmt:audio", title: "فقط صدا (M4A)", group: "خروجی‌های ویژه", override: { format: "audio" } },
  { key: "fmt:frame", title: "عکسِ فریمِ سرِ پخش (JPG)", group: "خروجی‌های ویژه", override: { format: "frame" } },
];

/** پریست‌های کاتالوگِ سرور + خروجی‌های ویژه، گروه‌بندی‌شده */
export function choicesFrom(presets: { key: string; title: string; group: string }[]): Choice[] {
  return [...presets.map((p) => ({ key: `preset:${p.key}`, title: p.title, group: p.group, override: { preset: p.key, format: "mp4" } })), ...FORMAT_CHOICES];
}

/**
 * تابع «groupChoices»: گزینهٔ گروه.
 * ورودی: choices: Choice[].
 * خروجی: { group: string; items: Choice[] }[].
 */
export function groupChoices(choices: Choice[]): { group: string; items: Choice[] }[] {
  const out: { group: string; items: Choice[] }[] = [];
  for (const c of choices) {
    let g = out.find((x) => x.group === c.group);
    if (!g) out.push((g = { group: c.group, items: [] }));
    g.items.push(c);
  }
  return out;
}

/**
 * تابع «makeQueue»: ساختنِ صف.
 * ورودی: choices: Choice[]، keys: string[]، playhead = 0.
 * خروجی: QItem[].
 */
export function makeQueue(choices: Choice[], keys: string[], playhead = 0): QItem[] {
  return keys.flatMap((k) => {
    const c = choices.find((x) => x.key === k);
    if (!c) return [];
    const override = c.override.format === "frame" ? { ...c.override, frame_t: Math.max(0, Math.round(playhead * 100) / 100) } : { ...c.override };
    return [{ key: c.key, title: c.title, override, state: "wait" as QState }];
  });
}

/**
 * ثابتِ عددی «WAIT_MS» = 6000: انتظار برایِ میلی‌ثانیه.
 */
export const WAIT_MS = 6000;

/**
 * ثابتِ عددی «MAX_WAITS» = 100: waits بیشینه.
 */
export const MAX_WAITS = 100;                // ≈ ۱۰ دقیقه برای هر خروجی

/**
 * خروجی‌ها را به ترتیب می‌فرستد. `send` یک درخواستِ رندر است؛ اگر صفِ سرور پر باشد (full) صبر و دوباره تلاش می‌کند.
 * `cancelled()` که درست شد، خروجی‌های نرسیده «لغو» می‌شوند (آنچه فرستاده شده در صفِ سرور می‌ماند).
 */
export async function runQueue(
  items: QItem[], send: (override: Record<string, unknown>) => Promise<SendResult>,
  o: { wait?: (ms: number) => Promise<void>; onChange?: (items: QItem[]) => void; cancelled?: () => boolean } = {},
): Promise<QItem[]> {
  const wait = o.wait ?? ((ms: number) => new Promise<void>((r) => setTimeout(r, ms)));
  const list = items.map((i) => ({ ...i }));
  /**
   * تابع «emit»: انتشار.
   * خروجی: نتیجهٔ o.onChange().
   */
  const emit = () => o.onChange?.(list.map((i) => ({ ...i })));
  for (const it of list) {
    if (it.state !== "wait") continue;
    let waits = 0;
    for (;;) {
      if (o.cancelled?.()) { it.state = "cancelled"; it.message = "لغو شد"; emit(); break; }
      it.state = "sending"; it.message = waits ? "منتظرِ جا در صفِ رندر…" : undefined; emit();
      let r: SendResult;
      try {
        r = await send(it.override);
      } catch (e) {
        r = { ok: false, message: e instanceof Error ? e.message : "خطای ناشناخته" };
      }
      if (r.ok) { it.state = "sent"; it.message = "در صفِ رندر"; emit(); break; }
      if (r.full && waits < MAX_WAITS) { waits++; emit(); await wait(WAIT_MS); continue; }
      it.state = "failed"; it.message = r.full ? "صفِ رندر مدتِ زیادی پر ماند؛ بعداً دوباره بفرستید." : r.message; emit();
      break;
    }
  }
  for (const it of list) if (it.state === "wait") { it.state = "cancelled"; it.message = "لغو شد"; }
  emit();
  return list;
}

/**
 * تابع «queueSummary»: صف‌گذاریِ خلاصه.
 * ورودی: items: QItem[].
 * خروجی: string.
 */
export const queueSummary = (items: QItem[]): string => {
  /**
   * تابع «n»: n.
   * ورودی: s: QState.
   * خروجی: مقدارِ items.filter((i) => i.state =….
   */
  const n = (s: QState) => items.filter((i) => i.state === s).length;
  const parts = [`${n("sent")} فرستاده شد`, n("failed") ? `${n("failed")} ناموفق` : "", n("cancelled") ? `${n("cancelled")} لغو` : "", n("wait") + n("sending") ? `${n("wait") + n("sending")} در انتظار` : ""];
  return parts.filter(Boolean).join(" · ");
};
