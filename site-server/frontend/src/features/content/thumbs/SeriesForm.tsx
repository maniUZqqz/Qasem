/**
 * «سریِ هم‌شکل»: از یک کاورِ آماده، برای هر عنوان یک کاور با همان طرح و شمارهٔ خودش («قسمت ۱»، «قسمت ۲»…).
 * نمادهای اصلی: default SeriesForm().
 * وابسته به: api/client.ts، components/ui.tsx، features/content/thumbs/api.ts.
 * استفاده می‌شود در: features/content/thumbs/ThumbnailMakerPage.tsx.
 */

import { useState } from "react";

import { errorMessage } from "../../../api/client";
import { Button, Card, ErrorBox, Input, Select, TextArea, fa } from "../../../components/ui";
import { ThumbItem, aspectStyle, thumbsApi } from "./api";

const LABELS = ["قسمت", "روز", "نکته", "درس", "بخش"];
export const SERIES_MAX = 12;

/**
 * کامپوننت «SeriesForm»: عنوان‌ها (هر خط یک کاور)، واژهٔ شماره و شمارهٔ شروع.
 * ورودی: storeId، item (کاورِ الگو)، onMade (کاورهای ساخته‌شده)، onClose.
 */
export default function SeriesForm({ storeId, item, onMade, onClose }: { storeId: string; item: ThumbItem; onMade: (items: ThumbItem[]) => void; onClose: () => void }) {
  const [text, setText] = useState("");
  const [label, setLabel] = useState(LABELS[0]);
  const [start, setStart] = useState("1");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const titles = text.split("\n").map((t) => t.trim()).filter(Boolean);
  const first = Math.max(1, Number(start) || 1);

  /** سری را می‌سازد و کاورها را به صفحه می‌دهد. */
  async function make() {
    setBusy(true);
    setError("");
    try {
      onMade((await thumbsApi.series(storeId, item.id, { titles, start: first, label })).items);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <h2 className="th-section-title" style={{ margin: 0 }}>سریِ هم‌شکل</h2>
        <Button size="sm" variant="ghost" onClick={onClose}>بستن</Button>
      </div>
      <div className="th-series" data-testid="thumb-series">
        {item.urls.thumb && <img src={item.urls.thumb} alt={item.title} style={aspectStyle({ width: item.width || 16, height: item.height || 9 })} />}
        <div className="th-series-form">
          <p className="dz-muted">عنوانِ هر قسمت را در یک خط بنویسید. برای هر خط یک کاور با همین طرح، رنگ و عکس ساخته می‌شود و شمارهٔ خودش روی آن می‌آید.</p>
          <TextArea rows={6} value={text} onChange={(e) => setText(e.target.value)} placeholder={"چطور شروع کنیم\nسه اشتباهِ رایج\nبرنامهٔ هفتهٔ اول"} aria-label="عنوانِ قسمت‌ها، هر خط یکی" />
          <div className="flex flex-wrap items-end gap-2">
            <label className="dz-muted">واژهٔ شماره
              <Select value={label} onChange={(e) => setLabel(e.target.value)}>{LABELS.map((l) => <option key={l} value={l}>{l}</option>)}</Select>
            </label>
            <label className="dz-muted">شروع از
              <Input type="number" min={1} max={999} value={start} onChange={(e) => setStart(e.target.value)} style={{ width: "6rem" }} />
            </label>
            <Button onClick={() => void make()} disabled={busy || !titles.length || titles.length > SERIES_MAX}>
              {busy ? "در حالِ ساخت…" : titles.length ? `ساختِ ${fa(titles.length)} کاور` : "ساختِ سری"}
            </Button>
          </div>
          {titles.length > SERIES_MAX && <p className="dz-muted" style={{ color: "var(--warn)" }}>در هر بار تا {fa(SERIES_MAX)} کاور ساخته می‌شود؛ بقیه را بارِ بعد با «شروع از {fa(first + SERIES_MAX)}» بسازید.</p>}
          {titles.length > 0 && titles.length <= SERIES_MAX && <p className="dz-muted">از «{label} {fa(first)}» تا «{label} {fa(first + titles.length - 1)}»</p>}
          {error && <ErrorBox message={error} />}
        </div>
      </div>
    </Card>
  );
}
