/**
 * «مدل سه‌بعدی از عکس محصول»: از یک یا چند عکسِ محصول مدلِ سه‌بعدیِ تمیز و بافت‌دار بسازید (Blender + هوش مصنوعی روی کارتِ گرافیکِ سرورِ پردازش)،
 * نتیجه را ببینید (نمایشگرِ سه‌بعدی، ویدیوی چرخان، چهار زاویه)، کیفیتش را با حکمِ فارسی بسنجید و در NM به کار ببرید (پوستر/ریل، صحنهٔ ویدیوی سه‌بعدی، سایت و AR).
 * نمادهای اصلی: default Product3DPage().
 * وابسته به: api/client.ts، components/Icon.tsx، components/ui.tsx، features/content/product3d/api.ts، features/content/product3d/ModelViewer.tsx.
 * استفاده می‌شود در: App.tsx.
 */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";

import { errorMessage, fetchAllPages } from "../../../api/client";
import Icon from "../../../components/Icon";
import { Alert, Badge, Button, Card, EmptyState, ErrorBox, Field, Input, PageHeader, SectionTitle, Select, Spinner, fa } from "../../../components/ui";
import { Product } from "../../../types";
import { CreateBody, Model, ModelDetail, NodeStatus, Presets, Qc, SizeHint, parseDim, product3dApi, sizeText, stateTone, verdictTone } from "./api";
import ModelViewer from "./ModelViewer";

const POLL_ACTIVE_MS = 3000;
const POLL_IDLE_MS = 20000;

/**
 * «مدل سه‌بعدی از عکس محصول» — صفحهٔ کامل: وضعیتِ سرورِ پردازش، فرمِ ساخت، فهرستِ مدل‌ها و جزئیاتِ مدلِ بازشده.
 * کارِ سنگین روی سرورِ پردازش است؛ اگر خاموش باشد کار در صف می‌ماند و با روشن‌شدنش خودکار اجرا می‌شود (و این‌جا دلیلِ انتظار نوشته می‌شود).
 */
