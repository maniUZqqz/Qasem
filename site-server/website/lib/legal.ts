/**
 * Legal pages.
 *
 * The rule followed here: describe only behaviour that exists in the code
 * today. Where the product sends data outside our servers, say so plainly
 * rather than claiming a blanket "everything stays local".
 * The internal note about legal review lives in docs/legal-notes.md, not on
 * the public pages.
 */

import type { Locale } from "./i18n";

/**
 * نوع داده «LegalDoc».
 * فیلدها (5): slug، title، description، updated، sections.
 */
export type LegalDoc = {
  slug: string;
  title: string;
  description: string;
  updated: string;
  sections: { heading: string; body: string[] }[];
};

const UPDATED = "۱۴۰۵/۰۶/۲۱";
/** تاریخِ آخرین بازنویسیِ متن‌هایی که بعد از راه‌افتادنِ دستگاهِ پردازش عوض شدند. */
const REVISED = "۱۴۰۵/۱۰/۰۸";

const fa: LegalDoc[] = [
  {
    slug: "privacy-policy",
    title: "سیاست حریم خصوصی",
    description: "چه داده‌ای جمع می‌کنیم، کجا پردازش می‌شود و چه کسی به آن دسترسی دارد.",
    updated: REVISED,
    sections: [
      {
        heading: "چه داده‌ای جمع می‌کنیم",
        body: [
          "اطلاعات حساب: نام کاربری، ایمیل و رمز عبور (رمز به شکل درهم‌ریخته ذخیره می‌شود، نه خام).",
          "اطلاعات فروشگاه: نام برند، لحن، سیاست‌ها و اطلاعات پرداختی که خودتان وارد می‌کنید.",
          "کاتالوگ محصول: عنوان، قیمت، موجودی، مشخصات و عکس‌هایی که آپلود می‌کنید.",
          "محتوای تولیدشده: پوستر، عکس، ویدیو، کپشن و سناریوهایی که سیستم می‌سازد.",
          "گفتگوها: پیام‌های مشتریان شما با ایجنت فروش و سفارش‌های ثبت‌شده.",
        ],
      },
      {
        heading: "کجا پردازش می‌شود",
        body: [
          "پردازش، از جمله ساخت عکس و ویدیو و صدای گوینده، روی سرورها و دستگاه‌های پردازش خودمان انجام می‌شود.",
          "استثناهایی که باید بدانید: اگر دستگاه پردازشِ صدا در دسترس نباشد و تنظیم فروشگاه شما اجازه بدهد، متن گوینده ممکن است برای ساخته‌شدن صدا به سرویس مایکروسافت فرستاده شود؛ و تحلیل رقبا به سایت‌های عمومی مثل دیجی‌کالا و ترب و موتور جستجو وصل می‌شود.",
          "اگر انتشار یا پیام‌رسانی را وصل کنید، همان محتوا و پیام‌ها برای رسیدن به مقصد به آن سرویس (مثلاً نوین‌هاب یا تلگرام) فرستاده می‌شود.",
          "اگر تنظیمات فروشگاه شما روی استفاده از سرویس هوش مصنوعی بیرونی باشد، متن ارسالی به آن سرویس می‌رود. این تنظیم در پنل، صفحه‌ی فروشگاه، قابل مشاهده و تغییر است و سه حالت دارد: «فقط لوکال»، «فقط سرویس‌های تأییدشده»، و «ترکیبی».",
          "در حالت «فقط لوکال» برای ساختن محتوا هیچ داده‌ای به سرویس هوش مصنوعی یا صداسازیِ بیرونی فرستاده نمی‌شود. اگر دستگاه پردازش خودمان در دسترس نباشد، کار با پیام روشن متوقف می‌شود.",
          "پیام‌های خصوصی مشتریان شما به‌طور پیش‌فرض به هیچ سرویس بیرونی فرستاده نمی‌شوند، حتی در حالت «ترکیبی». این کار فقط با اجازه‌ی صریح خود شما انجام می‌شود.",
        ],
      },
      {
        heading: "آمار بازدید",
        body: [
          "برای اینکه بدانیم کدام صفحه‌ها کار می‌کنند، بازدید صفحه و کلیک روی دکمه‌ها را ثبت می‌کنیم.",
          "این آمار روی سرور خودمان می‌ماند — نه گوگل آنالیتیکس و نه هیچ سرویس شخص ثالثی.",
          "چیزی که ثبت می‌شود: نشانی صفحه و زبان؛ صفحه‌ای که شما را آورده (منبع بازدید و پارامترهای UTM)؛ کلیک و میزان اسکرول؛ سرعت بارگذاری و خطاهای صفحه؛ نوع دستگاه و مرورگر؛ و محل تقریبی شما (کشور و شهر) که از نشانی IP برآورد می‌شود. خودِ IP نگه داشته نمی‌شود؛ فقط یک درهمِ نمک‌دار (هش) و پیشوند شبکه (/24) ذخیره می‌شود.",
          "برای دنبال‌کردنِ صفحه‌هایی که در همین بازدید می‌بینید، یک شناسه‌ی تصادفیِ کوتاه‌عمر در حافظهٔ نشستِ مرورگر (sessionStorage، کلید upmarket.sid) نگه داشته می‌شود؛ این یکی با بستنِ تب پاک می‌شود.",
          "برای اینکه بدانیم یک بازدیدکننده چند بار برمی‌گردد، یک شناسه‌ی تصادفی در مرورگر شما ذخیره می‌شود: کوکی nmi_v (با کوکی خواندنیِ همراهش nmi_vj و یک نسخه در localStorage به نام nmi_vid) تا حدود دو سال، و کوکی نشست nmi_s که پس از ۳۰ دقیقه بی‌فعالیتی تمام می‌شود. این شناسه با پاک‌کردن کوکی‌ها و حافظه‌ی مرورگر از بین می‌رود.",
          "اگر وارد حساب خود شده باشید، بازدیدها به همان حساب وصل می‌شود تا مسیر ثبت‌نام و پرداخت قابل پیگیری باشد؛ اگر وارد نشده باشید، شناسه به نام، ایمیل یا تلفن شما وصل نیست.",
          "این شناسه فقط روی همین سایت و سرورهای ما کار می‌کند؛ برای دنبال‌کردن شما در سایت‌های دیگر یا فروش به تبلیغ‌دهندگان استفاده نمی‌شود.",
          "نگه‌داری: رویدادهای خام حدود ۹۰ روز و خلاصه‌ی نشست‌ها تا حدود دو سال. ضبط نشست (بازپخش) پیش‌فرض خاموش است و فقط اگر مدیر سایت روشنش کند کار می‌کند؛ در آن حالت ورودی‌های فرم و رمزها پوشانده می‌شوند و ضبط‌ها ۱۴ روز می‌مانند.",
        ],
      },
      {
        heading: "چه کاری با داده نمی‌کنیم",
        body: [
          "داده‌ی شما را به کسی نمی‌فروشیم.",
          "کاتالوگ یا گفتگوهای شما را برای آموزش مدل در اختیار دیگران نمی‌گذاریم.",
          "به محتوای فروشگاه شما جز برای رفع اشکالی که خودتان گزارش کرده‌اید سر نمی‌زنیم.",
        ],
      },
      {
        heading: "نگه‌داری و حذف",
        body: [
          "تا وقتی حساب فعال است، داده نگه داشته می‌شود.",
          "درخواست بستن حساب را از صفحه‌ی «حساب من» در پنل ثبت می‌کنید. حذف خودکار نیست: تیم پشتیبانی پس از هماهنگی با شما، داده‌ی فروشگاه و محتوای تولیدشده را پاک می‌کند.",
          "فاکتورها و سابقه‌ی پرداخت برای حسابرسی ممکن است نگه داشته شوند.",
          "نسخه‌های پشتیبان ممکن است تا مدتی پس از حذف باقی بمانند و بعد بازنویسی شوند.",
        ],
      },
      {
        heading: "حقوق شما",
        body: [
          "می‌توانید داده‌ی خود را ببینید، اصلاح کنید یا حذفش را بخواهید.",
          "نام، ایمیل و رمز را خودتان در صفحه‌ی «حساب من» عوض می‌کنید؛ برای بقیه، از بخش «پشتیبانی» پنل یا صفحه‌ی تماس به ما پیام بدهید.",
        ],
      },
    ],
  },
  {
    slug: "terms",
    title: "شرایط استفاده",
    description: "قواعد استفاده از NMarketing، مسئولیت‌ها و محدودیت‌ها.",
    updated: REVISED,
    sections: [
      {
        heading: "حساب کاربری",
        body: [
          "مسئولیت حفظ رمز عبور و فعالیت‌های انجام‌شده با حساب شما با خودتان است.",
          "اطلاعاتی که موقع ثبت‌نام می‌دهید باید درست باشد.",
        ],
      },
      {
        heading: "محتوای شما",
        body: [
          "عکس‌ها و اطلاعات محصولی که آپلود می‌کنید مال خودتان می‌ماند.",
          "با آپلود، به ما اجازه می‌دهید از آن‌ها برای ارائه‌ی سرویس استفاده کنیم — یعنی پردازش و تولید محتوا.",
          "باید حق استفاده از آنچه آپلود می‌کنید را داشته باشید.",
        ],
      },
      {
        heading: "محتوای تولیدشده",
        body: [
          "محتوایی که سیستم برای شما می‌سازد مال شماست و می‌توانید تجاری استفاده‌اش کنید.",
          "خروجی هوش مصنوعی ممکن است خطا داشته باشد. پیش از انتشار، بازبینی با شماست.",
          "هیچ محتوایی بدون تأیید شما منتشر نمی‌شود.",
        ],
      },
      {
        heading: "آنچه تضمین نمی‌کنیم",
        body: [
          "افزایش فروش یا نتیجه‌ی تبلیغاتی مشخص را تضمین نمی‌کنیم.",
          "در دسترس بودن دائمی سرویس را تضمین نمی‌کنیم؛ قطعی برای نگه‌داری یا خرابی ممکن است.",
          "دقت اطلاعات تحلیل رقبا به منابع عمومی وابسته است و ممکن است کهنه یا ناقص باشد.",
        ],
      },
      {
        heading: "پرداخت و اشتراک",
        body: [
          "قیمت‌ها در صفحه‌ی قیمت‌ها اعلام می‌شوند و از همان مرجعی خوانده می‌شوند که در محصول اعمال می‌شود.",
          "تغییر قیمت با اطلاع قبلی انجام می‌شود و روی دوره‌ی جاری اثر ندارد.",
        ],
      },
      {
        heading: "خاتمه",
        body: [
          "هر زمان می‌توانید از صفحه‌ی «حساب من» در پنل درخواست بستن حساب بدهید؛ تیم پشتیبانی آن را انجام می‌دهد.",
          "در صورت نقض «سیاست استفاده‌ی مجاز»، ممکن است دسترسی را محدود کنیم.",
        ],
      },
    ],
  },
  {
    slug: "refund-policy",
    title: "سیاست بازگشت وجه",
    description: "دوره‌ی آزمایشی، بازگشت اعتبار و شرایط لغو اشتراک.",
    updated: REVISED,
    sections: [
      {
        heading: "دوره‌ی آزمایشی",
        body: [
          "دو هفته رایگان، بدون نیاز به کارت بانکی.",
          "اگر در این دوره نتیجه نگرفتید، هیچ مبلغی پرداخت نمی‌کنید.",
        ],
      },
      {
        heading: "وقتی تولید شکست می‌خورد",
        body: [
          "اگر یک تولید به‌خاطر خطای سیستم انجام نشود، سهمیه یا اعتبار آن برمی‌گردد.",
          "اگر کنترل کیفیت خودکارِ ویدیو قطعه‌ای را رد کند، سهمیهٔ آن تلاش برمی‌گردد و قطعه، تا تعداد تلاشِ مشخصی، دوباره ساخته می‌شود.",
        ],
      },
      {
        heading: "لغو اشتراک",
        body: [
          "هیچ مبلغی خودبه‌خود از حساب بانکی شما برداشت نمی‌شود؛ اگر تمدید نکنید، اشتراک در پایان دوره تمام می‌شود.",
          "سرویس تا پایان دوره‌ای که بابتش پرداخت کرده‌اید فعال می‌ماند.",
        ],
      },
      {
        heading: "درخواست بازگشت وجه",
        body: [
          "اگر مشکلی پیش آمده که با موارد بالا حل نمی‌شود، از صفحه‌ی تماس به ما بگویید.",
          "هر درخواست جداگانه بررسی می‌شود.",
        ],
      },
    ],
  },
  {
    slug: "cookie-policy",
    title: "سیاست کوکی‌ها",
    description: "چه چیزی در مرورگر شما ذخیره می‌شود و چرا.",
    updated: "۱۴۰۵/۰۹/۱۵",
    sections: [
      {
        heading: "چه چیزی ذخیره می‌کنیم",
        body: [
          "انتخاب تم روشن یا تیره، تا دفعه‌ی بعد همان‌طور بماند.",
          "توکن ورود، تا با هر بار رفرش دوباره وارد نشوید.",
          "حافظهٔ نشست (sessionStorage، نه کوکی) با کلید upmarket.sid: شناسه‌ی تصادفیِ همین بازدید برای دنبال‌کردنِ مسیرِ صفحه‌ها؛ با بستنِ تب پاک می‌شود.",
          "کوکی nmi_v: یک شناسه‌ی تصادفی برای شناختن بازدیدکننده‌ی برگشتی، تا بفهمیم کدام صفحه‌ها و کمپین‌ها به ثبت‌نام می‌رسند. حدود دو سال می‌ماند. همراهش کوکی خواندنی nmi_vj و یک نسخه در localStorage (nmi_vid) هست تا اگر یکی پاک شد، شناسه از دست نرود.",
          "کوکی nmi_s: شناسه‌ی نشست؛ خودِ کوکی حدود دو ساعت می‌ماند و یک بازدید پس از ۳۰ دقیقه بی‌فعالیتی تمام می‌شود. کوکی nmi_js (حدود نیم ساعت): فقط می‌گوید اسکریپتِ آمار روی صفحه کار می‌کند. کوکی nmi_cl (حدود دو ساعت): به‌خاطر سپردنِ کمپینی که شما را آورده (در صورت وجود).",
          "اگر مرورگرتان کوکی و حافظه را نگه ندارد، سرور برای حداکثر نیم ساعت با یک هش برگشت‌ناپذیر از شبکهٔ آی‌پی، نوع مرورگر و زبان، بازدیدهای پشت‌سرهم را یکی حساب می‌کند. این هش فقط در حافظهٔ موقتِ سرور است و در پایگاه‌داده نمی‌ماند.",
          "این‌ها کوکی‌های خودِ ما هستند و فقط روی همین سایت و سرورهای ما کار می‌کنند. به نام یا ایمیل شما وصل نیستند، مگر وارد حساب خود شده باشید؛ آن‌وقت بازدیدها به همان حساب وصل می‌شود.",
        ],
      },
      {
        heading: "چه چیزی ذخیره نمی‌کنیم",
        body: [
          "کوکی تبلیغاتی شخص ثالث برای ردیابی شما در سایت‌های دیگر نمی‌گذاریم و شناسه را به کسی نمی‌فروشیم.",
          "رمز عبور و متنِ فیلدهای فرم در آمار ثبت نمی‌شود.",
        ],
      },
      {
        heading: "مدیریت",
        body: [
          "می‌توانید کوکی‌ها را از تنظیمات مرورگرتان پاک کنید.",
          "با پاک کردن توکن ورود، از حساب خارج می‌شوید.",
        ],
      },
    ],
  },
  {
    slug: "acceptable-use",
    title: "سیاست استفاده‌ی مجاز",
    description: "چه کارهایی با NMarketing نباید انجام شود.",
    updated: UPDATED,
    sections: [
      {
        heading: "آنچه مجاز نیست",
        body: [
          "ساخت محتوای گمراه‌کننده درباره‌ی محصولی که وجود ندارد یا مشخصاتش را ندارد.",
          "جا زدن خود به‌جای شخص یا برند دیگر.",
          "ساخت نظر یا رضایت مشتری جعلی.",
          "محتوای مجرمانه، توهین‌آمیز یا تحریک‌کننده.",
          "استفاده از عکس یا محتوایی که حق استفاده‌اش را ندارید.",
          "تلاش برای دور زدن محدودیت سهمیه یا اختلال در سرویس.",
        ],
      },
      {
        heading: "درباره‌ی ایجنت فروش",
        body: [
          "ایجنت قیمت و موجودی را فقط از کاتالوگ خودتان می‌گوید — عدد نمی‌سازد.",
          "تأیید دریافت وجه همیشه با انسان است و این قابل تغییر نیست.",
          "نباید ایجنت را طوری تنظیم کنید که اطلاعات نادرست به مشتری بدهد.",
        ],
      },
      {
        heading: "پیامد نقض",
        body: [
          "در صورت گزارش یا مشاهده‌ی نقض، ابتدا تذکر می‌دهیم.",
          "در موارد جدی یا تکراری، دسترسی محدود یا حساب بسته می‌شود.",
        ],
      },
    ],
  },
];

