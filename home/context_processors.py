"""全站侧栏 / 导航所需的公共数据。"""
from django.db.models import Count, Sum

from .models import Article, Category, Photo
from .site_auth import site_user


def sidebar(request):
    """把栏目、热门文章、标签云、统计数字注入每个模板。"""
    categories = Category.objects.annotate(article_count=Count('articles'))

    hot_articles = list(
        Article.objects.select_related('category').order_by('-views')[:5]
    )

    tag_counter = {}
    for raw in Article.objects.values_list('tags', flat=True):
        for tag in (raw or '').replace('，', ',').split(','):
            tag = tag.strip()
            if tag:
                tag_counter[tag] = tag_counter.get(tag, 0) + 1
    popular_tags = sorted(tag_counter.items(), key=lambda kv: (-kv[1], kv[0]))[:12]

    stats = {
        'articles': Article.objects.count(),
        'categories': Category.objects.count(),
        'photos': Photo.objects.count(),
        'views': Article.objects.aggregate(total=Sum('views'))['total'] or 0,
    }

    site = site_user(request)
    return {
        'categories': categories,
        'hot_articles': hot_articles,
        'popular_tags': popular_tags,
        'stats': stats,
        'site_authed': site is not None,
        'site_user': site,
    }
