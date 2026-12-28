/**
 * «راهنمای تماس»: وسطِ تماس نشان می‌دهد پشتِ خط کیست و با یک دکمه جوابِ آماده می‌دهد. گوش نمی‌دهد؛ فروشنده خودش دکمه می‌زند.
 * نمادهای اصلی: default CallGuidePage().
 * وابسته به: api/client.ts، components/ui.tsx، useCallDraft.ts، GuideEditor.tsx، GuideReport.tsx.
 * استفاده می‌شود در: App.tsx (/stores/:id/call-guide).
 */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useParams } from "react-router-dom";

import { api, errorMessage } from "../../../api/client";
import { Badge, Button, Card, ErrorBox, Input, Spinner, TextArea, fa, toman } from "../../../components/ui";
import GuideEditor from "./GuideEditor";
import GuideReport from "./GuideReport";
import { AiState, Line, SECTION_TITLES, Sections, when } from "./shared";
import { Draft, Outcome, hasContent, load, newDraft, save, useCallDraft } from "./useCallDraft";

type Live = {
  server_now: string;
  call: { uid: string; number: string; direction: string; started_at: string; name: string } | null;
  caller: null | {
    number: string;
    name: string;
    known: boolean;
    customer_id: number | null;
    prospect_id: number | null;
    prospect: null | { company: string; stage: string; last_outcome: string; notes: string };
    orders: { id: number; at: string; status: string; total: number; items: string[] }[];
    calls: { at: string; summary: string; notes: string; outcome: string; objections: string[] }[];
    promises: { text: string; at: string | null }[];
  };
  sections: Sections;
  product: { id: number; name: string } | null;
  products: { id: number; name: string }[];
  reminders: { label: string; text: string }[];
  ai: AiState;
  can_edit: boolean;
};

const OUTCOMES: { key: Outcome; label: string; color: string }[] = [
  { key: "sale", label: "فروش شد", color: "var(--ok)" },
  { key: "followup", label: "پیگیری", color: "var(--info)" },
  { key: "no", label: "نخرید", color: "var(--bad)" },
  { key: "noanswer", label: "جواب نداد", color: "var(--warn)" },
];
const TABS = [
  { key: "call", label: "تماس" },
  { key: "edit", label: "جواب‌های من" },
  { key: "report", label: "گزارش" },
] as const;

/** مبلغ و «تومان» در دو سطر نیفتند. */
const nb = (t: string) => t.replace(/([۰-۹]) (تومان|ریال)/g, "$1\u00a0$2");
const last10 = (n?: string) => (n ?? "").replace(/\D/g, "").slice(-10);

/** زمانِ سپری‌شده «۰۳:۲۵». */
function Timer({ from, to, offset }: { from: string; to?: string; offset: number }) {
  const [, tick] = useState(0);
  useEffect(() => {
    if (to) return;
    const t = window.setInterval(() => tick((n) => n + 1), 1000);
    return () => window.clearInterval(t);
  }, [to]);
  const end = to ? new Date(to).getTime() : Date.now() + offset;
  const s = Math.max(0, Math.floor((end - new Date(from).getTime()) / 1000));
  return (
    <span dir="ltr" className="u-num text-xl font-extrabold" style={{ color: to ? "var(--text-3)" : "var(--ok)" }}>
      {fa(`${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`)}
    </span>
  );
}

