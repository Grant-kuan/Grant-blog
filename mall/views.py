"""商城后端辅助层。

前台页面已全部由前后端分离的 SPA（frontend/）承载，数据通过 ``/mall/api/``
JSON 接口获取；本模块只保留被 ``api.py`` 复用的业务校验、下单规则与后台统计，
不再包含服务端渲染的页面视图。
"""
import secrets
import string
import time
from datetime import datetime
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone

from . import customer_auth  # noqa: F401  保留模块入口，便于外部引用
from .models import (
    Address, ContactMessage, PAY_METHODS, CartItem, Customer,
    Order, OrderItem, Product, Review,
    ORDER_SHIPPED, ORDER_DONE, ORDER_PENDING, ORDER_PAID, ORDER_CANCELLED,
    expire_pending_orders,
)


def _gen_order_no():
    """生成唯一订单编号：时间戳 + 4 位随机数字。"""
    stamp = timezone.now().strftime('%Y%m%d%H%M%S')
    return stamp + ''.join(secrets.choice(string.digits) for _ in range(4))


def _qr_image_rel(setting_name):
    """返回收款码图片的 static 相对路径；settings 未配置或文件不存在时返回 None。"""
    rel = getattr(settings, setting_name, '')
    if rel:
        from django.contrib.staticfiles import finders
        if finders.find(rel):
            return rel
    return None


def pay_qr_images():
    """各扫码支付方式对应的收款码图片：{支付方式 code: static 相对路径或 None}。"""
    return {
        'wechat_qr': _qr_image_rel('WECHAT_QR_IMAGE'),
        'alipay_qr': _qr_image_rel('ALIPAY_QR_IMAGE'),
    }


# ---------------- 邮箱验证码（仅「修改密码」场景） ----------------

EMAIL_CODE_TTL = 300  # 验证码 5 分钟内有效
EMAIL_CODE_RESEND = 60  # 同一场景重发间隔 60 秒


def _gen_email_code():
    """生成 6 位数字邮箱验证码（使用安全随机源）。"""
    return ''.join(secrets.choice(string.digits) for _ in range(6))


def _valid_email(email):
    try:
        validate_email(email)
        return True
    except ValidationError:
        return False


def _send_email_code(request, email, purpose):
    """生成并发送邮箱验证码，绑定邮箱与用途写入会话。"""
    code = _gen_email_code()
    request.session['ev_code'] = code
    request.session['ev_email'] = email.strip().lower()
    request.session['ev_purpose'] = purpose
    request.session['ev_time'] = time.time()
    send_mail(
        subject='【个人商城】邮箱验证码',
        message=f'您的验证码是 {code}，5 分钟内有效。如非本人操作，请忽略本邮件。',
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[email.strip()],
        fail_silently=False,
    )


def _check_email_code(request, email, purpose, submitted):
    """校验验证码：邮箱、用途一致且未过期；通过后一次性作废。"""
    code = request.session.get('ev_code')
    ts = request.session.get('ev_time')
    ok = bool(
        code and submitted and submitted.strip() == code
        and request.session.get('ev_email') == email.strip().lower()
        and request.session.get('ev_purpose') == purpose
        and ts and time.time() - float(ts) <= EMAIL_CODE_TTL
    )
    if ok:
        for key in ('ev_code', 'ev_email', 'ev_purpose', 'ev_time'):
            request.session.pop(key, None)
    return ok


# ---------------- 结算 / 下单规则 ----------------

_ADDRESS_FIELDS = ('recipient_name', 'recipient_phone', 'province', 'city', 'district', 'detail_address')
# 手填地址的必填校验：(字段, 提示)
_ADDRESS_REQUIRED = (
    ('recipient_name', '请选择收货地址或填写收货人姓名。'),
    ('province', '请选择省份。'),
    ('city', '请选择城市。'),
    ('district', '请选择区/县。'),
    ('detail_address', '请填写详细地址。'),
)


class _CheckoutSource:
    """结算来源：把单件 / 购物车 / 再次购买统一成「商品行列表 + 总额 + 收尾动作」。

    lines: [(product, 商品名快照, 单价快照, 数量), ...]，三种来源共用同一建单逻辑
    error: 非空表示该来源不可结算（商品下架 / 购物车为空）
    finalize: 建单成功后在同一事务内执行（购物车模式用于清空已结算商品）
    extra: 模板渲染所需的原始对象
    """

    def __init__(self, mode, lines, error='', finalize=None, extra=None):
        self.mode = mode
        self.lines = lines
        self.error = error
        self.finalize = finalize
        self.extra = extra or {}

    @property
    def total(self):
        return sum((price * qty for _, _, price, qty in self.lines), Decimal('0.00'))


def _parse_qty(raw):
    """解析购买数量：非法值回退为 1，最小为 1。"""
    try:
        return max(1, int(raw or 1))
    except (TypeError, ValueError):
        return 1


