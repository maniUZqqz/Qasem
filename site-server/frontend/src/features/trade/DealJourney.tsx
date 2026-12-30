/**
 * تبِ «مسیر» در صفحهٔ پرونده — جادوگرِ مرحله‌به‌مرحله برای تازه‌کار: بالا «قدمِ بعدی و چرایش»، زیرش نوارِ مرحله‌ها،
 * و برای مرحلهٔ انتخاب‌شده: توضیحِ «چیست و چرا»، کارها (تیک‌خوردنی)، سندهای لازم (وضعیت، شماره، آپلود، دانلود)
 * و کنش‌ها (تکمیل، مسدود/رفع، ردکردنِ اختیاری، بازگشایی) با نمایشِ موانعِ تکمیل.
 * نمادهای اصلی: default DealJourney()، DocRow()، DocModal().
 * وابسته به: features/trade/{api,context,forms,ui,format,dates}.
 * استفاده می‌شود در: DealPage.tsx.
 * API: POST deals/<id>/stages/<key>/<action>/، tasks/، documents/ (multipart)، documents/<id>/download/.
 */

import { useEffect, useMemo, useRef, useState } from "react";

import FilePick from "../../components/FilePick";
import { Alert, Badge, Button, Card, Input, Select } from "../../components/ui";
import { del, downloadFile, openFile, patch, post, problemOf, tradePath, type Problem, type Rec } from "./api";
import { useRefs, useTrade } from "./context";
import { RecordModal, type FieldSpec } from "./forms";
import { money } from "./format";
import { ConfirmButton, ErrorNote, HelpBtn, JDate, Muted, StatusBadge, useHelpItem } from "./ui";

/** فیلدهای ویرایشِ یک سند. */
function docFields(statuses: { value: string | number; label: string }[]): FieldSpec[] {
  return [
    { key: "title", label: "عنوان", span: 2 },
    { key: "status", label: "وضعیت", type: "select", options: statuses },
    { key: "number", label: "شماره", ltr: true },
    { key: "issued_on", label: "تاریخِ صدور", type: "date" },
    { key: "expires_on", label: "تاریخِ انقضا", type: "date", hint: "پیش از انقضا هشدار می‌گیرید." },
    { key: "note", label: "یادداشت", type: "textarea", span: 2 },
  ];
}

/** پنجرهٔ ویرایشِ سند با انتخابِ فایل (اختیاری). */
export function DocModal({ deal, doc, onClose, onSaved, stageKey }: { deal: Rec; doc: Rec | null; onClose: () => void; onSaved: () => void; stageKey?: string }) {
  const { storeId } = useTrade();
  const refs = useRefs();
  const [file, setFile] = useState<File | null>(null);
  const api = `${tradePath(storeId)}/deals/${deal.id}/documents/`;
  const fields = docFields(refs?.enums.doc_statuses ?? []);
  return (
    <RecordModal
      title={doc ? `سند: ${doc.kind_title || doc.title}` : "سندِ تازه"}
      fields={doc ? fields : [{ key: "kind", label: "نوعِ سند", type: "select", options: (refs?.docTypes ?? []).map((t) => ({ value: t.code, label: t.fa })), required: true, span: 2 }, ...fields]}
      row={doc}
      seed={doc ? undefined : { status: "received" }}
      extra={
        <div>
          <div className="mb-1 text-sm font-medium" style={{ color: "var(--text-2)" }}>فایل (PDF، تصویر یا اسناد؛ حداکثر طبقِ محدودیتِ سرور)</div>
          <FilePick data-testid="doc-file" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          {doc?.has_file && !file && <Muted> — فایلِ فعلی: {doc.original_name} (با انتخابِ فایلِ تازه جایگزین می‌شود)</Muted>}
        </div>
      }
      save={async (body) => {
        const fd = new FormData();
        for (const [k, v] of Object.entries(body)) if (v !== null && v !== undefined && v !== "") fd.append(k, String(v));
        if (!doc && stageKey) fd.append("stage_key", stageKey);
        if (file) {
          fd.append("file", file);
          if (!body.status || body.status === "missing" || body.status === "requested") fd.set("status", "received");
        }
        return doc ? patch<Rec>(`${api}${doc.id}/`, fd) : post<Rec>(api, fd);
      }}
      onClose={onClose}
      onSaved={() => {
        onSaved();
      }}
    />
  );
}

