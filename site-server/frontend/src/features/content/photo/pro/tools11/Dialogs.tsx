/** پنجرهٔ «شفافیتِ پرکننده»، «تراز و پخشِ لایه‌ها» و کارتِ «ترکیب‌های لایه» */
import { useEffect, useMemo, useRef, useState } from "react";

import { fa } from "../../../../../components/ui";
import type { Rgba } from "./img";
import { AlignKind, LayerComp, MAX_COMPS, fillOpacity } from "./layerTools";
import { shrink } from "./WarpDialog";

function useEsc(onClose: () => void) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.stopPropagation();
        onClose();
      }
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [onClose]);
}

export function FillDialog({ full, content, onApply, onClose }: { full: Rgba; content: Rgba; onApply: (img: Rgba) => void; onClose: () => void }) {
  const [v, setV] = useState(0);
  const small = useMemo(() => ({ f: shrink(full, 560).img, c: shrink(content, 560).img }), [full, content]);
  const cv = useRef<HTMLCanvasElement>(null);
  useEsc(onClose);
  useEffect(() => {
    const out = fillOpacity(small.f, small.c, v / 100);
    cv.current?.getContext("2d")!.putImageData(new ImageData(new Uint8ClampedArray(out.data), out.w, out.h), 0, 0);
  }, [v, small]);
  return (
    <div className="fx-overlay" data-testid="fill-dialog">
      <div className="fx-dialog" style={{ width: "min(620px, 100%)" }} role="dialog" aria-modal="true" aria-label="شفافیتِ پرکننده" dir="rtl">
        <div className="fx-head"><b>شفافیتِ پرکننده (Fill)</b><button type="button" className="fx-x" onClick={onClose} aria-label="بستن">✕</button></div>
        <div style={{ padding: 14, display: "grid", gap: 10, overflow: "auto" }}>
          <div className="fx-view" style={{ minHeight: 180 }}><canvas ref={cv} width={small.f.w} height={small.f.h} style={{ maxWidth: "100%", maxHeight: "48vh" }} /></div>
          <label className="fx-row"><span>پرکننده</span><span className="fx-range"><input type="range" min={0} max={100} value={v} onChange={(e) => setV(Number(e.target.value))} data-testid="fill-range" /><b>{fa(v)}٪</b></span></label>
          <p className="fx-note">فقط خودِ رنگ/عکسِ لایه کم‌رنگ می‌شود؛ سایه، درخشش و دورخط سرِ جایشان می‌مانند. نتیجه یک لایهٔ تازه است و لایهٔ اصلی پنهان (نه پاک) می‌شود.</p>
        </div>
        <div className="fx-foot">
          <button type="button" className="ws-btn primary" onClick={() => onApply(fillOpacity(full, content, v / 100))} data-testid="fill-apply">اعمال</button>
          <button type="button" className="ws-btn" onClick={onClose}>انصراف</button>
        </div>
      </div>
    </div>
  );
}

const ALIGN: { k: AlignKind; t: string }[] = [
  { k: "right", t: "ترازِ راست" }, { k: "hcenter", t: "وسطِ افقی" }, { k: "left", t: "ترازِ چپ" },
  { k: "top", t: "ترازِ بالا" }, { k: "vcenter", t: "وسطِ عمودی" }, { k: "bottom", t: "ترازِ پایین" },
  { k: "distH", t: "فاصلهٔ برابرِ افقی" }, { k: "distV", t: "فاصلهٔ برابرِ عمودی" },
];

