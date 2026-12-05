/**
 * مسیرهای بخشِ «تجارت، واردات و صادرات» زیرِ `/stores/:id/trade/*`: قابِ `TradeLayout` و ۱۳ صفحه (هر کدام پشتِ
 * `PageGate` با کلیدِ رجیستریِ خودش، تا ادمین بتواند هر صفحه را خاموش کند).
 * نمادهای اصلی: default TradeRoutes().
 * وابسته به: features/panel/FlagsContext.tsx و صفحه‌های همین پوشه.
 * استفاده می‌شود در: App.tsx (با lazyPage تا بستهٔ تجارت فقط هنگامِ ورود به این بخش بار شود).
 */

import { Navigate, Route, Routes } from "react-router-dom";

import { PageGate } from "../panel/FlagsContext";
import CalcPage from "./CalcPage";
import CurrencyPage from "./CurrencyPage";
import DealPage from "./DealPage";
import DealsPage from "./DealsPage";
import FairsPage from "./FairsPage";
import HomePage from "./HomePage";
import CoursePage, { GlossaryPage, LessonPage, QuizPage } from "./LearnPage";
import MarketPage from "./MarketPage";
import PartiesPage from "./PartiesPage";
import PaymentsPage from "./PaymentsPage";
import ProductsPage from "./ProductsPage";
import ReportsPage from "./ReportsPage";
import RfqsPage, { RfqPage } from "./RfqsPage";
import ShipmentsPage from "./ShipmentsPage";
import TradeLayout from "./TradeLayout";

/** درختِ مسیرهای تجارت. مسیرِ ناشناخته به «نمای کلی» برمی‌گردد. */
export default function TradeRoutes() {
  return (
    <Routes>
      <Route element={<TradeLayout />}>
        <Route index element={<PageGate k="trade_home"><HomePage /></PageGate>} />
        <Route path="deals" element={<PageGate k="trade_deals"><DealsPage /></PageGate>} />
        <Route path="deals/:dealId" element={<PageGate k="trade_deals"><DealPage /></PageGate>} />
        <Route path="parties" element={<PageGate k="trade_parties"><PartiesPage /></PageGate>} />
        <Route path="fairs" element={<PageGate k="trade_fairs"><FairsPage /></PageGate>} />
        <Route path="rfqs" element={<PageGate k="trade_rfqs"><RfqsPage /></PageGate>} />
        <Route path="rfqs/:rid" element={<PageGate k="trade_rfqs"><RfqPage /></PageGate>} />
        <Route path="market" element={<PageGate k="trade_market"><MarketPage /></PageGate>} />
        <Route path="products" element={<PageGate k="trade_products"><ProductsPage /></PageGate>} />
        <Route path="calculators" element={<PageGate k="trade_calc"><CalcPage /></PageGate>} />
        <Route path="shipments" element={<PageGate k="trade_shipments"><ShipmentsPage /></PageGate>} />
        <Route path="payments" element={<PageGate k="trade_payments"><PaymentsPage /></PageGate>} />
        <Route path="currency" element={<PageGate k="trade_currency"><CurrencyPage /></PageGate>} />
        <Route path="reports" element={<PageGate k="trade_reports"><ReportsPage /></PageGate>} />
        <Route path="learn" element={<PageGate k="trade_learn"><CoursePage /></PageGate>} />
        <Route path="learn/lesson/:key" element={<PageGate k="trade_learn"><LessonPage /></PageGate>} />
        <Route path="learn/quiz/:module" element={<PageGate k="trade_learn"><QuizPage /></PageGate>} />
        <Route path="learn/glossary" element={<PageGate k="trade_learn"><GlossaryPage /></PageGate>} />
        <Route path="*" element={<Navigate to="" replace />} />
      </Route>
    </Routes>
  );
}
