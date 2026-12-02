/**
 * راهنمای میان‌برها («؟»).
 * نمادهای اصلی: default ShortcutSheet().
 * وابسته به: features/content/video/manual/SoundDialog.tsx.
 * استفاده می‌شود در: features/content/video/manual/VideoWorkspace.tsx.
 */

import SoundDialog from "./SoundDialog";

/** راهنمای میان‌برها («؟» را بزنید). همهٔ میان‌برها همان‌هایی‌اند که فضای کار دارد؛ این‌جا فقط دسته‌بندی شده‌اند. */
const GROUPS: { title: string; rows: [string, string][] }[] = [
  {
    title: "پخش و حرکت",
    rows: [
      ["Space یا K", "پخش / توقف"],
      ["J ، L", "عقب‌رفتن ، جلورفتن (دوباره بزنید = سریع‌تر)"],
      ["← ، →", "یک فریم عقب / جلو (Shift = یک ثانیه)"],
      ["↑ ، ↓", "رفتن به برشِ قبلی / بعدی"],
      ["Home ، End", "ابتدا ، انتهای پروژه"],
    ],
  },
  {
    title: "برش و کوتاه‌کردن",
    rows: [
      ["S", "تقسیمِ قطعه در سرِ پخش"],
      ["Ctrl+Shift+K", "برش روی همهٔ ترک‌ها"],
      ["Ctrl+K", "جستجوی ابزار (هر کاری را با نام پیدا کنید)"],
      ["X", "بازهٔ ورودی–خروجی = قطعهٔ انتخاب‌شده"],
      ["Shift+2", "مانیتورِ منبع (درج / رویه‌گذاری)"],
      ["G", "رفتن به زمانِ دقیق"],
      ["Shift+A", "انتخابِ همه از این نقطه به عقب"],
      ["Shift+M / Ctrl+Shift+M", "نشانگرِ بعدی / قبلی"],
      ["Q ، W", "کوتاه‌کردنِ ابتدا ، انتهای قطعه تا سرِ پخش (ریپل)"],
      ["Delete ، Shift+Delete", "حذف ، حذفِ بی‌فاصله"],
      ["I ، O", "ورودیِ بازه ، خروجیِ بازه (Alt+X = پاک)"],
      ["، و .", "جابه‌جاییِ قطعه فریم‌به‌فریم (Shift = ۱۰ فریم، Alt = فقط لبهٔ شروع)"],
      ["کشیدنِ لبه + Ctrl", "ریپل (بقیه جلو/عقب می‌آیند)"],
      ["کشیدنِ لبه + Shift", "رول (برشِ بین دو قطعه جابه‌جا می‌شود)"],
      ["کشیدنِ لبه + Alt", "فقط همین قطعه (نه صدا/تصویرِ پیوسته‌اش)"],
    ],
  },
  {
    title: "ابزارها",
    rows: [
      ["V", "انتخاب"],
      ["C", "تیغه"],
      ["B ، N", "ریپل ، رول"],
      ["Y ، U", "اسلیپ ، اسلاید"],
      ["R", "تغییرِ سرعت با کشیدنِ لبه"],
      ["A", "انتخابِ همهٔ قطعه‌ها از این نقطه به جلو"],
    ],
  },
  {
    title: "ویرایش",
    rows: [
      ["Ctrl+Z ، Ctrl+Y", "برگشت ، جلو"],
      ["Ctrl+C ، Ctrl+V", "کپی ، چسباندنِ قطعه"],
      ["Ctrl+Shift+C ، Ctrl+Shift+V", "کپی ، چسباندنِ ویژگی‌ها (رنگ، افکت…)"],
      ["Ctrl+D", "تکرار"],
      ["M", "نشانگر"],
      ["T", "متنِ تازه"],
      ["+ ، −", "بزرگ‌نمایی ، کوچک‌نمایی (بک‌اسلش = جا شدنِ کلِ پروژه)"],
    ],
  },
  {
    title: "صدا و قاب",
    rows: [
      ["دکمهٔ «خط بلندی»", "خطِ بلندیِ صدا روی قطعه (دوبار کلیک = کلیدِ تازه)"],
      ["گوشه‌های قطعه", "کشیدنِ مثلثِ بالا = محو شدن"],
      ["برشِ قاب (روی مانیتور)", "دستگیره‌های گوشه و لبه؛ ۹:۱۶ خودکار دنبالِ سوژه می‌رود"],
      ["؟", "همین راهنما"],
    ],
  },
];

/**
 * کامپوننت React «ShortcutSheet»: shortcut sheet.
 * ورودی‌ها (props): onClose.
 * زیرکامپوننت‌ها: SoundDialog.
 * خروجی: JSX.
 */
export default function ShortcutSheet({ onClose }: { onClose: () => void }) {
  return (
    <SoundDialog title="راهنمای میان‌برها" testId="shortcut-sheet" onClose={onClose}>
      <p className="ws-hint">همه‌چیز را با موس هم می‌شود؛ میان‌برها فقط سریع‌ترند. (در گوشی دکمه‌های بزرگِ «نوارِ کوتاه‌کردن» پایینِ تایم‌لاین را بزنید.)</p>
      <div style={{ display: "grid", gap: 14 }}>
        {GROUPS.map((g) => (
          <section key={g.title}>
            <div className="ws-card-title">{g.title}</div>
            <table style={{ width: "100%", fontSize: ".8rem", borderCollapse: "collapse" }}>
              <tbody>
                {g.rows.map(([k, d]) => (
                  <tr key={k} style={{ borderTop: "1px solid var(--line)" }}>
                    <td style={{ padding: "5px 6px", whiteSpace: "nowrap", fontWeight: 700, color: "var(--text)" }} dir="ltr">{k}</td>
                    <td style={{ padding: "5px 6px", color: "var(--text-2)" }}>{d}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        ))}
      </div>
    </SoundDialog>
  );
}
