/**
 * صفحهٔ قوانینِ ایجنتِ فروش (لحن، همیشه بگو، هرگز نگو، اجازهٔ تخفیف).
 * نمادهای اصلی: default StoreAgentPage().
 * وابسته به: components/AgentSettingsCard.tsx، features/stores/StoreLayout.tsx.
 * استفاده می‌شود در: App.tsx.
 */

import AgentSettingsCard from "../../components/AgentSettingsCard";
import { useStore } from "./StoreLayout";

/** قوانین ایجنت فروش — لحن، «همیشه بگو»، «هرگز نگو»، اجازه‌ی تخفیف. */
export default function StoreAgentPage() {
  return <AgentSettingsCard storeId={useStore().storeId} />;
}
