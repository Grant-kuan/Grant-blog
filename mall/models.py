"""商城数据模型：商品、商品详情图、顾客档案、订单与订单项。

顾客账号统一使用博客的 auth_user（登录 / 注册 / 改密都走博客账号体系），
Customer 仅作为挂在 User 上的商城档案（手机号、头像、注册时间），
订单 / 购物车 / 地址仍挂在 Customer 上，后台「商城顾客」列表可直接管理。
"""
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone
from datetime import timedelta

# 支付方式选项：key 存入订单，label 用于展示与后续网关对接
# wechat_qr / alipay_qr：页面展示商家收款码图片，顾客用对应 App 扫码付款（俗称“付款码”）
PAY_METHOD_WECHAT_QR = 'wechat_qr'
PAY_METHOD_ALIPAY_QR = 'alipay_qr'
PAY_METHODS = [
    (PAY_METHOD_WECHAT_QR, '微信付款码'),
    (PAY_METHOD_ALIPAY_QR, '支付宝（付款码）'),
]

# 已下线支付方式的历史订单展示兼容
LEGACY_PAY_METHOD_LABELS = {
    'wechat': '微信支付',
    'alipay': '支付宝',
}

# 订单状态
ORDER_PENDING = 'pending'
ORDER_PAID = 'paid'
ORDER_SHIPPED = 'shipped'
ORDER_DONE = 'done'
ORDER_CANCELLED = 'cancelled'

ORDER_STATUS = [
    (ORDER_PENDING, '待支付'),
    (ORDER_PAID, '已支付'),
    (ORDER_SHIPPED, '已发货'),
    (ORDER_DONE, '已完成'),
    (ORDER_CANCELLED, '已取消'),
]

# 待支付订单超时时间（秒）：超时未支付自动取消（视图、支付回调、定时命令共用）
PENDING_TIMEOUT_SECONDS = 300

# 快递公司选项
CARRIERS = [
    ('sf', '顺丰速运'),
    ('zt', '中通快递'),
    ('yt', '圆通速递'),
    ('yd', '韵达快递'),
    ('st', '申通快递'),
    ('jd', '京东物流'),
    ('jt', '极兔速递'),
    ('ems', '邮政EMS'),
]

# 商品卡片角标配色
BADGE_TONES = [
    ('red', '红色爆款'),
    ('green', '绿色国货'),
    ('dark', '深色榜单'),
    ('light', '浅色推荐'),
]


class Product(models.Model):
    """商城商品：名称、产品介绍、主图、价格、排序。"""

    name = models.CharField('产品名称', max_length=100)
    intro = models.TextField('产品介绍', blank=True, default='')
    image = models.ImageField('产品图片', upload_to='product/', blank=True, null=True)
    price = models.DecimalField('价格', max_digits=10, decimal_places=2, default=0)
    sort_order = models.IntegerField('排序', default=0, help_text='数字越小越靠前')
    badge = models.CharField('角标文字', max_length=30, blank=True, default='')
    badge_tone = models.CharField('角标样式', max_length=20, choices=BADGE_TONES, blank=True, default='')
    sub_line = models.CharField('副线说明', max_length=200, blank=True, default='')
    sales = models.CharField('下单人数', max_length=50, blank=True, default='')
    region = models.CharField('发货地域', max_length=20, blank=True, default='')
    tags = models.CharField('优惠/服务标签', max_length=200, blank=True, default='', help_text='多个标签用英文逗号分隔')

    class Meta:
        db_table = 'tb_product'
        verbose_name = '商城商品'
        verbose_name_plural = verbose_name
        ordering = ['sort_order', 'id']

    def __str__(self):
        return self.name

    def tag_list(self):
        return [t.strip() for t in self.tags.split(',') if t.strip()]


class ProductImage(models.Model):
    """商品详情图：一个商品可上传任意多张，详情页按排序展示。"""

    product = models.ForeignKey(
        Product, verbose_name='所属商品', on_delete=models.CASCADE,
        related_name='detail_images',
    )
    image = models.ImageField('详情图片', upload_to='product/detail/')
    caption = models.CharField('图注说明', max_length=200, blank=True, default='', help_text='展示在详情页对应图片上方的一句说明，可留空')
    sort_order = models.IntegerField('排序', default=0, help_text='数字越小越靠前')

    class Meta:
        db_table = 'tb_product_image'
        verbose_name = '商品详情图'
        verbose_name_plural = verbose_name
        ordering = ['sort_order', 'id']

    def __str__(self):
        return f'{self.product.name} - 图{self.sort_order}'


