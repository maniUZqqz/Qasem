/**
 * زمینهٔ مشترکِ بخشِ تجارت: شناسهٔ فروشگاه، نقشِ کاربر (می‌تواند بنویسد؟)، دادهٔ مرجعِ سراسری
 * (ارز، اینکوترمز، کشور، کانتینر، فهرست‌های مقدار، قالبِ مرحله‌ها)، فهرست‌های کمکیِ فروشگاه
 * (طرف‌ها، کالاها، پرونده‌ها برای منوهای انتخاب) و فرمانِ بازکردنِ راهنما/تنظیمات.
 * نمادهای اصلی: TradeCtx، useTrade()، useRefs()، useLookup()، loadRefs()، type Refs، type Option.
 * وابسته به: features/trade/api.ts.
 * استفاده می‌شود در: TradeLayout.tsx و همهٔ صفحه‌های features/trade.
 */

import { createContext, useContext, useEffect, useState } from "react";

import { get, list, tradePath, type Rec } from "./api";

/** یک گزینهٔ منو. */
export type Option = { value: string | number; label: string };

/** دادهٔ مرجعِ سراسری که یک بار برای همهٔ صفحه‌ها خوانده می‌شود. */
export type Refs = {
  currencies: Rec[];
  incoterms: Rec[];
  countries: Rec[];
  containers: Rec[];
  /** هر کلید ⇒ فهرستِ `{value,label}` (از `GET /trade/ref/enums/`). */
  enums: Record<string, Option[]>;
  /** قالبِ مرحله‌ها: `{import:[…], export:[…]}` با کار و سندِ هر مرحله. */
  stages: { import: Rec[]; export: Rec[] };
  /** نوعِ سندها (`code`، `fa`، `en`، `help`). */
  docTypes: Rec[];
};

/** مقدارِ زمینه. */
export type TradeCtx = {
  storeId: string;
  /** نقشِ کاربر در فروشگاه (OWNER، ADMIN، VIEWER …) یا null تا خوانده شود. */
  role: string | null;
  /** مالک یا مدیر؛ بیننده فقط می‌خواند. */
  canWrite: boolean;
  /** پنجرهٔ راهنمای یک کلید را باز می‌کند (`learn/help`). */
  openHelp: (key: string) => void;
  /** پنجرهٔ تنظیماتِ اسناد و هشدارها. */
  openSettings: () => void;
  /** شمارنده‌ای که با هر تغییرِ مهم بالا می‌رود تا فهرست‌های کمکی دوباره خوانده شوند. */
  version: number;
  bump: () => void;
};

/** زمینه؛ فقط داخلِ `TradeLayout` مقدار دارد. */
export const TradeContext = createContext<TradeCtx | null>(null);

/** خواندنِ زمینه؛ بیرون از قابِ تجارت خطا می‌دهد. */
export function useTrade(): TradeCtx {
  const ctx = useContext(TradeContext);
  if (!ctx) throw new Error("useTrade must be used inside TradeLayout");
  return ctx;
}

let refsPromise: Promise<Refs> | null = null;

/** دادهٔ مرجعِ سراسری را (یک بار در هر نشست) می‌خواند و در حافظه نگه می‌دارد. */
export function loadRefs(): Promise<Refs> {
  if (!refsPromise) {
    refsPromise = (async () => {
      const [currencies, incoterms, countries, containers, enums, stages, docTypes] = await Promise.all([
        get<Rec[]>("/trade/ref/currencies/"),
        get<Rec[]>("/trade/ref/incoterms/"),
        get<Rec[]>("/trade/ref/countries/"),
        get<Rec[]>("/trade/ref/containers/"),
        get<Record<string, Option[]>>("/trade/ref/enums/"),
        get<{ import: Rec[]; export: Rec[] }>("/trade/ref/stages/"),
        get<Rec[]>("/trade/ref/doc-types/"),
      ]);
      return { currencies, incoterms, countries, containers, enums, stages, docTypes };
    })();
    refsPromise.catch(() => {
      refsPromise = null; // خطای شبکه: دفعهٔ بعد دوباره امتحان شود
    });
  }
  return refsPromise;
}

/** هوکِ دادهٔ مرجع: تا نرسیده `null`. */
export function useRefs(): Refs | null {
  const [refs, setRefs] = useState<Refs | null>(null);
  useEffect(() => {
    let alive = true;
    loadRefs().then((r) => alive && setRefs(r)).catch(() => undefined);
    return () => {
      alive = false;
    };
  }, []);
  return refs;
}

/** عنوانِ نمایشیِ یک ردیفِ کمکی برای منو. */
function labelOf(kind: "parties" | "products" | "deals", r: Rec): string {
  if (kind === "parties") return r.display_name || r.name_fa || r.name_en || `#${r.id}`;
  if (kind === "products") return r.name_fa || r.name_en || r.sku || `#${r.id}`;
  return `${r.number} — ${r.title}`;
}

/**
 * فهرستِ کمکیِ فروشگاه برای منوهای انتخاب (طرف‌ها، کالاها، پرونده‌ها). با تغییرِ `version` دوباره خوانده
 * می‌شود. `rows` ردیف‌های کاملِ API و `options` گزینه‌های آمادهٔ `Select`.
 */
export function useLookup(kind: "parties" | "products" | "deals", params?: Record<string, unknown>): { rows: Rec[]; options: Option[] } {
  const { storeId, version } = useTrade();
  const [rows, setRows] = useState<Rec[]>([]);
  const key = JSON.stringify(params ?? {});
  useEffect(() => {
    let alive = true;
    list<Rec>(`${tradePath(storeId)}/${kind}/`, params)
      .then((r) => alive && setRows(r))
      .catch(() => undefined);
    return () => {
      alive = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [storeId, kind, version, key]);
  return { rows, options: rows.map((r) => ({ value: r.id, label: labelOf(kind, r) })) };
}

/** گزینه‌های منوی ارز از دادهٔ مرجع: «USD — دلارِ آمریکا». */
export function currencyOptions(refs: Refs | null): Option[] {
  return (refs?.currencies ?? []).map((c) => ({ value: c.id, label: `${c.code} — ${c.name_fa}` }));
}

/** گزینه‌های منوی اینکوترمز: «FOB — تحویل روی کشتی …». */
export function incotermOptions(refs: Refs | null): Option[] {
  return (refs?.incoterms ?? []).map((i) => ({ value: i.id, label: `${i.code} — ${i.name_fa}` }));
}

/** گزینه‌های منوی کشور: «عراق (IQ)». */
export function countryOptions(refs: Refs | null): Option[] {
  return (refs?.countries ?? []).map((c) => ({ value: c.id, label: `${c.name_fa} (${c.iso2})` }));
}

/** نامِ فارسیِ یک مقدارِ enum (مثلاً وضعیتِ پرونده) از فهرستِ مقدارها. */
export function enumLabel(refs: Refs | null, name: string, value: string | null | undefined): string {
  if (!value) return "";
  return refs?.enums?.[name]?.find((o) => o.value === value)?.label ?? String(value);
}
