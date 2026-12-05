/**
 * صفحهٔ «پرداخت‌ها و اعتبارِ اسنادی»: همهٔ پرداخت‌ها/دریافت‌ها (فیلترِ عقب‌افتاده، «انجام شد») و ویرایشگرِ L/C
 * برای هر پرونده با بررسیِ مهلت‌ها و چک‌لیستِ اسناد.
 * نمادهای اصلی: default PaymentsPage().
 * وابسته به: features/trade/{api,context,ui,PayParts}.
 * استفاده می‌شود در: features/trade/routes.tsx. API: payments/، deals/<id>/lc/.
 */

import { useState } from "react";
import { useSearchParams } from "react-router-dom";

import { Select } from "../../components/ui";
import { useLookup } from "./context";
import { LcEditor, PaymentsPanel } from "./PayParts";
import { Muted, PageHelp, Section, Tabs } from "./ui";

/** زبانهٔ L/C: انتخابِ پرونده و ویرایشگر. */
function LcTab() {
  const deals = useLookup("deals");
  const [id, setId] = useState("");
  const lcDeals = deals.rows.filter((d) => ["lc_sight", "lc_usance"].includes(d.payment_method));
  const options = lcDeals.length ? lcDeals : deals.rows;
  return (
    <Section title="اعتبارِ اسنادی (L/C) هر پرونده" help="lc_presentation">
      <p className="mb-3 text-xs leading-6" style={{ color: "var(--text-3)" }}>
        اعتبارِ اسنادی تعهدِ بانک به پرداخت است به شرطِ اینکه اسنادِ «دقیقاً مطابق متنِ اعتبار» به‌موقع ارائه شود. هر مغایرتِ کوچک (یک حرف، یک تاریخ) می‌تواند پرداخت را متوقف کند؛ پس مهلت‌ها و چک‌لیست را اینجا پیگیری کنید.
      </p>
      <Select value={id} onChange={(e) => setId(e.target.value)} style={{ maxWidth: 420 }} aria-label="پرونده" data-testid="lc-deal">
        <option value="">پرونده را انتخاب کنید{lcDeals.length ? " (پرونده‌های L/C)" : ""}…</option>
        {options.map((d) => (<option key={d.id} value={d.id}>{d.number} — {d.title}</option>))}
      </Select>
      <div className="mt-4">{id ? <LcEditor dealId={Number(id)} key={id} /> : <Muted>یک پرونده انتخاب کنید.</Muted>}</div>
    </Section>
  );
}

/** صفحهٔ پرداخت‌ها و L/C. */
export default function PaymentsPage() {
  const [sp, setSp] = useSearchParams();
  const tab = sp.get("tab") || "payments";
  return (
    <div className="space-y-4">
      <PageHelp
        id="payments"
        what="همهٔ پولی که باید بدهید یا بگیرید: پیش‌پرداخت، باقی‌مانده، کرایه، حقوقِ گمرکی و اعتبارِ اسنادی؛ هر کدام با ارزِ خودش، سررسید و وضعیت."
        steps={["هر پرداختِ برنامه‌ریزی‌شده را با سررسید ثبت کنید تا عقب‌افتادن را ببینید.", "پس از انجام، «انجام شد» را با تاریخ و نرخِ ریالیِ آن روز بزنید.", "اگر روشِ پرداخت L/C است، زبانهٔ «اعتبارِ اسنادی» را برای مهلت‌ها و اسنادِ لازم باز کنید."]}
        tip="مبلغ‌ها به‌تفکیکِ ارز نشان داده می‌شوند و با هم جمع نمی‌شوند؛ تبدیلِ ریالی با نرخِ ثبت‌شده در «ارز و تعهد» است."
        lesson="l19-letter-of-credit"
      />
      <Tabs value={tab} onChange={(k) => setSp({ tab: k }, { replace: true })} tabs={[{ key: "payments", label: "پرداخت‌ها و دریافت‌ها" }, { key: "lc", label: "اعتبارِ اسنادی (L/C)" }]} />
      {tab === "payments" ? <PaymentsPanel /> : <LcTab />}
    </div>
  );
}
