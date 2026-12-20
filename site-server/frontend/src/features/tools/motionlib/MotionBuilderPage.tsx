/**
 * صفحهٔ «حرکت‌ساز»: نوارِ زمانیِ کلیپ‌ها (برش، سرعت، قرینه، هم‌آمیزی، تکرار) و کلیدهای ژست (پارامترهای انسانی)، لایه‌های زنده‌ساز
 * (نفس، ریزحرکت، جابه‌جاییِ وزن، نگاهِ سر)، حلقه — با پیش‌نمایشِ زنده (ترکیب روی سرور) و «ساخت» به یک کلیپِ تازه.
 * نمادهای اصلی: default MotionBuilderPage()، ItemRow()، KeysEditor().
 * وابسته به: components/ui.tsx، ./api، ./MotionViewer، ./Shell، ./runtime/retarget.
 * استفاده می‌شود در: features/tools/motionlib/index.tsx.
 */

import { useCallback, useEffect, useMemo, useState } from "react";

import { errorMessage } from "../../../api/client";
import { Alert, Button, Card, ErrorBox, Field, Input, Select } from "../../../components/ui";
import type { BuilderInfo, Clip, Model, Timeline, TimelineDoc, TimelineItem } from "./api";
import MotionViewer from "./MotionViewer";
import { unpackClip, type Clip as RtClip } from "./runtime/retarget";
import { useMl } from "./Shell";

const QUEUE_KEY = "ml-builder-queue";

/** نامِ فارسیِ پارامترهای ژست. */
const PARAM_FA: Record<string, string> = {
  arm_elev: "بالا آمدنِ بازو", arm_swing: "بازو به جلو", arm_twist: "پیچِ بازو", elbow: "خمِ آرنج", hand_pitch: "مچ (بالا/پایین)", hand_yaw: "مچ (چپ/راست)", hand_roll: "چرخشِ مچ",
  shrug: "بالا بردنِ شانه", sp_pitch: "خم‌شدنِ تنه به جلو", sp_yaw: "چرخشِ تنه", sp_roll: "کج‌شدنِ تنه", head_pitch: "سر (پایین/بالا)", head_yaw: "سر (چرخش)", head_roll: "سر (کج)",
  hip_dx: "لگن (چپ/راست)", hip_dy: "لگن (بالا/پایین)", hip_dz: "لگن (جلو/عقب)", hips_yaw: "چرخشِ لگن", hips_roll: "کجیِ لگن", leg_flex: "ران به جلو", knee: "خمِ زانو", leg_abd: "بازشدنِ پا", ankle: "مچِ پا",
};

/** دسته‌های حرکتِ ساخته‌شده. */
const CAT_LABEL: Record<string, string> = { gesture: "اشاره و تعارف", talk: "سخن‌گفتن", present: "معرفی محصول", idle: "ایستاده", emotion: "احساسات", walk: "راه رفتن", dance: "رقص", daily: "روزمره", other: "سایر" };

function emptyDoc(): TimelineDoc {
  return { items: [], layers: { breathing: true, micro: 0.4, shift: false }, loop: false, look_at: null };
}

