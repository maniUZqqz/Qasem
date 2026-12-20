/**
 * صفحهٔ «بارگذاری»: حرکت (BVH، GLB/glTF؛ FBX و blend از راهِ سرورِ پردازش)، مدل (GLB، VRM، FBX، OBJ، blend) و «وارد کردن از Blender»
 * (.blend ⇒ مدل‌ها + حرکت‌ها). فایلِ کاربر پیش‌فرض خصوصی است و مسئولیتِ مجوزِ آن با بارگذارنده است (اعلامِ روشن در صفحه).
 * نمادهای اصلی: default UploadPage()، DropBox().
 * وابسته به: components/ui.tsx، ./api، ./Shell.
 * استفاده می‌شود در: features/tools/motionlib/index.tsx.
 */

import { useRef, useState } from "react";

import { errorMessage } from "../../../api/client";
import { Alert, Button, Card, Field, Input, Select } from "../../../components/ui";
import { CATEGORY_FA } from "./api";
import { useMl } from "./Shell";

/** کادرِ انتخاب/رهاکردنِ فایل. */
function DropBox({ accept, file, onFile, hint }: { accept: string; file: File | null; onFile: (f: File | null) => void; hint: string }) {
  const ref = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  return (
    <div
      className={"ml-drop" + (over ? " ml-drop-over" : "")}
      onDragOver={(e) => {
        e.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        onFile(e.dataTransfer.files?.[0] ?? null);
      }}
      onClick={() => ref.current?.click()}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => e.key === "Enter" && ref.current?.click()}
    >
      <input ref={ref} type="file" accept={accept} hidden onChange={(e) => onFile(e.target.files?.[0] ?? null)} />
      {file ? <b dir="ltr">{file.name}</b> : <span>فایل را اینجا رها کنید یا کلیک کنید</span>}
      <small>{hint}</small>
    </div>
  );
}

