/**
 * صفحهٔ «محموله‌ها»: فهرستِ همهٔ محموله‌ها با فیلتر، کارتِ جزئیات (نقطه‌های مسیر، کانتینر، ردیابی) و زبانهٔ
 * «اظهارنامه‌های گمرکی» برای دیدنِ همهٔ اظهارنامه‌های فروشگاه.
 * نمادهای اصلی: default ShipmentsPage().
 * وابسته به: features/trade/{api,context,ui,ShipmentParts,DealTabs}.
 * استفاده می‌شود در: features/trade/routes.tsx. API: shipments/، shipments/<id>/، customs/.
 */

import { useState } from "react";
import { useSearchParams } from "react-router-dom";

import { Button, Card, EmptyState, Input, Select } from "../../components/ui";
import { get, tradePath, useLoad, type Rec } from "./api";
import { useLookup, useRefs, useTrade } from "./context";
import { CustomsPanel } from "./DealTabs";
import { ShipmentCard, ShipmentModal, ShipmentRows } from "./ShipmentParts";
import { ErrorNote, PageHelp, Tabs } from "./ui";

/** فهرستِ محموله‌ها. */
function ShipmentsTab() {
  const { storeId, canWrite, version, bump } = useTrade();
  const refs = useRefs();
  const deals = useLookup("deals");
  const [f, setF] = useState<Rec>({ q: "", status: "", mode: "" });
  const [open, setOpen] = useState<number | null>(null);
  const [create, setCreate] = useState(false);
  const q = useLoad(() => get<{ results: Rec[] }>(`${tradePath(storeId)}/shipments/`, { ...f, limit: 300 }), [storeId, JSON.stringify(f), version]);
  const rows = q.data?.results ?? [];
  return (
    <div className="space-y-4">
      <Card>
        <div className="tr-filters">
          <Input placeholder="جست‌وجو (شماره، بارنامه، کشتی)" value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} />
          <Select value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })} aria-label="وضعیت"><option value="">همهٔ وضعیت‌ها</option>{(refs?.enums.shipment_statuses ?? []).map((o) => (<option key={String(o.value)} value={String(o.value)}>{o.label}</option>))}</Select>
          <Select value={f.mode} onChange={(e) => setF({ ...f, mode: e.target.value })} aria-label="نوعِ حمل"><option value="">همهٔ انواعِ حمل</option>{(refs?.enums.modes ?? []).map((o) => (<option key={String(o.value)} value={String(o.value)}>{o.label}</option>))}</Select>
          {canWrite && <div className="tr-fixed"><Button type="button" onClick={() => setCreate(true)} data-testid="new-shipment">+ محمولهٔ تازه</Button></div>}
        </div>
      </Card>
      <ErrorNote problem={q.error} />
      {rows.length === 0 && !q.loading && <Card><EmptyState icon="rocket" title="محموله‌ای نیست" description="پس از رزروِ حمل، محموله را بسازید تا ETA و مسیر را پیگیری کنید." /></Card>}
      {rows.length > 0 && <Card padded={false}><ShipmentRows rows={rows} onOpen={(s) => setOpen(s.id)} /></Card>}
      {open && <Card><ShipmentCard id={open} onChanged={() => q.reload()} onClose={() => setOpen(null)} /></Card>}
      {create && <ShipmentModal deals={deals.options} onClose={() => setCreate(false)} onSaved={(s) => { setCreate(false); q.reload(); bump(); setOpen(s.id); }} />}
    </div>
  );
}

/** صفحهٔ محموله‌ها. */
export default function ShipmentsPage() {
  const [sp, setSp] = useSearchParams();
  const tab = sp.get("tab") || "shipments";
  return (
    <div className="space-y-4">
      <PageHelp
        id="shipments"
        what="هر محموله یعنی یک بارِ فیزیکی در راه: با وسیلهٔ حمل، شمارهٔ بارنامه، تاریخِ حرکت و رسیدن، کانتینرها و نقطه‌های مسیر (رزرو، بارگیری، حرکت، رسیدن، ترخیص، تحویل)."
        steps={["بعد از رزروِ حمل، محموله را بسازید و ETD/ETA را از فورواردر بگیرید.", "هر نقطهٔ مسیر که اتفاق افتاد تاریخِ واقعی‌اش را بزنید؛ تأخیرها در سابقهٔ طرف‌ها حساب می‌شوند.", "پس از ثبت در گمرک، اظهارنامه را در زبانهٔ «اظهارنامه‌ها» ثبت کنید."]}
        tip="اگر ETA گذشته و محموله هنوز نرسیده، در «نمای کلی» هشدار می‌گیرید."
        lesson="l27-transport-modes"
      />
      <Tabs value={tab} onChange={(k) => setSp({ tab: k }, { replace: true })} tabs={[{ key: "shipments", label: "محموله‌ها" }, { key: "customs", label: "اظهارنامه‌های گمرکی" }]} />
      {tab === "shipments" ? <ShipmentsTab /> : <CustomsPanel />}
    </div>
  );
}
