/**
 * صفحهٔ «مدل‌ها و سازندهٔ شخصیت»: مدل‌های آمادهٔ کتابخانه + مدل‌های بارگذاری‌شدهٔ فروشگاه، دیدنِ مدل با یک حرکت، وضعیتِ اسکلت،
 * و «سازندهٔ شخصیت» (بدنه + رنگِ پوست/مو/چشم/لباس + پیش‌تنظیم + قد) با پیش‌نمایشِ زنده.
 * نمادهای اصلی: default ModelsPage()، CharacterBuilder()، RIG_FA.
 * وابسته به: components/ui.tsx، ./api، ./MotionViewer، ./Shell.
 * استفاده می‌شود در: features/tools/motionlib/index.tsx.
 */

import { useCallback, useEffect, useMemo, useState } from "react";

import { errorMessage } from "../../../api/client";
import { Alert, Badge, Button, Card, EmptyState, ErrorBox, Field, Input, Select, Spinner } from "../../../components/ui";
import type { BuilderInfo, Clip, Model } from "./api";
import MotionViewer, { useClipData } from "./MotionViewer";
import { useMl } from "./Shell";

/** وضعیتِ اسکلت به فارسی. */
export const RIG_FA: Record<string, { label: string; tone: "ok" | "warn" | "bad" | "info" }> = {
  humanoid_ok: { label: "اسکلتِ انسان‌نما ✓", tone: "ok" },
  needs_rig: { label: "نیازمندِ اسکلت", tone: "warn" },
  no_rig: { label: "بدونِ اسکلت", tone: "bad" },
  // شکلِ مدل انسان‌نما نیست (جعبه، بطری، …)؛ اسکلتِ انسان رویش گذاشته نمی‌شود — کاربر باید مدلِ انسان‌نما بدهد
  not_humanoid: { label: "انسان‌نما نیست — اسکلت‌گذاری نشد", tone: "bad" },
  processing: { label: "در حالِ پردازش", tone: "info" },
  failed: { label: "ناموفق", tone: "bad" },
};

const ROLE_FA: Record<string, string> = { skin: "پوست", hair: "مو", eyes: "چشم", top: "لباسِ بالا", bottom: "شلوار/دامن", shoes: "کفش", accent: "جزئیات (کراوات…)" };
const KIND_FA: Record<string, string> = { library: "کتابخانه", brand: "شخصیتِ برند", uploaded: "بارگذاری‌شده", built: "ساخته‌شده" };