export function AlignDialog({ items, onAlign, onUndo, canUndo, onClose }: { items: { id: string; name: string }[]; onAlign: (ids: string[], kind: AlignKind, ref: "layers" | "canvas") => void; onUndo: () => void; canUndo: boolean; onClose: () => void }) {
  const [ids, setIds] = useState<string[]>(() => items.map((i) => i.id));
  const [ref, setRef] = useState<"layers" | "canvas">("layers");
  useEsc(onClose);
  return (
    <div className="fx-overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose()} data-testid="align-dialog">
      <div className="fx-dialog" style={{ width: "min(480px, 100%)" }} role="dialog" aria-modal="true" aria-label="تراز و پخشِ لایه‌ها" dir="rtl">
        <div className="fx-head"><b>تراز و پخشِ چند لایه</b><button type="button" className="fx-x" onClick={onClose} aria-label="بستن">✕</button></div>
        <div style={{ padding: 14, display: "grid", gap: 10, overflow: "auto" }}>
          {items.length < 2 && <p className="fx-note">برای این کار دست‌کم دو لایهٔ متن، شکل یا تصویرِ دیده‌شده لازم است.</p>}
          <div style={{ display: "grid", gap: 4, maxHeight: "30vh", overflow: "auto" }}>
            {items.map((i) => (
              <label key={i.id} style={{ display: "flex", gap: 8, alignItems: "center", minHeight: 32 }}>
                <input type="checkbox" checked={ids.includes(i.id)} onChange={(e) => setIds(e.target.checked ? [...ids, i.id] : ids.filter((x) => x !== i.id))} />
                <span>{i.name}</span>
              </label>
            ))}
          </div>
          <label className="fx-row"><span>نسبت به</span>
            <select value={ref} onChange={(e) => setRef(e.target.value as "layers" | "canvas")} data-testid="align-ref">
              <option value="layers">خودِ لایه‌های انتخاب‌شده</option><option value="canvas">کلِ عکس</option>
            </select>
          </label>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(3, minmax(0, 1fr))", gap: 6 }}>
            {ALIGN.map((a) => <button key={a.k} type="button" className="ws-btn" disabled={ids.length < (a.k.startsWith("dist") ? (ref === "canvas" ? 2 : 3) : 2)} onClick={() => onAlign(ids, a.k, ref)} data-testid={`align-${a.k}`}>{a.t}</button>)}
          </div>
        </div>
        <div className="fx-foot">
          <button type="button" className="ws-btn primary" onClick={onClose}>تمام</button>
          <button type="button" className="ws-btn" onClick={onUndo} disabled={!canUndo}>↶ برگشت</button>
        </div>
      </div>
    </div>
  );
}

export function CompsCard({ comps, onSave, onApply, onUpdate, onRename, onDelete }: { comps: LayerComp[]; onSave: () => void; onApply: (c: LayerComp) => void; onUpdate: (id: string) => void; onRename: (id: string, name: string) => void; onDelete: (id: string) => void }) {
  return (
    <details className="ws-card" data-testid="comps-card" open={comps.length > 0 || undefined}>
      <summary style={{ cursor: "pointer" }}>ترکیب‌های لایه ({fa(comps.length)})</summary>
      <p className="ws-muted" style={{ fontSize: 12 }}>حالتِ فعلیِ دیده‌شدن و جای لایه‌ها را با یک نام نگه دارید و بینِ چند طرح جابه‌جا شوید.</p>
      {comps.map((c) => (
        <div key={`${c.id}:${c.name}`} style={{ display: "flex", gap: 4, alignItems: "center", marginBottom: 4, flexWrap: "wrap" }}>
          <input className="ws-input" style={{ flex: 1, minWidth: 90 }} defaultValue={c.name} aria-label="نامِ ترکیب" onBlur={(e) => e.target.value.trim() && e.target.value !== c.name && onRename(c.id, e.target.value.trim())} />
          <button type="button" className="ws-btn" onClick={() => onApply(c)} data-testid="comp-apply">نمایش</button>
          <button type="button" className="ws-btn" onClick={() => onUpdate(c.id)} title="حالتِ فعلی جای این ترکیب ذخیره شود">به‌روز</button>
          <button type="button" className="ws-btn" onClick={() => onDelete(c.id)} aria-label={`حذفِ ${c.name}`}>✕</button>
        </div>
      ))}
      <button type="button" className="ws-chip" onClick={onSave} disabled={comps.length >= MAX_COMPS} data-testid="comp-save">+ ذخیرهٔ حالتِ فعلی</button>
    </details>
  );
}
