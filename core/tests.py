from decimal import Decimal
from datetime import timedelta

from django.core import mail
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .email_service import notify_new_post, queue_post_engagement_emails
from .models import (
    CreatorProfile,
    EmailDelivery,
    NewsletterSubscriber,
    PayoutAccount,
    PayoutRequest,
    Post,
    SponsorAd,
    estimate_view_earnings,
)


class EditorialHeroTests(TestCase):
    def setUp(self):
        published_at = timezone.now()
        stories = [
            ("Featured finance story", "finance", True),
            ("More finance news", "finance", False),
            ("Business story", "business", False),
            ("Crypto story", "crypto", False),
            ("Founder story", "entrepreneur", False),
        ]
        self.posts = [
            Post.objects.create(
                title=title,
                category=category,
                body="Useful information for readers.",
                excerpt=f"Details about {title.lower()}.",
                status="published",
                is_featured=is_featured,
                published_at=published_at - timedelta(minutes=index),
            )
            for index, (title, category, is_featured) in enumerate(stories)
        ]

    def test_home_hero_uses_random_published_posts(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        slides = response.context["hero_slides"]
        self.assertEqual(len(slides), 4)
        published_titles = {post.title for post in self.posts}
        self.assertTrue(all(slide["title"] in published_titles for slide in slides))
        self.assertEqual(len({slide["url"] for slide in slides}), 4)
        self.assertEqual(len(response.context["latest_posts"]), 4)
        roundups = response.context["market_roundups"]
        self.assertTrue(all(post["category"] == "finance" for post in roundups))
        self.assertContains(response, "Other Stories")
        self.assertContains(response, "Market Roundups")
        self.assertContains(response, "Partner with TNE")
        self.assertContains(response, "Become a creator with The Nigerian Entrepreneur")
        self.assertContains(response, 'data-editorial-hero')
        self.assertContains(response, "Sample market data")
        self.assertNotContains(response, "ad-slot--above")

    def test_category_hero_only_uses_stories_from_that_category(self):
        response = self.client.get(reverse("category", args=["finance"]))

        self.assertEqual(response.status_code, 200)
        slides = response.context["hero_slides"]
        self.assertEqual(len(slides), 2)
        self.assertTrue(all(slide["category"] == "finance" for slide in slides))
        self.assertContains(response, "Featured finance story")

    def test_home_sponsor_promotion_uses_active_campaign_details(self):
        SponsorAd.objects.create(
            title="Partner Campaign",
            image_url="img/photos/team.jpg",
            redirect_url="https://partner.example/",
        )

        response = self.client.get(reverse("home"))

        self.assertContains(response, "Partner Campaign")
        self.assertContains(response, "rel=\"sponsored noopener noreferrer\"")
        self.assertContains(response, "Visit website")
        self.assertContains(response, 'id="spModal"')
        self.assertContains(response, "data-sponsor-item")
        self.assertContains(response, 'class="sp-modal__content"')

    def test_sponsor_card_appears_once_on_public_pages_and_article_details(self):
        SponsorAd.objects.create(
            title="Sitewide Campaign",
            image_url="img/photos/team.jpg",
            redirect_url="https://partner.example/",
        )
        responses = [
            self.client.get(reverse("home")),
            self.client.get(reverse("category", args=["finance"])),
            self.client.get(reverse("page", args=["about"])),
            self.client.get(self.posts[0].get_absolute_url()),
        ]

        for response in responses:
            with self.subTest(path=response.request["PATH_INFO"]):
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Sitewide Campaign")
                self.assertEqual(response.content.count(b'class="site-sponsor"'), 1)

    def test_article_detail_renders_with_the_article_shell(self):
        response = self.client.get(self.posts[0].get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="mad-body mad-article-shell"')
        self.assertContains(response, self.posts[0].title)
        self.assertContains(response, 'class="creator-promo"')
        self.assertContains(response, "Become a creator with The Nigerian Entrepreneur")

    def test_hero_fallbacks_render_without_published_stories(self):
        Post.objects.all().delete()

        home_response = self.client.get(reverse("home"))
        category_response = self.client.get(reverse("category", args=["finance"]))

        self.assertEqual(home_response.context["hero_slides"][0]["title"],
                         "Real Business Insights. Greater Opportunities.")
        self.assertEqual(
            category_response.context["hero_slides"][0]["title"],
            "How to Build a Solid Investment Portfolio in Nigeria",
        )


class ViewEarningsTests(SimpleTestCase):
    def test_one_hundred_views_earn_fifty_naira(self):
        self.assertEqual(estimate_view_earnings(100), Decimal("50.00"))
        self.assertEqual(Post(views=100).estimated_earnings, Decimal("50.00"))

    def test_partial_and_thousand_view_earnings(self):
        self.assertEqual(estimate_view_earnings(1), Decimal("0.50"))
        self.assertEqual(estimate_view_earnings(1000), Decimal("500.00"))


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    PUBLIC_SITE_URL="https://thenigerianentrepreneur.com",
    ADMIN_NOTIFICATION_EMAILS=["finance@example.com"],
)
class EmailWorkflowTests(TestCase):
    def setUp(self):
        mail.outbox = []

    def make_user(self, username, email, **kwargs):
        from django.contrib.auth.models import User

        return User.objects.create_user(
            username=username,
            email=email,
            password="test-password-123",
            **kwargs,
        )

    def make_post(self, author, title, views, published_at=None):
        return Post.objects.create(
            author=author,
            title=title,
            category="business",
            body="<p>Useful business advice.</p>",
            excerpt="A practical story.",
            status="published",
            views=views,
            published_at=published_at or timezone.now(),
        )

    def test_signup_sends_welcome_and_business_promotion(self):
        response = self.client.post(
            reverse("signup"),
            {
                "username": "new-creator",
                "first_name": "Ada",
                "email": "ada@example.com",
                "password1": "Strong-test-password-2026",
                "password2": "Strong-test-password-2026",
                "email_updates": "on",
            },
        )

        self.assertRedirects(response, reverse("dashboard"))
        self.assertEqual(len(mail.outbox), 3)
        self.assertIn("Welcome", mail.outbox[0].subject)
        self.assertIn("business", mail.outbox[1].subject.lower())
        self.assertTrue(mail.outbox[0].alternatives)
        subscriber = NewsletterSubscriber.objects.get(email="ada@example.com")
        self.assertFalse(subscriber.is_active)
        self.assertIn("Confirm", mail.outbox[2].subject)
        self.client.get(
            reverse("confirm_subscription", args=[subscriber.unsubscribe_token])
        )
        subscriber.refresh_from_db()
        self.assertTrue(subscriber.is_active)

    def test_signup_does_not_subscribe_without_opt_in(self):
        self.client.post(
            reverse("signup"),
            {
                "username": "reader-no-mail",
                "email": "reader-no-mail@example.com",
                "password1": "Strong-test-password-2026",
                "password2": "Strong-test-password-2026",
            },
        )
        self.assertFalse(
            NewsletterSubscriber.objects.filter(
                email="reader-no-mail@example.com"
            ).exists()
        )

    def test_newsletter_subscribe_endpoint_validates_and_saves(self):
        invalid = self.client.post(
            reverse("subscribe"),
            {"email": "not-an-email"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertFalse(NewsletterSubscriber.objects.exists())

        valid = self.client.post(
            reverse("subscribe"),
            {"email": "reader@example.com"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(valid.status_code, 200)
        self.assertEqual(valid.json()["ok"], True)
        subscriber = NewsletterSubscriber.objects.get(email="reader@example.com")
        self.assertFalse(subscriber.is_active)
        self.assertIn("confirm", valid.json()["message"].lower())
        self.assertEqual(len(mail.outbox), 1)
        self.client.post(
            reverse("subscribe"),
            {"email": "reader@example.com"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(len(mail.outbox), 1)
        self.client.get(
            reverse("confirm_subscription", args=[subscriber.unsubscribe_token])
        )
        subscriber.refresh_from_db()
        self.assertTrue(subscriber.is_active)

    def test_password_reset_sends_branded_html_email(self):
        self.make_user("reset-user", "reset@example.com")

        response = self.client.post(
            reverse("password_reset"), {"email": "reset@example.com"}
        )

        self.assertRedirects(response, reverse("password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Reset your password", mail.outbox[0].subject)
        self.assertTrue(mail.outbox[0].alternatives)
        self.assertIn("password-reset-confirm", mail.outbox[0].alternatives[0][0])

    @override_settings(EMAIL_AUTOMATION_TOKEN="long-test-automation-token")
    def test_email_automation_endpoint_requires_bearer_token(self):
        response = self.client.post(reverse("run_post_email_automation"))
        self.assertEqual(response.status_code, 403)

        response = self.client.post(
            reverse("run_post_email_automation"),
            HTTP_AUTHORIZATION="Bearer long-test-automation-token",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"ok": True, "sent": 0, "failed_or_queued": 0})

    def test_newsletter_signup_delivers_post_and_unsubscribe_works(self):
        subscriber = NewsletterSubscriber.objects.create(
            email="reader@example.com", is_active=True
        )
        author = self.make_user("writer", "writer@example.com")
        post = self.make_post(author, "A new business idea", 5)

        sent, failed = notify_new_post(post)

        self.assertEqual((sent, failed), (1, 0))
        delivery = EmailDelivery.objects.get(post=post, kind="new_post")
        self.assertEqual(delivery.status, "sent")
        self.assertIn(post.title, mail.outbox[0].subject)

        response = self.client.get(
            reverse("unsubscribe", args=[subscriber.unsubscribe_token])
        )

        self.assertEqual(response.status_code, 200)
        subscriber.refresh_from_db()
        self.assertFalse(subscriber.is_active)
        self.assertNotEqual(
            subscriber.unsubscribe_token,
            delivery.unsubscribe_token,
        )

    @override_settings(
        LOW_POST_MIN_AGE_DAYS=7,
        LOW_POST_VIEW_THRESHOLD=100,
        HIGH_PERFORMANCE_VIEW_THRESHOLD=1000,
    )
    def test_daily_job_sends_one_low_view_and_one_popular_post_email(self):
        author = self.make_user("low-author", "author@example.com")
        subscriber = NewsletterSubscriber.objects.create(
            email="fan@example.com", is_active=True
        )
        old_post = self.make_post(
            author,
            "Share this story",
            20,
            published_at=timezone.now() - timedelta(days=8),
        )
        popular_post = self.make_post(
            author,
            "A popular story",
            1000,
            published_at=timezone.now() - timedelta(days=2),
        )

        sent, failed = queue_post_engagement_emails()

        self.assertEqual((sent, failed), (2, 0))
        self.assertEqual(EmailDelivery.objects.filter(status="sent").count(), 2)
        self.assertEqual(len(mail.outbox), 2)
        self.assertTrue(
            EmailDelivery.objects.filter(post=old_post, kind="low_views").exists()
        )
        self.assertTrue(
            EmailDelivery.objects.filter(
                post=popular_post,
                kind="high_performance",
                recipient_email=subscriber.email,
            ).exists()
        )

        queue_post_engagement_emails()
        self.assertEqual(len(mail.outbox), 2)

    def test_payout_emails_user_admin_and_paid_confirmation(self):
        user = self.make_user("paid-creator", "creator@example.com")
        creator = CreatorProfile.objects.create(user=user, ad_balance=Decimal("300.00"))
        account = PayoutAccount.objects.create(
            creator=creator,
            bank_name="Example Bank",
            account_name="Creator Name",
            account_number="1234567890",
        )
        self.client.force_login(user)

        response = self.client.post(
            reverse("payouts"), {"request_payout": "", "amount": "125.00"}
        )

        self.assertRedirects(response, reverse("payouts"))
        payout = PayoutRequest.objects.get(creator=creator)
        self.assertEqual(len(mail.outbox), 2)
        self.assertIn("payout request", mail.outbox[0].subject.lower())
        self.assertIn("Payout request received", mail.outbox[1].subject)

        admin = self.make_user("site-admin", "admin@example.com", is_staff=True)
        self.client.force_login(admin)
        response = self.client.post(
            reverse("admin_panel_payout_action", args=[payout.pk, "paid"])
        )

        self.assertRedirects(response, reverse("admin_panel_payouts"))
        self.assertEqual(len(mail.outbox), 3)
        self.assertIn("processed", mail.outbox[2].subject.lower())
        self.assertIn("125.00", mail.outbox[2].alternatives[0][0])

    def test_over_balance_payout_does_not_send_confirmation_or_create_request(self):
        user = self.make_user("low-balance", "low-balance@example.com")
        creator = CreatorProfile.objects.create(user=user, ad_balance=Decimal("50.00"))
        PayoutAccount.objects.create(
            creator=creator,
            bank_name="Example Bank",
            account_name="Creator Name",
            account_number="1234567890",
        )
        self.client.force_login(user)

        response = self.client.post(
            reverse("payouts"), {"request_payout": "", "amount": "125.00"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(PayoutRequest.objects.filter(creator=creator).exists())
        self.assertEqual(len(mail.outbox), 0)
