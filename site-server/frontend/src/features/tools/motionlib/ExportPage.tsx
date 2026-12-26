/**
 * صفحهٔ «خروجی»: مدل + چند حرکت ⇒ Blender (.blend با اکشن‌های نام‌دار، .glb، .fbx) و رُبلاکس (FBX سازگار با R15)، وضعیتِ کارها،
 * دانلود، گزارشِ بازخوانیِ اعتبارسنج، و راهنمای فارسیِ واردکردن در Blender و Roblox Studio.
 * نمادهای اصلی: default ExportPage()، JobCard()، HowtoPanel().
 * وابسته به: components/ui.tsx، ./api، ./Shell.
 * استفاده می‌شود در: features/tools/motionlib/index.tsx.
 */

import { useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";

import { errorMessage } from "../../../api/client";
import { Alert, Badge, Button, Card, ErrorBox, Field, Input, Select } from "../../../components/ui";
import { downloadFile, type Clip, type Howto, type Job, type Model } from "./api";
import { useMl } from "./Shell";

const STATUS_FA: Record<string, { label: string; tone: "ok" | "warn" | "bad" | "info" }> = {
  queued: { label: "در صف", tone: "info" },
  running: { label: "در حالِ ساخت", tone: "warn" },
  done: { label: "آماده", tone: "ok" },
  failed: { label: "ناموفق", tone: "bad" },
};

type Check = { format: string; ok: boolean; file: string; outdated?: boolean; detail?: Record<string, unknown> };

/** کارتِ یک کارِ خروجی با دانلود و گزارش. */
function JobCard({ j }: { j: Job }) {
  const { api } = useMl();
  const st = STATUS_FA[j.status] ?? STATUS_FA.queued;
  const rep = (j.result?.report ?? {}) as { checks?: Check[]; warnings?: string[]; pose_check?: Record<string, { max_deg?: number | null }>; roblox?: { height_studs?: number; limit_messages?: string[]; triangles?: number } };
  return (
    <Card className="ml-job">
      <div className="ml-detail-head">
        <b>
          {j.kind === "export" ? "خروجی" : j.kind === "preview" ? "پیش‌نمایش" : j.kind === "ingest_model" ? "وارسیِ مدل" : j.kind === "import_blend" ? "وارد کردنِ blend" : "وارد کردنِ حرکت"} — {j.model ?? j.clip ?? ""}
        </b>
        <Badge tone={st.tone}>{st.label}</Badge>
      </div>
      {j.status !== "done" && j.message && <div className="ml-muted">{j.message}</div>}
      {j.error && <ErrorBox message={j.error} />}
      {j.status === "done" && j.kind === "export" && (
        <>
          <div className="ml-actions">
            {(j.result.files ?? []).map((f) => (
              <Button key={f} size="sm" variant="secondary" onClick={() => void downloadFile(api.downloadUrl(j.id, f), f)}>
                دریافتِ {f}
              </Button>
            ))}
          </div>
          {rep.checks && (
            <ul className="ml-checks">
              {rep.checks.map((c) => (
                <li key={c.file}>
                  <Badge tone={c.outdated ? (c.ok ? "warn" : "bad") : c.ok ? "ok" : "bad"}>{c.outdated ? (c.ok ? "ساختِ قدیمی" : "قدیمی و خراب") : c.ok ? "بازخوانی موفق" : "بازخوانی ناموفق"}</Badge> <span dir="ltr">{c.file}</span>
                  {c.detail && (
                    <small>
                      {" "}
                      — استخوان {String(c.detail["bones"] ?? "")}، اکشن {String(c.detail["actions"] ?? "")}، مثلث {String(c.detail["triangles"] ?? "")}
                    </small>
                  )}
                </li>
              ))}
            </ul>
          )}
          {rep.pose_check && (
            <small className="ml-muted">
              راستی‌آزماییِ ژست در Blender (بیشینهٔ خطای زاویهٔ مفصل‌ها): {Object.entries(rep.pose_check).map(([k, v]) => `${k}: ${v.max_deg ?? "—"}°`).join(" · ")}
            </small>
          )}
          {rep.roblox && <Alert tone={rep.roblox.limit_messages?.length ? "warn" : "ok"} title="رُبلاکس">{rep.roblox.limit_messages?.length ? rep.roblox.limit_messages.join(" ") : `قدِ ${rep.roblox.height_studs} استاد، ${rep.roblox.triangles} مثلث؛ در حدّ‌های شناخته‌شدهٔ رُبلاکس.`}</Alert>}
          {(j.result.outdated?.texts ?? []).map((t) => (
            <Alert key={t} tone="warn">{t}</Alert>
          ))}
          {(rep.warnings ?? []).map((w, i) => (
            <Alert key={i} tone="warn">{w}</Alert>
          ))}
        </>
      )}
    </Card>
  );
}

/** راهنمای واردکردن. */
function HowtoPanel({ h }: { h: Howto }) {
  return (
    <div className="ml-howto">
      {Object.entries(h.howto).map(([k, sec]) => (
        <details key={k} open={k === "roblox"}>
          <summary>{sec.title}</summary>
          <ol>
            {sec.steps.map((s, i) => (
              <li key={i}>{s}</li>
            ))}
          </ol>
          {k === "roblox" && (
            <table className="ml-limits">
              <tbody>
                {Object.entries(h.roblox_limits).map(([lk, lv]) => (
                  <tr key={lk}>
                    <td dir="ltr">{lk}</td>
                    <td>{lv.toLocaleString("fa-IR")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </details>
      ))}
    </div>
  );
}

/** صفحهٔ «خروجی». */
export default function ExportPage() {
  const { api, overview, storeId } = useMl();
  const [sp] = useSearchParams();
  const [models, setModels] = useState<Model[]>([]);
  const [clips, setClips] = useState<Clip[]>([]);
  const [q, setQ] = useState("");
  const [model, setModel] = useState("");
  const [picked, setPicked] = useState<string[]>(() => (sp.get("clip") ? [sp.get("clip") as string] : []));
  const [formats, setFormats] = useState<string[]>(["blend", "glb"]);
  const [fps, setFps] = useState(30);
  const [studs, setStuds] = useState(5.5);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [howto, setHowto] = useState<Howto | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ tone: "ok" | "bad"; text: string } | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const reloadJobs = useCallback(() => api.jobs().then((r) => setJobs(r.results.filter((j) => ["export", "preview"].includes(j.kind)))).catch(() => undefined), [api]);

  useEffect(() => {
    Promise.all([api.models(), api.clips({ limit: 200, sort: "name" }), api.howto()])
      .then(([m, c, h]) => {
        const ok = m.results.filter((x) => x.status === "ready" && x.rig_status === "humanoid_ok");
        setModels(ok);
        // پیش‌فرض: شخصیتِ برندِ همین فروشگاه، وگرنه «man»
        setModel((cur) => cur || (ok.find((x) => x.is_brand && x.store === Number(storeId)) ?? ok.find((x) => x.slug === "man") ?? ok[0])?.slug || "");
        setClips(c.results);
        setHowto(h);
      })
      .catch((e) => setErr(errorMessage(e)));
    void reloadJobs();
  }, [api, reloadJobs]);

  useEffect(() => {
    if (!jobs.some((j) => j.status === "queued" || j.status === "running")) return;
    const t = setInterval(() => void reloadJobs(), 5000);
    return () => clearInterval(t);
  }, [jobs, reloadJobs]);

  const shown = useMemo(() => clips.filter((c) => !q || (c.name_fa + c.name_en + c.slug).toLowerCase().includes(q.toLowerCase())).slice(0, 80), [clips, q]);
  const toggle = (slug: string) => setPicked((p) => (p.includes(slug) ? p.filter((x) => x !== slug) : p.length < 12 ? [...p, slug] : p));
  const toggleFmt = (f: string) => setFormats((p) => (p.includes(f) ? p.filter((x) => x !== f) : [...p, f]));

  const submit = async () => {
    setBusy(true);
    setMsg(null);
    try {
      await api.exportJob({ model, clips: picked, formats, options: { fps, height_studs: studs } });
      setMsg({ tone: "ok", text: "درخواست ثبت شد؛ با روشن‌بودنِ سرورِ پردازش خودکار ساخته می‌شود و پایین همین صفحه می‌آید." });
      await reloadJobs();
    } catch (e) {
      setMsg({ tone: "bad", text: errorMessage(e) });
    } finally {
      setBusy(false);
    }
  };

  if (err) return <ErrorBox message={err} />;
  return (
    <div className="ml-export">
      <Card>
        <h2 className="text-lg font-extrabold mb-3">ساختنِ خروجی</h2>
        <div className="ml-form-grid">
          <Field label="مدل">
            <Select value={model} onChange={(e) => setModel(e.target.value)}>
              {models.map((m) => (
                <option key={m.slug} value={m.slug}>
                  {m.name_fa}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="قالب‌ها">
            <div className="ml-formats">
              {Object.entries(overview.formats).map(([f, label]) => (
                <label key={f} className="ml-check">
                  <input type="checkbox" checked={formats.includes(f)} onChange={() => toggleFmt(f)} /> {label}
                </label>
              ))}
            </div>
          </Field>
          <Field label="نرخِ فریم">
            <Select value={String(fps)} onChange={(e) => setFps(Number(e.target.value))}>
              {[24, 30, 60].map((f) => (
                <option key={f} value={f}>
                  {f}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="قد به «استاد» (رُبلاکس)" hint="۱ استاد = ۰٫۲۸ متر؛ آواتارِ معمولی ≈ ۵٫۵">
            <Input type="number" min={3} max={12} step={0.1} value={studs} onChange={(e) => setStuds(Number(e.target.value))} />
          </Field>
        </div>
        <Field label={`حرکت‌ها (${picked.length.toLocaleString("fa-IR")} از حداکثر ۱۲)`}>
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="جست‌وجو در حرکت‌ها…" />
        </Field>
        <div className="ml-pick">
          {shown.map((c) => (
            <label key={c.slug} className={"ml-pick-item" + (picked.includes(c.slug) ? " ml-pick-on" : "")}>
              <input type="checkbox" checked={picked.includes(c.slug)} onChange={() => toggle(c.slug)} /> {c.name_fa}
            </label>
          ))}
        </div>
        <div className="ml-actions">
          <Button disabled={busy || !model || !picked.length || !formats.length} onClick={() => void submit()}>
            ساختِ خروجی
          </Button>
          <small className="ml-muted">سرورِ پردازش: {overview.node.text}</small>
        </div>
        {msg && <Alert tone={msg.tone}>{msg.text}</Alert>}
      </Card>

      <h2 className="text-lg font-extrabold my-4">کارهای اخیر</h2>
      {jobs.length ? jobs.map((j) => <JobCard key={j.id} j={j} />) : <Card>هنوز کاری نیست.</Card>}

      {howto && (
        <>
          <h2 className="text-lg font-extrabold my-4">راهنمای واردکردن</h2>
          <Card>
            <HowtoPanel h={howto} />
          </Card>
        </>
      )}
    </div>
  );
}
