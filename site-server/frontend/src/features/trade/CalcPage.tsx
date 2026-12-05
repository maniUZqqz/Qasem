/**
 * صفحهٔ «ماشین‌حساب‌های تجارت»: بهای تمام‌شدهٔ واردات، قیمتِ صادراتی، تبدیلِ اینکوترمز، کانتینر، تاریخ‌های L/C،
 * تبدیلِ ارز، امتیازِ بازار و فهرستِ برآوردهای ذخیره‌شده.
 * نمادهای اصلی: default CalcPage()، EstimatesList().
 * وابسته به: features/trade/{CalcLanded,CalcExport,CalcSmall,api,context,ui}.
 * استفاده می‌شود در: features/trade/routes.tsx. API: calc/<name>/، estimates/، estimates/<id>/.
 */

import { useSearchParams } from "react-router-dom";

import { Button } from "../../components/ui";
import { del, get, tradePath, useLoad, type Rec } from "./api";
import CalcExport from "./CalcExport";
import CalcLanded from "./CalcLanded";
import { ContainerCalc, CurrencyCalc, IncotermCalc, LcDatesCalc, MarketScoreCalc } from "./CalcSmall";
import { useTrade } from "./context";
import { Money, Muted, PageHelp, Section, Tabs, JDate, ConfirmButton } from "./ui";
import { useState } from "react";

/** کلیدِ زبانه‌ها. */
const TABS = [
  { key: "landed", label: "بهای تمام‌شدهٔ واردات", hint: "از قیمتِ فروشنده تا قیمتِ تمام‌شده در انبار" },
  { key: "export", label: "قیمتِ صادراتی", hint: "از هزینه و سود تا قیمتِ FOB/CIF" },
  { key: "incoterm", label: "تبدیلِ اینکوترمز" },
  { key: "container", label: "کانتینر" },
  { key: "lc", label: "تاریخ‌های L/C" },
  { key: "currency", label: "تبدیلِ ارز" },
  { key: "score", label: "امتیازِ بازار" },
  { key: "saved", label: "برآوردهای ذخیره‌شده" },
];

/** نامِ فارسیِ نوعِ برآورد. */
const KIND: Record<string, string> = { landed: "بهای تمام‌شدهٔ واردات", export: "قیمتِ صادراتی", convert: "تبدیلِ اینکوترمز" };

/** فهرستِ برآوردهای ذخیره‌شده با نمایشِ جزئیاتِ ورودی/نتیجه و حذف. */
export function EstimatesList({ dealId }: { dealId?: number }) {
  const { storeId, canWrite, version } = useTrade();
  const api = tradePath(storeId);
  const q = useLoad(async () => {
    const d = await get<{ results: Rec[] }>(`${api}/estimates/`, { limit: 200, deal: dealId });
    return d.results ?? [];
  }, [storeId, version, dealId]);
  const [open, setOpen] = useState<number | null>(null);
  const rows = q.data ?? [];
  return (
    <Section title={dealId ? "برآوردهای ذخیره‌شدهٔ این پرونده" : "برآوردهای ذخیره‌شده"}>
      {q.loading && <Muted>در حالِ خواندن…</Muted>}
      {!q.loading && rows.length === 0 && <Muted>هنوز برآوردی ذخیره نکرده‌اید. بعد از هر محاسبه «ذخیرهٔ این برآورد» را بزنید.</Muted>}
      {rows.map((e) => (
        <div key={e.id} className="tr-row">
          <div className="grow">
            <div className="title">
              <b>{e.title}</b> <Muted>— {KIND[e.kind] ?? e.kind}</Muted>
            </div>
            <Muted>
              <JDate v={String(e.created_at).slice(0, 10)} />
              {e.result?.landed_cost_irr && <> — بهای تمام‌شده: <Money v={e.result.landed_cost_irr} cur="IRR" max={0} /></>}
              {e.result?.terms?.FOB && <> — FOB: <Money v={e.result.terms.FOB.foreign} /></>}
            </Muted>
            {open === e.id && (
              <pre className="mt-2 max-h-72 overflow-auto rounded-xl p-3 text-xs" dir="ltr" style={{ background: "var(--surface-2)", color: "var(--text-2)" }}>
                {JSON.stringify({ inputs: e.inputs, result: e.result }, null, 2)}
              </pre>
            )}
          </div>
          <Button size="sm" variant="ghost" onClick={() => setOpen(open === e.id ? null : e.id)}>
            {open === e.id ? "بستن" : "جزئیات"}
          </Button>
          {canWrite && (
            <ConfirmButton
              onConfirm={async () => {
                await del(`${api}/estimates/${e.id}/`);
                q.reload();
              }}
            >
              حذف
            </ConfirmButton>
          )}
        </div>
      ))}
    </Section>
  );
}

/** صفحهٔ ماشین‌حساب‌ها؛ زبانهٔ فعال در `?tab=` می‌ماند تا لینک‌شدنی باشد. */
export default function CalcPage() {
  const [sp, setSp] = useSearchParams();
  const tab = sp.get("tab") || "landed";
  return (
    <div className="space-y-4">
      <PageHelp
        id="calc"
        what="ماشین‌حساب‌هایی که تصمیمِ تجاری را عددی می‌کنند: «این کالا وقتی به انبار برسد واقعاً چند می‌شود؟» (واردات) و «اگر این قیمت را بدهم چقدر سود می‌کنم؟» (صادرات)."
        steps={[
          "زبانهٔ مناسب را انتخاب کنید و فقط چیزهایی را که می‌دانید پر کنید؛ نرخِ ارز و ارزش‌افزوده اگر خالی باشد از تنظیمات پر می‌شود و منبعش نوشته می‌شود.",
          "نتیجه را همراهِ ریز و سهمِ هر جزء ببینید؛ هشدارهای زرد را جدی بگیرید.",
          "برآوردِ خوب را با «ذخیره» نگه دارید تا بعداً با هزینهٔ واقعی مقایسه کنید.",
        ]}
        tip="تمام محاسبه‌ها با ریالِ صحیح و رشتهٔ دقیق انجام می‌شود، نه عددِ اعشاری؛ ولی نرخ‌های ورودی با خودِ شماست."
        lesson="l14-landed-cost"
      />
      <Tabs tabs={TABS} value={tab} onChange={(k) => setSp({ tab: k }, { replace: true })} />
      {tab === "landed" && <CalcLanded />}
      {tab === "export" && <CalcExport />}
      {tab === "incoterm" && <IncotermCalc />}
      {tab === "container" && <ContainerCalc />}
      {tab === "lc" && <LcDatesCalc />}
      {tab === "currency" && <CurrencyCalc />}
      {tab === "score" && <MarketScoreCalc />}
      {tab === "saved" && <EstimatesList />}
    </div>
  );
}
