/**
 * نوع‌ها و کمک‌تابع‌های مشترکِ صفحه‌های «راهنمای تماس».
 * نمادهای اصلی: type Line، type Sections، type AiState، SECTION_TITLES، when().
 * استفاده می‌شود در: CallGuidePage.tsx، GuideEditor.tsx، GuideReport.tsx.
 */

export type Line = {
  section: string;
  key: string;
  title: string;
  text: string;
  template: string;
  default: string;
  hint: string;
  source: "default" | "owner" | "ai";
  scope: "" | "store" | "product";
  custom: boolean;
  hidden: boolean;
  warnings: string[];
};
export type Sections = Record<"opening" | "question" | "benefit" | "objection" | "closing" | "next", Line[]>;
export type AiState = { state: "" | "working" | "queued" | "done" | "failed"; message: string };

export const SECTION_TITLES: Record<keyof Sections, string> = {
  opening: "شروعِ گفتگو",
  question: "پرسش‌هایی که بپرسید",
  benefit: "خوبی‌های محصول",
  objection: "وقتی مشتری می‌گوید…",
  closing: "بستنِ فروش",
  next: "قدمِ بعد و خداحافظی",
};

/** تاریخ و ساعتِ کوتاهِ فارسی. */
export function when(iso?: string | null): string {
  if (!iso) return "";
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "" : d.toLocaleString("fa-IR", { dateStyle: "short", timeStyle: "short" });
}
