/**
 * بازرسِ «جلوه‌های لایه» (بیرونی: سایه، درخشش، دورخط؛ درونی: پوششِ رنگ، نقش، ساتن، درخششِ درونی، سایهٔ درونی، لبهٔ برجسته؛ و شفافیتِ پُری) و `GroupInspector`.
 * نمادهای اصلی: DEFAULT_SHADOW، DEFAULT_STROKE، DEFAULT_GLOW، DEFAULT_OVERLAY، DEFAULT_INNER_GLOW، DEFAULT_INNER، FxBlock()، GroupInspector().
 * وابسته به: components/ui.tsx، features/content/photo/pro/panelTypes.ts،
 * features/content/photo/pro/tree.ts، features/content/photo/pro/types.ts، ./panels.css.
 * استفاده می‌شود در: features/content/photo/pro/LayerInspector.tsx.
 */

import { ReactNode, useCallback, useEffect, useRef } from "react";

import { Select, fa } from "../../../../components/ui";
import type { Hist, ProActions } from "./panelTypes";
import { descendantIds } from "./tree";
import {
  BLEND_MODES, BlendMode, FxBevel, FxGlow, FxOverlay, FxPattern, FxSatin, FxShadow, FxStroke, GroupLayer, ImageLayer, Layer, LayerFx, ProState, ShapeLayer, TextLayer,
} from "./types";
import "./panels.css";

/** بازرسِ «جلوه‌های لایه» (سه جلوهٔ بیرونی، شش جلوهٔ درونی و شفافیتِ پُری) برای تصویر/متن/شکل + بازرسِ گروه. هر دو با پیش‌نمایشِ زنده (hist.live / hist.end). */

const round = (v: number, d = 2) => Math.round(v * 10 ** d) / 10 ** d;

/**
 * ثابت «DEFAULT_SHADOW»: سایهٔ پیش‌فرض.
 * کلیدها: color، opacity، blur، dx، dy.
 */
export const DEFAULT_SHADOW: FxShadow = { color: "#000000", opacity: 0.5, blur: 0.012, dx: 0.01, dy: 0.01 };

/**
 * ثابت «DEFAULT_STROKE»: خط دورِ پیش‌فرض.
 * کلیدها: color، w، opacity.
 */
export const DEFAULT_STROKE: FxStroke = { color: "#ffffff", w: 0.004, opacity: 1 };

/**
 * ثابت «DEFAULT_GLOW»: درخششِ پیش‌فرض.
 * کلیدها: color، opacity، blur، size.
 */
export const DEFAULT_GLOW: FxGlow = { color: "#ffd479", opacity: 0.8, blur: 0.02, size: 0.006 };

/** پیش‌فرضِ جلوه‌های درونی؛ همان عددهای layers._norm_fx در سایت */
export const DEFAULT_OVERLAY: FxOverlay = { color: "#2563eb", color2: null, angle: 90, opacity: 1 };
export const DEFAULT_PATTERN: FxPattern = { kind: "stripes", color: "#ffffff", size: 0.02, angle: 45, opacity: 0.35 };
export const DEFAULT_SATIN: FxSatin = { color: "#000000", opacity: 0.45, blur: 0.008, dist: 0.012, angle: 20 };
export const DEFAULT_BEVEL: FxBevel = { light: "#ffffff", dark: "#000000", opacity: 0.6, size: 0.004, soft: 0.002, angle: 45 };
export const DEFAULT_INNER_GLOW: FxGlow = { color: "#fff3c4", opacity: 0.7, blur: 0.01, size: 0.002 };
export const DEFAULT_INNER: FxShadow = { color: "#000000", opacity: 0.5, blur: 0.008, dx: 0.005, dy: 0.005 };

