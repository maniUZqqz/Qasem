/**
 * ریشهٔ پنل: مسیرهای react-router (همهٔ صفحه‌ها)، `AuthProvider`، `FlagsProvider` و گیتِ صفحه‌ها
 * (`PageGate`)؛ صفحه‌های سنگین با `lazyPage` تنبل بار می‌شوند.
 * نمادهای اصلی: default App().
 * وابسته به: components/Layout.tsx، components/lazyPage.tsx، components/VersionBadge.tsx،
 * features/changelog/ChangelogPage.tsx، features/auth/AuthContext.tsx و 91 فایل دیگر.
 * استفاده می‌شود در: main.tsx.
 */

import type { ReactNode } from "react";
import { BrowserRouter, Route, Routes, useLocation } from "react-router-dom";

import Layout from "./components/Layout";
import { lazyPage } from "./components/lazyPage";
import { PanelErrorBoundary, Reconnect } from "./components/ServiceGuard";
import VersionBadge from "./components/VersionBadge";
import ChangelogPage from "./features/changelog/ChangelogPage";
import { AuthProvider } from "./features/auth/AuthContext";
import ForgotPasswordPage from "./features/auth/ForgotPasswordPage";
import LoginPage from "./features/auth/LoginPage";
import ResetPasswordPage from "./features/auth/ResetPasswordPage";
import RegisterPage from "./features/auth/RegisterPage";
import AdminLayout from "./features/admin/AdminLayout";
import CrmPage from "./features/admin/CrmPage";
import MarketingReportPage from "./features/admin/MarketingReportPage";
import ProvidersPage from "./features/admin/ProvidersPage";
import RewardsPage from "./features/admin/RewardsPage";
import AnalyticsPage from "./features/analytics/AnalyticsPage";
import PlanPage from "./features/billing/PlanPage";
import InvoicePage from "./features/billing/InvoicePage";
import AccountPage from "./features/account/AccountPage";
import SupportPage from "./features/account/SupportPage";
import CalendarPage from "./features/campaigns/CalendarPage";
import CampaignListPage from "./features/campaigns/CampaignListPage";
import CampaignsLayout from "./features/campaigns/CampaignsLayout";
import PerformancePage from "./features/campaigns/PerformancePage";
import PublishQueuePage from "./features/campaigns/PublishQueuePage";
import ContentStudioPage from "./features/content/ContentStudioPage";
import ProductionQueuePage from "./features/content/ProductionQueuePage";
import VideoEditorPage from "./features/content/VideoEditorPage";
import MotionStudioPage from "./features/content/motion/MotionStudioPage";
import ThumbnailMakerPage from "./features/content/thumbs/ThumbnailMakerPage";
import IdeasPage from "./features/content/ideas/IdeasPage";
import BugReportButton from "./features/marketing/BugReportButton";
import MarketingPlanPage from "./features/marketing/MarketingPlanPage";
import TestGuidePage from "./features/marketing/TestGuidePage";
import MascotPage from "./features/content/mascot/MascotPage";
import BrandCharLayout from "./features/brandchar/BrandCharLayout";
import BrandCharOverview from "./features/brandchar/OverviewPage";
import BrandCharPersona from "./features/brandchar/PersonaPage";
import BrandCharStudio from "./features/brandchar/StudioPage";
import BrandCharScenes from "./features/brandchar/ScenesPage";
import BrandCharGallery from "./features/brandchar/GalleryPage";
import BrandCharExport from "./features/brandchar/ExportPage";
import MotionLibRoutes from "./features/tools/motionlib";
import PieceRegenPage from "./features/content/regen/PieceRegenPage";
import MultiAnglePage from "./features/content/multiangle/MultiAnglePage";
import GuidedShootPage from "./features/shoot/GuidedShootPage";
import ChatPage from "./features/customers/ChatPage";
import OrdersPage from "./features/customers/OrdersPage";
import OutreachPage from "./features/customers/OutreachPage";
import ReceiptsPage from "./features/customers/ReceiptsPage";
import SalesLayout from "./features/customers/SalesLayout";
import SalesOverviewPage from "./features/customers/SalesOverviewPage";
import TicketsPage from "./features/customers/TicketsPage";
import { FlagsProvider, PageGate } from "./features/panel/FlagsContext";
import NotFoundRoute, { LegacyRedirect } from "./features/panel/NotFoundPage";
import PageTitle from "./features/panel/PageTitle";
import { titleFor } from "./features/panel/tabTitle";
import ProductDetailsPage from "./features/products/ProductDetailsPage";
import ProductLayout from "./features/products/ProductLayout";
import {
  AdvancedTab,
  CaptionsTab,
  ImagesTab,
  IntelligenceTab,
  MarketTab,
  VideoTab,
} from "./features/products/tabs";
import DashboardPage from "./features/stores/DashboardPage";
import ApiKeysPage from "./features/stores/ApiKeysPage";
import CompetitorsPage from "./features/stores/CompetitorsPage";
import ConnectionsPage from "./features/stores/ConnectionsPage";
import InboxLayout from "./features/inbox/InboxLayout";
import InboxPage from "./features/inbox/InboxPage";
const Product3DPage = lazyPage(() => import("./features/content/product3d/Product3DPage"), "در حالِ بارگیریِ مدل سه‌بعدی…");
const ChannelsPage = lazyPage(() => import("./features/inbox/ChannelsPage"), "در حالِ بارگیریِ کانال‌ها…");
const InboxTeamPage = lazyPage(() => import("./features/inbox/TeamPage"), "در حالِ بارگیریِ تیم…");
const InboxBotPage = lazyPage(() => import("./features/inbox/BotPage"), "در حالِ بارگیریِ تنظیمات…");
const InboxCrmPage = lazyPage(() => import("./features/inbox/CrmPage"), "در حالِ بارگیریِ مشتریان…");
const InboxBroadcastsPage = lazyPage(() => import("./features/inbox/BroadcastsPage"), "در حالِ بارگیریِ ارسال گروهی…");
const InboxFollowUpsPage = lazyPage(() => import("./features/inbox/FollowUpsPage"), "در حالِ بارگیریِ پیگیری‌ها…");
const InboxDeveloperPage = lazyPage(() => import("./features/inbox/DeveloperPage"), "در حالِ بارگیریِ توسعه‌دهندگان…");
import OpportunitiesPage from "./features/stores/OpportunitiesPage";
import TrendsPage from "./features/stores/TrendsPage";
import StoreAgentPage from "./features/stores/StoreAgentPage";
import StoreBrandPage from "./features/stores/StoreBrandPage";
import StoreDataPage from "./features/stores/StoreDataPage";
import StoreVoicePage from "./features/stores/StoreVoicePage";
import ChannelIdentityPage from "./features/identity/ChannelIdentityPage";
import StoreVoiceClonePage from "./features/stores/StoreVoiceClonePage";
import AudioLayout from "./features/audio/AudioLayout";
import { AudioLibraryPage, AudioMusicPage, AudioSfxPage, AudioSpeechPage } from "./features/audio/AudioPages";
import { AudioRevoicePage } from "./features/audio/RevoicePage";
import PronunciationPage from "./features/audio/pronunciation/PronunciationPage";
import StoreLayout from "./features/stores/StoreLayout";
import StoreProductsPage from "./features/stores/StoreProductsPage";
import StoreTeamPage from "./features/stores/StoreTeamPage";
import GrowthRoutes from "./features/growth";
import ModelsPage from "./features/tools/compute/ModelsPage";
import ComputePage from "./features/tools/compute";
import ComputeQueuePage from "./features/tools/compute/queue";
import ComputeReportPage from "./features/tools/compute/report";
import AbTestsPage from "./features/marketing/ab/AbTestsPage";
import ComputeSelfTestPage from "./features/tools/compute/selftest";
import ComputeSchedulePage from "./features/tools/compute/rules";
import { ComputeFrame } from "./features/tools/compute/ComputeTabs";
import MobilePage from "./features/mobile/MobilePage";
import CallGuidePage from "./features/mobile/callguide/CallGuidePage";
import DomainPage from "./features/tools/domain";
import StudioRoutes from "./features/tools/studio";
import Up3dRoutes from "./features/tools/up3d";

