"""商城 JSON API：前后端分离后的纯接口层。

约定（与 home/api.py 保持一致）：
- 所有接口返回 JSON，字段用 snake_case；认证走 Session Cookie，POST 需带 X-CSRFToken；
- 成功：``{"ok": true, ...}``；失败：``{"ok": false, "message": "...", "errors": {字段: [提示]}}``；
- 受保护接口未登录返回 401，而不是跳转到登录页。

业务校验与下单逻辑复用 ``views.py`` 中抽出的辅助函数，模板页面与 API 走同一套规则，
避免两套实现互相漂移。
"""
import json
import re
import time
import uuid
from decimal import Decimal
from functools import wraps

from django.conf import settings
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.models import User
from django.core.mail import EmailMessage
from django.db.models import Q, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from . import views
from .customer_auth import LOGIN_URL, REGISTER_URL, get_customer, logout_customer
from .models import (
    Address, CartItem, ContactMessage, Order, Product, Review,
    PAY_METHODS, ORDER_PENDING, ORDER_PAID, ORDER_SHIPPED, ORDER_DONE, ORDER_CANCELLED,
)

CART_ZERO = Decimal('0.00')


# ---------------------------------------------------------------- 基础工具

def _payload(request):
    """同时接受 JSON body 和表单编码。"""
    if request.content_type and 'application/json' in request.content_type:
        try:
            data = json.loads(request.body.decode('utf-8') or '{}')
        except (ValueError, UnicodeDecodeError):
            return {}
        return data if isinstance(data, dict) else {}
    return request.POST


def _fail(message, errors=None, status=400):
    return JsonResponse({'ok': False, 'message': message, 'errors': errors or {}}, status=status)


def api_customer_required(view):
    """前端登录校验：未登录返回 401 JSON（不做页面跳转）。"""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if get_customer(request) is None:
            return _fail('请先登录。', status=401)
        return view(request, *args, **kwargs)

    return wrapper


def _img(field):
    """ImageField 转 URL；未上传或字段为空返回 None。"""
    if not field:
        return None
    try:
        return field.url
    except ValueError:
        return None


def _dt(value):
    return value.strftime('%Y-%m-%d %H:%M') if value else None


# ---------------------------------------------------------------- 序列化

def _product(product, detail=False):
    data = {
        'id': product.id,
        'name': product.name,
        'intro': product.intro,
        'image': _img(product.image),
        'price': f'{product.price:.2f}',
        'badge': product.badge,
        'badge_tone': product.badge_tone,
        'sub_line': product.sub_line,
        'sales': product.sales,
        'region': product.region,
        'tags': product.tag_list(),
        'sold': getattr(product, 'sold', 0) or 0,
    }
    if detail:
        data['detail_images'] = [
            {'id': img.id, 'image': _img(img.image), 'caption': img.caption or '', 'sort_order': img.sort_order}
            for img in product.detail_images.order_by('sort_order', 'id')
        ]
    return data


def _review(review):
    customer = review.customer
    username = review.nickname or (customer.username if customer else '') or '匿名买家'
    return {
        'id': review.id,
        'username': username,
        'avatar': _img(customer.avatar) if customer else '',
        'rating': review.rating,
        'content': review.content,
        'created_at': _dt(review.created_at),
    }


def _cart_item(item):
    return {
        'id': item.id,
        'product_id': item.product_id,
        'name': item.product.name,
        'image': _img(item.product.image),
        'price': f'{item.product.price:.2f}',
        'quantity': item.quantity,
        'subtotal': f'{item.subtotal:.2f}',
    }


def _address(address):
    return {
        'id': address.id,
        'recipient_name': address.recipient_name,
        'recipient_phone': address.recipient_phone,
        'province': address.province,
        'city': address.city,
        'district': address.district,
        'detail_address': address.detail_address,
        'full_address': address.full_address,
        'is_default': address.is_default,
    }


def _order_item(item):
    return {
        'product_id': item.product_id,
        'product_name': item.product_name,
        'product_price': f'{item.product_price:.2f}',
        'quantity': item.quantity,
        'subtotal': f'{item.subtotal:.2f}',
        'image': _img(item.product.image) if item.product else None,
    }