/** جلوه‌ها بی کلیدهای خالیِ درونی؛ اگر هیچ جلوه‌ای نماند null (همان چیزی که سایت ذخیره می‌کند) */
export function tidyFx(fx: LayerFx): LayerFx | null {
  const out: LayerFx = { shadow: fx.shadow, stroke: fx.stroke, glow: fx.glow };
  if (fx.overlay) out.overlay = fx.overlay;
  if (fx.inner_glow) out.inner_glow = fx.inner_glow;
  if (fx.inner) out.inner = fx.inner;
  if (fx.pattern) out.pattern = fx.pattern;
  if (fx.satin) out.satin = fx.satin;
  if (fx.bevel) out.bevel = fx.bevel;
  if (fx.fill !== undefined && fx.fill < 1) out.fill = fx.fill;
  return Object.values(out).some(Boolean) || out.fill !== undefined ? out : null;
}

/**
 * کامپوننت React «Num»: عدد.
 * ورودی‌ها (props): label، value، min، max، step، onLive، onEnd، fmt، testId.
 * خروجی: JSX.
 */
function Num({
  label, value, min, max, step, onLive, onEnd, fmt, testId,
}: {
  label: string; value: number; min: number; max: number; step: number; onLive: (v: number) => void; onEnd: () => void; fmt?: (v: number) => string; testId?: string;
}) {
  return (
    <label className="ws-slider">
      <span className="ws-slider-head">
        <span>{label}</span>
        <span className="ws-slider-val" dir="ltr">{fmt ? fmt(value) : fa(round(value))}</span>
      </span>
      <input
        type="range" min={min} max={max} step={step} value={value} aria-label={label} data-testid={testId}
        onChange={(e) => onLive(Number(e.target.value))} onPointerUp={onEnd} onKeyUp={onEnd} onBlur={onEnd}
      />
    </label>
  );
}

/**
 * کامپوننت React «ColorRow»: ردیفِ رنگ.
 * ورودی‌ها (props): label، value، onLive، onEnd، testId.
 * خروجی: JSX.
 */
function ColorRow({ label, value, onLive, onEnd, testId }: { label: string; value: string; onLive: (v: string) => void; onEnd: () => void; testId?: string }) {
  return (
    <div className="pn-colorrow">
      <span>{label}</span>
      <input type="color" className="pn-color" value={/^#[0-9a-fA-F]{6}$/.test(value) ? value : "#ffffff"} aria-label={label} data-testid={testId}
        onChange={(e) => onLive(e.target.value)} onBlur={onEnd} />
    </div>
  );
}

/**
 * کامپوننت React «Sub»: زیر.
 * ورودی‌ها (props): title، children، right.
 * خروجی: JSX.
 */
function Sub({ title, children, right }: { title: string; children?: ReactNode; right?: ReactNode }) {
  return (
    <div className="pn-sub">
      <div className="pn-sub-head">
        <span>{title}</span>
        {right}
      </div>
      {children}
    </div>
  );
}

/**
 * کامپوننت React «Check»: بررسی.
 * ورودی‌ها (props): checked، onChange، children، testId.
 * خروجی: JSX.
 */
function Check({ checked, onChange, children, testId }: { checked: boolean; onChange: (v: boolean) => void; children: ReactNode; testId?: string }) {
  return (
    <label className="pn-check">
      <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} data-testid={testId} />
      <span>{children}</span>
    </label>
  );
}

/** پایانِ ویرایش بعد از چند لحظه بی‌کاری (برای انتخابگرِ رنگ و نام) */
function useIdleEnd(hist: Hist, ms = 600) {
  const timer = useRef<number | undefined>(undefined);
  const pending = useRef<string | null>(null);
  const histRef = useRef(hist);
  histRef.current = hist;
  /**
   * تابعِ پایدار (useCallback) «flush»: تخلیه.
   * خروجی: بدون مقدار.
   * وابسته به: [].
   */
  const flush = useCallback(() => {
    window.clearTimeout(timer.current);
    if (pending.current !== null) {
      const label = pending.current;
      pending.current = null;
      histRef.current.end(label);
    }
  }, []);
  /**
   * تابعِ پایدار (useCallback) «schedule»: زمان‌بندی.
   * ورودی: label: string.
   * خروجی: بدون مقدار.
   * اثر جانبی: زمان‌بندی (setTimeout).
   * وابسته به: [flush, ms].
   */
  const schedule = useCallback((label: string) => {
    pending.current = label;
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(flush, ms);
  }, [flush, ms]);
  useEffect(() => flush, [flush]);
  return { schedule, flush };
}

