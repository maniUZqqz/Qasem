/** دستورهای منو/جستجو برای ابزارهای دورِ ۱۱ (ابزارهای روی بوم خودشان از فهرستِ ابزارها می‌آیند) */
import type { Command, Host, MenuId } from "./registry";

const needLayers = (h: Host) => (h.s.layerCount > 1 ? null : "اول یک لایهٔ متن، شکل یا تصویر اضافه کنید");
const needObject = (h: Host) => (!["image", "text", "shape"].includes(h.s.activeType ?? "") ? "اول یک لایهٔ تصویر، متن یا شکل را انتخاب کنید" : h.s.activeLocked ? "لایه قفل است" : null);

type Row = [string, MenuId, string, string, string, string[], string, ((h: Host) => string | null)?];

const ROWS: Row[] = [
  ["warpMesh", "filter", "ابزارهای ویژه", "تابِ مش (خم‌کردنِ عکس)", "Warp (mesh)", ["تاب", "مش", "خم", "warp", "mesh", "bend"], "با کشیدنِ نقطه‌ها، لایه یا عکس را نرم خم کنید"],
  ["warpPuppet", "filter", "ابزارهای ویژه", "تابِ عروسکی (سنجاق)", "Puppet Warp", ["عروسکی", "سنجاق", "puppet", "pin", "pose"], "سنجاق بگذارید و یک بخش را جابه‌جا کنید؛ بقیه سرِ جایش می‌ماند"],
  ["fillOpacity", "layer", "سبک و پیدایی", "شفافیتِ پرکننده (Fill)", "Fill opacity", ["پرکننده", "توخالی", "fill opacity", "hollow"], "خودِ لایه کم‌رنگ می‌شود ولی سایه و دورخط می‌مانند", needObject],
  ["alignLayers", "layer", "چیدمان", "تراز و پخشِ چند لایه…", "Align and distribute layers", ["تراز", "پخش", "فاصله مساوی", "align", "distribute"], "چند لایه را با هم تراز کنید یا فاصله‌شان را برابر کنید", needLayers],
  ["xformAgain", "layer", "تبدیل", "تبدیلِ دوباره", "Transform Again", ["تکرار", "دوباره", "transform again", "repeat"], "آخرین جابه‌جایی/اندازه/چرخش را روی لایهٔ فعال تکرار می‌کند", needObject],
  ["xformDup", "layer", "تبدیل", "رونوشت و تبدیلِ دوباره", "Duplicate and transform again", ["رونوشت", "تکرار منظم", "step and repeat", "duplicate transform"], "یک رونوشت می‌سازد و آخرین تبدیل را رویش تکرار می‌کند (برای چیدنِ منظم)", needObject],
  ["compSave", "layer", "ترکیب‌های لایه", "ذخیرهٔ ترکیبِ لایه", "Save layer comp", ["ترکیب", "نسخه", "layer comps", "comp"], "دیده‌شدن و جای فعلیِ لایه‌ها را نگه می‌دارد", needLayers],
  ["compNext", "layer", "ترکیب‌های لایه", "ترکیبِ بعدی", "Next layer comp", ["ترکیب بعدی", "next comp"], "ترکیبِ ذخیره‌شدهٔ بعدی را نشان می‌دهد"],
  ["rulers", "view", "خط‌کش و راهنما", "خط‌کش (نمایش/پنهان)", "Rulers", ["خط کش", "اندازه", "ruler", "rulers"], "خط‌کشِ بالا و کنار؛ از رویش بکشید تا خطِ راهنما بسازید"],
  ["guidesCenter", "view", "خط‌کش و راهنما", "راهنمای وسطِ عکس", "Center guides", ["راهنما", "مرکز", "guide center"], "یک خطِ راهنمای افقی و عمودی در وسط می‌گذارد"],
  ["guidesThirds", "view", "خط‌کش و راهنما", "راهنمای سه‌قسمتی", "Thirds guides", ["راهنما", "ثلث", "guide thirds"], "خط‌های راهنما در یک‌سوم و دوسوم"],
  ["guidesShow", "view", "خط‌کش و راهنما", "نمایش/پنهان‌کردنِ راهنماها", "Show/hide guides", ["راهنما پنهان", "show guides", "hide guides"], "خط‌های راهنما را موقتاً پنهان یا آشکار می‌کند"],
  ["guidesClear", "view", "خط‌کش و راهنما", "پاک‌کردنِ همهٔ راهنماها", "Clear guides", ["حذف راهنما", "clear guides"], "همهٔ خط‌های راهنما برداشته می‌شوند"],
  ["rotRight", "view", "چرخشِ نما", "چرخاندنِ نما ۱۵° ساعتگرد", "Rotate view clockwise", ["چرخش نما", "rotate view"], "فقط نمایش می‌چرخد؛ عکس عوض نمی‌شود"],
  ["rotLeft", "view", "چرخشِ نما", "چرخاندنِ نما ۱۵° پادساعتگرد", "Rotate view counterclockwise", ["چرخش نما", "rotate view"], "فقط نمایش می‌چرخد؛ عکس عوض نمی‌شود"],
  ["rotReset", "view", "چرخشِ نما", "صاف‌کردنِ نما", "Reset view rotation", ["نمای صاف", "reset view"], "نما به حالتِ صاف برمی‌گردد"],
];

export function tools11Commands(): Command[] {
  return ROWS.map(([key, menu, group, title, en, syn, tip, enabled]) => ({
    id: `t11.${key}`, menu, group, title, en, syn, tip, enabled, run: (h: Host) => h.extra[key](),
  }));
}