/** ویرایشگرِ کلیدهای ژست: هر کلید = زمان + چند پارامتر. */
function KeysEditor({ item, params, onChange }: { item: Extract<TimelineItem, { type: "keys" }>; params: string[]; onChange: (i: TimelineItem) => void }) {
  const set = (keys: [number, Record<string, number>][]) => onChange({ ...item, keys });
  return (
    <div className="ml-keys">
      <Field label="مدتِ قطعه (ثانیه)">
        <Input type="number" min={0.5} max={30} step={0.1} value={item.duration} onChange={(e) => onChange({ ...item, duration: Number(e.target.value) })} />
      </Field>
      {item.keys.map(([t, p], ki) => (
        <div key={ki} className="ml-key">
          <label>
            زمان
            <Input type="number" min={0} max={item.duration} step={0.1} value={t} onChange={(e) => set(item.keys.map((k, i) => (i === ki ? [Number(e.target.value), k[1]] : k)))} />
          </label>
          <div className="ml-key-params">
            {Object.entries(p).map(([k, v]) => (
              <label key={k}>
                {PARAM_FA[k.replace(/_[LR]$/, "")] ?? k}
                {/_[LR]$/.test(k) ? (k.endsWith("_L") ? " (چپ)" : " (راست)") : ""}
                <input type="range" min={-120} max={140} step={1} value={v} onChange={(e) => set(item.keys.map((kk, i) => (i === ki ? [kk[0], { ...kk[1], [k]: Number(e.target.value) }] : kk)))} />
                <small>{v}°</small>
              </label>
            ))}
            <Select
              value=""
              onChange={(e) => {
                if (!e.target.value) return;
                const key = e.target.value;
                set(item.keys.map((kk, i) => (i === ki ? [kk[0], { ...kk[1], [key]: 0 }] : kk)));
              }}
              aria-label="افزودنِ پارامتر"
            >
              <option value="">+ پارامتر</option>
              {params.map((k) => (
                <option key={k} value={k}>
                  {PARAM_FA[k.replace(/_[LR]$/, "")] ?? k} {k.endsWith("_L") ? "(چپ)" : k.endsWith("_R") ? "(راست)" : ""}
                </option>
              ))}
            </Select>
          </div>
          <Button size="sm" variant="ghost" onClick={() => set(item.keys.filter((_, i) => i !== ki))}>
            حذفِ کلید
          </Button>
        </div>
      ))}
      <Button size="sm" variant="secondary" onClick={() => set([...item.keys, [Math.min(item.duration, (item.keys.length ? item.keys[item.keys.length - 1][0] : 0) + 0.5), {}]])}>
        + کلیدِ ژستِ تازه
      </Button>
    </div>
  );
}

/** یک ردیفِ نوارِ زمانی. */
function ItemRow({ item, idx, last, clips, params, onChange, onMove, onRemove }: { item: TimelineItem; idx: number; last: boolean; clips: Clip[]; params: string[]; onChange: (i: TimelineItem) => void; onMove: (d: number) => void; onRemove: () => void }) {
  const isKeys = (item as { type?: string }).type === "keys";
  const ci = item as Extract<TimelineItem, { clip: string }>;
  return (
    <div className="ml-item">
      <div className="ml-item-head">
        <b>
          {(idx + 1).toLocaleString("fa-IR")}. {isKeys ? "ژستِ دست‌کلید" : clips.find((c) => c.slug === ci.clip)?.name_fa ?? ci.clip}
        </b>
        <span>
          <Button size="sm" variant="ghost" disabled={idx === 0} onClick={() => onMove(-1)} aria-label="بالا">↑</Button>
          <Button size="sm" variant="ghost" disabled={last} onClick={() => onMove(1)} aria-label="پایین">↓</Button>
          <Button size="sm" variant="ghost" onClick={onRemove}>حذف</Button>
        </span>
      </div>
      {isKeys ? (
        <KeysEditor item={item as Extract<TimelineItem, { type: "keys" }>} params={params} onChange={onChange} />
      ) : (
        <div className="ml-item-grid">
          <label>
            کلیپ
            <Select value={ci.clip} onChange={(e) => onChange({ ...ci, clip: e.target.value })}>
              {clips.map((c) => (
                <option key={c.slug} value={c.slug}>
                  {c.name_fa}
                </option>
              ))}
            </Select>
          </label>
          <label>
            شروعِ برش (ث)
            <Input type="number" min={0} step={0.1} value={ci.trim?.[0] ?? 0} onChange={(e) => onChange({ ...ci, trim: [Number(e.target.value), ci.trim?.[1] ?? 99] })} />
          </label>
          <label>
            پایانِ برش (ث)
            <Input type="number" min={0.2} step={0.1} value={ci.trim?.[1] ?? ""} placeholder="تا آخر" onChange={(e) => onChange({ ...ci, trim: e.target.value ? [ci.trim?.[0] ?? 0, Number(e.target.value)] : null })} />
          </label>
          <label>
            سرعت
            <Input type="number" min={0.25} max={3} step={0.05} value={ci.speed ?? 1} onChange={(e) => onChange({ ...ci, speed: Number(e.target.value) })} />
          </label>
          <label>
            تکرار
            <Input type="number" min={1} max={8} step={1} value={ci.repeat ?? 1} onChange={(e) => onChange({ ...ci, repeat: Number(e.target.value) })} />
          </label>
          <label className="ml-check">
            <input type="checkbox" checked={!!ci.mirror} onChange={(e) => onChange({ ...ci, mirror: e.target.checked })} /> قرینه (چپ↔راست)
          </label>
        </div>
      )}
      {idx > 0 && (
        <label className="ml-item-blend">
          هم‌آمیزی با قطعهٔ قبل (ث)
          <Input type="number" min={0} max={1.5} step={0.05} value={(item as { blend?: number }).blend ?? 0.25} onChange={(e) => onChange({ ...item, blend: Number(e.target.value) } as TimelineItem)} />
        </label>
      )}
    </div>
  );
}

