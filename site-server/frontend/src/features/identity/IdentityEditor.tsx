/**
 * فرمِ ویرایشِ «هویتِ کانال»: هدف، حوزه، مخاطب، ستون‌های محتوا، سبکِ دیداری و کپشن، لحنِ صدا، ریتمِ انتشار و «هرگز نکن»؛
 * هر بخش یک کادرِ قابلِ‌بستن است و فرم فقط وضعیتِ پیش‌نویس را نگه می‌دارد (ذخیره با دکمهٔ صفحه).
 * نمادهای اصلی: default IdentityEditor()، ListField().
 * وابسته به: components/ui.tsx، features/audio/ToneSelector.tsx، features/identity/api.ts.
 * استفاده می‌شود در: features/identity/ChannelIdentityPage.tsx.
 */

import { ReactNode, useEffect, useRef, useState } from "react";

import { Badge, Button, Card, Field, Input, Select, TextArea, fa } from "../../components/ui";
import ToneSelector, { NO_TONE, type ToneValue } from "../audio/ToneSelector";
import type { ToneOptions } from "../../types";
import type { Identity, IdentityOptions, Pillar } from "./api";

/**
 * کامپوننت «ListField»: فهرستِ رشته‌ها را در یک کادرِ چندخطی (هر خط یک مورد، یا با ویرگول) ویرایش می‌کند؛
 * متنِ خامِ در حالِ تایپ را نگه می‌دارد تا ویرگول/خطِ تازه مکان‌نما را نپراند.
 */
export function ListField({ label, hint, value, onChange, rows = 2, placeholder }: { label: string; hint?: string; value: string[]; onChange: (v: string[]) => void; rows?: number; placeholder?: string }) {
  const [raw, setRaw] = useState(value.join("\n"));
  const focused = useRef(false);
  useEffect(() => {
    if (!focused.current) setRaw(value.join("\n"));
  }, [value]);
  return (
    <Field label={label} hint={hint}>
      <TextArea
        rows={rows}
        value={raw}
        placeholder={placeholder}
        onFocus={() => (focused.current = true)}
        onBlur={() => {
          focused.current = false;
          setRaw(value.join("\n"));
        }}
        onChange={(e) => {
          setRaw(e.target.value);
          onChange(e.target.value.split(/[\n,،;؛]+/).map((x) => x.trim()).filter(Boolean));
        }}
      />
    </Field>
  );
}

/** یک بخشِ قابلِ‌بستن (هر کادر دکمهٔ باز/بسته دارد). */
function Section({ id, title, hint, children, defaultOpen = true }: { id: string; title: string; hint?: string; children: ReactNode; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <Card>
      <button type="button" className="ci-section-head" onClick={() => setOpen(!open)} aria-expanded={open} data-testid={`ci-section-${id}`}>
        <span className="ci-section-title">{title}</span>
        <span className="ci-chev">{open ? "▾" : "◂"}</span>
      </button>
      {hint && open && <p className="ci-hint">{hint}</p>}
      {open && <div className="ci-section-body">{children}</div>}
    </Card>
  );
}

/**
 * کامپوننت React «IdentityEditor»: فرمِ هویت.
 * ورودی‌ها (props): value (پیش‌نویس)، onChange، options (گزینه‌های فرم)، toneOptions (فهرستِ کاملِ لحن‌ها برای انتخابگر).
 * خروجی: JSX.
 */
