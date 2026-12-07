/**
 * کمکِ پیدا کردنِ کدِ HS: جست‌وجو با نام (فارسی/انگلیسی) یا کد، و گشتن در درختِ «بخش ⇐ فصل ⇐ سرفصل»؛ با
 * امکانِ انتخابِ یک کد (برای پرکردنِ فیلدِ کالا) و هشدارِ «ترجمهٔ خلاصه، متنِ رسمی را از تعرفه بخوانید».
 * نمادهای اصلی: HsBrowser()، HsField()، hsPickerModal.
 * وابسته به: features/trade/{api,ui,format}.
 * استفاده می‌شود در: ProductsPage.tsx (تبِ «مرورگر HS» و فیلدِ کدِ HS در فرمِ کالا) و MarketPage.tsx.
 * API (سراسری): GET /trade/hs/sections|chapters|headings|search/.
 */

import { useEffect, useState } from "react";

import { cleanCodeInput } from "../../components/numberInput";
import { Button, Input } from "../../components/ui";
import { get, useLoad, type Rec } from "./api";
import { Modal, Muted } from "./ui";

/** مرورگر و جست‌وجوی HS. `onPick(code)` اگر داده شود دکمهٔ «انتخاب» کنارِ هر سرفصل می‌آید. */
export default function HsBrowser({ onPick, compact = false }: { onPick?: (code: string, name: string) => void; compact?: boolean }) {
  const [q, setQ] = useState("");
  const [applied, setApplied] = useState("");
  const [section, setSection] = useState<string>("");
  const [chapter, setChapter] = useState<string>("");
  useEffect(() => {
    const t = window.setTimeout(() => setApplied(q.trim()), 300);
    return () => window.clearTimeout(t);
  }, [q]);
  const search = useLoad(async () => (applied.length >= 2 ? (await get<{ results: Rec[] }>("/trade/hs/search/", { q: applied })).results : []), [applied]);
  const sections = useLoad(() => get<Rec[]>("/trade/hs/sections/"), []);
  const chapters = useLoad(() => (section ? get<Rec[]>("/trade/hs/chapters/", { section }) : Promise.resolve([] as Rec[])), [section]);
  const headings = useLoad(() => (chapter ? get<Rec[]>("/trade/hs/headings/", { chapter }) : Promise.resolve([] as Rec[])), [chapter]);

  // انتخابِ یک کد (به والد خبر می‌دهد)
  const pick = (code: string, name: string) => onPick?.(code, name);
  // یک ردیفِ نتیجهٔ HS با دکمه‌های بازکردن/انتخاب
  const row = (code: string, fa: string, en: string, level: string, key: string, onOpen?: () => void) => (
    <div className="tr-row" key={key} data-hs={code}>
      <div className="grow">
        <div className="title">
          <b dir="ltr" className="u-num">{code}</b> — {fa || en}
          <span className="ms-2 text-xs" style={{ color: "var(--text-3)" }}>({level === "chapter" ? "فصل" : level === "section" ? "بخش" : "سرفصل"})</span>
        </div>
        {fa && en && <Muted>{en}</Muted>}
      </div>
      {onOpen && <Button size="sm" variant="ghost" type="button" onClick={onOpen}>بازکردن</Button>}
      {onPick && (level === "heading" || level === "chapter") && (
        <Button size="sm" variant="secondary" type="button" onClick={() => pick(code, fa || en)} data-testid="hs-pick">انتخاب</Button>
      )}
    </div>
  );

  return (
    <div className="space-y-3" data-testid="hs-browser">
      <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="نامِ کالا یا کد؛ مثلاً «آبپاش»، «پلی‌اتیلن»، «3917»" data-testid="hs-q" autoFocus={!compact} />
      {applied.length >= 2 ? (
        <div>
          {search.loading && <Muted>در حالِ جست‌وجو…</Muted>}
          {!search.loading && (search.data ?? []).length === 0 && <Muted>چیزی پیدا نشد؛ با واژهٔ دیگری امتحان کنید یا از درختِ پایین بگردید.</Muted>}
          {(search.data ?? []).map((r) => row(r.code, r.name_fa, r.name_en, r.level, `s-${r.level}-${r.code}`))}
        </div>
      ) : (
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-1 text-xs" style={{ color: "var(--text-3)" }}>
            <button type="button" className="u-btn u-btn-ghost u-btn-sm" onClick={() => { setSection(""); setChapter(""); }}>همهٔ بخش‌ها</button>
            {section && <><span>/</span><button type="button" className="u-btn u-btn-ghost u-btn-sm" onClick={() => setChapter("")}>بخش {section}</button></>}
            {chapter && <><span>/</span><span>فصل {chapter}</span></>}
          </div>
          {!section && (sections.data ?? []).map((s) => row(s.code, s.name_fa, s.name_en, "section", `sec-${s.code}`, () => setSection(s.code)))}
          {section && !chapter && (chapters.data ?? []).map((c) => row(c.code, c.name_fa, c.name_en, "chapter", `ch-${c.code}`, () => setChapter(c.code)))}
          {chapter && (headings.data ?? []).map((h) => row(h.code, h.name_fa, h.name_en, "heading", `hd-${h.code}`))}
        </div>
      )}
      <div className="tr-note" data-tone="warn">
        کدِ ۴رقمیِ سرفصل فقط شروعِ کار است؛ کدِ کاملِ ۸ تا ۱۰رقمیِ تعرفهٔ ایران را از تعرفهٔ جاری (گمرک/سامانهٔ جامع تجارت) بخوانید یا از ترخیص‌کار بپرسید. نام‌های فارسی ترجمهٔ خلاصه‌اند، نه متنِ رسمی.
      </div>
    </div>
  );
}

/** کادرِ کدِ HS با دکمهٔ «پیدا کردنِ کد» که مرورگرِ HS را در پنجره باز می‌کند. */
export function HsField({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const [open, setOpen] = useState(false);
  return (
    <span className="block">
      <span className="flex gap-2">
        <Input dir="ltr" style={{ textAlign: "right" }} value={value ?? ""} onChange={(e) => onChange(cleanCodeInput(e.target.value))} placeholder="8424.82" inputMode="decimal" autoComplete="off" data-field="hs_code" />
        <Button type="button" size="sm" variant="secondary" onClick={() => setOpen(true)} data-testid="hs-find">پیدا کردنِ کد</Button>
      </span>
      {open && (
        <Modal title="پیدا کردنِ کدِ HS" wide onClose={() => setOpen(false)}>
          <HsBrowser compact onPick={(code) => { onChange(code); setOpen(false); }} />
        </Modal>
      )}
    </span>
  );
}
