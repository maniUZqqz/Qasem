/**
 * صفحهٔ «حرکت‌ها»: جست‌وجو و فیلتر در کتابخانه، پیش‌نمایشِ ویدیویی، دیدنِ زندهٔ حرکت روی مدلِ دلخواه (با لایهٔ طبیعی‌ساز) و
 * نمایشِ مجوز و ذکرِ منبعِ هر کلیپ.
 * نمادهای اصلی: default LibraryPage()، ClipCard()، ClipDetail().
 * وابسته به: components/ui.tsx، ./api، ./MotionViewer، ./Shell.
 * استفاده می‌شود در: features/tools/motionlib/index.tsx.
 */

import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";

import { errorMessage } from "../../../api/client";
import { Alert, Badge, Button, Card, EmptyState, ErrorBox, Input, Select, Spinner } from "../../../components/ui";
import { CATEGORY_FA, downloadFile, fmtBytes, fmtDur, type Clip, type Model } from "./api";
import MotionViewer, { useClipData } from "./MotionViewer";
import { DEFAULT_NATURAL, type NaturalOptions } from "./runtime/player";
import { useMl } from "./Shell";

const QUEUE_KEY = "ml-builder-queue";

/** افزودن به صفِ حرکت‌ساز (localStorage) — حرکت‌ساز هنگامِ باز شدن آن را برمی‌دارد. */
export function queueForBuilder(slug: string) {
  const q: string[] = JSON.parse(localStorage.getItem(QUEUE_KEY) ?? "[]");
  if (!q.includes(slug)) q.push(slug);
  localStorage.setItem(QUEUE_KEY, JSON.stringify(q));
}

/** برچسبِ مجوز با رنگِ مناسب. */
function LicenceBadge({ c }: { c: Pick<Clip, "licence" | "licence_label"> }) {
  const tone = c.licence === "CC-BY-4.0" ? "warn" : c.licence === "user-upload" ? "neutral" : "ok";
  return <Badge tone={tone}>{c.licence_label}</Badge>;
}

/** کارتِ یک کلیپ: بندانگشتی، و با رفتنِ ماوس ویدیوی حلقه‌ایِ کوتاه. */
function ClipCard({ c, on, onPick }: { c: Clip; on: boolean; onPick: () => void }) {
  const [hover, setHover] = useState(false);
  return (
    <button type="button" className={"ml-card" + (on ? " ml-card-on" : "")} onClick={onPick} onMouseEnter={() => setHover(true)} onMouseLeave={() => setHover(false)} aria-pressed={on}>
      <div className="ml-card-media">
        {hover && c.preview ? (
          <video src={c.preview} autoPlay loop muted playsInline />
        ) : c.thumb ? (
          <img src={c.thumb} alt="" loading="lazy" />
        ) : (
          <div className="ml-card-empty">بدونِ تصویر</div>
        )}
        {c.loopable && <span className="ml-card-loop">حلقه</span>}
      </div>
      <div className="ml-card-body">
        <div className="ml-card-title">{c.name_fa}</div>
        <div className="ml-card-meta">
          <span>{c.category_fa}</span>
          <span>{fmtDur(c.duration)}</span>
        </div>
        <div className="ml-card-meta">
          <LicenceBadge c={c} />
        </div>
      </div>
    </button>
  );
}

