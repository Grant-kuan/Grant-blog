"""取消超过 300 秒仍未支付的待支付订单（可配合计划任务定时执行）。"""
from django.core.management.base import BaseCommand

from mall.models import PENDING_TIMEOUT_SECONDS, expire_pending_orders


class Command(BaseCommand):
    help = f"超时 {PENDING_TIMEOUT_SECONDS} 秒未支付的待支付订单自动置为已取消。"

    def handle(self, *args, **options):
        count = expire_pending_orders()
        self.stdout.write(self.style.SUCCESS(f"已取消超时待支付订单 {count} 条。"))