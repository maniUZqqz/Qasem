/**
 * صفحهٔ «طرف‌های معامله»: قیفِ «سرنخ ⇐ مشتری» و قدم‌های بعدیِ عقب‌افتاده، فهرست با فیلتر (نوع، وضعیت، کشور،
 * غربالگری، جست‌وجو)، فرمِ ساخت/ویرایش و پنجرهٔ جزئیاتِ هر طرف: مشخصات، یادداشت‌ها و «قدمِ بعد»، غربالگری و سابقهٔ معامله.
 * نمادهای اصلی: default PartiesPage()، PartyModal()، partyFields().
 * وابسته به: features/trade/{api,context,forms,ui,format}.
 * استفاده می‌شود در: features/trade/routes.tsx.
 * API: parties/ (+ <id>/notes، screening، history)، reports/party-funnel/، fairs/.
 */

import { useState } from "react";

import { Badge, Button, Card, EmptyState, Input, Select } from "../../components/ui";
import { del, get, patch, post, problemOf, tradePath, useLoad, type Problem, type Rec } from "./api";
import { countryOptions, useRefs, useTrade, type Refs } from "./context";
import { RecordModal, type FieldSpec } from "./forms";
import { money } from "./format";
import { noteKindLabelFa } from "./labels";
import { ConfirmButton, ErrorNote, HelpBtn, JDate, Modal, Money, Muted, PageHelp, Progress, Section, StatusBadge, Tabs, DateField } from "./ui";

/** مشخصاتِ فرمِ طرف. */
export function partyFields(refs: Refs | null, fairs: { value: string | number; label: string }[]): FieldSpec[] {
  return [
    { key: "kind", label: "نوعِ طرف", type: "select", options: refs?.enums.party_kinds ?? [], required: true },
    { key: "status", label: "وضعیتِ رابطه", type: "select", options: refs?.enums.party_statuses ?? [], help: "party_pipeline" },
    { key: "name_fa", label: "نام (فارسی)" },
    { key: "name_en", label: "Name (English)", ltr: true, hint: "دست‌کم یکی از دو نام لازم است؛ نامِ انگلیسی روی اسنادِ انگلیسی می‌آید." },
    { key: "country", label: "کشور", type: "select", options: countryOptions(refs) },
    { key: "city", label: "شهر" },
    { key: "address", label: "نشانی", span: 2 },
    { key: "contact_person", label: "شخصِ تماس" },
    { key: "phone", label: "تلفن", type: "tel" },
    { key: "email", label: "ایمیل", type: "email" },
    { key: "website", label: "وب‌سایت", type: "url" },
    { key: "tax_id", label: "شناسهٔ ثبتی/مالیاتی", ltr: true },
    { key: "rating", label: "امتیاز (۱ تا ۵)", type: "number", decimals: false },
    { key: "source", label: "از کجا آشنا شدیم؟", type: "select", options: refs?.enums.party_sources ?? [], help: "party_source", empty: "— مشخص نیست —" },
    { key: "fair", label: "نمایشگاهِ آشنایی", type: "select", options: fairs, show: (v) => v.source === "fair" },
    { key: "preferred_lang", label: "زبانِ پیش‌فرضِ اسناد", type: "select", options: refs?.enums.doc_langs ?? [], help: "doc_lang", empty: "— پیش‌فرضِ برنامه —" },
    { key: "is_active", label: "فعال", type: "check", placeholder: "این طرف فعال است" },
    { key: "notes", label: "یادداشت", type: "textarea", span: 2 },
  ];
}