/** صفحهٔ «حرکت‌ساز». */
export default function MotionBuilderPage() {
  const { api } = useMl();
  const [doc, setDoc] = useState<TimelineDoc>(emptyDoc);
  const [clips, setClips] = useState<Clip[]>([]);
  const [models, setModels] = useState<Model[]>([]);
  const [info, setInfo] = useState<BuilderInfo | null>(null);
  const [timelines, setTimelines] = useState<Timeline[]>([]);
  const [tlId, setTlId] = useState<number | null>(null);
  const [name, setName] = useState("حرکتِ تازه");
  const [category, setCategory] = useState("gesture");
  const [share, setShare] = useState(false);
  const [preview, setPreview] = useState<RtClip | null>(null);
  const [modelSlug, setModelSlug] = useState("man");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ tone: "ok" | "bad" | "info"; text: string } | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [c, m, i, t] = await Promise.all([api.clips({ limit: 200, sort: "name" }), api.models(), api.builderInfo(), api.timelines()]);
      setClips(c.results);
      setModels(m.results.filter((x) => x.glb && x.rig_status === "humanoid_ok" && x.status === "ready"));
      setInfo(i);
      setTimelines(t);
      // کلیپ‌هایی که از «حرکت‌ها» به صف رفته‌اند
      const q: string[] = JSON.parse(localStorage.getItem(QUEUE_KEY) ?? "[]");
      if (q.length) {
        setDoc((d) => (d.items.length ? d : { ...d, items: q.map((slug) => ({ clip: slug, blend: 0.25 })) }));
        localStorage.removeItem(QUEUE_KEY);
      }
    } catch (e) {
      setErr(errorMessage(e));
    }
  }, [api]);

  useEffect(() => {
    void load();
  }, [load]);

  const params = useMemo(() => {
    const out: string[] = [];
    (info?.pose_params ?? []).forEach((p) => out.push(p.key));
    return out;
  }, [info]);
  const model = models.find((m) => m.slug === modelSlug) ?? models[0] ?? null;

  const update = (items: TimelineItem[]) => setDoc({ ...doc, items });
  const total = doc.items.length;

  const doPreview = async () => {
    setBusy(true);
    setMsg(null);
    try {
      setPreview(unpackClip(await api.compose(doc)));
    } catch (e) {
      setMsg({ tone: "bad", text: errorMessage(e) });
    } finally {
      setBusy(false);
    }
  };

  const doBake = async () => {
    setBusy(true);
    setMsg(null);
    try {
      const c = await api.bake({ doc, name, category, visibility: share ? "store" : "private" });
      setMsg({ tone: "ok", text: `«${c.name_fa}» ساخته شد و در «حرکت‌ها» (فقط مالِ فروشگاه) است. مجوز: ${c.licence_label}.` });
    } catch (e) {
      setMsg({ tone: "bad", text: errorMessage(e) });
    } finally {
      setBusy(false);
    }
  };

  const doSave = async () => {
    try {
      const t = await api.saveTimeline(tlId, { name, doc, visibility: share ? "store" : "private" });
      setTlId(t.id);
      setTimelines(await api.timelines());
      setMsg({ tone: "ok", text: "نوارِ زمانی ذخیره شد." });
    } catch (e) {
      setMsg({ tone: "bad", text: errorMessage(e) });
    }
  };

  if (err) return <ErrorBox message={err} />;
  return (
    <div className="ml-split ml-split-wide">
      <div className="ml-list">
        <Card>
          <div className="ml-filters">
            <Select
              value={tlId ?? ""}
              onChange={(e) => {
                const t = timelines.find((x) => String(x.id) === e.target.value);
                setTlId(t ? t.id : null);
                if (t) {
                  setDoc(t.doc);
                  setName(t.name);
                } else setDoc(emptyDoc());
              }}
              aria-label="نوارِ ذخیره‌شده"
            >
              <option value="">نوارِ تازه</option>
              {timelines.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </Select>
            <Input value={name} onChange={(e) => setName(e.target.value)} aria-label="نام" placeholder="نامِ حرکت" />
            <Select value={category} onChange={(e) => setCategory(e.target.value)} aria-label="دسته">
              {["gesture", "talk", "present", "idle", "emotion", "walk", "dance", "daily", "other"].map((c) => (
                <option key={c} value={c}>
                  {CAT_LABEL[c]}
                </option>
              ))}
            </Select>
          </div>
        </Card>

        {doc.items.map((it, i) => (
          <ItemRow
            key={i}
            item={it}
            idx={i}
            last={i === total - 1}
            clips={clips}
            params={params}
            onChange={(n) => update(doc.items.map((x, j) => (j === i ? n : x)))}
            onMove={(d) => {
              const a = [...doc.items];
              [a[i], a[i + d]] = [a[i + d], a[i]];
              update(a);
            }}
            onRemove={() => update(doc.items.filter((_, j) => j !== i))}
          />
        ))}
        <div className="ml-actions">
          <Button size="sm" variant="secondary" disabled={!clips.length} onClick={() => update([...doc.items, { clip: clips[0].slug, blend: 0.25 }])}>
            + قطعهٔ کلیپ
          </Button>
          <Button size="sm" variant="secondary" onClick={() => update([...doc.items, { type: "keys", duration: 2, keys: [[0, {}], [1, { arm_elev_R: 40 }]], blend: 0.25 }])}>
            + ژستِ دست‌کلید
          </Button>
        </div>

        <Card>
          <h3 className="font-bold mb-2">لایه‌های زنده‌ساز</h3>
          <div className="ml-controls">
            <label className="ml-check">
              <input type="checkbox" checked={!!doc.layers?.breathing} onChange={(e) => setDoc({ ...doc, layers: { ...doc.layers, breathing: e.target.checked } })} /> نفس
            </label>
            <label className="ml-check">
              ریزحرکت
              <input type="range" min={0} max={2} step={0.1} value={doc.layers?.micro ?? 0} onChange={(e) => setDoc({ ...doc, layers: { ...doc.layers, micro: Number(e.target.value) } })} />
            </label>
            <label className="ml-check">
              <input type="checkbox" checked={!!doc.layers?.shift} onChange={(e) => setDoc({ ...doc, layers: { ...doc.layers, shift: e.target.checked } })} /> جابه‌جاییِ وزن (پا روی زمین می‌ماند)
            </label>
            <label className="ml-check">
              <input type="checkbox" checked={!!doc.look_at} onChange={(e) => setDoc({ ...doc, look_at: e.target.checked ? [0, 1.6, 2] : null })} /> نگاه به دوربین
            </label>
            <label className="ml-check">
              <input type="checkbox" checked={!!doc.loop} onChange={(e) => setDoc({ ...doc, loop: e.target.checked })} /> حلقه‌شدنی
            </label>
          </div>
        </Card>
      </div>

      <aside className="ml-side">
        <Card className="ml-detail">
          <MotionViewer model={model} clip={preview} height={400} natural={{ breathing: false, micro: 0, lookAt: null }} />
          <div className="ml-controls">
            <label>
              مدل
              <Select value={model?.slug ?? ""} onChange={(e) => setModelSlug(e.target.value)}>
                {models.map((m) => (
                  <option key={m.slug} value={m.slug}>
                    {m.name_fa}
                  </option>
                ))}
              </Select>
            </label>
            <label className="ml-check">
              <input type="checkbox" checked={share} onChange={(e) => setShare(e.target.checked)} /> اشتراک با تیم
            </label>
          </div>
          <div className="ml-actions">
            <Button disabled={busy || !total} onClick={() => void doPreview()}>
              پیش‌نمایش
            </Button>
            <Button variant="secondary" disabled={busy || !total} onClick={() => void doBake()}>
              ساخت و ذخیرهٔ حرکت
            </Button>
            <Button variant="ghost" disabled={!total} onClick={() => void doSave()}>
              ذخیرهٔ نوار
            </Button>
          </div>
          {msg && <Alert tone={msg.tone}>{msg.text}</Alert>}
          <small className="ml-muted">
            مجوز و ذکرِ منبعِ کلیپ‌های به‌کاررفته در حرکتِ ساخته‌شده حفظ می‌شود (CC BY ⇒ ذکرِ منبع می‌ماند). سقف: {(info?.timeline_limits.items ?? 40).toLocaleString("fa-IR")} قطعه و{" "}
            {(info?.timeline_limits.seconds ?? 120).toLocaleString("fa-IR")} ثانیه.
          </small>
        </Card>
      </aside>
    </div>
  );
}
