/**
 * سبکِ طراحی و قطعه‌های آمادهٔ سایت‌ساز: `StylePicker`، `ComponentsPanel`.
 * نمادهای اصلی: press()، StylePicker()، ComponentsPanel().
 * وابسته به: features/tools/studio/api.ts، features/tools/studio/builder/doc.ts،
 * features/tools/studio/C21stBrowser.tsx، features/tools/studio/builder/fields.tsx،
 * features/tools/studio/builder/types.ts.
 * استفاده می‌شود در: features/tools/studio/builder/panels.tsx،
 * frontend/tests/browser/panel-harness.tsx، frontend/tests/site-design-kit.test.tsx،
 * frontend/tests/site-style-library.test.tsx.
 */

/** سبکِ طراحی و قطعه‌های آماده در ویرایشگرِ دیداری: انتخابگرِ سبک (پوسته) و کتابخانهٔ قطعه‌ها (افزودن). */
import { CSSProperties, useEffect, useMemo, useRef, useState } from "react";

import { api, studioError } from "../api";
import type { Catalog, CompMeta, Doc } from "./doc";
import C21stBrowser from "../C21stBrowser";
import { Svg } from "./fields";
import type { StyleT, ThemeOptions, ThemeT } from "./types";

/** کشیدنِ یک آیتم از فهرست به بوم (فقط با ماوس؛ روی لمس همان «افزودن» است). */
export function press(e: React.PointerEvent, go: (x: number, y: number) => void) {
  if (e.pointerType === "touch" || e.button !== 0) return;
  const sx = e.clientX;
  const sy = e.clientY;
  /**
   * تابع «move»: جابه‌جایی.
   * ورودی: ev: PointerEvent.
   * خروجی: بدون مقدار.
   */
  const move = (ev: PointerEvent) => {
    if (Math.abs(ev.clientX - sx) + Math.abs(ev.clientY - sy) > 6) {
      cleanup();
      go(ev.clientX, ev.clientY);
    }
  };
  /**
   * تابع «cleanup»: پاک‌سازی.
   * خروجی: بدون مقدار.
   * اثر جانبی: حذف شنونده.
   */
  const cleanup = () => {
    window.removeEventListener("pointermove", move);
    window.removeEventListener("pointerup", cleanup);
  };
  window.addEventListener("pointermove", move);
  window.addEventListener("pointerup", cleanup);
}

/* ─────────── سبک ─────────── */

