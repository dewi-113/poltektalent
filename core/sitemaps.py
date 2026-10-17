"""XML sitemaps for public (crawlable) pages of Poltektalent."""
from django.contrib.sitemaps import Sitemap
from django.urls import reverse


class StaticViewSitemap(Sitemap):
    """Hand-picked public pages that are safe and useful to index."""

    priority = 0.8
    changefreq = "weekly"

    # name -> (priority, changefreq) overrides.
    _pages = {
        "index": (1.0, "daily"),
        "about": (0.6, "monthly"),
        "faq": (0.5, "monthly"),
        "lowongan:list": (0.9, "daily"),
        "terms": (0.2, "yearly"),
        "privacy": (0.2, "yearly"),
    }

    def items(self):
        return list(self._pages.keys())

    def location(self, item):
        return reverse(item)


class LowonganSitemap(Sitemap):
    """One entry per active, still-open vacancy."""

    priority = 0.7
    changefreq = "daily"

    def items(self):
        # Imported lazily so ``core`` does not depend on feature apps at import.
        from lowongan.models import Lowongan

        return Lowongan.objects.filter(status_aktif=True).order_by("-updated_at")

    def location(self, obj):
        return reverse("lowongan:detail", args=[obj.pk])

    def lastmod(self, obj):
        return obj.updated_at


# Registry consumed by ``django.contrib.sitemaps.views.sitemap``.
sitemaps = {
    "static": StaticViewSitemap,
    "lowongan": LowonganSitemap,
}
