"""Dashboard views — creator studio and the admin control panel."""
import logging
import uuid
from io import BytesIO
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import User
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from PIL import Image, ImageOps

from . import content, views_seo
from .forms import PayoutAccountForm, PayoutRequestForm, PostForm, SponsorAdForm
from .models import Comment, CreatorProfile, Notification, PayoutAccount, PayoutRequest, Post, PostDailyStat, SponsorAd, estimate_view_earnings
from .email_service import (
    EmailDeliveryError,
    notify_new_post,
    send_account_email,
    send_admin_payout_email,
)

logger = logging.getLogger(__name__)

SPONSOR_BANNER_TARGET_BYTES = 250 * 1024
SPONSOR_BANNER_MAX_SIZE = (1600, 900)


def _optimise_sponsor_banner(upload):
    """Return a compact WebP sponsor banner without cropping its content."""
    with Image.open(upload) as source:
        # Animated GIFs are retained as an image, using their opening frame.
        # Sponsor placements are static banners, and this permits reliable
        # size limits and immediate browser display.
        source.seek(0)
        image = ImageOps.exif_transpose(source).copy()

    if image.mode not in ("RGB", "RGBA"):
        image = image.convert("RGBA" if "transparency" in image.info else "RGB")

    image.thumbnail(SPONSOR_BANNER_MAX_SIZE, Image.Resampling.LANCZOS)
    quality = 86
    while True:
        data = BytesIO()
        image.save(data, format="WEBP", quality=quality, method=6)
        if data.tell() <= SPONSOR_BANNER_TARGET_BYTES or quality <= 45:
            break
        quality -= 8

    # Very detailed images can still exceed the byte target at low quality.
    # Downscale them incrementally, never crop them, until they are compact.
    while data.tell() > SPONSOR_BANNER_TARGET_BYTES and min(image.size) > 160:
        image = image.resize(
            (max(1, int(image.width * .85)), max(1, int(image.height * .85))),
            Image.Resampling.LANCZOS,
        )
        data = BytesIO()
        image.save(data, format="WEBP", quality=45, method=6)

    data.seek(0)
    return ContentFile(data.read())


def _creator_or_none(user):
    return getattr(user, "creator", None)


def _filter_tag_options():
    """Filter-chip values per category for the post form's tags section.

    Mirrors the chips each category page renders (core.content), minus the
    "all" pseudo-chip, so tags added here match the ?filter= values used by
    the site's chips.
    """
    options = []
    for slug, label in Post.CATEGORY_CHOICES:
        chips = [
            (value, text)
            for value, text in content.CATEGORIES.get(slug, {}).get("chips", [])
            if value != "all"
        ]
        if chips:
            options.append({"slug": slug, "label": label, "chips": chips})
    return options


def _apply_cover_upload(post, upload):
    """Persist an uploaded cover under MEDIA_ROOT and point the post at it."""
    if not upload:
        return
    ext = upload.name.rsplit(".", 1)[-1].lower()
    name = f"covers/{timezone.now():%Y%m%d}-{uuid.uuid4().hex[:8]}.{ext}"
    post.image_url = settings.MEDIA_URL + default_storage.save(name, upload)


def _apply_ad_cover_upload(sponsor, upload):
    """Persist an uploaded banner under MEDIA_ROOT and point *sponsor* at it."""
    if not upload:
        return
    name = f"covers/{timezone.now():%Y%m%d}-{uuid.uuid4().hex[:8]}.webp"
    # Drop the previous banner when a new upload replaces it.
    if sponsor.image_url.startswith(settings.MEDIA_URL):
        try:
            default_storage.delete(sponsor.image_url[len(settings.MEDIA_URL):])
        except FileNotFoundError:
            pass
    sponsor.image_url = settings.MEDIA_URL + default_storage.save(
        name, _optimise_sponsor_banner(upload)
    )


def _apply_ad_video_upload(sponsor, upload):
    if not upload:
        return
    ext = upload.name.rsplit(".", 1)[-1].lower()
    name = f"sponsors/{timezone.now():%Y%m%d}-{uuid.uuid4().hex[:8]}.{ext}"
    if sponsor.video_url.startswith(settings.MEDIA_URL):
        try:
            default_storage.delete(sponsor.video_url[len(settings.MEDIA_URL):])
        except FileNotFoundError:
            pass
    sponsor.video_url = settings.MEDIA_URL + default_storage.save(name, upload)


