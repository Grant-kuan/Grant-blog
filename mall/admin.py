from django.contrib import admin
from django.conf import settings
from django.core.mail import EmailMessage
from django.core.exceptions import ValidationError
from django.db.models import Sum
from django.utils.html import format_html
from django.utils import timezone

from .models import (
    Address, CartItem, ContactMessage, Customer, Order, OrderItem, Product, ProductImage, Review,
    ORDER_PAID, ORDER_SHIPPED, ORDER_DONE, ORDER_CANCELLED,
)


class MarkAdminSeenMixin:
    """打开对应后台列表后，记录查看时间，用于清除菜单「新变更」状态标。"""
    admin_seen_key = None

    def changelist_view(self, request, extra_context=None):
        if self.admin_seen_key:
            seen = request.session.get('admin_seen_at', {}) or {}
            seen[self.admin_seen_key] = timezone.now().timestamp()
            request.session['admin_seen_at'] = seen
        return super().changelist_view(request, extra_context=extra_context)



class ProductImageInline(admin.TabularInline):
    """商品编辑页内联管理详情图。"""

    model = ProductImage
    extra = 1
    fields = ('caption', 'image', 'sort_order')
    ordering = ('sort_order', 'id')


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('image_thumb', 'badge', 'name', 'price', 'sort_order')
    list_display_links = ('name',)
    list_editable = ('price', 'sort_order')
    search_fields = ('name', 'intro')
    ordering = ('sort_order', 'id')
    inlines = [ProductImageInline]
    fields = ('name', 'intro', 'image', 'price', 'sort_order',
              'badge', 'badge_tone', 'sub_line', 'sold_qty', 'region', 'tags')
    readonly_fields = ('sold_qty',)

    @admin.display(description='已售件数')
    def sold_qty(self, obj):
        q = OrderItem.objects.filter(product=obj).exclude(order__status='cancelled').aggregate(
            q=Sum('quantity'))['q'] or 0
        return f'{q} 件'

    @admin.display(description='产品图片')
    def image_thumb(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="width:64px;height:64px;object-fit:cover;border-radius:6px;">',
                obj.image.url,
            )
        return '—'


@admin.register(Customer)
class CustomerAdmin(MarkAdminSeenMixin, admin.ModelAdmin):
    """商城顾客：账号统一为博客 auth_user，这里只管理商城档案（手机号 / 头像）。

    用户名 / 邮箱 / 密码在「注册用户」(User) 后台维护；博客账号登录商城后自动出现在此列表。
    """

    admin_seen_key = 'customer'
    list_display = ('avatar_thumb', 'username', 'email', 'phone', 'order_count', 'date_joined')
    search_fields = ('user__username', 'user__email', 'phone')
    readonly_fields = ('user', 'date_joined')
    fields = ('user', 'phone', 'avatar', 'date_joined')

    @admin.display(description='头像')
    def avatar_thumb(self, obj):
        if obj.avatar:
            return format_html(
                '<img src="{}" style="width:40px;height:40px;object-fit:cover;border-radius:50%;">',
                obj.avatar.url,
            )
        return '—'

    @admin.display(description='订单数')
    def order_count(self, obj):
        return obj.orders.filter(is_deleted=False).count()

    @admin.display(description='注册时间')
    def date_joined(self, obj):
        return obj.user.date_joined



