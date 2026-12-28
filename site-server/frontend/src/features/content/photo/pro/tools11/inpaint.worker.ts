/** پرکردن/جابه‌جایی در رشتهٔ جدا تا صفحه هنگامِ محاسبه گیر نکند */
import { runEdit, type EditJob } from "./jobs";

const ctx = self as unknown as { onmessage: ((e: MessageEvent<EditJob>) => void) | null; postMessage: (m: unknown) => void };
ctx.onmessage = (e) => {
  try {
    ctx.postMessage({ ok: runEdit(e.data) });
  } catch (err) {
    ctx.postMessage({ error: err instanceof Error ? err.message : String(err) });
  }
};