/** جزئیاتِ کلیپ: نمایشگرِ سه‌بعدی + اطلاعات + دکمه‌ها. */
function ClipDetail({ clip, models, onChanged, onDeleted }: { clip: Clip; models: Model[]; onChanged: () => void; onDeleted: () => void }) {
  const { api, storeId, overview } = useMl();
  const nav = useNavigate();
  const [modelSlug, setModelSlug] = useState<string>("");
  const [nat, setNat] = useState<NaturalOptions>({ ...DEFAULT_NATURAL });
  const [speed, setSpeed] = useState(1);
  const [playing, setPlaying] = useState(true);
  const [loop, setLoop] = useState(true);
  const [look, setLook] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const { clip: data, error, loading } = useClipData(clip.data);
  const ready = useMemo(() => models.filter((m) => m.glb && m.rig_status === "humanoid_ok" && m.status === "ready"), [models]);
  useEffect(() => {
    // پیش‌فرض: شخصیتِ برندِ همین فروشگاه، وگرنه مدلِ «man»
    if (!modelSlug && ready.length) setModelSlug((ready.find((m) => m.is_brand && m.store === Number(storeId)) ?? ready.find((m) => m.slug === "man") ?? ready[0]).slug);
  }, [ready, modelSlug, storeId]);
  const model = ready.find((m) => m.slug === modelSlug) ?? null;

  const run = async (fn: () => Promise<unknown>, ok: string) => {
    setBusy(true);
    setMsg(null);
    try {
      await fn();
      setMsg(ok);
      onChanged();
    } catch (e) {
      setMsg(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card className="ml-detail">
      <div className="ml-detail-head">
        <h2 className="text-lg font-extrabold">{clip.name_fa}</h2>
        <div className="flex flex-wrap gap-2">
          <LicenceBadge c={clip} />
          <Badge tone="neutral">{clip.category_fa}</Badge>
          <Badge tone="neutral">{fmtDur(clip.duration)}</Badge>
          {clip.loopable && <Badge tone="info">حلقه‌شدنی</Badge>}
          <Badge tone="neutral">{clip.kind === "mocap" ? "موشن‌کپچر" : clip.kind === "keyframed" ? "دست‌کلیدی" : clip.kind === "built" ? "ساخته‌شده" : "بارگذاری"}</Badge>
        </div>
      </div>

      <MotionViewer model={model} clip={data} natural={nat} speed={speed} playing={playing} loop={loop} lookAtPointer={look} height={380} />
      {loading && <div className="ml-note"><Spinner size={16} /> در حال بارگذاریِ حرکت…</div>}
      {error && <ErrorBox message={error} />}

      <div className="ml-controls">
        <label>
          مدل
          <Select value={modelSlug} onChange={(e) => setModelSlug(e.target.value)}>
            {ready.map((m) => (
              <option key={m.slug} value={m.slug}>
                {m.name_fa}
              </option>
            ))}
          </Select>
        </label>
        <Button size="sm" variant="secondary" onClick={() => setPlaying((p) => !p)}>
          {playing ? "توقف" : "پخش"}
        </Button>
        <label>
          سرعت
          <Select value={String(speed)} onChange={(e) => setSpeed(Number(e.target.value))}>
            {[0.25, 0.5, 1, 1.5, 2].map((s) => (
              <option key={s} value={s}>
                {s}×
              </option>
            ))}
          </Select>
        </label>
        <label className="ml-check">
          <input type="checkbox" checked={loop} onChange={(e) => setLoop(e.target.checked)} /> حلقه
        </label>
      </div>
      <div className="ml-controls" aria-label="لایهٔ طبیعی‌ساز">
        <strong>طبیعی‌ساز:</strong>
        <label className="ml-check">
          <input type="checkbox" checked={nat.breathing} onChange={(e) => setNat({ ...nat, breathing: e.target.checked })} /> نفس
        </label>
        <label className="ml-check">
          ریزحرکت
          <input type="range" min={0} max={2} step={0.1} value={nat.micro} onChange={(e) => setNat({ ...nat, micro: Number(e.target.value) })} />
        </label>
        <label className="ml-check">
          <input type="checkbox" checked={look} onChange={(e) => setLook(e.target.checked)} /> نگاهِ سر به نشانگرِ ماوس
        </label>
      </div>

      <div className="ml-info">
        <div>
          <b>منبع:</b> {clip.source_name || clip.source} {clip.source_ref && <span dir="ltr">({clip.source_ref})</span>}
        </div>
        {clip.attribution && (
          <div className="ml-attrib">
            <b>ذکرِ منبع / مجوز:</b> <span dir="ltr">{clip.attribution}</span>
          </div>
        )}
        <div className="ml-info-row">
          <span>حرکتِ ریشه: {clip.root_motion?.in_place ? "درجا" : `${(clip.root_motion?.distance ?? 0).toLocaleString("fa-IR")} متر (${(clip.root_motion?.speed ?? 0).toLocaleString("fa-IR")} م/ث)`}</span>
          <span>تماسِ پا: چپ {Math.round((clip.foot_contact?.left ?? 0) * 100).toLocaleString("fa-IR")}٪ · راست {Math.round((clip.foot_contact?.right ?? 0) * 100).toLocaleString("fa-IR")}٪</span>
          <span>حجم: {fmtBytes(clip.size_bytes)}</span>
        </div>
      </div>

      <div className="ml-actions">
        <Button
          size="sm"
          onClick={() => {
            queueForBuilder(clip.slug);
            setMsg("به حرکت‌ساز افزوده شد.");
          }}
        >
          افزودن به حرکت‌ساز
        </Button>
        <Button size="sm" variant="secondary" onClick={() => nav(`../export?clip=${encodeURIComponent(clip.slug)}`)}>
          خروجی برای Blender / رُبلاکس
        </Button>
        <Button size="sm" variant="ghost" onClick={() => void downloadFile(api.clipBvhUrl(clip.slug), `${clip.slug}.bvh`)}>
          دریافتِ BVH
        </Button>
        <Button size="sm" variant="ghost" onClick={() => void downloadFile(api.pose2dUrl(clip.slug), `${clip.slug}.pose2d.json`)}>
          ژستِ دوبعدی (عروسک)
        </Button>
        <Button size="sm" variant="ghost" disabled={busy || !overview.node.ready} title={overview.node.ready ? "" : "سرورِ پردازش آماده نیست"} onClick={() => void run(() => api.preview(clip.slug, modelSlug || "man"), "ساختِ پیش‌نمایشِ ویدیویی در صف گذاشته شد.")}>
          ساختِ پیش‌نمایشِ ویدیویی
        </Button>
      </div>

      {clip.mine && clip.store === Number(storeId) && (
        <div className="ml-actions">
          <Button size="sm" variant="secondary" disabled={busy} onClick={() => void run(() => api.patchClip(clip.slug, { visibility: clip.visibility === "store" ? "private" : "store" }), "دیدپذیری عوض شد.")}>
            {clip.visibility === "store" ? "فقط برای من" : "اشتراک با تیمِ فروشگاه"}
          </Button>
          <Button
            size="sm"
            variant="danger"
            disabled={busy}
            onClick={() => {
              if (window.confirm("این حرکت برای همیشه پاک شود؟")) void api.deleteClip(clip.slug).then(onDeleted).catch((e) => setMsg(errorMessage(e)));
            }}
          >
            حذف
          </Button>
        </div>
      )}
      {msg && <Alert tone="info">{msg}</Alert>}
    </Card>
  );
}

/** صفحهٔ «حرکت‌ها». */
export default function LibraryPage() {
  const { api, overview } = useMl();
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [scope, setScope] = useState("all");
  const [loopOnly, setLoopOnly] = useState(false);
  const [kind, setKind] = useState("");
  const [limit, setLimit] = useState(48);
  const [clips, setClips] = useState<Clip[]>([]);
  const [count, setCount] = useState(0);
  const [models, setModels] = useState<Model[]>([]);
  const [sel, setSel] = useState<Clip | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const r = await api.clips({ q: q || undefined, category: category || undefined, scope, loop: loopOnly ? 1 : undefined, kind: kind || undefined, limit, sort: "category" });
      setClips(r.results);
      setCount(r.count);
      setErr(null);
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setLoading(false);
    }
  }, [api, q, category, scope, loopOnly, kind, limit]);

  useEffect(() => {
    const t = setTimeout(() => void load(), 250);
    return () => clearTimeout(t);
  }, [load]);

  useEffect(() => {
    api.models().then((r) => setModels(r.results)).catch(() => undefined);
  }, [api]);

  return (
    <div className="ml-split">
      <div className="ml-list">
        <Card>
          <div className="ml-filters">
            <Input placeholder="جست‌وجو: سلام، راه رفتن، wave، رقص…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="جست‌وجو" />
            <Select value={scope} onChange={(e) => setScope(e.target.value)} aria-label="دامنه">
              <option value="all">همهٔ حرکت‌ها</option>
              <option value="library">فقط کتابخانه</option>
              <option value="mine">فقط مالِ فروشگاه</option>
            </Select>
            <Select value={kind} onChange={(e) => setKind(e.target.value)} aria-label="نوع">
              <option value="">هر نوع</option>
              <option value="mocap">موشن‌کپچر</option>
              <option value="keyframed">دست‌کلیدی</option>
              <option value="built">ساخته‌شده</option>
              <option value="user">بارگذاری‌شده</option>
            </Select>
            <label className="ml-check">
              <input type="checkbox" checked={loopOnly} onChange={(e) => setLoopOnly(e.target.checked)} /> فقط حلقه‌شدنی
            </label>
          </div>
          <div className="ml-chips">
            <button type="button" className={"ml-chip" + (category === "" ? " ml-chip-on" : "")} onClick={() => setCategory("")}>
              همه
            </button>
            {overview.categories.map((c) => (
              <button key={c.key} type="button" className={"ml-chip" + (category === c.key ? " ml-chip-on" : "")} onClick={() => setCategory(c.key)}>
                {CATEGORY_FA[c.key] ?? c.fa} <small>{c.count.toLocaleString("fa-IR")}</small>
              </button>
            ))}
          </div>
        </Card>
        {err && <ErrorBox message={err} />}
        {loading && !clips.length ? (
          <div className="py-10 text-center">
            <Spinner />
          </div>
        ) : !clips.length ? (
          <EmptyState title="حرکتی پیدا نشد" description="فیلترها را سبک‌تر کنید، یا از «بارگذاری» حرکتِ خودتان را بیاورید." />
        ) : (
          <>
            <div className="ml-grid">
              {clips.map((c) => (
                <ClipCard key={c.slug} c={c} on={sel?.slug === c.slug} onPick={() => setSel(c)} />
              ))}
            </div>
            {clips.length < count && (
              <div className="text-center">
                <Button variant="secondary" onClick={() => setLimit(limit + 48)}>
                  نمایشِ بیشتر ({(count - clips.length).toLocaleString("fa-IR")} مورد دیگر)
                </Button>
              </div>
            )}
          </>
        )}
      </div>
      <aside className="ml-side">
        {sel ? (
          <ClipDetail
            key={sel.slug}
            clip={sel}
            models={models}
            onChanged={() => void load()}
            onDeleted={() => {
              setSel(null);
              void load();
            }}
          />
        ) : (
          <Card>
            <EmptyState title="یک حرکت را انتخاب کنید" description="حرکت روی مدلِ انتخابی به‌صورتِ زنده پخش می‌شود؛ مجوز و ذکرِ منبعِ آن هم همین‌جا دیده می‌شود." />
          </Card>
        )}
      </aside>
    </div>
  );
}
