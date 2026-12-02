/**
 * تنظیماتِ فروشگاه برای ادیتور و برند (`/settings/`).
 * نمادهای اصلی: type Brand، type AiCost، type SmartOffline، type MattingModelId، type StoreSettings،
 * emptyBrand()، POSITION_FA، settingsApi، ….
 * وابسته به: api/client.ts، features/content/photo/api.ts.
 * استفاده می‌شود در: features/content/photo/designer/BatchPanel.tsx،
 * features/content/photo/designer/BrandForm.tsx، features/content/photo/designer/DesignerPanel.tsx،
 * features/content/photo/designer/EditorSettings.tsx و 2 فایل دیگر.
 */

import { api } from "../../../../api/client";
import type { Edit } from "../api";

/** تنظیماتِ فروشگاه (پیش‌فرضِ هوش مصنوعی + سبکِ برند) و طراحیِ گروهی — backend/apps/photoedit/brand.py و batch.py */

export type Brand = {
  colors: string[];
  heading_font: string;
  body_font: string;
  logo: { mode: "store" | "asset" | "none"; asset: number | null; position: string; size: number };
  tone: string;
};

/**
 * نوع داده «AiCost».
 * فیلدها (5): variants، fast، normal، best، batch_per_photo.
 */
export type AiCost = { variants: number; fast: number; normal: number; best: number; batch_per_photo: number };

/**
 * نوع «SmartOffline»: یکی از "ask"، "site"، "queue".
 */
export type SmartOffline = "ask" | "site" | "queue";

/**
 * نوع «MattingModelId»: یکی از "rvm"، "u2netp"، "isnet"، "birefnet-lite".
 */
export type MattingModelId = "rvm" | "u2netp" | "isnet" | "birefnet-lite";

/**
 * نوع داده «StoreSettings».
 * فیلدها (7): ai_assist، brand، brand_set، ai_cost، positions، smart_offline، matting_model.
 */
export type StoreSettings = {
  ai_assist: boolean; brand: Brand; brand_set: boolean; ai_cost: AiCost; positions: string[];
  /** «ویرایش با دستور» وقتی سرورِ پردازش خاموش است: ask = هر بار بپرس */
  smart_offline: SmartOffline;
  matting_model: MattingModelId;
};

/**
 * تابع «emptyBrand»: برندِ خالی.
 * خروجی: Brand.
 */
export const emptyBrand = (): Brand => ({ colors: [], heading_font: "", body_font: "", logo: { mode: "store", asset: null, position: "", size: 0 }, tone: "" });

/**
 * ثابت «POSITION_FA»: position فارسی.
 * کلیدها: tl، tr، bl، br، bottom_center، top_center.
 */
export const POSITION_FA: Record<string, string> = {
  tl: "بالا، چپ",
  tr: "بالا، راست",
  bl: "پایین، چپ",
  br: "پایین، راست",
  bottom_center: "پایین، وسط",
  top_center: "بالا، وسط",
};

/**
 * تابع «base»: پایه.
 * ورودی: store: string.
 * خروجی: string.
 */
const base = (store: string) => `/stores/${store}/photo-editor`;

/**
 * ثابت «settingsApi»: API تنظیمات.
 * کلیدها: get، put.
 */
export const settingsApi = {
  /**
   * متدِ شیء «settingsApi.get»: دریافت.
   * ورودی: store: string.
   * خروجی: نتیجهٔ api.get<StoreSettings>(`${bas…().
   * اثر جانبی: فراخوانی GET {…}/settings/.
   */
  get: (store: string) => api.get<StoreSettings>(`${base(store)}/settings/`).then((r) => r.data),
  /**
   * متدِ شیء «settingsApi.put»: put.
   * ورودی: store: string، body: { ai_assist?: boolean; brand?: Br….
   * خروجی: نتیجهٔ api.put<StoreSettings>(`${bas…().
   * اثر جانبی: فراخوانی PUT {…}/settings/.
   */
  put: (store: string, body: { ai_assist?: boolean; brand?: Brand; smart_offline?: SmartOffline; matting_model?: MattingModelId }) => api.put<StoreSettings>(`${base(store)}/settings/`, body).then((r) => r.data),
};

export type BatchItem = {
  asset: { id: number; title: string; thumb: string };
  design: null | { id: number; state: "QUEUED" | "RUNNING" | "READY" | "FAILED"; message: string; error: string; preview: string; score: number | null; issues: string[]; needs: boolean };
};