/** پنجرهٔ جزئیاتِ یک طرف با زبانه‌های اطلاعات، یادداشت‌ها، غربالگری و سابقه. */
export function PartyModal({ id, onClose, onChanged }: { id: number; onClose: () => void; onChanged: () => void }) {
  const { storeId, canWrite, bump } = useTrade();
  const refs = useRefs();
  const api = `${tradePath(storeId)}/parties/${id}`;
  const q = useLoad(() => get<Rec>(`${api}/`), [api]);
  const notes = useLoad(() => get<Rec[] | { results: Rec[] }>(`${api}/notes/`), [api]);
  const hist = useLoad(() => get<Rec>(`${api}/history/`), [api]);
  const [tab, setTab] = useState("info");
  const [edit, setEdit] = useState(false);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [note, setNote] = useState<Rec>({ kind: "call", text: "", next_action: "", next_action_on: "" });
  const [scr, setScr] = useState<Rec>({ status: "", note: "" });
  const p = q.data;
  const noteRows: Rec[] = Array.isArray(notes.data) ? notes.data : notes.data?.results ?? [];
  // خواندنِ دوبارهٔ دادهٔ این بخش و اطلاع به والد
  const refresh = () => { q.reload(); notes.reload(); hist.reload(); onChanged(); bump(); };
  if (!p) return <Modal title="طرفِ معامله" onClose={onClose}>{q.error ? <ErrorNote problem={q.error} /> : <Muted>در حالِ خواندن…</Muted>}</Modal>;
  const h = hist.data;
  return (
    <Modal
      title={p.display_name || "طرفِ معامله"}
      wide
      onClose={onClose}
      footer={<Button variant="ghost" type="button" onClick={onClose}>بستن</Button>}
    >
      <div className="space-y-3" data-testid="party-modal">
        <Tabs value={tab} onChange={setTab} tabs={[{ key: "info", label: "اطلاعات" }, { key: "notes", label: "یادداشت و قدمِ بعد", count: noteRows.length }, { key: "screen", label: "غربالگری" }, { key: "history", label: "سابقه", count: h?.deals?.length }]} />
        <ErrorNote problem={problem} />
        {tab === "info" && (
          <div className="space-y-3">
            <dl className="tr-kv">
              <div><dt>نوع</dt><dd>{refs?.enums.party_kinds?.find((o) => o.value === p.kind)?.label}</dd></div>
              <div><dt>وضعیت</dt><dd><StatusBadge value={p.status} label={refs?.enums.party_statuses?.find((o) => o.value === p.status)?.label} /></dd></div>
              <div><dt>کشور / شهر</dt><dd>{[p.country_name, p.city].filter(Boolean).join(" — ") || "—"}</dd></div>
              <div><dt>شخصِ تماس</dt><dd>{p.contact_person || "—"}</dd></div>
              <div><dt>تلفن</dt><dd dir="ltr" style={{ textAlign: "start" }}>{p.phone || "—"}</dd></div>
              <div><dt>ایمیل</dt><dd dir="ltr" style={{ textAlign: "start" }}>{p.email || "—"}</dd></div>
              <div><dt>وب‌سایت</dt><dd dir="ltr" style={{ textAlign: "start" }}>{p.website || "—"}</dd></div>
              <div><dt>تعدادِ پرونده</dt><dd>{money(p.deal_count, 0)}</dd></div>
            </dl>
            {p.notes && <Muted>{p.notes}</Muted>}
            {canWrite && (
              <div className="flex gap-2">
                <Button size="sm" variant="secondary" type="button" onClick={() => setEdit(true)}>ویرایش</Button>
                <ConfirmButton onConfirm={async () => { try { await del(`${api}/`); onChanged(); bump(); onClose(); } catch (e) { setProblem(problemOf(e)); } }}>حذف</ConfirmButton>
              </div>
            )}
          </div>
        )}
        {tab === "notes" && (
          <div className="space-y-3">
            {canWrite && (
              <div className="rounded-xl p-3" style={{ border: "1px solid var(--line)" }}>
                <div className="tr-form-grid">
                  <Select value={note.kind} onChange={(e) => setNote({ ...note, kind: e.target.value })} aria-label="نوعِ ارتباط">
                    {[["call", "تماس"], ["email", "ایمیل/پیام"], ["meeting", "جلسه/نمایشگاه"], ["sample", "نمونه/کاتالوگ"], ["quote", "قیمت‌دهی"], ["other", "سایر"]].map(([v, l]) => (<option key={v} value={v}>{l}</option>))}
                  </Select>
                  <span />
                  <div className="tr-span2"><Input placeholder="چه شد؟ (شرحِ تماس/جلسه)" value={note.text} onChange={(e) => setNote({ ...note, text: e.target.value })} data-testid="note-text" /></div>
                  <Input placeholder="قدمِ بعد (مثلاً «ارسالِ کاتالوگ»)" value={note.next_action} onChange={(e) => setNote({ ...note, next_action: e.target.value })} />
                  <DateField value={note.next_action_on} onChange={(v) => setNote({ ...note, next_action_on: v })} />
                </div>
                <div className="mt-2">
                  <Button size="sm" type="button" disabled={!note.text.trim()} onClick={async () => { try { await post(`${api}/notes/`, { ...note, next_action_on: note.next_action_on || null }); setNote({ kind: "call", text: "", next_action: "", next_action_on: "" }); refresh(); } catch (e) { setProblem(problemOf(e)); } }}>ثبتِ یادداشت</Button>
                </div>
              </div>
            )}
            {noteRows.length === 0 && <Muted>یادداشتی نیست.</Muted>}
            {noteRows.map((n) => (
              <div className="tr-row" key={n.id}>
                <div className="grow">
                  <div className="title">{n.text}</div>
                  <Muted><JDate v={String(n.at).slice(0, 10)} /> — {noteKindLabelFa(n.kind)}</Muted>
                  {n.next_action && (
                    <div className="text-sm">
                      <Badge tone={n.done ? "ok" : "warn"}>قدمِ بعد</Badge> {n.next_action} {n.next_action_on && <JDate v={n.next_action_on} rel />}
                    </div>
                  )}
                </div>
                {canWrite && n.next_action && !n.done && <Button size="sm" variant="secondary" type="button" onClick={async () => { await patch(`${api}/notes/${n.id}/`, { done: true }); refresh(); }}>انجام شد</Button>}
              </div>
            ))}
          </div>
        )}
        {tab === "screen" && (
          <div className="space-y-3">
            <div className="tr-note" data-tone="info">
              غربالگری یعنی بررسیِ اینکه این طرف (و بانک و کشورش) در فهرست‌های تحریمیِ مرتبط نباشد و اعتبارش بررسی شده باشد. برنامه خودش جایی نمی‌پرسد؛ شما نتیجهٔ بررسیِ خودتان را با تاریخ ثبت می‌کنید. <HelpBtn k="stage_screening" />
            </div>
            <div>وضعیتِ فعلی: <StatusBadge value={p.screening_status} label={refs?.enums.screening?.find((o) => o.value === p.screening_status)?.label} /> {p.screened_at && <Muted>— <JDate v={p.screened_at} /></Muted>}</div>
            {p.screening_note && <Muted>{p.screening_note}</Muted>}
            {canWrite && (
              <div className="tr-form-grid">
                <Select value={scr.status} onChange={(e) => setScr({ ...scr, status: e.target.value })} aria-label="نتیجهٔ غربالگری">
                  <option value="">نتیجهٔ بررسی…</option>
                  {(refs?.enums.screening ?? []).map((o) => (<option key={String(o.value)} value={String(o.value)}>{o.label}</option>))}
                </Select>
                <Input placeholder="چه فهرست‌هایی، چه تاریخی؟" value={scr.note} onChange={(e) => setScr({ ...scr, note: e.target.value })} />
                <Button size="sm" type="button" disabled={!scr.status} onClick={async () => { try { await post(`${api}/screening/`, scr); setScr({ status: "", note: "" }); refresh(); } catch (e) { setProblem(problemOf(e)); } }}>ثبتِ غربالگری</Button>
              </div>
            )}
          </div>
        )}
        {tab === "history" && h && (
          <div className="space-y-2">
            <div className="text-sm" style={{ color: "var(--text-2)" }}>
              {money(h.deals?.length ?? 0, 0)} پرونده
              {h.avg_delay_days !== null && h.avg_delay_days !== undefined && <> — میانگینِ تأخیرِ محموله: {money(h.avg_delay_days, 1)} روز ({money(h.late_shipments, 0)} محمولهٔ دیرکرده از {money(h.shipments_measured, 0)})</>}
            </div>
            {Object.entries(h.totals_by_currency ?? {}).map(([c, v]) => (<div key={c} className="text-sm">جمعِ معامله: <Money v={v} cur={c} /> — پرداخت‌شده: <Money v={(h.paid_by_currency ?? {})[c] ?? "0"} cur={c} /></div>))}
            {(h.deals ?? []).map((d: Rec) => (
              <div className="tr-row" key={d.id}>
                <div className="grow"><div className="title"><a href={`/panel/stores/${storeId}/trade/deals/${d.id}`} style={{ color: "var(--brand-strong)" }}>{d.number}</a> — {d.title}</div></div>
                <Money v={d.total} cur={d.currency} /> <StatusBadge value={d.status} label={refs?.enums.deal_statuses?.find((o) => o.value === d.status)?.label} />
              </div>
            ))}
            {(h.deals ?? []).length === 0 && <Muted>هنوز معامله‌ای با این طرف نداشته‌اید.</Muted>}
          </div>
        )}
      </div>
      {edit && <PartyEdit row={p} onClose={() => setEdit(false)} onSaved={() => { setEdit(false); refresh(); }} />}
    </Modal>
  );
}