def _resolve_checkout_source(request, customer, addresses):
    """按 购物车 → 再次购买(会话) → 单件 的优先级确定结算来源。"""
    source = (request.POST.get('source') or request.GET.get('source') or '').strip()
    if source and source != 'repurchase':
        request.session.pop('repurchase_order_no', None)

    if source == 'cart':
        items = customer.cart_items.select_related('product')
        lines = [(i.product, i.product.name, i.product.price, i.quantity) for i in items]
        return _CheckoutSource(
            'cart', lines,
            error='' if lines else '购物车为空，无法结算。',
            finalize=items.delete, extra={'items': items},
        )

    # 再次购买：从会话取回原已取消订单，带入商品快照与收货信息
    repurchase_no = request.session.get('repurchase_order_no')
    if repurchase_no:
        order = Order.objects.filter(
            order_no=repurchase_no, customer=customer, is_deleted=False,
        ).first()
        if order and order.status == ORDER_CANCELLED:
            items = list(order.items.select_related('product'))
            lines = [(i.product, i.product_name, i.product_price, i.quantity)
                     for i in items if i.product is not None]
            address_id = next(
                (a.id for a in addresses
                 if a.recipient_name == order.recipient_name
                 and a.recipient_phone == order.recipient_phone),
                None,
            )
            return _CheckoutSource(
                'repurchase', lines,
                error='' if lines else '订单中的商品已下架，无法再次购买。',
                extra={'order': order, 'items': items, 'address_id': address_id},
            )

    pid = request.POST.get('pid') or request.GET.get('pid')
    product = None
    if pid:
        try:
            product = Product.objects.filter(pk=pid).first()
        except (TypeError, ValueError):
            product = None
    qty = _parse_qty(request.POST.get('qty') or request.GET.get('qty'))
    lines = [(product, product.name, product.price, qty)] if product else []
    return _CheckoutSource(
        'single', lines,
        error='' if product else '商品不存在或已下架。',
        extra={'product': product, 'qty': qty},
    )


def _extract_address(request, addresses):
    """从表单取收货信息：address_id 命中地址簿则直接取用，否则读取手填字段。"""
    address_id = (request.POST.get('address_id') or '').strip()
    saved = next((a for a in addresses if str(a.id) == address_id), None)
    if saved:
        data = {f: getattr(saved, f) for f in _ADDRESS_FIELDS}
    else:
        data = {f: (request.POST.get(f) or '').strip() for f in _ADDRESS_FIELDS}
    data['saved'] = saved
    return data


def _address_errors(addr):
    """手填地址的必填校验；选用地址簿中的地址时无需校验。"""
    if addr['saved']:
        return []
    errors = [msg for field, msg in _ADDRESS_REQUIRED if not addr[field]]
    if not addr['recipient_phone'] or not addr['recipient_phone'].isdigit():
        errors.insert(1, '请填写正确的联系电话。')
    return errors


def _address_text(addr):
    """拼接订单上的收货地址文本（省略空的「市辖区」）。"""
    parts = [seg for seg in (addr['province'], addr['city'], addr['district'], addr['detail_address'])
             if seg and seg != '市辖区']
    return ' '.join(parts)


def _create_order(customer, src, addr, pay_method, remark, request):
    """事务内创建订单与订单项；手填地址同步存入地址簿；购物车模式清空已结算商品。"""
    with transaction.atomic():
        order = Order.objects.create(
            order_no=_gen_order_no(),
            customer=customer,
            recipient_name=addr['recipient_name'],
            recipient_phone=addr['recipient_phone'],
            recipient_address=_address_text(addr),
            remark=remark,
            pay_method=pay_method,
            total_amount=src.total,
        )
        OrderItem.objects.bulk_create([
            OrderItem(
                order=order, product=product,
                product_name=name, product_price=price, quantity=qty,
            )
            for product, name, price, qty in src.lines
        ])

        # 未选择已有地址时，将新收货地址存入地址簿（规则与个人中心一致）
        if not addr['saved']:
            set_default = request.POST.get('set_default') == 'on'
            is_default = set_default or not customer.addresses.exists()
            if is_default:
                customer.addresses.update(is_default=False)
            Address.objects.create(
                customer=customer,
                is_default=is_default,
                **{f: addr[f] for f in _ADDRESS_FIELDS},
            )

        if src.finalize:
            src.finalize()
    return order


# ---------------- 后台统计 ----------------

def admin_stats(request):
    """后台菜单「新变更」状态标：统计自上次后台查看后新增的记录（JSON），仅 staff。"""
    if not request.user.is_active or not request.user.is_staff:
        return JsonResponse({}, status=403)
    seen = request.session.get('admin_seen_at', {}) or {}
    now_ts = timezone.now().timestamp()
    tracked = {
        'order': (Order, 'created_at', Order._meta.verbose_name),
        'review': (Review, 'created_at', Review._meta.verbose_name),
        'customer': (Customer, 'created_at', Customer._meta.verbose_name),
        'contactmessage': (ContactMessage, 'received_at', ContactMessage._meta.verbose_name),
    }
    data = {}
    for key, (model, field, label) in tracked.items():
        # 首次进入以当前快照为基线，历史旧记录不挂标；之后只有新增才计入
        if key not in seen:
            seen[key] = now_ts
        last_dt = datetime.fromtimestamp(seen[key], tz=timezone.utc)
        qs = model.objects.filter(**{f'{field}__gt': last_dt})
        if key == 'order':
            qs = qs.filter(is_deleted=False)
        data[label] = qs.count()
    request.session['admin_seen_at'] = seen
    return JsonResponse(data)