def _order(order):
    return {
        'order_no': order.order_no,
        'status': order.status,
        'status_label': order.get_status_display(),
        'pay_method': order.pay_method,
        'pay_method_label': order.get_pay_method_display(),
        'total_amount': f'{order.total_amount:.2f}',
        'remark': order.remark,
        'recipient_name': order.recipient_name,
        'recipient_phone': order.recipient_phone,
        'recipient_address': order.recipient_address,
        'carrier': order.carrier,
        'carrier_label': order.get_carrier_display(),
        'tracking_no': order.tracking_no,
        'created_at': _dt(order.created_at),
        'admin_seen_at': _dt(order.admin_seen_at),
        'paid_at': _dt(order.paid_at),
        'shipped_at': _dt(order.shipped_at),
        'completed_at': _dt(order.completed_at),
        'items': [_order_item(item) for item in order.items.all()],
        'actions': {
            'can_cancel': order.status in (ORDER_PENDING, ORDER_PAID),
            'can_confirm': order.status == ORDER_SHIPPED,
            'can_rebuy': order.status == ORDER_CANCELLED,
            'can_delete': order.status in (ORDER_CANCELLED, ORDER_DONE),
        },
    }


def _thread_reply(reply):
    return {
        'subject': reply.subject,
        'body': reply.body,
        'received_at': _dt(reply.received_at),
    }


def _thread(message):
    return {
        'message_id': message.message_id,
        'sender_name': message.sender_name,
        'subject': message.subject,
        'body': message.body,
        'received_at': _dt(message.received_at),
        'reply_body': message.reply_body,
        'replied_at': _dt(message.replied_at),
        'replies': [_thread_reply(reply) for reply in message.replies.all()],
    }


# ---------------------------------------------------------------- 商品 / 支付方式

@require_GET
def products(request):
    """商品列表：含真实销量汇总与标签。"""
    queryset = Product.objects.all().annotate(
        sold=Sum('orderitem__quantity', filter=~Q(orderitem__order__status='cancelled'))
    )
    return JsonResponse({
        'ok': True,
        'total': queryset.count(),
        'products': [_product(p) for p in queryset],
    })


@require_GET
def product_detail(request, pid):
    """商品详情：主图、详情图、评价列表与平均分。"""
    product = get_object_or_404(
        Product.objects.annotate(
            sold=Sum('orderitem__quantity', filter=~Q(orderitem__order__status='cancelled'))),
        pk=pid,
    )
    reviews = list(product.reviews.filter(is_visible=True).order_by('-created_at'))
    avg_rating = round(sum(r.rating for r in reviews) / len(reviews), 1) if reviews else 0
    data = _product(product, detail=True)
    data['reviews'] = [_review(r) for r in reviews]
    data['avg_rating'] = avg_rating
    return JsonResponse({'ok': True, 'product': data})


@require_GET
def pay_methods(request):
    """可选支付方式与对应收款码配置（静态码模式）。"""
    return JsonResponse({
        'ok': True,
        'pay_methods': [{'code': code, 'label': label} for code, label in PAY_METHODS],
        'qr_images': views.pay_qr_images(),
    })


# ---------------------------------------------------------------- 认证
# 账号体系与博客（home）统一：登录 / 注册 / 重置密码走博客 /api/auth/*，
# 商城侧只读取博客前台登录态（site_user），并维护商城档案（手机号 / 头像 / 改密验证）。

@ensure_csrf_cookie
@require_GET
def me(request):
    """当前登录顾客；同时下发 csrftoken cookie。"""
    customer = get_customer(request)
    if customer is None:
        return JsonResponse({'ok': True, 'authenticated': False})

    cart_count = customer.cart_items.aggregate(total=Sum('quantity'))['total'] or 0
    order_unseen_count = customer.orders.filter(status_seen=False).count()
    return JsonResponse({
        'ok': True,
        'authenticated': True,
        'customer': {
            'username': customer.username,
            'email': customer.email,
            'phone': customer.phone,
            'avatar': _img(customer.avatar),
        },
        'login_url': LOGIN_URL,
        'register_url': REGISTER_URL,
        'cart_count': cart_count,
        'order_unseen_count': order_unseen_count,
    })