/** ردیفِ یک سند: عنوان، وضعیت (منوی سریع)، دکمه‌های آپلود/دانلود/ویرایش و راهنما. */
export function DocRow({ deal, doc, onChanged }: { deal: Rec; doc: Rec; onChanged: () => void }) {
  const { storeId, canWrite } = useTrade();
  const refs = useRefs();
  const [edit, setEdit] = useState(false);
  const [err, setErr] = useState<Problem | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const api = `${tradePath(storeId)}/deals/${deal.id}/documents/${doc.id}/`;
  // آپلودِ فایل برای این سند (PATCH چندبخشی)؛ وضعیتِ «ندارم/درخواست/ایراد» را به «دریافت شد» می‌برد
  const upload = async (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    if (["missing", "requested", "rejected"].includes(doc.status)) fd.append("status", "received");
    try {
      await patch(api, fd);
      onChanged();
    } catch (e) {
      setErr(problemOf(e));
    }
  };
  return (
    <div className="tr-row" data-doc={doc.kind}>
      <div className="grow">
        <div className="title">
          {doc.title || doc.kind_title} {doc.required ? <Badge tone="warn">الزامی</Badge> : <Muted>(اختیاری)</Muted>}
          {doc.help_key && <> <HelpBtn k={doc.help_key} /></>}
        </div>
        <div className="mt-1 flex flex-wrap items-center gap-2 text-xs" style={{ color: "var(--text-3)" }}>
          {doc.number && <span dir="ltr">№ {doc.number}</span>}
          {doc.expires_on && <span>انقضا: <JDate v={doc.expires_on} rel /></span>}
          {doc.has_file && (
            <button type="button" className="u-btn u-btn-ghost u-btn-sm" onClick={() => (doc.original_name?.toLowerCase().endsWith(".pdf") ? openFile(`${api}download/`, { inline: 1 }) : downloadFile(`${api}download/`, doc.original_name || "document"))}>
              {doc.original_name || "فایل"} ↓
            </button>
          )}
        </div>
        {err && <ErrorNote problem={err} />}
      </div>
      <StatusBadge value={doc.status} label={refs?.enums.doc_statuses?.find((o) => o.value === doc.status)?.label} />
      {canWrite && (
        <div className="flex flex-wrap items-center gap-1.5">
          <Select value={doc.status} style={{ width: 150 }} onChange={async (e) => { try { await patch(api, { status: e.target.value }); onChanged(); } catch (x) { setErr(problemOf(x)); } }} aria-label="وضعیتِ سند">
            {(refs?.enums.doc_statuses ?? []).map((o) => (<option key={String(o.value)} value={String(o.value)}>{o.label}</option>))}
          </Select>
          <input ref={input} type="file" hidden onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} data-testid="doc-upload" />
          <Button size="sm" variant="secondary" type="button" onClick={() => input.current?.click()}>آپلود</Button>
          <Button size="sm" variant="ghost" type="button" onClick={() => setEdit(true)}>ویرایش</Button>
          {!doc.required && !doc.key && <ConfirmButton onConfirm={async () => { await del(api); onChanged(); }}>حذف</ConfirmButton>}
        </div>
      )}
      {edit && <DocModal deal={deal} doc={doc} onClose={() => setEdit(false)} onSaved={() => { setEdit(false); onChanged(); }} />}
    </div>
  );
}

