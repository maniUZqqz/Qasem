/**
 * کارتِ نتیجهٔ ویرایش با نشانِ «چه کسی جواب داد» و گام‌ها.
 * نمادهای اصلی: smartChipText()، SmartChip()، stepsOf()، default ResultCard().
 * وابسته به: components/ui.tsx، features/content/photo/api.ts،
 * features/content/photo/CompareSlider.tsx، features/content/photo/StepList.tsx.
 * استفاده می‌شود در: features/content/photo/ModePanels.tsx،
 * features/content/photo/PhotoEditorPage.tsx.
 */

import { useEffect, useState } from "react";

import { Alert, Badge, Button, Spinner, fa } from "../../../components/ui";
import type { Asset, Edit, Kit, Operation, SmartInfo, Tool } from "./api";
import CompareSlider from "./CompareSlider";
import StepList from "./StepList";

/** متنِ نشانِ «چه کسی جواب داد»: «پاسخ از: متیس (gpt-4o-mini)» · «پاسخ از: لوکال (qwen3-vl:30b)» · «بدون هوش مصنوعی — …» */
export function smartChipText(s: SmartInfo): string {
  if (s.fallback) return s.label || "بدون هوش مصنوعی — نور و رنگِ خودکارِ سبک";
  return `پاسخ از: ${s.label || (s.via === "metis" ? "متیس" : "لوکال")}`;
}

/** نشانِ کوچکِ «پاسخ از: …» برای نتیجهٔ «ویرایش با دستور»؛ مسیرِ پشتیبان زرد/آبی، بی هوش مصنوعی هشداری است. */
export function SmartChip({ smart }: { smart?: SmartInfo | null }) {
  if (!smart || smart.pending) return null;
  const tone = smart.fallback ? "warn" : smart.fell_back ? "info" : "ok";
  return (
    <span title={smart.reason || undefined} data-testid="smart-chip" data-via={smart.via || "none"} data-path={smart.path}>
      <Badge tone={tone}>{smartChipText(smart)}</Badge>
    </span>
  );
}

/** کارهای یک نسخه برای ویرایش‌شدن: «بهبودِ خودکار» و «ویرایشِ هوشمند» به همان گام‌هایی باز می‌شوند که کیت واقعاً به کار برد. */
export function stepsOf(edit: Edit): Operation[] {
  const out: Operation[] = [];
  const chosen = edit.chosen ?? [];
  for (const o of edit.operations) {
    if ((o.tool === "kit_auto" || o.tool === "kit_smart") && chosen.length) {
      if (!out.some((s) => s.group)) out.push(...chosen.map((c) => ({ ...c, on: true })));
      continue;
    }
    out.push({ tool: o.tool, params: o.params, on: true, title: o.title, where: o.where, reason: o.reason });
  }
  return out;
}