/** صفحهٔ «بارگذاری». */
export default function UploadPage() {
  const { api, overview, reload } = useMl();
  const L = overview.limits;
  const mb = (n?: number) => ((n ?? 0) / 1048576).toLocaleString("fa-IR");

  const [mf, setMf] = useState<File | null>(null);
  const [mName, setMName] = useState("");
  const [mCat, setMCat] = useState("other");
  const [mShare, setMShare] = useState(false);
  const [mRest, setMRest] = useState("zero");
  const [mLoop, setMLoop] = useState(false);
  const [mMsg, setMMsg] = useState<{ tone: "ok" | "bad" | "info"; text: string } | null>(null);

  const [gf, setGf] = useState<File | null>(null);
  const [gName, setGName] = useState("");
  const [gShare, setGShare] = useState(false);
  const [gRig, setGRig] = useState(true);
  const [gMsg, setGMsg] = useState<{ tone: "ok" | "bad" | "info"; text: string } | null>(null);

  const [bf, setBf] = useState<File | null>(null);
  const [bName, setBName] = useState("");
  const [bMsg, setBMsg] = useState<{ tone: "ok" | "bad" | "info"; text: string } | null>(null);
  const [busy, setBusy] = useState("");

  const upMotion = async () => {
    if (!mf) return;
    setBusy("m");
    setMMsg(null);
    try {
      const r = await api.uploadClip(mf, { name: mName || undefined, category: mCat, visibility: mShare ? "store" : "private", rest: mRest, loop: mLoop });
      setMMsg({ tone: r.clips.length ? "ok" : "info", text: r.message });
      setMf(null);
      await reload();
    } catch (e) {
      setMMsg({ tone: "bad", text: errorMessage(e) });
    } finally {
      setBusy("");
    }
  };
  const upModel = async () => {
    if (!gf) return;
    setBusy("g");
    setGMsg(null);
    try {
      const r = await api.uploadModel(gf, { name: gName || undefined, visibility: gShare ? "store" : "private", autorig: gRig });
      setGMsg({ tone: r.model.status === "ready" ? "ok" : "info", text: r.message + (r.model.warnings.length ? " — " + r.model.warnings.join(" ") : "") });
      setGf(null);
      await reload();
    } catch (e) {
      setGMsg({ tone: "bad", text: errorMessage(e) });
    } finally {
      setBusy("");
    }
  };
  const upBlend = async () => {
    if (!bf) return;
    setBusy("b");
    setBMsg(null);
    try {
      const r = await api.importBlend(bf, { name: bName || undefined, visibility: "private" });
      setBMsg({ tone: "info", text: r.message });
      setBf(null);
    } catch (e) {
      setBMsg({ tone: "bad", text: errorMessage(e) });
    } finally {
      setBusy("");
    }
  };

  return (
    <div className="ml-upload">
      <Alert tone="warn" title="مجوز">
        {overview.upload_notice}
      </Alert>

      <Card>
        <h2 className="text-lg font-extrabold mb-2">بارگذاریِ حرکت</h2>
        <DropBox accept=".bvh,.glb,.gltf,.fbx,.blend" file={mf} onFile={setMf} hint={`BVH و GLB/glTF همین‌جا پردازش می‌شود؛ FBX و blend روی سرورِ پردازش. تا ${mb(L.motion_bytes)} مگابایت.`} />
        <div className="ml-form-grid">
          <Field label="نام">
            <Input value={mName} onChange={(e) => setMName(e.target.value)} placeholder="اختیاری" />
          </Field>
          <Field label="دسته">
            <Select value={mCat} onChange={(e) => setMCat(e.target.value)}>
              {Object.entries(CATEGORY_FA).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="ژستِ استراحتِ BVH" hint="فایل‌های CMU (cgspeed) در فریمِ اول ژستِ T دارند">
            <Select value={mRest} onChange={(e) => setMRest(e.target.value)}>
              <option value="zero">ژستِ صفرِ فایل (پیش‌فرض)</option>
              <option value="first">فریمِ اول ژستِ T است</option>
            </Select>
          </Field>
        </div>
        <div className="ml-controls">
          <label className="ml-check">
            <input type="checkbox" checked={mLoop} onChange={(e) => setMLoop(e.target.checked)} /> تلاش برای حلقه‌کردن (راه رفتن/دویدن)
          </label>
          <label className="ml-check">
            <input type="checkbox" checked={mShare} onChange={(e) => setMShare(e.target.checked)} /> اشتراک با تیم (پیش‌فرض: فقط من)
          </label>
          <Button disabled={!mf || busy === "m"} onClick={() => void upMotion()}>
            {busy === "m" ? "در حالِ پردازش…" : "بارگذاریِ حرکت"}
          </Button>
        </div>
        {mMsg && <Alert tone={mMsg.tone}>{mMsg.text}</Alert>}
        <small className="ml-muted">حرکت به اسکلتِ مشترکِ NM-H22 بازهدف‌گیری، هموار، روی زمین و بی‌لغزشِ پا می‌شود؛ جهتِ شروع +Z و حداکثر ۶۰ ثانیه.</small>
      </Card>

      <Card>
        <h2 className="text-lg font-extrabold mb-2">بارگذاریِ مدل</h2>
        <DropBox accept=".glb,.gltf,.vrm,.fbx,.obj,.blend" file={gf} onFile={setGf} hint={`GLB/VRM تا ${mb(L.native_model_bytes)} مگابایت همین‌جا وارسی می‌شود؛ بقیه و فایل‌های بزرگ‌تر (تا ${mb(L.model_bytes)}) روی سرورِ پردازش. حداکثر ${(L.triangles ?? 0).toLocaleString("fa-IR")} مثلث.`} />
        <div className="ml-form-grid">
          <Field label="نام">
            <Input value={gName} onChange={(e) => setGName(e.target.value)} placeholder="اختیاری" />
          </Field>
        </div>
        <div className="ml-controls">
          <label className="ml-check">
            <input type="checkbox" checked={gRig} onChange={(e) => setGRig(e.target.checked)} /> اگر اسکلت ندارد خودکار اسکلت‌گذاری شود (انسانِ ایستاده در ژستِ T)
          </label>
          <label className="ml-check">
            <input type="checkbox" checked={gShare} onChange={(e) => setGShare(e.target.checked)} /> اشتراک با تیم
          </label>
          <Button disabled={!gf || busy === "g"} onClick={() => void upModel()}>
            {busy === "g" ? "در حالِ وارسی…" : "بارگذاریِ مدل"}
          </Button>
        </div>
        {gMsg && <Alert tone={gMsg.tone}>{gMsg.text}</Alert>}
        <small className="ml-muted">فایل فقط خوانده می‌شود (هیچ کدی اجرا نمی‌شود)؛ مرجعِ بیرونی رد می‌شود. مجوزِ VRM از داخلِ فایل خوانده و هشدار داده می‌شود.</small>
      </Card>

      <Card>
        <h2 className="text-lg font-extrabold mb-2">وارد کردن از Blender</h2>
        <DropBox accept=".blend" file={bf} onFile={setBf} hint="فایلِ .blend روی سرورِ پردازش (Blender بی‌سر، بدونِ اجرای اسکریپتِ داخلِ فایل) باز می‌شود؛ مدلِ انسان‌نما و هر Action به‌صورتِ حرکت برداشته می‌شود." />
        <div className="ml-controls">
          <Input value={bName} onChange={(e) => setBName(e.target.value)} placeholder="نام (اختیاری)" aria-label="نام" />
          <Button disabled={!bf || busy === "b"} onClick={() => void upBlend()}>
            {busy === "b" ? "در حالِ ارسال…" : "وارد کردن از blend"}
          </Button>
        </div>
        {bMsg && <Alert tone={bMsg.tone}>{bMsg.text}</Alert>}
      </Card>
    </div>
  );
}
