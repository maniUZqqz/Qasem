/**
 * «جواب‌های من»: ویرایشِ هر جملهٔ راهنمای تماس و آماده کردنِ جواب‌های بهتر با هوش مصنوعی (پیش از تماس).
 * نمادهای اصلی: default GuideEditor().
 * وابسته به: api/client.ts، components/ui.tsx، shared.ts.
 * استفاده می‌شود در: CallGuidePage.tsx.
 */

import { useCallback, useEffect, useState } from "react";

import { api, errorMessage } from "../../../api/client";
import { Badge, Button, Card, ErrorBox, Input, Spinner, TextArea } from "../../../components/ui";
import { AiState, Line, SECTION_TITLES, Sections } from "./shared";

type Book = { sections: Sections; can_edit: boolean; ai: AiState };

export default function GuideEditor({ storeId, products, initialProduct }: { storeId: string; products: { id: number; name: string }[]; initialProduct?: number }) {
  const base = `/stores/${storeId}/call-guide`;
  const [product, setProduct] = useState<number>(initialProduct ?? 0);
  const [book, setBook] = useState<Book | null>(null);
  const [error, setError] = useState("");
  const [open, setOpen] = useState("");
  const [text, setText] = useState("");
  const [note, setNote] = useState<{ id: string; warnings: string[] } | null>(null);
  const [custom, setCustom] = useState({ title: "", text: "" });
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const { data } = await api.get<Book>(`${base}/lines/`, { params: product ? { product } : {} });
      setBook(data);
      setError("");
    } catch (e) {
      setError(errorMessage(e));
    }
  }, [base, product]);

  useEffect(() => {
    void load();
  }, [load]);

  const waiting = book?.ai.state === "working" || book?.ai.state === "queued";
  useEffect(() => {
    if (!waiting) return;
    const t = window.setInterval(() => void load(), 5000);
    return () => window.clearInterval(t);
  }, [waiting, load]);

  const put = async (body: Record<string, unknown>) => {
    setBusy(true);
    try {
      const { data } = await api.put(`${base}/lines/`, body);
      setNote({ id: `${body.section}:${data.key}`, warnings: data.warnings ?? [] });
      setOpen("");
      await load();
      return true;
    } catch (e) {
      setError(errorMessage(e));
      return false;
    } finally {
      setBusy(false);
    }
  };

  const prepare = async () => {
    setBusy(true);
    try {
      await api.post(`${base}/prepare/`, product ? { product } : {});
      await load();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const target = (l: Line) => ({ section: l.section, key: l.key, product: l.custom ? undefined : product || undefined });

  return (
    <div className="space-y-3">
      <Card padded={false} className="p-3">
        <label className="block text-sm" style={{ color: "var(--text-2)" }}>
          جواب‌ها برای
          <select className="u-input mt-1" value={product} onChange={(e) => { setProduct(Number(e.target.value)); setOpen(""); setNote(null); }}>
            <option value={0}>همهٔ محصول‌ها</option>
            {products.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        </label>
        {book?.can_edit && (
          <div className="mt-3">
            <Button className="w-full sm:w-auto" variant="secondary" disabled={busy || waiting} onClick={() => void prepare()}>
              جواب‌های بهتر با هوش مصنوعی آماده کن
            </Button>
            <p className="mt-1.5 text-xs leading-6" style={{ color: "var(--text-3)" }}>
              پیش از تماس بزنید. فقط از دادهٔ فروشگاهِ شما استفاده می‌کند و متنی را که خودتان نوشته‌اید عوض نمی‌کند.
            </p>
            {book.ai.message && (
              <p className="mt-1 text-sm" role="status" style={{ color: book.ai.state === "failed" ? "var(--warn)" : "var(--ok)" }}>{book.ai.message}</p>
            )}
          </div>
        )}
      </Card>
      <ErrorBox message={error} />
      {!book && !error && <Spinner />}
      {book && (Object.keys(SECTION_TITLES) as (keyof Sections)[]).map((s) =>
        book.sections[s].length || s === "objection" ? (
          <Card key={s} padded={false} className="p-3">
            <h2 className="mb-2 text-base font-bold" style={{ color: "var(--text)" }}>{SECTION_TITLES[s]}</h2>
            <div className="space-y-2">
              {book.sections[s].map((l) => {
                const id = `${l.section}:${l.key}`;
                return (
                  <div key={id} className="rounded-xl p-3" style={{ background: "var(--surface-2)", opacity: l.hidden ? 0.55 : 1 }}>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <b className="text-sm" style={{ color: "var(--text)" }}>{l.title}</b>
                      <span className="flex items-center gap-1.5">
                        <Badge tone={l.source === "owner" ? "ok" : l.source === "ai" ? "info" : "neutral"}>
                          {l.source === "owner" ? "متنِ شما" : l.source === "ai" ? "هوش مصنوعی" : "آماده"}
                        </Badge>
                        {l.hidden && <Badge tone="warn">پنهان</Badge>}
                        {book.can_edit && open !== id && (
                          <Button size="sm" variant="ghost" onClick={() => { setOpen(id); setText(l.template); setNote(null); }}>ویرایش</Button>
                        )}
                      </span>
                    </div>
                    {open === id ? (
                      <div className="mt-2">
                        <TextArea rows={s === "benefit" ? 4 : 3} value={text} maxLength={600} aria-label={l.title} onChange={(e: React.ChangeEvent<HTMLTextAreaElement>) => setText(e.target.value)} />
                        <p className="mt-1 text-xs" style={{ color: "var(--text-3)" }}>
                          می‌توانید {"{مشتری}، {محصول}، {قیمت} و {فروشگاه}"} بنویسید تا خودش پر شود.
                        </p>
                        <div className="mt-2 flex flex-wrap gap-2">
                          <Button size="sm" disabled={busy || !text.trim()} onClick={() => void put({ ...target(l), text })}>ذخیره</Button>
                          {l.source === "owner" && (
                            <Button size="sm" variant="secondary" disabled={busy}
                              onClick={() => void put({ ...target(l), product: l.scope === "product" ? product : undefined, text: "" })}>
                              {l.custom ? "حذف" : "برگشت به متنِ آماده"}
                            </Button>
                          )}
                          <Button size="sm" variant="secondary" disabled={busy} onClick={() => void put({ ...target(l), hidden: !l.hidden })}>
                            {l.hidden ? "نشان بده" : "در تماس نشان نده"}
                          </Button>
                          <Button size="sm" variant="ghost" onClick={() => setOpen("")}>انصراف</Button>
                        </div>
                      </div>
                    ) : (
                      <p className="mt-1 whitespace-pre-line text-sm leading-7" style={{ color: "var(--text-2)" }}>{l.text || l.hint}</p>
                    )}
                    {(l.warnings.length > 0 || (note?.id === id && note.warnings.length > 0)) && (
                      <p className="mt-1 text-xs" style={{ color: "var(--warn)" }}>
                        دقت کنید: {(note?.id === id && note.warnings.length ? note.warnings : l.warnings).join("؛ ")}
                      </p>
                    )}
                  </div>
                );
              })}
            </div>
            {s === "objection" && book.can_edit && (
              <div className="mt-3 space-y-2">
                <b className="text-sm" style={{ color: "var(--text-2)" }}>حرفِ تازه‌ای که مشتری‌ها می‌زنند</b>
                <Input value={custom.title} maxLength={120} placeholder="مشتری چه می‌گوید؟" aria-label="مشتری چه می‌گوید؟" onChange={(e: React.ChangeEvent<HTMLInputElement>) => setCustom({ ...custom, title: e.target.value })} />
                <TextArea rows={2} value={custom.text} maxLength={600} placeholder="شما چه جواب می‌دهید؟" aria-label="شما چه جواب می‌دهید؟" onChange={(e: React.ChangeEvent<HTMLTextAreaElement>) => setCustom({ ...custom, text: e.target.value })} />
                <Button size="sm" disabled={busy || !custom.title.trim() || !custom.text.trim()}
                  onClick={() => void put({ section: "objection", ...custom }).then((ok) => ok && setCustom({ title: "", text: "" }))}>
                  اضافه کن
                </Button>
              </div>
            )}
          </Card>
        ) : null,
      )}
    </div>
  );
}