@admin.register(ContactMessage)
class ContactMessageAdmin(MarkAdminSeenMixin, admin.ModelAdmin):
    """顾客来信：后台查看、回复，未读标红，支持批量已读。"""

    admin_seen_key = 'contactmessage'
    list_display = ('subject', 'thread', 'sender_name', 'sender_email', 'reply_status', 'received_at', 'status_label')
    list_filter = ('is_read', 'replied_at', 'received_at')
    search_fields = ('sender_email', 'sender_name', 'subject', 'body', 'reply_body')
    readonly_fields = ('message_id', 'sender_name', 'sender_email', 'subject', 'body',
                      'received_at', 'created_at', 'replied_at', 'reply_by', 'parent')
    fields = ('sender_name', 'sender_email', 'subject', 'body', 'parent',
              'reply_body', 'replied_at', 'reply_by')
    ordering = ('-received_at',)
    actions = ['mark_read']

    @admin.display(description='线程')
    def thread(self, obj):
        if obj.parent:
            return format_html('↳ 回复：{}', obj.parent.subject)
        return '—'

    @admin.display(description='回复状态')
    def reply_status(self, obj):
        if obj.replied_at:
            return format_html('<span style="color:#1f5f52;font-weight:600;">已回复</span>')
        return format_html('<span style="color:#b23c33;font-weight:600;">未回复</span>')

    @admin.display(description='状态')
    def status_label(self, obj):
        if obj.is_read:
            return '已读'
        return format_html('<span style="color:#b23c33;font-weight:600;">未读</span>')

    @admin.action(description='标记为已读')
    def mark_read(self, request, queryset):
        queryset.update(is_read=True)

    def save_model(self, request, obj, form, change):
        old_reply = (form.initial.get('reply_body') or '').strip()
        new_reply = (obj.reply_body or '').strip()
        if new_reply and new_reply != old_reply:
            mail_body = (
                f"尊敬的{obj.sender_name or '顾客'}：\n\n{new_reply}\n\n—— 个人商城客服"
            )
            thread_headers = {}
            if obj.parent:
                thread_headers = {'In-Reply-To': obj.parent.message_id, 'References': obj.parent.message_id}
            email_msg = EmailMessage(
                subject=f"Re: {obj.subject or '商城来信'}",
                body=mail_body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[obj.sender_email],
                reply_to=[settings.MAILBOX_RECEIVER],
                headers=thread_headers,
            )
            try:
                email_msg.send(fail_silently=False)
            except Exception as exc:
                raise ValidationError(f'回信邮件发送失败，请检查 SMTP 配置：{exc}')
            obj.replied_at = timezone.now()
            obj.reply_by = request.user
        elif not new_reply:
            obj.replied_at = None
            obj.reply_by = None
        if change:
            obj.is_read = True
        super().save_model(request, obj, form, change)


class OrderItemInline(admin.TabularInline):
    """订单详情页内联展示订单项快照。"""

    model = OrderItem
    extra = 0
    fields = ('product_name', 'product_price', 'quantity', 'item_subtotal')
    readonly_fields = ('product_name', 'product_price', 'quantity', 'item_subtotal')
    can_delete = False

    @admin.display(description='小计')
    def item_subtotal(self, obj):
        if not obj.product_price:
            return '—'
        return f'{obj.product_price * obj.quantity:.2f}'


