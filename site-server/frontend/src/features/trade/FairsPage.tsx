/**
 * صفحهٔ «نمایشگاه‌ها»: برنامه‌ریزیِ نمایشگاه (بازدید یا غرفه)، هزینه و هدف، ثبتِ نتیجه و شمارِ طرف‌هایی که از آن‌جا
 * آمده‌اند (قیفِ مشتری).
 * نمادهای اصلی: default FairsPage().
 * وابسته به: features/trade/{api,context,forms,ui,format}.
 * استفاده می‌شود در: features/trade/routes.tsx. API: fairs/ و fairs/<id>/.
 */

import { useState } from "react";

import { Badge, Button, Card, EmptyState, Input, Select } from "../../components/ui";
import { del, get, patch, post, tradePath, useLoad, type Rec } from "./api";
import { countryOptions, currencyOptions, useRefs, useTrade } from "./context";
import { RecordModal, type FieldSpec } from "./forms";
import { money } from "./format";
import { ConfirmButton, ErrorNote, HelpBtn, JDate, Money, Muted, PageHelp, StatusBadge } from "./ui";

/** صفحهٔ نمایشگاه‌ها. */
export default function FairsPage() {
  const { storeId, canWrite, version, bump } = useTrade();
  const refs = useRefs();
  const api = tradePath(storeId);
  const [f, setF] = useState<Rec>({ q: "", status: "", role: "", upcoming: false });
  const [edit, setEdit] = useState<Rec | "new" | null>(null);
  const q = useLoad(() => get<{ results: Rec[] }>(`${api}/fairs/`, { q: f.q, status: f.status, role: f.role, upcoming: f.upcoming ? 1 : "", limit: 300 }), [storeId, JSON.stringify(f), version]);
  const rows = q.data?.results ?? [];
  const fields: FieldSpec[] = [
    { key: "name_fa", label: "نامِ نمایشگاه (فارسی)" },
    { key: "name_en", label: "Name (English)", ltr: true, hint: "دست‌کم یکی از دو نام لازم است." },
    { key: "country", label: "کشور", type: "select", options: countryOptions(refs) },
    { key: "city", label: "شهر" },
    { key: "venue", label: "محلِ برگزاری", span: 2 },
    { key: "start_on", label: "شروع", type: "date" },
    { key: "end_on", label: "پایان", type: "date" },
    { key: "sector", label: "حوزه (مثلاً کشاورزی و آبیاری)" },
    { key: "website", label: "وب‌سایت", type: "url" },
    { key: "status", label: "وضعیتِ ما", type: "select", options: refs?.enums.fair_statuses ?? [], help: "fair_status" },
    { key: "role", label: "نقش", type: "select", options: refs?.enums.fair_roles ?? [] },
    { key: "booth_no", label: "شمارهٔ غرفه", ltr: true, show: (v) => v.role === "exhibitor" },
    { key: "booth_cost", label: "هزینهٔ غرفه/ثبت‌نام", type: "number" },
    { key: "currency", label: "ارزِ هزینه", type: "select", options: currencyOptions(refs) },
    { key: "goals", label: "هدف (چه می‌خواهیم؟)", type: "textarea", span: 2, hint: "مثلاً «۱۰ سرنخِ جدی در بازارِ عراق»؛ هدفِ روشن باعث می‌شود نتیجه را بسنجید." },
    { key: "results", label: "نتیجه (بعد از نمایشگاه)", type: "textarea", span: 2 },
    { key: "notes", label: "یادداشت", type: "textarea", span: 2 },
  ];
  return (
    <div className="space-y-4">
      <PageHelp
        id="fairs"
        what="نمایشگاه‌ها مهم‌ترین جای آشناییِ خریدار و تأمین‌کننده‌اند. اینجا برنامهٔ نمایشگاه‌ها، هزینه، هدف و نتیجه را نگه می‌دارید و می‌بینید هر نمایشگاه چند طرفِ تازه برایتان آورد."
        steps={["نمایشگاه را با وضعیتِ «در نظر داریم» ثبت کنید و هدفِ مشخص بنویسید.", "هر آشنایی تازه در نمایشگاه را در «طرف‌ها» با منبعِ «نمایشگاه» و همین نمایشگاه ثبت کنید.", "بعد از نمایشگاه «نتیجه» را بنویسید و هزینه را با تعدادِ سرنخ مقایسه کنید."]}
        tip="هشدارِ نمایشگاه‌های نزدیک و نمایشگاه‌های تمام‌شده‌ای که نتیجه‌اش ثبت نشده در «نمای کلی» می‌آید."
        lesson="l42-fairs-and-funnel"
      />
      <Card>
        <div className="tr-filters">
          <Input placeholder="جست‌وجو (نام، شهر، حوزه)" value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} />
          <Select value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })} aria-label="وضعیت"><option value="">همهٔ وضعیت‌ها</option>{(refs?.enums.fair_statuses ?? []).map((o) => (<option key={String(o.value)} value={String(o.value)}>{o.label}</option>))}</Select>
          <Select value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })} aria-label="نقش"><option value="">بازدید و غرفه</option>{(refs?.enums.fair_roles ?? []).map((o) => (<option key={String(o.value)} value={String(o.value)}>{o.label}</option>))}</Select>
          <label className="tr-fixed flex items-center gap-2 text-sm" style={{ color: "var(--text-2)" }}><input type="checkbox" checked={f.upcoming} onChange={(e) => setF({ ...f, upcoming: e.target.checked })} /> فقط پیشِ رو</label>
          {canWrite && <div className="tr-fixed"><Button type="button" onClick={() => setEdit("new")} data-testid="new-fair">+ نمایشگاهِ تازه</Button></div>}
        </div>
      </Card>
      <ErrorNote problem={q.error} />
      {rows.length === 0 && !q.loading && <Card><EmptyState icon="rocket" title="نمایشگاهی ثبت نشده" description="نمایشگاه‌های مرتبط با کالایتان را اینجا برنامه‌ریزی کنید." /></Card>}
      {rows.length > 0 && (
        <Card padded={false}>
          <div className="overflow-x-auto">
            <table className="u-table" data-testid="fairs-table">
              <thead><tr><th>نمایشگاه <HelpBtn k="fair" /></th><th>کشور/شهر</th><th>تاریخ</th><th>نقش</th><th>وضعیت</th><th>هزینه</th><th>طرف‌های آمده</th><th /></tr></thead>
              <tbody>
                {rows.map((x) => (
                  <tr key={x.id}>
                    <td><b>{x.name_fa || x.name_en}</b>{x.sector && <div><Muted>{x.sector}</Muted></div>}</td>
                    <td>{[x.country_name, x.city].filter(Boolean).join(" — ") || "—"}</td>
                    <td><JDate v={x.start_on} /> {x.end_on && <>تا <JDate v={x.end_on} /></>} {x.start_on && <div><Muted><JDate v={x.start_on} rel /></Muted></div>}</td>
                    <td><Badge tone={x.role === "exhibitor" ? "brand" : "neutral"}>{x.role === "exhibitor" ? "غرفه‌دار" : "بازدیدکننده"}</Badge></td>
                    <td><StatusBadge value={x.status} label={refs?.enums.fair_statuses?.find((o) => o.value === x.status)?.label} /></td>
                    <td>{x.booth_cost ? <Money v={x.booth_cost} cur={x.currency_code} /> : "—"}</td>
                    <td className="u-num">{money(x.party_count, 0)}</td>
                    <td>{canWrite && <span className="flex justify-end gap-1.5"><Button size="sm" variant="ghost" type="button" onClick={() => setEdit(x)}>ویرایش</Button><ConfirmButton onConfirm={async () => { await del(`${api}/fairs/${x.id}/`); q.reload(); bump(); }}>حذف</ConfirmButton></span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
      {edit && (
        <RecordModal
          title={edit === "new" ? "نمایشگاهِ تازه" : "ویرایشِ نمایشگاه"}
          wide
          fields={fields}
          row={edit === "new" ? null : edit}
          seed={edit === "new" ? { status: "considering", role: "visitor" } : undefined}
          save={(b) => (edit === "new" ? post<Rec>(`${api}/fairs/`, b) : patch<Rec>(`${api}/fairs/${(edit as Rec).id}/`, b))}
          onClose={() => setEdit(null)}
          onSaved={() => { setEdit(null); q.reload(); bump(); }}
        />
      )}
    </div>
  );
}
