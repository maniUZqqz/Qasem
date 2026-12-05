/**
 * لایهٔ APIِ بخشِ تجارت: درخواست‌های فروشگاهی (`/stores/<id>/trade/…`) و سراسری (`/trade/…`)، تبدیلِ خطای
 * سرور به «مشکل» (پیام + کد + دادهٔ کمکی + خطای هر فیلد)، دانلودِ فایلِ احرازشده و هوکِ `useLoad`.
 * نمادهای اصلی: tradePath()، get()، post()، patch()، del()، list()، problemOf()، downloadFile()،
 * openFile()، useLoad()، type Problem، type Rec.
 * وابسته به: api/client.ts (axios با توکن و تازه‌سازیِ خودکار).
 * استفاده می‌شود در: همهٔ فایل‌های features/trade.
 */

import axios from "axios";
import { useCallback, useEffect, useRef, useState } from "react";

import { api, errorMessage } from "../../api/client";

/** یک ردیفِ JSON از API (شکلِ دقیقش در docs/trade/API-fa.md است). */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type Rec = Record<string, any>;

/** پاسخِ فهرستیِ DRF. */
export type Page<T = Rec> = { count: number; results: T[] };

/**
 * مشکلِ فهمیده‌شده از پاسخِ خطا: `message` همیشه فارسی و قابلِ نمایش است؛ `code` و `data` از `error` در
 * پاسخ (مثلاً `requirements`، `in_use`)؛ `fields` خطای هر فیلد از DRF؛ `status` کدِ HTTP.
 */
export type Problem = {
  message: string;
  code?: string;
  data?: Rec;
  fields?: Record<string, string>;
  status?: number;
};

/** پیشوندِ API فروشگاهی: `/stores/<id>/trade`. */
export function tradePath(storeId: string | number): string {
  return `/stores/${storeId}/trade`;
}

/**
 * خطای axios را به `Problem` تبدیل می‌کند: پیامِ فارسیِ `detail`/`error.message`، کدِ منطقی، و اگر سرور
 * خطای فیلد داده بود (`{"title": ["…"]}`) همان را در `fields` نگه می‌دارد.
 */
export function problemOf(err: unknown): Problem {
  if (axios.isAxiosError(err)) {
    const data = err.response?.data as Rec | undefined;
    const out: Problem = { message: errorMessage(err), status: err.response?.status };
    if (data && typeof data === "object") {
      const e = data.error as Rec | undefined;
      if (e && typeof e === "object") {
        if (typeof e.code === "string") out.code = e.code;
        if (e.data && typeof e.data === "object") out.data = e.data as Rec;
      }
      const fields: Record<string, string> = {};
      for (const [k, v] of Object.entries(data)) {
        if (k === "detail" || k === "error") continue;
        const first = Array.isArray(v) ? v[0] : typeof v === "string" ? v : null;
        if (typeof first === "string" && first) fields[k] = first;
      }
      if (Object.keys(fields).length) {
        out.fields = fields;
        if (!data.detail && !e) out.message = Object.values(fields)[0];
      }
    }
    if (err.response?.status === 403) out.message = "شما اجازهٔ این کار را در این فروشگاه ندارید.";
    return out;
  }
  return { message: errorMessage(err) };
}

/** GET و برگرداندنِ بدنه. `params` به‌صورتِ query می‌رود (مقدارِ خالی/undefined حذف می‌شود). */
export async function get<T = Rec>(url: string, params?: Record<string, unknown>): Promise<T> {
  const clean: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(params ?? {})) if (v !== undefined && v !== null && v !== "") clean[k] = v;
  const { data } = await api.get<T>(url, { params: clean });
  return data;
}

/** POST با بدنهٔ JSON (یا FormData برای آپلود). */
export async function post<T = Rec>(url: string, body?: unknown): Promise<T> {
  const { data } = await api.post<T>(url, body ?? {});
  return data;
}

/** PATCH با بدنهٔ JSON. */
export async function patch<T = Rec>(url: string, body: unknown): Promise<T> {
  const { data } = await api.patch<T>(url, body);
  return data;
}

/** DELETE. */
export async function del(url: string): Promise<void> {
  await api.delete(url);
}

/** GET یک فهرستِ صفحه‌بندی‌شده و برگرداندنِ `results` (حداکثر ۵۰۰ ردیف). */
export async function list<T = Rec>(url: string, params?: Record<string, unknown>): Promise<T[]> {
  const data = await get<Page<T> | T[]>(url, { limit: 500, ...(params ?? {}) });
  return Array.isArray(data) ? data : data.results ?? [];
}

/**
 * فایلِ احرازشده (PDF، اکسل، سندِ آپلودی) را با توکنِ کاربر می‌گیرد و در مرورگر ذخیره می‌کند
 * (لینکِ ساده نمی‌شود، چون هدرِ Authorization می‌خواهد). اثر جانبی: ساختنِ یک `<a>` موقت.
 */
export async function downloadFile(url: string, filename: string, params?: Record<string, unknown>): Promise<void> {
  const res = await api.get<Blob>(url, { params, responseType: "blob" });
  const blobUrl = URL.createObjectURL(res.data);
  const a = document.createElement("a");
  a.href = blobUrl;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(blobUrl), 60000);
}

/** فایلِ احرازشده (معمولاً PDF) را در تبِ تازه باز می‌کند. */
export async function openFile(url: string, params?: Record<string, unknown>): Promise<void> {
  const res = await api.get<Blob>(url, { params, responseType: "blob" });
  const blobUrl = URL.createObjectURL(res.data);
  window.open(blobUrl, "_blank", "noopener");
  window.setTimeout(() => URL.revokeObjectURL(blobUrl), 120000);
}

/**
 * هوکِ بارگیری: `loader` را هنگامِ ساخته‌شدن و با تغییرِ `deps` اجرا می‌کند و `{data, error, loading, reload}`
 * می‌دهد. درخواستِ کهنه (وقتی deps عوض شده) نادیده گرفته می‌شود. `reload()` بدونِ چشمک‌زدنِ صفحه دوباره می‌خواند.
 */
export function useLoad<T>(loader: () => Promise<T>, deps: unknown[]): {
  data: T | null;
  error: Problem | null;
  loading: boolean;
  reload: () => void;
  setData: (v: T | null) => void;
} {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<Problem | null>(null);
  const [loading, setLoading] = useState(true);
  const [tick, setTick] = useState(0);
  const seq = useRef(0);
  const reload = useCallback(() => setTick((t) => t + 1), []);

  useEffect(() => {
    const mine = ++seq.current;
    setLoading(true);
    loader()
      .then((d) => {
        if (mine === seq.current) {
          setData(d);
          setError(null);
        }
      })
      .catch((e) => {
        if (mine === seq.current) setError(problemOf(e));
      })
      .finally(() => {
        if (mine === seq.current) setLoading(false);
      });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);

  return { data, error, loading, reload, setData };
}