@require_POST
def logout_api(request):
    """退出登录：与博客共用同一会话，一并清除。"""
    logout_customer(request)
    return JsonResponse({'ok': True, 'authenticated': False, 'message': '已退出登录。'})


@require_POST
def email_code_api(request):
    """发送邮箱验证码：商城只保留「修改密码」场景（发到当前账号绑定邮箱）。"""
    data = _payload(request)
    purpose = (data.get('purpose') or '').strip()
    if purpose != 'change':
        return _fail('注册 / 重置密码请前往博客登录页操作。')

    customer = get_customer(request)
    if customer is None or not customer.email:
        return _fail('当前账号未绑定邮箱，无法验证。')
    email = customer.email

    # 重发间隔限制，避免频繁发信
    last_ts = request.session.get('ev_time')
    if last_ts and request.session.get('ev_purpose') == purpose \
            and time.time() - float(last_ts) < views.EMAIL_CODE_RESEND:
        return _fail('验证码已发送，请 60 秒后再试。', status=429)

    try:
        views._send_email_code(request, email, purpose)
    except Exception:
        for key in ('ev_code', 'ev_email', 'ev_purpose', 'ev_time'):
            request.session.pop(key, None)
        return _fail('邮件发送失败，请稍后重试。', status=500)

    return JsonResponse({'ok': True, 'message': '验证码已发送至邮箱。'})


@api_customer_required
@require_POST
def profile_save(request):
    """保存基础资料：登录邮箱（写回博客账号）与手机号（商城档案）；用户名不可改。"""
    customer = get_customer(request)
    user = customer.user
    data = _payload(request)
    email = (data.get('email') or '').strip()
    phone = (data.get('phone') or '').strip()

    errors = {}
    if email and not views._valid_email(email):
        errors['email'] = ['请输入正确的邮箱地址。']
    elif email and User.objects.filter(email__iexact=email).exclude(pk=user.pk).exists():
        errors['email'] = ['该邮箱已被其他账号使用。']
    if phone and not re.fullmatch(r'1[3-9]\d{9}', phone):
        errors['phone'] = ['请填写正确的 11 位手机号。']
    if errors:
        return _fail('资料信息有误，请按提示修改。', errors)

    if email != (user.email or ''):
        user.email = email
        user.save(update_fields=['email'])
    customer.phone = phone
    customer.save(update_fields=['phone'])
    return JsonResponse({
        'ok': True,
        'message': '基础信息已保存。',
        'customer': {'username': customer.username, 'email': customer.email, 'phone': customer.phone},
    })


@api_customer_required
@require_POST
def password_change(request):
    """修改密码：校验原密码 + 邮箱验证码，两次新密码一致后更新到博客账号。"""
    customer = get_customer(request)
    user = customer.user
    data = _payload(request)
    old_password = data.get('password_old') or ''
    new_password = data.get('password_new') or ''
    confirm = data.get('password_confirm') or ''
    email_code = (data.get('email_code') or '').strip()

    errors = {}
    if not customer.email:
        errors['email_code'] = ['当前账号未绑定邮箱，无法通过邮箱验证。']
    elif not views._check_email_code(request, customer.email, 'change', email_code):
        errors['email_code'] = ['邮箱验证码错误或已过期，请重新获取。']
    if not user.check_password(old_password):
        errors['password_old'] = ['原密码不正确。']
    if len(new_password) < 8:
        errors['password_new'] = ['新密码长度至少 8 位。']
    elif new_password == old_password:
        errors['password_new'] = ['新密码不能与原密码相同。']
    if new_password != confirm:
        errors['password_confirm'] = ['两次输入的新密码不一致。']

    if errors:
        return _fail('修改密码失败，请按提示修改。', errors)

    user.set_password(new_password)
    user.save(update_fields=['password'])
    # 刷新会话认证哈希，避免改密后当前登录态立即失效
    update_session_auth_hash(request, user)
    return JsonResponse({'ok': True, 'message': '密码修改成功。'})


# ---------------------------------------------------------------- 购物车

