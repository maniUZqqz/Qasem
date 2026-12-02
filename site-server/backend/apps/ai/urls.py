"""مسیرهای `/api/v1/…` اپِ AI: تحلیلِ محصول و بازار، embeddings، رقبا/فرصت‌ها/گزارشِ سود، ترندها و
ایده‌ها، سیاستِ داده، وضعیت و اولویتِ AI (فقط کارکنان) و مدل‌های محلی. ویوها در views*.py.
"""

from django.urls import path

from .views import EmbeddingsView, MarketAnalysisView, ProductAnalyzeView, ProductIntelligenceView
from .views_competitors import (
    CompetitorCrawlView,
    CompetitorDetailView,
    CompetitorDiscoverAddView,
    CompetitorDiscoverView,
    CompetitorListView,
    CompetitorMatchView,
    CompetitorProductDetailView,
    CompetitorProductsView,
    OpportunityDetailView,
    OpportunityListView,
    OpportunityReadinessView,
    ProfitReportView,
)
from .views_policy import StoreAIPolicyView
from .views_priority import (
    AIModelPullCancelView,
    AIModelPullView,
    AIPriorityResetView,
    AIPriorityTestView,
    AIPriorityView,
)
from .views_providers import AIProviderHealthView, AIStatusView



from .views_trends import (
    TrendGroupsView,
    TrendIdeaDismissView,
    TrendIdeaUseView,
    TrendIdeaView,
    TrendListView,
    TrendRelevanceView,
)

urlpatterns = [
    path("ai/status/", AIStatusView.as_view(), name="ai-status"),
    path(
        "stores/<int:store_id>/ai-policy/",
        StoreAIPolicyView.as_view(),
        name="store-ai-policy",
    ),
    path("ai/providers/health/", AIProviderHealthView.as_view(), name="ai-provider-health"),
    # اولویتِ لوکال/متیس (تنظیمِ واحدِ هوش مصنوعیِ NM)
    path("ai/priority/", AIPriorityView.as_view(), name="ai-priority"),
    path("ai/priority/test/", AIPriorityTestView.as_view(), name="ai-priority-test"),
    path("ai/priority/reset/", AIPriorityResetView.as_view(), name="ai-priority-reset"),
    # «دانلود مدل» ِ لوکال از پنل (کارِ ollama.pull؛ فقط فهرستِ مجازِ سایت)
    path("ai/models/pull/", AIModelPullView.as_view(), name="ai-model-pull"),
    path("ai/models/pull/cancel/", AIModelPullCancelView.as_view(), name="ai-model-pull-cancel"),
    path("products/<int:pk>/analyze/", ProductAnalyzeView.as_view(), name="product-analyze"),
    # ---- competitors (§3) ------------------------------------------------
    path(
        "stores/<int:store_id>/competitors/",
        CompetitorListView.as_view(), name="competitor-list",
    ),
    # automatic discovery (marketplace sellers) — before <pk> routes
    path(
        "stores/<int:store_id>/competitors/discover/",
        CompetitorDiscoverView.as_view(), name="competitor-discover",
    ),
    path(
        "stores/<int:store_id>/competitors/discover/add/",
        CompetitorDiscoverAddView.as_view(), name="competitor-discover-add",
    ),
    path(
        "stores/<int:store_id>/competitors/<int:pk>/",
        CompetitorDetailView.as_view(), name="competitor-detail",
    ),
    path(
        "stores/<int:store_id>/competitors/<int:pk>/crawl/",
        CompetitorCrawlView.as_view(), name="competitor-crawl",
    ),
    path(
        "stores/<int:store_id>/competitors/<int:pk>/match/",
        CompetitorMatchView.as_view(), name="competitor-match",
    ),
    path(
        "stores/<int:store_id>/competitors/<int:pk>/products/<int:product_pk>/",
        CompetitorProductDetailView.as_view(), name="competitor-product-detail",
    ),
    path(
        "stores/<int:store_id>/competitors/<int:pk>/products/",
        CompetitorProductsView.as_view(), name="competitor-products",
    ),
    # ---- profit and opportunities (§4, §5) -------------------------------
    path(
        "stores/<int:store_id>/profit/",
        ProfitReportView.as_view(), name="store-profit",
    ),
    path(
        "stores/<int:store_id>/opportunities/",
        OpportunityListView.as_view(), name="opportunity-list",
    ),
    path(
        "stores/<int:store_id>/opportunities/readiness/",
        OpportunityReadinessView.as_view(), name="opportunity-readiness",
    ),
    path(
        "stores/<int:store_id>/opportunities/<int:pk>/",
        OpportunityDetailView.as_view(), name="opportunity-detail",
    ),
    path("stores/<int:store_id>/embeddings/", EmbeddingsView.as_view(), name="store-embeddings"),
    path(
        "stores/<int:store_id>/embeddings/rebuild/",
        EmbeddingsView.as_view(),
        name="store-embeddings-rebuild",
    ),
    path(
        "products/<int:pk>/intelligence/",
        ProductIntelligenceView.as_view(),
        name="product-intelligence",
    ),
    path(
        "products/<int:pk>/market-analysis/",
        MarketAnalysisView.as_view(),
        name="product-market-analysis",
    ),
    # ---- trending (§6) ---------------------------------------------------
    path(
        "stores/<int:store_id>/trends/",
        TrendListView.as_view(), name="store-trends",
    ),
    path(
        "stores/<int:store_id>/trends/groups/",
        TrendGroupsView.as_view(), name="trend-groups",
    ),
    path(
        "stores/<int:store_id>/trends/relevance/",
        TrendRelevanceView.as_view(), name="trend-relevance",
    ),
    path(
        "stores/<int:store_id>/trends/ideas/",
        TrendIdeaView.as_view(), name="trend-ideas",
    ),
    # §6.3: from the trend straight into generation, no retyping.
    path(
        "stores/<int:store_id>/trends/ideas/<int:pk>/use/",
        TrendIdeaUseView.as_view(), name="trend-idea-use",
    ),
    path(
        "stores/<int:store_id>/trends/ideas/<int:pk>/dismiss/",
        TrendIdeaDismissView.as_view(), name="trend-idea-dismiss",
    ),
]
