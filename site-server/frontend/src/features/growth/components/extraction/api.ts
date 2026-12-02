/**
 * صف‌کردنِ کارِ استخراج برای چند لید و برچسب‌های فارسیِ دلیل‌ها/فیلدها.
 * نمادهای اصلی: startExtraction()، REASON_LABEL، FIELD_LABEL، PAGE_KIND_LABEL، ROBOTS_LABEL.
 * وابسته به: features/growth/api.ts، features/growth/types.ts.
 * استفاده می‌شود در: features/growth/components/extraction/ExtractionTab.tsx،
 * features/growth/pages/LeadsPage.tsx.
 */

import { g, problem } from "../../api";
import type { ExtractionJobDetail } from "../../types";

/** Queue a contact-extraction job for these leads. Throws a Persian message when the module is absent. */
export async function startExtraction(leadIds: number[], force = false): Promise<ExtractionJobDetail> {
  try {
    return await g.post<ExtractionJobDetail>("/extraction/jobs/", { lead_ids: leadIds, force });
  } catch (err) {
    const p = problem(err);
    if (p.status === 404) throw new Error("بخشِ استخراجِ اطلاعاتِ تماس در این نسخه هنوز فعال نیست.");
    throw new Error(p.message);
  }
}

/** The reason an extraction of a field was or was not applied. */
export const REASON_LABEL: Record<string, string> = {
  added: "اضافه شد",
  already_known: "از قبل داشتیم",
  fill_empty: "جای خالی پر شد",
  kept_existing: "مقدارِ فعلی نگه داشته شد",
  owned_by_other_lead: "مالِ لیدِ دیگری است",
  invalid: "نامعتبر بود",
};

/**
 * ثابت «FIELD_LABEL»: برچسبِ فیلد.
 * کلیدها: phone، email، instagram، telegram، whatsapp، eitaa، bale، rubika، linkedin، contact_form و
 * 5 مورد دیگر.
 */
export const FIELD_LABEL: Record<string, string> = {
  phone: "تلفن",
  email: "ایمیل",
  instagram: "اینستاگرام",
  telegram: "تلگرام",
  whatsapp: "واتساپ",
  eitaa: "ایتا",
  bale: "بله",
  rubika: "روبیکا",
  linkedin: "لینکدین",
  contact_form: "فرم تماس / تیکت",
  address: "نشانی",
  city: "شهر",
  business_name: "نام کسب‌وکار",
  description: "توضیحات",
  language: "زبان",
};

/**
 * ثابت «PAGE_KIND_LABEL»: برچسبِ نوعِ صفحه.
 * کلیدها: home، contact، about، support، guess، robots.
 */
export const PAGE_KIND_LABEL: Record<string, string> = {
  home: "صفحهٔ اصلی",
  contact: "تماس با ما",
  about: "دربارهٔ ما",
  support: "پشتیبانی / تیکت",
  guess: "مسیرِ حدسی",
  robots: "robots.txt",
};

/**
 * ثابت «ROBOTS_LABEL»: برچسبِ robots.
 * کلیدها: ok، none، disallow_all، unavailable، off.
 */
export const ROBOTS_LABEL: Record<string, string> = {
  ok: "robots.txt خوانده و رعایت شد",
  none: "سایت robots.txt ندارد",
  disallow_all: "robots.txt همه‌چیز را ممنوع کرده",
  unavailable: "robots.txt خوانده نشد؛ برای احتیاط رد شد",
  off: "—",
};