@api_customer_required
@require_GET
def cart_list(request):
    customer = get_customer(request)
    items = list(customer.cart_items.select_related('product'))
    total = sum((i.product.price * i.quantity for i in items), CART_ZERO)
    return JsonResponse({
        'ok': True,
        'items': [_cart_item(i) for i in items],
        'total': f'{total:.2f}',
    })


@api_customer_required
@require_POST
def cart_add(request):
    """加入购物车：同商品累加数量，上限 99。"""
    data = _payload(request)
    pid = data.get('pid')
    try:
        qty = max(1, min(99, int(data.get('qty', '1'))))
    except (TypeError, ValueError):
        qty = 1

    product = Product.objects.filter(pk=pid).first()
    if product is None:
        return _fail('商品不存在或已下架。', status=404)

    customer = get_customer(request)
    item, created = CartItem.objects.get_or_create(
        customer=customer, product=product, defaults={'quantity': qty},
    )
    if not created:
        item.quantity = min(99, item.quantity + qty)
        item.save(update_fields=['quantity'])

    return JsonResponse({'ok': True, 'message': f'已将「{product.name}」加入购物车。'})


@api_customer_required
@require_POST
def cart_update(request):
    """调整数量：加一 / 减一 / 直接改数量，减到 0 自动移除。"""
    data = _payload(request)
    customer = get_customer(request)
    item = CartItem.objects.filter(pk=data.get('item_id'), customer=customer).first()
    if item is None:
        return _fail('购物车项不存在。', status=404)

    action = data.get('action')
    if action == 'minus':
        item.quantity -= 1
    elif action == 'plus':
        item.quantity += 1
    else:
        try:
            item.quantity = int(data.get('quantity', item.quantity))
        except (TypeError, ValueError):
            pass

    if item.quantity <= 0:
        item.delete()
        return JsonResponse({'ok': True, 'message': '已从购物车移除。'})

    item.quantity = min(99, item.quantity)
    item.save(update_fields=['quantity'])
    return JsonResponse({'ok': True, 'item': _cart_item(item)})


@api_customer_required
@require_POST
def cart_remove(request):
    data = _payload(request)
    customer = get_customer(request)
    CartItem.objects.filter(pk=data.get('item_id'), customer=customer).delete()
    return JsonResponse({'ok': True, 'message': '已从购物车移除。'})


# ---------------------------------------------------------------- 收货地址

@api_customer_required
@require_GET
def address_list(request):
    customer = get_customer(request)
    return JsonResponse({'ok': True, 'addresses': [_address(a) for a in customer.addresses.all()]})


@api_customer_required
@require_POST
def address_save(request):
    """新增或编辑收货地址。"""
    data = _payload(request)
    customer = get_customer(request)
    addr_id = data.get('addr_id') or ''
    address = Address.objects.filter(pk=addr_id, customer=customer).first() if addr_id else None

    recipient_name = (data.get('recipient_name') or '').strip()
    recipient_phone = (data.get('recipient_phone') or '').strip()
    province = (data.get('province') or '').strip()
    city = (data.get('city') or '').strip()
    district = (data.get('district') or '').strip()
    detail_address = (data.get('detail_address') or '').strip()
    set_default = data.get('set_default') in (True, 'on', 'true', '1')

    errors = {}
    if not recipient_name:
        errors['recipient_name'] = ['请填写收货人姓名。']
    if not re.fullmatch(r'1[3-9]\d{9}', recipient_phone):
        errors['recipient_phone'] = ['请填写正确的 11 位手机号。']
    if not province or not city or not district:
        errors['district'] = ['请选择完整的所在地区。']
    if not detail_address:
        errors['detail_address'] = ['请填写详细地址。']
    if errors:
        return _fail('请按提示填写地址。', errors)

    if address is None:
        address = Address(customer=customer)
    address.recipient_name = recipient_name
    address.recipient_phone = recipient_phone
    address.province = province
    address.city = city
    address.district = district
    address.detail_address = detail_address

    if set_default or not customer.addresses.exists():
        customer.addresses.update(is_default=False)
        address.is_default = True
    address.save()
    return JsonResponse({'ok': True, 'address': _address(address)})