// بخشِ «تجارت، واردات و صادرات»: بسته‌اش فقط هنگامِ ورود به /stores/:id/trade بار می‌شود
const TradeRoutes = lazyPage(() => import("./features/trade/routes"), "در حالِ بارگیریِ بخشِ تجارت…");
const EgressPage = lazyPage(() => import("./features/tools/egress"), "در حالِ بارگیریِ پراکسی و VPN…");
const ImageToCodePage = lazyPage(() => import("./features/tools/img2code/ImageToCodePage"), "در حالِ بارگیریِ «تصویر به کد»…");
const DesignRoutes = lazyPage(() => import("./features/design/routes"), "در حالِ بارگیریِ استودیوی طراحی…");
// ۱۴۰۵/۰۸/۲۳: ویرایشگرِ عکس (~۱ مگابایتِ کد) فقط وقتی صفحه‌اش باز شد بار می‌شود؛ ورودِ اولِ پنل و ویرایشگرِ ویدیو سبک‌تر می‌شود
const PhotoEditorPage = lazyPage(() => import("./features/content/photo/PhotoEditorPage"), "در حالِ بارگیریِ ویرایشگرِ عکس…");

/** عنوانِ تبِ مرورگر برای صفحه‌های بیرونِ قابِ پنل (ورود، ثبت‌نام، …)؛ صفحه‌های داخلِ قاب را `Layout` عنوان می‌دهد. */
const titled = (path: string, page: JSX.Element) => (
  <>
    <PageTitle title={titleFor(path)} />
    {page}
  </>
);

