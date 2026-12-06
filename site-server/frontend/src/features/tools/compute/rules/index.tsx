/**
 * صفحهٔ «برنامهٔ زمانیِ پردازش» (زبانهٔ «سرورهای پردازش»؛ فقط کارکنان): کارهای سنگین (دانلود، رندر، متنِ هوشمند، صدا، ویدیو) کِی
 * روی سرورِ پردازش اجرا شوند — همین الان، امشب، فردا شب، تاریخ و ساعتِ مشخص، هر شب بین دو ساعت، فقط وقتی بیکار است، یا (دانلود) فقط دستی.
 * نمادهای اصلی: default ScheduleRulesPage().
 * وابسته به: api/client.ts، components/Icon.tsx، components/ui.tsx، ./RuleCard.tsx، ./Progress.tsx، ./model.ts، ./rules.css.
 * استفاده می‌شود در: App.tsx (مسیرِ /tools/compute/schedule؛ نشانیِ قدیمیِ /tools/compute/tonight به همین می‌آید).
 */

import { useCallback, useEffect, useRef, useState } from "react";

import { api, errorMessage } from "../../../../api/client";
import Icon from "../../../../components/Icon";
import { Alert, Button, Card, ErrorBox, PageHeader, Select, Spinner, fa } from "../../../../components/ui";
import Progress from "./Progress";
import RuleCard from "./RuleCard";
import { nextLabel, nodesText, type ScheduleReport } from "./model";
import "./rules.css";

const POLL_MS = 30000;

/**
 * «برنامهٔ زمانیِ پردازش».
 *
 * هر دسته از کارهای سنگین یک قاعدهٔ زمانی دارد که همه‌جا یکی است (برای همهٔ فروشگاه‌ها، و اگر خواستید برای یک فروشگاهِ مشخص جدا).
 * ساعت‌ها همه به وقتِ تهران‌اند. هر کارت می‌گوید «الان چه می‌شود و کِی»؛ تغییر دادید، پیش از ذخیره می‌بینید چه می‌شود.
 * دانلودها پیش‌فرض «فقط دستی» هستند: هیچ دانلودی خودکار شروع نمی‌شود. پایینِ صفحه پیشرفتِ روشن‌شدنِ سرورِ پردازش
 * (چک‌لیست، به‌روزرسانی، نصب، آزمون، کارهای منتظر) است که قبلاً صفحهٔ جدایی در منو بود.
 *
 * داده: GET /compute/schedule/?store= (apps.compute.rules.report). هیچ نامِ ماشین یا فروشگاهِ خاصی در این صفحه نیست.
 */