def _is_creator_mode(request):
    """Check if the user has chosen creator mode in their session."""
    view_param = request.GET.get("view")
    if view_param in ("creator", "admin"):
        request.session["dashboard_view"] = view_param
    return request.session.get("dashboard_view") == "creator"


# ------------------------------------------------------ creator studio ----

@login_required
def dashboard(request):
    is_creator = _is_creator_mode(request)
    if request.user.is_staff and not is_creator:
        return redirect("admin_panel")
    creator = _creator_or_none(request.user)
    if creator is None:
        # Every signed-in reader can publish immediately; do not strand them
        # on an activation-only page before they can reach their work.
        creator, _created = CreatorProfile.objects.get_or_create(
            user=request.user,
            defaults={"display_name": request.user.first_name or request.user.username},
        )

    posts = Post.objects.filter(author=request.user)
    published = posts.filter(status="published")

    # last-14-days views series for the chart
    today = timezone.now().date()
    days = [today - timedelta(days=i) for i in range(13, -1, -1)]
    stat_map = {
        s["date"]: s["views__sum"]
        for s in PostDailyStat.objects.filter(
            post__author=request.user, date__in=days
        )
        .values("date")
        .annotate(views__sum=Sum("views"))
    }
    views_series = [stat_map.get(d, 0) for d in days]

    category_rows = (
        published.values("category").annotate(n=Count("id")).order_by("-n")
    )

    total_views = sum(p.views for p in posts)
    total_earned = estimate_view_earnings(total_views)

    ctx = {
        "nav_active": "dashboard",
        "creator": creator,
        "total_posts": posts.count(),
        "published_count": published.count(),
        "draft_count": posts.filter(status="draft").count(),
        "total_views": total_views,
        "total_earned": total_earned,
        "ad_balance": creator.ad_balance,
        "estimated_total": total_earned,
        "comment_total": Comment.objects.filter(post__author=request.user).count(),
        "posts": posts[:10],
        "chart_labels": [d.strftime("%b %d") for d in days],
        "chart_views": views_series,
        "chart_categories": [
            dict(Post.CATEGORY_CHOICES).get(row["category"], row["category"])
            for row in category_rows
        ],
        "chart_category_counts": [row["n"] for row in category_rows],
    }
    return render(request, "dashboard/creator_studio/creator.html", ctx)