/** توکنِ CSSِ سبک (که به متغیرهای سایتِ مشتری اشاره دارد) ⇒ مقدارِ قابلِ نمایش در پنل با رنگ‌های خودِ سبک. */
function resolve(v: string | undefined, s: StyleT): string | undefined {
  if (!v) return undefined;
  const c = s.theme.colors;
  const out = v
    .replace(/var\(--card\)/g, c.surface)
    .replace(/var\(--line\)/g, c.line)
    .replace(/var\(--bg\)/g, c.bg)
    .replace(/var\(--ink\)/g, c.text)
    .replace(/var\(--brand-ink,#fff\)/g, c.on_primary)
    .replace(/var\(--brand\)/g, c.primary)
    .replace(/var\(--r,16px\)/g, `${s.theme.radius}px`);
  return out.includes("var(") ? undefined : out;
}

const BTN_RADIUS: Record<string, number> = { round: 99, soft: 7, square: 2 };

/**
 * کامپوننت React «StyleThumb»: بندانگشتیِ سبک.
 * ورودی‌ها (props): s.
 * خروجی: JSX.
 */
function StyleThumb({ s }: { s: StyleT }) {
  const t = s.tokens;
  const c = s.theme.colors;
  const bg = resolve(t.page_bg, s) ?? c.bg;
  const card: CSSProperties = {
    flex: 1,
    height: 26,
    background: resolve(t.card_bg, s) ?? c.surface,
    border: resolve(t.card_bd, s) ?? `1px solid ${c.line}`,
    boxShadow: resolve(t.card_sh, s),
    borderRadius: Math.min(resolve(t.card_r, s) === "0" ? 0 : s.theme.radius, 14),
    backdropFilter: resolve(t.bf, s),
  };
  return (
    <span className="nbe-style-thumb" style={{ background: bg }} aria-hidden="true">
      <i style={{ width: "52%", height: 7, borderRadius: 4, background: c.text, opacity: 0.92 }} />
      <span style={{ display: "flex", gap: 6 }}>
        <i style={card} />
        <i style={card} />
      </span>
      <i style={{ width: "34%", height: 13, borderRadius: BTN_RADIUS[s.theme.button] ?? 99, background: c.primary, boxShadow: resolve(t.btn_sh, s) }} />
    </span>
  );
}

/**
 * کامپوننت React «StylePicker»: انتخابگرِ سبک.
 * ورودی‌ها (props): slug، theme، doc، target، pageId، options، onApply.
 * هوک‌ها: useState×10، useRef×2، useMemo×2.
 * زیرکامپوننت‌ها: StyleThumb.
 * اثر جانبی: فراخوانی POST /studio/projects/{…}/builder/style/apply/.
 * خروجی: JSX.
 */
export function StylePicker({
  slug,
  theme,
  doc,
  target,
  pageId,
  options,
  onApply,
}: {
  slug: string;
  theme: ThemeT;
  doc: Doc;
  target: string;
  pageId?: number;
  options: ThemeOptions;
  onApply: (theme: ThemeT, doc: Doc | null) => void;
}) {
  const styles = options.styles ?? [];
  const [q, setQ] = useState("");
  const [group, setGroup] = useState("");
  const [tone, setTone] = useState<"" | "light" | "dark">("");
  const [limit, setLimit] = useState(24);
  const [pick, setPick] = useState<string>(theme.style ?? "");
  const [keepBrand, setKeepBrand] = useState(false);
  const [layout, setLayout] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);
  // چیدمانِ بخش‌ها پیش و پس از اعمالِ سبک (فقط در همین نشست): «برگرداندنِ پوسته» اگر چیدمان بعدش دست نخورده باشد آن را هم برمی‌گرداند.
  const docBefore = useRef<Doc | null>(null);
  const docAfter = useRef<string>("");
  const cur = styles.find((s) => s.key === pick);
  /**
   * تابع «fontName»: نامِ قلم.
   * ورودی: k: string.
   * خروجی: مقدارِ options.fonts.find((f) => f.v… یا مقدارِ k.
   */
  const fontName = (k: string) => options.fonts.find((f) => f.value === k)?.label ?? k;
  const groups = useMemo(() => Array.from(new Set(styles.map((s) => s.group ?? "عمومی"))), [styles]);
  const shown = useMemo(() => {
    const w = q.trim().toLowerCase();
    return styles.filter(
      (s) =>
        (!group || (s.group ?? "عمومی") === group) &&
        (!tone || (tone === "dark") === Boolean(s.dark)) &&
        (!w || [s.label, s.en, s.mood, s.desc, ...s.tags].some((x) => x.toLowerCase().includes(w))),
    );
  }, [styles, q, group, tone]);

  /**
   * تابع «apply»: اعمال.
   * ورودی: style: string.
   * خروجی: Promise.
   * اثر جانبی: فراخوانی POST /studio/projects/{…}/builder/style/apply/؛ تغییر state: setBusy،
   * setError، setDone.
   */
  async function apply(style: string) {
    setBusy(true);
    setError(null);
    setDone(null);
    try {
      const { data } = await api.post<{ theme: ThemeT; doc?: Doc }>(`/studio/projects/${slug}/builder/style/apply/`, {
        style,
        keep_brand: keepBrand,
        apply_layout: layout,
        theme,
        doc,
        target,
        page: pageId,
      });
      if (style && data.doc) {
        if (!theme.style || !docBefore.current) docBefore.current = doc;      // اولین سبک: چیدمانِ اصلی را نگه دار
        docAfter.current = JSON.stringify(data.doc);
      }
      onApply(data.theme, data.doc ?? null);
      setDone(
        style
          ? "سبک نشست. اگر دوست نداشتی، «برگرداندنِ پوسته به پیش از سبک» را بزن (برگرداندنِ Ctrl+Z فقط چیدمانِ بخش‌ها را برمی‌گرداند، نه رنگ و قلم را) یا سبکِ دیگری انتخاب کن."
          : "لایهٔ سبک برداشته شد؛ رنگ‌ها و قلم‌هایی که سبک گذاشته بود همان ماندند.",
      );
    } catch (err) {
      setError(studioError(err));
    } finally {
      setBusy(false);
    }
  }

  /**
   * تابع «restore»: بازیابی.
   * خروجی: Promise.
   * اثر جانبی: فراخوانی POST /studio/projects/{…}/builder/style/apply/؛ تغییر state: setBusy،
   * setError، setDone، setPick.
   */
  async function restore() {
    setBusy(true);
    setError(null);
    setDone(null);
    try {
      const { data } = await api.post<{ theme: ThemeT }>(`/studio/projects/${slug}/builder/style/apply/`, { restore: true, theme, target, page: pageId });
      const layoutUntouched = !!docBefore.current && JSON.stringify(doc) === docAfter.current;
      onApply(data.theme, layoutUntouched ? docBefore.current : null);
      docBefore.current = null;
      docAfter.current = "";
      setPick("");
      setDone(
        layoutUntouched
          ? "رنگ‌ها، قلم‌ها و چیدمانِ بخش‌ها به حالتِ پیش از سبک برگشت."
          : "رنگ‌ها و قلم‌ها به حالتِ پیش از سبک برگشت. چیدمانِ بخش‌ها دست نخورد (بعد از سبک ویرایش شده بود یا صفحه از نو باز شده بود).",
      );
    } catch (err) {
      setError(studioError(err));
    } finally {
      setBusy(false);
    }
  }

  if (!styles.length) return null;
  return (
    <section className="nbe-styles" data-testid="styles">
      <h4 className="nbe-h">سبکِ طراحی</h4>
      <p className="nbe-note">یک حس‌وحالِ آماده برای کلِ سایت: رنگ، قلم، گردی، سایه و چیدمانِ بخش‌ها. بعدش هر چیز را خودت هم عوض می‌کنی.</p>
      <input
        className="nbe-input"
        placeholder={`جست‌وجوی ${styles.length.toLocaleString("fa-IR")} سبک (شیشه‌ای، تیره، نئون، داشبورد…)`}
        value={q}
        onChange={(e) => {
          setQ(e.target.value);
          setLimit(24);
        }}
        aria-label="جست‌وجوی سبک"
        data-testid="style-search"
      />
      <div className="nbe-chips" role="tablist" data-testid="style-groups">
        <button type="button" className={!group ? "on" : ""} onClick={() => { setGroup(""); setLimit(24); }}>
          همه
        </button>
        {groups.map((g) => (
          <button key={g} type="button" className={group === g ? "on" : ""} data-group={g} onClick={() => { setGroup(g); setLimit(24); }}>
            {g}
          </button>
        ))}
        <button type="button" className={tone === "light" ? "on" : ""} onClick={() => setTone(tone === "light" ? "" : "light")}>
          روشن
        </button>
        <button type="button" className={tone === "dark" ? "on" : ""} onClick={() => setTone(tone === "dark" ? "" : "dark")}>
          تیره
        </button>
      </div>
      <p className="nbe-note" data-testid="style-count">
        {shown.length.toLocaleString("fa-IR")} سبک{shown.length > limit ? ` (${limit.toLocaleString("fa-IR")} تای اول)` : ""}
      </p>
      <div className="nbe-style-grid">
        {shown.slice(0, limit).map((s) => (
          <button
            key={s.key}
            type="button"
            className={`nbe-style ${pick === s.key ? "pick" : ""} ${theme.style === s.key ? "on" : ""}`}
            data-style={s.key}
            onClick={() => setPick(s.key)}
            title={s.desc}
          >
            <StyleThumb s={s} />
            <b>{s.label}</b>
            <small dir="ltr">{s.en}</small>
            {(s.status === "deprecated" || s.rtl === "caveats") && <em className="nbe-badge">{s.status === "deprecated" ? "الگوی قدیمی" : "راست‌به‌چپ: با احتیاط"}</em>}
          </button>
        ))}
      </div>
      {shown.length > limit && (
        <button type="button" className="nbe-add" onClick={() => setLimit(limit + 24)}>
          نمایشِ بیشتر
        </button>
      )}
      {!shown.length && <p className="nbe-note">سبکی با این جست‌وجو پیدا نشد.</p>}
      {cur && (
        <div className="nbe-style-detail" data-testid="style-detail">
          <p className="nbe-note">
            <b>{cur.mood}.</b> {cur.desc}
          </p>
          <p className="nbe-note">
            قلمِ تیتر: {fontName(cur.theme.font_head)} · قلمِ متن: {fontName(cur.theme.font_body)}
          </p>
          <p className="nbe-note" data-testid="style-source">
            {cur.source === "generated" ? "ساخته‌شده خودکار از ردیفِ" : "نوشتهٔ دست از ردیفِ"} «{cur.uiux.style_id}» در ui-ux-pro-max · جفتِ قلمِ لاتین: {cur.uiux.font_pairing ?? "—"} · پالت: {cur.uiux.palette ?? "—"}
          </p>
          <label className="nbe-toggle">
            <input type="checkbox" checked={layout} onChange={(e) => setLayout(e.target.checked)} />
            چیدمانِ بخش‌های همین صفحه هم با سبک جور شود
          </label>
          <label className="nbe-toggle">
            <input type="checkbox" checked={keepBrand} onChange={(e) => setKeepBrand(e.target.checked)} title="رنگی که پیش از اولین سبک داشتید؛ نه رنگِ سبکی که قبلاً امتحان کرده‌اید" />
            رنگِ اصلیِ برندم همان بماند
          </label>
          <div className="nbe-row">
            <button type="button" className="nbe-add" data-testid="apply-style" disabled={busy} onClick={() => void apply(cur.key)}>
              {busy ? "در حالِ اعمال…" : theme.style === cur.key ? "دوباره اعمال کن" : "اعمالِ این سبک"}
            </button>
            {theme.style && theme.style_prev && (
              <button type="button" className="nbe-add" data-testid="restore-style" disabled={busy} onClick={() => void restore()}>
                برگرداندنِ پوسته به پیش از سبک
              </button>
            )}
            {theme.style && (
              <button type="button" className="nbe-link danger" disabled={busy} onClick={() => void apply("")} title="فقط لایهٔ سبک برداشته می‌شود؛ رنگ‌ها و قلم‌هایی که سبک گذاشته همان می‌مانند (برای برگشتنِ کامل «برگرداندنِ پوسته به پیش از سبک» را بزنید)">
                برداشتنِ سبک
              </button>
            )}
          </div>
        </div>
      )}
      {error && <p className="nbe-warn">{error}</p>}
      {done && <p className="nbe-note">{done}</p>}
      <p className="nbe-note nbe-attrib">
        همهٔ سبک‌ها از کلِ داده‌های ui-ux-pro-max-skill (مجوز MIT، Next Level Builder) ساخته یا الهام گرفته‌اند؛ تباینِ رنگ، قلمِ فارسی‌پذیر و راست‌به‌چپ برای هرکدام آزموده شده. همهٔ داده‌ها را در «سایت‌ساز ⇐ منبع‌های طراحی» ببین.
      </p>
    </section>
  );
}

/* ─────────── قطعه‌های آماده ─────────── */
type Preview = { key: string; html: string; base_css: string; page_css: string; title: string; src: CompMeta["src"] };

/**
 * تابع «originLabel»: برچسبِ مبدأ.
 * ورودی: src: CompMeta["src"].
 * خروجی: string.
 */
function originLabel(src: CompMeta["src"]): string {
  return src.origin === "adapted" ? `بازنویسی‌شده از ${src.library} · ${src.license}` : "طراحیِ خودمان";
}

/**
 * کامپوننت React «ComponentsPanel»: پنلِ components.
 * ورودی‌ها (props): catalog، target، theme، slug، onAdd، onDragStart، onAddC21.
 * هوک‌ها: useState×6، useMemo×1، useEffect×1.
 * زیرکامپوننت‌ها: C21stBrowser.
 * اثر جانبی: فراخوانی GET /studio/projects/{…}/builder/components/{…}….
 * خروجی: JSX.
 */
export function ComponentsPanel({
  catalog,
  target,
  theme,
  slug,
  onAdd,
  onDragStart,
  onAddC21,
}: {
  catalog: Catalog;
  target: string;
  theme: ThemeT;
  slug: string;
  onAdd: (type: string) => void;
  onDragStart: (type: string, x: number, y: number) => void;
  onAddC21?: (key: string, withAi?: boolean) => void | string | Promise<void | string>;
}) {
  const meta = catalog.components;
  const [q, setQ] = useState("");
  const [cat, setCat] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const [prev, setPrev] = useState<Preview | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [src, setSrc] = useState<"own" | "c21">("own");

  const items = useMemo(() => {
    const word = q.trim();
    const rows = (meta?.items ?? []).filter(
      (c) => c.scope.includes(target) && (!cat || c.cat === cat) && (!word || c.label.includes(word) || c.desc.includes(word) || c.tags.some((t) => t.includes(word))),
    );
    const style = theme.style;
    return style ? [...rows].sort((a, b) => Number(b.styles.includes(style)) - Number(a.styles.includes(style))) : rows;
  }, [meta, q, cat, target, theme.style]);

  useEffect(() => {
    if (!open) {
      setPrev(null);
      return;
    }
    let live = true;
    setErr(null);
    api
      .get<Preview>(`/studio/projects/${slug}/builder/components/${open}/preview/`, { params: theme.style ? { style: theme.style } : {} })
      .then((r) => live && setPrev(r.data))
      .catch((e) => live && setErr(studioError(e)));
    return () => {
      live = false;
    };
  }, [open, slug, theme.style]);

  if (!meta) return <p className="nbe-note">فهرستِ قطعه‌ها نیامد.</p>;
  const cats = meta.categories.filter((c) => (meta.items ?? []).some((i) => i.cat === c.key && i.scope.includes(target)));
  if (src === "c21") {
    return (
      <div data-testid="components">
        <div className="nbe-chips" role="tablist">
          <button type="button" onClick={() => setSrc("own")}>قطعه‌های ما</button>
          <button type="button" className="on" data-testid="src-c21">کاتالوگِ 21st.dev</button>
        </div>
        <C21stBrowser mode="manual" slug={slug} theme={theme} onAddNearest={onAdd} onAddC21={onAddC21} />
      </div>
    );
  }
  return (
    <div data-testid="components">
      <div className="nbe-chips" role="tablist">
        <button type="button" className="on">قطعه‌های ما</button>
        <button type="button" data-testid="src-c21" onClick={() => setSrc("c21")}>کاتالوگِ 21st.dev</button>
      </div>
      <input className="nbe-input" placeholder="جست‌وجوی قطعه…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="جست‌وجوی قطعه" />
      <div className="nbe-chips" role="tablist">
        <button type="button" className={!cat ? "on" : ""} onClick={() => setCat("")}>
          همه
        </button>
        {cats.map((c) => (
          <button key={c.key} type="button" className={cat === c.key ? "on" : ""} data-cat={c.key} onClick={() => setCat(c.key)}>
            {c.label}
          </button>
        ))}
      </div>
      <div className="nbe-parts">
        {items.map((c) => (
          <div key={c.key} className={`nbe-part ${open === c.key ? "open" : ""}`} data-part={c.key}>
            <button type="button" className="nbe-part-main" onPointerDown={(e) => press(e, (x, y) => onDragStart(c.type, x, y))} onClick={() => onAdd(c.type)} title="روی صفحه بکش یا بزن تا اضافه شود">
              <b>{c.label}</b>
              <small>{c.desc}</small>
            </button>
            <div className="nbe-part-foot">
              {theme.style && c.styles.includes(theme.style) && <em className="nbe-badge ok">جورِ این سبک</em>}
              <span className="nbe-badge" title={c.src.origin === "adapted" ? `${c.src.copyright} — ${c.src.license}` : "بی‌کدِ شخصِ ثالث"}>
                {originLabel(c.src)}
              </span>
              <button type="button" className="nbe-link" onClick={() => setOpen(open === c.key ? null : c.key)}>
                {open === c.key ? "بستن" : "پیش‌نمایش"}
              </button>
            </div>
            {open === c.key && (
              <div className="nbe-part-prev">
                {err && <p className="nbe-warn">{err}</p>}
                {!prev && !err && <p className="nbe-note">در حالِ ساختنِ پیش‌نمایش…</p>}
                {prev && prev.key === c.key && (
                  <>
                    <iframe
                      title={`پیش‌نمایشِ ${c.label}`}
                      sandbox="allow-same-origin"
                      className="nbe-part-frame"
                      srcDoc={`<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>${prev.base_css}\n${prev.page_css}\nbody{margin:0;background:var(--bg)}</style></head><body>${prev.html}</body></html>`}
                    />
                    <div className="nbe-row">
                      <button type="button" className="nbe-add" onClick={() => onAdd(c.type)}>
                        افزودن به صفحه
                      </button>
                      {prev.src.source_url && (
                        <a className="nbe-link" href={prev.src.source_url} target="_blank" rel="noopener noreferrer" dir="ltr">
                          منبع و مجوز ({prev.src.license})
                        </a>
                      )}
                      {prev.src.listing_url && (
                        <a className="nbe-link" href={prev.src.listing_url} target="_blank" rel="noopener noreferrer" dir="ltr">
                          21st.dev
                        </a>
                      )}
                    </div>
                  </>
                )}
              </div>
            )}
          </div>
        ))}
        {!items.length && <p className="nbe-note">قطعه‌ای با این جست‌وجو پیدا نشد.</p>}
      </div>
      <p className="nbe-note">قطعه را بکش و روی صفحه بینداز، یا روی آن بزن. متن‌ها نمونه‌اند؛ روی هر نوشته بزن و متنِ خودت را بنویس.</p>
    </div>
  );
}

export { Svg };
