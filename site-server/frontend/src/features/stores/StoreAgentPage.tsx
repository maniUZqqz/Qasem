/**
 * صفحهٔ قوانینِ ایجنتِ فروش (لحن، همیشه بگو، هرگز نگو، اجازهٔ تخفیف).
 * نمادهای اصلی: default StoreAgentPage().
 * وابسته به: components/AgentSettingsCard.tsx، features/stores/StoreLayout.tsx.
 * استفاده می‌شود در: App.tsx.
 */

import { Link } from "react-router-dom";

import AgentSettingsCard from "../../components/AgentSettingsCard";
import { useStore } from "./StoreLayout";

/**
 * قوانین ایجنت فروش — لحن، «همیشه بگو»، «هرگز نگو»، اجازه‌ی تخفیف؛ و زیرش پیوندِ «چتِ آزمایشی» تا اثرِ همین قوانین را بتوان امتحان کرد
 * (آن صفحه از منوی کناری برداشته شد و این‌جا و در سربرگِ فروشگاه به آن می‌رسند).
 */
export default function StoreAgentPage() {
  const { storeId } = useStore();
  return (
    <>
      <AgentSettingsCard storeId={storeId} />
      <p className="mt-4 text-sm" style={{ color: "var(--text-3)" }} data-testid="agent-try-chat">
        می‌خواهید اثرِ این قوانین را ببینید؟ ایجنت را در <Link to={`/stores/${storeId}/chat`} style={{ color: "var(--brand)" }}>چتِ آزمایشی</Link> امتحان کنید.
      </p>
    </>
  );
}
