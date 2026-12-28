/**
 * «درازتر کردنِ ویدیو»: چند ثانیهٔ تازه بعد از آخرین فریم ساخته و به پایانِ ویدیو چسبانده می‌شود.
 * نمادهای اصلی: default ExtendCard(). استفاده می‌شود در: PieceRegenPage.tsx (بک‌اند: apps/regen، mode="extend").
 */

import Icon from "../../../components/Icon";
import { Button, Card, Field, SectionTitle, Select, TextArea, fa } from "../../../components/ui";

export type ExtendForm = { prompt: string; seconds: number; motion: boolean };

const SECONDS = [2, 3, 5, 8, 10];

/** ورودی: مقدارِ فرم، تابعِ تغییر، خاموش بودنِ دکمه، و کارِ «بساز». */
export default function ExtendCard({ value, onChange, disabled, onBuild }: {
  value: ExtendForm;
  onChange: (v: ExtendForm) => void;
  disabled: boolean;
  onBuild: () => void;
}) {
  const options = SECONDS.includes(value.seconds) ? SECONDS : [...SECONDS, value.seconds].sort((a, b) => a - b);
  return (
    <div id="regen-extend">
      <Card className="space-y-3">
        <SectionTitle>درازتر کردنِ ویدیو</SectionTitle>
        <p className="text-sm leading-7" style={{ color: "var(--text-2)" }}>
          ویدیو از آخرین فریم ادامه پیدا می‌کند و بخشِ تازه به پایانش می‌چسبد. بخشِ تازه بی‌صداست؛ بعد از قبول کردن می‌توانید همان بازه را انتخاب کنید و صدا رویش بگذارید.
        </p>
        <TextArea
          rows={2}
          value={value.prompt}
          data-testid="regen-extend-prompt"
          placeholder="در ادامه چه اتفاقی بیفتد؟ مثلاً: مرد لیوان را روی میز می‌گذارد و لبخند می‌زند. خالی = همان حرکت ادامه پیدا کند."
          onChange={(e) => onChange({ ...value, prompt: e.target.value })}
        />
        <div className="flex flex-wrap items-end gap-3">
          <Field label="چند ثانیه">
            <Select value={String(value.seconds)} data-testid="regen-extend-seconds" onChange={(e) => onChange({ ...value, seconds: Number(e.target.value) })}>
              {options.map((s) => (
                <option key={s} value={s}>
                  {fa(s)} ثانیه
                </option>
              ))}
            </Select>
          </Field>
          <label className="flex items-center gap-2 pb-2 text-sm" style={{ color: "var(--text-2)" }}>
            <input type="checkbox" checked={value.motion} onChange={(e) => onChange({ ...value, motion: e.target.checked })} />
            سرعت و جهتِ حرکتِ آخرِ ویدیو ادامه پیدا کند
          </label>
          <Button disabled={disabled} onClick={onBuild} data-testid="regen-extend">
            <Icon name="sparkle" size={15} /> ادامه بده
          </Button>
        </div>
      </Card>
    </div>
  );
}