@admin.register(Order)
class OrderAdmin(MarkAdminSeenMixin, admin.ModelAdmin):
    admin_seen_key = 'order'
    list_display = ('order_no', 'customer', 'recipient_name', 'recipient_phone',
                    'pay_method', 'status_label', 'total_amount', 'created_at')
    list_filter = ('status', 'pay_method', 'is_deleted', 'created_at')
    search_fields = ('order_no', 'recipient_name', 'recipient_phone', 'customer__user__username')
    readonly_fields = ('order_no', 'customer', 'total_amount', 'created_at', 'paid_at', 'shipped_at', 'completed_at', 'deleted_at', 'admin_seen_at')
    fields = ('order_no', 'customer', 'recipient_name', 'recipient_phone', 'recipient_address',
              'remark', 'pay_method', 'status', 'carrier', 'tracking_no',
              'total_amount', 'paid_at', 'shipped_at', 'completed_at', 'created_at',
              'deleted_at', 'admin_seen_at')
    inlines = [OrderItemInline]

    def change_view(self, request, object_id, form_url='', extra_context=None):
        # 管理员后台打开订单详情时记录查看时间，前端据此展示「已收到订单」步骤
        obj = self.get_object(request, object_id)
        if obj is not None and obj.admin_seen_at is None:
            obj.admin_seen_at = timezone.now()
            obj.save(update_fields=['admin_seen_at'])
        return super().change_view(request, object_id, form_url, extra_context)

    @admin.display(description='订单状态')
    def status_label(self, obj):
        if obj.is_deleted:
            return format_html(
                '<span style="color:#7f8c8d;font-weight:600;">已删除</span>',
            )
        # 已支付、已完成状态在后台列表中以红色加粗展示
        if obj.status in ('paid', 'done'):
            return format_html(
                '<span style="color:#c0392b;font-weight:600;">{}</span>',
                obj.get_status_display(),
            )
        return obj.get_status_display()

    def save_model(self, request, obj, form, change):
        if change:
            old_status = form.initial.get('status')
            now = timezone.now()
            # 填写快递公司即视为发货：自动置为已发货（已完成/已取消不被覆盖）
            new_carrier = (obj.carrier or '').strip()
            if new_carrier and old_status not in (ORDER_DONE, ORDER_CANCELLED):
                obj.status = ORDER_SHIPPED
            if obj.status == ORDER_SHIPPED and old_status != ORDER_SHIPPED:
                obj.shipped_at = now
            elif obj.status == ORDER_DONE and old_status != ORDER_DONE:
                obj.completed_at = now
            if obj.status not in (ORDER_SHIPPED, ORDER_DONE):
                obj.shipped_at = None
            if obj.status != ORDER_DONE:
                obj.completed_at = None
            # 状态被后台改动后，对下单顾客标记为未读，前端导航显示红点
            if old_status != obj.status:
                obj.status_seen = False
        super().save_model(request, obj, form, change)

    # 已支付、已发货订单不允许在后台删除（保留交易与履约记录）
    DELETE_BLOCKED_STATUSES = (ORDER_PAID, ORDER_SHIPPED)

    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.status in self.DELETE_BLOCKED_STATUSES:
            return False
        return super().has_delete_permission(request, obj)

    def get_deleted_objects(self, objs, request):
        # 批量/单条删除确认页不纳入不可删除订单，避免其权限状态污染整批删除判定
        blocked = self.DELETE_BLOCKED_STATUSES
        if hasattr(objs, 'exclude'):
            objs = objs.exclude(status__in=blocked)
        else:
            objs = [o for o in objs if o.status not in blocked]
        return super().get_deleted_objects(objs, request)

    def delete_queryset(self, request, queryset):
        blocked = queryset.filter(status__in=self.DELETE_BLOCKED_STATUSES)
        if blocked.exists():
            self.message_user(
                request,
                f'已支付、已发货的订单不可删除，已跳过 {blocked.count()} 条。',
                level='warning',
            )
        deletable = queryset.exclude(status__in=self.DELETE_BLOCKED_STATUSES)
        super().delete_queryset(request, deletable)

    def has_add_permission(self, request):
        return False


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ('customer', 'product', 'quantity', 'added_at')
    list_filter = ('added_at',)
    search_fields = ('customer__user__username', 'product__name')
    readonly_fields = ('added_at',)


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ('customer', 'recipient_name', 'recipient_phone', 'full_address', 'is_default')
    search_fields = ('customer__user__username', 'recipient_name', 'recipient_phone')
    list_filter = ('is_default',)
    readonly_fields = ('customer',)

@admin.register(Review)
class ReviewAdmin(MarkAdminSeenMixin, admin.ModelAdmin):
    """商品评价：后台查看/隐藏，星级与内容留痕。"""

    admin_seen_key = 'review'
    list_display = ('product', 'customer', 'rating_stars', 'content_short', 'is_visible', 'created_at')
    list_filter = ('is_visible', 'rating', 'created_at')
    search_fields = ('product__name', 'customer__user__username', 'content')
    list_editable = ('is_visible',)
    readonly_fields = ('created_at',)

    @admin.display(description='评分')
    def rating_stars(self, obj):
        return '★' * obj.rating + '☆' * (5 - obj.rating)

    @admin.display(description='内容')
    def content_short(self, obj):
        return (obj.content[:30] + '…') if len(obj.content) > 30 else obj.content