/**
 * هر صفحه پشت `PageGate` با کلیدِ خودش از `features/panel/registry.ts` است:
 * صفحه‌ای که ادمین خاموش کرده، به جای محتوا یک کارتِ «غیرفعال است» می‌بیند.
 * قاب‌هایی که زبانه دارند (فروشگاه، فروش، کمپین‌ها، محصول، ادمین) خودشان
 * گِیت نمی‌شوند — بچه‌هایشان می‌شوند — تا زبانه‌های روشن همچنان در دسترس
 * بمانند.
 */
/** مرزِ خطای دورِ همهٔ مسیرها که با عوض شدنِ نشانی پاک می‌شود. */
function RouteGuard({ children }: { children: ReactNode }) {
  return <PanelErrorBoundary path={useLocation().pathname}>{children}</PanelErrorBoundary>;
}

export default function App() {
  return (
    <BrowserRouter basename="/panel" future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <RouteGuard>
      <Reconnect>
      <AuthProvider>
        <FlagsProvider>
          <Routes>
            <Route path="/login" element={titled("/login", <LoginPage />)} />
            <Route path="/register" element={titled("/register", <RegisterPage />)} />
            <Route path="/forgot-password" element={titled("/forgot-password", <ForgotPasswordPage />)} />
            <Route path="/reset-password" element={titled("/reset-password", <ResetPasswordPage />)} />
            {/* «چه چیزی تازه است» — عمومی و بی‌قاب؛ نشانِ نسخه به این‌جا پیوند می‌دهد */}
            <Route path="/changelog" element={<ChangelogPage />} />
            {/* آدرس‌های قدیمی به جای جدیدشان می‌روند (جست‌وجو و هش حفظ می‌شود) — مقصد خودش چک می‌کند وارد شده‌ای یا نه */}
            <Route path="/stores/:id/settings" element={<LegacyRedirect to="/stores/:id/data" />} />
            <Route path="/tools/compute/models" element={<LegacyRedirect to="/tools/models" />} />
            {/* «امشب: روشن کردنِ سرورِ پردازش» دیگر صفحهٔ جدا نیست؛ زبانهٔ «برنامهٔ زمانی» در بخشِ سرورهای پردازش است */}
            <Route path="/tools/compute/tonight" element={<LegacyRedirect to="/tools/compute/schedule" />} />
            <Route element={<Layout />}>
              <Route path="/" element={<PageGate k="dashboard"><DashboardPage /></PageGate>} />

              {/* ابزارهای ادمین — سه اندپوینت فاز ۲۶ که تا حالا هیچ صفحه‌ای
                  نداشتند. `AdminLayout` غیرادمین را به داشبورد برمی‌گرداند. */}
              {/* ابزارهای یکپارچه (کارکنان): سایت‌ساز، ویدیوی سه‌بعدی، سرورهای پردازش */}
              {/* جذب مشتری (فقط کارکنان): کشف، لیدها، استخراجِ اطلاعاتِ تماس، پیام‌رسانی */}
              <Route path="/growth/*" element={<GrowthRoutes />} />
              <Route path="/tools/studio/*" element={<PageGate k="studio_builder"><StudioRoutes /></PageGate>} />
              <Route path="/tools/3d/*" element={<PageGate k="video3d"><Up3dRoutes /></PageGate>} />
              {/* بخشِ سرورهای پردازش: همه با «ComputeFrame» (نوارِ زبانه‌ها: سرورها، برنامهٔ زمانی، صف، آزمون، گزارش، مدل‌ها) */}
              <Route path="/tools/compute" element={<PageGate k="compute"><ComputeFrame><ComputePage /></ComputeFrame></PageGate>} />
              <Route path="/tools/compute/schedule" element={<PageGate k="compute_schedule"><ComputeFrame><ComputeSchedulePage /></ComputeFrame></PageGate>} />
              <Route path="/tools/compute/queue" element={<PageGate k="compute_queue"><ComputeFrame><ComputeQueuePage /></ComputeFrame></PageGate>} />
              <Route path="/tools/compute/selftest" element={<PageGate k="compute_selftest"><ComputeFrame><ComputeSelfTestPage /></ComputeFrame></PageGate>} />
              <Route path="/tools/compute/report" element={<PageGate k="compute_report"><ComputeFrame><ComputeReportPage /></ComputeFrame></PageGate>} />
              <Route path="/tools/ab" element={<PageGate k="marketing_ab"><AbTestsPage /></PageGate>} />
              <Route path="/tools/models" element={<PageGate k="compute_models"><ComputeFrame><ModelsPage /></ComputeFrame></PageGate>} />
              <Route path="/tools/egress" element={<PageGate k="egress"><EgressPage /></PageGate>} />
              <Route path="/tools/mobile" element={<PageGate k="mobile"><MobilePage /></PageGate>} />
              {/* دامنه و SSL (کارتِ ادمین): وضعیتِ IP/دامنه، انقضای گواهی، سنجشِ DNS */}
              <Route path="/tools/domain" element={<PageGate k="domain_ssl"><DomainPage /></PageGate>} />
              <Route path="/admin" element={<AdminLayout />}>
                <Route index element={<PageGate k="crm"><CrmPage /></PageGate>} />
                <Route path="marketing" element={<PageGate k="marketing_report"><MarketingReportPage /></PageGate>} />
                <Route path="rewards" element={<PageGate k="rewards"><RewardsPage /></PageGate>} />
                <Route path="providers" element={<PageGate k="providers"><ProvidersPage /></PageGate>} />
              </Route>
              <Route path="/stores/:id" element={<StoreLayout />}>
                <Route index element={<PageGate k="products"><StoreProductsPage /></PageGate>} />
                <Route path="brand" element={<PageGate k="brand"><StoreBrandPage /></PageGate>} />
                <Route path="agent" element={<PageGate k="agent"><StoreAgentPage /></PageGate>} />
                {/* صفحه ۳، بند ۱ — اتصال سوشال مدیاها. بک‌اندش بود، صفحه‌اش نه. */}
                <Route path="connections" element={<PageGate k="connections"><ConnectionsPage /></PageGate>} />
                <Route path="team" element={<PageGate k="team"><StoreTeamPage /></PageGate>} />
                {/* صدا و گوینده — پروفایل صدا و تلفظ‌ها بک‌اند داشتند و صفحه نداشتند */}
                <Route path="voice" element={<PageGate k="voice"><StoreVoicePage /></PageGate>} />
                <Route path="channel-identity" element={<PageGate k="channel_identity"><ChannelIdentityPage /></PageGate>} />
                {/* کلونِ صدا — رضایت، ضبطِ جمله‌ها، ساخت روی سرورِ پردازش، آزمایش و استفاده در محتوا */}
                <Route path="voice/clone" element={<PageGate k="voice_clone"><StoreVoiceClonePage /></PageGate>} />
                <Route path="data" element={<PageGate k="data"><StoreDataPage /></PageGate>} />
              </Route>
              <Route path="/stores/:id/chat" element={<PageGate k="chat"><ChatPage /></PageGate>} />
              <Route path="/stores/:id/sales" element={<SalesLayout />}>
                <Route index element={<PageGate k="sales"><SalesOverviewPage /></PageGate>} />
                <Route path="orders" element={<PageGate k="orders"><OrdersPage /></PageGate>} />
                <Route path="receipts" element={<PageGate k="receipts"><ReceiptsPage /></PageGate>} />
                <Route path="tickets" element={<PageGate k="tickets"><TicketsPage /></PageGate>} />
              </Route>
              <Route path="/stores/:id/campaigns" element={<CampaignsLayout />}>
                <Route index element={<PageGate k="campaigns"><CampaignListPage /></PageGate>} />
                <Route path="calendar" element={<PageGate k="calendar"><CalendarPage /></PageGate>} />
                <Route path="queue" element={<PageGate k="publish_queue"><PublishQueuePage /></PageGate>} />
                <Route path="performance" element={<PageGate k="performance"><PerformancePage /></PageGate>} />
              </Route>
              {/* تجارت، واردات و صادرات: جادوگرِ پرونده، ماشین‌حساب‌ها، اسناد و آموزش */}
              <Route path="/stores/:id/trade/*" element={<TradeRoutes />} />
              <Route path="/stores/:id/analytics" element={<PageGate k="analytics"><AnalyticsPage /></PageGate>} />
              <Route path="/stores/:id/plan" element={<PageGate k="plan"><PlanPage /></PageGate>} />
              <Route path="/stores/:id/invoices/:number" element={<InvoicePage />} />
              {/* حساب کاربری و پشتیبانی: برای همه، بیرون از فهرستِ صفحه‌های خاموش‌شدنی */}
              <Route path="/account" element={<AccountPage />} />
              <Route path="/support" element={<SupportPage />} />
              <Route path="/stores/:id/competitors" element={<PageGate k="competitors"><CompetitorsPage /></PageGate>} />
              <Route path="/stores/:id/opportunities" element={<PageGate k="opportunities"><OpportunitiesPage /></PageGate>} />
              {/* صندوقِ یکپارچه (نیم‌چت‌مانند): گفتگوها، کانال‌ها، تیم، ربات، مشتریان، ارسال گروهی، پیگیری‌ها، توسعه‌دهندگان */}
              <Route path="/stores/:id/inbox" element={<InboxLayout />}>
                <Route index element={<PageGate k="inbox"><InboxPage /></PageGate>} />
                <Route path="channels" element={<PageGate k="inbox_channels"><ChannelsPage /></PageGate>} />
                <Route path="team" element={<PageGate k="inbox_team"><InboxTeamPage /></PageGate>} />
                <Route path="bot" element={<PageGate k="inbox_bot"><InboxBotPage /></PageGate>} />
                <Route path="crm" element={<PageGate k="inbox_crm"><InboxCrmPage /></PageGate>} />
                <Route path="broadcasts" element={<PageGate k="inbox_broadcasts"><InboxBroadcastsPage /></PageGate>} />
                <Route path="followups" element={<PageGate k="inbox_followups"><InboxFollowUpsPage /></PageGate>} />
                <Route path="developers" element={<PageGate k="inbox_dev"><InboxDeveloperPage /></PageGate>} />
              </Route>
              {/* صفحه ۷ — بازاریابی تلفنی. خودِ فهرست ساخته شد؛ جست‌وجوی
                  شماره و ضبط تماس عمداً نه — صفحه خودش می‌گوید چرا. */}
              <Route path="/stores/:id/outreach" element={<PageGate k="outreach"><OutreachPage /></PageGate>} />
              {/* راهنمای زندهٔ تماس: چه کسی پشتِ خط است و چه جوابی بدهم */}
              <Route path="/stores/:id/call-guide" element={<PageGate k="call_guide"><CallGuidePage /></PageGate>} />
              <Route path="/stores/:id/api" element={<PageGate k="api_keys"><ApiKeysPage /></PageGate>} />
              <Route path="/stores/:id/editor" element={<PageGate k="editor"><VideoEditorPage /></PageGate>} />
              <Route path="/stores/:id/motion" element={<PageGate k="motion"><MotionStudioPage /></PageGate>} />
              <Route path="/stores/:id/photo-editor" element={<PageGate k="photo_editor"><PhotoEditorPage /></PageGate>} />
              <Route path="/stores/:id/thumbnails" element={<PageGate k="thumbnail_maker"><ThumbnailMakerPage /></PageGate>} />
              {/* بانکِ ایده: «این هفته چه پستی بگذارم؟» — ایده‌های آمادهٔ فارسی، ایده بساز، شروع از ایده */}
              <Route path="/stores/:id/ideas" element={<PageGate k="ideas"><IdeasPage /></PageGate>} />
              {/* برنامهٔ بازاریابیِ دو‌هفته‌ای + راهنمای آزمونِ بخش‌ها (گزارشِ ایراد دکمهٔ سراسریِ کنارِ نسخه است) */}
              <Route path="/stores/:id/marketing-plan" element={<PageGate k="marketing_plan"><MarketingPlanPage /></PageGate>} />
              <Route path="/stores/:id/test-guide" element={<PageGate k="test_guide"><TestGuidePage /></PageGate>} />
              <Route path="/stores/:id/mascot" element={<PageGate k="mascot"><MascotPage /></PageGate>} />
              {/* تصویر به کد: بخشی از استودیوی طراحی؛ مسیرِ قدیمیِ ابزارها هم می‌ماند */}
              <Route path="/stores/:id/design/image-to-code" element={<PageGate k="img2code"><ImageToCodePage /></PageGate>} />
              <Route path="/tools/image-to-code" element={<PageGate k="img2code"><ImageToCodePage /></PageGate>} />
              {/* استودیوی طراحی: کاتالوگ، ارائه و طراحیِ UI/UX پیش از سایت‌ساز */}
              <Route path="/stores/:id/design/*" element={<DesignRoutes />} />
              {/* کتابخانهٔ حرکت و مدل: حرکتِ طبیعی، مدل، سازنده، خروجی به Blender و رُبلاکس */}
              <Route path="/stores/:id/motion-library/*" element={<PageGate k="motionlib"><MotionLibRoutes /></PageGate>} />
              {/* شخصیتِ برند: لحنِ گفتار + شخصیتِ دیداری (ادیتورِ برداری، خلقِ هوشمند، استفاده در همه‌جا) */}
              <Route path="/stores/:id/brand-character" element={<BrandCharLayout />}>
                <Route index element={<PageGate k="brandchar"><BrandCharOverview /></PageGate>} />
                <Route path="persona" element={<PageGate k="brandchar_persona"><BrandCharPersona /></PageGate>} />
                <Route path="studio" element={<PageGate k="brandchar_studio"><BrandCharStudio /></PageGate>} />
                <Route path="scenes" element={<PageGate k="brandchar_scenes"><BrandCharScenes /></PageGate>} />
                <Route path="gallery" element={<PageGate k="brandchar_gallery"><BrandCharGallery /></PageGate>} />
                <Route path="export" element={<PageGate k="brandchar_export"><BrandCharExport /></PageGate>} />
              </Route>
              {/* چندزاویه: از یک فیلمِ تک‌دوربین چند زاویه + برشِ خودکار، و حرکتِ دوربینِ ۲٫۵بعدی از یک نما */}
              <Route path="/stores/:id/multiangle" element={<PageGate k="multiangle"><MultiAnglePage /></PageGate>} />
              {/* مدل سه‌بعدی از عکس محصول: عکس ⇐ مدلِ تمیز و بافت‌دار (Blender + هوش مصنوعی روی سرورِ پردازش)، AR، نمایشگرِ وب */}
              <Route path="/stores/:id/product3d" element={<PageGate k="product3d"><Product3DPage /></PageGate>} />
              {/* فیلم‌برداریِ هدایت‌شده: تحلیل ⇐ برنامهٔ زاویه‌ها ⇐ عکاسی/فیلم‌برداری با راهنما ⇐ تدوین ⇐ پوستر و ویدیو */}
              <Route path="/stores/:id/shoot" element={<PageGate k="guided_shoot"><GuidedShootPage /></PageGate>} />
              {/* بازسازیِ یک تکه از وسطِ ویدیو — بی‌درز، با نسخه‌ها و مقایسهٔ قبل/بعد */}
              <Route path="/stores/:id/regen" element={<PageGate k="piece_regen"><PieceRegenPage /></PageGate>} />
              <Route path="/stores/:id/queue" element={<PageGate k="production_queue"><ProductionQueuePage /></PageGate>} />
              {/* صفحه ۴ — تولید محتوا. پنل‌های استودیو زیر محصول پخش بودند؛
                  اینجا یک‌جا جمع‌اند و زمان‌بندی هم کنارشان است. */}
              <Route path="/stores/:id/studio" element={<PageGate k="studio"><ContentStudioPage /></PageGate>} />
              <Route path="/stores/:id/trends" element={<PageGate k="trends"><TrendsPage /></PageGate>} />
              {/* صدا — گفتار، کلونِ صدا، صدای محیط، موسیقیِ زمینه و کتابخانه (مدل‌ها روی سرورِ پردازش) */}
              <Route path="/stores/:id/audio" element={<AudioLayout />}>
                <Route index element={<PageGate k="audio_speech"><AudioSpeechPage /></PageGate>} />
                <Route path="clone" element={<PageGate k="audio_clone"><StoreVoiceClonePage /></PageGate>} />
                <Route path="revoice" element={<PageGate k="audio_revoice"><AudioRevoicePage /></PageGate>} />
                <Route path="pronunciation" element={<PageGate k="audio_pronunciation"><PronunciationPage /></PageGate>} />
                <Route path="sfx" element={<PageGate k="audio_sfx"><AudioSfxPage /></PageGate>} />
                <Route path="music" element={<PageGate k="audio_music"><AudioMusicPage /></PageGate>} />
                <Route path="library" element={<PageGate k="audio_library"><AudioLibraryPage /></PageGate>} />
              </Route>
              {/* یک محصول، هفت زیرصفحه. هرکدام آدرس خودش را دارد، پس
                  لینک‌شدنی است و دکمه‌ی بازگشت مرورگر کار می‌کند — چیزی که
                  در نسخه‌ی تک‌صفحه‌ای ممکن نبود. */}
              <Route path="/products/:id" element={<ProductLayout />}>
                <Route index element={<PageGate k="product"><ProductDetailsPage /></PageGate>} />
                <Route path="intelligence" element={<PageGate k="product_intelligence"><IntelligenceTab /></PageGate>} />
                <Route path="market" element={<PageGate k="product_market"><MarketTab /></PageGate>} />
                <Route path="images" element={<PageGate k="product_images"><ImagesTab /></PageGate>} />
                <Route path="captions" element={<PageGate k="product_captions"><CaptionsTab /></PageGate>} />
                <Route path="video" element={<PageGate k="product_video"><VideoTab /></PageGate>} />
                <Route path="advanced" element={<PageGate k="product_advanced"><AdvancedTab /></PageGate>} />
              </Route>
            </Route>
            {/* هر آدرسِ دیگر: «صفحه پیدا نشد» (داخلِ قابِ پنل برای واردشده، کارتِ مستقل برای وارد‌نشده).
                قبلاً این‌جا هیچ مسیری نبود و آدرسِ ناشناخته صفحهٔ کاملاً خالی می‌داد. */}
            <Route path="*" element={<NotFoundRoute />} />
          </Routes>
        </FlagsProvider>
        {/* «گزارشِ ایراد»: دکمهٔ کوچکِ کنارِ قرصِ نسخه در هر صفحه (فقط واردشده‌ها) */}
        <BugReportButton />
      </AuthProvider>
      </Reconnect>
      </RouteGuard>
      {/* نشانِ نسخه: یک بار، بیرون از Routes، تا روی همهٔ صفحه‌ها (ورود، ویرایشگرهای تمام‌صفحه و …) باشد */}
      <VersionBadge />
    </BrowserRouter>
  );
}
