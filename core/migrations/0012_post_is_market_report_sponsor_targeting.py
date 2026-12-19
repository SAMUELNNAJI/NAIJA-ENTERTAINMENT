from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0011_sponsorad_media_type_sponsorad_placement_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="post",
            name="is_market_report",
            field=models.BooleanField(
                default=False,
                help_text="Include this post in the dedicated Daily Market Reports page.",
            ),
        ),
        migrations.AddField(
            model_name="sponsorad",
            name="slot",
            field=models.CharField(
                blank=True,
                choices=[
                    ("", "No named page slot"),
                    ("above", "Above page content"),
                    ("beside", "Beside page content"),
                    ("below", "Below page content"),
                ],
                default="",
                max_length=8,
            ),
        ),
        migrations.AddField(
            model_name="sponsorad",
            name="target_page",
            field=models.CharField(
                choices=[
                    ("all", "All pages"),
                    ("home", "Homepage"),
                    ("article", "Article pages"),
                    ("category", "Category pages"),
                    ("markets", "Market tools"),
                    ("market_briefs", "Daily market reports"),
                ],
                default="all",
                max_length=20,
            ),
        ),
    ]