/** سازندهٔ شخصیت. */
function CharacterBuilder({ info, onSaved }: { info: BuilderInfo; onSaved: () => void }) {
  const { api, storeId } = useMl();
  const [base, setBase] = useState(info.bases[0]?.slug ?? "");
  const [preset, setPreset] = useState("");
  const [colors, setColors] = useState<Record<string, string>>({});
  const [h, setH] = useState(1);
  const [name, setName] = useState("");
  const [share, setShare] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ tone: "ok" | "bad"; text: string } | null>(null);
  const { clip } = useClipData(`/api/v1/motionlib/clips/nm_idle_neutral/data/`);
  const baseModel = info.bases.find((b) => b.slug === base) ?? null;

  const merged = useMemo(() => ({ ...(preset ? info.presets[preset]?.colors : {}), ...colors }), [preset, colors, info.presets]);
  const preview: Model | null = baseModel ? { ...baseModel, kind: "built", build_params: { base, preset, height_scale: h, colors: merged } } : null;

  const save = async () => {
    setBusy(true);
    setMsg(null);
    try {
      await api.buildModel({ name: name || "شخصیتِ ساخته‌شده", params: { base, preset, height_scale: h, colors }, visibility: share ? "store" : "private" });
      setMsg({ tone: "ok", text: "شخصیت ساخته شد و در فهرستِ مدل‌های فروشگاه است." });
      onSaved();
    } catch (e) {
      setMsg({ tone: "bad", text: errorMessage(e) });
    } finally {
      setBusy(false);
    }
  };

  if (!info.bases.length) return <Alert tone="warn">هنوز بدنهٔ آماده‌ای برای سازنده در کتابخانه نیست.</Alert>;
  return (
    <div className="ml-builder">
      <div>
        <MotionViewer model={preview} clip={clip} height={420} natural={{ breathing: true, micro: 0.4, lookAt: null }} />
      </div>
      <div className="ml-form">
        <Field label="بدنه">
          <Select value={base} onChange={(e) => setBase(e.target.value)}>
            {info.bases.map((b) => (
              <option key={b.slug} value={b.slug}>
                {b.name_fa}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="پیش‌تنظیمِ لباس">
          <Select
            value={preset}
            onChange={(e) => {
              setPreset(e.target.value);
              setColors({});
            }}
          >
            <option value="">— دستی —</option>
            {Object.entries(info.presets).map(([k, p]) => (
              <option key={k} value={k}>
                {p.label}
              </option>
            ))}
          </Select>
        </Field>
        <div className="ml-colors">
          {Object.keys(info.material_roles).map((role) => (
            <label key={role} className="ml-color">
              <span>{ROLE_FA[role] ?? role}</span>
              <input type="color" value={merged[role] ?? "#888888"} onChange={(e) => setColors({ ...colors, [role]: e.target.value })} aria-label={ROLE_FA[role] ?? role} />
            </label>
          ))}
        </div>
        <div className="ml-tones" aria-label="رنگِ پوست">
          {info.skin_tones.map((t) => (
            <button key={t} type="button" className="ml-tone" style={{ background: t }} onClick={() => setColors({ ...colors, skin: t })} aria-label={"رنگِ پوست " + t} />
          ))}
        </div>
        <Field label={`قد (${h.toLocaleString("fa-IR")}×)`}>
          <input type="range" min={info.limits.height_scale?.[0] ?? 0.85} max={info.limits.height_scale?.[1] ?? 1.15} step={0.01} value={h} onChange={(e) => setH(Number(e.target.value))} />
        </Field>
        <Field label="نام">
          <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="مثلاً «ماسکوتِ فروشگاه»" />
        </Field>
        <label className="ml-check">
          <input type="checkbox" checked={share} onChange={(e) => setShare(e.target.checked)} /> اشتراک با تیمِ فروشگاه (پیش‌فرض: فقط من)
        </label>
        <Button onClick={() => void save()} disabled={busy}>
          {busy ? "در حالِ ساخت…" : "ساخت و ذخیرهٔ شخصیت"}
        </Button>
        {msg && <Alert tone={msg.tone}>{msg.text}</Alert>}
        <small className="ml-muted">فروشگاه {storeId}: مدلِ ساخته‌شده فایلِ جدا ندارد؛ رنگ و قد هنگامِ نمایش و خروجی (Blender) اعمال می‌شود. مجوزِ بدنه (CC0) حفظ می‌شود.</small>
      </div>
    </div>
  );
}

/** جزئیاتِ یک مدل. */
function ModelDetail({ m, clips, onChanged }: { m: Model; clips: Clip[]; onChanged: () => void }) {
  const { api, storeId } = useMl();
  const [clipSlug, setClipSlug] = useState("nm_idle_neutral");
  const [msg, setMsg] = useState<string | null>(null);
  const clipUrl = clips.find((c) => c.slug === clipSlug)?.data ?? null;
  const { clip } = useClipData(clipUrl);
  const rig = RIG_FA[m.rig_status] ?? RIG_FA.processing;
  const mine = m.mine && m.store === Number(storeId);
  return (
    <Card className="ml-detail">
      <div className="ml-detail-head">
        <h2 className="text-lg font-extrabold">{m.name_fa}</h2>
        <div className="flex flex-wrap gap-2">
          <Badge tone={rig.tone}>{rig.label}</Badge>
          <Badge tone="neutral">{KIND_FA[m.kind] ?? m.kind}</Badge>
          {m.is_brand && <Badge tone="brand">شخصیتِ برندِ فروشگاه</Badge>}
          <Badge tone={m.licence === "user-upload" ? "neutral" : "ok"}>{m.licence_label}</Badge>
        </div>
      </div>
      <MotionViewer model={m.status === "ready" ? m : null} clip={clip} height={360} lookAtPointer />
      <div className="ml-controls">
        <label>
          حرکت
          <Select value={clipSlug} onChange={(e) => setClipSlug(e.target.value)}>
            {clips.map((c) => (
              <option key={c.slug} value={c.slug}>
                {c.name_fa}
              </option>
            ))}
          </Select>
        </label>
      </div>
      <div className="ml-info">
        <div className="ml-info-row">
          <span>مثلث: {m.triangles.toLocaleString("fa-IR")}</span>
          <span>استخوان: {m.bones.toLocaleString("fa-IR")}</span>
          <span>مواد: {m.materials.toLocaleString("fa-IR")}</span>
          <span>بافت: {m.textures.toLocaleString("fa-IR")}</span>
          <span>قد: {m.height_m ? `${m.height_m.toLocaleString("fa-IR")} متر` : "—"}</span>
        </div>
        {m.humanoid && (
          <div>
            نگاشتِ اسکلت: {m.humanoid.mapped.toLocaleString("fa-IR")} از ۲۲ استخوان{m.humanoid.missing.length ? ` (ندارد: ${m.humanoid.missing.join("، ")})` : ""}
          </div>
        )}
        {m.attribution && (
          <div className="ml-attrib">
            <b>ذکرِ منبع / مجوز:</b> <span dir="ltr">{m.attribution}</span> {m.source_url && <a href={m.source_url} target="_blank" rel="noreferrer">منبع</a>}
          </div>
        )}
        {m.warnings.map((w, i) => (
          <Alert key={i} tone="warn">
            {w}
          </Alert>
        ))}
        {m.error && <ErrorBox message={m.error} />}
        {m.status === "processing" && <Alert tone="info">این مدل روی سرورِ پردازش در حالِ وارسی است؛ اگر خاموش باشد در صف می‌ماند.</Alert>}
      </div>
      {mine && (
        <div className="ml-actions">
          <Button size="sm" variant="secondary" onClick={() => void api.patchModel(m.slug, { visibility: m.visibility === "store" ? "private" : "store" }).then(onChanged).catch((e) => setMsg(errorMessage(e)))}>
            {m.visibility === "store" ? "فقط برای من" : "اشتراک با تیمِ فروشگاه"}
          </Button>
          <Button
            size="sm"
            variant="secondary"
            disabled={!m.is_brand && (m.status !== "ready" || m.rig_status !== "humanoid_ok")}
            title={m.is_brand ? "" : "نمایشگر، حرکت‌ساز و خروجیِ این فروشگاه این مدل را پیش‌فرض می‌گیرند"}
            onClick={() => void api.patchModel(m.slug, { is_brand: !m.is_brand }).then(onChanged).catch((e) => setMsg(errorMessage(e)))}
          >
            {m.is_brand ? "برداشتنِ نشانِ شخصیتِ برند" : "شخصیتِ برندِ فروشگاه شود"}
          </Button>
          <Button
            size="sm"
            variant="danger"
            onClick={() => {
              if (window.confirm("این مدل پاک شود؟")) void api.deleteModel(m.slug).then(onChanged).catch((e) => setMsg(errorMessage(e)));
            }}
          >
            حذف
          </Button>
        </div>
      )}
      {msg && <Alert tone="bad">{msg}</Alert>}
    </Card>
  );
}

/** صفحهٔ «مدل‌ها». */
export default function ModelsPage() {
  const { api } = useMl();
  const [models, setModels] = useState<Model[]>([]);
  const [clips, setClips] = useState<Clip[]>([]);
  const [info, setInfo] = useState<BuilderInfo | null>(null);
  const [sel, setSel] = useState<Model | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [tab, setTab] = useState<"list" | "build">("list");

  const load = useCallback(async () => {
    try {
      const [m, c] = await Promise.all([api.models(), api.clips({ category: "idle", limit: 30 })]);
      setModels(m.results);
      setClips(c.results.length ? c.results : []);
      setSel((s) => (s ? m.results.find((x) => x.slug === s.slug) ?? null : s));
      setErr(null);
    } catch (e) {
      setErr(errorMessage(e));
    }
  }, [api]);

  useEffect(() => {
    void load();
    api.builderInfo().then(setInfo).catch(() => undefined);
  }, [load, api]);

  // مدل‌های در حالِ پردازش هر ۱۰ ثانیه تازه می‌شوند
  useEffect(() => {
    if (!models.some((m) => m.status === "processing")) return;
    const t = setInterval(() => void load(), 10000);
    return () => clearInterval(t);
  }, [models, load]);

  return (
    <div>
      <div className="ml-subtabs">
        <button type="button" className={"ml-chip" + (tab === "list" ? " ml-chip-on" : "")} onClick={() => setTab("list")}>
          مدل‌ها
        </button>
        <button type="button" className={"ml-chip" + (tab === "build" ? " ml-chip-on" : "")} onClick={() => setTab("build")}>
          سازندهٔ شخصیت
        </button>
      </div>
      {err && <ErrorBox message={err} />}
      {tab === "build" ? (
        info ? (
          <Card>
            <CharacterBuilder
              info={info}
              onSaved={() => {
                void load();
                setTab("list");
              }}
            />
          </Card>
        ) : (
          <Spinner />
        )
      ) : (
        <div className="ml-split">
          <div className="ml-list">
            {!models.length ? (
              <EmptyState title="مدلی نیست" description="از «بارگذاری» مدلِ GLB/VRM/FBX/OBJ/blend بیاورید یا با «سازندهٔ شخصیت» بسازید." />
            ) : (
              <div className="ml-grid ml-grid-models">
                {models.map((m) => {
                  const rig = RIG_FA[m.rig_status] ?? RIG_FA.processing;
                  return (
                    <button key={m.slug} type="button" className={"ml-card" + (sel?.slug === m.slug ? " ml-card-on" : "")} onClick={() => setSel(m)}>
                      <div className="ml-card-media">{m.thumb ? <img src={m.thumb} alt="" loading="lazy" /> : <div className="ml-card-empty">{m.status === "processing" ? "در حالِ پردازش…" : "بدونِ تصویر"}</div>}</div>
                      <div className="ml-card-body">
                        <div className="ml-card-title">{m.name_fa}</div>
                        <div className="ml-card-meta">
                          <Badge tone={rig.tone}>{rig.label}</Badge>
                          <span>{m.is_brand ? "شخصیتِ برند" : KIND_FA[m.kind] ?? m.kind}</span>
                        </div>
                      </div>
                    </button>
                  );
                })}
              </div>
            )}
          </div>
          <aside className="ml-side">
            {sel ? (
              <ModelDetail key={sel.slug} m={sel} clips={clips} onChanged={() => void load()} />
            ) : (
              <Card>
                <EmptyState title="یک مدل را انتخاب کنید" description="مدل با یک حرکتِ ایستاده نمایش داده می‌شود؛ ماوس را روی نمایشگر ببرید تا سرش شما را دنبال کند." />
              </Card>
            )}
          </aside>
        </div>
      )}
    </div>
  );
}
