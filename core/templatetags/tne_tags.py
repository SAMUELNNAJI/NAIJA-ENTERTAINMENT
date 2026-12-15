"""Custom template filters for TNE.

``tojson`` serialises a Python value into valid, double-quoted JSON so it can
be safely embedded in ``data-*`` attributes or ``<script type="application/json">`` blocks.
"""
import json

from django import template

register = template.Library()


@register.filter
def tojson(value):
    return json.dumps(value)


@register.filter
def friendly(value):
    """Human-relative date, e.g. '3 days ago'."""
    from django.utils import timezone
    from django.utils.timesince import timesince

    if not value:
        return ""
    return f"{timesince(value)} ago"


AD_SLOT_ORDER = ("above", "beside", "below")


@register.simple_tag
def ad_for_slot(sponsor_ads, slot):
    """Return the sponsor ad assigned to a given slot (above / beside / below).

    Each slot maps to a distinct ad so a single campaign can be sold across
    multiple inline positions instead of a single pop-up.
    """
    if slot not in AD_SLOT_ORDER:
        return None
    ads = list(sponsor_ads or [])
    index = AD_SLOT_ORDER.index(slot)
    return ads[index] if index < len(ads) else None