/** فرمِ ویرایشِ طرف (پنجرهٔ تو در تو). */
function PartyEdit({ row, onClose, onSaved }: { row: Rec | null; onClose: () => void; onSaved: (r: Rec) => void }) {
  const { storeId } = useTrade();
  const refs = useRefs();
  const fairs = useLoad(() => get<{ results: Rec[] }>(`${tradePath(storeId)}/fairs/`, { limit: 200 }), [storeId]);
  const opts = (fairs.data?.results ?? []).map((f) => ({ value: f.id, label: f.name_fa || f.name_en }));
  return (
    <RecordModal
      title={row ? "ویرایشِ طرف" : "طرفِ تازه"}
      wide
      fields={partyFields(refs, opts)}
      row={row}
      seed={row ? undefined : { kind: "buyer", status: "prospect", is_active: true }}
      save={(b) => (row ? patch<Rec>(`${tradePath(storeId)}/parties/${row.id}/`, b) : post<Rec>(`${tradePath(storeId)}/parties/`, b))}
      onClose={onClose}
      onSaved={onSaved}
    />
  );
}

/** صفحهٔ طرف‌ها. */
export default function PartiesPage() {
  const { storeId, canWrite, version, bump } = useTrade();
  const refs = useRefs();
  const api = tradePath(storeId);
  const [f, setF] = useState<Rec>({ kind: "", status: "", country: "", screening: "", q: "" });
  const [open, setOpen] = useState<number | null>(null);
  const [create, setCreate] = useState(false);
  const list = useLoad(() => get<{ count: number; results: Rec[] }>(`${api}/parties/`, { ...f, limit: 300 }), [storeId, JSON.stringify(f), version]);
  const funnel = useLoad(() => get<Rec>(`${api}/reports/party-funnel/`), [storeId, version]);
  const rows = list.data?.results ?? [];
  const fn = funnel.data;
  const maxC = Math.max(1, ...(fn?.stages ?? []).map((s: Rec) => s.count));
  return (
    <div className="space-y-4">
      <PageHelp
        id="parties"
        what="فهرستِ همهٔ کسانی که با آن‌ها کار می‌کنید یا می‌خواهید کار کنید: خریدار، تأمین‌کننده، فورواردر، ترخیص‌کار، بانک و بازرس؛ از «سرنخ» تا «طرفِ فعال»."
        steps={["هر آشنایی تازه را با وضعیتِ «سرنخ» ثبت کنید و بگویید از کجا آشنا شدید.", "بعد از هر تماس یادداشت و «قدمِ بعد» بنویسید تا پیگیری گم نشود.", "پیش از معاملهٔ جدی غربالگری (تحریم و اعتبار) را ثبت کنید."]}
        tip="قیفِ بالا نشان می‌دهد چند سرنخ به مشتری تبدیل شده و کدام منبعِ آشنایی بهتر جواب داده است."
        lesson="l37-find-negotiate"
      />
      {fn && (
        <Section title="قیفِ «سرنخ ⇐ مشتری»" help="party_pipeline">
          <div className="tr-two">
            <div>
              {fn.stages.map((s: Rec) => (
                <div className="tr-bar-row" key={s.status}>
                  <button type="button" className="lbl" style={{ textAlign: "start" }} onClick={() => setF({ ...f, status: f.status === s.status ? "" : s.status })} title="فیلتر">{s.label}</button>
                  <div className="tr-bar"><span style={{ width: `${(s.count / maxC) * 100}%`, opacity: s.count ? 1 : 0.15 }} /></div>
                  <span className="u-num text-xs">{money(s.count, 0)}</span>
                </div>
              ))}
              {fn.conversion_pct != null && <Muted>نرخِ تبدیلِ کل: {money(fn.conversion_pct, 1)}٪</Muted>}
            </div>
            <div className="space-y-2 text-sm">
              {fn.sources.length > 0 && (
                <div>
                  <div className="mb-1 font-bold" style={{ color: "var(--text)" }}>کدام منبع بهتر جواب داده؟</div>
                  {fn.sources.map((s: Rec) => (<div key={s.source} className="flex justify-between"><span>{s.label}</span><span className="u-num" style={{ color: "var(--text-2)" }}>{money(s.active, 0)} از {money(s.total, 0)} ({s.conversion_pct != null ? `${money(s.conversion_pct, 0)}٪` : "—"})</span></div>))}
                </div>
              )}
              {fn.overdue_next_actions.length > 0 && (
                <div className="tr-note" data-tone="warn">
                  <b>قدم‌های بعدیِ گذشته:</b>
                  {fn.overdue_next_actions.slice(0, 5).map((a: Rec, i: number) => (<div key={i}>{a.party_name ?? a.party}: {a.next_action} <JDate v={a.next_action_on} rel /></div>))}
                </div>
              )}
            </div>
          </div>
        </Section>
      )}
      <Card>
        <div className="tr-filters">
          <Input placeholder="جست‌وجوی نام، شهر، تلفن …" value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} data-testid="parties-q" />
          <Select value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value })} aria-label="نوع"><option value="">همهٔ نوع‌ها</option>{(refs?.enums.party_kinds ?? []).map((o) => (<option key={String(o.value)} value={String(o.value)}>{o.label}</option>))}</Select>
          <Select value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })} aria-label="وضعیت"><option value="">همهٔ وضعیت‌ها</option>{(refs?.enums.party_statuses ?? []).map((o) => (<option key={String(o.value)} value={String(o.value)}>{o.label}</option>))}</Select>
          <Select value={f.screening} onChange={(e) => setF({ ...f, screening: e.target.value })} aria-label="غربالگری"><option value="">غربالگری: همه</option>{(refs?.enums.screening ?? []).map((o) => (<option key={String(o.value)} value={String(o.value)}>{o.label}</option>))}</Select>
          {canWrite && <div className="tr-fixed"><Button type="button" onClick={() => setCreate(true)} data-testid="new-party">+ طرفِ تازه</Button></div>}
        </div>
      </Card>
      <ErrorNote problem={list.error} />
      {rows.length === 0 && !list.loading && <Card><EmptyState icon="users" title="طرفی پیدا نشد" description="اولین خریدار یا تأمین‌کننده را ثبت کنید." /></Card>}
      {rows.length > 0 && (
        <Card padded={false}>
          <div className="overflow-x-auto">
            <table className="u-table" data-testid="parties-table">
              <thead><tr><th>نام</th><th>نوع</th><th>کشور</th><th>وضعیت</th><th>غربالگری</th><th>پرونده</th><th>امتیاز</th></tr></thead>
              <tbody>
                {rows.map((p) => (
                  <tr key={p.id} style={{ cursor: "pointer" }} onClick={() => setOpen(p.id)}>
                    <td><b>{p.display_name}</b></td>
                    <td>{refs?.enums.party_kinds?.find((o) => o.value === p.kind)?.label}</td>
                    <td>{p.country_name || "—"}</td>
                    <td><StatusBadge value={p.status} label={refs?.enums.party_statuses?.find((o) => o.value === p.status)?.label} /></td>
                    <td><StatusBadge value={p.screening_status} label={refs?.enums.screening?.find((o) => o.value === p.screening_status)?.label} /></td>
                    <td className="u-num">{money(p.deal_count, 0)}</td>
                    <td>{p.rating ? <Progress pct={p.rating * 20} /> : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
      {open && <PartyModal id={open} onClose={() => setOpen(null)} onChanged={() => list.reload()} />}
      {create && <PartyEdit row={null} onClose={() => setCreate(false)} onSaved={(r) => { setCreate(false); list.reload(); funnel.reload(); bump(); setOpen(r.id); }} />}
    </div>
  );
}