export default function ScheduleRulesPage() {
  const [report, setReport] = useState<ScheduleReport | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [scope, setScope] = useState<string>("");
  const [showProgress, setShowProgress] = useState(true);
  const alive = useRef(true);
  const stores = useRef<ScheduleReport["stores"]>([]);

  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);

  /** سندِ دامنهٔ انتخاب‌شده را می‌خواند (فهرستِ فروشگاه‌ها را فقط GET می‌دهد؛ برای پاسخ‌های PUT/DELETE از قبلی نگه می‌داریم) */
  const load = useCallback(async () => {
    try {
      const { data } = await api.get<ScheduleReport>("/compute/schedule/", { params: scope ? { store: scope } : {} });
      if (!alive.current) return;
      stores.current = data.stores ?? stores.current;
      setReport(data);
      setError(null);
    } catch (e) {
      if (alive.current) setError(errorMessage(e));
    }
  }, [scope]);

  useEffect(() => {
    setReport(null);
    void load();
  }, [load]);

  useEffect(() => {
    const t = window.setInterval(() => {
      if (document.visibilityState === "visible") void load();
    }, POLL_MS);
    return () => window.clearInterval(t);
  }, [load]);

  /** سندِ تازه از پاسخِ ذخیره/برگرداندن (فهرستِ فروشگاه‌ها را از قبلی می‌گیرد؛ بازنویسی‌ها دوباره در بارِ بعدی شمرده می‌شوند) */
  const onReport = useCallback(
    (doc: ScheduleReport) => {
      stores.current = doc.stores ?? stores.current;
      setReport({ ...doc, stores: stores.current });
      void load();
    },
    [load],
  );

  const storeId = scope ? Number(scope) : null;
  const list = report?.stores ?? stores.current ?? [];

  return (
    <div className="nmt nmr" data-testid="schedule-rules">
      <PageHeader
        title="برنامهٔ زمانیِ پردازش"
        subtitle="کارهای سنگین کِی روی سرورِ پردازش اجرا شوند؟ همین الان، امشب، فردا شب، تاریخ و ساعتِ مشخص، هر شب بین دو ساعت، یا فقط وقتی سرور بیکار است. همهٔ ساعت‌ها به وقتِ تهران."
        actions={
          <Button size="sm" variant="secondary" onClick={() => void load()}>
            <Icon name="refresh" size={13} /> تازه‌سازی
          </Button>
        }
      />
      <ErrorBox message={error} />
      {!report && !error && <Spinner size={18} />}

      {report && (
        <>
          <Card padded={false}>
            <div className="nmt-sec" data-testid="schedule-summary">
              <div className="nmt-sec-title">
                <h2>الان</h2>
                <span>{report.now_text}</span>
              </div>
              <p className="nmt-detail">{nodesText(report.nodes)}</p>
              {report.upcoming.length > 0 ? (
                <div className="nmr-upcoming" data-testid="schedule-upcoming">
                  <b>بعدی‌ها:</b>
                  <ul>
                    {report.upcoming.map((u) => (
                      <li key={u.category}>
                        <b>{u.label}</b> — {nextLabel(u.opens_at, Date.parse(report.now))}: {u.text}
                      </li>
                    ))}
                  </ul>
                </div>
              ) : (
                <p className="nmt-small">هیچ دسته‌ای منتظرِ زمانِ مشخصی نیست.</p>
              )}
              {list.length > 0 && (
                <label className="nmr-row">
                  <span>این برنامه برای:</span>
                  <Select value={scope} onChange={(e) => setScope(e.target.value)} aria-label="برای کدام فروشگاه" data-testid="schedule-scope">
                    <option value="">پیش‌فرضِ همهٔ فروشگاه‌ها</option>
                    {list.map((s) => (
                      <option key={s.id} value={String(s.id)}>
                        {s.name}
                        {s.overrides ? ` (${fa(s.overrides)} بازنویسی)` : ""}
                      </option>
                    ))}
                  </Select>
                </label>
              )}
              {storeId && (
                <Alert tone="info">
                  اینجا فقط برای این فروشگاه چیزی را عوض می‌کنید؛ دسته‌ای که جدا تنظیم نکنید همان پیش‌فرضِ همهٔ فروشگاه‌ها را می‌گیرد.
                </Alert>
              )}
            </div>
          </Card>

          {report.categories.map((c) => (
            <RuleCard key={`${scope}-${c.key}`} cat={c} report={report} storeId={storeId} onReport={onReport} onReload={load} />
          ))}

          <Alert tone="info">
            به‌روزرسانیِ خودِ سرورِ پردازش، آزمونِ خودکار و دانلودهایی که همین الان لازمِ یک کارِ در حال اجرا هستند فوری‌اند و منتظرِ این
            برنامه نمی‌مانند. هر کاری را که خودتان صریحاً «الان» بزنید (یا ساعتی برایش بگذارید) از این برنامه مستثناست.
          </Alert>

          <Card padded={false}>
            <div className="nmt-sec" data-testid="schedule-progress-card">
              <div className="nmt-sec-title">
                <h2>پیشرفتِ روشن‌شدنِ سرورِ پردازش</h2>
                <Button size="sm" variant="ghost" onClick={() => setShowProgress((v) => !v)} aria-expanded={showProgress} data-testid="schedule-progress-toggle">
                  {showProgress ? "بستن" : "باز کردن"}
                </Button>
              </div>
              <p className="nmt-small">
                چک‌لیستِ آنچه با روشن‌شدنِ هر سرورِ پردازش خودکار انجام می‌شود (به‌روزرسانی، نصب، آزمون، اجرای کارهای منتظر) و پیشرفتِ زنده‌اش.
              </p>
            </div>
          </Card>
          {showProgress && <Progress />}
        </>
      )}
    </div>
  );
}