/** ردیفِ یک کار با چک‌باکس و راهنما. */
function TaskRow({ deal, task, onChanged }: { deal: Rec; task: Rec; onChanged: () => void }) {
  const { storeId, canWrite } = useTrade();
  const [busy, setBusy] = useState(false);
  // تیک بلافاصله (خوش‌بینانه) دیده می‌شود و با خطای سرور برمی‌گردد؛ با هر دادهٔ تازه از سرور هم‌گام می‌شود
  const [on, setOn] = useState(!!task.done);
  useEffect(() => setOn(!!task.done), [task.done]);
  const api = `${tradePath(storeId)}/deals/${deal.id}/tasks/${task.id}/`;
  return (
    <div className="tr-row" data-task={task.key}>
      <input
        type="checkbox"
        checked={on}
        disabled={!canWrite || busy}
        aria-label={`انجام شد: ${task.title}`}
        style={{ marginTop: 6, width: 18, height: 18 }}
        onChange={async (e) => {
          const next = e.target.checked;
          setOn(next);
          setBusy(true);
          try {
            await patch(api, { done: next });
            onChanged();
          } catch {
            setOn(!next);
          } finally {
            setBusy(false);
          }
        }}
      />
      <div className="grow">
        <div className={`title ${on ? "tr-done" : ""}`}>
          {task.title} {task.required ? <Badge tone="warn">الزامی</Badge> : <Muted>(اختیاری)</Muted>}
          {task.help_key && <> <HelpBtn k={task.help_key} /></>}
        </div>
        <Muted>
          مسئول: {task.who || "—"}
          {task.due_on && <> — مهلت: <JDate v={task.due_on} rel /></>}
          {on && task.done_by && <> — انجام‌دهنده: {task.done_by}</>}
        </Muted>
      </div>
    </div>
  );
}