export default function IdentityEditor({
  value,
  onChange,
  options,
  toneOptions,
}: {
  value: Identity;
  onChange: (v: Identity) => void;
  options: IdentityOptions;
  toneOptions: ToneOptions | null;
}) {
  const set = <K extends keyof Identity>(key: K, patch: Partial<Identity[K]>) => onChange({ ...value, [key]: { ...(value[key] as object), ...(patch as object) } } as Identity);
  const totalShare = value.pillars.reduce((a, p) => a + (Number(p.share) || 0), 0);
  const setPillar = (i: number, patch: Partial<Pillar>) => onChange({ ...value, pillars: value.pillars.map((p, j) => (j === i ? { ...p, ...patch } : p)) });
  const cap = value.visual.caption;
  const setCap = (patch: Partial<Identity["visual"]["caption"]>) => set("visual", { caption: { ...cap, ...patch } });
  const toneValue: ToneValue = { ...NO_TONE, tone: value.voice.tone, tone_intensity: value.voice.intensity };

  return (
    <div className="ci-editor space-y-4" data-testid="identity-editor">
      <Section id="goal" title="هدفِ کانال" hint="کانال برای چه ساخته شده؟ این انتخاب لحنِ پیشنهادی و بررسیِ الگوریتم را جهت می‌دهد.">
        <div className="ci-grid">
          <Field label="هدفِ اصلی">
            <Select value={value.goal.primary} onChange={(e) => set("goal", { primary: e.target.value })} data-testid="goal-primary">
              <option value="">— انتخاب کنید —</option>
              {options.goals.map((g) => (
                <option key={g.key} value={g.key}>
                  {g.label}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="هدف‌های فرعی (تا ۳)">
            <div className="ci-chips">
              {options.goals
                .filter((g) => g.key !== value.goal.primary)
                .map((g) => {
                  const on = value.goal.secondary.includes(g.key);
                  return (
                    <button
                      key={g.key}
                      type="button"
                      className={`u-btn u-btn-sm ${on ? "u-btn-primary" : "u-btn-secondary"}`}
                      aria-pressed={on}
                      onClick={() => set("goal", { secondary: on ? value.goal.secondary.filter((x) => x !== g.key) : [...value.goal.secondary, g.key].slice(0, 3) })}
                    >
                      {g.label}
                    </button>
                  );
                })}
            </div>
          </Field>
        </div>
        <Field label="یادداشتِ هدف (اختیاری)">
          <Input value={value.goal.note} maxLength={300} onChange={(e) => set("goal", { note: e.target.value })} placeholder="مثلاً: فروشِ ماهانهٔ دانهٔ قهوه با اشتراک" />
        </Field>
      </Section>

      <Section id="niche" title="حوزه و مرزهای موضوعی" hint="نگهبان بر پایهٔ همین واژه‌ها می‌فهمد یک محتوا از حوزه بیرون رفته یا نه.">
        <div className="ci-grid">
          <Field label="موضوعِ اصلی">
            <Input value={value.niche.topic} maxLength={120} onChange={(e) => set("niche", { topic: e.target.value })} data-testid="niche-topic" placeholder="مثلاً: قهوه و دم‌آوری در خانه" />
          </Field>
          <Field label="خلاصهٔ حوزه">
            <Input value={value.niche.summary} maxLength={400} onChange={(e) => set("niche", { summary: e.target.value })} />
          </Field>
        </div>
        <div className="ci-grid ci-grid-3">
          <ListField label="موضوع‌های مجاز" hint="هر خط یک مورد" value={value.niche.include} onChange={(v) => set("niche", { include: v })} />
          <ListField label="موضوع‌های ممنوع" hint="کانال هرگز دربارهٔ این‌ها نمی‌نویسد" value={value.niche.exclude} onChange={(v) => set("niche", { exclude: v })} />
          <ListField label="واژه‌های کلیدی" hint="در کپشن و هشتگ‌ها" value={value.niche.keywords} onChange={(v) => set("niche", { keywords: v })} />
        </div>
      </Section>

      <Section id="audience" title="مخاطب" defaultOpen={false}>
        <Field label="توصیفِ مخاطب">
          <Input value={value.audience.summary} maxLength={400} onChange={(e) => set("audience", { summary: e.target.value })} />
        </Field>
        <div className="ci-grid ci-grid-4">
          <Field label="کمترین سن">
            <Input type="number" min={10} max={90} value={value.audience.age_min ?? ""} onChange={(e) => set("audience", { age_min: e.target.value ? Number(e.target.value) : null })} />
          </Field>
          <Field label="بیشترین سن">
            <Input type="number" min={10} max={90} value={value.audience.age_max ?? ""} onChange={(e) => set("audience", { age_max: e.target.value ? Number(e.target.value) : null })} />
          </Field>
          <Field label="جنسیتِ غالب">
            <Select value={value.audience.gender} onChange={(e) => set("audience", { gender: e.target.value })}>
              <option value="">مهم نیست</option>
              <option value="female">بیشتر زن</option>
              <option value="male">بیشتر مرد</option>
              <option value="mixed">مختلط</option>
            </Select>
          </Field>
        </div>
        <div className="ci-grid ci-grid-3">
          <ListField label="منطقه‌ها" value={value.audience.regions} onChange={(v) => set("audience", { regions: v })} />
          <ListField label="علاقه‌ها" value={value.audience.interests} onChange={(v) => set("audience", { interests: v })} />
          <ListField label="دغدغه‌ها" value={value.audience.pain_points} onChange={(v) => set("audience", { pain_points: v })} />
        </div>
      </Section>

      <Section id="pillars" title="ستون‌های محتوا" hint="چند «دستهٔ ثابت» که کانال همیشه از آن‌ها محتوا می‌سازد، با سهمِ هدفِ هر کدام.">
        <div className="ci-pillars">
          {value.pillars.map((p, i) => (
            <div key={p.key} className="ci-pillar" data-testid={`pillar-${p.key}`}>
              <div className="ci-pillar-head">
                <Input value={p.label} maxLength={60} onChange={(e) => setPillar(i, { label: e.target.value })} aria-label="نامِ ستون" placeholder="نامِ ستون" />
                <span className="ci-share" aria-label="سهم">
                  {fa(p.share)}٪
                </span>
                <input type="range" min={0} max={100} step={5} value={p.share} onChange={(e) => setPillar(i, { share: Number(e.target.value) })} aria-label={`سهمِ ${p.label}`} />
                <Button size="sm" variant="ghost" onClick={() => onChange({ ...value, pillars: value.pillars.filter((_x, j) => j !== i) })}>
                  حذف
                </Button>
              </div>
              <div className="ci-grid">
                <ListField label="واژه‌های این ستون" value={p.keywords} onChange={(v) => setPillar(i, { keywords: v })} />
                <Field label="لحنِ صدای این ستون (اختیاری)">
                  <Select value={p.tone} onChange={(e) => setPillar(i, { tone: e.target.value })}>
                    <option value="">لحنِ کلیِ کانال</option>
                    {options.tones
                      .filter((t) => t.key !== "neutral")
                      .map((t) => (
                        <option key={t.key} value={t.key}>
                          {t.label}
                        </option>
                      ))}
                  </Select>
                </Field>
              </div>
            </div>
          ))}
        </div>
        <div className="ci-row">
          <Button
            size="sm"
            variant="secondary"
            onClick={() => onChange({ ...value, pillars: [...value.pillars, { key: `p${value.pillars.length + 1}_${Date.now() % 1000}`, label: "", share: 0, keywords: [], tone: "", kinds: [], note: "" }] })}
            disabled={value.pillars.length >= 12}
          >
            + ستونِ تازه
          </Button>
          {value.pillars.length > 0 && <Badge tone={totalShare === 100 ? "ok" : "warn"}>مجموعِ سهم‌ها: {fa(totalShare)}٪</Badge>}
        </div>
      </Section>

      <Section id="visual" title="سبکِ دیداری و کپشن" hint="رنگ، فونت، حال‌وهوای تصویر و قاعده‌های کپشن (طول، شکلک، هشتگ).">
        <div className="ci-grid ci-grid-3">
          <ListField label="رنگ‌های برند (کدِ هگز)" hint="مثل #3B2A20؛ هر خط یکی" value={value.visual.colors} onChange={(v) => set("visual", { colors: v })} placeholder="#3B2A20" />
          <ListField label="فونت‌ها" value={value.visual.fonts} onChange={(v) => set("visual", { fonts: v })} />
          <div>
            <div className="ci-swatches" aria-label="پیش‌نمایشِ رنگ‌ها">
              {value.visual.colors.filter((c) => /^#?[0-9a-fA-F]{6}$/.test(c)).map((c) => (
                <span key={c} className="ci-swatch" style={{ background: c.startsWith("#") ? c : `#${c}` }} title={c} />
              ))}
            </div>
          </div>
        </div>
        <div className="ci-grid ci-grid-3">
          <Field label="حال‌وهوای تصویر">
            <Select value={value.visual.look} onChange={(e) => set("visual", { look: e.target.value })}>
              <option value="">—</option>
              {options.looks.map((l) => (
                <option key={l.key} value={l.key}>
                  {l.label}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="قاب‌بندی">
            <Select value={value.visual.framing} onChange={(e) => set("visual", { framing: e.target.value })}>
              <option value="">—</option>
              {options.framing.map((l) => (
                <option key={l.key} value={l.key}>
                  {l.label}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="فیلتر / ظاهر">
            <Input value={value.visual.filter} maxLength={80} onChange={(e) => set("visual", { filter: e.target.value })} />
          </Field>
        </div>
        <div className="ci-grid ci-grid-4">
          <Field label="طولِ کپشن">
            <Select value={cap.length} onChange={(e) => setCap({ length: e.target.value })} data-testid="caption-length">
              {options.caption_lengths.map((l) => (
                <option key={l.key} value={l.key}>
                  {l.label} ({fa(l.min)}–{fa(l.max)} نویسه)
                </option>
              ))}
            </Select>
          </Field>
          <Field label="شکلک">
            <Select value={cap.emoji} onChange={(e) => setCap({ emoji: e.target.value })} data-testid="caption-emoji">
              {options.emoji.map((l) => (
                <option key={l.key} value={l.key}>
                  {l.label} {l.max ? `(حداکثر ${fa(l.max)})` : ""}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="کمترین هشتگ">
            <Input type="number" min={0} max={30} value={cap.hashtag_min} onChange={(e) => setCap({ hashtag_min: Number(e.target.value) })} />
          </Field>
          <Field label="بیشترین هشتگ">
            <Input type="number" min={0} max={30} value={cap.hashtag_max} onChange={(e) => setCap({ hashtag_max: Number(e.target.value) })} data-testid="hashtag-max" />
          </Field>
        </div>
        <div className="ci-grid">
          <Field label="هشتگِ برند (بدونِ #)">
            <Input value={cap.branded_hashtag} maxLength={60} onChange={(e) => setCap({ branded_hashtag: e.target.value })} dir="rtl" />
          </Field>
          <Field label="فراخوانِ پیش‌فرض (در پایانِ کپشن)">
            <Input value={cap.cta} maxLength={160} onChange={(e) => setCap({ cta: e.target.value })} placeholder="مثلاً: ذخیره کن و برای دوستت بفرست" />
          </Field>
        </div>
      </Section>

      <Section id="voice" title="لحنِ صدا و زبان" hint="لحنِ ثابتِ گویندهٔ کانال؛ اگر در «صدا و گوینده» لحنِ پیش‌فرضِ فروشگاه را نگذاشته باشید، همین به صدا می‌رسد.">
        <Field label="سطحِ زبانِ نوشته‌ها">
          <Select value={value.voice.formality} onChange={(e) => set("voice", { formality: e.target.value })}>
            {options.formality.map((f) => (
              <option key={f.key} value={f.key}>
                {f.label}
              </option>
            ))}
          </Select>
        </Field>
        {toneOptions ? (
          <ToneSelector
            options={toneOptions}
            value={toneValue}
            allowAuto
            autoLabel="بدونِ لحنِ ثابت"
            compact
            onChange={(v) => set("voice", { tone: v.tone, intensity: v.tone_intensity })}
          />
        ) : (
          <p className="ci-hint">فهرستِ لحن‌ها بارگذاری نشد.</p>
        )}
      </Section>

      <Section id="rhythm" title="ریتمِ انتشار" defaultOpen={false}>
        <div className="ci-grid ci-grid-3">
          <Field label="پست در هفته">
            <Input type="number" min={0} max={21} value={value.rhythm.posts_per_week} onChange={(e) => set("rhythm", { posts_per_week: Number(e.target.value) })} />
          </Field>
          <Field label="ریلز در هفته">
            <Input type="number" min={0} max={21} value={value.rhythm.reels_per_week} onChange={(e) => set("rhythm", { reels_per_week: Number(e.target.value) })} />
          </Field>
          <Field label="استوری در هفته">
            <Input type="number" min={0} max={70} value={value.rhythm.stories_per_week} onChange={(e) => set("rhythm", { stories_per_week: Number(e.target.value) })} />
          </Field>
        </div>
        <Field label="روزهای ترجیحیِ انتشار" hint="خالی = مهم نیست. اینستاگرام ساعتِ «طلایی» اعلام نکرده؛ این را خودِ شما از آمارِ کانال تعیین می‌کنید.">
          <div className="ci-chips">
            {options.weekdays.map((d, i) => {
              const on = value.rhythm.days.includes(i);
              return (
                <button key={d} type="button" className={`u-btn u-btn-sm ${on ? "u-btn-primary" : "u-btn-secondary"}`} aria-pressed={on} onClick={() => set("rhythm", { days: on ? value.rhythm.days.filter((x) => x !== i) : [...value.rhythm.days, i].sort() })}>
                  {d}
                </button>
              );
            })}
          </div>
        </Field>
      </Section>

      <Section id="never" title="«هرگز نکن»" hint="قاعده‌هایی که نگهبان سخت می‌گیرد: اگر واژه‌هایشان در متن بیاید، محتوا «منحرف» حساب می‌شود.">
        {value.never.map((r, i) => (
          <div key={i} className="ci-never" data-testid={`never-${i}`}>
            <Input
              value={r.text}
              maxLength={160}
              placeholder="مثلاً: ادعای «بهترین» یا «تضمینی»"
              onChange={(e) => onChange({ ...value, never: value.never.map((x, j) => (j === i ? { ...x, text: e.target.value } : x)) })}
              aria-label="متنِ قاعده"
            />
            <ListField label="واژه‌های ممنوع" value={r.words} onChange={(w) => onChange({ ...value, never: value.never.map((x, j) => (j === i ? { ...x, words: w } : x)) })} />
            <Button size="sm" variant="ghost" onClick={() => onChange({ ...value, never: value.never.filter((_x, j) => j !== i) })}>
              حذف
            </Button>
          </div>
        ))}
        <Button size="sm" variant="secondary" disabled={value.never.length >= 20} onClick={() => onChange({ ...value, never: [...value.never, { text: "", words: [] }] })}>
          + قاعدهٔ تازه
        </Button>
      </Section>
    </div>
  );
}
