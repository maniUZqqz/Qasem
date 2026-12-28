/**
 * وضعِ «تماسِ جاری» در راهنمای تماس: یادداشت، دکمه‌ها و نتیجه؛ نگه‌داری روی همین دستگاه و فرستادنِ دوباره پس از قطعِ اینترنت.
 * نمادهای اصلی: useCallDraft(storeId)، type Draft، newDraft().
 * وابسته به: api/client.ts.
 * استفاده می‌شود در: CallGuidePage.tsx.
 */

import { useCallback, useEffect, useRef, useState } from "react";

import { api } from "../../../api/client";

export type Tap = { key: string; title: string; answer: string; at: string };
export type Outcome = "" | "sale" | "followup" | "no" | "noanswer";
export type Draft = {
  key: string;
  startedAt: string;
  callUid?: string;
  number?: string;
  name?: string;
  customerId?: number;
  prospectId?: number;
  /** undefined = سرور از آخرین سفارش حدس بزند؛ 0 = بدونِ محصول */
  productId?: number;
  direction?: string;
  notes: string;
  outcome: Outcome;
  taps: Tap[];
  endedAt?: string;
  rev: number;
};

/** شناسهٔ تصادفی؛ روی http هم کار می‌کند (crypto.randomUUID فقط https است). */
function uuid(): string {
  return "10000000-1000-4000-8000-100000000000".replace(/[018]/g, (c) =>
    (Number(c) ^ (crypto.getRandomValues(new Uint8Array(1))[0] & (15 >> (Number(c) / 4)))).toString(16),
  );
}

/** تماسِ تازه. */
export function newDraft(patch: Partial<Draft> = {}): Draft {
  return { key: uuid(), startedAt: new Date().toISOString(), notes: "", outcome: "", taps: [], rev: 0, ...patch };
}

/** خواندن از حافظهٔ مرورگر؛ خراب یا بسته بود ⇒ مقدارِ پیش‌فرض. */
export function load<T>(name: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(name);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

/** نوشتن در حافظهٔ مرورگر؛ نشد هم صفحه کار می‌کند. */
export function save(name: string, value: unknown) {
  try {
    localStorage.setItem(name, JSON.stringify(value));
  } catch {
    /* پنجرهٔ خصوصی یا حافظهٔ پر */
  }
}

/** چیزی نوشته یا زده شده که باید نگه داشته شود؟ */
export const hasContent = (d: Draft) => !!(d.notes.trim() || d.taps.length || d.outcome || d.endedAt);

export function useCallDraft(storeId: string) {
  const [draft, setDraftState] = useState<Draft | null>(() => load<Draft | null>(`nm-call-draft-${storeId}`, null));
  const draftRef = useRef(draft);
  /** تماس‌هایی که هنوز به سرور نرسیده‌اند */
  const outbox = useRef<Record<string, Draft>>(load(`nm-call-outbox-${storeId}`, {}));
  const [pending, setPending] = useState(Object.keys(outbox.current).length);
  const [offline, setOffline] = useState(false);
  const busy = useRef(false);

  const persist = useCallback(() => {
    save(`nm-call-outbox-${storeId}`, outbox.current);
    setPending(Object.keys(outbox.current).length);
  }, [storeId]);

  const flush = useCallback(async () => {
    if (busy.current) return;
    busy.current = true;
    try {
      for (const d of Object.values(outbox.current)) {
        try {
          await api.put(`/stores/${storeId}/call-guide/sessions/${d.key}/`, {
            call_uid: d.callUid, number: d.number, name: d.name, customer_id: d.customerId, product_id: d.productId || undefined,
            started_at: d.startedAt, notes: d.notes, outcome: d.outcome, taps: d.taps, ended: !!d.endedAt,
          });
          if (outbox.current[d.key]?.rev === d.rev) delete outbox.current[d.key];
          setOffline(false);
        } catch (e) {
          const status = (e as { response?: { status?: number } }).response?.status;
          // دادهٔ ردشده دوباره فرستاده نمی‌شود؛ قطعی و خطای سرور می‌ماند برای بعد
          if (status === 400 || status === 403 || status === 404) delete outbox.current[d.key];
          else {
            setOffline(true);
            break;
          }
        }
        persist();
      }
    } finally {
      busy.current = false;
    }
  }, [storeId, persist]);

  const queue = useCallback(
    (d: Draft) => {
      outbox.current[d.key] = d;
      persist();
    },
    [persist],
  );

  const setDraft = useCallback(
    (next: Draft | null) => {
      draftRef.current = next;
      setDraftState(next);
      save(`nm-call-draft-${storeId}`, next);
    },
    [storeId],
  );

  /** تغییرِ تماسِ جاری؛ اگر محتوا دارد در صفِ ذخیره هم می‌رود. */
  const update = useCallback(
    (patch: Partial<Draft>) => {
      const cur = draftRef.current;
      if (!cur) return;
      const next = { ...cur, ...patch, rev: cur.rev + 1 };
      setDraft(next);
      if (hasContent(next)) queue(next);
    },
    [queue, setDraft],
  );

  useEffect(() => {
    const t = window.setTimeout(() => void flush(), 700);
    return () => window.clearTimeout(t);
  }, [draft, flush]);

  useEffect(() => {
    const t = window.setInterval(() => void flush(), 8000);
    const on = () => void flush();
    window.addEventListener("online", on);
    return () => {
      window.clearInterval(t);
      window.removeEventListener("online", on);
    };
  }, [flush]);

  return { draft, draftRef, setDraft, update, flush, pending, offline };
}
