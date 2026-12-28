"""Reader recommendations and personalized book previews.

Integrates the remote ``recommendation-system`` and ``personalized-preview``
AI feature packages into the Django storefront. The bridge reads the local
Django catalog and reader history (preferences, shelf, reviews, orders, cart,
and reading progress) so the engine works with the same database as the rest
of the API.
"""
