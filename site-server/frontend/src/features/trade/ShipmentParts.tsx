/**
 * اجزای مشترکِ محموله: فرمِ ساخت/ویرایش، کارتِ جزئیات با نقطه‌های مسیرِ زمان‌دار (برنامه/واقعی)، کانتینرها،
 * تغییرِ سریعِ وضعیت و پیوندِ ردیابی؛ در صفحهٔ «محموله‌ها» و تبِ «محموله‌ها»ی پرونده استفاده می‌شود.
 * نمادهای اصلی: shipmentFields()، ShipmentModal()، ShipmentCard()، ShipmentRows().
 * وابسته به: features/trade/{api,context,forms,ui,format,dates}.
 * استفاده می‌شود در: ShipmentsPage.tsx، DealTabs.tsx.
 * API: shipments/ و shipments/<id>/ (+ milestones/، containers/)، deals/<id>/shipments/.
 */

import { useState } from "react";

import { latinIdText } from "../../components/numberInput";
import { Badge, Button, Input, Select } from "../../components/ui";
import { del, get, patch, post, problemOf, tradePath, useLoad, type Problem, type Rec } from "./api";
import { currencyOptions, useRefs, useTrade, type Option, type Refs } from "./context";
import { RecordModal, type FieldSpec } from "./forms";
import { money, safeUrl } from "./format";
import { ConfirmButton, DateField, ErrorNote, HelpBtn, JDate, KV, Muted, StatusBadge } from "./ui";

/** مشخصاتِ فرمِ محموله؛ `deals` برای انتخابِ پرونده (فقط هنگامِ ساخت از صفحهٔ کلی). */
export function shipmentFields(refs: Refs | null, deals?: Option[]): FieldSpec[] {
  return [
    ...(deals ? ([{ key: "deal", label: "پرونده", type: "select", options: deals, required: true, span: 2 }] as FieldSpec[]) : []),
    { key: "mode", label: "نوعِ حمل", type: "select", options: refs?.enums.modes ?? [] },
    { key: "status", label: "وضعیت", type: "select", options: refs?.enums.shipment_statuses ?? [] },
    { key: "carrier", label: "حمل‌کننده / خطِ کشتیرانی / ایرلاین" },
    { key: "vessel", label: "کشتی / پرواز / کامیون", ltr: true },
    { key: "booking_no", label: "شمارهٔ رزرو (Booking)", ltr: true, help: "shipment_booking" },
    { key: "transport_doc_type", label: "نوعِ سندِ حمل", type: "select", options: [{ value: "bl", label: "B/L بارنامهٔ دریایی" }, { value: "awb", label: "AWB بارنامهٔ هوایی" }, { value: "cmr", label: "CMR بارنامهٔ جاده‌ای" }, { value: "rwb", label: "بارنامهٔ ریلی" }, { value: "other", label: "سایر" }] },
    { key: "transport_doc_no", label: "شمارهٔ بارنامه", ltr: true },
    { key: "port_loading", label: "بندر/مرزِ بارگیری", ltr: true },
    { key: "port_discharge", label: "بندر/مرزِ تخلیه", ltr: true },
    { key: "etd", label: "ETD — حرکتِ برنامه‌ای", type: "date", help: "shipment_eta" },
    { key: "eta", label: "ETA — رسیدنِ برنامه‌ای", type: "date" },
    { key: "atd", label: "ATD — حرکتِ واقعی", type: "date" },
    { key: "ata", label: "ATA — رسیدنِ واقعی", type: "date" },
    { key: "packages", label: "تعدادِ بسته", type: "number", decimals: false },
    { key: "gross_weight_kg", label: "وزنِ ناخالص (کیلو)", type: "number" },
    { key: "volume_cbm", label: "حجم (مترمکعب)", type: "number" },
    { key: "freight_amount", label: "کرایهٔ حمل", type: "number" },
    { key: "freight_currency", label: "ارزِ کرایه", type: "select", options: currencyOptions(refs) },
    { key: "tracking_url", label: "نشانیِ ردیابی", type: "url", ltr: true, span: 2, hint: "پیوندِ سایتِ خطِ کشتیرانی/پست؛ فقط ذخیره می‌شود (برنامه خودش جایی وصل نمی‌شود)." },
    { key: "notes", label: "یادداشت", type: "textarea", span: 2 },
  ];
}