const en: LegalDoc[] = [
  {
    slug: "privacy-policy",
    title: "Privacy policy",
    description: "What we collect, where it is processed, and who can reach it.",
    updated: "2026-12-29",
    sections: [
      {
        heading: "What we collect",
        body: [
          "Account details: username, email and password (stored hashed, never in the clear).",
          "Shop details: brand name, tone of voice, policies and the payment information you enter.",
          "Product catalogue: titles, prices, stock, specifications and the photos you upload.",
          "Generated content: posters, images, video, captions and scripts the system produces.",
          "Conversations: messages between your customers and the sales agent, and the orders placed.",
        ],
      },
      {
        heading: "Where it is processed",
        body: [
          "Processing, including making images, video and narration voices, runs on our own servers and processing machines.",
          "Exceptions you should know about: if our voice processing machine is unavailable and your shop settings allow it, narration text may be sent to Microsoft text-to-speech; and competitor analysis reads public sites such as Digikala and Torob plus a search engine.",
          "If you connect publishing or messaging, that content is sent to the service concerned (for example Novinhub or Telegram) so it can be delivered.",
          "If your shop is configured to use an external AI service, the text sent for generation goes to that service. The setting is visible and changeable.",
        ],
      },
      {
        heading: "Visit statistics",
        body: [
          "To know which pages actually work, we record page views and clicks on buttons.",
          "These statistics stay on our own servers — not Google Analytics, and no third-party service.",
          "What is recorded: the page address and language; the page that sent you (referrer and UTM parameters); clicks and scroll depth; page speed and page errors; device and browser type; and your approximate location (country and city) estimated from the IP address. The IP address itself is not kept — only a salted hash and the network prefix (/24).",
          "To follow the pages of one visit, a short-lived random id is kept in the browser's session storage (sessionStorage, key upmarket.sid); this one disappears when you close the tab.",
          "To tell how often a visitor comes back, a random id is stored in your browser: the nmi_v cookie (plus a readable twin cookie nmi_vj and a copy in localStorage named nmi_vid) for about two years, and the nmi_s session cookie that ends after 30 minutes of inactivity. Clearing your cookies and browser storage removes the id.",
          "If you are signed in, visits are linked to that account so the path to signup and payment can be followed; if you are not signed in, the id is not tied to your name, email or phone.",
          "The id only works on this site and our own servers; it is not used to follow you on other sites or sold to advertisers.",
          "Retention: raw events about 90 days and session summaries about two years. Session recording (replay) is off by default and only runs if the site administrator turns it on; then form inputs and passwords are masked and recordings are kept for 14 days.",
        ],
      },
      {
        heading: "What we do not do",
        body: [
          "We do not sell your data.",
          "We do not hand your catalogue or conversations to anyone for model training.",
          "We do not look at your content except to fix a problem you reported.",
        ],
      },
      {
        heading: "Retention and deletion",
        body: [
          "Data is kept while the account is active.",
          "You file a request to close your account on the “My account” page of the panel. Nothing is deleted automatically: support agrees it with you and then removes the shop data and generated content.",
          "Invoices and payment history may be kept for bookkeeping.",
          "Backups may retain copies for a period after deletion before being overwritten.",
        ],
      },
      {
        heading: "Your rights",
        body: [
          "You can see your data, correct it, or ask for it to be deleted.",
          "You can change your name, email and password yourself on the “My account” page; for anything else, message us from the panel's Support page or the contact page.",
        ],
      },
    ],
  },
  {
    slug: "terms",
    title: "Terms of use",
    description: "The rules for using NMarketing, responsibilities and limits.",
    updated: "2026-12-29",
    sections: [
      {
        heading: "Your account",
        body: [
          "Keeping your password safe, and whatever is done with your account, is your responsibility.",
          "The information you give at sign-up must be accurate.",
        ],
      },
      {
        heading: "Your content",
        body: [
          "The photos and product information you upload stay yours.",
          "By uploading, you allow us to use them to provide the service: to process them and generate content.",
          "You must hold the rights to whatever you upload.",
        ],
      },
      {
        heading: "Generated content",
        body: [
          "Content the system makes for you is yours, and you may use it commercially.",
          "AI output can be wrong. Reviewing it before publishing is your call.",
          "Nothing is published without your approval.",
        ],
      },
      {
        heading: "What we do not guarantee",
        body: [
          "We do not guarantee increased sales or any particular advertising result.",
          "We do not guarantee uninterrupted availability; maintenance and faults happen.",
          "Competitor analysis depends on public sources and may be stale or incomplete.",
        ],
      },
      {
        heading: "Payment and subscription",
        body: [
          "Prices are shown on the pricing page and read from the same source the product enforces.",
          "Price changes are announced in advance and do not affect the current period.",
        ],
      },
      {
        heading: "Ending it",
        body: [
          "You can ask to close your account at any time from the “My account” page of the panel; support carries it out.",
          "If the acceptable use policy is broken, we may restrict access.",
        ],
      },
    ],
  },
  {
    slug: "refund-policy",
    title: "Refund policy",
    description: "The trial, returned credit, and how cancellation works.",
    updated: "2026-12-29",
    sections: [
      {
        heading: "The trial",
        body: [
          "Two weeks free, no card required.",
          "If those two weeks bring you nothing, you pay nothing.",
        ],
      },
      {
        heading: "When a generation fails",
        body: [
          "If a generation fails because of a system error, its quota or credit is returned.",
          "If the automatic video quality check rejects a segment, that attempt's quota is returned and the segment is made again, up to a set number of attempts.",
        ],
      },
      {
        heading: "Cancelling",
        body: [
          "Nothing is ever charged to your bank account automatically; if you do not renew, the subscription ends at the end of the period.",
          "The service stays active until the end of the period you already paid for.",
        ],
      },
      {
        heading: "Asking for a refund",
        body: [
          "If something went wrong that the above does not cover, tell us through the contact page.",
          "Each request is looked at individually.",
        ],
      },
    ],
  },
  {
    slug: "cookie-policy",
    title: "Cookie policy",
    description: "What gets stored in your browser, and why.",
    updated: "2026-12-06",
    sections: [
      {
        heading: "What we store",
        body: [
          "Your light or dark theme choice, so it is still there next time.",
          "Your login token, so a refresh does not sign you out.",
          "Session storage (sessionStorage, not a cookie), key upmarket.sid: a random id for this visit, to follow the path through the pages; it disappears when you close the tab.",
          "The nmi_v cookie: a random id that recognises a returning visitor, so we can see which pages and campaigns lead to signups. It lasts about two years. A readable twin cookie (nmi_vj) and a localStorage copy (nmi_vid) keep the id if one of them is cleared.",
          "The nmi_s cookie: the session id; the cookie itself lasts about two hours and a visit ends after 30 minutes of inactivity. The nmi_js cookie (about half an hour) only says that the statistics script is running. The nmi_cl cookie (about two hours) remembers the campaign that brought you, when there is one.",
          "If your browser keeps neither cookies nor storage, the server joins consecutive visits for up to half an hour using an irreversible hash of your network, browser type and language. That hash lives only in the server's temporary memory, not in the database.",
          "These are our own cookies and only work on this site and our own servers. They are not tied to your name or email unless you are signed in, in which case visits are linked to that account.",
        ],
      },
      {
        heading: "What we do not store",
        body: [
          "No third-party advertising cookies that follow you around other sites, and the id is never sold.",
          "Passwords and the text of form fields are not recorded in the statistics.",
        ],
      },
      {
        heading: "Managing it",
        body: [
          "You can clear cookies from your browser settings.",
          "Clearing the login token signs you out.",
        ],
      },
    ],
  },
  {
    slug: "acceptable-use",
    title: "Acceptable use policy",
    description: "What NMarketing must not be used for.",
    updated: "2026-09-12",
    sections: [
      {
        heading: "Not allowed",
        body: [
          "Creating misleading content about a product that does not exist or does not have the stated specification.",
          "Passing yourself off as another person or brand.",
          "Fabricating reviews or customer testimonials.",
          "Criminal, abusive or inciting content.",
          "Using photos or content you do not hold the rights to.",
          "Trying to bypass quota limits or disrupt the service.",
        ],
      },
      {
        heading: "About the sales agent",
        body: [
          "The agent reads price and stock only from your own catalogue; it does not invent numbers.",
          "Payment confirmation is always done by a person, and that cannot be changed.",
          "You must not configure the agent to give customers false information.",
        ],
      },
      {
        heading: "If the policy is broken",
        body: [
          "On a report, or on noticing it, we warn you first.",
          "For serious or repeated cases, access is restricted or the account is closed.",
        ],
      },
    ],
  },
];

const DOCS: Record<Locale, LegalDoc[]> = { fa, en };

/**
 * تابع «legalDocsFor»: for سندِ حقوقی.
 * ورودی: locale: Locale.
 * خروجی: LegalDoc[].
 */
export function legalDocsFor(locale: Locale): LegalDoc[] {
  return DOCS[locale];
}

/**
 * تابع «getLegalDoc»: دریافتِ سندِ حقوقی.
 * ورودی: slug: string، locale: Locale.
 * خروجی: LegalDoc | undefined.
 */
export function getLegalDoc(slug: string, locale: Locale): LegalDoc | undefined {
  return DOCS[locale].find((d) => d.slug === slug);
}