@api_customer_required
@require_POST
def address_set_default(request, addr_id):
    customer = get_customer(request)
    address = Address.objects.filter(pk=addr_id, customer=customer).first()
    if address is None:
        return _fail('地址不存在或无权操作。', status=404)
    customer.addresses.update(is_default=False)
    address.is_default = True
    address.save(update_fields=['is_default'])
    return JsonResponse({'ok': True, 'address': _address(address)})


@api_customer_required
@require_POST
def address_delete(request, addr_id):
    customer = get_customer(request)
    address = Address.objects.filter(pk=addr_id, customer=customer).first()
    if address is None:
        return _fail('地址不存在或无权操作。', status=404)
    was_default = address.is_default
    address.delete()
    if was_default:
        first = customer.addresses.first()
        if first is not None:
            first.is_default = True
            first.save(update_fields=['is_default'])
    return JsonResponse({'ok': True, 'message': '收货地址已删除。'})


# ---------------------------------------------------------------- 订单

def _owned_order(request, order_no):
    """取当前顾客本人未删除的订单；返回 (order, error_response)。"""
    customer = get_customer(request)
    order = Order.objects.filter(order_no=order_no, is_deleted=False).first()
    if order is None or order.customer_id != customer.id:
        return None, _fail('订单不存在或无权操作。', status=404)
    order.expire_if_overdue()
    return order, None


@api_customer_required
@require_GET
def order_list(request):
    customer = get_customer(request)
    views.expire_pending_orders(customer)
    orders = customer.orders.filter(is_deleted=False).select_related().prefetch_related('items__product')
    customer.orders.filter(is_deleted=False, status_seen=False).update(status_seen=True)
    return JsonResponse({'ok': True, 'orders': [_order(o) for o in orders]})


@api_customer_required
@require_POST
def order_create(request):
    """结算下单：复用模板页同一套来源解析、地址校验与建单事务。"""
    customer = get_customer(request)
    data = _payload(request)
    # 既有结算辅助从 request.POST 取参，这里把 JSON body 合并进可变 POST
    if data:
        request.POST = request.POST.copy()
        request.POST.update(data)

    addresses = list(customer.addresses.all())
    source = views._resolve_checkout_source(request, customer, addresses)
    addr = views._extract_address(request, addresses)
    pay_method = request.POST.get('pay_method') or ''
    remark = (request.POST.get('remark') or '').strip()

    errors = []
    if pay_method not in dict(PAY_METHODS):
        errors.append('请选择有效的支付方式。')
    errors.extend(views._address_errors(addr))
    if source.error:
        errors.append(source.error)
    if errors:
        return _fail('请按提示提交订单。', {'non_field': errors})

    order = views._create_order(customer, source, addr, pay_method, remark, request)
    request.session.pop('repurchase_order_no', None)
    return JsonResponse({
        'ok': True,
        'order_no': order.order_no,
        'order': _order(order),
    })


@api_customer_required
@require_GET
def order_detail(request, order_no):
    order, err = _owned_order(request, order_no)
    if err:
        return err
    return JsonResponse({'ok': True, 'order': _order(order)})


@api_customer_required
@require_POST
def order_confirm(request, order_no):
    order, err = _owned_order(request, order_no)
    if err:
        return err
    if order.status != ORDER_SHIPPED:
        return _fail('当前订单状态不可确认收货。')
    order.status = ORDER_DONE
    order.completed_at = timezone.now()
    order.status_seen = True
    order.save(update_fields=['status', 'completed_at', 'status_seen'])
    return JsonResponse({'ok': True, 'message': '已确认收货，订单完成。', 'order': _order(order)})


@api_customer_required
@require_POST
def order_cancel(request, order_no):
    order, err = _owned_order(request, order_no)
    if err:
        return err
    if order.status not in (ORDER_PENDING, ORDER_PAID):
        return _fail('当前订单状态不可取消。')
    order.status = ORDER_CANCELLED
    order.status_seen = True
    order.save(update_fields=['status', 'status_seen'])
    return JsonResponse({'ok': True, 'message': '订单已取消。', 'order': _order(order)})


