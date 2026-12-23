"""把已通过审核但尚未生成正式文章的投稿补齐发布到前台。

幂等：已有对应文章的投稿会同步内容，不会重复创建。

用法（在 blog 项目根目录）：
    python manage.py promote_submissions
"""
from django.core.management.base import BaseCommand

from home.models import Submission


class Command(BaseCommand):
    help = '补齐已通过审核投稿对应的前台文章'

    def handle(self, *args, **options):
        done = 0
        skipped = 0
        subs = Submission.objects.filter(
            status=Submission.STATUS_APPROVED
        ).select_related('category')

        for sub in subs:
            article = sub.publish_to_article()
            if article:
                done += 1
            else:
                skipped += 1

        self.stdout.write(self.style.SUCCESS(
            '处理完成：发布/同步 %d 篇%s。' % (done, '，跳过 %d 篇（无可用栏目）' % skipped if skipped else '')
        ))
