/**
 * متنِ صفحهٔ قیمت‌گذاری.
 * نمادهای اصلی: COPY.
 * استفاده می‌شود در: app/[locale]/pricing/page.tsx.
 */

/**
 * Pricing page wording.
 *
 * Kept beside the page rather than in the global dictionary because none of it
 * is reused anywhere else, and a pricing table is mostly labels — putting them
 * in `dict.ts` would bury the shared strings under table headers.
 *
 * Numbers never appear here. Plan prices and quotas come from the backend, so
 * the site and the product can never disagree.
 */
export const COPY = {
  fa: {
    metaTitle: "قیمت‌ها",
    metaDesc:
      "پلن‌های ماهانه NMarketing با سهمیه‌ی شفاف ویدیو، تصویر و کپشن. دو هفته رایگان، بدون کارت بانکی.",
    eyebrow: "قیمت‌گذاری",
    title: "سهمیه‌ی شفاف، بدون هزینه‌ی پنهان",
    lead: "هر پلن مقدار مشخصی ویدیو، تصویر و کپشن در ماه دارد. مصرفتان را زنده می‌بینید.",
    crumb: "قیمت‌ها",
    recommended: "پیشنهاد ما",
    perMonth: "تومان / ماه",
    videoSeconds: (n: string) => `${n} ثانیه ویدیوی تبلیغاتی با صداگذاری`,
    images: (n: string) => `${n} تصویر — پوستر، عکس اینستاگرامی یا بهبود`,
    captions: (n: string) => `${n} کپشن با هشتگ و فراخوان به اقدام`,
    analysis: "تحلیل محصول و رقبا",
    salesAgent: "پشتیبان فروش ۲۴ ساعته",
    publishing: "انتشار در اینستاگرام از راه حساب نوین‌هاب شما",
    unlimitedProducts: "تعداد محصول نامحدود",
    upToProducts: (n: string) => `تا ${n} محصول`,
    cheaperThan: (amount: string) => `حدود ${amount} تومان ارزان‌تر از تیم داخلی (برآورد)`,
    allPlansStart: "همه‌ی پلن‌ها با ",
    twoWeeksFree: "دو هفته رایگان",
    allPlansEnd: " شروع می‌شوند — بدون کارت بانکی و بدون تمدید خودکار.",
    stale: " (قیمت‌ها از نسخه‌ی ذخیره‌شده — برای عدد دقیق تماس بگیرید.)",

    cmpEyebrow: "مقایسه‌ی پلن‌ها",
    cmpTitle: "چه چیزی در کدام پلن هست",
    monthlyQuota: "سهمیه‌ی ماهانه",
    rowVideo: "ثانیه ویدیو",
    rowImages: "تصویر",
    rowCaptions: "کپشن",
    rowProducts: "تعداد محصول",
    rowAgent: "پشتیبان فروش",
    rowPublishing: "انتشار در اینستاگرام (با حساب نوین‌هاب شما)",
    rowAnalysis: "تحلیل محصول و رقبا",
    unlimited: "نامحدود",

    vsEyebrow: "مقایسه",
    vsTitle: "در برابر ساختن یک تیم",
    vsLead: (amount: string) => `برآورد ما (تقریبی): یک تیم کوچک بازاریابی دست‌کم حدود ${amount} تومان در ماه هزینه دارد.`,
    colItem: "مورد",
    colTeam: "تیم داخلی",
    colAgency: "آژانس",
    colUs: "NMarketing",
    vsRows: {
      cost: "هزینه ماهانه",
      unclear: "نامشخص",
      from: (amount: string) => `از ${amount}`,
      firstOutput: "زمان تا اولین خروجی",
      weeks: "هفته‌ها",
      days: "روزها",
      // Captions are minutes; a rendered video is not. Saying "minutes" here
      // would be the same promise our own render figures already contradict.
      sameSession: "همان جلسه",
      expertise: "تخصص لازم شما",
      manageTeam: "مدیریت تیم",
      manageContract: "مدیریت قرارداد",
      none: "هیچ",
      control: "کنترل روی خروجی",
      full: "کامل",
      low: "کم",
      fullYours: "کامل — تأیید با شما",
      salesSupport: "پشتیبانی فروش",
      separateAdmin: "ادمین جدا",
      usuallyNot: "معمولاً نه",
      included: "شامل است",
      competitor: "تحلیل رقبا",
      manual: "دستی",
      sometimes: "گاهی",
      autoWeb: "خودکار از وب",
    },

    faqTitle: "سؤالات مربوط به قیمت",
    ctaTitle: "با دوره‌ی رایگان شروع کنید",
    ctaLead:
      "دو هفته، بدون کارت بانکی، بدون تمدید خودکار. اگر نتیجه نگرفتید هیچ هزینه‌ای نمی‌پردازید.",
  },

  en: {
    metaTitle: "Pricing",
    metaDesc:
      "Monthly plans with a clear quota of video, images and captions. Two weeks free, no card required.",
    eyebrow: "Pricing",
    title: "A clear quota, with nothing hidden",
    lead: "Each plan includes a set amount of video, images and captions per month. You watch usage live.",
    crumb: "Pricing",
    recommended: "Our pick",
    perMonth: "toman / month",
    videoSeconds: (n: string) => `${n} seconds of promotional video, with narration`,
    images: (n: string) => `${n} images — poster, social shot or clean-up`,
    captions: (n: string) => `${n} captions with hashtags and a call to action`,
    analysis: "Product and competitor analysis",
    salesAgent: "24-hour sales assistant",
    publishing: "Publish to Instagram through your Novinhub account",
    unlimitedProducts: "Unlimited products",
    upToProducts: (n: string) => `Up to ${n} products`,
    cheaperThan: (amount: string) => `about ${amount} toman less than an in-house team (estimate)`,
    allPlansStart: "Every plan starts with ",
    twoWeeksFree: "two weeks free",
    allPlansEnd: " — no card, and no automatic renewal.",
    stale: " (Prices from a cached copy — contact us for the exact figure.)",

    cmpEyebrow: "Plan comparison",
    cmpTitle: "What is in which plan",
    monthlyQuota: "Monthly quota",
    rowVideo: "Video seconds",
    rowImages: "Images",
    rowCaptions: "Captions",
    rowProducts: "Products",
    rowAgent: "Sales assistant",
    rowPublishing: "Instagram publishing (your Novinhub account)",
    rowAnalysis: "Product and competitor analysis",
    unlimited: "Unlimited",

    vsEyebrow: "Compared",
    vsTitle: "Against building a team",
    vsLead: (amount: string) => `Our rough estimate: a minimal marketing team costs about ${amount} toman a month.`,
    colItem: "Item",
    colTeam: "In-house team",
    colAgency: "Agency",
    colUs: "NMarketing",
    vsRows: {
      cost: "Monthly cost",
      unclear: "Unclear",
      from: (amount: string) => `from ${amount}`,
      firstOutput: "Time to first output",
      weeks: "Weeks",
      days: "Days",
      sameSession: "The same sitting",
      expertise: "Expertise you need",
      manageTeam: "Managing a team",
      manageContract: "Managing a contract",
      none: "None",
      control: "Control over output",
      full: "Full",
      low: "Low",
      fullYours: "Full — you approve",
      salesSupport: "Sales support",
      separateAdmin: "A separate person",
      usuallyNot: "Usually not",
      included: "Included",
      competitor: "Competitor analysis",
      manual: "Manual",
      sometimes: "Sometimes",
      autoWeb: "Automatic, from the web",
    },

    faqTitle: "Questions about pricing",
    ctaTitle: "Start with the free trial",
    ctaLead:
      "Two weeks, no card, no automatic renewal. If it brings you nothing, you pay nothing.",
  },
} as const;
