/**
 * متنِ صفحهٔ «برنامهٔ گوشی» (دو زبان).
 * نمادهای اصلی: COPY.
 * استفاده می‌شود در: app/[locale]/app/page.tsx.
 */

/** ثابت «COPY»: متن‌ها. کلیدها: fa، en. */
export const COPY = {
  fa: {
    metaTitle: "دانلودِ برنامهٔ گوشی",
    metaDesc: "برنامهٔ اندرویدِ NMarketing را مستقیم از همین سایت بگیرید؛ نسخه‌های بعدی را خودِ برنامه نصب می‌کند.",
    eyebrow: "برنامهٔ گوشی",
    title: "برنامهٔ NMarketing روی گوشیِ شما",
    lead: "پیامک‌ها، تماس‌ها و وضعِ فروشگاه همراهِ شما. مستقیم از همین‌جا دانلود می‌شود و خودش به‌روز می‌ماند.",
    download: "دانلودِ برنامهٔ اندروید",
    version: "نسخهٔ",
    android: (v: string) => `اندروید ${v} به بالا`,
    qr: "با رایانه آمده‌اید؟ دوربینِ گوشی را روی این مربع بگیرید تا همین صفحه روی گوشی باز شود.",
    qrAlt: "کدِ QR صفحهٔ دانلود",
    stepsTitle: "نصب در سه قدم",
    steps: [
      { t: "دانلود", d: "دکمهٔ بالا را روی گوشیِ اندروید بزنید و صبر کنید فایل کامل بیاید." },
      { t: "اجازهٔ نصب", d: "فایل را باز کنید. اگر گوشی گفت «نصب از این منبع مجاز نیست»، «تنظیمات» را بزنید و اجازه بدهید." },
      { t: "ورود", d: "برنامه را باز کنید و با همان نامِ کاربری و رمزِ پنل وارد شوید." },
    ],
    updateTitle: "به‌روزرسانی از داخلِ برنامه",
    update: "نسخهٔ تازه که بیاید، خودِ برنامه خبر می‌دهد. یک دکمه می‌زنید، دانلود و نصب می‌شود و اطلاعاتتان سرِ جایش می‌ماند.",
    newsTitle: "چه چیزی تازه است",
    ios: "نسخهٔ آیفون هنوز آماده نیست؛ روی آیفون پنل در مرورگر باز می‌شود.",
    soonTitle: "برنامه به‌زودی این‌جاست",
    soon: "هنوز نسخه‌ای برای دانلود گذاشته نشده است. تا آن زمان پنل روی مرورگرِ گوشی هم کار می‌کند.",
    panel: "باز کردنِ پنل",
  },
  en: {
    metaTitle: "Download the phone app",
    metaDesc: "Get the NMarketing Android app straight from this site; the app installs later versions itself.",
    eyebrow: "Phone app",
    title: "NMarketing on your phone",
    lead: "Your messages, calls and shop at hand. Download it right here, and it keeps itself up to date.",
    download: "Download for Android",
    version: "Version",
    android: (v: string) => `Android ${v} or newer`,
    qr: "On a computer? Point your phone's camera at this square to open this page there.",
    qrAlt: "QR code of the download page",
    stepsTitle: "Three steps to install",
    steps: [
      { t: "Download", d: "Tap the button above on your Android phone and wait for the file." },
      { t: "Allow the install", d: "Open the file. If the phone says this source is not allowed, tap Settings and allow it." },
      { t: "Sign in", d: "Open the app and sign in with your panel username and password." },
    ],
    updateTitle: "Updates from inside the app",
    update: "When a new version is out, the app tells you. One tap downloads and installs it, and your data stays where it is.",
    newsTitle: "What is new",
    ios: "There is no iPhone version yet; on an iPhone, open the panel in the browser.",
    soonTitle: "The app will be here soon",
    soon: "There is nothing to download yet. Until then the panel also works in your phone's browser.",
    panel: "Open the panel",
  },
} as const;
