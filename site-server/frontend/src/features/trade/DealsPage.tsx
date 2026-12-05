/**
 * فهرستِ پرونده‌های واردات و صادرات با فیلتر (جهت، وضعیت، مرحله، جست‌وجو)، نوارِ پیشرفتِ هر پرونده و دکمهٔ
 * «پروندهٔ تازه» که جادوگرِ ساخت را باز می‌کند.
 * نمادهای اصلی: default DealsPage().
 * وابسته به: features/trade/{api,context,ui,format,DealWizard}.
 * استفاده می‌شود در: features/trade/routes.tsx. API: GET deals/ (direction, status, stage, q).
 */

import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { Badge, Button, Card, EmptyState, Input, Select, Spinner } from "../../components/ui";
import { get, useLoad, type Rec, tradePath } from "./api";
import { useRefs, useTrade } from "./context";
import DealWizard from "./DealWizard";
import { money } from "./format";
import { ErrorNote, JDate, Money, Muted, PageHelp, Progress, StatusBadge } from "./ui";

/** صفحهٔ پرونده‌ها. وضعیتِ فیلترها در نشانی می‌ماند (قابلِ لینک و بازگشت). */
export default function DealsPage() {
  const { storeId, canWrite, version } = useTrade();
  const refs = useRefs();
  const nav = useNavigate();
  const [sp, setSp] = useSearchParams();
  const [wizard, setWizard] = useState<"import" | "export" | "" | null>(null);
  const direction = sp.get("direction") ?? "";
  const status = sp.get("status") ?? "";
  const stage = sp.get("stage") ?? "";
  const [q, setQ] = useState(sp.get("q") ?? "");
  const [qApplied, setQApplied] = useState(sp.get("q") ?? "");

  useEffect(() => {
    const n = sp.get("new");
    if (n && canWrite) {
      setWizard(n === "import" ? "import" : n === "export" ? "export" : "");
      const next = new URLSearchParams(sp);
      next.delete("new");
      setSp(next, { replace: true });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [canWrite]);

  useEffect(() => {
    const t = window.setTimeout(() => setQApplied(q), 350);
    return () => window.clearTimeout(t);
  }, [q]);

  const deals = useLoad(
    () => get<{ count: number; results: Rec[] }>(`${tradePath(storeId)}/deals/`, { direction, status, stage, q: qApplied, limit: 200 }),
    [storeId, direction, status, stage, qApplied, version],
  );
  // گذاشتنِ یک فیلتر در نشانیِ صفحه (مقدارِ خالی = برداشتنش)
  const setFilter = (k: string, v: string) => {
    const next = new URLSearchParams(sp);
    if (v) next.set(k, v);
    else next.delete(k);
    setSp(next, { replace: true });
  };
  const stageOptions: Rec[] = [...(refs?.stages.import ?? []).map((s) => ({ ...s, dir: "import" })), ...(refs?.stages.export ?? []).map((s) => ({ ...s, dir: "export" }))].filter((s) => !direction || s.dir === direction);
  const rows = deals.data?.results ?? [];

  return (
    <div className="space-y-4">
      <PageHelp
        id="deals"
        what="هر «پرونده» یک معاملهٔ واردات یا صادرات است. برنامه برایش مسیرِ مرحله‌به‌مرحله می‌سازد؛ در هر مرحله می‌بینید چه کارها و چه سندهایی لازم است و چرا."
        steps={[
          "«پروندهٔ تازه» را بزنید و پنج سؤالِ ساده را جواب دهید.",
          "وارد پرونده شوید؛ بالای صفحه «قدمِ بعدی» را می‌گوید.",
          "کارها و سندهای مرحله را انجام دهید و «تکمیلِ مرحله» را بزنید.",
        ]}
        tip="پرونده را برای هر سفارش جدا بسازید؛ تمام هزینه‌ها، پرداخت‌ها و اسناد به همان پرونده وصل می‌شود و در پایان «برآورد در برابر واقعی» را می‌بینید."
        lesson="l02-import-overview"
      />
      <Card>
        <div className="tr-filters">
          <div>
            <label className="mb-1 block text-xs" style={{ color: "var(--text-3)" }}>جست‌وجو (شماره، عنوان، طرف)</label>
            <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="مثلاً آبپاش یا TRE-1405-0001" data-testid="deals-q" />
          </div>
          <div>
            <label className="mb-1 block text-xs" style={{ color: "var(--text-3)" }}>جهت</label>
            <Select value={direction} onChange={(e) => { setFilter("direction", e.target.value); setFilter("stage", ""); }}>
              <option value="">همه</option>
              <option value="export">صادرات</option>
              <option value="import">واردات</option>
            </Select>
          </div>
          <div>
            <label className="mb-1 block text-xs" style={{ color: "var(--text-3)" }}>وضعیت</label>
            <Select value={status} onChange={(e) => setFilter("status", e.target.value)}>
              <option value="">همه</option>
              {(refs?.enums.deal_statuses ?? []).map((o) => (<option key={String(o.value)} value={String(o.value)}>{o.label}</option>))}
            </Select>
          </div>
          <div>
            <label className="mb-1 block text-xs" style={{ color: "var(--text-3)" }}>مرحلهٔ جاری</label>
            <Select value={stage} onChange={(e) => setFilter("stage", e.target.value)}>
              <option value="">همه</option>
              {stageOptions.map((s) => (<option key={`${s.dir}-${s.key}`} value={s.key}>{s.title}</option>))}
            </Select>
          </div>
          {canWrite && (
            <div className="tr-fixed">
              <Button type="button" onClick={() => setWizard("")} data-testid="new-deal">+ پروندهٔ تازه</Button>
            </div>
          )}
        </div>
      </Card>

      <ErrorNote problem={deals.error} />
      {deals.loading && !deals.data && <div className="flex justify-center py-8"><Spinner /></div>}
      {!deals.loading && rows.length === 0 && (
        <Card>
          <EmptyState icon="box" title="پرونده‌ای پیدا نشد" description={direction || status || stage || qApplied ? "فیلترها را بردارید." : "برای شروع، اولین پرونده را بسازید؛ یا از «نمای کلی» نمونهٔ آموزشی را بسازید."}>
            {canWrite && !qApplied && <Button onClick={() => setWizard("")}>+ پروندهٔ تازه</Button>}
          </EmptyState>
        </Card>
      )}
      {rows.length > 0 && (
        <Card padded={false}>
          <div className="overflow-x-auto">
            <table className="u-table" data-testid="deals-table">
              <thead>
                <tr>
                  <th>شماره</th><th>عنوان</th><th>جهت</th><th>طرف</th><th>مرحلهٔ جاری</th><th>پیشرفت</th><th>ارزش</th><th>اینکوترمز</th><th>مهلتِ مرحله</th><th>وضعیت</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((d) => (
                  <tr key={d.id} style={{ cursor: "pointer" }} onClick={() => nav(`/stores/${storeId}/trade/deals/${d.id}`)}>
                    <td><Link to={`/stores/${storeId}/trade/deals/${d.id}`} onClick={(e) => e.stopPropagation()} style={{ color: "var(--brand-strong)" }}>{d.number}</Link></td>
                    <td>{d.title}{d.title.includes("نمونهٔ آموزشی") && <> <Badge tone="info">آموزشی</Badge></>}</td>
                    <td><Badge tone={d.direction === "export" ? "ok" : "brand"}>{d.direction === "export" ? "صادرات" : "واردات"}</Badge></td>
                    <td>{d.party_name || <Muted>—</Muted>}</td>
                    <td>{d.stage_title}</td>
                    <td style={{ minWidth: 110 }}>
                      <Progress pct={d.progress?.pct ?? 0} tone={d.progress?.overdue ? "bad" : "brand"} />
                      <Muted>{money(d.progress?.done, 0)} از {money(d.progress?.total, 0)}</Muted>
                    </td>
                    <td><Money v={d.goods_total} cur={d.currency_code} /></td>
                    <td>{d.incoterm_code}</td>
                    <td>{d.progress?.current_due_on ? <JDate v={d.progress.current_due_on} rel /> : <Muted>—</Muted>}</td>
                    <td><StatusBadge value={d.status} label={refs?.enums.deal_statuses?.find((o) => o.value === d.status)?.label} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
      {deals.data && deals.data.count > rows.length && <Muted>فقط ۲۰۰ پروندهٔ اول نشان داده شد؛ فیلتر را دقیق‌تر کنید.</Muted>}

      {wizard !== null && (
        <DealWizard
          direction={wizard || undefined}
          onClose={() => setWizard(null)}
          onCreated={(deal) => {
            setWizard(null);
            nav(`/stores/${storeId}/trade/deals/${deal.id}`);
          }}
        />
      )}
    </div>
  );
}
