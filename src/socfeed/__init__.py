"""socfeed — list recent public posts from profiles, or discover via search/hashtag.

Separate runtime from ``socmeta`` (single-post metadata).

  profile URL / @handle → recent posts
                        → optional --enrich via socmeta (per-post metrics)
  search / hashtag      → discover posts (TikTok first)
"""

from .discover import discover_posts, discover_posts_many
from .profile import profile_posts, profile_posts_many

__version__ = "0.1.1"
__all__ = [
    "profile_posts",
    "profile_posts_many",
    "discover_posts",
    "discover_posts_many",
    "__version__",
]