/** تبِ «مسیر». `full` پاسخِ `deals/<id>/full/` و `reload` خواندنِ دوباره است. */
export default function DealJourney({ full, reload }: { full: Rec; reload: () => void }) {
  const { storeId, canWrite } = useTrade();
  const refs = useRefs();
  const deal: Rec = full.deal;
  const api = `${tradePath(storeId)}/deals/${deal.id}`;
  const stages: Rec[] = full.stages;
  const template: Rec[] = refs?.stages[deal.direction as "import" | "export"] ?? [];
  // قالبِ مرحله (کار و سندِ هر مرحله) با کلیدِ مرحله
  const tpl = (key: string) => template.find((t) => t.key === key);
  const current = stages.find((s) => s.key === deal.stage) ?? stages.find((s) => s.status === "active") ?? stages[0];
  const [selKey, setSelKey] = useState<string>(current?.key ?? "");
  useEffect(() => {
    if (!stages.some((s) => s.key === selKey)) setSelKey(current?.key ?? "");
  }, [stages, current?.key, selKey]);
  // با تکمیل/ردکردن/بازگشاییِ یک مرحله «مرحلهٔ جاری» عوض می‌شود؛ پنل هم باید به همان برود تا تازه‌کار «قدمِ بعد» را ببیند
  const lastCur = useRef(current?.key);
  useEffect(() => {
    if (current?.key && current.key !== lastCur.current) {
      lastCur.current = current.key;
      setSelKey(current.key);
    }
  }, [current?.key]);
  const sel = stages.find((s) => s.key === selKey) ?? current;
  const selTpl = sel ? tpl(sel.key) : undefined;
  const selIdx = stages.findIndex((s) => s.key === sel?.key);
  const help = useHelpItem(selTpl?.help);
  const curIdx = stages.findIndex((s) => s.key === current?.key);
  const nextStage = curIdx >= 0 ? stages[curIdx + 1] : undefined;
  const nextHelp = useHelpItem(nextStage ? tpl(nextStage.key)?.help : null);

  const tasks = (full.tasks as Rec[]).filter((t) => t.stage_key === sel?.key);
  const docs = (full.documents as Rec[]).filter((d) => d.stage_key === sel?.key);
  const isLast = selIdx === stages.length - 1;
  const comp: Rec[] = isLast ? full.compliance : [];
  const blockers: Rec = (full.blockers ?? {})[current?.key ?? ""] ?? { tasks: [], documents: [], compliance: [] };
  const leftN = (blockers.tasks?.length ?? 0) + (blockers.documents?.length ?? 0) + (blockers.compliance?.length ?? 0);

  const [problem, setProblem] = useState<Problem | null>(null);
  const [reason, setReason] = useState("");
  const [ask, setAsk] = useState<"block" | "skip" | null>(null);
  const [busy, setBusy] = useState(false);
  const [newTask, setNewTask] = useState("");
  const [docModal, setDocModal] = useState(false);

  // پس از هر تغییر: دادهٔ صفحه را دوباره می‌خواند و فهرست‌های کمکی را تازه می‌کند
  const done = async () => {
    reload();
  };
  // اجرای یک کنشِ مرحله (complete/block/unblock/skip/reopen) و نمایشِ موانع در صورتِ رد
  const act = async (action: string, body: Rec = {}) => {
    if (!sel) return;
    setBusy(true);
    setProblem(null);
    try {
      await post(`${api}/stages/${sel.key}/${action}/`, body);
      setAsk(null);
      setReason("");
      await done();
    } catch (e) {
      setProblem(problemOf(e));
    } finally {
      setBusy(false);
    }
  };
  // افزودنِ کارِ دلخواه به مرحلهٔ انتخاب‌شده
  const addTask = async () => {
    if (!newTask.trim() || !sel) return;
    try {
      await post(`${api}/tasks/`, { title: newTask.trim(), stage_key: sel.key, required: false });
      setNewTask("");
      await done();
    } catch (e) {
      setProblem(problemOf(e));
    }
  };

  const statusLabel = useMemo(() => (s: string) => refs?.enums.stage_statuses?.find((o) => o.value === s)?.label ?? s, [refs]);
  const isCurrent = sel?.key === current?.key;
  const open = deal.status === "open";

  if (!current) return <Muted>مرحله‌ای برای این پرونده نیست.</Muted>;

  return (
    <div className="space-y-4">
      {/* قدمِ بعدی */}
      <Card>
        <div className="flex items-start gap-3" data-testid="next-step">
          <span className="mt-1 grid h-9 w-9 flex-none place-items-center rounded-xl" style={{ background: "var(--brand-soft)", color: "var(--brand)" }}>➜</span>
          <div className="min-w-0 flex-1">
            <div className="text-xs" style={{ color: "var(--text-3)" }}>قدمِ بعدیِ شما</div>
            {!open ? (
              <div className="text-sm" style={{ color: "var(--text)" }}>پرونده «{refs?.enums.deal_statuses?.find((o) => o.value === deal.status)?.label ?? deal.status}» است؛ برای ادامه از بالای صفحه آن را دوباره باز کنید.</div>
            ) : (
              <>
                <div className="text-base font-extrabold" style={{ color: "var(--text)" }}>
                  مرحلهٔ «{current.title}»{current.status === "blocked" ? " (مسدود)" : ""}
                </div>
                <div className="mt-1 text-sm leading-7" style={{ color: "var(--text-2)" }}>
                  {current.status === "blocked" ? (
                    <>این مرحله مسدود است: {current.blocked_reason || "—"}. پس از رفعِ مانع «رفعِ انسداد» را بزنید.</>
                  ) : leftN === 0 ? (
                    <>همهٔ کارها و سندهای الزامیِ این مرحله انجام شده است. اگر درست است «تکمیلِ مرحله» را بزنید.</>
                  ) : (
                    <>
                      برای تمام‌شدنِ این مرحله {money(blockers.tasks?.length ?? 0, 0)} کارِ الزامی، {money(blockers.documents?.length ?? 0, 0)} سندِ الزامی{blockers.compliance?.length ? ` و ${money(blockers.compliance.length, 0)} بندِ انطباق` : ""} مانده است.
                      {blockers.tasks?.[0] && <> اولین کار: «{blockers.tasks[0].title}».</>}
                    </>
                  )}
                </div>
                {nextStage && nextHelp?.why_fa && (
                  <div className="mt-2 text-xs leading-6" style={{ color: "var(--text-3)" }}>
                    بعد از آن: <b>{nextStage.title}</b> — {String(nextHelp.why_fa).slice(0, 220)}
                  </div>
                )}
              </>
            )}
          </div>
        </div>
      </Card>

      {/* نوارِ مرحله‌ها */}
      <div className="tr-steps" data-testid="stage-steps">
        {stages.map((s, i) => (
          <button
            key={s.key}
            type="button"
            className="tr-step"
            data-status={s.status}
            data-selected={s.key === sel?.key}
            data-stage={s.key}
            onClick={() => { setSelKey(s.key); setProblem(null); setAsk(null); }}
            title={statusLabel(s.status)}
          >
            <span className="n">{s.status === "done" ? "✓" : money(i + 1, 0)}</span>
            <span>{s.title}</span>
          </button>
        ))}
      </div>

      {sel && (
        <Card>
          <div className="space-y-4" data-testid="stage-panel" data-stage={sel.key}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="flex items-center gap-2 text-lg font-extrabold" style={{ color: "var(--text)" }}>
                  {money(selIdx + 1, 0)}. {sel.title}
                  {selTpl?.help && <HelpBtn k={selTpl.help} />}
                </h2>
                <div className="mt-1 flex flex-wrap items-center gap-2 text-xs" style={{ color: "var(--text-3)" }}>
                  <StatusBadge value={sel.status} label={statusLabel(sel.status)} />
                  <span>مسئول: {sel.assignee || selTpl?.who || "—"}</span>
                  {sel.due_on && <span>مهلت: <JDate v={sel.due_on} rel /></span>}
                  {selTpl?.days ? <span>حدودِ {money(selTpl.days, 0)} روز</span> : null}
                  {selTpl?.optional && <Badge tone="neutral">اختیاری</Badge>}
                </div>
                {sel.status === "blocked" && <div className="mt-1 text-sm" style={{ color: "var(--bad)" }}>علتِ انسداد: {sel.blocked_reason}</div>}
              </div>
            </div>

            {help && (
              <div className="tr-note" data-tone="info">
                <b>این مرحله چیست؟</b> {help.what_fa}
                {help.why_fa && (<><br /><b>چرا مهم است؟</b> {help.why_fa}</>)}
                {help.tip_fa && (<><br /><b>نکته:</b> {help.tip_fa}</>)}
                {help.volatile && <div className="mt-1" style={{ color: "var(--warn)" }}>{help.volatile_note}</div>}
              </div>
            )}

            <div>
              <h3 className="mb-1 text-sm font-extrabold" style={{ color: "var(--text)" }}>چه باید کرد؟ ({money(tasks.filter((t) => t.done).length, 0)} از {money(tasks.length, 0)})</h3>
              {tasks.length === 0 && <Muted>برای این مرحله کاری ثبت نشده است.</Muted>}
              {tasks.map((t) => (<TaskRow key={t.id} deal={deal} task={t} onChanged={done} />))}
              {canWrite && (
                <div className="mt-2 flex gap-2">
                  <Input placeholder="کارِ دلخواهِ تازه (مثلاً «تماس با فورواردر»)" value={newTask} onChange={(e) => setNewTask(e.target.value)} onKeyDown={(e) => e.key === "Enter" && addTask()} />
                  <Button size="sm" variant="secondary" type="button" onClick={addTask} disabled={!newTask.trim()}>افزودن</Button>
                </div>
              )}
            </div>

            <div>
              <div className="mb-1 flex items-center justify-between">
                <h3 className="text-sm font-extrabold" style={{ color: "var(--text)" }}>سندهای این مرحله</h3>
                {canWrite && <Button size="sm" variant="ghost" type="button" onClick={() => setDocModal(true)}>+ سندِ دیگر</Button>}
              </div>
              {docs.length === 0 && <Muted>سندِ لازمی برای این مرحله ثبت نشده است.</Muted>}
              {docs.map((d) => (<DocRow key={d.id} deal={deal} doc={d} onChanged={done} />))}
            </div>

            {isLast && comp.length > 0 && (
              <div>
                <h3 className="mb-1 text-sm font-extrabold" style={{ color: "var(--text)" }}>بندهای انطباق (پیش از بستنِ پرونده باید تأیید شوند)</h3>
                {comp.map((c) => (
                  <div className="tr-row" key={c.id}>
                    <div className="grow">
                      <div className="title">{c.title} {c.required && <Badge tone="warn">الزامی</Badge>} {c.help_key && <HelpBtn k={c.help_key} />}</div>
                      <Muted>{c.authority}</Muted>
                    </div>
                    <StatusBadge value={c.status} label={refs?.enums.compliance_statuses?.find((o) => o.value === c.status)?.label} />
                  </div>
                ))}
                <Muted>برای ثبتِ وضعیتِ هر بند به تبِ «انطباق» بروید.</Muted>
              </div>
            )}

            <ErrorNote problem={problem} />
            {problem?.code === "requirements" && canWrite && (
              <div className="tr-note" data-tone="warn">
                می‌توانید با وجودِ این موانع هم مرحله را ببندید (مثلاً کاری را بیرون از برنامه انجام داده‌اید)؛ این کار با نامِ شما در تاریخچه می‌ماند.
                <div className="mt-2">
                  <ConfirmButton variant="secondary" question="با عبور از موانع تکمیل شود؟" onConfirm={() => act("complete", { force: true })}>تکمیل با عبور از موانع</ConfirmButton>
                </div>
              </div>
            )}

            {canWrite && (
              <div className="flex flex-wrap items-center gap-2 border-t pt-3" style={{ borderColor: "var(--line)" }}>
                {open && sel.status === "active" && isCurrent && (
                  <Button type="button" onClick={() => act("complete")} disabled={busy} data-testid="stage-complete">✓ تکمیلِ مرحله</Button>
                )}
                {open && sel.status === "blocked" && <Button type="button" variant="secondary" onClick={() => act("unblock")} disabled={busy}>رفعِ انسداد</Button>}
                {open && ["active", "pending"].includes(sel.status) && <Button type="button" variant="secondary" onClick={() => setAsk(ask === "block" ? null : "block")}>مسدود کردن</Button>}
                {open && selTpl?.optional && ["active", "pending"].includes(sel.status) && <Button type="button" variant="ghost" onClick={() => setAsk(ask === "skip" ? null : "skip")}>ردکردنِ این مرحله</Button>}
                {["done", "skipped"].includes(sel.status) && open && <ConfirmButton variant="secondary" question="مرحله دوباره باز شود؟" onConfirm={() => act("reopen")}>بازگشاییِ مرحله</ConfirmButton>}
                {ask && (
                  <span className="flex flex-wrap items-center gap-2">
                    <Input placeholder={ask === "block" ? "علتِ انسداد (الزامی)" : "چرا این مرحلهٔ اختیاری لازم نیست؟ (الزامی)"} value={reason} onChange={(e) => setReason(e.target.value)} style={{ minWidth: 260 }} data-testid="stage-reason" />
                    <Button size="sm" type="button" disabled={!reason.trim() || busy} onClick={() => act(ask, { reason: reason.trim() })}>ثبت</Button>
                  </span>
                )}
              </div>
            )}
            {!open && <Alert tone="warn" title="پرونده باز نیست">تا پرونده «باز» نشود مرحله‌ها تغییر نمی‌کنند.</Alert>}
          </div>
        </Card>
      )}
      {docModal && <DocModal deal={deal} doc={null} stageKey={sel?.key} onClose={() => setDocModal(false)} onSaved={() => { setDocModal(false); void done(); }} />}
    </div>
  );
}