@api_customer_required
@require_POST
def order_repurchase(request, order_no):
    order, err = _owned_order(request, order_no)
    if err:
        return err
    if order.status != ORDER_CANCELLED:
        return _fail('当前订单不可再次购买。')
    if not order.items.exists():
        return _fail('订单中没有可购买的商品。')
    request.session['repurchase_order_no'] = order.order_no
    return JsonResponse({
        'ok': True,
        'message': '已带入原商品，可在结算页确认下单。',
        'order_no': order.order_no,
    })


@api_customer_required
@require_POST
def order_delete(request, order_no):
    order, err = _owned_order(request, order_no)
    if err:
        return err
    if order.status not in (ORDER_CANCELLED, ORDER_DONE):
        return _fail('当前订单状态不可删除。')
    order.is_deleted = True
    order.deleted_at = timezone.now()
    order.save(update_fields=['is_deleted', 'deleted_at'])
    return JsonResponse({'ok': True, 'message': '订单已删除。'})


# ---------------------------------------------------------------- 评价 / 留言

@api_customer_required
@require_POST
def review_create(request, pid):
    """顾客或游客对商品打分留言；登录用户重复提交覆盖原有评价。"""
    customer = get_customer(request)
    product = get_object_or_404(Product, pk=pid)
    data = _payload(request)

    try:
        rating = int(data.get('rating', '5'))
    except (TypeError, ValueError):
        rating = 5
    if rating not in range(1, 6):
        rating = 5
    content = (data.get('content') or '').strip()
    if not content:
        return _fail('请填写评价内容后再提交。')

    if customer is not None:
        nickname = customer.username
        review, created = Review.objects.get_or_create(
            product=product, customer=customer,
            defaults={'rating': rating, 'content': content, 'nickname': nickname},
        )
        if not created:
            review.rating = rating
            review.content = content
            review.nickname = nickname
            review.is_visible = True
            review.save()
    else:
        nickname = (data.get('nickname') or '').strip()[:50] or '匿名买家'
        review = Review.objects.create(
            product=product, customer=None, nickname=nickname,
            rating=rating, content=content, is_visible=True,
        )
    return JsonResponse({'ok': True, 'message': '评价提交成功，感谢你的反馈！', 'review': _review(review)})


@require_GET
def contact_list(request):
    customer = get_customer(request)
    threads = ContactMessage.threads_for(customer)
    return JsonResponse({'ok': True, 'threads': [_thread(m) for m in threads]})


@require_POST
def contact_submit(request):
    """提交留言：先校验，邮件发到后台收件箱并同步入库。"""
    data = _payload(request)
    sender_name = (data.get('sender_name') or '').strip()
    sender_email = (data.get('sender_email') or '').strip()
    subject = (data.get('subject') or '').strip()
    body = (data.get('body') or '').strip()

    errors = {}
    if not sender_name:
        errors['sender_name'] = ['请填写称呼。']
    if not views._valid_email(sender_email):
        errors['sender_email'] = ['请填写正确的邮箱地址。']
    if not subject:
        errors['subject'] = ['请填写留言主题。']
    if not body:
        errors['body'] = ['请填写留言内容。']
    if errors:
        return _fail('请按提示填写留言。', errors)

    mail_body = (
        f'来信人：{sender_name} <{sender_email}>\n'
        f'主题：{subject}\n\n{body}'
    )
    receiver = getattr(settings, 'MAILBOX_RECEIVER', '')
    try:
        EmailMessage(
            subject=f'【商城来信】{subject}',
            body=mail_body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[receiver],
            reply_to=[sender_email],
        ).send(fail_silently=False)
    except Exception:
        return _fail('邮件发送失败，请稍后重试。', status=502)

    ContactMessage.objects.create(
        message_id=uuid.uuid4().hex,
        sender_email=sender_email,
        sender_name=sender_name,
        subject=subject,
        body=body,
        received_at=timezone.now(),
    )
    return JsonResponse({'ok': True, 'message': '留言已提交，我们会尽快通过邮箱回复您。'})


# ---------------------------------------------------------------- CSRF

@ensure_csrf_cookie
@require_GET
def csrf(request):
    """下发 csrftoken cookie，供后续 POST 携带 X-CSRFToken。"""
    from django.middleware.csrf import get_token
    return JsonResponse({'ok': True, 'csrfToken': get_token(request)})