@login_required
def dashboard_post_new(request):
    is_creator = _is_creator_mode(request)
    if request.user.is_staff and not is_creator:
        return redirect("admin_panel_post_new")
    creator, _created = CreatorProfile.objects.get_or_create(
        user=request.user,
        defaults={"display_name": request.user.first_name or request.user.username},
    )
    form = PostForm(request.POST or None, request.FILES or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        _apply_cover_upload(post, form.cleaned_data.get("cover_upload"))
        post.save()
        if post.status == "published":
            views_seo.ping_search_engines(request, post)
            _notify_post_subscribers(post, request)
        messages.success(request, f"“{post.title}” saved as {post.status}.")
        return redirect("dashboard")
    return render(
        request,
        "dashboard/creator_studio/post_form.html",
        {"form": form, "mode": "New post", "filter_options": _filter_tag_options()},
    )


@login_required
def dashboard_posts(request):
    """A full, dedicated list of the signed-in creator's stories."""
    is_creator = _is_creator_mode(request)
    if request.user.is_staff and not is_creator:
        return redirect("admin_panel_posts")
    creator, _created = CreatorProfile.objects.get_or_create(
        user=request.user,
        defaults={"display_name": request.user.first_name or request.user.username},
    )
    posts = Post.objects.filter(author=request.user).order_by("-updated_at")
    page_obj = Paginator(posts, 20).get_page(request.GET.get("page"))
    return render(
        request,
        "dashboard/creator_studio/posts.html",
        {"creator": creator, "posts": page_obj, "page_obj": page_obj, "nav_active": "posts"},
    )


@login_required
def dashboard_post_edit(request, pk):
    is_creator = _is_creator_mode(request)
    if request.user.is_staff and not is_creator:
        return redirect("admin_panel_post_edit", pk=pk)
    post = get_object_or_404(Post, pk=pk)
    allowed = request.user.is_staff or post.author == request.user
    if not allowed:
        return redirect("dashboard")
    form = PostForm(
        request.POST or None,
        request.FILES or None,
        instance=post,
        user=request.user,
    )
    if request.method == "POST" and form.is_valid():
        was_published = post.status == "published"
        post = form.save(commit=False)
        _apply_cover_upload(post, form.cleaned_data.get("cover_upload"))
        post.save()
        if post.status == "published":
            views_seo.ping_search_engines(request, post)
            if not was_published:
                _notify_post_subscribers(post, request)
        messages.success(request, "Post updated.")
        return redirect("dashboard")
    return render(
        request,
        "dashboard/creator_studio/post_form.html",
        {
            "form": form,
            "mode": "Edit post",
            "post": post,
            "filter_options": _filter_tag_options(),
        },
    )


@login_required
def dashboard_post_delete(request, pk):
    post = get_object_or_404(Post, pk=pk)
    allowed = request.user.is_staff or post.author == request.user
    if allowed and request.method == "POST":
        post.delete()
        messages.success(request, "Post deleted.")
        return redirect("dashboard_posts")
    return redirect("dashboard")


@login_required
def payouts(request):
    is_creator = _is_creator_mode(request)
    if request.user.is_staff and not is_creator:
        return redirect("admin_panel_payouts")
    creator = _creator_or_none(request.user)
    if creator is None:
        return redirect("dashboard")
    account = getattr(creator, "payout_account", None)
    pending = sum(r.amount for r in creator.payout_requests.filter(status="pending"))
    available = max(creator.ad_balance - pending, 0)
    if request.method == "POST" and "save_account" in request.POST:
        account_form = PayoutAccountForm(request.POST, instance=account)
        if account_form.is_valid():
            item = account_form.save(commit=False); item.creator = creator; item.save(); messages.success(request, "Payout account saved."); return redirect("payouts")
    else: account_form = PayoutAccountForm(instance=account)
    if request.method == "POST" and "request_payout" in request.POST:
        request_form = PayoutRequestForm(request.POST)
        if not account: messages.error(request, "Add a payout account before requesting payment.")
        elif request_form.is_valid():
            payout = None
            # Lock the profile while recalculating the reserved balance so two
            # simultaneous requests cannot exceed the creator's funds.
            with transaction.atomic():
                locked_creator = CreatorProfile.objects.select_for_update().get(pk=creator.pk)
                reserved = locked_creator.payout_requests.filter(status="pending").aggregate(total=Sum("amount"))["total"] or 0
                current_available = max(locked_creator.ad_balance - reserved, 0)
                payout_candidate = request_form.save(commit=False)
                if payout_candidate.amount > current_available:
                    request_form.add_error("amount", "Enter an amount within your available balance.")
                else:
                    payout_candidate.creator = locked_creator
                    payout_candidate.account = account
                    payout_candidate.save()
                    payout = payout_candidate
            if payout:
                messages.success(request, "Payout request sent for review.")
                _send_payout_notifications(payout, request)
                return redirect("payouts")
    else: request_form = PayoutRequestForm()
    requests_page = Paginator(creator.payout_requests.all(), 20).get_page(request.GET.get("page"))
    return render(request, "dashboard/creator_studio/payouts.html", {"creator":creator,"account_form":account_form,"request_form":request_form,"available":available,"requests":requests_page,"page_obj":requests_page})


# ---------------------------------------------------------- admin panel ----

def _is_staff(user):
    return user.is_active and user.is_staff


def _notify_post_subscribers(post, request):
    sent, failed = notify_new_post(post)
    if failed:
        logger.error("New post %s email campaign has %s queued/failed deliveries.", post.pk, failed)
        messages.warning(
            request,
            f"The post is live, but {failed} email notification(s) could not be sent yet.",
        )


def _send_payout_notifications(payout, request):
    recipients = settings.ADMIN_NOTIFICATION_EMAILS or list(
        User.objects.filter(is_active=True, is_staff=True)
        .exclude(email="")
        .values_list("email", flat=True)
    )
    email_failed = False
    try:
        send_account_email(payout.creator.user, "payout_requested", amount=payout.amount)
    except EmailDeliveryError:
        logger.exception("Payout request receipt email failed for request %s.", payout.pk)
        email_failed = True
    if recipients:
        try:
            send_admin_payout_email(payout, recipients)
        except EmailDeliveryError:
            email_failed = True
    else:
        logger.warning("Payout request %s has no configured admin email recipients.", payout.pk)
        email_failed = True
    if email_failed:
        messages.warning(request, "Your payout request was recorded, but one or more notification emails failed.")


@user_passes_test(_is_staff, login_url="login")
def admin_panel(request):
    view_param = request.GET.get("view")
    if view_param in ("creator", "admin"):
        request.session["dashboard_view"] = view_param
    else:
        request.session["dashboard_view"] = "admin"

    posts = Post.objects.all()
    comments = Comment.objects.all()

    today = timezone.now().date()
    days = [today - timedelta(days=i) for i in range(13, -1, -1)]

    views_map = {
        s["date"]: s["views__sum"]
        for s in PostDailyStat.objects.filter(date__in=days)
        .values("date")
        .annotate(views__sum=Sum("views"))
    }
    comments_map = {
        s["created_at__date"]: s["n"]
        for s in comments.filter(created_at__date__in=days)
        .values("created_at__date")
        .annotate(n=Count("id"))
    }
    signups_map = {
        s["date_joined__date"]: s["n"]
        for s in User.objects.filter(date_joined__date__in=days)
        .values("date_joined__date")
        .annotate(n=Count("id"))
    }

    category_rows = (
        posts.filter(status="published")
        .values("category")
        .annotate(n=Count("id"))
        .order_by("-n")
    )
    top_posts = sorted(posts, key=lambda p: p.views, reverse=True)[:6]

    total_platform_views = sum(p.views for p in posts)
    total_platform_earned = estimate_view_earnings(total_platform_views)

    ctx = {
        "nav_active": "admin",
        "stats": {
            "users": User.objects.count(),
            "creators": CreatorProfile.objects.count(),
            "posts": posts.count(),
            "published": posts.filter(status="published").count(),
            "drafts": posts.filter(status="draft").count(),
            "comments": comments.count(),
            "pending_comments": comments.filter(is_approved=False).count(),
            "total_views": total_platform_views,
            "total_earned": total_platform_earned,
        },
        "total_earned": total_platform_earned,
        "total_views": total_platform_views,
        "posts": posts[:15],
        "pending_comments": comments.filter(is_approved=False)[:10],
        "chart_labels": [d.strftime("%b %d") for d in days],
        "chart_views": [views_map.get(d, 0) for d in days],
        "chart_comments": [comments_map.get(d, 0) for d in days],
        "chart_signups": [signups_map.get(d, 0) for d in days],
        "chart_categories": [
            dict(Post.CATEGORY_CHOICES).get(row["category"], row["category"])
            for row in category_rows
        ],
        "chart_category_counts": [row["n"] for row in category_rows],
        "top_posts": top_posts,
    }
    return render(request, "dashboard/admin_studio/overview.html", ctx)


@user_passes_test(_is_staff, login_url="login")
def admin_panel_posts(request):
    posts = Post.objects.select_related("author").order_by("-created_at")
    q = request.GET.get("q", "").strip()
    if q:
        posts = posts.filter(
            Q(title__icontains=q)
            | Q(author__username__icontains=q)
            | Q(author__first_name__icontains=q)
            | Q(author__last_name__icontains=q)
            | Q(category__icontains=q)
            | Q(body__icontains=q)
        )
    paginator = Paginator(posts, 20)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(
        request,
        "dashboard/admin_studio/posts.html",
        {
            "posts": page_obj,
            "page_obj": page_obj,
            "q": q,
            "total_count": posts.count(),
            "nav_active": "admin",
        },
    )


@user_passes_test(_is_staff, login_url="login")
def admin_panel_post_new(request):
    form = PostForm(request.POST or None, request.FILES or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        _apply_cover_upload(post, form.cleaned_data.get("cover_upload"))
        post.save()
        if post.status == "published":
            views_seo.ping_search_engines(request, post)
            _notify_post_subscribers(post, request)
        messages.success(request, f"“{post.title}” published to the site.")
        return redirect("admin_panel_posts")
    return render(
        request,
        "dashboard/admin_studio/post_form.html",
        {
            "form": form,
            "mode": "New blog post",
            "panel": "admin",
            "filter_options": _filter_tag_options(),
        },
    )


@user_passes_test(_is_staff, login_url="login")
def admin_panel_post_edit(request, pk):
    post = get_object_or_404(Post, pk=pk)
    form = PostForm(request.POST or None, request.FILES or None, instance=post, user=request.user)
    if request.method == "POST" and form.is_valid():
        was_published = post.status == "published"
        post = form.save(commit=False)
        _apply_cover_upload(post, form.cleaned_data.get("cover_upload"))
        post.save()
        if post.status == "published":
            views_seo.ping_search_engines(request, post)
            if not was_published:
                _notify_post_subscribers(post, request)
        messages.success(request, "Post updated.")
        return redirect("admin_panel_posts")
    return render(request, "dashboard/admin_studio/post_form.html", {"form": form, "mode": "Edit blog post", "post": post, "panel": "admin", "filter_options": _filter_tag_options()})


@user_passes_test(_is_staff, login_url="login")
def admin_panel_toggle_publish(request, pk):
    post = get_object_or_404(Post, pk=pk)
    if request.method == "POST":
        was_published = post.status == "published"
        if post.status == "published":
            post.status = "draft"
            post.published_at = None
        else:
            post.status = "published"
        post.save(update_fields=["status", "published_at"])
        if post.status == "published":
            views_seo.ping_search_engines(request, post)
            if not was_published:
                _notify_post_subscribers(post, request)
        messages.success(
            request,
            f"“{post.title}” is now {post.status} — it {'replaces' if post.status == 'published' else 'is hidden from'} the site's article cards.",
        )
    return redirect(request.META.get("HTTP_REFERER") or "admin_panel_posts")


@user_passes_test(_is_staff, login_url="login")
def admin_panel_toggle_featured(request, pk):
    post = get_object_or_404(Post, pk=pk)
    if request.method == "POST":
        post.is_featured = not post.is_featured
        post.save(update_fields=["is_featured"])
        messages.success(request, f"Featured status updated for “{post.title}”.")
    return redirect(request.META.get("HTTP_REFERER") or "admin_panel_posts")


@user_passes_test(_is_staff, login_url="login")
def admin_panel_sponsors(request):
    form = SponsorAdForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        ad = form.save(commit=False)
        _apply_ad_cover_upload(ad, form.cleaned_data.get("cover_upload"))
        _apply_ad_video_upload(ad, form.cleaned_data.get("video_upload"))
        ad.save()
        messages.success(request, "Sponsor banner saved and is now available for rotation.")
        return redirect(f"{reverse('admin_panel_sponsors')}?created={ad.pk}")
    page_obj = Paginator(SponsorAd.objects.all(), 10).get_page(request.GET.get("page"))
    created_ad = None
    created_pk = request.GET.get("created", "")
    if created_pk.isdigit():
        created_ad = SponsorAd.objects.filter(pk=created_pk).first()
    return render(request, "dashboard/admin_studio/sponsors.html", {"form": form, "ads": page_obj, "page_obj": page_obj, "created_ad": created_ad, "nav_active": "admin"})


@user_passes_test(_is_staff, login_url="login")
def admin_panel_sponsor_toggle(request, pk):
    ad = get_object_or_404(SponsorAd, pk=pk)
    if request.method == "POST":
        ad.is_active = not ad.is_active
        ad.save(update_fields=["is_active"])
    return redirect("admin_panel_sponsors")


@user_passes_test(_is_staff, login_url="login")
def admin_panel_sponsor_edit(request, pk):
    ad = get_object_or_404(SponsorAd, pk=pk)
    form = SponsorAdForm(request.POST or None, request.FILES or None, instance=ad)
    if request.method == "POST" and form.is_valid():
        ad = form.save(commit=False)
        _apply_ad_cover_upload(ad, form.cleaned_data.get("cover_upload"))
        _apply_ad_video_upload(ad, form.cleaned_data.get("video_upload"))
        ad.save()
        messages.success(request, "Sponsor banner updated.")
        return redirect("admin_panel_sponsors")
    return render(request, "dashboard/admin_studio/sponsor_edit.html", {"form": form, "ad": ad, "nav_active": "admin"})


@user_passes_test(_is_staff, login_url="login")
def admin_panel_post_delete(request, pk):
    post = get_object_or_404(Post, pk=pk)
    if request.method == "POST":
        author = post.author
        post_title = post.title
        if author:
            Notification.objects.create(
                user=author,
                title="Post Removed by Administrator",
                message=f"Your post “{post_title}” was brought down by an administrator because it goes against the community rules.",
            )
        post.delete()
        messages.success(request, f"Post “{post_title}” has been permanently deleted and the author was notified.")
    return redirect("admin_panel_posts")


@user_passes_test(_is_staff, login_url="login")
def admin_panel_comments(request):
    comments = Comment.objects.select_related("post", "user").order_by("-created_at")
    page_obj = Paginator(comments, 20).get_page(request.GET.get("page"))
    return render(
        request,
        "dashboard/admin_studio/comments.html",
        {"comments": page_obj, "page_obj": page_obj, "nav_active": "admin"},
    )


@user_passes_test(_is_staff, login_url="login")
def admin_panel_users(request):
    users = User.objects.select_related("creator").order_by("-date_joined")
    q = request.GET.get("q", "").strip()
    if q:
        users = users.filter(
            Q(username__icontains=q)
            | Q(email__icontains=q)
            | Q(first_name__icontains=q)
            | Q(last_name__icontains=q)
        )
    paginator = Paginator(users, 20)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(
        request,
        "dashboard/admin_studio/users.html",
        {
            "users": page_obj,
            "page_obj": page_obj,
            "q": q,
            "total_users_count": User.objects.count(),
            "nav_active": "admin",
        },
    )


@user_passes_test(_is_staff, login_url="login")
def admin_panel_user_toggle_suspend(request, pk):
    target_user = get_object_or_404(User, pk=pk)
    if request.method == "POST":
        if target_user.pk == request.user.pk:
            messages.error(request, "You cannot suspend your own administrative account.")
            return redirect("admin_panel_users")
        target_user.is_active = not target_user.is_active
        target_user.save(update_fields=["is_active"])
        status_str = "re-activated" if target_user.is_active else "suspended"
        messages.success(request, f"Account for “{target_user.username}” has been {status_str}.")
    return redirect(request.META.get("HTTP_REFERER") or "admin_panel_users")


@user_passes_test(_is_staff, login_url="login")
def admin_panel_user_delete(request, pk):
    target_user = get_object_or_404(User, pk=pk)
    if request.method == "POST":
        if target_user.pk == request.user.pk:
            messages.error(request, "You cannot delete your own administrative account.")
            return redirect("admin_panel_users")
        username = target_user.username
        target_user.delete()
        messages.success(request, f"User account “{username}” has been permanently deleted.")
    return redirect("admin_panel_users")


@login_required
def notification_dismiss(request, pk):
    notif = get_object_or_404(Notification, pk=pk, user=request.user)
    if request.method == "POST":
        notif.is_read = True
        notif.save(update_fields=["is_read"])
        messages.info(request, "Notification marked as read.")
    return redirect(request.META.get("HTTP_REFERER") or "dashboard")


@user_passes_test(_is_staff, login_url="login")
def admin_panel_payouts(request):
    base_requests = PayoutRequest.objects.select_related("creator__user", "account")
    pending_page = Paginator(base_requests.filter(status="pending"), 20).get_page(request.GET.get("pending_page"))
    paid_page = Paginator(base_requests.filter(status="paid"), 20).get_page(request.GET.get("paid_page"))
    return render(request, "dashboard/admin_studio/payouts.html", {"requests": pending_page, "pending_page": pending_page, "paid_requests": paid_page, "paid_page": paid_page})


@user_passes_test(_is_staff, login_url="login")
def admin_panel_payout_action(request, pk, action):
    if request.method == "POST" and action in ("paid", "rejected"):
        # A second admin click must never debit the account twice.
        with transaction.atomic():
            payout = get_object_or_404(
                PayoutRequest.objects.select_for_update().select_related("creator"),
                pk=pk,
                status="pending",
            )
            if action == "paid":
                creator = CreatorProfile.objects.select_for_update().get(pk=payout.creator_id)
                if payout.amount > creator.ad_balance:
                    messages.error(request, "Creator balance is too low.")
                    return redirect("admin_panel_payouts")
                creator.ad_balance -= payout.amount
                creator.save(update_fields=["ad_balance"])
            payout.status = action
            payout.processed_at = timezone.now()
            payout.save(update_fields=["status", "processed_at"])
        if action == "paid":
            try:
                send_account_email(payout.creator.user, "payout_paid", amount=payout.amount)
            except EmailDeliveryError:
                logger.exception("Paid payout email failed for request %s.", payout.pk)
                messages.warning(request, "Payout updated, but the confirmation email could not be sent.")
        messages.success(request, f"Payout marked {action}.")
    return redirect("admin_panel_payouts")


@user_passes_test(_is_staff, login_url="login")
def admin_panel_comment_toggle(request, pk):
    comment = get_object_or_404(Comment, pk=pk)
    if request.method == "POST":
        comment.is_approved = not comment.is_approved
        comment.save(update_fields=["is_approved"])
    return redirect("admin_panel_comments")

    return redirect("dashboard")
