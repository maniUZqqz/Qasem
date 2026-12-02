/**
 * ویژگی‌های هستهٔ ویرایش در «ثبتِ ویژگی‌ها» (`CORE_EDIT`).
 * نمادهای اصلی: F()، CORE_EDIT.
 * وابسته به: features/content/video/manual/model.ts، features/content/video/registry/types.ts.
 * استفاده می‌شود در: features/content/video/registry/core-ui.ts،
 * features/content/video/registry/features.ts، features/content/video/registry/r4-edit.ts،
 * features/content/video/registry/r4-settings.ts و 2 فایل دیگر.
 */

import {
  MediaClip, addMarker, addTrack, clearMarkers, clipEnd, duplicateClips, projectLength, extractAudio, freezeFrameAt, linkClips, liftRange, splitMany, unlinkClips, updateClip, withLinked,
} from "../manual/model";
import { FeatureDef, needClip, needClips, needMedia, needSelection, needVideo, needVisual } from "./types";

/** ساختنِ ورودی با کمترین نوشتار */
export const F = (id: string, menu: FeatureDef["menu"], group: string, title: string, en: string, tip: string, run: FeatureDef["run"], o: Partial<FeatureDef> = {}): FeatureDef => ({
  id, menu, group, title, en, tip, run, ...o,
});

/**
 * تابع «needInOut»: بررسیِ اینکه خروجِ in برقرار است یا نه (boolean).
 * ورودی: a: { project: { inout?: { in: number….
 * خروجی: null یا string.
 */
const needInOut = (a: { project: { inout?: { in: number; out: number } | null } }) => (a.project.inout ? null : "اول ورودی و خروجی را بگذارید (I و O)");

/**
 * تابع «sel»: انتخاب.
 * ورودی: a: { selected: { clip: { id: string ….
 * خروجی: مقدارِ a.selected!.clip.id.
 */
const sel = (a: { selected: { clip: { id: string } } | null }) => a.selected!.clip.id;