/** نتیجهٔ آخرِ یک عکس: قبل/بعد، «آنچه انجام شد» با دلیل، و ساختنِ دوباره با مراحلِ خاموش/روشن‌شده. */
export default function ResultCard({
  asset,
  edit,
  tools,
  kit,
  nodeOn,
  busy,
  onRerender,
  onOpenManual,
  aiNotes = false,
  children,
}: {
  asset: Asset;
  edit: Edit;
  tools: Record<string, Tool>;
  kit: Kit;
  nodeOn: boolean;
  busy: boolean;
  onRerender: (steps: Operation[], recipe: string) => void;
  /** ادامه در حالتِ دستی: همین مراحل به‌صورتِ لغزنده و لایه باز می‌شوند */
  onOpenManual?: (steps: Operation[]) => void;
  aiNotes?: boolean;
  children?: React.ReactNode;
}) {
  const [steps, setSteps] = useState<Operation[]>(() => stepsOf(edit));
  const [dirty, setDirty] = useState(false);
  useEffect(() => {
    setSteps(stepsOf(edit));
    setDirty(false);
  }, [edit.id, edit.state, (edit.chosen ?? []).length]);

  const notes = edit.kit?.notes;
  const noteText = Array.isArray(notes) ? notes.join(" ") : notes;
  // «ویرایش با دستور» روی سرورِ سایت: کارها به develop بازنویسی شده‌اند، پس دستور از ثبتِ هوش مصنوعی می‌آید
  const smart = edit.smart && !edit.smart.pending ? edit.smart : null;
  const goal = (edit.operations.find((o) => o.tool === "kit_smart")?.params.goal as string | undefined) || edit.smart?.goal;
  const smartLine = !smart
    ? null
    : smart.fallback
      ? smart.path === "node"
        ? "مدلِ بینا روی سرورِ پردازش در دسترس نبود؛ همان بهبودِ خودکارِ کیت اعمال شد."
        : "هوشِ مصنوعی در دسترس نبود؛ فقط نور و رنگِ خودکارِ سبک اعمال شد و دستورِ شما اجرا نشد — کمی بعد دوباره امتحان کنید."
      : smart.path === "site"
        ? "هوشِ مصنوعیِ بینا عکس را دید و لغزنده‌ها را تنظیم کرد؛ نتیجه روی سرورِ سایت ساخته شد."
        : "هوش مصنوعیِ بینا عکس را دید و این مراحل را انتخاب کرد.";

  return (
    <div className="mt-4" data-testid="result-card" data-edit={edit.id}>
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <span className="text-sm font-bold" style={{ color: "var(--text)" }}>نسخهٔ {fa(edit.number)} — {edit.recipe_title}</span>
        <Badge tone={edit.state === "READY" ? "ok" : edit.state === "FAILED" ? "bad" : "info"}>{edit.state_label}</Badge>
        {edit.size && <Badge tone="neutral">{fa(edit.size[0])}×{fa(edit.size[1])}</Badge>}
        {edit.node && <Badge tone="neutral">روی {edit.node}</Badge>}
        {edit.state === "READY" && <SmartChip smart={edit.smart} />}
      </div>
      {goal && <p className="mb-2 text-sm" style={{ color: "var(--text-2)" }}>دستور: «{goal}»</p>}

      {edit.active && (
        <div className="flex items-center gap-2 text-sm" style={{ color: "var(--warn)" }}>
          <Spinner size={16} /> {edit.message}
        </div>
      )}
      {edit.state === "FAILED" && <Alert tone="bad">{edit.error}</Alert>}

      {edit.state === "READY" && edit.urls.preview && (
        <>
          <CompareSlider before={asset.preview} after={edit.urls.preview} beforeSize={[asset.width, asset.height]} afterSize={edit.size} />
          {(aiNotes || smart?.fallback || smart?.fell_back) && (
            <div className="mt-3 ai-note" data-testid="ai-note">
              {smartLine ??
                (edit.kit?.usedAi === true
                  ? "هوش مصنوعیِ بینا عکس را دید و این مراحل را انتخاب کرد."
                  : edit.kit?.usedAi === false
                    ? "مدلِ بینا روی سرورِ پردازش در دسترس نبود؛ همان بهبودِ خودکارِ کیت اعمال شد."
                    : null)}
              {smart?.notes ? <div data-testid="smart-notes">«{smart.notes}»</div> : noteText ? <div>{noteText}</div> : null}
              {smart?.fallback && smart.reason ? (
                <div style={{ color: "var(--warn)" }} data-testid="smart-reason">چرا: {smart.reason}</div>
              ) : null}
              {smart && !smart.fallback && smart.fell_back ? (
                <div style={{ color: "var(--text-3)" }} data-testid="smart-reason">
                  مسیرِ اولِ هوش مصنوعی جواب نداد و پشتیبان جواب داد{smart.reason ? ` — ${smart.reason}` : ""}.
                </div>
              ) : null}
              {edit.kit?.error ? <div style={{ color: "var(--warn)" }}>{String(edit.kit.error)}</div> : null}
            </div>
          )}
          {edit.server_notes.length > 0 && (
            <p className="mt-2 text-xs" style={{ color: "var(--text-3)" }}>{edit.server_notes.join(" · ")}</p>
          )}
          <div className="mt-4">
            <div className="mb-2 text-sm font-bold" style={{ color: "var(--text)" }}>
              آنچه انجام شد — هر مرحله را خاموش یا اصلاح کنید و دوباره بسازید
            </div>
            <StepList
              steps={steps} onChange={(s) => { setSteps(s); setDirty(true); }} tools={tools} kit={kit} nodeOn={nodeOn}
              testId="result-steps"
            />
            <div className="mt-3 flex flex-wrap gap-2">
              <Button
                onClick={() => onRerender(steps, edit.recipe || "manual")}
                disabled={busy || steps.filter((s) => s.on !== false).length === 0}
                data-testid="rerender"
              >
                {dirty ? "ساختنِ دوباره با این تغییرها" : "ساختنِ دوباره"}
              </Button>
              {edit.urls.result && <a href={edit.urls.result} download><Button variant="secondary">دانلود</Button></a>}
              {onOpenManual && (
                <Button variant="ghost" onClick={() => onOpenManual(steps.filter((s) => s.on !== false))} data-testid="open-manual">
                  ادامه در حالتِ دستی (لایه‌ها و لغزنده‌ها)
                </Button>
              )}
            </div>
            {!nodeOn && steps.some((s) => s.on !== false && (s.where ?? tools[s.tool]?.where) === "node") && (
              <p className="mt-2 text-xs" style={{ color: "var(--warn)" }}>
                چند مرحله به سرورِ پردازش نیاز دارد و الان خاموش است؛ نسخه در صف می‌ماند. برای نتیجهٔ همین حالا تیکِ آن‌ها را بردارید.
              </p>
            )}
          </div>
        </>
      )}
      {children}
    </div>
  );
}
