/**
 * «سلامتِ سرورِ پردازش» روی ردیفِ هر گره در صفحهٔ سرورهای پردازش (۱۴۰۵/۰۹/۲۹، سخت‌سازیِ تولید).
 *
 * داده از `health` ِ پاسخِ GET /compute/nodes/ می‌آید (backend/apps/compute/node_health.py؛ همه از heartbeat ِ خودِ عامل):
 * دما و مصرفِ کارتِ گرافیک، فضای خالیِ درایوِ سیستم (C:) و درایوِ داده، هشدارهای فارسی (خاموشیِ بیش از ۱۰ دقیقه، کمیِ فضای C:،
 * داغیِ کارت)، نوع‌هایی که عامل فعلاً روی این گره نمی‌گیرد (سرویس بالا نیامده / مدل در حالِ دانلود) و هشدارِ Ollama ِ بیرونی.
 * نمادهای اصلی: NodeHealth (پیش‌فرض)، NodeHealthData (نوعِ داده).
 * استفاده می‌شود در: features/tools/compute/index.tsx (ستونِ وضعیتِ جدولِ گره‌ها).
 */
import Icon from "../../../components/Icon";
import { fa } from "../../../components/ui";

/** هشدارِ فارسیِ یک گره (code: down / sys_disk / data_disk / gpu_hot) */
export type NodeAlert = { code: string; level: "bad" | "warn"; text: string };

/** خروجیِ node_health.health — هر عدد که عامل گزارش نکرده null است */
export type NodeHealthData = {
  gpu_temp_c: number | null;
  gpu_util_pct: number | null;
  vram_used_mb: number | null;
  vram_total_mb: number | null;
  disk_free_gb: number | null;
  disk_sys_free_gb: number | null;
  disk_sys_name: string;
  down_min: number | null;
  env_blocked: { kind: string; why: string; until: number }[];
  ollama_warn: string;
  alerts: NodeAlert[];
};

/** یک عدد با حداکثر یک رقمِ اعشار، رقمِ فارسی و ممیزِ فارسی «٫» (مثلِ هشدارهای سایت). ورودی: n؛ خروجی: متن. */
function num(n: number): string {
  return String(fa(Math.round(n * 10) / 10)).replace(".", "٫");
}

/**
 * نوارِ کوچکِ سلامت: یک خط برای عددها (هر کدام گزارش نشده باشد نمی‌آید) و زیرش هشدارها.
 * ورودی: health (ممکن است نباشد: سایتِ قدیمی)، stale (گره خاموش است ⇒ عددها کم‌رنگ، «آخرین گزارش»)؛ خروجی: JSX یا null.
 */
export default function NodeHealth({ health, stale }: { health?: NodeHealthData | null; stale: boolean }) {
  if (!health) return null;
  const chips: { key: string; label: string; title: string; tone?: string }[] = [];
  if (health.gpu_temp_c !== null) {
    chips.push({
      key: "temp",
      label: `دمای کارت ${num(health.gpu_temp_c)}°`,
      title: "دمای کارتِ گرافیک (درجهٔ سانتی‌گراد) از آخرین گزارشِ خودِ سرور",
      tone: health.gpu_temp_c >= 85 ? "var(--warn)" : undefined,
    });
  }
  if (health.gpu_util_pct !== null) {
    chips.push({ key: "util", label: `مصرفِ کارت ${num(health.gpu_util_pct)}٪`, title: "درصدِ مشغول بودنِ کارتِ گرافیک" });
  }
  if (health.disk_sys_free_gb !== null) {
    chips.push({
      key: "sys",
      label: `${health.disk_sys_name || "C:"} آزاد ${num(health.disk_sys_free_gb)} GB`,
      title: "فضای خالیِ درایوِ سیستمِ ویندوز (به‌روزرسانی‌ها و فایل‌های موقت این‌جا نوشته می‌شوند)",
      tone: health.alerts.some((a) => a.code === "sys_disk") ? "var(--warn)" : undefined,
    });
  }
  if (health.disk_free_gb !== null && (health.disk_sys_free_gb === null || Math.abs(health.disk_free_gb - health.disk_sys_free_gb) > 0.5)) {
    chips.push({ key: "data", label: `دادهٔ آزاد ${num(health.disk_free_gb)} GB`, title: "فضای خالیِ درایوی که مدل‌ها و کارها روی آن است" });
  }
  const notes = health.env_blocked ?? [];
  if (chips.length === 0 && health.alerts.length === 0 && notes.length === 0 && !health.ollama_warn) return null;
  return (
    <div className="mt-1.5 max-w-[260px] space-y-1 text-xs" data-testid="node-health">
      {chips.length > 0 && (
        <div className="flex flex-wrap gap-x-2 gap-y-0.5" style={{ color: "var(--text-3)", opacity: stale ? 0.55 : 1 }}>
          {chips.map((c) => (
            <span key={c.key} className="u-num" title={stale ? `${c.title} — آخرین گزارش` : c.title} style={c.tone ? { color: c.tone } : undefined}>
              {c.label}
            </span>
          ))}
        </div>
      )}
      {health.alerts.map((a) => (
        <div key={a.code} className="flex items-start gap-1" style={{ color: a.level === "bad" ? "var(--bad)" : "var(--warn)" }} data-testid={`node-alert-${a.code}`}>
          <Icon name="warn" size={12} />
          <span dir="rtl">{a.text}</span>
        </div>
      ))}
      {notes.map((b) => (
        <div key={b.kind} className="flex items-start gap-1" style={{ color: "var(--text-3)" }} title={b.kind}>
          <Icon name="warn" size={12} />
          <span dir="rtl">
            <span dir="ltr">{b.kind}</span>: {b.why || "فعلاً روی این سرور گرفته نمی‌شود"}
          </span>
        </div>
      ))}
      {health.ollama_warn && (
        <div className="flex items-start gap-1" style={{ color: "var(--warn)" }}>
          <Icon name="warn" size={12} />
          <span dir="rtl">{health.ollama_warn}</span>
        </div>
      )}
    </div>
  );
}