/**
 * نوع داده «Batch».
 * فیلدها (14): id، title، state، progress، done، total، message، error، recipe، prompt، format،
 * options و 2 مورد دیگر.
 */
export type Batch = {
  id: number;
  title: string;
  state: "QUEUED" | "RUNNING" | "READY" | "FAILED" | "CANCELLED";
  progress: number;
  done: number;
  total: number;
  message: string;
  error: string;
  recipe: string;
  prompt: string;
  format: string;
  options: { use_ai?: boolean; use_brand?: boolean };
  created: string;
  items: BatchItem[];
};

/**
 * نوع داده «BatchRow».
 * فیلدها (8): id، title، state، progress، done، total، message، created.
 */
export type BatchRow = { id: number; title: string; state: Batch["state"]; progress: number; done: number; total: number; message: string; created: string };

/**
 * نوع داده «BatchInput».
 * فیلدها (9): assets، prompt، recipe، format، mood، copy، use_ai، use_brand، brand?.
 */
export type BatchInput = {
  assets: number[];
  prompt: string;
  recipe: string;
  format: string;
  mood: string;
  copy: Record<string, string>;
  use_ai: boolean;
  use_brand: boolean;
  brand?: Partial<Brand>;
};

/**
 * ثابت «batchApi»: API دسته.
 * کلیدها: list، create، get، cancel، remove، download، apply.
 */
export const batchApi = {
  /**
   * متدِ شیء «batchApi.list»: فهرست.
   * ورودی: store: string.
   * خروجی: نتیجهٔ api.get<{ batches: BatchRow[]…().
   * اثر جانبی: فراخوانی GET {…}/designer/batches/.
   */
  list: (store: string) => api.get<{ batches: BatchRow[] }>(`${base(store)}/designer/batches/`).then((r) => r.data.batches),
  /**
   * متدِ شیء «batchApi.create»: ساختن.
   * ورودی: store: string، body: BatchInput.
   * خروجی: نتیجهٔ api.post<{ batch: Batch }>(`$…().
   * اثر جانبی: فراخوانی POST {…}/designer/batches/.
   */
  create: (store: string, body: BatchInput) => api.post<{ batch: Batch }>(`${base(store)}/designer/batches/`, body).then((r) => r.data.batch),
  /**
   * متدِ شیء «batchApi.get»: دریافت.
   * ورودی: store: string، id: number.
   * خروجی: نتیجهٔ api.get<{ batch: Batch }>(`${…().
   * اثر جانبی: فراخوانی GET {…}/designer/batches/{…}/.
   */
  get: (store: string, id: number) => api.get<{ batch: Batch }>(`${base(store)}/designer/batches/${id}/`).then((r) => r.data.batch),
  /**
   * متدِ شیء «batchApi.cancel»: لغو.
   * ورودی: store: string، id: number.
   * خروجی: نتیجهٔ api.post<{ batch: Batch }>(`$…().
   * اثر جانبی: فراخوانی POST {…}/designer/batches/{…}/.
   */
  cancel: (store: string, id: number) => api.post<{ batch: Batch }>(`${base(store)}/designer/batches/${id}/`, { action: "cancel" }).then((r) => r.data.batch),
  /**
   * متدِ شیء «batchApi.remove»: حذف.
   * ورودی: store: string، id: number.
   * خروجی: نتیجهٔ api.delete().
   * اثر جانبی: فراخوانی DELETE {…}/designer/batches/{…}/.
   */
  remove: (store: string, id: number) => api.delete(`${base(store)}/designer/batches/${id}/`),
  /** zip ِ خروجیِ نهایی را می‌گیرد و دانلود می‌کند؛ assets = فقط همین عکس‌ها */
  async download(store: string, id: number, assets?: number[]): Promise<void> {
    const r = await api.get<Blob>(`${base(store)}/designer/batches/${id}/zip/`, { params: assets ? { assets: assets.join(",") } : undefined, responseType: "blob" });
    const url = URL.createObjectURL(r.data);
    const a = document.createElement("a");
    a.href = url;
    a.download = `batch-${id}.zip`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 4000);
  },
  /**
   * متدِ شیء «batchApi.apply»: اعمال.
   * ورودی: store: string، designId: number.
   * خروجی: نتیجهٔ api.post<{ project: number; e…().
   * اثر جانبی: فراخوانی POST {…}/designer/designs/{…}/apply/.
   */
  apply: (store: string, designId: number) =>
    api.post<{ project: number; edit: Edit }>(`${base(store)}/designer/designs/${designId}/apply/`, { variant: 0 }).then((r) => r.data),
};

export type { Edit };