/**
 * تابع «pct»: درصد.
 * ورودی: v: number.
 * خروجی: string.
 */
const pct = (v: number) => `${fa(round(v, 1))}٪`;

type FxHost = ImageLayer | TextLayer | ShapeLayer;
const EMPTY: LayerFx = { shadow: null, stroke: null, glow: null };

/** «جلوه‌های لایه»: سایه، درخشش، دورخط، شش جلوهٔ درونی و شفافیتِ پُری — پیش از حالتِ ترکیب/پیدایی/ماسک در خودِ لایه پخته می‌شوند؛ طول‌ها کسری از پهنای عکس */
export function FxBlock({ layer, hist }: { layer: FxHost; hist: Hist }) {
  const id = layer.id;
  const idle = useIdleEnd(hist);
  const fx: LayerFx = layer.fx ?? EMPTY;
  /**
   * تابع «put»: put.
   * ورودی: next: LayerFx.
   * خروجی: بدون مقدار.
   */
  const put = (next: LayerFx) => (s: ProState): ProState => ({
    ...s,
    layers: s.layers.map((l) => (l.id === id && (l.type === "image" || l.type === "text" || l.type === "shape")
      ? ({ ...l, fx: tidyFx(next) } as Layer) : l)),
  });
  /**
   * تابع «live»: زنده.
   * ورودی: next: LayerFx.
   * خروجی: نتیجهٔ hist.live().
   */
  const live = (next: LayerFx) => hist.live(put(next));
  /**
   * تابع «apply»: اعمال.
   * ورودی: label: string، next: LayerFx.
   * خروجی: نتیجهٔ hist.apply().
   */
  const apply = (label: string, next: LayerFx) => hist.apply(label, put(next));
  const sh = fx.shadow;
  const st = fx.stroke;
  const gl = fx.glow;
  const ov = fx.overlay;
  const ig = fx.inner_glow;
  const ins = fx.inner;
  const pt = fx.pattern;
  const sa = fx.satin;
  const bv = fx.bevel;
  return (
    <div className="pn-fxbox" data-testid="fx-block">
      <div className="pn-sub-head" style={{ marginBottom: 6 }}><span>جلوه‌های لایه</span></div>

      <Sub title="سایهٔ لایه" right={<Check checked={!!sh} testId="fx-shadow" onChange={(v) => apply("سایهٔ لایه", { ...fx, shadow: v ? DEFAULT_SHADOW : null })}>فعال</Check>}>
        {sh && (
          <>
            <ColorRow label="رنگ" value={sh.color} testId="fx-shadow-color" onLive={(v) => { live({ ...fx, shadow: { ...sh, color: v } }); idle.schedule("رنگِ سایه"); }} onEnd={idle.flush} />
            <Num label="شدت" value={sh.opacity * 100} min={0} max={100} step={1} fmt={(v) => `${fa(round(v, 0))}٪`} testId="fx-shadow-opacity"
              onLive={(v) => live({ ...fx, shadow: { ...sh, opacity: v / 100 } })} onEnd={() => hist.end("شدتِ سایه")} />
            <Num label="محوشدگی (٪ پهنای عکس)" value={sh.blur * 100} min={0} max={10} step={0.1} fmt={pct} testId="fx-shadow-blur"
              onLive={(v) => live({ ...fx, shadow: { ...sh, blur: v / 100 } })} onEnd={() => hist.end("محوشدگیِ سایه")} />
            <Num label="جابه‌جاییِ افقی" value={sh.dx * 100} min={-10} max={10} step={0.1} fmt={pct} testId="fx-shadow-dx"
              onLive={(v) => live({ ...fx, shadow: { ...sh, dx: v / 100 } })} onEnd={() => hist.end("جابه‌جاییِ سایه")} />
            <Num label="جابه‌جاییِ عمودی" value={sh.dy * 100} min={-10} max={10} step={0.1} fmt={pct} testId="fx-shadow-dy"
              onLive={(v) => live({ ...fx, shadow: { ...sh, dy: v / 100 } })} onEnd={() => hist.end("جابه‌جاییِ سایه")} />
          </>
        )}
      </Sub>

      <Sub title="درخششِ لایه" right={<Check checked={!!gl} testId="fx-glow" onChange={(v) => apply("درخششِ لایه", { ...fx, glow: v ? DEFAULT_GLOW : null })}>فعال</Check>}>
        {gl && (
          <>
            <ColorRow label="رنگ" value={gl.color} testId="fx-glow-color" onLive={(v) => { live({ ...fx, glow: { ...gl, color: v } }); idle.schedule("رنگِ درخشش"); }} onEnd={idle.flush} />
            <Num label="شدت" value={gl.opacity * 100} min={0} max={100} step={1} fmt={(v) => `${fa(round(v, 0))}٪`} testId="fx-glow-opacity"
              onLive={(v) => live({ ...fx, glow: { ...gl, opacity: v / 100 } })} onEnd={() => hist.end("شدتِ درخشش")} />
            <Num label="پخش‌شدگی (محو، ٪ پهنای عکس)" value={gl.blur * 100} min={0} max={10} step={0.1} fmt={pct} testId="fx-glow-blur"
              onLive={(v) => live({ ...fx, glow: { ...gl, blur: v / 100 } })} onEnd={() => hist.end("پخش‌شدگیِ درخشش")} />
            <Num label="اندازه (گسترشِ لبه)" value={gl.size * 100} min={0} max={3} step={0.05} fmt={(v) => `${fa(round(v, 2))}٪`} testId="fx-glow-size"
              onLive={(v) => live({ ...fx, glow: { ...gl, size: v / 100 } })} onEnd={() => hist.end("اندازهٔ درخشش")} />
          </>
        )}
      </Sub>

      <Sub title="دورِ لایه (خطِ بیرونی)" right={<Check checked={!!st} testId="fx-stroke" onChange={(v) => apply("دورِ لایه", { ...fx, stroke: v ? DEFAULT_STROKE : null })}>فعال</Check>}>
        {st && (
          <>
            <ColorRow label="رنگ" value={st.color} testId="fx-stroke-color" onLive={(v) => { live({ ...fx, stroke: { ...st, color: v } }); idle.schedule("رنگِ دور"); }} onEnd={idle.flush} />
            <Num label="ضخامت (٪ پهنای عکس)" value={st.w * 100} min={0} max={3} step={0.05} fmt={(v) => `${fa(round(v, 2))}٪`} testId="fx-stroke-w"
              onLive={(v) => live({ ...fx, stroke: { ...st, w: v / 100 } })} onEnd={() => hist.end("ضخامتِ دورِ لایه")} />
            <Num label="شدت" value={st.opacity * 100} min={0} max={100} step={1} fmt={(v) => `${fa(round(v, 0))}٪`} testId="fx-stroke-opacity"
              onLive={(v) => live({ ...fx, stroke: { ...st, opacity: v / 100 } })} onEnd={() => hist.end("شدتِ دورِ لایه")} />
          </>
        )}
      </Sub>

      <Sub title="پوششِ رنگ" right={<Check checked={!!ov} testId="fx-overlay" onChange={(v) => apply("پوششِ رنگ", { ...fx, overlay: v ? DEFAULT_OVERLAY : null })}>فعال</Check>}>
        {ov && (
          <>
            <ColorRow label="رنگ" value={ov.color} testId="fx-overlay-color" onLive={(v) => { live({ ...fx, overlay: { ...ov, color: v } }); idle.schedule("رنگِ پوشش"); }} onEnd={idle.flush} />
            <Check checked={!!ov.color2} testId="fx-overlay-gradient" onChange={(v) => apply("شیبِ پوشش", { ...fx, overlay: { ...ov, color2: v ? "#ffffff" : null } })}>شیبِ دورنگ</Check>
            {ov.color2 && (
              <>
                <ColorRow label="رنگِ دوم" value={ov.color2} testId="fx-overlay-color2" onLive={(v) => { live({ ...fx, overlay: { ...ov, color2: v } }); idle.schedule("رنگِ دومِ پوشش"); }} onEnd={idle.flush} />
                <Num label="زاویه" value={ov.angle} min={-180} max={180} step={1} fmt={(v) => `${fa(round(v, 0))}°`} testId="fx-overlay-angle"
                  onLive={(v) => live({ ...fx, overlay: { ...ov, angle: v } })} onEnd={() => hist.end("زاویهٔ پوشش")} />
              </>
            )}
            <Num label="شدت" value={ov.opacity * 100} min={0} max={100} step={1} fmt={(v) => `${fa(round(v, 0))}٪`} testId="fx-overlay-opacity"
              onLive={(v) => live({ ...fx, overlay: { ...ov, opacity: v / 100 } })} onEnd={() => hist.end("شدتِ پوشش")} />
          </>
        )}
      </Sub>

      <Sub title="سایهٔ درونی" right={<Check checked={!!ins} testId="fx-inner" onChange={(v) => apply("سایهٔ درونی", { ...fx, inner: v ? DEFAULT_INNER : null })}>فعال</Check>}>
        {ins && (
          <>
            <ColorRow label="رنگ" value={ins.color} testId="fx-inner-color" onLive={(v) => { live({ ...fx, inner: { ...ins, color: v } }); idle.schedule("رنگِ سایهٔ درونی"); }} onEnd={idle.flush} />
            <Num label="شدت" value={ins.opacity * 100} min={0} max={100} step={1} fmt={(v) => `${fa(round(v, 0))}٪`} testId="fx-inner-opacity"
              onLive={(v) => live({ ...fx, inner: { ...ins, opacity: v / 100 } })} onEnd={() => hist.end("شدتِ سایهٔ درونی")} />
            <Num label="محوشدگی (٪ پهنای عکس)" value={ins.blur * 100} min={0} max={5} step={0.05} fmt={(v) => `${fa(round(v, 2))}٪`} testId="fx-inner-blur"
              onLive={(v) => live({ ...fx, inner: { ...ins, blur: v / 100 } })} onEnd={() => hist.end("محوشدگیِ سایهٔ درونی")} />
            <Num label="جابه‌جاییِ افقی" value={ins.dx * 100} min={-5} max={5} step={0.05} fmt={(v) => `${fa(round(v, 2))}٪`} testId="fx-inner-dx"
              onLive={(v) => live({ ...fx, inner: { ...ins, dx: v / 100 } })} onEnd={() => hist.end("جابه‌جاییِ سایهٔ درونی")} />
            <Num label="جابه‌جاییِ عمودی" value={ins.dy * 100} min={-5} max={5} step={0.05} fmt={(v) => `${fa(round(v, 2))}٪`} testId="fx-inner-dy"
              onLive={(v) => live({ ...fx, inner: { ...ins, dy: v / 100 } })} onEnd={() => hist.end("جابه‌جاییِ سایهٔ درونی")} />
          </>
        )}
      </Sub>

      <Sub title="درخششِ درونی" right={<Check checked={!!ig} testId="fx-inner-glow" onChange={(v) => apply("درخششِ درونی", { ...fx, inner_glow: v ? DEFAULT_INNER_GLOW : null })}>فعال</Check>}>
        {ig && (
          <>
            <ColorRow label="رنگ" value={ig.color} testId="fx-inner-glow-color" onLive={(v) => { live({ ...fx, inner_glow: { ...ig, color: v } }); idle.schedule("رنگِ درخششِ درونی"); }} onEnd={idle.flush} />
            <Num label="شدت" value={ig.opacity * 100} min={0} max={100} step={1} fmt={(v) => `${fa(round(v, 0))}٪`} testId="fx-inner-glow-opacity"
              onLive={(v) => live({ ...fx, inner_glow: { ...ig, opacity: v / 100 } })} onEnd={() => hist.end("شدتِ درخششِ درونی")} />
            <Num label="پخش‌شدگی (محو، ٪ پهنای عکس)" value={ig.blur * 100} min={0} max={5} step={0.05} fmt={(v) => `${fa(round(v, 2))}٪`} testId="fx-inner-glow-blur"
              onLive={(v) => live({ ...fx, inner_glow: { ...ig, blur: v / 100 } })} onEnd={() => hist.end("پخش‌شدگیِ درخششِ درونی")} />
            <Num label="اندازه (از لبه به درون)" value={ig.size * 100} min={0} max={3} step={0.05} fmt={(v) => `${fa(round(v, 2))}٪`} testId="fx-inner-glow-size"
              onLive={(v) => live({ ...fx, inner_glow: { ...ig, size: v / 100 } })} onEnd={() => hist.end("اندازهٔ درخششِ درونی")} />
          </>
        )}
      </Sub>
      <Sub title="لبهٔ برجسته" right={<Check checked={!!bv} testId="fx-bevel" onChange={(v) => apply("لبهٔ برجسته", { ...fx, bevel: v ? DEFAULT_BEVEL : null })}>فعال</Check>}>
        {bv && (
          <>
            <ColorRow label="رنگِ لبهٔ روشن" value={bv.light} testId="fx-bevel-light" onLive={(v) => { live({ ...fx, bevel: { ...bv, light: v } }); idle.schedule("رنگِ لبهٔ روشن"); }} onEnd={idle.flush} />
            <ColorRow label="رنگِ لبهٔ تیره" value={bv.dark} testId="fx-bevel-dark" onLive={(v) => { live({ ...fx, bevel: { ...bv, dark: v } }); idle.schedule("رنگِ لبهٔ تیره"); }} onEnd={idle.flush} />
            <Num label="شدت" value={bv.opacity * 100} min={0} max={100} step={1} fmt={(v) => `${fa(round(v, 0))}٪`} testId="fx-bevel-opacity"
              onLive={(v) => live({ ...fx, bevel: { ...bv, opacity: v / 100 } })} onEnd={() => hist.end("شدتِ لبهٔ برجسته")} />
            <Num label="ضخامتِ لبه" value={bv.size * 100} min={0} max={3} step={0.05} fmt={(v) => `${fa(round(v, 2))}٪`} testId="fx-bevel-size"
              onLive={(v) => live({ ...fx, bevel: { ...bv, size: v / 100 } })} onEnd={() => hist.end("ضخامتِ لبهٔ برجسته")} />
            <Num label="نرمی" value={bv.soft * 100} min={0} max={3} step={0.05} fmt={(v) => `${fa(round(v, 2))}٪`} testId="fx-bevel-soft"
              onLive={(v) => live({ ...fx, bevel: { ...bv, soft: v / 100 } })} onEnd={() => hist.end("نرمیِ لبهٔ برجسته")} />
            <Num label="جهتِ نور" value={bv.angle} min={-180} max={180} step={1} fmt={(v) => `${fa(round(v, 0))}°`} testId="fx-bevel-angle"
              onLive={(v) => live({ ...fx, bevel: { ...bv, angle: v } })} onEnd={() => hist.end("جهتِ نور")} />
          </>
        )}
      </Sub>

      <Sub title="نقشِ تکرارشونده" right={<Check checked={!!pt} testId="fx-pattern" onChange={(v) => apply("نقشِ تکرارشونده", { ...fx, pattern: v ? DEFAULT_PATTERN : null })}>فعال</Check>}>
        {pt && (
          <>
            <label className="ws-field" style={{ margin: 0 }}>
              <span>نقش</span>
              <Select className="pn-select-full" value={pt.kind} aria-label="نقش" data-testid="fx-pattern-kind" onChange={(e) => apply("نقشِ لایه", { ...fx, pattern: { ...pt, kind: e.target.value as FxPattern["kind"] } })}>
                <option value="stripes">راه‌راه</option><option value="dots">نقطه‌چین</option><option value="checker">شطرنجی</option>
              </Select>
            </label>
            <ColorRow label="رنگِ نقش" value={pt.color} testId="fx-pattern-color" onLive={(v) => { live({ ...fx, pattern: { ...pt, color: v } }); idle.schedule("رنگِ نقش"); }} onEnd={idle.flush} />
            <Num label="شدت" value={pt.opacity * 100} min={0} max={100} step={1} fmt={(v) => `${fa(round(v, 0))}٪`} testId="fx-pattern-opacity"
              onLive={(v) => live({ ...fx, pattern: { ...pt, opacity: v / 100 } })} onEnd={() => hist.end("شدتِ نقش")} />
            <Num label="اندازهٔ نقش" value={pt.size * 100} min={0.3} max={15} step={0.1} fmt={(v) => `${fa(round(v, 2))}٪`} testId="fx-pattern-size"
              onLive={(v) => live({ ...fx, pattern: { ...pt, size: v / 100 } })} onEnd={() => hist.end("اندازهٔ نقش")} />
            <Num label="زاویهٔ نقش" value={pt.angle} min={-180} max={180} step={1} fmt={(v) => `${fa(round(v, 0))}°`} testId="fx-pattern-angle"
              onLive={(v) => live({ ...fx, pattern: { ...pt, angle: v } })} onEnd={() => hist.end("زاویهٔ نقش")} />
          </>
        )}
      </Sub>

      <Sub title="ساتن" right={<Check checked={!!sa} testId="fx-satin" onChange={(v) => apply("ساتن", { ...fx, satin: v ? DEFAULT_SATIN : null })}>فعال</Check>}>
        {sa && (
          <>
            <ColorRow label="رنگِ ساتن" value={sa.color} testId="fx-satin-color" onLive={(v) => { live({ ...fx, satin: { ...sa, color: v } }); idle.schedule("رنگِ ساتن"); }} onEnd={idle.flush} />
            <Num label="شدت" value={sa.opacity * 100} min={0} max={100} step={1} fmt={(v) => `${fa(round(v, 0))}٪`} testId="fx-satin-opacity"
              onLive={(v) => live({ ...fx, satin: { ...sa, opacity: v / 100 } })} onEnd={() => hist.end("شدتِ ساتن")} />
            <Num label="فاصله" value={sa.dist * 100} min={0} max={10} step={0.05} fmt={(v) => `${fa(round(v, 2))}٪`} testId="fx-satin-dist"
              onLive={(v) => live({ ...fx, satin: { ...sa, dist: v / 100 } })} onEnd={() => hist.end("فاصلهٔ ساتن")} />
            <Num label="محوشدگی" value={sa.blur * 100} min={0} max={5} step={0.05} fmt={(v) => `${fa(round(v, 2))}٪`} testId="fx-satin-blur"
              onLive={(v) => live({ ...fx, satin: { ...sa, blur: v / 100 } })} onEnd={() => hist.end("محوشدگیِ ساتن")} />
            <Num label="زاویهٔ ساتن" value={sa.angle} min={-180} max={180} step={1} fmt={(v) => `${fa(round(v, 0))}°`} testId="fx-satin-angle"
              onLive={(v) => live({ ...fx, satin: { ...sa, angle: v } })} onEnd={() => hist.end("زاویهٔ ساتن")} />
          </>
        )}
      </Sub>

      <Num label="شفافیتِ پُری (جلوه‌ها می‌مانند)" value={(fx.fill ?? 1) * 100} min={0} max={100} step={1} fmt={(v) => `${fa(round(v, 0))}٪`} testId="fx-fill"
        onLive={(v) => live({ ...fx, fill: v / 100 })} onEnd={() => hist.end("شفافیتِ پُری")} />
      <p className="pn-hint">جلوه‌ها پیش از حالتِ ترکیب، شفافیت و ماسک در خودِ لایه ساخته می‌شوند و با لایه می‌چرخند.</p>
    </div>
  );
}

