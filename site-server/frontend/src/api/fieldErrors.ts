/**
 * خطاهای فرمِ سرور (`{"email": ["…"]}`) به یک جملهٔ فارسی با نامِ فارسیِ فیلد.
 * نمادهای اصلی: fieldErrorMessage().
 * استفاده می‌شود در: api/client.ts.
 */

const LABELS: Record<string, string> = {
  username: "نام کاربری",
  email: "ایمیل",
  password: "رمز عبور",
  first_name: "نام",
  name: "نام",
  business_type: "حوزه فعالیت",
  description: "توضیحات",
  target_audience: "مخاطب هدف",
  website: "نشانی سایت",
  phone: "تلفن",
  message: "پیام",
  subject: "موضوع",
  code: "کد",
  category: "دسته‌بندی",
  sku: "کد محصول",
  short_description: "توضیح کوتاه",
  brand: "برند",
  price: "قیمت",
  compare_at_price: "قیمت قبل از تخفیف",
  cost_price: "قیمت تمام‌شده",
  currency: "واحد پول",
  stock_quantity: "موجودی",
  tags: "برچسب‌ها",
  shipping_info: "اطلاعات ارسال",
  marketing_notes: "نکته‌های بازاریابی",
  parent: "دسته مادر",
  image: "تصویر",
  platforms: "شبکه‌ها",
};

/** اولین متنِ خطا در یک مقدارِ تو‌در‌تو (فهرست یا شیء). */
function firstText(value: unknown): string {
  if (typeof value === "string") return value;
  if (value && typeof value === "object") {
    for (const item of Object.values(value)) {
      const text = firstText(item);
      if (text) return text;
    }
  }
  return "";
}

/** جملهٔ خطا؛ نامِ فیلدِ ناشناخته (انگلیسی) هیچ‌وقت نشان داده نمی‌شود. */
export function fieldErrorMessage(data: unknown): string {
  if (!data || typeof data !== "object") return "";
  for (const [key, value] of Object.entries(data)) {
    const text = firstText(value);
    if (!text) continue;
    return LABELS[key] ? `${LABELS[key]}: ${text}` : text;
  }
  return "";
}
