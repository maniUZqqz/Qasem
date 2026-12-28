/**
 * «گزارشِ تماس‌ها»: مشتری‌ها بیشتر چه می‌گویند، کدام جواب به فروش رسید، و یادداشتِ تماس‌های اخیر. فقط شمارشِ ردیف‌های واقعی.
 * نمادهای اصلی: default GuideReport().
 * وابسته به: api/client.ts، components/ui.tsx، shared.ts.
 * استفاده می‌شود در: CallGuidePage.tsx.
 */

import { useEffect, useState } from "react";

import { api, errorMessage } from "../../../api/client";
import { Card, ErrorBox, Spinner, fa } from "../../../components/ui";
import { when } from "./shared";

type Count = { count: number; decided: number; sales: number };
type Report = { days: number; calls: number; outcomes: Record<string, number>; objections: (Count & { key: string; title: string; answers: (Count & { answer: string })[] })[] };
type Session = { client_key: string; name: string; number: string; started_at: string; outcome_label: string; notes: string; taps: { title: string }[] };

/** «۵ بار · از ۴ تماسِ نتیجه‌دار ۲ فروش». */
const counted = (c: Count) => `${fa(c.count)} بار` + (c.decided ? ` · از ${fa(c.decided)} تماسِ نتیجه‌دار ${fa(c.sales)} فروش` : " · نتیجه‌ای ثبت نشده");

export default function GuideReport({ storeId }: { storeId: string }) {
  const [report, setReport] = useState<Report | null>(null);
  const [rows, setRows] = useState<Session[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    const base = `/stores/${storeId}/call-guide`;
    Promise.all([api.get<Report>(`${base}/report/`), api.get<{ results: Session[] }>(`${base}/sessions/`)])
      .then(([r, s]) => {
        setReport(r.data);
        setRows(s.data.results);
      })
      .catch((e) => setError(errorMessage(e)));
  }, [storeId]);

  if (error) return <ErrorBox message={error} />;
  if (!report) return <Spinner />;
  return (
    <div className="space-y-3">
      <p className="text-sm" style={{ color: "var(--text-3)" }}>
        {fa(report.days)} روزِ اخیر: {fa(report.calls)} تماسِ ثبت‌شده، {fa(report.outcomes.sale ?? 0)} فروش.
        {report.calls < 20 && " هنوز تعداد کم است؛ از این عددها نتیجهٔ قطعی نگیرید."}
      </p>
      <Card padded={false} className="p-3">
        <h2 className="mb-2 text-base font-bold" style={{ color: "var(--text)" }}>مشتری‌ها بیشتر چه می‌گویند</h2>
        {report.objections.length === 0 && <p className="text-sm" style={{ color: "var(--text-3)" }}>هنوز چیزی ثبت نشده. وسطِ تماس دکمه‌ها را بزنید تا این‌جا بیاید.</p>}
        <div className="space-y-2">
          {report.objections.map((o) => (
            <details key={o.key} className="rounded-xl p-3" style={{ background: "var(--surface-2)" }}>
              <summary className="cursor-pointer text-sm">
                <b style={{ color: "var(--text)" }}>{o.title}</b>
                <span className="block" style={{ color: "var(--text-3)" }}>{counted(o)}</span>
              </summary>
              {o.answers.map((a) => (
                <p key={a.answer} className="mt-2 text-sm leading-7" style={{ color: "var(--text-2)" }}>
                  «{a.answer}»<span className="block text-xs" style={{ color: "var(--text-3)" }}>{counted(a)}</span>
                </p>
              ))}
            </details>
          ))}
        </div>
      </Card>
      {rows.length > 0 && (
        <Card padded={false} className="p-3">
          <h2 className="mb-2 text-base font-bold" style={{ color: "var(--text)" }}>تماس‌های اخیر</h2>
          <div className="space-y-2">
            {rows.map((s) => (
              <div key={s.client_key} className="rounded-xl p-3 text-sm leading-7" style={{ background: "var(--surface-2)", color: "var(--text-2)" }}>
                <b style={{ color: "var(--text)" }}>{s.name || (s.number ? fa(s.number) : "بی‌نام")}</b> — {when(s.started_at)}
                {s.outcome_label && ` — ${s.outcome_label}`}
                {s.notes && <div className="whitespace-pre-line">{s.notes}</div>}
                {s.taps.length > 0 && <div style={{ color: "var(--text-3)" }}>گفت: {s.taps.map((t) => t.title).join("، ")}</div>}
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