export default function Product3DPage() {
  const { id: storeId = "" } = useParams<{ id: string }>();
  const [params, setParams] = useSearchParams();
  const productFilter = params.get("product") ? Number(params.get("product")) : null;
  const [models, setModels] = useState<Model[]>([]);
  const [presets, setPresets] = useState<Presets | null>(null);
  const [status, setStatus] = useState<NodeStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState<number | null>(null);
  const [detail, setDetail] = useState<ModelDetail | null>(null);

  const load = useCallback(() => {
    product3dApi
      .overview(storeId, productFilter)
      .then((d) => {
        setModels(d.models);
        setPresets(d.presets);
        setStatus(d.status);
        setError(null);
      })
      .catch((e) => setError(errorMessage(e)));
  }, [storeId, productFilter]);
  useEffect(load, [load]);

  const anyActive = models.some((m) => m.active) || !!detail?.active || !!detail?.pulls.some((p) => p.state === "QUEUED" || p.state === "RUNNING");
  useEffect(() => {
    const timer = window.setInterval(
      () => {
        if (document.hidden) return;
        if (anyActive) load();
        if (open) product3dApi.get(storeId, open).then(setDetail).catch(() => undefined);
        else product3dApi.status(storeId).then(setStatus).catch(() => undefined);
      },
      anyActive ? POLL_ACTIVE_MS : POLL_IDLE_MS,
    );
    return () => window.clearInterval(timer);
  }, [anyActive, load, open, storeId]);

  useEffect(() => {
    if (!open) {
      setDetail(null);
      return;
    }
    product3dApi.get(storeId, open).then(setDetail).catch((e) => setError(errorMessage(e)));
  }, [open, storeId]);

  function created(m: ModelDetail) {
    setModels((cur) => [m, ...cur.filter((x) => x.id !== m.id)]);
    setOpen(m.id);
    setDetail(m);
  }

  async function removeModel(m: Model) {
    if (!window.confirm(`«${m.title}» و فایل‌هایش (روی سایت و روی سرورِ پردازش) پاک شود؟`)) return;
    try {
      await product3dApi.remove(storeId, m.id);
      setModels((cur) => cur.filter((x) => x.id !== m.id));
      if (open === m.id) setOpen(null);
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  if (!presets && !error) {
    return (
      <Card>
        <Spinner />
      </Card>
    );
  }

  return (
    <div className="space-y-5" data-testid="product3d-page">
      <PageHeader
        title="مدل سه‌بعدی از عکس محصول"
        subtitle="یک یا چند عکسِ محصول بدهید؛ مدلِ سه‌بعدیِ تمیز و بافت‌دار با اندازهٔ واقعی می‌گیرید: GLB، USDZ (AR آیفون)، FBX، OBJ و Blender، به‌همراهِ ویدیوی چرخان و چهار زاویه برای پست."
        actions={
          productFilter ? (
            <Button variant="secondary" onClick={() => setParams({})}>
              نمایشِ همهٔ مدل‌ها
            </Button>
          ) : undefined
        }
      />
      <ErrorBox message={error} />
      {status && <NodeBanner status={status} />}
      {presets && <NewModelCard storeId={storeId} presets={presets} initialProduct={productFilter} onCreated={created} enginesReady={status?.engines_ready} />}

      <section>
        <SectionTitle>مدل‌های ساخته‌شده</SectionTitle>
        {models.length === 0 ? (
          <Card>
            <EmptyState icon="box" title="هنوز مدلی نساخته‌اید" description="از بالا یک محصول یا چند عکس انتخاب کنید و «ساخت» را بزنید." />
          </Card>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {models.map((m) => (
              <ModelCard key={m.id} m={m} selected={open === m.id} onOpen={() => setOpen(open === m.id ? null : m.id)} onRemove={() => void removeModel(m)} />
            ))}
          </div>
        )}
      </section>

      {open && detail && (
        <ModelDetailView
          storeId={storeId}
          m={detail}
          presets={presets}
          onChange={(d) => {
            setDetail(d);
            setModels((cur) => cur.map((x) => (x.id === d.id ? { ...x, ...d } : x)));
          }}
          onCreated={created}
          onError={setError}
        />
      )}
    </div>
  );
}

/** نوارِ وضعیتِ سرورِ پردازش (روشن/خاموش/در حالِ نصبِ خودکار) با متنِ فارسی. */
export function NodeBanner({ status }: { status: NodeStatus }) {
  if (status.ready) {
    const n = status.nodes.find((x) => x.online && x.ready);
    return (
      <Alert tone="ok" title="سرورِ پردازش آماده است">
        {n ? `${n.name}${n.gpu ? ` · ${n.gpu}` : ""} — موتورِ ساختِ مدل و Blender نصب است.` : ""}
        {n && !n.engines["hunyuan"] ? " مدلِ دقیق‌تر (Hunyuan3D-2) هنوز نصب نشده؛ شبانه و خودکار نصب می‌شود." : ""}
      </Alert>
    );
  }
  return (
    <Alert tone="warn" title="سرورِ پردازش هنوز آماده نیست — کارها در صف می‌مانند">
      {status.message || "کارِ شما در صف می‌ماند و وقتی سرورِ پردازش روشن و آماده شد خودکار اجرا می‌شود؛ لازم نیست چیزی بزنید."}
    </Alert>
  );
}

/**
 * فرمِ «ساختِ مدلِ تازه»: انتخابِ محصول و/یا بارگذاریِ عکس، موتور، کیفیت، متریال و اندازهٔ واقعی.
 * enginesReady (اختیاری، از وضعیتِ سرورِ پردازش): موتوری که روی هیچ گره‌ای آماده نیست قابلِ انتخاب نیست و متنِ انتظار می‌گیرد.
 */
export function NewModelCard({
  storeId,
  presets,
  initialProduct,
  onCreated,
  enginesReady,
}: {
  storeId: string;
  presets: Presets;
  initialProduct: number | null;
  onCreated: (m: ModelDetail) => void;
  enginesReady?: Record<string, boolean>;
}) {
  const [products, setProducts] = useState<Product[]>([]);
  const [productId, setProductId] = useState<number | null>(initialProduct);
  const [files, setFiles] = useState<File[]>([]);
  const [title, setTitle] = useState("");
  const [engine, setEngine] = useState(presets.defaults.engine);
  const [accept, setAccept] = useState(false);
  const [quality, setQuality] = useState(presets.defaults.quality);
  const [material, setMaterial] = useState(presets.defaults.material);
  const [dims, setDims] = useState<{ width: string; height: string; depth: string }>({ width: "", height: "", depth: "" });
  const [hints, setHints] = useState<SizeHint[]>([]);
  /** آیا اندازه‌های فرم را خودکار از مشخصاتِ محصول پر کرده‌ایم؟ (با عوض‌شدنِ محصول عوض/پاک می‌شوند؛ اندازهٔ واردشده یا انتخاب‌شده دست نمی‌خورد) */
  const dimsAuto = useRef(false);
  const [more, setMore] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const picker = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    fetchAllPages<Product>(`/products/?store=${storeId}`).then(setProducts).catch(() => undefined);
  }, [storeId]);
  useEffect(() => {
    if (initialProduct) setProductId(initialProduct);
  }, [initialProduct]);

  // اندازهٔ واقعی از مشخصاتِ محصول: پیشنهادها نشان داده می‌شوند و اندازه‌های بی‌ابهام (اگر فرم خالی است) خودکار پر می‌شوند
  useEffect(() => {
    setHints([]);
    if (!productId) {
      if (dimsAuto.current) {
        dimsAuto.current = false;
        setDims({ width: "", height: "", depth: "" });
      }
      return;
    }
    let alive = true;
    product3dApi
      .sizeHints(storeId, productId)
      .then((r) => {
        if (!alive) return;
        setHints(r.hints);
        const s = (v?: number) => (v ? String(v) : "");
        setDims((d) => {
          if ((d.width || d.height || d.depth) && !dimsAuto.current) return d;
          dimsAuto.current = !!(r.auto.width || r.auto.height || r.auto.depth);
          return { width: s(r.auto.width), height: s(r.auto.height), depth: s(r.auto.depth) };
        });
      })
      .catch(() => undefined);
    return () => {
      alive = false;
    };
  }, [storeId, productId]);

  /** یک پیشنهادِ اندازه را در فرم می‌گذارد: قطر ⇐ پهنا و ژرفا؛ ابعاد ⇐ هر سه؛ بقیه ⇐ همان محور. */
  function applyHint(h: SizeHint, v: number) {
    const s = String(v);
    dimsAuto.current = false;
    if (h.axis === "diameter") setDims((d) => ({ ...d, width: s, depth: s }));
    else if (h.axis === "box") setDims({ width: String(h.values_cm[0]), depth: String(h.values_cm[1]), height: String(h.values_cm[2]) });
    else {
      const axis = h.axis;
      setDims((d) => ({ ...d, [axis]: s }));
    }
  }

  const eng = presets.engines.find((e) => e.key === engine);
  /** موتوری که روی هیچ سرورِ پردازشی آماده نیست (پیش‌فرض همیشه مجاز است تا کار مثلِ قبل در صف بماند). */
  const engineOff = (key: string) => !!enginesReady && enginesReady[key] === false && !presets.engines.find((e) => e.key === key)?.default;
  useEffect(() => {
    if (engineOff(engine)) setEngine(presets.engines.find((e) => e.default)?.key ?? presets.defaults.engine);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [enginesReady, engine]);
  const product = products.find((p) => p.id === productId);
  const previews = useMemo(() => files.map((f) => URL.createObjectURL(f)), [files]);
  useEffect(() => () => previews.forEach((u) => URL.revokeObjectURL(u)), [previews]);

  async function submit() {
    setError(null);
    // اندازه‌ها با رقم‌های فارسی/عربی و «٫» خوانده می‌شوند؛ متنِ غیرعددی خطای روشن می‌دهد (پیش از این بی‌صدا حذف می‌شد)
    const labels = { width: "پهنا", height: "بلندا", depth: "ژرفا" } as const;
    const bad = (["width", "height", "depth"] as const).filter((k) => {
      const v = parseDim(dims[k]);
      return v !== undefined && !(v > 0);
    });
    if (bad.length) {
      setError(`اندازهٔ «${bad.map((k) => labels[k]).join("، ")}» عددِ مثبت نیست؛ فقط عدد بنویسید (مثلاً ۱۲ یا ۱۲٫۵ سانتی‌متر).`);
      return;
    }
    setBusy(true);
    const num = (s: string) => parseDim(s);
    const body: CreateBody = {
      title: title.trim() || undefined,
      product_id: productId,
      engine,
      quality,
      material,
      accept_territory: eng?.territory ? accept : undefined,
      dims_cm: { width: num(dims.width), height: num(dims.height), depth: num(dims.depth) },
      photos: files,
    };
    try {
      const m = await product3dApi.create(storeId, body);
      setFiles([]);
      setTitle("");
      onCreated(m);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  const noPhoto = files.length === 0 && !(product && product.images && product.images.length > 0);
  return (
    <Card>
      <SectionTitle>ساختِ مدلِ تازه</SectionTitle>
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="space-y-3">
          <Field label="محصول (اختیاری)" hint="اگر عکسی بارگذاری نکنید، عکسِ اصلیِ همین محصول به کار می‌رود.">
            <Select value={productId ?? ""} onChange={(e) => setProductId(e.target.value ? Number(e.target.value) : null)} data-testid="p3d-product">
              <option value="">— بدونِ محصول (فقط عکس‌های بارگذاری‌شده) —</option>
              {products.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label={`عکس‌ها (تا ${fa(presets.limits.max_photos)} تا)`} hint="اولین عکس، نمای روبه‌رو و تمیزترین است؛ عکسِ پشت/کنار بافتِ بهتری می‌دهد. پس‌زمینهٔ ساده بهتر است.">
            <input
              ref={picker}
              type="file"
              multiple
              accept="image/*"
              data-testid="p3d-files"
              onChange={(e) => setFiles(Array.from(e.target.files ?? []).slice(0, presets.limits.max_photos))}
              className="block w-full text-sm"
            />
          </Field>
          {previews.length > 0 && (
            <div className="flex flex-wrap gap-2">
              {previews.map((u, i) => (
                <img key={u} src={u} alt={`عکس ${fa(i + 1)}`} style={{ height: 72, borderRadius: 10, border: "1px solid var(--line)" }} />
              ))}
            </div>
          )}
          <Field label="عنوان">
            <Input value={title} onChange={(e) => setTitle(e.target.value)} placeholder={product?.name || "مثلاً: شیر انشعاب ۲ اینچ"} />
          </Field>
        </div>

        <div className="space-y-3">
          <Field label="اندازهٔ واقعیِ محصول (سانتی‌متر؛ اختیاری)" hint="مدل با همین اندازه ساخته می‌شود تا در AR و صحنه‌ها درست‌اندازه دیده شود.">
            <div className="grid grid-cols-3 gap-2">
              {(["width", "height", "depth"] as const).map((k) => (
                <Input
                  key={k}
                  inputMode="decimal"
                  placeholder={{ width: "پهنا", height: "بلندا", depth: "ژرفا" }[k]}
                  value={dims[k]}
                  onChange={(e) => {
                    dimsAuto.current = false;
                    setDims({ ...dims, [k]: e.target.value });
                  }}
                  data-testid={`p3d-dim-${k}`}
                />
              ))}
            </div>
            {hints.length > 0 && (
              <div className="mt-2 space-y-1 text-xs" data-testid="p3d-size-hints">
                <div style={{ color: "var(--text-3)" }}>از مشخصاتِ محصول (برای گذاشتن در فرم بزنید):</div>
                {hints.map((h) => (
                  <div key={h.key} className="flex flex-wrap items-center gap-1">
                    <span>
                      {h.key} ⇐ {h.axis_label}:
                    </span>
                    {(h.axis === "box" ? [h.values_cm[0]] : h.values_cm).map((v) => (
                      <button
                        key={v}
                        type="button"
                        className="rounded-full px-2 py-0.5"
                        style={{ border: "1px solid var(--line)" }}
                        onClick={() => applyHint(h, v)}
                      >
                        {h.axis === "box" ? h.values_cm.map((x) => fa(String(x).replace(".", "٫"))).join(" × ") : fa(String(v).replace(".", "٫"))}
                      </button>
                    ))}
                  </div>
                ))}
              </div>
            )}
          </Field>
          <div className="grid grid-cols-2 gap-2">
            <Field label="جنس">
              <Select value={material} onChange={(e) => setMaterial(e.target.value)}>
                {presets.materials.map((m) => (
                  <option key={m.key} value={m.key}>
                    {m.label}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="کیفیت">
              <Select value={quality} onChange={(e) => setQuality(e.target.value)}>
                {presets.qualities.map((q) => (
                  <option key={q.key} value={q.key}>
                    {q.label}
                  </option>
                ))}
              </Select>
            </Field>
          </div>
          <button type="button" className="text-sm" style={{ color: "var(--brand)" }} onClick={() => setMore(!more)} aria-expanded={more}>
            {more ? "بستنِ تنظیماتِ مدل" : "تنظیماتِ مدلِ هوش مصنوعی"}
          </button>
          {more && (
            <div className="space-y-2 rounded-xl p-3" style={{ background: "var(--surface-2)" }}>
              {presets.engines.map((e) => (
                <label key={e.key} className="flex cursor-pointer items-start gap-2 text-sm" style={engineOff(e.key) ? { opacity: 0.6, cursor: "not-allowed" } : undefined}>
                  <input
                    type="radio"
                    name="engine"
                    checked={engine === e.key}
                    disabled={engineOff(e.key)}
                    onChange={() => setEngine(e.key)}
                    data-testid={`p3d-engine-${e.key}`}
                  />
                  <span>
                    <b>{e.label}</b> {e.default && <Badge tone="brand">پیش‌فرض</Badge>} <Badge>{e.license}</Badge>
                    {engineOff(e.key) && <Badge tone="warn">هنوز روی سرورِ پردازش آماده نیست</Badge>}
                    <span className="block text-xs" style={{ color: "var(--text-3)" }}>
                      {e.note}
                    </span>
                  </span>
                </label>
              ))}
              {eng?.territory && (
                <label className="flex cursor-pointer items-start gap-2 text-sm">
                  <input type="checkbox" checked={accept} onChange={(e) => setAccept(e.target.checked)} data-testid="p3d-territory" />
                  <span>تأیید می‌کنم که این مدل و خروجی‌هایش خارج از اتحادیهٔ اروپا، بریتانیا و کرهٔ جنوبی و در محدودهٔ شرطِ مجوزِ سازنده استفاده می‌شود.</span>
                </label>
              )}
            </div>
          )}
        </div>
      </div>
      <ErrorBox message={error} />
      <div className="mt-4 flex items-center gap-3">
        <Button onClick={() => void submit()} disabled={busy || noPhoto || (!!eng?.territory && !accept) || engineOff(engine)} data-testid="p3d-submit">
          {busy ? <Spinner size={16} /> : <Icon name="box" size={16} />}
          ساختِ مدلِ سه‌بعدی
        </Button>
        {noPhoto && <span className="text-xs" style={{ color: "var(--text-3)" }}>یک محصولِ دارای عکس انتخاب کنید یا عکس بارگذاری کنید.</span>}
      </div>
    </Card>
  );
}

/** کارتِ یک مدل در فهرست: پوستر، وضعیت/پیشرفت، حکمِ کیفیت و دکمه‌ها. */
export function ModelCard({ m, selected, onOpen, onRemove }: { m: Model; selected: boolean; onOpen: () => void; onRemove: () => void }) {
  return (
    <Card hover className={selected ? "ring-2" : ""}>
      <div className="flex gap-3" data-testid="p3d-card" data-state={m.state}>
        <div style={{ width: 84, height: 84, borderRadius: 12, overflow: "hidden", background: "var(--surface-2)", flexShrink: 0 }}>
          {m.poster ? <img src={m.poster} alt="" style={{ width: "100%", height: "100%", objectFit: "cover" }} /> : <Icon name="box" size={28} />}
        </div>
        <div className="min-w-0 flex-1">
          <div className="truncate font-bold">{m.title}</div>
          <div className="mt-1 flex flex-wrap items-center gap-1.5">
            <Badge tone={stateTone(m.state)}>{m.state_label}</Badge>
            <Badge>{m.engine_label}</Badge>
            {m.score != null && <Badge tone={verdictTone(m.verdict)}>{fa(Math.round(m.score))}/۱۰۰</Badge>}
            {m.attempt > 1 && <Badge tone="neutral">تلاشِ {fa(m.attempt)}</Badge>}
          </div>
          {m.active && (
            <div className="mt-2">
              <div style={{ height: 6, borderRadius: 4, background: "var(--surface-2)" }}>
                <div style={{ width: `${Math.round((m.progress || 0) * 100)}%`, height: 6, borderRadius: 4, background: "var(--brand)" }} />
              </div>
            </div>
          )}
          <div className="mt-1 line-clamp-2 text-xs" style={{ color: m.state === "FAILED" ? "var(--bad)" : "var(--text-3)" }}>
            {m.state === "FAILED" ? m.error || m.message : m.message}
          </div>
        </div>
      </div>
      <div className="mt-3 flex gap-2">
        <Button size="sm" variant="secondary" onClick={onOpen}>
          {selected ? "بستن" : "باز کردن"}
        </Button>
        <Button size="sm" variant="ghost" onClick={onRemove} aria-label="حذف">
          <Icon name="trash" size={14} />
        </Button>
      </div>
    </Card>
  );
}

/** نشانِ امتیازِ کیفیت (نوارِ ۰..۱۰۰ با حکمِ فارسی). */
export function QcCard({ qc }: { qc: Qc }) {
  const tone = verdictTone(qc.verdict);
  const color = { ok: "var(--ok)", info: "var(--brand)", warn: "var(--warn)", bad: "var(--bad)", neutral: "var(--text-3)" }[tone];
  return (
    <Card>
      <SectionTitle>کنترلِ کیفیت</SectionTitle>
      <div className="flex items-center gap-3">
        <div style={{ fontSize: 34, fontWeight: 800, color }}>{fa(Math.round(qc.score))}</div>
        <div>
          <Badge tone={tone}>{qc.verdict_fa}</Badge>
          <div style={{ height: 6, width: 180, borderRadius: 4, background: "var(--surface-2)", marginTop: 6 }}>
            <div style={{ width: `${Math.round(qc.score)}%`, height: 6, borderRadius: 4, background: color }} />
          </div>
        </div>
      </div>
      <ul className="mt-3 space-y-1.5 text-sm" data-testid="p3d-issues">
        {qc.issues.map((i, idx) => (
          <li key={idx} className="flex gap-2">
            <Icon name={i.level === "bad" ? "ban" : i.level === "warn" ? "warn" : "info"} size={15} />
            <span>{i.text}</span>
          </li>
        ))}
        {qc.issues.length === 0 && <li style={{ color: "var(--text-3)" }}>مشکلی پیدا نشد.</li>}
      </ul>
    </Card>
  );
}

/** هشدارهای پیش‌بررسیِ عکس‌های ورودی (شبیهِ طراحی، هم‌رنگِ پس‌زمینه، بیش‌ازحد نازک)؛ بی‌هشدار ⇒ هیچ. */
export function PhotoNotes({ photos }: { photos: ModelDetail["photos"] }) {
  const notes = [...new Set(photos.map((p) => p.note).filter(Boolean))];
  if (!notes.length) return null;
  return (
    <div className="mt-3" data-testid="p3d-photo-notes">
      <Alert tone="warn" title="دربارهٔ عکسِ ورودی">{notes.join(" ")}</Alert>
    </div>
  );
}

/** جزئیاتِ مدلِ بازشده: نمایشگر، ویدیو و زاویه‌ها، کیفیت و پیشنهادها، فایل‌ها، استفاده در NM. */
export function ModelDetailView({ storeId, m, presets, onChange, onCreated, onError }: { storeId: string; m: ModelDetail; presets: Presets | null; onChange: (d: ModelDetail) => void; onCreated: (d: ModelDetail) => void; onError: (s: string | null) => void }) {
  const [busy, setBusy] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [extra, setExtra] = useState<File[]>([]);
  const [accept, setAccept] = useState(false);
  const qc = m.qc && "score" in m.qc ? (m.qc as Qc) : null;
  const alt = presets?.engines.find((e) => e.key === m.alt_engine);
  /** فقط مدلِ «آماده» به کتابخانه/صحنه/نمایشِ عمومی می‌رود (مدلِ لغوشده یا در حالِ ساخت دکمهٔ خاموش می‌گیرد، نه خطای ۴۰۰). */
  const ready = m.actions_ready ?? m.state === "READY";

  async function act<T>(key: string, fn: () => Promise<T>, after?: (r: T) => void) {
    setBusy(key);
    onError(null);
    try {
      const r = await fn();
      after?.(r);
    } catch (e) {
      onError(errorMessage(e));
    } finally {
      setBusy(null);
    }
  }

  const refresh = () => product3dApi.get(storeId, m.id).then(onChange);
  const copy = (text: string) => navigator.clipboard?.writeText(text).then(() => setNote("کپی شد."));

  if (m.active) {
    return (
      <Card>
        <SectionTitle>{m.title}</SectionTitle>
        <div className="flex items-center gap-3">
          <Spinner />
          <div>
            <div className="font-bold">{m.state_label}</div>
            <div className="text-sm" style={{ color: "var(--text-3)" }}>
              {m.message}
            </div>
          </div>
        </div>
        <div style={{ height: 8, borderRadius: 4, background: "var(--surface-2)", marginTop: 12 }}>
          <div style={{ width: `${Math.round((m.progress || 0) * 100)}%`, height: 8, borderRadius: 4, background: "var(--brand)", transition: "width .4s" }} />
        </div>
        <PhotoNotes photos={m.photos} />
        <div className="mt-3">
          <Button variant="secondary" size="sm" onClick={() => void act("cancel", () => product3dApi.cancel(storeId, m.id), onChange)}>
            لغو
          </Button>
        </div>
      </Card>
    );
  }

  return (
    <div className="space-y-4" data-testid="p3d-detail">
      <div className="grid gap-4 lg:grid-cols-[3fr_2fr]">
        <Card>
          <SectionTitle>{m.title}</SectionTitle>
          {m.state === "FAILED" && <Alert tone="bad" title="ساخت ناموفق بود">{m.error}</Alert>}
          {m.glb_url && <ModelViewer src={m.glb_url} iosSrc={m.usdz_url} poster={m.poster} alt={m.title} />}
          {m.turntable_url && (
            <video src={m.turntable_url} controls loop muted playsInline style={{ width: "100%", borderRadius: 12, marginTop: 12, maxHeight: 360 }} data-testid="p3d-turntable" />
          )}
          {m.angles.length > 0 && (
            <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
              {m.angles.map((a) => (
                <a key={a.key} href={a.url ?? "#"} target="_blank" rel="noreferrer" className="block">
                  <img src={a.url ?? ""} alt={a.label} style={{ width: "100%", borderRadius: 10, border: "1px solid var(--line)" }} />
                  <span className="text-xs" style={{ color: "var(--text-3)" }}>
                    {a.label}
                  </span>
                </a>
              ))}
            </div>
          )}
          <PhotoNotes photos={m.photos} />
          <div className="mt-3 text-xs" style={{ color: "var(--text-3)" }}>
            عکس‌های ورودی:
            <span className="mr-2 inline-flex gap-1.5 align-middle">
              {m.photos.map((p, i) => (p.url ? <img key={i} src={p.url} alt="" style={{ height: 44, borderRadius: 6 }} /> : null))}
            </span>
          </div>
        </Card>

        <div className="space-y-4">
          {qc && <QcCard qc={qc} />}
          <Card>
            <SectionTitle>پیشنهادها</SectionTitle>
            <div className="space-y-2 text-sm">
              {qc?.actions.map((a, i) => (
                <div key={i} className="flex gap-2">
                  <Icon name="bulb" size={15} />
                  <span>{a.text}</span>
                </div>
              ))}
              {alt && !m.can_retry_alt && m.alt_wait && (m.state === "READY" || m.state === "FAILED") && (
                <div className="rounded-xl p-3 text-xs" style={{ background: "var(--surface-2)", color: "var(--text-3)" }} data-testid="p3d-alt-wait">
                  {m.alt_wait}
                </div>
              )}
              {alt && m.can_retry_alt && (
                <div className="space-y-1.5 rounded-xl p-3" style={{ background: "var(--surface-2)" }}>
                  <div className="font-bold">دوباره با «{alt.label}»</div>
                  <div className="text-xs" style={{ color: "var(--text-3)" }}>
                    {alt.note}
                  </div>
                  {alt.territory && (
                    <label className="flex items-start gap-2 text-xs">
                      <input type="checkbox" checked={accept} onChange={(e) => setAccept(e.target.checked)} />
                      <span>شرطِ قلمرو (خارج از اتحادیهٔ اروپا، بریتانیا و کرهٔ جنوبی) را می‌پذیرم.</span>
                    </label>
                  )}
                  <Button
                    size="sm"
                    disabled={busy === "alt" || (alt.territory && !accept)}
                    data-testid="p3d-retry-alt"
                    onClick={() => void act("alt", () => product3dApi.retry(storeId, m.id, { engine: alt.key, accept_territory: accept }), onCreated)}
                  >
                    ساختِ دوباره با {alt.label}
                  </Button>
                </div>
              )}
              <div className="space-y-1.5 rounded-xl p-3" style={{ background: "var(--surface-2)" }}>
                <div className="font-bold">عکسِ بیشتر اضافه کن</div>
                <input type="file" multiple accept="image/*" className="block w-full text-xs" onChange={(e) => setExtra(Array.from(e.target.files ?? []))} />
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={busy === "more" || extra.length === 0}
                  onClick={() => void act("more", () => product3dApi.retry(storeId, m.id, { photos: extra, engine: m.engine, accept_territory: m.engine === "hunyuan" }), (d) => {
                    setExtra([]);
                    onCreated(d);
                  })}
                >
                  ساختِ دوباره با عکس‌های بیشتر
                </Button>
              </div>
            </div>
          </Card>
        </div>
      </div>

      <Card>
        <SectionTitle>فایل‌ها</SectionTitle>
        <p className="mb-2 text-xs" style={{ color: "var(--text-3)" }}>
          فایل‌های سبک روی سایت‌اند. فایل‌های بزرگ (Blender، FBX، OBJ، GLB پرجزئیات، GIF) روی سرورِ پردازش می‌مانند؛ «دریافت» آن‌ها را برای چند روز به سایت می‌آورد.
        </p>
        <div className="overflow-x-auto">
          <table className="w-full text-sm" data-testid="p3d-files-table">
            <tbody>
              {m.files.filter((f) => !f.name.startsWith("cut_") && f.name !== "result.json").map((f) => (
                <tr key={f.name} style={{ borderTop: "1px solid var(--line)" }}>
                  <td className="py-1.5">{f.label}</td>
                  <td className="py-1.5" style={{ color: "var(--text-3)" }}>{sizeText(f.bytes)}</td>
                  <td className="py-1.5">
                    {f.url ? (
                      <a href={f.url} download className="underline">
                        دانلود
                      </a>
                    ) : (
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled={busy === "pull"}
                        onClick={() => void act("pull", () => product3dApi.pull(storeId, m.id, [f.name]), () => void refresh())}
                      >
                        دریافت از سرورِ پردازش
                      </Button>
                    )}
                    {f.where === "node" && f.why === "disk" && <span className="mr-2 text-xs" style={{ color: "var(--warn)" }}>جای سایت کم بود</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {m.pulls.filter((p) => p.state === "QUEUED" || p.state === "RUNNING" || p.state === "FAILED").map((p) => (
          <div key={p.id} className="mt-2 text-xs" style={{ color: p.state === "FAILED" ? "var(--bad)" : "var(--text-3)" }}>
            انتقال {fa(p.id)}: {p.state === "FAILED" ? p.error || p.message : p.message}
          </div>
        ))}
      </Card>

      <Card>
        <SectionTitle>استفاده در NM</SectionTitle>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="secondary"
            size="sm"
            disabled={busy === "lib" || !ready}
            data-testid="p3d-library"
            onClick={() => void act("lib", () => product3dApi.library(storeId, m.id), (r) => setNote(`زاویه‌ها${r.video ? " و ویدیوی چرخان" : ""} به کتابخانهٔ عکس و رسانهٔ ادیتور اضافه شد؛ حالا در پوستر و ریل قابل‌استفاده‌اند.`))}
          >
            افزودنِ زاویه‌ها و ویدیو به کتابخانه (برای پوستر و ریل)
          </Button>
          {m.can_up3d && (
            <Button
              variant="secondary"
              size="sm"
              disabled={busy === "up3d" || !m.glb_url || !ready}
              data-testid="p3d-up3d"
              onClick={() => void act("up3d", () => product3dApi.up3d(storeId, m.id), () => { setNote("مدل در «بسته‌های دارایی» ویدیوی سه‌بعدی نصب شد؛ در ساختنِ صحنه از «محصول» انتخابش کنید."); void refresh(); })}
            >
              گذاشتن در صحنه‌های ویدیوی سه‌بعدی
            </Button>
          )}
          {m.can_up3d && m.up3d && <Link to={`/tools/3d`} className="text-sm underline">باز کردنِ ویدیوی سه‌بعدی</Link>}
          <Button
            variant={m.is_public ? "primary" : "secondary"}
            size="sm"
            disabled={busy === "pub" || !m.glb_url || (!ready && !m.is_public)}
            data-testid="p3d-public"
            onClick={() => void act("pub", () => product3dApi.publish(storeId, m.id, !m.is_public), onChange)}
          >
            {m.is_public ? "نمایشِ عمومی روشن است (خاموش کن)" : "روشن‌کردنِ نمایشِ عمومی و کدِ جاسازی"}
          </Button>
        </div>
        {note && <div className="mt-2 text-sm" style={{ color: "var(--ok)" }}>{note}</div>}
        {m.is_public && m.embed && (
          <div className="mt-3 space-y-2 text-xs">
            <div>
              پیوندِ نمایش: <a href={m.embed.view_url} target="_blank" rel="noreferrer" className="underline" dir="ltr">{m.embed.view_url}</a>
              <Button size="sm" variant="ghost" onClick={() => copy(m.embed!.view_url)}>کپی</Button>
            </div>
            <div style={{ color: "var(--text-3)" }}>
              در سایت‌ساز و صفحهٔ فرودِ NM: بلوکِ «مدل سه‌بعدی» را بگذارید و همین پیوند را در آن بچسبانید؛ برای سایت‌های دیگر یکی از کدهای زیر.
            </div>
            {([["iframe (ساده‌ترین)", m.embed.iframe], ["model-viewer (AR و سفارشی‌سازی)", m.embed.model_viewer]] as const).map(([label, code]) => (
              <div key={label}>
                <div className="mb-1 flex items-center gap-2">
                  <b>{label}</b>
                  <Button size="sm" variant="ghost" onClick={() => copy(code)}>کپی</Button>
                </div>
                <pre dir="ltr" className="overflow-x-auto rounded-lg p-2" style={{ background: "var(--surface-2)", whiteSpace: "pre-wrap" }}>{code}</pre>
              </div>
            ))}
          </div>
        )}
      </Card>

      {m.timings && (
        <details className="text-xs" style={{ color: "var(--text-3)" }}>
          <summary className="cursor-pointer">جزئیاتِ فنی (زمان‌ها)</summary>
          <div className="mt-1" dir="ltr">
            {Object.entries(m.timings).map(([k, v]) => `${k}: ${v}s`).join(" · ")}
          </div>
        </details>
      )}
    </div>
  );
}
