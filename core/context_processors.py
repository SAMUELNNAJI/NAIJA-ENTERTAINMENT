from django.urls import resolve

from .models import SponsorAd

NO_AD_URL_NAMES = {
    # Auth
    "login", "signup", "logout",
    "password_reset", "password_reset_done", "password_reset_confirm", "password_reset_complete",
    # Dashboard / admin panel
    "dashboard", "dashboard_posts", "dashboard_payouts", "dashboard_post_new",
    "dashboard_post_edit", "dashboard_post_delete",
    "admin_panel", "admin_panel_posts", "admin_panel_post_new", "admin_panel_post_edit",
    "admin_panel_toggle_publish", "admin_panel_post_delete", "admin_panel_comments",
    "admin_panel_users", "admin_panel_user_toggle_suspend", "admin_panel_user_delete",
    "notification_dismiss", "admin_panel_payouts", "admin_panel_sponsors",
    "admin_panel_sponsor_toggle", "admin_panel_sponsor_edit", "admin_panel_toggle_featured",
    "admin_panel_payout_action", "admin_panel_comment_toggle",
}


def active_sponsor_ads(request):
    try:
        url_name = resolve(request.path_info).url_name or ""
    except Exception:
        url_name = ""

    def targets_page(ad):
        target = ad.target_page
        if target == "all":
            return True
        if target == "article":
            return url_name in {"article", "blog_detail"}
        if target == "category":
            return url_name in {"category", "category_load_more"}
        return target == url_name

    ads = [ad for ad in SponsorAd.objects.filter(is_active=True) if targets_page(ad)]
    return {
        "sponsor_ads": [
            ad for ad in ads if not ad.slot and ad.placement != "modal"
        ][:20],
        "sponsor_modal_ads": [
            ad for ad in ads if not ad.slot and ad.placement != "card"
        ][:20],
        "inline_sponsor_ads": [ad for ad in ads if ad.slot][:20],
    }


def show_ads(request):
    try:
        url_name = resolve(request.path_info).url_name
    except Exception:
        url_name = ""
    return {"show_ads": url_name not in NO_AD_URL_NAMES}


def market_tools(request):
    """Cheap, network-free market data for sidebar widgets (fallback rates)."""
    from .views_tools import FALLBACK_NGN_RATES, CURRENCY_NAMES, _market_assets

    assets = _market_assets()
    return {
        "watchlist_assets": assets[:6],
        "market_ticker_assets": [
            asset for asset in assets
            if asset["symbol"] in {"DANGCEM", "NIBOR-91", "BTC", "ETH", "GOLD", "BRENT"}
        ],
        "converter_currencies": sorted(CURRENCY_NAMES.items()),
        "usd_ngn_rate": FALLBACK_NGN_RATES.get("USD", 1450),
    }