/** بازرسِ گروه: نام، شفافیت، حالتِ ترکیب، بسته/باز؛ ماسکِ گروه از نوارِ زیرِ فهرستِ لایه‌ها (مثلِ هر لایه) */
export function GroupInspector({ layer, state, hist, actions }: { layer: GroupLayer; state: ProState; hist: Hist; actions: ProActions }) {
  const id = layer.id;
  const idle = useIdleEnd(hist);
  const kids = descendantIds(state.layers, id).length;
  /**
   * تابع «map»: نگاشت.
   * ورودی: fn: (l: GroupLayer) => GroupLayer.
   * خروجی: بدون مقدار.
   */
  const map = (fn: (l: GroupLayer) => GroupLayer) => (s: ProState): ProState => ({
    ...s, layers: s.layers.map((l) => (l.id === id && l.type === "group" ? fn(l) : l)),
  });
  return (
    <div data-testid="group-inspector">
      <Sub title="گروه" right={<span className="pn-count" data-testid="group-count">{fa(kids)} لایه</span>}>
        <label className="ws-field" style={{ margin: 0 }}>
          <span>نام</span>
          <input
            className="u-input" value={layer.name} maxLength={60} aria-label="نامِ گروه" data-testid="group-name"
            onChange={(e) => { hist.live(map((l) => ({ ...l, name: e.target.value.slice(0, 60) }))); idle.schedule("نامِ گروه"); }} onBlur={idle.flush}
          />
        </label>
        <Num label="شفافیتِ گروه" value={layer.opacity * 100} min={0} max={100} step={1} fmt={(v) => `${fa(round(v, 0))}٪`} testId="group-opacity"
          onLive={(v) => hist.live(map((l) => ({ ...l, opacity: v / 100 })))} onEnd={() => hist.end("شفافیتِ گروه")} />
        <label className="ws-field" style={{ margin: 0 }}>
          <span>حالتِ ترکیبِ گروه</span>
          <Select className="pn-select-full" value={layer.blend} aria-label="حالتِ ترکیبِ گروه" data-testid="group-blend"
            onChange={(e) => hist.apply("حالتِ ترکیبِ گروه", map((l) => ({ ...l, blend: e.target.value as BlendMode })))}>
            {BLEND_MODES.map((b) => <option key={b.value} value={b.value}>{b.label}</option>)}
          </Select>
        </label>
        <Check checked={!layer.collapsed} testId="group-open" onChange={(v) => actions.setCollapsed(id, !v)}>باز (لایه‌های داخل در فهرست دیده شوند)</Check>
        <div className="pn-actions" style={{ marginTop: 4 }}>
          <button type="button" className="pn-btn" data-testid="group-inspector-ungroup" disabled={layer.locked} onClick={() => actions.ungroup(id)}>بازکردنِ گروه</button>
        </div>
      </Sub>
      <p className="pn-hint">
        گروه جدا ترکیب می‌شود: لایه‌های داخلش اول با هم روی یک بومِ شفاف می‌نشینند و بعد کلِ گروه با شفافیت، حالتِ ترکیب و ماسکِ خودش روی بقیه می‌آید؛
        لایهٔ تنظیم یا روتوشِ داخلِ گروه فقط روی محتوای همان گروه اثر می‌گذارد. با ابزارِ جابه‌جایی (V) روی لایه‌های گروه بکشید تا همهٔ لایه‌ها با هم بروند.
        ماسکِ گروه را از «افزودنِ ماسک» (زیرِ فهرست) بسازید؛ قلمِ ماسک (B) روی گروه هم کار می‌کند.
      </p>
    </div>
  );
}