/** پروژه، ویرایش، کلیپ — همه کارهایی که هم‌اکنون در ادیتور کار می‌کنند */
export const CORE_EDIT: FeatureDef[] = [
  // ───────────────────────────── پرونده › پروژه
  F("file.new", "file", "پروژه", "پروژهٔ تازه", "New project", "یک پروژهٔ خالی شروع می‌کند؛ پروژهٔ فعلی خودکار ذخیره شده است.", (a) => a.op.openProject(null), { words: ["جدید", "شروع", "create"] }),
  F("file.projects", "file", "پروژه", "باز کردنِ پروژه‌ها", "Open project", "فهرستِ پروژه‌های فروشگاه را باز می‌کند تا یکی را انتخاب کنید.", (a) => a.reveal("out"), { words: ["فهرست", "بازکردن", "open", "projects"] }),
  F("file.rename", "file", "پروژه", "نامِ پروژه", "Rename project", "نامِ پروژه را عوض کنید.", (a) => a.click("project-title", "out"), { words: ["تغییر نام", "rename", "title"] }),
  F("file.save-version", "file", "پروژه", "ذخیرهٔ یک نقطهٔ بازگشت", "Save version", "الان یک نسخه از پروژه نگه می‌دارد تا بعداً بتوانید به همین‌جا برگردید.", (a) => a.click("version-save", "out"), { words: ["نسخه", "بکاپ", "snapshot", "save as", "ذخیره"] }),
  F("file.versions", "file", "پروژه", "نسخه‌های ذخیره‌شده", "Versions", "نسخه‌های قبلیِ پروژه را می‌بینید و به هر کدام برمی‌گردید.", (a) => a.reveal("out"), { words: ["تاریخچه", "بازگشت", "restore", "history"] }),
  F("file.delete-project", "file", "پروژه", "حذفِ این پروژه", "Delete project", "پروژهٔ باز را برای همیشه پاک می‌کند (پیش از آن می‌پرسد).", (a) => a.op.deleteProject(), { when: (a) => (a.projectId ? null : "پروژه هنوز ذخیره نشده است"), words: ["پاک", "delete"] }),
  // ───────────────────────────── پرونده › آوردن
  F("file.import-video", "file", "آوردن", "آپلودِ ویدیو", "Import video", "یک ویدیو از کامپیوتر یا گوشی به رسانه‌های فروشگاه اضافه می‌کند.", (a) => a.op.uploadVideo(), { words: ["import", "افزودن", "فایل", "آوردن", "upload", "فیلم"] }),
  F("file.media-videos", "file", "آوردن", "رسانه‌ها: ویدیوها", "Media bin: videos", "فهرستِ ویدیوها را باز می‌کند؛ بکشید روی تایم‌لاین یا دوبار کلیک کنید.", (a) => a.click('[data-bin-tab="videos"]'), { words: ["bin", "سطل", "کتابخانه", "media"] }),
  F("file.media-audio", "file", "آوردن", "رسانه‌ها: صدا و موسیقی", "Media bin: audio", "صداها و موسیقی‌های ذخیره‌شده را نشان می‌دهد.", (a) => a.click('[data-bin-tab="audio"]'), { words: ["bin", "موسیقی", "music", "sound"] }),
  F("file.media-images", "file", "آوردن", "رسانه‌ها: عکس‌ها", "Media bin: photos", "عکس‌های محصول و ادیتورِ عکس را نشان می‌دهد.", (a) => a.click('[data-bin-tab="images"]'), { words: ["تصویر", "image", "photo"] }),
  F("file.media-stickers", "file", "آوردن", "رسانه‌ها: استیکرها", "Media bin: stickers", "استیکرها و برچسب‌های آماده را نشان می‌دهد.", (a) => a.click('[data-bin-tab="stickers"]'), { words: ["sticker", "برچسب", "ایموجی"] }),
  F("file.proxy", "file", "آوردن", "ساختِ پیش‌نمایشِ سبک (پروکسی)", "Create proxy", "برای فیلم‌های سنگین یک نسخهٔ سبک می‌سازد تا پخش روان شود؛ خروجی از فایلِ اصلی است.", (a) => a.op.proxy(), { when: needMedia, words: ["proxy", "پروکسی", "سبک", "روان"] }),
  F("file.import-lut", "file", "آوردن", "وارد کردنِ LUT (.cube)", "Import LUT", "فایلِ رنگ‌بندیِ .cube را وارد می‌کند تا روی قطعه‌ها بزنید.", (a) => a.reveal("pro", "sec-lut"), { words: ["lut", "cube", "رنگ‌بندی"] }),
  // ───────────────────────────── پرونده › خروجی
  F("file.export-final", "file", "خروجی", "خروجیِ نهایی (رندر)", "Export / render", "ویدیو را با بهترین کیفیت و تنظیماتِ تب «خروجی» می‌سازد.", (a) => a.op.render("final"), { when: needClips, words: ["export", "render", "ساخت", "دانلود", "خروجی گرفتن", "ذخیره ویدیو"] }),
  F("file.export-draft", "file", "خروجی", "پیش‌نویسِ سریع", "Draft render", "یک خروجیِ سریع و کم‌کیفیت برای دیدنِ نتیجه.", (a) => a.op.render("draft"), { when: needClips, words: ["draft", "سریع", "پیش نویس"] }),
  F("file.export-presets", "file", "خروجی", "پیش‌تنظیمِ پلتفرم (ریلز، تیک‌تاک، یوتیوب…)", "Export presets", "اندازه و کیفیتِ مناسبِ هر شبکهٔ اجتماعی را یک‌کلیکی انتخاب می‌کند.", (a) => a.reveal("out", "xp-presets"), { words: ["preset", "ریلز", "اینستاگرام", "تیک‌تاک", "یوتیوب", "تلگرام", "واتساپ", "H.264", "H.265", "HEVC", "کدک"] }),
  F("file.export-where", "file", "خروجی", "محلِ رندر (سرورِ پردازش یا سایت)", "Render location", "انتخاب می‌کنید رندرِ نهایی روی کامپیوترِ GPU باشد یا روی سایت.", (a) => a.reveal("out", "xp-where"), { words: ["gpu", "node", "گره", "سرور"] }),
  F("file.export-detail", "file", "خروجی", "تنظیمِ دقیقِ خروجی (کدک، فریم، کیفیت)", "Advanced export settings", "اندازه، فریم بر ثانیه، کدک، کیفیتِ تصویر و صدا را دستی می‌گذارید.", (a) => a.reveal("out", "xp-manual"), { words: ["codec", "bitrate", "fps", "resolution", "رزولوشن", "کیفیت", "کدک"] }),
  F("file.export-size", "file", "خروجی", "حجمِ هدفِ فایل", "Target file size", "سقفِ حجمِ فایل (مثلاً ۱۶ مگابایت برای واتساپ) را می‌گذارید؛ کیفیت خودکار تنظیم می‌شود.", (a) => a.click("export-target-mb", "out"), { words: ["مگابایت", "حجم", "size", "mb", "واتساپ"] }),
  F("file.export-queue", "file", "خروجی", "صفِ رندر و خروجی‌های ساخته‌شده", "Render queue", "رندرهای در حالِ انجام و خروجی‌های قبلی را می‌بینید و دانلود می‌کنید.", (a) => a.reveal("out"), { words: ["queue", "صف", "دانلود", "download", "خروجی‌ها"] }),
  F("file.exact-preview", "file", "خروجی", "پیش‌نمایشِ دقیقِ این بازه", "Exact preview", "چند ثانیه را با همان رندرِ نهایی (کیفیتِ پایین) می‌سازد تا افکت‌ها دقیق دیده شوند.", (a) => a.op.exactPreview(), { when: needClips, words: ["preview", "رندر", "دقیق", "تقریبی"] }),
  F("file.fullscreen", "file", "خروجی", "تمام‌صفحه", "Full screen", "فضای کار را تمام‌صفحه می‌کند (با Esc برمی‌گردد).", (a) => a.click("ws-fullscreen"), { words: ["fullscreen", "بزرگ", "پرده"] }),

  // ───────────────────────────── ویرایش › برگشت
  F("edit.undo", "edit", "برگشت", "برگشت", "Undo", "آخرین تغییر را برمی‌گرداند.", (a) => a.undo(), { keys: "Ctrl+Z", legacy: true, when: (a) => (a.canUndo ? null : "چیزی برای برگشت نیست"), words: ["undo", "قبلی", "لغو"] }),
  F("edit.redo", "edit", "برگشت", "جلو (دوباره)", "Redo", "تغییرِ برگشت‌خورده را دوباره اعمال می‌کند.", (a) => a.redo(), { keys: "Ctrl+Y", legacy: true, when: (a) => (a.canRedo ? null : "چیزی برای جلو رفتن نیست"), words: ["redo", "بعدی", "تکرار"] }),
  F("edit.history", "edit", "برگشت", "تاریخچهٔ تغییرها", "History panel", "فهرستِ همهٔ کارهایی که کرده‌اید؛ روی هر کدام بزنید تا به همان لحظه برگردید.", (a) => a.openPanel("history"), { words: ["history", "لیست", "گام", "برگشت چندتایی"] }),
  // ───────────────────────────── ویرایش › کلیپ‌بورد
  F("edit.cut", "edit", "کلیپ‌بورد", "بریدن (Cut)", "Cut", "قطعه‌های انتخاب‌شده را کپی و از تایم‌لاین پاک می‌کند.", (a) => { a.op.copy(); a.op.remove(false); }, { keys: "Ctrl+X", when: needSelection, words: ["cut", "کات"] }),
  F("edit.copy", "edit", "کلیپ‌بورد", "کپی", "Copy", "قطعه‌های انتخاب‌شده را کپی می‌کند.", (a) => a.op.copy(), { keys: "Ctrl+C", legacy: true, when: needSelection, words: ["copy", "رونوشت"] }),
  F("edit.paste", "edit", "کلیپ‌بورد", "چسباندن", "Paste", "قطعه‌های کپی‌شده را در سرِ پخش می‌چسباند.", (a) => a.op.paste(), { keys: "Ctrl+V", legacy: true, words: ["paste", "بچسبان"] }),
  F("edit.copy-attrs", "edit", "کلیپ‌بورد", "کپیِ ویژگی‌ها", "Copy attributes", "رنگ، افکت، اندازه و صدای قطعه را کپی می‌کند تا روی قطعه‌های دیگر بچسبانید.", (a) => a.op.copyAttrs(), { keys: "Ctrl+Shift+C", legacy: true, when: needMedia, words: ["attributes", "ویژگی", "paste attributes"] }),
  F("edit.paste-attrs", "edit", "کلیپ‌بورد", "چسباندنِ ویژگی‌ها", "Paste attributes", "ویژگی‌های کپی‌شده را روی قطعه‌های انتخاب‌شده می‌گذارد.", (a) => a.op.pasteAttrs(), { keys: "Ctrl+Shift+V", legacy: true, when: needSelection, words: ["attributes", "ویژگی"] }),
  F("edit.duplicate", "edit", "کلیپ‌بورد", "تکرار (کپی پشتِ قطعه)", "Duplicate", "یک نسخه از قطعه را درست جلوی خودش می‌گذارد.", (a) => a.apply("تکرار", (pr) => duplicateClips(pr, a.selection)), { keys: "Ctrl+D", legacy: true, when: needSelection, words: ["duplicate", "clone", "کپی"] }),
  // ───────────────────────────── ویرایش › انتخاب
  F("edit.select-all", "edit", "انتخاب", "انتخابِ همه", "Select all", "همهٔ قطعه‌های همهٔ ترک‌ها را انتخاب می‌کند.", (a) => a.select(a.project.tracks.flatMap((t) => t.clips.map((c) => c.id))), { keys: "Ctrl+A", legacy: true, when: needClips, words: ["select all", "همه"] }),
  F("edit.deselect", "edit", "انتخاب", "برداشتنِ انتخاب", "Deselect", "هیچ قطعه‌ای انتخاب نباشد.", (a) => a.select([]), { keys: "Escape", legacy: true, words: ["deselect", "لغو انتخاب"] }),
  F("edit.select-forward", "edit", "انتخاب", "انتخابِ همه از این نقطه به جلو", "Track select forward", "ابزاری که با یک کلیک همهٔ قطعه‌های جلوتر را انتخاب می‌کند (برای جابه‌جایی‌ِ دسته‌جمعی).", (a) => a.setTool("trackfwd"), { keys: "A", legacy: true, on: (a) => a.tool === "trackfwd", words: ["track select", "forward", "جلو"] }),
  // ───────────────────────────── ویرایش › برش
  F("edit.split", "edit", "برش", "تقسیم در سرِ پخش", "Split / add edit", "قطعه را در همین لحظه دو تکه می‌کند (اگر چیزی انتخاب نباشد، همهٔ ترک‌ها).", (a) => a.op.split(), { keys: "S", legacy: true, when: needClips, words: ["razor", "cut", "برش", "کات", "تیغه", "add edit", "split"] }),
  F("edit.split-all", "edit", "برش", "برش روی همهٔ ترک‌ها", "Add edit to all tracks", "در سرِ پخش، همهٔ ترک‌ها را (حتی اگر چیزی انتخاب شده باشد) می‌برد.", (a) => a.apply("برش روی همهٔ ترک‌ها", (pr) => splitMany(pr, pr.tracks.filter((t) => !t.locked).flatMap((t) => t.clips.map((c) => c.id)), a.time)), { keys: "Ctrl+Shift+K", when: needClips, words: ["all tracks", "همه ترک"] }),
  F("edit.tool-razor", "edit", "برش", "ابزارِ تیغه (کلیک = برش)", "Razor tool", "با کلیک روی هر قطعه همان‌جا بریده می‌شود.", (a) => a.setTool("razor"), { keys: "C", legacy: true, on: (a) => a.tool === "razor", words: ["razor", "تیغه", "کات"] }),
  F("edit.delete", "edit", "برش", "حذف", "Delete (lift)", "قطعه‌های انتخاب‌شده را برمی‌دارد و جایشان خالی می‌ماند.", (a) => a.op.remove(false), { keys: "Delete", legacy: true, when: needSelection, words: ["delete", "lift", "پاک", "برداشتن", "دیلیت", "دلیت"] }),
  F("edit.ripple-delete", "edit", "برش", "حذفِ بی‌فاصله (Ripple delete)", "Ripple delete", "قطعه را برمی‌دارد و قطعه‌های بعدی جلو می‌آیند تا فاصله نماند.", (a) => a.op.remove(true), { keys: "Shift+Delete", legacy: true, when: needSelection, words: ["ripple delete", "ریپل", "ریپل دیلیت", "دلیت", "دیلیت", "بستن فاصله", "extract"] }),
  F("edit.trim-start", "edit", "برش", "کوتاه تا سرِ پخش: ابتدا", "Ripple trim previous edit to playhead", "لبهٔ چپِ قطعه را تا سرِ پخش می‌برد و جا را می‌بندد.", (a) => a.op.trimToPlayhead("l"), { keys: "Q", legacy: true, when: needClips, words: ["trim", "ripple trim", "کوتاه"] }),
  F("edit.trim-end", "edit", "برش", "کوتاه تا سرِ پخش: انتها", "Ripple trim next edit to playhead", "لبهٔ راستِ قطعه را تا سرِ پخش می‌برد و جا را می‌بندد.", (a) => a.op.trimToPlayhead("r"), { keys: "W", legacy: true, when: needClips, words: ["trim", "ripple trim", "کوتاه"] }),
  // ───────────────────────────── ویرایش › ابزارهای تایم‌لاین
  F("edit.tool-select", "edit", "ابزارها", "ابزارِ انتخاب", "Selection tool", "حالتِ عادی: انتخاب، کشیدن و کوتاه‌کردنِ لبه‌ها.", (a) => a.setTool("select"), { keys: "V", legacy: true, on: (a) => a.tool === "select", words: ["select", "pointer", "موس"] }),
  F("edit.tool-ripple", "edit", "ابزارها", "ابزارِ ریپل", "Ripple edit tool", "لبه را می‌کشید و بقیهٔ قطعه‌ها جلو یا عقب می‌آیند.", (a) => a.setTool("ripple"), { keys: "B", legacy: true, on: (a) => a.tool === "ripple", words: ["ripple", "ریپل"] }),
  F("edit.tool-roll", "edit", "ابزارها", "ابزارِ رول", "Rolling edit tool", "برشِ بینِ دو قطعه را جابه‌جا می‌کند، بدونِ تغییرِ طولِ کل.", (a) => a.setTool("roll"), { keys: "N", legacy: true, on: (a) => a.tool === "roll", words: ["roll", "رول"] }),
  F("edit.tool-slip", "edit", "ابزارها", "ابزارِ اسلیپ", "Slip tool", "همان طول و جا؛ فقط بازهٔ دیده‌شده از فیلمِ اصلی عوض می‌شود.", (a) => a.setTool("slip"), { keys: "Y", legacy: true, on: (a) => a.tool === "slip", words: ["slip", "اسلیپ"] }),
  F("edit.tool-slide", "edit", "ابزارها", "ابزارِ اسلاید", "Slide tool", "قطعه می‌لغزد و همسایه‌ها جبران می‌کنند؛ طولِ کل ثابت می‌ماند.", (a) => a.setTool("slide"), { keys: "U", legacy: true, on: (a) => a.tool === "slide", words: ["slide", "اسلاید", "لغزش"] }),
  F("edit.tool-rate", "edit", "ابزارها", "ابزارِ تغییرِ سرعت با کشیدنِ لبه", "Rate stretch tool", "لبهٔ قطعه را بکشید تا فیلم کندتر یا تندتر شود و همان بازه را پر کند.", (a) => a.setTool("rate"), { keys: "R", legacy: true, on: (a) => a.tool === "rate", words: ["rate stretch", "سرعت", "کش"] }),
  // ───────────────────────────── ویرایش › جابه‌جایی
  F("edit.nudge-left", "edit", "جابه‌جایی", "یک فریم به چپ", "Nudge left", "قطعه‌های انتخاب‌شده را یک فریم عقب می‌برد.", (a) => a.op.nudge(-1), { keys: ",", legacy: true, when: needSelection, words: ["nudge", "فریم"] }),
  F("edit.nudge-right", "edit", "جابه‌جایی", "یک فریم به راست", "Nudge right", "قطعه‌های انتخاب‌شده را یک فریم جلو می‌برد.", (a) => a.op.nudge(1), { keys: ".", legacy: true, when: needSelection, words: ["nudge", "فریم"] }),
  F("edit.nudge-left-10", "edit", "جابه‌جایی", "ده فریم به چپ", "Nudge left ×10", "قطعه‌های انتخاب‌شده را ده فریم عقب می‌برد.", (a) => a.op.nudge(-10), { keys: "Shift+,", legacy: true, when: needSelection, words: ["nudge", "فریم"] }),
  F("edit.nudge-right-10", "edit", "جابه‌جایی", "ده فریم به راست", "Nudge right ×10", "قطعه‌های انتخاب‌شده را ده فریم جلو می‌برد.", (a) => a.op.nudge(10), { keys: "Shift+.", legacy: true, when: needSelection, words: ["nudge", "فریم"] }),
  F("edit.snap", "edit", "جابه‌جایی", "چسبیدن به لبه‌ها و نشانگرها", "Snap", "قطعه‌ها هنگامِ کشیدن به لبهٔ هم، نشانگرها و سرِ پخش می‌چسبند.", (a) => a.toggle("snap"), { on: (a) => a.flags.snap, words: ["snap", "مغناطیس", "چسبیدن"] }),
  F("edit.auto-ripple", "edit", "جابه‌جایی", "جابه‌جاییِ خودکارِ بعدی‌ها", "Auto ripple", "وقتی قطعه‌ای دراز می‌شود (کندکردن…) قطعه‌های بعدی خودکار جلو می‌روند.", (a) => a.toggle("autoRipple"), { on: (a) => a.flags.autoRipple, words: ["ripple", "ریپل", "خودکار"] }),
  // ───────────────────────────── ویرایش › صدا و تصویر
  F("edit.extract-audio", "edit", "صدا و تصویر", "جدا کردنِ صدا از تصویر", "Unlink audio / extract audio", "صدای ویدیو را روی ترکِ صدا می‌گذارد (پیوسته می‌ماند) تا جداگانه زودتر یا دیرتر بیاید.", (a) => a.apply("جدا کردنِ صدا", (pr) => extractAudio(pr, sel(a))), { when: (a) => needVideo(a) ?? (a.selected!.clip.type === "media" && a.selected!.clip.has_audio && a.selected!.clip.audio_on ? null : "این قطعه صدایی ندارد یا از قبل جدا شده"), words: ["extract audio", "جدا", "unlink"] }),
  F("edit.link", "edit", "صدا و تصویر", "پیوندِ قطعه‌ها", "Link", "قطعه‌های انتخاب‌شده با هم جابه‌جا و بریده شوند.", (a) => a.apply("پیوند", (pr) => linkClips(pr, a.selection)), { when: (a) => (a.selection.length > 1 ? null : "دست‌کم دو قطعه را انتخاب کنید"), words: ["link", "group", "گروه"] }),
  F("edit.unlink", "edit", "صدا و تصویر", "قطعِ پیوند", "Unlink", "صدا و تصویرِ پیوسته را از هم آزاد می‌کند.", (a) => a.apply("قطعِ پیوند", (pr) => unlinkClips(pr, a.selection)), { when: needMedia, words: ["unlink", "ungroup"] }),
  F("edit.jcut", "edit", "صدا و تصویر", "برشِ J (صدا زودتر)", "J-cut", "صدای صحنهٔ بعد کمی زودتر از تصویرش شروع می‌شود.", (a) => a.op.jl("J"), { when: needMedia, words: ["j cut", "split edit"] }),
  F("edit.lcut", "edit", "صدا و تصویر", "برشِ L (صدا دیرتر)", "L-cut", "صدای صحنهٔ قبل کمی بعد از تصویرش ادامه می‌یابد.", (a) => a.op.jl("L"), { when: needMedia, words: ["l cut", "split edit"] }),

  // ───────────────────────────── کلیپ › زمان
  F("clip.speed", "clip", "زمان", "سرعت و مدتِ قطعه", "Speed / duration", "قطعه را کندتر یا تندتر می‌کند (۰٫۲۵ تا ۴ برابر).", (a) => a.reveal("clip", "sec-speed"), { when: needMedia, words: ["speed", "duration", "سرعت", "مدت", "کند", "تند", "slow motion"] }),
  F("clip.reverse", "clip", "زمان", "وارونه (از آخر به اول)", "Reverse", "قطعه را برعکس پخش می‌کند.", (a) => a.apply("وارونه", (pr) => updateClip(pr, sel(a), { reverse: !(a.selected!.clip as MediaClip).reverse })), { when: needVideo, on: (a) => !!(a.selected?.clip as MediaClip | undefined)?.reverse, words: ["reverse", "برعکس", "معکوس", "rewind"] }),
  F("clip.freeze", "clip", "زمان", "فریمِ ثابت در سرِ پخش", "Freeze frame", "فریمِ همین لحظه را دو ثانیه نگه می‌دارد.", (a) => a.apply("فریمِ ثابت", (pr) => freezeFrameAt(pr, sel(a), a.time)), { when: needVideo, words: ["freeze", "hold", "ثابت", "توقف"] }),
  F("clip.ramp", "clip", "زمان", "منحنیِ سرعت (کند و تند)", "Speed ramp / time remapping", "سرعت در طولِ قطعه عوض می‌شود: نمودارِ سرعت را با الگو یا دست بسازید.", (a) => a.reveal("clip", "sec-speed"), { when: needVideo, words: ["time remap", "ramp", "منحنی", "ریمپ"] }),
  F("clip.fade", "clip", "زمان", "محو شدن (ابتدا و انتها)", "Fade in / out", "تصویر و صدای قطعه در ابتدا یا انتها نرم محو می‌شود.", (a) => a.reveal("clip", "sec-fade"), { when: needMedia, words: ["fade", "dissolve", "محو"] }),
  F("clip.transition", "clip", "زمان", "گذار از قطعهٔ قبلی", "Transition", "بیش از ۴۰ گذار (پاک‌کردن، لغزش، شکل‌ها…) بینِ دو قطعهٔ چسبیده.", (a) => a.reveal("clip", "sec-transition"), { when: needVisual, words: ["transition", "crossfade", "wipe", "گذار", "ترانزیشن", "محو"] }),
  // ───────────────────────────── کلیپ › حرکت و ترکیب
  F("clip.transform", "clip", "حرکت و ترکیب", "جابه‌جایی، اندازه، چرخش و شفافیت", "Motion / transform", "موقعیت، بزرگی، چرخش و شفافیت؛ هرکدام با ◆ کلیدفریم (انیمیشن) می‌گیرد.", (a) => a.reveal("clip", "sec-transform"), { when: needVisual, words: ["motion", "position", "scale", "rotation", "opacity", "keyframe", "کلیدفریم", "انیمیشن", "اندازه", "چرخش", "شفافیت"] }),
  F("clip.crop-reframe", "clip", "حرکت و ترکیب", "برشِ قاب (انتخابِ بخشِ دیدنی)", "Crop / reframe", "روی خودِ تصویر دستگیره بکشید تا بخشِ دیدنیِ فیلم را انتخاب کنید (۹:۱۶، ۱:۱…).", (a) => a.toggle("crop"), { when: needVisual, on: (a) => a.flags.crop, words: ["crop", "reframe", "برش", "کراپ", "قاب"] }),
  F("clip.auto-reframe", "clip", "حرکت و ترکیب", "۹:۱۶ خودکار (دنبالِ سوژه)", "Auto reframe", "ویدیوی افقی را عمودی می‌کند و پنجره دنبالِ چهره یا حرکت می‌رود.", (a) => { a.reveal("clip", "sec-crop"); a.click("auto-reframe", "clip"); }, { when: needVisual, words: ["auto reframe", "vertical", "عمودی", "سوژه", "ریلز"] }),
  F("clip.crop-edges", "clip", "حرکت و ترکیب", "برشِ لبه‌ها (شفاف‌کردنِ لبه)", "Edge crop", "لبه‌های قطعه را شفاف می‌کند (چپ، راست، بالا، پایین).", (a) => a.reveal("clip", "sec-crop"), { when: needVisual, words: ["crop", "edge", "لبه"] }),
  F("clip.mask", "clip", "حرکت و ترکیب", "ماسک (مستطیل، بیضی، آزاد)", "Mask", "فقط بخشی از تصویر دیده شود؛ ماسکِ آزاد (Bézier) را نقطه‌به‌نقطه می‌کشید.", (a) => a.reveal("clip", "sec-crop"), { when: needVisual, words: ["mask", "bezier", "ماسک", "نقاب"] }),
  F("clip.blend", "clip", "حرکت و ترکیب", "حالتِ ترکیب (Blend)", "Blend mode", "نحوهٔ ترکیبِ قطعه با لایهٔ زیرین: ضرب، روشن‌کننده، همپوشانی و…", (a) => a.reveal("clip", "sec-composite"), { when: needVisual, words: ["blend", "multiply", "screen", "overlay", "ترکیب", "لایه"] }),
  F("clip.chroma", "clip", "حرکت و ترکیب", "کلیدِ رنگی (حذفِ پس‌زمینهٔ سبز)", "Chroma key / green screen", "رنگِ پس‌زمینه (سبز یا آبی) را شفاف می‌کند.", (a) => a.reveal("clip", "sec-composite"), { when: needVisual, words: ["green screen", "chroma", "keying", "کی", "سبز", "پرده سبز"] }),
  F("clip.matte", "clip", "حرکت و ترکیب", "حذفِ پس‌زمینهٔ ویدیو (هوشمند)", "Background removal", "پس‌زمینه را بدونِ پردهٔ سبز با هوش مصنوعی برمی‌دارد (به سرورِ پردازش نیاز دارد).", (a) => a.reveal("pro", "sec-matte"), { when: needVideo, words: ["rotoscope", "matte", "remove background", "روتوسکوپی", "بدون پس‌زمینه"] }),
  F("clip.track", "clip", "حرکت و ترکیب", "ردیابیِ حرکت (Tracker)", "Motion tracking", "یک نقطه یا بخش را در ویدیو دنبال می‌کند تا متن یا ماسک به آن بچسبد.", (a) => a.reveal("pro", "sec-track"), { when: needVideo, words: ["tracker", "tracking", "ردیاب", "دنبال"] }),
  F("clip.effects", "clip", "حرکت و ترکیب", "افکت‌های تصویر (روشنایی، تیزی، محو، لرزش‌گیر…)", "Effects", "افکت‌های روی یک قطعه یا کلِ ویدیو؛ لرزش‌گیر (Stabilizer) هم این‌جاست.", (a) => a.setTab("fx"), { words: ["effects", "stabilizer", "stabilize", "sharpen", "blur", "افکت", "لرزش", "تیز", "محو"] }),
  F("clip.shape", "clip", "حرکت و ترکیب", "شکل (مستطیل، ستاره، قلب…)", "Shapes", "شکلِ رنگی روی تصویر می‌گذارد؛ مثلِ هر قطعه حرکت و محو دارد.", (a) => a.reveal("pro", "sec-graphics"), { words: ["shape", "rectangle", "star", "شکل", "مستطیل"] }),
  F("clip.audio-toggle", "clip", "حرکت و ترکیب", "پخشِ صدای خودِ ویدیو", "Mute clip audio", "صدای خودِ این ویدیو را روشن یا خاموش می‌کند.", (a) => a.apply("صدای قطعه", (pr) => updateClip(pr, sel(a), { audio_on: !(a.selected!.clip as MediaClip).audio_on })), { when: needVideo, on: (a) => !!(a.selected?.clip as MediaClip | undefined)?.audio_on, words: ["mute", "بی‌صدا", "صدا"] }),
  // ───────────────────────────── کلیپ › ساختار
  F("clip.copy-attrs-panel", "clip", "ساختار", "کپی و چسباندنِ ویژگی‌ها (فهرستِ دلخواه)", "Paste attributes list", "انتخاب می‌کنید کدام ویژگی‌ها (رنگ، افکت، صدا…) کپی شوند.", (a) => a.reveal("clip", "sec-link"), { when: needMedia, words: ["attributes", "paste", "ویژگی"] }),
  F("clip.nest", "clip", "ساختار", "ساختنِ توالیِ تودرتو (Nested sequence)", "Nest", "چند قطعه را یک‌جا در یک «قطعهٔ ترکیبی» می‌گذارد که می‌شود بازش کرد و ویرایشش کرد.", (a) => a.op.nest(), { when: needSelection, words: ["nest", "nested", "compound", "تودرتو", "ترکیبی"] }),
  F("clip.multicam", "clip", "ساختار", "مولتی‌کم (چند دوربین)", "Multicamera", "چند زاویه را هم‌گام می‌کند و با کلیدهای ۱ تا ۹ بینشان برش می‌زنید.", (a) => a.reveal("pro", "sec-multicam"), { words: ["multicam", "multi camera", "چند دوربین", "زاویه"] }),
  F("clip.beat-cut", "clip", "ساختار", "قطعِ خودکار روی ضربِ موسیقی", "Beat-synced cut", "برش‌ها را روی ضرب‌های موسیقی می‌نشاند.", (a) => a.reveal("pro", "sec-beats"), { words: ["beat", "ضرب", "ریتم", "sync"] }),
  F("clip.close-sequence", "clip", "ساختار", "بستنِ توالیِ بازشده", "Close nested sequence", "از توالیِ تودرتو به پروژهٔ اصلی برمی‌گردد.", (a) => a.op.closeSequence(), { when: (a) => (a.path.length ? null : "توالیِ تودرتویی باز نیست"), words: ["close", "exit nested", "بستن"] }),
  // ───────────────────────────── سکانس
  F("seq.add-video", "sequence", "ترک‌ها", "افزودنِ ترکِ تصویر", "Add video track", "یک ترکِ تصویرِ تازه بالای ترک‌های دیگر.", (a) => a.apply("ترکِ تصویر", (pr) => addTrack(pr, "video")), { words: ["add track", "layer", "لایه", "ترک", "V2"] }),
  F("seq.add-audio", "sequence", "ترک‌ها", "افزودنِ ترکِ صدا", "Add audio track", "یک ترکِ صدای تازه.", (a) => a.apply("ترکِ صدا", (pr) => addTrack(pr, "audio")), { words: ["add track", "ترک", "A2", "audio"] }),
  F("seq.add-text", "sequence", "ترک‌ها", "افزودنِ ترکِ متن", "Add title track", "یک ترکِ متنِ تازه برای تیتر و زیرنویس.", (a) => a.apply("ترکِ متن", (pr) => addTrack(pr, "text")), { words: ["add track", "title", "متن", "ترک"] }),
  F("seq.format", "sequence", "تنظیمِ سکانس", "قابِ سکانس (اندازه و فریم)", "Sequence settings", "قاب را انتخاب کنید: ریلز ۹:۱۶، پست ۴:۵، مربع، افقی؛ و فریم بر ثانیه.", (a) => a.click("format-select", "out"), { words: ["sequence settings", "resolution", "fps", "aspect", "قاب", "اندازه", "نسبت"] }),
  F("seq.go-start", "sequence", "حرکت", "رفتن به ابتدا", "Go to start", "سرِ پخش را به ثانیهٔ صفر می‌برد.", (a) => a.seek(0), { keys: "Home", legacy: true, words: ["home", "start", "اول"] }),
  F("seq.go-end", "sequence", "حرکت", "رفتن به انتها", "Go to end", "سرِ پخش را به آخرِ پروژه می‌برد.", (a) => a.seek(projectLength(a.project)), { keys: "End", legacy: true, words: ["end", "آخر"] }),
  F("seq.prev-edit", "sequence", "حرکت", "برشِ قبلی", "Previous edit point", "سرِ پخش به نزدیک‌ترین لبه یا نشانگرِ قبلی می‌پرد.", (a) => a.op.gotoEdit(-1), { keys: "ArrowUp", legacy: true, words: ["previous", "edit point", "قبلی"] }),
  F("seq.next-edit", "sequence", "حرکت", "برشِ بعدی", "Next edit point", "سرِ پخش به نزدیک‌ترین لبه یا نشانگرِ بعدی می‌پرد.", (a) => a.op.gotoEdit(1), { keys: "ArrowDown", legacy: true, words: ["next", "edit point", "بعدی"] }),
  F("seq.step-back", "sequence", "حرکت", "یک فریم عقب", "Step back", "یک فریم به عقب.", (a) => a.step(-1), { keys: "ArrowLeft", legacy: true, words: ["frame", "فریم"] }),
  F("seq.step-fwd", "sequence", "حرکت", "یک فریم جلو", "Step forward", "یک فریم به جلو.", (a) => a.step(1), { keys: "ArrowRight", legacy: true, words: ["frame", "فریم"] }),
  F("seq.back-sec", "sequence", "حرکت", "یک ثانیه عقب", "Back 1 second", "یک ثانیه به عقب.", (a) => a.seek(a.time - 1), { keys: "Shift+ArrowLeft", legacy: true, words: ["ثانیه"] }),
  F("seq.fwd-sec", "sequence", "حرکت", "یک ثانیه جلو", "Forward 1 second", "یک ثانیه به جلو.", (a) => a.seek(a.time + 1), { keys: "Shift+ArrowRight", legacy: true, words: ["ثانیه"] }),
  F("seq.play", "sequence", "حرکت", "پخش / توقف", "Play / pause", "پخش یا توقفِ پیش‌نمایش.", (a) => a.togglePlay(), { keys: "Space", legacy: true, on: (a) => a.playing, words: ["play", "pause", "پخش", "توقف", "اجرا"] }),
  F("seq.play-back", "sequence", "حرکت", "عقب‌رفتن (J)", "Play backward", "پخش به عقب؛ دوباره بزنید تا سریع‌تر شود.", (a) => a.setRate(-1), { keys: "J", legacy: true, words: ["rewind", "shuttle", "عقب"] }),
  F("seq.play-fwd", "sequence", "حرکت", "جلورفتنِ سریع (L)", "Play faster", "پخش سریع‌تر؛ هر بار دو برابر تا چهار برابر.", (a) => a.setRate(1), { keys: "L", legacy: true, words: ["shuttle", "fast forward", "سریع"] }),
  F("seq.pause", "sequence", "حرکت", "توقف (K)", "Pause", "پخش را می‌ایستاند.", (a) => { if (a.playing) a.togglePlay(); }, { keys: "K", legacy: true, words: ["stop", "توقف"] }),
  // ───────────────────────────── نشانگر
  F("marker.in", "marker", "ورودی و خروجی", "گذاشتنِ ورودی (In)", "Mark in", "ابتدای بازهٔ کار را روی سرِ پخش می‌گذارد.", (a) => a.apply("ورودی", (pr) => ({ ...pr, inout: { in: a.time, out: Math.max(pr.inout?.out ?? a.time + 5, a.time + 0.1) } })), { keys: "I", legacy: true, words: ["mark in", "in point", "شروع بازه"] }),
  F("marker.out", "marker", "ورودی و خروجی", "گذاشتنِ خروجی (Out)", "Mark out", "انتهای بازهٔ کار را روی سرِ پخش می‌گذارد.", (a) => a.apply("خروجی", (pr) => ({ ...pr, inout: { in: Math.min(pr.inout?.in ?? 0, Math.max(0, a.time - 0.1)), out: a.time } })), { keys: "O", legacy: true, words: ["mark out", "out point", "پایان بازه"] }),
  F("marker.mark-clip", "marker", "ورودی و خروجی", "ورودی/خروجی روی قطعهٔ انتخاب‌شده", "Mark clip", "بازهٔ کار را دقیقاً برابرِ قطعهٔ انتخاب‌شده می‌کند.", (a) => a.apply("بازه = قطعه", (pr) => ({ ...pr, inout: { in: a.selected!.clip.at, out: clipEnd(a.selected!.clip) } })), { keys: "X", when: needClip, words: ["mark clip", "select range"] }),
  F("marker.clear-inout", "marker", "ورودی و خروجی", "پاک‌کردنِ ورودی و خروجی", "Clear in and out", "بازهٔ کار را برمی‌دارد.", (a) => a.apply("پاک‌کردنِ ورودی/خروجی", (pr) => ({ ...pr, inout: null })), { keys: "Alt+X", legacy: true, when: (a) => (a.project.inout ? null : "بازه‌ای گذاشته نشده است"), words: ["clear in out"] }),
  F("marker.extract", "marker", "ورودی و خروجی", "برداشتنِ بازه با بستنِ فاصله (Extract)", "Extract", "بازهٔ ورودی–خروجی را از همهٔ ترک‌ها برمی‌دارد و فاصله را می‌بندد.", (a) => a.apply("برداشتنِ بازه", (pr) => liftRange(pr, pr.inout!.in, pr.inout!.out, true)), { when: needInOut, words: ["extract", "ripple delete", "حذف بازه"] }),
  F("marker.lift", "marker", "ورودی و خروجی", "برداشتنِ بازه بدونِ بستنِ فاصله (Lift)", "Lift", "بازهٔ ورودی–خروجی را برمی‌دارد و جایش خالی می‌ماند.", (a) => a.apply("برداشتنِ بازه (بی‌ریپل)", (pr) => liftRange(pr, pr.inout!.in, pr.inout!.out, false)), { when: needInOut, words: ["lift", "حذف بازه"] }),
  F("marker.add", "marker", "نشانگر", "افزودنِ نشانگر", "Add marker", "یک نشانگر در سرِ پخش می‌گذارد (برش‌ها به آن می‌چسبند).", (a) => a.apply("نشانگر", (pr) => addMarker(pr, a.time, "")), { keys: "M", legacy: true, words: ["marker", "نشان", "علامت"] }),
  F("marker.chapter", "marker", "نشانگر", "افزودنِ نشانگرِ فصل", "Add chapter marker", "یک نشانگرِ بنفش که فصلِ ویدیو را مشخص می‌کند.", (a) => a.apply("نشانگرِ فصل", (pr) => addMarker(pr, a.time, "فصل", "chapter")), { words: ["chapter", "فصل"] }),
  F("marker.next", "marker", "نشانگر", "نشانگرِ بعدی", "Go to next marker", "سرِ پخش به نشانگرِ بعدی می‌پرد.", (a) => { const t = (a.project.markers ?? []).map((m) => m.t).filter((x) => x > a.time + 0.02).sort((x, y) => x - y)[0]; if (t !== undefined) a.seek(t); else a.notice("نشانگرِ بعدی نیست."); }, { keys: "Shift+M", when: (a) => ((a.project.markers ?? []).length ? null : "نشانگری نیست"), words: ["next marker"] }),
  F("marker.prev", "marker", "نشانگر", "نشانگرِ قبلی", "Go to previous marker", "سرِ پخش به نشانگرِ قبلی می‌پرد.", (a) => { const t = (a.project.markers ?? []).map((m) => m.t).filter((x) => x < a.time - 0.02).sort((x, y) => y - x)[0]; if (t !== undefined) a.seek(t); else a.notice("نشانگرِ قبلی نیست."); }, { keys: "Ctrl+Shift+M", when: (a) => ((a.project.markers ?? []).length ? null : "نشانگری نیست"), words: ["previous marker"] }),
  F("marker.beats", "marker", "نشانگر", "علامت‌گذاریِ ضرب‌های موسیقی", "Beat markers", "ضرب‌های یک موسیقی را نشانگر می‌کند تا برش‌ها روی ضرب بنشینند.", (a) => a.op.beats(), { when: needMedia, words: ["beats", "bpm", "ریتم", "ضرب"] }),
  F("marker.clear-beats", "marker", "نشانگر", "پاک‌کردنِ نشانگرهای ضرب", "Clear beat markers", "فقط نشانگرهای ضرب را برمی‌دارد.", (a) => a.apply("پاک‌کردنِ ضرب‌ها", (pr) => clearMarkers(pr, "beat")), { when: (a) => ((a.project.markers ?? []).some((m) => m.kind === "beat") ? null : "نشانگرِ ضربی نیست"), words: ["clear markers"] }),
  F("marker.clear-all", "marker", "نشانگر", "پاک‌کردنِ همهٔ نشانگرها", "Clear all markers", "همهٔ نشانگرها را برمی‌دارد.", (a) => a.apply("پاک‌کردنِ نشانگرها", (pr) => clearMarkers(pr)), { when: (a) => ((a.project.markers ?? []).length ? null : "نشانگری نیست"), words: ["clear markers", "حذف"] }),
];

// جلوگیری از هشدارِ «import بی‌استفاده» برای کمک‌هایی که فقط در بعضی ورودی‌ها لازم می‌شوند
void withLinked;
void needVisual;