/** پنجرهٔ ساخت/ویرایشِ محموله. `dealId` ⇒ ساخت برای همان پرونده؛ `deals` ⇒ انتخابِ پرونده. */
export function ShipmentModal({
  shipment,
  dealId,
  deals,
  onClose,
  onSaved,
}: {
  shipment?: Rec | null;
  dealId?: number;
  deals?: Option[];
  onClose: () => void;
  onSaved: (s: Rec) => void;
}) {
  const { storeId } = useTrade();
  const refs = useRefs();
  const api = tradePath(storeId);
  return (
    <RecordModal
      title={shipment ? `محموله ${shipment.number}` : "محمولهٔ تازه"}
      wide
      fields={shipmentFields(refs, shipment || dealId ? undefined : deals)}
      row={shipment}
      seed={shipment ? undefined : { mode: "sea", status: "planned", transport_doc_type: "bl", packages: "0" }}
      save={(body) => {
        if (shipment) return patch<Rec>(`${api}/shipments/${shipment.id}/`, body);
        return dealId ? post<Rec>(`${api}/deals/${dealId}/shipments/`, body) : post<Rec>(`${api}/shipments/`, body);
      }}
      onClose={onClose}
      onSaved={onSaved}
    />
  );
}

/** ردیف‌های جدولِ محموله‌ها (برای فهرست‌ها). */
export function ShipmentRows({ rows, onOpen, showDeal = true }: { rows: Rec[]; onOpen: (s: Rec) => void; showDeal?: boolean }) {
  const refs = useRefs();
  return (
    <div className="overflow-x-auto">
      <table className="u-table" data-testid="shipments-table">
        <thead>
          <tr>
            <th>شماره</th>{showDeal && <th>پرونده</th>}<th>حمل</th><th>مسیر</th><th>ETD</th><th>ETA</th><th>بارنامه</th><th>وضعیت</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((s) => (
            <tr key={s.id} style={{ cursor: "pointer" }} onClick={() => onOpen(s)}>
              <td><b>{s.number}</b></td>
              {showDeal && <td>{s.deal_number}</td>}
              <td>{refs?.enums.modes?.find((o) => o.value === s.mode)?.label ?? s.mode}</td>
              <td dir="ltr" style={{ textAlign: "start" }}>{[s.port_loading, s.port_discharge].filter(Boolean).join(" → ") || "—"}</td>
              <td><JDate v={s.atd || s.etd} /></td>
              <td><JDate v={s.ata || s.eta} rel /></td>
              <td dir="ltr" style={{ textAlign: "start" }}>{s.transport_doc_no || "—"}</td>
              <td><StatusBadge value={s.status} label={refs?.enums.shipment_statuses?.find((o) => o.value === s.status)?.label} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** یک نقطهٔ مسیر با ویرایشِ تاریخِ واقعی. */
function Milestone({ shipment, m, onChanged }: { shipment: Rec; m: Rec; onChanged: () => void }) {
  const { storeId, canWrite } = useTrade();
  const [actual, setActual] = useState<string>(m.actual_on ?? "");
  const [err, setErr] = useState<Problem | null>(null);
  const dirty = (m.actual_on ?? "") !== actual;
  return (
    <div className="tr-row" data-milestone={m.key}>
      <div className="grow">
        <div className="title">{m.label}</div>
        <Muted>برنامه: <JDate v={m.planned_on} rel /></Muted>
        {err && <ErrorNote problem={err} />}
      </div>
      {canWrite ? (
        <div className="flex items-start gap-2" style={{ minWidth: 250 }}>
          <div style={{ flex: 1 }}><DateField value={actual} onChange={setActual} /></div>
          <Button size="sm" type="button" disabled={!dirty} onClick={async () => { try { await patch(`${tradePath(storeId)}/shipments/${shipment.id}/milestones/${m.id}/`, { actual_on: actual || null }); onChanged(); } catch (e) { setErr(problemOf(e)); } }}>ثبت</Button>
        </div>
      ) : (
        <span>واقعی: <JDate v={m.actual_on} /></span>
      )}
    </div>
  );
}

/** کارتِ جزئیاتِ یک محموله (خواندن از `shipments/<id>/`). */
export function ShipmentCard({ id, onChanged, onClose }: { id: number; onChanged: () => void; onClose?: () => void }) {
  const { storeId, canWrite, bump } = useTrade();
  const refs = useRefs();
  const api = `${tradePath(storeId)}/shipments/${id}/`;
  const q = useLoad(() => get<Rec>(api), [api]);
  const [edit, setEdit] = useState(false);
  const [cont, setCont] = useState<Rec>({ type: "", number: "", seal_no: "", gross_weight_kg: "", packages: "" });
  const [err, setErr] = useState<Problem | null>(null);
  const s = q.data;
  if (!s) return q.error ? <ErrorNote problem={q.error} /> : <Muted>در حالِ خواندن…</Muted>;
  // خواندنِ دوبارهٔ دادهٔ این بخش و اطلاع به والد
  const refresh = () => { q.reload(); onChanged(); bump(); };
  return (
    <div className="space-y-4" data-testid="shipment-card">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-base font-extrabold" style={{ color: "var(--text)" }}>
          محموله {s.number} <Muted>— پروندهٔ {s.deal_number}</Muted> <HelpBtn k="shipment_booking" />
        </h3>
        <div className="flex flex-wrap items-center gap-2">
          {canWrite && (
            <Select value={s.status} style={{ width: 170 }} aria-label="وضعیتِ محموله" onChange={async (e) => { try { await patch(api, { status: e.target.value }); refresh(); } catch (x) { setErr(problemOf(x)); } }}>
              {(refs?.enums.shipment_statuses ?? []).map((o) => (<option key={String(o.value)} value={String(o.value)}>{o.label}</option>))}
            </Select>
          )}
          {canWrite && <Button size="sm" variant="secondary" type="button" onClick={() => setEdit(true)}>ویرایش</Button>}
          {canWrite && <ConfirmButton onConfirm={async () => { await del(api); refresh(); onClose?.(); }}>حذف</ConfirmButton>}
          {onClose && <Button size="sm" variant="ghost" type="button" onClick={onClose}>بستن</Button>}
        </div>
      </div>
      <ErrorNote problem={err} />
      <KV
        rows={[
          ["حمل‌کننده", s.carrier], ["کشتی/پرواز/کامیون", s.vessel], ["شمارهٔ رزرو", s.booking_no], ["بارنامه", s.transport_doc_no && `${s.transport_doc_type?.toUpperCase()} ${s.transport_doc_no}`],
          ["مسیر", [s.port_loading, s.port_discharge].filter(Boolean).join(" → ")],
          ["ETD / ATD", <span key="a"><JDate v={s.etd} /> / <JDate v={s.atd} /></span>], ["ETA / ATA", <span key="b"><JDate v={s.eta} rel /> / <JDate v={s.ata} /></span>],
          ["بسته / وزن / حجم", `${money(s.packages, 0)} / ${money(s.gross_weight_kg, 1)} کیلو / ${money(s.volume_cbm, 2)} م³`],
          ["ردیابی", safeUrl(s.tracking_url) ? <a key="t" href={safeUrl(s.tracking_url)} target="_blank" rel="noopener noreferrer" style={{ color: "var(--brand-strong)" }}>باز کردنِ پیوند</a> : ""],
        ]}
      />
      <div>
        <h4 className="mb-1 text-sm font-extrabold" style={{ color: "var(--text)" }}>نقطه‌های مسیر</h4>
        {(s.milestones ?? []).length === 0 && <Muted>نقطه‌ای ثبت نشده.</Muted>}
        {(s.milestones ?? []).map((m: Rec) => (<Milestone key={m.id} shipment={s} m={m} onChanged={refresh} />))}
      </div>
      <div>
        <h4 className="mb-1 text-sm font-extrabold" style={{ color: "var(--text)" }}>کانتینرها ({money((s.containers ?? []).length, 0)})</h4>
        {(s.containers ?? []).map((c: Rec) => (
          <div className="tr-row" key={c.id}>
            <div className="grow">
              <div className="title" dir="ltr" style={{ textAlign: "start" }}>{c.number || "—"} <Badge tone="neutral">{refs?.containers.find((t) => t.id === c.type)?.code ?? c.type_code ?? ""}</Badge></div>
              <Muted>پلمپ: {c.seal_no || "—"} — {money(c.packages, 0)} بسته — {money(c.gross_weight_kg, 1)} کیلو</Muted>
            </div>
            {canWrite && <ConfirmButton onConfirm={async () => { await del(`${api}containers/${c.id}/`); refresh(); }}>حذف</ConfirmButton>}
          </div>
        ))}
        {canWrite && (
          <div className="mt-2 flex flex-wrap items-end gap-2">
            <Select value={cont.type} onChange={(e) => setCont({ ...cont, type: e.target.value })} style={{ width: 180 }} aria-label="نوعِ کانتینر">
              <option value="">نوعِ کانتینر…</option>
              {(refs?.containers ?? []).map((c) => (<option key={c.id} value={c.id}>{c.code}</option>))}
            </Select>
            <Input placeholder="شمارهٔ کانتینر" dir="ltr" value={cont.number} onChange={(e) => setCont({ ...cont, number: latinIdText(e.target.value) })} style={{ width: 160 }} />
            <Input placeholder="پلمپ" dir="ltr" value={cont.seal_no} onChange={(e) => setCont({ ...cont, seal_no: latinIdText(e.target.value) })} style={{ width: 120 }} />
            <Button size="sm" type="button" disabled={!cont.type} onClick={async () => { try { await post(`${api}containers/`, { type: Number(cont.type), number: cont.number, seal_no: cont.seal_no }); setCont({ type: "", number: "", seal_no: "", gross_weight_kg: "", packages: "" }); refresh(); } catch (x) { setErr(problemOf(x)); } }}>+ کانتینر</Button>
          </div>
        )}
      </div>
      {s.notes && <Muted>{s.notes}</Muted>}
      {edit && <ShipmentModal shipment={s} onClose={() => setEdit(false)} onSaved={() => { setEdit(false); refresh(); }} />}
    </div>
  );
}