export default function CallGuidePage() {
  const { id = "" } = useParams<{ id: string }>();
  const base = `/stores/${id}/call-guide`;
  const [tab, setTab] = useState<(typeof TABS)[number]["key"]>("call");
  const { draft, draftRef, setDraft, update, pending, offline } = useCallDraft(id);
  const [live, setLive] = useState<Live | null>(() => load<Live | null>(`nm-call-live-${id}`, null));
  const [error, setError] = useState("");
  const [picked, setPicked] = useState<{ section: string; key: string } | null>(null);
  const [search, setSearch] = useState("");
  const [picker, setPicker] = useState(false);
  const [toast, setToast] = useState("");
  const [ended, setEnded] = useState(false);
  /** محصولِ انتخاب‌شده وقتی تماسی باز نیست (انتخابش تماس نمی‌سازد) */
  const [idleProduct, setIdleProduct] = useState<number>();
  const offset = useRef(0);
  const searchRef = useRef<HTMLInputElement>(null);
  const answerRef = useRef<HTMLDivElement>(null);
  const request = useRef(0);

  // ------------------------------------------------------------ بارگیری
  const draftKey = draft?.key;
  const productId = draft?.productId;
  const callUid = draft?.callUid;

  const reload = useCallback(async () => {
    const d = draftRef.current;
    const params: Record<string, string | number> = {};
    if (d) {
      if (d.callUid) params.call = d.callUid;
      if (d.customerId) params.customer = d.customerId;
      else if (d.prospectId) params.prospect = d.prospectId;
      else if (d.number) params.number = d.number;
      params.direction = d.direction ?? "in";
    }
    const product = d ? d.productId : idleProduct;
    if (product !== undefined) params.product = product;
    const mine = ++request.current;
    try {
      const { data } = await api.get<Live>(`${base}/live/`, { params });
      if (mine !== request.current) return;
      offset.current = new Date(data.server_now).getTime() - Date.now();
      setLive(data);
      save(`nm-call-live-${id}`, data);
      setError("");
      const cur = draftRef.current;
      if (cur && cur.key === d?.key && !cur.endedAt && data.caller) {
        const patch: Partial<Draft> = {};
        if (!cur.name && data.caller.name) patch.name = data.caller.name;
        if (!cur.number && data.caller.number) patch.number = data.caller.number;
        if (!cur.customerId && data.caller.customer_id) patch.customerId = data.caller.customer_id;
        if (cur.productId === undefined && data.product) patch.productId = data.product.id;
        if (Object.keys(patch).length) update(patch);
      }
    } catch (e) {
      if (mine === request.current) setError(errorMessage(e));
    }
  }, [base, id, draftRef, update, idleProduct]);

  useEffect(() => {
    if (tab === "call") void reload();
  }, [tab, draftKey, productId, callUid, reload]);

  // تا بارگیریِ موفق نشده (قطعی)، هر چند ثانیه دوباره
  useEffect(() => {
    if (!error) return;
    const t = window.setTimeout(() => void reload(), 6000);
    return () => window.clearTimeout(t);
  }, [error, reload]);

  // ------------------------------------------------------------ تماسِ تازه خودش صفحه را عوض می‌کند
  useEffect(() => {
    let stop = false;
    const poll = async () => {
      if (document.hidden) return;
      try {
        const { data } = await api.get<{ call: Live["call"] }>(`${base}/poll/`);
        if (stop) return;
        const call = data.call;
        const cur = draftRef.current;
        setEnded(!!cur?.callUid && !cur.endedAt && call?.uid !== cur.callUid);
        if (!call || call.uid === cur?.callUid) return;
        if (load<string[]>(`nm-call-seen-${id}`, []).includes(call.uid)) return;
        save(`nm-call-seen-${id}`, [...load<string[]>(`nm-call-seen-${id}`, []), call.uid].slice(-30));
        const same = cur && !cur.endedAt && !cur.callUid && (!cur.number || last10(cur.number) === last10(call.number));
        if (same) {
          update({ callUid: call.uid, number: call.number, direction: call.direction });
          return;
        }
        if (cur && hasContent(cur)) {
          if (!cur.endedAt) update({ endedAt: new Date().toISOString() });
          setToast("یادداشتِ تماسِ قبلی ذخیره شد.");
        }
        setDraft(newDraft({ callUid: call.uid, number: call.number, name: call.name || undefined, direction: call.direction, startedAt: call.started_at }));
        setPicked(null);
        setSearch("");
        setTab("call");
      } catch {
        /* قطعی: دورِ بعد */
      }
    };
    void poll();
    const t = window.setInterval(() => void poll(), 4000);
    return () => {
      stop = true;
      window.clearInterval(t);
    };
  }, [base, id, draftRef, setDraft, update]);

  useEffect(() => {
    if (!toast) return;
    const t = window.setTimeout(() => setToast(""), 4000);
    return () => window.clearTimeout(t);
  }, [toast]);

  // ------------------------------------------------------------ کارها
  const sections = live?.sections;
  const objections = sections?.objection ?? [];
  const all = useMemo(() => (sections ? Object.values(sections).flat() : []), [sections]);
  const current = all.find((l) => l.section === picked?.section && l.key === picked?.key) ?? sections?.opening[0];

  /** اگر تماسی باز نیست (یا قبلی تمام شده) یکی تازه می‌سازد. */
  const ensure = useCallback((): Draft => {
    const cur = draftRef.current;
    if (cur && !cur.endedAt) return cur;
    const d = newDraft({ productId: live?.product?.id });
    setDraft(d);
    return d;
  }, [draftRef, setDraft, live?.product?.id]);

  const tap = useCallback(
    (line: Line) => {
      setPicked({ section: line.section, key: line.key });
      setSearch("");
      if (line.section !== "objection") {
        answerRef.current?.scrollIntoView({ block: "nearest" });
        return;
      }
      const d = ensure();
      const row = { key: line.key, title: line.title, answer: line.text.slice(0, 500), at: new Date().toISOString() };
      update({ taps: [...d.taps.filter((t) => t.key !== line.key), row] });
    },
    [ensure, update],
  );

  useEffect(() => {
    if (tab !== "call") return;
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.key === "Escape") {
        setSearch("");
        setPicker(false);
        el.blur?.();
        return;
      }
      if (/^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName)) return;
      // با code تا روی صفحه‌کلیدِ فارسی هم کار کند
      const m = /^(?:Digit|Numpad)([1-9])$/.exec(e.code);
      if (m && objections[Number(m[1]) - 1]) {
        e.preventDefault();
        tap(objections[Number(m[1]) - 1]);
      } else if (e.code === "Slash") {
        e.preventDefault();
        searchRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [tab, objections, tap]);

  const finish = (outcome: Outcome) => {
    const d = ensure();
    update({ outcome, endedAt: d.endedAt ?? new Date().toISOString() });
    setEnded(false);
  };

  const fresh = () => {
    const cur = draftRef.current;
    if (cur && hasContent(cur) && !cur.endedAt) update({ endedAt: new Date().toISOString() });
    setDraft(null);
    setPicked(null);
    setSearch("");
    setEnded(false);
  };

  const start = (patch: Partial<Draft>) => {
    fresh();
    setDraft(newDraft(patch));
    setPicker(false);
  };

  // پس از «نتیجه»، همان دکمه‌ها برای اصلاح فعال می‌مانند
  const reopenOrFinish = (outcome: Outcome) => {
    if (draft?.endedAt) update({ outcome });
    else finish(outcome);
  };

  const needle = search.trim().replace(/ي/g, "ی").replace(/ك/g, "ک");
  const hits = needle ? all.filter((l) => `${l.title} ${l.text}`.includes(needle)) : [];
  const caller = draft ? live?.caller : null;
  const callerName = draft?.name || caller?.name || "";

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-xl font-extrabold" style={{ color: "var(--text)" }}>راهنمای تماس</h1>
        <div className="u-tabs flex gap-1">
          {TABS.map((t) => (
            <button key={t.key} type="button" className={`u-tab ${tab === t.key ? "active" : ""}`} style={tab === t.key ? { borderBottom: "2px solid var(--brand)" } : undefined} onClick={() => setTab(t.key)}>
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {(offline || (error && live)) && (
        <div className="mb-3 rounded-xl px-3 py-2 text-sm" style={{ background: "var(--warn-soft)", color: "var(--warn)" }} role="status">
          اتصال قطع است. ادامه بدهید؛ یادداشت‌ها روی همین دستگاه می‌ماند و بعد فرستاده می‌شود.
        </div>
      )}
      {toast && (
        <div className="mb-3 rounded-xl px-3 py-2 text-sm" style={{ background: "var(--ok-soft)", color: "var(--ok)" }} role="status">{toast}</div>
      )}

      {tab === "edit" && <GuideEditor storeId={id} products={live?.products ?? []} initialProduct={live?.product?.id} />}
      {tab === "report" && <GuideReport storeId={id} />}
      {tab === "call" && !live && (error ? <ErrorBox message={error} /> : <Spinner />)}

      {tab === "call" && live && current && (
        <>
          {/* ---------------- چه کسی پشتِ خط است */}
          <Card padded={false} className="mb-3 p-3">
            <div className="flex items-center justify-between gap-3">
              <div className="min-w-0">
                <div className="truncate text-lg font-extrabold" style={{ color: "var(--text)" }}>
                  {draft ? callerName || (draft.number ? <span dir="ltr">{fa(draft.number)}</span> : "تماسِ بی‌نام") : "تماسی باز نیست"}
                </div>
                <div className="truncate text-xs" style={{ color: "var(--text-3)" }}>
                  {!draft && "تماسِ گوشی خودش این‌جا می‌آید."}
                  {draft && (draft.callUid ? (draft.direction === "out" ? "تماسِ خروجی" : "تماسِ ورودی") : "تماسِ دستی")}
                  {draft?.number && callerName ? <> · <span dir="ltr">{fa(draft.number)}</span></> : null}
                  {draft && caller && !caller.known ? " · مشتریِ تازه" : ""}
                </div>
              </div>
              <div className="flex shrink-0 items-center gap-2">
                {draft && <Timer from={draft.startedAt} to={draft.endedAt} offset={offset.current} />}
                <Button size="sm" variant="secondary" onClick={() => setPicker((v) => !v)}>{draft ? "تماسِ دیگر" : "شروعِ تماس"}</Button>
              </div>
            </div>
            {ended && <div className="mt-2 text-sm font-bold" style={{ color: "var(--warn)" }}>تماس تمام شده؛ نتیجه را پایینِ صفحه بزنید.</div>}
            {caller && (caller.orders.length > 0 || caller.promises.length > 0 || caller.calls.length > 0 || caller.prospect) && <CallerCard caller={caller} />}
          </Card>

          {picker && <Picker base={base} onStart={start} onClose={() => setPicker(false)} />}

          <div className="grid gap-3 lg:grid-cols-[minmax(0,1fr)_minmax(0,22rem)]">
            <div className="min-w-0 space-y-3">
              <label className="flex items-center gap-2 text-sm" style={{ color: "var(--text-3)" }}>
                <span className="shrink-0">دربارهٔ</span>
                <select
                  className="u-input min-w-0 flex-1"
                  value={live.product?.id ?? 0}
                  onChange={(e) => {
                    const value = Number(e.target.value);
                    if (draft) update({ productId: value });
                    else setIdleProduct(value);
                    setPicked(null);
                  }}
                >
                  <option value={0}>محصولِ مشخصی نیست</option>
                  {live.products.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                </select>
              </label>

              {/* ---------------- جواب: همیشه جلوی چشم */}
              <div ref={answerRef} className="sticky top-14 z-20 lg:top-3">
                <div className="rounded-2xl p-4 shadow-lg" style={{ background: "var(--void-2)", border: "2px solid var(--brand)" }} aria-live="polite">
                  <div className="flex items-center justify-between gap-2 text-xs" style={{ color: "var(--text-3)" }}>
                    <span>{current.section === "objection" ? `مشتری: «${current.title}»` : current.section === "opening" ? `شما بگویید (${current.title})` : current.title}</span>
                    {current.source === "ai" && <Badge tone="info">پیشنهادِ هوش مصنوعی</Badge>}
                  </div>
                  <div className="mt-1.5 whitespace-pre-line text-xl font-bold leading-9" style={{ color: "var(--text)" }}>{nb(current.text) || "—"}</div>
                  {current.hint && <div className="mt-2 line-clamp-3 text-xs leading-6" style={{ color: "var(--warn)" }}>فقط برای شما: {current.hint}</div>}
                  {current.warnings.length > 0 && <div className="mt-1 text-xs" style={{ color: "var(--bad)" }}>دقت کنید: {current.warnings.join("؛ ")}</div>}
                </div>
              </div>

              <input className="u-input" ref={searchRef} value={search} onChange={(e: React.ChangeEvent<HTMLInputElement>) => setSearch(e.target.value)} placeholder="جست‌وجو در جواب‌ها… (کلیدِ /)" aria-label="جست‌وجو در جواب‌ها" />
              {needle ? (
                <div className="space-y-2">
                  {hits.length === 0 && <div className="text-sm" style={{ color: "var(--text-3)" }}>چیزی پیدا نشد.</div>}
                  {hits.map((l) => <LineButton key={l.section + l.key} line={l} onClick={() => tap(l)} />)}
                </div>
              ) : (
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-4">
                  {objections.map((l, i) => {
                    const used = draft?.taps.some((t) => t.key === l.key);
                    const active = current.section === "objection" && current.key === l.key;
                    return (
                      <button
                        key={l.key}
                        type="button"
                        onClick={() => tap(l)}
                        className="relative flex min-h-14 items-center justify-center rounded-2xl px-2 py-2 text-center text-[15px] font-bold leading-6 active:scale-95"
                        style={{
                          background: active ? "var(--brand-soft)" : "var(--surface-2)",
                          border: `1px solid ${active ? "var(--brand)" : "var(--line-strong)"}`,
                          color: "var(--text)",
                        }}
                      >
                        {i < 9 && <span className="absolute start-2 top-1 hidden text-[11px] lg:block" style={{ color: "var(--text-3)" }}>{fa(i + 1)}</span>}
                        {used && <span className="absolute end-2 top-1 text-xs" style={{ color: "var(--ok)" }} aria-label="گفته شد">✓</span>}
                        {l.title}
                      </button>
                    );
                  })}
                </div>
              )}

              <TextArea
                rows={3}
                value={draft?.notes ?? ""}
                placeholder="یادداشتِ این تماس…"
                aria-label="یادداشتِ این تماس"
                onChange={(e: React.ChangeEvent<HTMLTextAreaElement>) => {
                  if (!draftRef.current) ensure();
                  update({ notes: e.target.value });
                }}
              />
              <div>
                <div className="mb-1.5 text-sm font-bold" style={{ color: "var(--text-2)" }}>نتیجهٔ تماس</div>
                <div className="grid grid-cols-4 gap-2">
                  {OUTCOMES.map((o) => {
                    const on = draft?.outcome === o.key;
                    return (
                      <button key={o.key} type="button" onClick={() => reopenOrFinish(o.key)} aria-pressed={on} disabled={!draft}
                        className="min-h-14 rounded-2xl text-sm font-bold active:scale-95 disabled:opacity-40"
                        style={{ border: `2px solid ${o.color}`, color: on ? "var(--void)" : o.color, background: on ? o.color : "transparent" }}>
                        {o.label}
                      </button>
                    );
                  })}
                </div>
                {draft?.endedAt && (
                  <div className="mt-2 flex items-center justify-between gap-2 text-sm" style={{ color: "var(--text-3)" }}>
                    <span>{pending ? "روی همین دستگاه نگه داشته شد؛ در حالِ فرستادن…" : "ذخیره شد."}</span>
                    <Button size="sm" onClick={fresh}>تماسِ بعدی</Button>
                  </div>
                )}
              </div>
            </div>

            {/* ---------------- متنِ همراه */}
            <div className="min-w-0 space-y-2">
              {(["opening", "question", "benefit", "closing", "next"] as const).map((s) =>
                live.sections[s].length ? (
                  <details key={s} className="u-card p-3" open={s !== "next"}>
                    <summary className="cursor-pointer text-sm font-bold" style={{ color: "var(--text-2)" }}>{SECTION_TITLES[s]}</summary>
                    <div className="mt-2 space-y-1.5">
                      {live.sections[s].map((l) => <LineButton key={l.key} line={l} compact onClick={() => tap(l)} />)}
                    </div>
                  </details>
                ) : null,
              )}
              {live.reminders.length > 0 && (
                <details className="u-card p-3">
                  <summary className="cursor-pointer text-sm font-bold" style={{ color: "var(--text-2)" }}>یادتان باشد</summary>
                  {live.reminders.map((r) => (
                    <p key={r.label} className="mt-2 whitespace-pre-line text-sm leading-7" style={{ color: "var(--text-2)" }}><b>{r.label}:</b> {r.text}</p>
                  ))}
                </details>
              )}
              <p className="px-1 text-xs leading-6" style={{ color: "var(--text-3)" }}>
                این صفحه صدای تماس را نمی‌شنود؛ هر چه مشتری گفت، دکمه‌اش را بزنید. روی رایانه کلیدهای ۱ تا ۹ همان دکمه‌ها هستند.
              </p>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

/** یک جمله؛ زدنش آن را بزرگ در کادرِ جواب می‌آورد. */
function LineButton({ line, onClick, compact }: { line: Line; onClick: () => void; compact?: boolean }) {
  return (
    <button type="button" onClick={onClick} className="block w-full rounded-xl px-3 py-2.5 text-start text-sm leading-7"
      style={{ background: "var(--surface-2)", color: "var(--text)" }}>
      {!compact && <b className="block">{line.title}</b>}
      <span className="whitespace-pre-line">{nb(line.text) || line.hint}</span>
    </button>
  );
}

/** کارتِ سابقهٔ مشتری: مهم‌ترین چیز بیرون، بقیه با یک لمس. */
function CallerCard({ caller }: { caller: NonNullable<Live["caller"]> }) {
  const order = caller.orders[0];
  const promise = caller.promises[0];
  return (
    <details className="mt-2 text-sm leading-7" style={{ color: "var(--text-2)" }}>
      <summary className="cursor-pointer list-none">
        {order && <div className="truncate">آخرین سفارش: {order.items.map(fa).join("، ") || "—"} <span style={{ color: "var(--text-3)" }}>({order.status})</span></div>}
        {promise && <div className="truncate" style={{ color: "var(--warn)" }}>قولِ قبلی: {promise.text}</div>}
        <div className="text-xs font-bold" style={{ color: "var(--brand-strong)" }}>دیدنِ سابقه ▾</div>
      </summary>
      {caller.prospect && (
        <div className="mt-2">
          <b>سرنخِ فروش:</b> {caller.prospect.company} — {caller.prospect.stage}
          {caller.prospect.last_outcome && <div>آخرین نتیجه: {caller.prospect.last_outcome}</div>}
          {caller.prospect.notes && <div className="whitespace-pre-line">{caller.prospect.notes}</div>}
        </div>
      )}
      {caller.orders.map((o) => (
        <div key={o.id} className="mt-2">
          <b>سفارش</b> {when(o.at)} — {o.status}، {toman(o.total)}
          <div>{o.items.map(fa).join("، ")}</div>
        </div>
      ))}
      {caller.calls.map((c, i) => (
        <div key={i} className="mt-2">
          <b>تماس</b> {when(c.at)} {c.outcome && `— ${c.outcome}`}
          {c.summary && <div>{c.summary}</div>}
          {c.notes && <div className="whitespace-pre-line">{c.notes}</div>}
          {c.objections.length > 0 && <div style={{ color: "var(--text-3)" }}>گفت: {c.objections.join("، ")}</div>}
        </div>
      ))}
      {caller.promises.length > 0 && (
        <div className="mt-2">
          <b>قول‌هایی که در تماس‌های قبلی داده شد</b>
          {caller.promises.map((p, i) => <div key={i}>• {p.text}</div>)}
        </div>
      )}
    </details>
  );
}

/** شروعِ دستی: جست‌وجوی مشتری، یا شماره، یا بی‌نام. */
function Picker({ base, onStart, onClose }: { base: string; onStart: (p: Partial<Draft>) => void; onClose: () => void }) {
  const [q, setQ] = useState("");
  const [rows, setRows] = useState<{ kind: string; id: number; name: string; phone: string }[]>([]);
  useEffect(() => {
    let stop = false;
    const t = window.setTimeout(() => {
      api.get(`${base}/contacts/`, { params: { q } }).then(({ data }) => !stop && setRows(data.results)).catch(() => !stop && setRows([]));
    }, 250);
    return () => {
      stop = true;
      window.clearTimeout(t);
    };
  }, [base, q]);
  const digits = q.replace(/[۰-۹]/g, (d) => String("۰۱۲۳۴۵۶۷۸۹".indexOf(d))).replace(/[\s-]/g, "");
  const isNumber = /^\+?\d{7,15}$/.test(digits);
  return (
    <Card padded={false} className="mb-3 p-3">
      <Input autoFocus value={q} onChange={(e: React.ChangeEvent<HTMLInputElement>) => setQ(e.target.value)} placeholder="نامِ مشتری یا شماره" aria-label="نامِ مشتری یا شماره" />
      <div className="mt-2 max-h-64 space-y-1.5 overflow-y-auto">
        {isNumber && <Button className="w-full" onClick={() => onStart({ number: digits, direction: "out" })}>تماس با همین شماره: {fa(digits)}</Button>}
        {rows.map((r) => (
          <button key={r.kind + r.id} type="button" className="flex w-full items-center justify-between gap-2 rounded-xl px-3 py-3 text-sm"
            style={{ background: "var(--surface-2)", color: "var(--text)" }}
            onClick={() => onStart({ name: r.name, number: r.phone || undefined, direction: "out", ...(r.kind === "customer" ? { customerId: r.id } : { prospectId: r.id }) })}>
            <span className="truncate font-bold">{r.name}</span>
            <span dir="ltr" style={{ color: "var(--text-3)" }}>{fa(r.phone)}</span>
          </button>
        ))}
      </div>
      <div className="mt-2 flex justify-between gap-2">
        <Button size="sm" variant="secondary" onClick={() => onStart({})}>شروع بدونِ نام</Button>
        <Button size="sm" variant="ghost" onClick={onClose}>بستن</Button>
      </div>
    </Card>
  );
}
