/**
 * «تامنیل‌ساز»: لایه‌ها، سبک‌ها، قالب‌ها و تاریخچه.
 * نمادهای اصلی: default ThumbnailMakerPage().
 * وابسته به: api/client.ts، components/ui.tsx، features/looks/LookPicker.tsx،
 * features/content/thumbs/ImagePicker.tsx، features/content/thumbs/IdeasPanel.tsx و 3 فایل دیگر.
 * استفاده می‌شود در: App.tsx.
 */

import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";

import { api, errorMessage } from "../../../api/client";
import { Alert, Badge, Button, Card, EmptyState, ErrorBox, Input, PageHeader, Select, Spinner, fa } from "../../../components/ui";
import LookPicker, { ThemeChips } from "../../looks/LookPicker";
import ImagePicker from "./ImagePicker";
import IdeasPanel from "./IdeasPanel";
import SeriesForm from "./SeriesForm";
import { HISTORY_PHONE_LIMIT, splitWarnings, visibleHistory } from "./historyUtil";
import {
  BgJob, CutoutNodeModel, Idea, LibraryAsset, Overview, Preview, Spec, ThumbItem, aspectStyle, applyIdea, defaultSpec, thumbsApi,
} from "./api";
// خانه‌ها و تب‌های dz-* مالِ ادیتورِ عکس است؛ بی این خط سبکشان فقط بعد از یک بار باز کردنِ ادیتور می‌آمد
import "../photo/designer/designer.css";
import "./thumbs.css";

type Slot = "subject" | "subject2" | "background" | "extra";
const BG_TEXTURES = [
  { key: "", label: "پیش‌فرضِ سبک" },
  { key: "halftone", label: "نقطه‌چین" },
  { key: "rays", label: "پرتوها" },
  { key: "grid", label: "شبکه" },
  { key: "stripes", label: "راه‌راه" },
  { key: "grain", label: "دانهٔ فیلم" },
];
const LOGO_POS = [
  { key: "auto", label: "خودکار" }, { key: "tl", label: "بالا-چپ" }, { key: "tr", label: "بالا-راست" },
  { key: "bl", label: "پایین-چپ" }, { key: "br", label: "پایین-راست" }, { key: "tc", label: "بالا-وسط" }, { key: "bc", label: "پایین-وسط" },
];

/**
 * تابع «isCancel»: بررسیِ اینکه لغو برقرار است یا نه (boolean).
 * ورودی: e: unknown.
 * خروجی: boolean.
 */
function isCancel(e: unknown): boolean {
  return typeof e === "object" && e !== null && (e as { code?: string }).code === "ERR_CANCELED";
}

/** عرضِ گوشی/تبلتِ کوچک (زیرِ ۹۰۰): تاریخچه کوتاه می‌شود */
function useNarrow(maxWidth = 899): boolean {
  const q = `(max-width: ${maxWidth}px)`;
  const [narrow, setNarrow] = useState(() => {
    try {
      return window.matchMedia(q).matches;
    } catch {
      return false;
    }
  });
  useEffect(() => {
    let m: MediaQueryList;
    try {
      m = window.matchMedia(q);
    } catch {
      return;
    }
    /**
     * تابع «on»: on.
     * خروجی: نتیجهٔ setNarrow().
     * اثر جانبی: تغییر state: setNarrow.
     */
    const on = () => setNarrow(m.matches);
    on();
    m.addEventListener("change", on);
    return () => m.removeEventListener("change", on);
  }, [q]);
  return narrow;
}

/** دانلود با توکنِ ورود (لینکِ ساده سرآیندِ Authorization ندارد). */
async function downloadBlob(path: string, filename: string) {
  const res = await api.get(path, { responseType: "blob" });
  const url = URL.createObjectURL(res.data as Blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 4000);
}

/**
 * کامپوننت React «ThumbnailMakerPage»: thumbnail صفحهٔ maker.
 * بدونِ props.
 * هوک‌ها: useState×28، useRef×3، useCallback×1، useEffect×5، useMemo×1؛ هوک‌های دیگر: useParams،
 * useNavigate، useSearchParams، useNarrow.
 * زیرکامپوننت‌ها: ErrorBox، Spinner، Badge، Button، PageHeader، Link، IdeasPanel، Card و 7 مورد
 * دیگر.
 * اثر جانبی: فراخوانی PATCH (نشانی پویا)؛ زمان‌بندی (setTimeout)؛ زمان‌بندی (setInterval)؛ ناوبری
 * (navigate).
 * خروجی: JSX.
 */