class Review(models.Model):
    """商品评价：登录顾客或游客对商品打分留言，前台按时间倒序展示。"""

    RATING_CHOICES = [(i, f'{i} 星') for i in range(1, 6)]

    product = models.ForeignKey(
        Product, verbose_name='所属商品', on_delete=models.CASCADE,
        related_name='reviews',
    )
    customer = models.ForeignKey(
        'Customer', verbose_name='评价顾客', on_delete=models.SET_NULL,
        related_name='reviews', null=True, blank=True,
    )
    nickname = models.CharField('评价人昵称', max_length=50, blank=True, default='')
    rating = models.PositiveSmallIntegerField('评分', choices=RATING_CHOICES, default=5)
    content = models.TextField('评价内容', blank=True, default='')
    is_visible = models.BooleanField('前台可见', default=True)
    created_at = models.DateTimeField('评价时间', auto_now_add=True)

    class Meta:
        db_table = 'tb_review'
        verbose_name = '商品评价'
        verbose_name_plural = verbose_name
        ordering = ['-created_at']

    def __str__(self):
        name = self.nickname or (self.customer.username if self.customer else '匿名买家')
        return f'{name} · {self.product.name} · {self.rating}星'


class Customer(models.Model):
    """商城顾客档案：一对一挂在博客账号（auth_user）上。

    用户名、邮箱、密码以 User 为准；这里只保存商城专属资料（手机号、头像）。
    博客账号首次进入商城时自动建立档案，历史数据由迁移 0022 从旧 Customer 表迁入。
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='mall_customer', verbose_name='博客账号',
    )
    phone = models.CharField('手机号', max_length=11, blank=True, default='')
    avatar = models.ImageField('头像', upload_to='avatar/', blank=True, null=True)
    created_at = models.DateTimeField('注册时间', auto_now_add=True)

    class Meta:
        db_table = 'tb_customer'
        verbose_name = '商城顾客'
        verbose_name_plural = verbose_name
        ordering = ['-created_at']

    def __str__(self):
        return self.user.username

    # ---- 兼容旧代码：用户名 / 邮箱 / 密码均代理到 User ----
    @property
    def username(self):
        return self.user.username

    @property
    def email(self):
        return self.user.email or ''

    @email.setter
    def email(self, value):
        self.user.email = value or ''

    def set_password(self, raw_password):
        self.user.set_password(raw_password)

    def check_password(self, raw_password):
        return self.user.check_password(raw_password)


class Order(models.Model):
    """订单：登录顾客下单，记录收货信息、支付方式与订单状态。"""

    order_no = models.CharField('订单编号', max_length=32, unique=True, editable=False)
    customer = models.ForeignKey(
        Customer, verbose_name='下单顾客',
        on_delete=models.PROTECT, related_name='orders',
    )
    recipient_name = models.CharField('收货人', max_length=50)
    recipient_phone = models.CharField('联系电话', max_length=20)
    recipient_address = models.CharField('收货地址', max_length=250)
    remark = models.TextField('备注', blank=True, default='')

    pay_method = models.CharField('支付方式', max_length=20, choices=PAY_METHODS, default=PAY_METHOD_WECHAT_QR)
    status = models.CharField('订单状态', max_length=20, choices=ORDER_STATUS, default=ORDER_PENDING)
    carrier = models.CharField('快递公司', max_length=20, choices=CARRIERS, blank=True, default='')
    tracking_no = models.CharField('快递单号', max_length=50, blank=True, default='')
    total_amount = models.DecimalField('订单总额', max_digits=10, decimal_places=2, default=Decimal('0.00'))
    alipay_trade_no = models.CharField('支付宝交易号', max_length=64, blank=True, default='', db_index=True)

    status_seen = models.BooleanField('状态已读', default=True, help_text='订单状态变更后是否已被下单顾客查看')
    is_deleted = models.BooleanField('顾客已删除', default=False, help_text='顾客在前端删除后置为已删除，后台仍保留记录')
    deleted_at = models.DateTimeField('删除时间', blank=True, null=True)
    admin_seen_at = models.DateTimeField('后台查看时间', blank=True, null=True)

    created_at = models.DateTimeField('下单时间', auto_now_add=True)
    paid_at = models.DateTimeField('支付时间', blank=True, null=True)
    shipped_at = models.DateTimeField('发货时间', blank=True, null=True)
    completed_at = models.DateTimeField('完成时间', blank=True, null=True)

    class Meta:
        db_table = 'tb_order'
        verbose_name = '商城订单'
        verbose_name_plural = verbose_name
        ordering = ['-created_at']

    def __str__(self):
        return self.order_no

    def get_pay_method_display(self):
        # 兼容已下线支付方式的历史订单；其余走 choices 自动生成的展示
        return dict(PAY_METHODS).get(self.pay_method) \
            or LEGACY_PAY_METHOD_LABELS.get(self.pay_method, self.pay_method)

    def is_pending_expired(self):
        """待支付且超过 PENDING_TIMEOUT_SECONDS 未支付。"""
        return self.status == ORDER_PENDING and \
            self.created_at < timezone.now() - timedelta(seconds=PENDING_TIMEOUT_SECONDS)

    def expire_if_overdue(self):
        """超时未支付则置为已取消并保存；返回是否被取消。"""
        if not self.is_pending_expired():
            return False
        self.status = ORDER_CANCELLED
        self.status_seen = True
        self.save(update_fields=['status', 'status_seen'])
        return True


def expire_pending_orders(customer=None):
    """批量取消超时仍未支付的待支付订单；可按顾客过滤，返回取消条数。"""
    cutoff = timezone.now() - timedelta(seconds=PENDING_TIMEOUT_SECONDS)
    qs = Order.objects.filter(status=ORDER_PENDING, created_at__lt=cutoff)
    if customer is not None:
        qs = qs.filter(customer=customer)
    return qs.update(status=ORDER_CANCELLED, status_seen=True)


class OrderItem(models.Model):
    """订单项：下单时快照商品名称、单价与数量，避免后续改价影响历史订单。"""

    order = models.ForeignKey(
        Order, verbose_name='所属订单', on_delete=models.CASCADE, related_name='items',
    )
    product = models.ForeignKey(
        Product, verbose_name='商品', on_delete=models.SET_NULL, null=True, blank=True,
    )
    product_name = models.CharField('商品名称快照', max_length=100)
    product_price = models.DecimalField('商品单价快照', max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField('购买数量', default=1)

    class Meta:
        db_table = 'tb_order_item'
        verbose_name = '订单项'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.product_name} × {self.quantity}'

    @property
    def subtotal(self):
        return (self.product_price or Decimal('0.00')) * (self.quantity or 0)


class CartItem(models.Model):
    """购物车项：按登录顾客暂存待结算商品。"""

    customer = models.ForeignKey(
        Customer, verbose_name='所属顾客',
        on_delete=models.CASCADE, related_name='cart_items',
    )
    product = models.ForeignKey(
        Product, verbose_name='商品', on_delete=models.CASCADE,
        related_name='cart_items',
    )
    quantity = models.PositiveIntegerField('数量', default=1)
    added_at = models.DateTimeField('加入时间', auto_now_add=True)

    class Meta:
        db_table = 'tb_cart_item'
        verbose_name = '购物车项'
        verbose_name_plural = verbose_name
        unique_together = ('customer', 'product')
        ordering = ['-added_at']

    def __str__(self):
        return f'{self.product.name} × {self.quantity}'

    @property
    def subtotal(self):
        return self.product.price * self.quantity


class Address(models.Model):
    # 收货地址簿：登录顾客可保存多个常用收货地址，支持默认地址

    customer = models.ForeignKey(
        Customer, verbose_name='所属顾客',
        on_delete=models.CASCADE, related_name='addresses',
    )
    recipient_name = models.CharField('收货人', max_length=50)
    recipient_phone = models.CharField('联系电话', max_length=20)
    province = models.CharField('省份', max_length=20, blank=True, default='')
    city = models.CharField('城市', max_length=20, blank=True, default='')
    district = models.CharField('区/县', max_length=20, blank=True, default='')
    detail_address = models.CharField('详细地址', max_length=120, blank=True, default='')
    is_default = models.BooleanField('默认地址', default=False)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        db_table = 'tb_address'
        verbose_name = '收货地址'
        verbose_name_plural = verbose_name
        ordering = ['-is_default', '-created_at']

    def __str__(self):
        return f'{self.recipient_name} {self.full_address}'

    @property
    def full_address(self):
        parts = [self.province, self.city, self.district, self.detail_address]
        return ' '.join(seg for seg in parts if seg and seg != '市辖区')


class ContactMessage(models.Model):
    """顾客来信：通过 SMTP 发到后台收件箱，再由 POP3 拉取入库；后台可查看回复。"""

    message_id = models.CharField('邮件 Message-ID', max_length=200, unique=True)
    sender_email = models.CharField('发件人邮箱', max_length=191, db_index=True)
    sender_name = models.CharField('发件人称呼', max_length=100, blank=True, default='')
    subject = models.CharField('主题', max_length=200, blank=True, default='')
    body = models.TextField('正文', blank=True, default='')
    reply_body = models.TextField('回复内容', blank=True, default='')
    replied_at = models.DateTimeField('回复时间', blank=True, null=True)
    reply_by = models.ForeignKey(
        'auth.User', verbose_name='回复人', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='contact_replies',
    )
    parent = models.ForeignKey(
        'self', verbose_name='原留言', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='replies',
    )
    received_at = models.DateTimeField('来信时间', blank=True, null=True)
    is_read = models.BooleanField('已读', default=False)
    created_at = models.DateTimeField('入库时间', auto_now_add=True)

    class Meta:
        db_table = 'tb_contact_message'
        verbose_name = '顾客来信'
        verbose_name_plural = verbose_name
        ordering = ['-received_at', '-created_at']

    def __str__(self):
        return f'{self.sender_email} · {self.subject}'

    @classmethod
    def threads_for(cls, customer):
        """某顾客的留言主线程（不含回复），按来信时间正序；顾客为空返回空列表。"""
        if customer is None:
            return []
        return list(
            cls.objects.filter(
                Q(sender_email__iexact=customer.email) | Q(sender_name__iexact=customer.username),
                parent__isnull=True,
            ).prefetch_related('replies').order_by('received_at')
        )