export default function ThumbnailMakerPage() {
  const { id = "" } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [urlParams, setSearchParams] = useSearchParams();       // «از این ایده شروع کن» (بانکِ ایده): ?format=&title=&subtitle=&kicker=
  // «استفاده در تامنیل» از صفحهٔ ماسکوت: ?subject=<شناسهٔ عکسِ کتابخانه> (+ ?title= که بالا خوانده می‌شود)؛ subject فقط یک بار اعمال و از نشانی پاک می‌شود
  const [subjectParam] = useState(() => {
    const s = Number(urlParams.get("subject") || 0);
    return s > 0 ? s : 0;
  });
  const subjectApplied = useRef(false);
  const [ov, setOv] = useState<Overview | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [spec, setSpec] = useState<Spec | null>(null);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [prevBusy, setPrevBusy] = useState(false);
  const [prevError, setPrevError] = useState<string | null>(null);
  const [assets, setAssets] = useState<Record<number, LibraryAsset>>({});
  const [picker, setPicker] = useState<Slot | null>(null);
  const [variants, setVariants] = useState(3);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [batch, setBatch] = useState<ThumbItem[]>([]);
  /** کاورِ الگوی «سریِ هم‌شکل» (فرمش باز است) */
  const [seriesOf, setSeriesOf] = useState<ThumbItem | null>(null);
  const [history, setHistory] = useState<ThumbItem[]>([]);
  const [editing, setEditing] = useState<number | null>(null);
  const [showLayers, setShowLayers] = useState(false);
  // پس‌زمینهٔ هوش مصنوعی
  const [bgPreset, setBgPreset] = useState("");
  const [bgText, setBgText] = useState("");
  const [bgJobs, setBgJobs] = useState<BgJob[]>([]);
  const [bgCount, setBgCount] = useState(2);
  const [bgBusy, setBgBusy] = useState(false);
  const [bgNote, setBgNote] = useState<string | null>(null);
  // حذفِ پس‌زمینه
  const [cutBusy, setCutBusy] = useState(false);
  const [cutMsg, setCutMsg] = useState<string | null>(null);
  const [cutModels, setCutModels] = useState<CutoutNodeModel[] | null>(null);
  const [cutJob, setCutJob] = useState<{ uid: string; slot: "subject" | "subject2" } | null>(null);
  const previewTop = useRef<HTMLDivElement>(null);
  const outputTop = useRef<HTMLDivElement>(null);
  const narrow = useNarrow();
  const [historyAll, setHistoryAll] = useState(false);

  // ---------- بارگیری
  /**
   * تابعِ پایدار (useCallback) «load»: بارگذاری.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setOv، setHistory، setSpec، setAssets و 3 مورد دیگر.
   * وابسته به: [id].
   */
  const load = useCallback(async () => {
    try {
      const o = await thumbsApi.overview(id);
      setOv(o);
      setHistory(o.items);
      setSpec((cur) => {
        if (cur) return cur;
        const wanted = urlParams.get("format") ?? "";
        const base = defaultSpec(wanted && o.formats.some((f) => f.key === wanted) ? wanted : o.default_format, "face_text");
        const fromIdea = { title: urlParams.get("title"), subtitle: urlParams.get("subtitle"), kicker: urlParams.get("kicker") };
        if (!fromIdea.title) return base;
        return { ...base, content: { ...base.content, title: fromIdea.title.slice(0, 110), subtitle: (fromIdea.subtitle ?? "").slice(0, 140), kicker: (fromIdea.kicker ?? "").slice(0, 34) } };
      });
      const lib = await thumbsApi.library(id, subjectParam || undefined).catch(() => [] as LibraryAsset[]);
      setAssets(Object.fromEntries(lib.map((a) => [a.id, a])));
      if (subjectParam && !subjectApplied.current) {
        subjectApplied.current = true;
        setSpec((cur) => {
          const base = cur ?? defaultSpec(o.default_format, "face_text");
          return { ...base, subject: { ...base.subject, asset: subjectParam, mode: "cutout", outline: true } };
        });
        setNotice("شخصیتِ برند به‌عنوانِ سوژه گذاشته شد؛ پس‌زمینه‌اش شفاف است و نیازی به «حذفِ پس‌زمینه» نیست.");
        setSearchParams({}, { replace: true });
      }
    } catch (e) {
      setLoadError(errorMessage(e));
    }
  }, [id]);

  useEffect(() => {
    void load();
  }, [load]);

  // ---------- پیش‌نمایشِ زنده (با تأخیر؛ درخواستِ کهنه لغو می‌شود)
  const specKey = useMemo(() => (spec ? JSON.stringify(spec) : ""), [spec]);
  useEffect(() => {
    if (!spec) return;
    const ctl = new AbortController();
    const t = window.setTimeout(async () => {
      setPrevBusy(true);
      try {
        const p = await thumbsApi.preview(id, spec, ctl.signal);
        setPreview(p);
        setPrevError(null);
      } catch (e) {
        if (!isCancel(e)) setPrevError(errorMessage(e));
      } finally {
        if (!ctl.signal.aborted) setPrevBusy(false);
      }
    }, 650);
    return () => {
      window.clearTimeout(t);
      ctl.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, specKey]);

  // ---------- پیگیریِ تامنیل‌های منتظرِ پس‌زمینه (خودشان کامل می‌شوند)
  const anyWaiting = [...batch, ...history].some((i) => i.waiting_bg);
  useEffect(() => {
    if (!anyWaiting) return;
    const t = window.setInterval(async () => {
      try {
        const res = await thumbsApi.items(id);
        const by = new Map(res.items.map((i) => [i.id, i]));
        setHistory(res.items);
        setBatch((cur) => cur.map((i) => by.get(i.id) ?? i));
      } catch {
        /* شبکه: دورِ بعد */
      }
    }, 6000);
    return () => window.clearInterval(t);
  }, [anyWaiting, id]);

  // ---------- پیگیریِ کارهای پس‌زمینه
  const bgActive = bgJobs.filter((j) => ["QUEUED", "RUNNING"].includes(j.state)).map((j) => j.job);
  useEffect(() => {
    if (!bgActive.length) return;
    const t = window.setInterval(async () => {
      const next = await Promise.all(bgJobs.map(async (j) => {
        if (!bgActive.includes(j.job)) return j;
        try { return { ...j, ...(await thumbsApi.bgStatus(id, j.job)) }; } catch { return j; }
      }));
      setBgJobs(next);
      const done = next.filter((j) => j.state === "READY" && j.asset);
      if (done.length) setAssets((cur) => ({ ...cur, ...Object.fromEntries(done.map((j) => [j.asset!.id, j.asset!])) }));
    }, 4000);
    return () => window.clearInterval(t);
  }, [bgActive.join(","), id]);

  // ---------- پیگیریِ برشِ سرورِ پردازش
  useEffect(() => {
    if (!cutJob) return;
    const t = window.setInterval(async () => {
      try {
        const st = await thumbsApi.cutoutStatus(id, cutJob.uid);
        setCutMsg(st.message);
        if (st.state === "ready" && st.asset) {
          setAssets((cur) => ({ ...cur, [st.asset!.id]: st.asset! }));
          setSpec((s) => (s ? (cutJob.slot === "subject" ? { ...s, subject: { ...s.subject, asset: st.asset!.id } } : { ...s, subject2: { asset: st.asset!.id } }) : s));
          setCutJob(null);
          setCutMsg("پس‌زمینه برداشته شد و عکسِ بریده جایگزین شد.");
        } else if (st.state === "failed" || st.state === "cancelled") {
          setCutJob(null);
        }
      } catch {
        /* دورِ بعد */
      }
    }, 4000);
    return () => window.clearInterval(t);
  }, [cutJob, id]);

  if (loadError) return <ErrorBox message={loadError} />;
  if (!ov || !spec) return <Spinner />;

  const fmt = ov.formats.find((f) => f.key === spec.format) ?? ov.formats[0];
  const style = ov.styles.find((s) => s.key === spec.style) ?? ov.styles[0];
  const subjectAsset = spec.subject.asset ? assets[spec.subject.asset] : undefined;
  const subject2Asset = spec.subject2.asset ? assets[spec.subject2.asset] : undefined;
  const bgAsset = spec.background.asset ? assets[spec.background.asset] : undefined;
  /**
   * تابع «set»: تنظیم.
   * ورودی: patch: Partial<Spec>.
   * خروجی: نتیجهٔ setSpec().
   * اثر جانبی: تغییر state: setSpec.
   */
  const set = (patch: Partial<Spec>) => setSpec((s) => (s ? { ...s, ...patch } : s));
  /**
   * تابع «setContent»: تنظیمِ محتوا.
   * ورودی: key: string، value: string.
   * خروجی: نتیجهٔ setSpec().
   * اثر جانبی: تغییر state: setSpec.
   */
  const setContent = (key: string, value: string) => setSpec((s) => (s ? { ...s, content: { ...s.content, [key]: value } } : s));

  /**
   * تابع «pickFor»: انتخابِ for.
   * ورودی: slot: Slot، a: LibraryAsset.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setAssets، setSpec، setPicker.
   */
  function pickFor(slot: Slot, a: LibraryAsset) {
    setAssets((cur) => ({ ...cur, [a.id]: a }));
    setSpec((s) => {
      if (!s) return s;
      if (slot === "subject") return { ...s, subject: { ...s.subject, asset: a.id } };
      if (slot === "subject2") return { ...s, subject2: { asset: a.id } };
      if (slot === "background") return { ...s, background: { ...s.background, kind: "photo", asset: a.id } };
      return { ...s, extra_assets: [...s.extra_assets.filter((x) => x !== a.id), a.id].slice(0, 4) };
    });
    setPicker(null);
  }

  /**
   * هوک React «useIdea»: ایده.
   * ورودی: idea: Idea، subject?: LibraryAsset (عکسِ کالا).
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setSpec، setNotice، setBgNote.
   */
  function useIdea(idea: Idea, subject?: LibraryAsset) {
    if (subject) setAssets((cur) => ({ ...cur, [subject.id]: subject }));
    setSpec((s) => (s ? applyIdea(s, idea, false) : s));
    setNotice(`ایدهٔ «${idea.title.replace(/\*/g, "")}» اعمال شد؛ متن‌ها را بخوانید و در صورتِ نیاز ویرایش کنید.`);
    if (idea.bg_prompt_en) setBgNote(null);
    previewTop.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  /**
   * هوک React «useStyle»: سبک.
   * ورودی: styleKey: string، format: string.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setSpec.
   */
  function useStyle(styleKey: string, format: string) {
    setSpec((s) => (s ? { ...s, style: styleKey, format } : s));
    previewTop.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  /**
   * تابع «runCutout»: اجرایِ cutout.
   * ورودی: slot: "subject" | "subject2"، model: string.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setCutBusy، setCutMsg، setError، setCutModels و 1 مورد دیگر.
   */
  async function runCutout(slot: "subject" | "subject2", model: string) {
    const a = slot === "subject" ? subjectAsset : subject2Asset;
    if (!a) return;
    setCutBusy(true);
    setCutMsg(null);
    setError(null);
    try {
      const res = await thumbsApi.cutout(id, a.id, model);
      if (res.state === "ready" && res.asset) {
        pickFor(slot, res.asset);
        setCutMsg(res.message ?? "پس‌زمینه برداشته شد.");
        setCutModels(null);
      } else if (res.state === "queued" && res.uid) {
        setCutJob({ uid: res.uid, slot });
        setCutMsg("در صفِ سرورِ پردازش؛ وقتی آماده شد خودکار جایگزین می‌شود.");
      } else {
        setCutMsg(res.message ?? "برش انجام نشد.");
        const m = await thumbsApi.cutoutModels(id).catch(() => null);
        setCutModels(m && m.node_known ? m.models : []);
      }
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setCutBusy(false);
    }
  }

  /**
   * تابع «makeBackgrounds»: ساختنِ backgrounds.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setBgBusy، setBgNote، setError، setBgJobs.
   */
  async function makeBackgrounds() {
    if (!spec) return;
    setBgBusy(true);
    setBgNote(null);
    setError(null);
    try {
      const res = await thumbsApi.bgCreate(id, {
        format: spec.format, style: spec.style, preset: bgPreset || undefined, text: bgText || undefined, count: bgCount, use_brand: spec.colors.use_brand,
        look: spec.background.look || undefined, theme: spec.colors.mood.startsWith("theme:") ? spec.colors.mood : undefined,
      });
      setBgJobs((cur) => [...res.jobs, ...cur].slice(0, 9));
      setBgNote(res.note || null);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBgBusy(false);
    }
  }

  /**
   * تابع «build»: ساختن.
   * خروجی: Promise.
   * اثر جانبی: فراخوانی PATCH (نشانی پویا)؛ تغییر state: setBusy، setError، setNotice، setBatch و 1
   * مورد دیگر؛ زمان‌بندی (setTimeout).
   */
  async function build() {
    if (!spec) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      if (editing) {
        const item = await thumbsApi.patch(id, editing, { spec });
        setBatch([item]);
        setNotice("تغییرها روی همان تامنیل اعمال شد.");
      } else {
        const hasAi = spec.background.kind === "ai" && !spec.background.asset;
        const res = await thumbsApi.render(id, {
          spec, variants, ai: hasAi ? { preset: bgPreset || undefined, text: bgText || undefined } : undefined,
        });
        setBatch(res.items);
        setNotice(`${fa(res.items.length)} نسخه ساخته شد.`);
        // نتیجه زیرِ ستون‌ها می‌آید؛ بعد از ساخت همان‌جا می‌بریمش تا نتیجه را ببیند.
        window.setTimeout(() => outputTop.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 80);
      }
      const o = await thumbsApi.items(id);
      setHistory(o.items);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  /**
   * تابع «editItem»: آیتمِ ویرایش.
   * ورودی: it: ThumbItem.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setSpec، setEditing، setNotice، setError.
   */
  async function editItem(it: ThumbItem) {
    try {
      const full = it.spec ? it : await thumbsApi.item(id, it.id);
      if (full.spec) {
        setSpec({ ...full.spec, background: full.spec.background.kind === "ai" && !full.spec.background.asset ? { ...full.spec.background, job: "" } : full.spec.background });
        setEditing(full.id);
        setNotice(`در حالِ ویرایشِ «${full.title}» — هر تغییر در پیش‌نمایش دیده می‌شود؛ «به‌روزرسانی» همان را عوض می‌کند.`);
        previewTop.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  /**
   * تابع «removeItem»: حذفِ آیتم.
   * ورودی: it: ThumbItem.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setBatch، setHistory، setEditing، setError.
   */
  async function removeItem(it: ThumbItem) {
    if (!window.confirm(`«${it.title}» پاک شود؟`)) return;
    try {
      await thumbsApi.remove(id, it.id);
      setBatch((c) => c.filter((x) => x.id !== it.id));
      setHistory((c) => c.filter((x) => x.id !== it.id));
      if (editing === it.id) setEditing(null);
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  /**
   * تابع «toEditor»: ویرایشگرِ to.
   * ورودی: it: ThumbItem.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setError؛ ناوبری (navigate).
   */
  async function toEditor(it: ThumbItem) {
    try {
      const res = await thumbsApi.openInEditor(id, it.id);
      navigate(res.url);
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  /** own = هشدارهای ویژهٔ همین نسخه (هشدارِ مشترکِ فهرست یک بار بالای فهرست می‌آید) */
  function card(it: ThumbItem, compact = false, own?: string[]) {
    return (
      <div key={it.id} className="th-card" data-testid="thumb-card">
        {it.urls.thumb ? <img src={it.urls.thumb} alt={it.title} loading="lazy" style={aspectStyle({ width: it.width || 16, height: it.height || 9 })} /> : <span className="dz-noimg" />}
        <div className="th-card-meta">
          {it.variant && <Badge tone="brand">{it.variant}</Badge>}
          <b>{it.style_title}</b>
          <span>{it.format_title}</span>
          {it.state === "WAITING_BG" && <Badge tone="warn">منتظرِ پس‌زمینه</Badge>}
          {it.state === "FAILED" && <Badge tone="bad">ناموفق</Badge>}
        </div>
        {it.variant_note && !compact && <div className="dz-muted">{it.variant_note}</div>}
        {it.message && <div className="dz-muted">{it.message}</div>}
        {(own ?? it.warnings).map((w) => <div key={w} className="dz-muted" style={{ color: "var(--warn)" }}>{w}</div>)}
        {it.urls.png && (
          <div className="th-card-actions">
            <a className="u-btn u-btn-secondary u-btn-sm" href={it.urls.png} download={`thumbnail-${it.id}.png`}>PNG</a>
            {it.urls.jpg && <a className="u-btn u-btn-secondary u-btn-sm" href={it.urls.jpg} download={`thumbnail-${it.id}.jpg`}>JPG ({fa(it.size_kb)} کیلوبایت)</a>}
            <Button size="sm" variant="secondary" onClick={() => void editItem(it)}>ویرایش</Button>
            <Button size="sm" variant="secondary" onClick={() => {
              setSeriesOf(it);
              window.setTimeout(() => outputTop.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 80);
            }}>ساختِ سری</Button>
            <Button size="sm" variant="secondary" onClick={() => void toEditor(it)}>باز کردن در ادیتور عکس</Button>
            <Button size="sm" variant="ghost" onClick={() => void downloadBlob(thumbsApi.layersUrl(id, it.id), `thumbnail-${it.id}-layers.psd`).catch((e) => setError(errorMessage(e)))}>فایل لایه‌دار</Button>
            <Button size="sm" variant="ghost" onClick={() => void removeItem(it)}>حذف</Button>
          </div>
        )}
      </div>
    );
  }

  /**
   * تابع «slotRow»: slot ردیف.
   * ورودی: label: string، asset: LibraryAsset | undefined، slot: Slot، onClear: () => void، extra?:
   * ReactNode.
   * خروجی: JSX.
   * اثر جانبی: تغییر state: setPicker.
   */
  const slotRow = (label: string, asset: LibraryAsset | undefined, slot: Slot, onClear: () => void, extra?: ReactNode) => (
    <div className="th-slot">
      {asset?.thumb ? <img src={asset.thumb} alt={asset.title} /> : <span className="th-slot-empty">+</span>}
      <div className="th-slot-body">
        <b>{asset ? asset.title || `عکس ${fa(asset.id)}` : label}</b>
        <span className="dz-muted">{asset ? `${fa(asset.width)}×${fa(asset.height)}${asset.has_alpha ? " · پس‌زمینهٔ شفاف" : ""}` : "هنوز انتخاب نشده"}</span>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="secondary" onClick={() => setPicker(slot)}>{asset ? "تعویض" : "انتخابِ عکس"}</Button>
          {asset && <Button size="sm" variant="ghost" onClick={onClear}>برداشتن</Button>}
          {extra}
        </div>
      </div>
    </div>
  );

  /**
   * تابع «cutButton»: دکمهٔ برش.
   * ورودی: slot: "subject" | "subject2"، asset: LibraryAsset | undefined.
   * خروجی: JSX یا null.
   */
  const cutButton = (slot: "subject" | "subject2", asset: LibraryAsset | undefined) =>
    asset && !asset.has_alpha ? (
      <Button size="sm" variant="secondary" disabled={cutBusy || !!cutJob} onClick={() => void runCutout(slot, "rvm")}>
        {cutBusy ? "در حالِ برش…" : "حذفِ پس‌زمینه"}
      </Button>
    ) : null;

  const isPortraitish = fmt.height > fmt.width;
  const brand = ov.brand;
  const batchW = splitWarnings(batch);
  const hist = visibleHistory(history, { phone: narrow, expanded: historyAll });
  const histW = splitWarnings(hist.shown);
  /** هشدارِ مشترکِ یک فهرست: یک بار، با شمارش */
  const sharedWarnings = (list: { text: string; count: number }[], total: number) =>
    list.length > 0 && (
      <div className="th-shared-warn" data-testid="shared-warnings">
        {list.map((w) => (
          <div key={w.text} className="dz-muted" style={{ color: "var(--warn)" }}>
            ⚠ {w.text} <span className="th-wrap">({w.count === total ? "روی همهٔ نسخه‌ها" : `روی ${fa(w.count)} نسخه`})</span>
          </div>
        ))}
      </div>
    );

  return (
    <>
      <PageHeader
        title="تامنیل‌ساز"
        subtitle="کاورِ یوتیوب، اینستاگرام، پینترست و پوسترِ فیلم — با ایده‌پردازی، نسخه‌های A/B و پس‌زمینهٔ هوش مصنوعی؛ متنِ فارسی همیشه درست و خوانا کشیده می‌شود"
        actions={<Link to={`/stores/${id}/photo-editor`} className="u-btn u-btn-secondary">ادیتور عکس</Link>}
      />
      <div className="th-root">
        {/* ───────────── کنترل‌ها */}
        <div className="th-controls">
          <IdeasPanel
            storeId={id}
            format={spec.format}
            formats={ov.formats}
            products={ov.products}
            hasBrand={ov.brand.colors.length > 0}
            onUse={useIdea}
            onUseStyle={useStyle}
          />

          <Card>
            <h2 className="th-section-title"><i>۱</i> قالب و سبک</h2>
            <div className="th-formats" role="group" aria-label="قالب">
              {ov.formats.map((f) => (
                <button key={f.key} type="button" className="th-format" aria-pressed={f.key === spec.format} onClick={() => set({ format: f.key })} title={f.note}>
                  <b>{f.title}</b>
                  <span>{fa(f.width)}×{fa(f.height)} · {f.aspect}</span>
                </button>
              ))}
            </div>
            <p className="dz-muted mt-2">{fmt.note}</p>
            <div className="th-styles mt-3" style={{ ["--th-ar" as string]: `${fmt.width} / ${fmt.height}` }}>
              {ov.styles.map((s) => (
                <button key={s.key} type="button" className="th-style" aria-pressed={s.key === spec.style} onClick={() => set({ style: s.key })} title={s.pattern}>
                  <img src={thumbsApi.sampleUrl(id, s.key, spec.format)} alt={s.title} loading="lazy" />
                  <b>{s.title}</b>
                  {s.formats.includes(spec.format) && <span className="th-rec">مناسبِ این قالب</span>}
                </button>
              ))}
            </div>
            <p className="dz-muted mt-2">{style.pattern}</p>
            {style.tips.map((t) => <p key={t} className="dz-muted">• {t}</p>)}
          </Card>

          <Card>
            <h2 className="th-section-title"><i>۲</i> متن</h2>
            <div className="th-fields">
              {style.fields.map((f) => (
                <label key={f.key} className={`dz-field ${f.key === "title" || f.key === "credits" ? "wide" : ""}`}>
                  <span>{f.label}</span>
                  <Input
                    value={spec.content[f.key as keyof Spec["content"]] ?? ""}
                    maxLength={ov.limits.text[f.key] ?? 100}
                    onChange={(e) => setContent(f.key, e.target.value)}
                    placeholder={f.key === "title" ? "مثلاً: *۷* اشتباهِ رایج در ورزش" : undefined}
                  />
                </label>
              ))}
            </div>
            <p className="dz-muted mt-2">کلمهٔ مهم را بینِ دو ستاره بگذارید تا رنگی شود: <b>*کلمه*</b> — «|» یعنی «اینجا خط را بشکن». رقم‌ها خودکار فارسی می‌شوند.</p>
          </Card>

          <Card>
            <h2 className="th-section-title"><i>۳</i> تصویرها</h2>
            <div className="flex flex-col gap-3">
              {slotRow(style.needs_second ? "سوژهٔ اول (بعد / سمتِ اول)" : style.subject === "none" ? "سوژه (اختیاری)" : "سوژه (چهره یا کالا)", subjectAsset, "subject",
                () => set({ subject: { ...spec.subject, asset: null } }), cutButton("subject", subjectAsset))}
              {style.needs_second && slotRow("سوژهٔ دوم (قبل / سمتِ دوم)", subject2Asset, "subject2", () => set({ subject2: { asset: null } }), cutButton("subject2", subject2Asset))}
              {cutMsg && <Alert tone="info"><span className="text-sm">{cutMsg}</span></Alert>}
              {cutModels && cutModels.length > 0 && (
                <div className="dz-box">
                  <b>برشِ دقیق‌تر با سرورِ پردازش (کارتِ گرافیک):</b>
                  <div className="mt-1 flex flex-wrap gap-2">
                    {cutModels.map((m) => (
                      <Button key={m.id} size="sm" variant="secondary" title={m.hint} disabled={cutBusy || !!cutJob} onClick={() => void runCutout("subject", m.id)}>
                        {m.title}
                      </Button>
                    ))}
                  </div>
                  <p className="dz-muted">اگر سرورِ پردازش خاموش باشد، درخواست در صف می‌ماند و بعداً خودکار انجام می‌شود.</p>
                </div>
              )}
              <div className="th-fields">
                <label className="dz-field">
                  <span>حالتِ سوژه</span>
                  <Select value={spec.subject.mode} onChange={(e) => set({ subject: { ...spec.subject, mode: e.target.value as Spec["subject"]["mode"] } })}>
                    <option value="auto">خودکار (بریده اگر ممکن بود)</option>
                    <option value="cutout">حتماً بریده</option>
                    <option value="photo">همان عکسِ کامل</option>
                  </Select>
                </label>
                <label className="dz-field">
                  <span>سمتِ سوژه</span>
                  <Select value={spec.subject.side} onChange={(e) => set({ subject: { ...spec.subject, side: e.target.value as Spec["subject"]["side"] } })}>
                    <option value="auto">خودکار</option>
                    <option value="left">چپ</option>
                    <option value="right">راست</option>
                  </Select>
                </label>
                <label className="dz-field wide">
                  <span>اندازهٔ سوژه</span>
                  <div className="dz-range">
                    <input type="range" min={0.6} max={1.3} step={0.05} value={spec.subject.scale} onChange={(e) => set({ subject: { ...spec.subject, scale: Number(e.target.value) } })} />
                    <b>{fa(Math.round(spec.subject.scale * 100))}٪</b>
                  </div>
                </label>
                <label className="dz-field check">
                  <input type="checkbox" checked={spec.subject.outline} onChange={(e) => set({ subject: { ...spec.subject, outline: e.target.checked } })} />
                  <span>حاشیهٔ سفیدِ دورِ سوژه</span>
                </label>
                <label className="dz-field check">
                  <input type="checkbox" checked={spec.accents.arrow} onChange={(e) => set({ accents: { ...spec.accents, arrow: e.target.checked } })} />
                  <span>فلشِ اشاره به سوژه (در سبک‌های مناسب)</span>
                </label>
              </div>
              {style.key === "pinterest_collage" && (
                <div className="dz-box">
                  <b>عکس‌های بیشتر برای کلاژ ({fa(spec.extra_assets.length)} از ۴)</b>
                  <div className="mt-1 flex flex-wrap items-center gap-2">
                    {spec.extra_assets.map((aid) => (
                      <button key={aid} type="button" className="th-bg" onClick={() => set({ extra_assets: spec.extra_assets.filter((x) => x !== aid) })} title="برای برداشتن بزنید">
                        {assets[aid]?.thumb ? <img src={assets[aid].thumb!} alt="" /> : <span className="th-bg-wait">عکس {fa(aid)}</span>}
                      </button>
                    ))}
                    {spec.extra_assets.length < 4 && <Button size="sm" variant="secondary" onClick={() => setPicker("extra")}>افزودنِ عکس</Button>}
                  </div>
                </div>
              )}
            </div>
          </Card>

          <Card>
            <h2 className="th-section-title"><i>۴</i> پس‌زمینه</h2>
            <div className="th-fields">
              <label className="dz-field">
                <span>نوع</span>
                <Select value={spec.background.kind} onChange={(e) => set({ background: { ...spec.background, kind: e.target.value as Spec["background"]["kind"] } })}>
                  <option value="auto">خودکار (رنگِ برند + بافت)</option>
                  <option value="photo">عکسِ من</option>
                  <option value="ai">هوش مصنوعی (روی کارتِ گرافیک)</option>
                </Select>
              </label>
              <label className="dz-field">
                <span>بافتِ پس‌زمینه</span>
                <Select value={spec.background.texture} onChange={(e) => set({ background: { ...spec.background, texture: e.target.value } })}>
                  {BG_TEXTURES.map((t) => <option key={t.key} value={t.key}>{t.label}</option>)}
                </Select>
              </label>
            </div>
            {spec.background.kind === "photo" && (
              <div className="mt-3">
                {slotRow("عکسِ پس‌زمینه", bgAsset, "background", () => set({ background: { ...spec.background, asset: null } }))}
              </div>
            )}
            {spec.background.kind === "ai" && (
              <div className="mt-3 flex flex-col gap-3">
                <Alert tone={ov.ai_background.possible ? (ov.ai_background.online ? "ok" : "warn") : "bad"}>
                  <span className="text-sm">{ov.ai_background.message}{ov.ai_background.model ? ` (مدل: ${ov.ai_background.model})` : ""}</span>
                </Alert>
                {ov.ai_background.selftest && ov.ai_background.selftest.message && (
                  <p className="th-selftest th-wrap" data-state={ov.ai_background.selftest.state}>
                    {ov.ai_background.selftest.message}
                  </p>
                )}
                <div className="dz-field wide">
                  <span>سبک تصویرِ پس‌زمینه (اختیاری)</span>
                  <LookPicker
                    value={spec.background.look ?? ""}
                    onChange={(l) => set({ background: { ...spec.background, look: l } })}
                    kind="THUMB_BG"
                    storeId={id}
                    hint="پس‌زمینه با این سبک ساخته می‌شود (بدونِ آدم و نوشته)؛ رنگ‌بندیِ تم را در بخشِ «رنگ، فونت و برند» انتخاب کنید."
                  />
                </div>
                <div className="th-fields">
                  <label className="dz-field">
                    <span>صحنهٔ آماده</span>
                    <Select value={bgPreset} onChange={(e) => setBgPreset(e.target.value)}>
                      <option value="">پیشنهادِ خودکارِ سبک</option>
                      {ov.bg_presets.map((p) => <option key={p.key} value={p.key}>{p.title}</option>)}
                    </Select>
                  </label>
                  <label className="dz-field">
                    <span>تعداد</span>
                    <Select value={bgCount} onChange={(e) => setBgCount(Number(e.target.value))}>
                      {[1, 2, 3].map((n) => <option key={n} value={n}>{fa(n)}</option>)}
                    </Select>
                  </label>
                  <label className="dz-field wide">
                    <span>یا خودتان توضیح بدهید (فارسی؛ به انگلیسی ترجمه می‌شود)</span>
                    <Input value={bgText} onChange={(e) => setBgText(e.target.value)} placeholder="مثلاً: باشگاهِ مدرن با نورِ گرم و پس‌زمینهٔ محو" />
                  </label>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Button size="sm" onClick={() => void makeBackgrounds()} disabled={bgBusy || !ov.ai_background.possible}>
                    {bgBusy ? "در حالِ ثبت…" : "ساختنِ پس‌زمینه"}
                  </Button>
                  <span className="dz-muted">فقط پس‌زمینه ساخته می‌شود؛ متنِ فارسی را همیشه خودِ تامنیل‌ساز می‌کشد، پس غلطِ املایی ندارد.</span>
                </div>
                {bgNote && <p className="dz-muted" style={{ color: "var(--warn)" }}>{bgNote}</p>}
                {bgJobs.length > 0 && (
                  <div className="th-bg-list">
                    {bgJobs.map((j) => (
                      j.state === "READY" && j.asset ? (
                        <button key={j.job} type="button" className="th-bg" aria-pressed={spec.background.asset === j.asset.id}
                          onClick={() => set({ background: { ...spec.background, kind: "ai", asset: j.asset!.id } })} title="انتخاب">
                          {j.asset.thumb && <img src={j.asset.thumb} alt="پس‌زمینهٔ هوش مصنوعی" />}
                        </button>
                      ) : (
                        <div key={j.job} className="th-bg">
                          <div className="th-bg-wait">{j.state === "FAILED" ? (j.error ?? "ناموفق") : j.state === "CANCELLED" ? "لغو شد" : j.message || "در صف…"}</div>
                        </div>
                      )
                    ))}
                  </div>
                )}
                {!spec.background.asset && (
                  <p className="dz-muted">اگر پس‌زمینه‌ای انتخاب نکنید، هنگامِ «ساخت» خودکار یکی ساخته می‌شود؛ تا آماده شدنش تامنیل با پس‌زمینهٔ موقت دیده می‌شود و خودش کامل می‌شود (حتی اگر سرورِ پردازش الان خاموش باشد).</p>
                )}
              </div>
            )}
            <div className="th-fields mt-3">
              <label className="dz-field">
                <span>تیره‌کردنِ پس‌زمینه</span>
                <div className="dz-range">
                  <input type="range" min={0} max={0.8} step={0.05} value={spec.background.darken} onChange={(e) => set({ background: { ...spec.background, darken: Number(e.target.value) } })} />
                  <b>{fa(Math.round(spec.background.darken * 100))}٪</b>
                </div>
              </label>
              <label className="dz-field">
                <span>محو‌کردن</span>
                <div className="dz-range">
                  <input type="range" min={0} max={30} step={1} value={spec.background.blur} onChange={(e) => set({ background: { ...spec.background, blur: Number(e.target.value) } })} />
                  <b>{fa(spec.background.blur)}</b>
                </div>
              </label>
            </div>
          </Card>

          <Card>
            <h2 className="th-section-title"><i>۵</i> رنگ، فونت و برند</h2>
            <div className="th-fields">
              <label className="dz-field check wide">
                <input type="checkbox" checked={spec.colors.use_brand} onChange={(e) => set({ colors: { ...spec.colors, use_brand: e.target.checked } })} />
                <span>
                  از رنگ‌های برندِ فروشگاه استفاده شود{" "}
                  {brand.colors.length > 0 ? <span className="th-swatches">{brand.colors.map((c) => <i key={c} style={{ background: c }} title={c} />)}</span> : <em className="dz-muted">(رنگِ برند ثبت نشده؛ رنگ‌های پیش‌فرضِ سبک)</em>}
                </span>
              </label>
              <label className="dz-field">
                <span>حال‌وهوا</span>
                <Select value={spec.colors.mood} onChange={(e) => set({ colors: { ...spec.colors, mood: e.target.value } })}>
                  <option value="">پیش‌فرضِ سبک ({style.mood_fa})</option>
                  {ov.moods.map((m) => <option key={m.key} value={m.key}>{m.title}</option>)}
                  {(ov.themes ?? []).length > 0 && (
                    <optgroup label="تم‌های رنگی">
                      {ov.themes.map((t) => <option key={t.key} value={t.key}>{t.title}</option>)}
                    </optgroup>
                  )}
                </Select>
              </label>
              {(ov.themes ?? []).length > 0 && (
                <div className="dz-field wide">
                  <span>تمِ رنگی (۲۴ پالتِ آماده)</span>
                  <ThemeChips
                    themes={ov.themes.map((t) => ({ key: t.key.replace("theme:", ""), name_fa: t.title, palette: t.palette, mood: t.mood }))}
                    value={spec.colors.mood.startsWith("theme:") ? spec.colors.mood.slice(6) : ""}
                    onChange={(k) => set({ colors: { ...spec.colors, mood: k ? `theme:${k}` : "" } })}
                  />
                  {spec.colors.mood.startsWith("theme:") && (
                    <p className="dz-muted">تم رنگ‌های برند را کنار می‌گذارد و رنگ‌ها را از همین پالت می‌گیرد؛ «رنگِ تأکید» بالا هنوز کار می‌کند. نسخه‌های A/B همین تم را نگه می‌دارند.</p>
                  )}
                </div>
              )}
              <label className="dz-field">
                <span>فونتِ عنوان</span>
                <Select value={spec.font} onChange={(e) => set({ font: e.target.value })}>
                  <option value="auto">{brand.heading_font ? "فونتِ برند" : "پیش‌فرضِ سبک"}</option>
                  {ov.fonts.map((f) => <option key={f.key} value={f.key}>{f.title}</option>)}
                </Select>
              </label>
              <label className="dz-field">
                <span>رنگِ تأکید (اختیاری)</span>
                <div className="dz-color">
                  <input type="color" value={spec.colors.accent || "#ffd400"} onChange={(e) => set({ colors: { ...spec.colors, accent: e.target.value } })} />
                  {spec.colors.accent && <Button size="sm" variant="ghost" onClick={() => set({ colors: { ...spec.colors, accent: "" } })}>خودکار</Button>}
                </div>
              </label>
              <label className="dz-field">
                <span>لوگو {brand.has_logo ? "" : "(لوگو ثبت نشده)"}</span>
                <div className="flex items-center gap-2">
                  <input type="checkbox" checked={spec.logo.show} disabled={!brand.has_logo} onChange={(e) => set({ logo: { ...spec.logo, show: e.target.checked } })} />
                  <Select value={spec.logo.position} disabled={!brand.has_logo || !spec.logo.show} onChange={(e) => set({ logo: { ...spec.logo, position: e.target.value } })}>
                    {LOGO_POS.map((p) => <option key={p.key} value={p.key}>{p.label}</option>)}
                  </Select>
                </div>
              </label>
            </div>
          </Card>
        </div>

        {/* ───────────── پیش‌نمایش و خروجی */}
        <div className="th-preview-col">
          <div className="th-sticky flex flex-col gap-3">
            <div className="th-preview-card" ref={previewTop} data-testid="preview-card">
            <Card>
              <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <h2 className="th-section-title" style={{ margin: 0 }}>پیش‌نمایش</h2>
                  <Badge tone="neutral">{fmt.title} · {fa(fmt.width)}×{fa(fmt.height)}</Badge>
                  {editing && <Badge tone="warn">در حالِ ویرایش</Badge>}
                </div>
                <label className="dz-field check" style={{ flexDirection: "row" }}>
                  <input type="checkbox" checked={spec.guides} onChange={(e) => set({ guides: e.target.checked })} />
                  <span>خطِ راهنمای حاشیهٔ امن (فقط در پیش‌نمایش، در فایلِ نهایی نمی‌افتد)</span>
                </label>
              </div>
              <div className={`th-preview-frame ${prevBusy ? "is-busy" : ""} ${isPortraitish ? "th-tall" : ""}`} style={aspectStyle(fmt)}>
                {preview ? <img src={preview.image} alt="پیش‌نمایشِ تامنیل" /> : <Spinner />}
                {prevBusy && <div className="th-preview-busy"><Spinner size={26} /></div>}
              </div>
              <ErrorBox message={prevError} />
              {preview && preview.warnings.length > 0 && (
                <div className="mt-2 flex flex-col gap-1">
                  {preview.warnings.map((w) => <div key={w} className="dz-muted" style={{ color: "var(--warn)" }}>⚠ {w}</div>)}
                </div>
              )}
              {spec.guides && fmt.avoid.length > 0 && (
                <p className="dz-muted mt-2">قرمز = جاهایی که پلتفرم رویشان چیزی می‌کشد: {fmt.avoid.map((a) => a.note).join("، ")}. (مرزها تقریبی‌اند.)</p>
              )}
              {preview && (
                <div className="mt-2">
                  <button type="button" className="dz-link" onClick={() => setShowLayers((v) => !v)}>
                    {showLayers ? "پنهان‌کردنِ لایه‌ها" : `لایه‌های طرح (${fa(preview.layers.length)})`}
                  </button>
                  {showLayers && <ul className="th-layers mt-1">{preview.layers.map((l, i) => <li key={`${l.name}-${i}`}>{l.name}</li>)}</ul>}
                </div>
              )}
            </Card>
            </div>

            <Card className="th-build-card">
              <h2 className="th-section-title"><i>۶</i> ساخت</h2>
              {notice && <div className="mb-2"><Alert tone="ok"><span className="text-sm">{notice}</span></Alert></div>}
              <ErrorBox message={error} />
              <div className="mt-1 flex flex-wrap items-end gap-3 th-build-row">
                {!editing && (
                  <label className="dz-field" style={{ minWidth: 150 }}>
                    <span>تعدادِ نسخه (A/B)</span>
                    <Select value={variants} onChange={(e) => setVariants(Number(e.target.value))}>
                      {Array.from({ length: ov.limits.max_variants }, (_, i) => i + 1).map((n) => (
                        <option key={n} value={n}>{n === 1 ? "فقط یک نسخه" : `${fa(n)} نسخه`}</option>
                      ))}
                    </Select>
                  </label>
                )}
                <Button className="th-build-go" onClick={() => void build()} disabled={busy || !hasText(spec)}>
                  {busy ? "در حالِ ساخت…" : editing ? "به‌روزرسانیِ همین تامنیل" : variants > 1 ? `ساختِ ${fa(variants)} نسخه` : "ساخت"}
                </Button>
                <div className="th-build-sub">
                {editing && <Button variant="ghost" onClick={() => { setEditing(null); setNotice(null); }}>ساختِ تامنیلِ تازه</Button>}
                <Button variant="ghost" onClick={() => set({ colors: { ...spec.colors, variation: spec.colors.variation + 1 }, seed: spec.seed + 1 })}>
                  ظاهرِ دیگر
                </Button>
                <button type="button" className="dz-link th-jump-preview" onClick={() => previewTop.current?.scrollIntoView({ behavior: "smooth", block: "start" })} data-testid="jump-preview">
                  دیدنِ پیش‌نمایش ↑
                </button>
                </div>
              </div>
              {!editing && variants > 1 && (
                <p className="dz-muted mt-2 th-ab-hint">A همین طرح است؛ B رنگ‌ها را جابه‌جا و سوژه را آن‌طرف می‌گذارد؛ C و E سبکِ دیگرِ مناسبِ همین قالب؛ D فونتِ دیگر؛ F حال‌وهوای دیگر. با هم مقایسه کنید و بهترین را بردارید.</p>
              )}
              {!hasText(spec) && <p className="dz-muted mt-2">برای ساخت دست‌کم یک متن (عنوان) بنویسید.</p>}
            </Card>
          </div>
        </div>

        {/* نتیجه و تاریخچه زیرِ هر دو ستون می‌آیند، نه داخلِ ستونِ چسبان: وگرنه کارت‌هایشان هنگامِ اسکرول روی کارتِ «ساخت» می‌افتاد (بازبینیِ ۱۱/۱۳). */}
        <div className="th-output" ref={outputTop}>
          {seriesOf && (
            <SeriesForm key={seriesOf.id} storeId={id} item={seriesOf} onClose={() => setSeriesOf(null)} onMade={(items) => {
              setBatch(items);
              setSeriesOf(null);
              setNotice(`${fa(items.length)} کاورِ هم‌شکل ساخته شد.`);
              void thumbsApi.items(id).then((o) => setHistory(o.items)).catch(() => undefined);
            }} />
          )}
          {batch.length > 0 && (
            <Card>
              <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                <h2 className="th-section-title" style={{ margin: 0 }}>نتیجه</h2>
                {batch[0].batch && batch.length > 1 && (
                  <Button size="sm" variant="secondary" onClick={() => void downloadBlob(thumbsApi.zipUrl(id, batch[0].batch), `thumbnails-${batch[0].batch}.zip`).catch((e) => setError(errorMessage(e)))}>
                    دانلودِ همهٔ نسخه‌ها (zip)
                  </Button>
                )}
              </div>
              {sharedWarnings(batchW.shared, batch.length)}
              <div className="th-results">{batch.map((it) => card(it, false, batchW.own.get(it.id)))}</div>
            </Card>
          )}

          <Card>
            <h2 className="th-section-title">تاریخچه</h2>
            {history.length === 0 ? (
              <EmptyState icon="image" title="هنوز تامنیلی نساخته‌اید" description="یک طرح بسازید تا این‌جا بماند؛ هر کدام را می‌شود دوباره ویرایش یا در ادیتور عکس باز کرد." />
            ) : (
              <>
                {sharedWarnings(histW.shared, hist.shown.length)}
                <div className="th-results" data-testid="thumb-history">{hist.shown.map((it) => card(it, true, histW.own.get(it.id)))}</div>
                {hist.hidden > 0 && (
                  <div className="mt-3 text-center">
                    <Button variant="secondary" onClick={() => setHistoryAll(true)} data-testid="history-more">
                      نمایشِ بیشتر ({fa(hist.hidden)} مورد دیگر)
                    </Button>
                  </div>
                )}
                {narrow && historyAll && history.length > HISTORY_PHONE_LIMIT && (
                  <div className="mt-3 text-center">
                    <Button variant="ghost" onClick={() => setHistoryAll(false)}>فقط آخرین {fa(HISTORY_PHONE_LIMIT)} مورد</Button>
                  </div>
                )}
              </>
            )}
          </Card>
        </div>
      </div>

      {picker && (
        <ImagePicker
          storeId={id}
          products={ov.products}
          title={picker === "background" ? "عکسِ پس‌زمینه" : picker === "extra" ? "عکسِ بیشتر برای کلاژ" : picker === "subject2" ? "سوژهٔ دوم" : "سوژه"}
          onPick={(a) => pickFor(picker, a)}
          onClose={() => setPicker(null)}
        />
      )}
    </>
  );
}

/**
 * تابع «hasText»: بررسیِ اینکه متن برقرار است یا نه (boolean).
 * ورودی: spec: Spec.
 * خروجی: boolean.
 */
function hasText(spec: Spec): boolean {
  return Object.values(spec.content).some((v) => (v ?? "").trim().length > 0);
}
