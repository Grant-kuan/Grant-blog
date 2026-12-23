"""支付宝当面付业务服务层：出码、验签、查询兜底、幂等落库。

视图层只负责取参 / 返回 JSON；所有与网关、订单状态相关的核心逻辑都在这里，
便于单元测试与复用。金额、状态、并发更新统一走数据库事务与行锁。
"""
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .alipay_config import AlipayConfigError, get_alipay_client
from .models import Order, ORDER_PAID, ORDER_PENDING

# 支付宝视为“已支付”的交易状态
PAID_TRADE_STATUS = {'TRADE_SUCCESS', 'TRADE_FINISHED'}


class AlipayGatewayError(Exception):
    """支付宝网关返回业务失败或网络/调用异常。"""

def _make_qr_data_url(content):
    """把支付码内容渲染成 PNG，返回 base64 Data URL。"""
    import base64
    import io
    import qrcode

    qr = qrcode.QRCode(box_size=8, border=2)
    qr.add_data(content)
    qr.make(fit=True)
    img = qr.make_image(fill_color='black', back_color='white')
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode('utf-8')


# ---------------- 出码：alipay.trade.precreate ----------------

def precreate(order):
    """对一笔待支付订单调用当面付预下单，返回支付二维码字符串与金额。

    :param order: 待支付的 Order 实例
    :return: dict，含 qr_code / out_trade_no / total_amount
    :raises AlipayGatewayError: 网关未返回 qr_code 时抛出
    """
    gateway = get_alipay_client()

    total_amount = f'{order.total_amount:.2f}'
    subject = f'商城订单 {order.order_no}'

    result = gateway.precreate(
        biz_content={
            'subject': subject,
            'out_trade_no': order.order_no,
            'total_amount': total_amount,
            'body': f'订单号：{order.order_no}',
            'timeout_express': settings.ALIPAY_QR_TIMEOUT,
        },
        notify_url=settings.ALIPAY_NOTIFY_URL or None,
    )

    code = result.get('code')
    qr_code = result.get('qr_code')
    if code != '10000' or not qr_code:
        msg = result.get('sub_msg') or result.get('msg') or result
        raise AlipayGatewayError(f'二维码生成失败：{msg}')

    return {
        'qr_code': qr_code,
        'qr_data_url': _make_qr_data_url(qr_code),
        'out_trade_no': order.order_no,
        'total_amount': total_amount,
    }


# ---------------- 落库：幂等把订单置为已支付 ----------------

def mark_order_paid(order, trade_no='', paid_at=None):
    """事务 + 行锁把订单置为已支付；重复回调幂等返回 False。

    :return: True 表示本次新落库；False 表示此前已支付或状态不可流转
    """
    with transaction.atomic():
        locked = Order.objects.select_for_update().get(pk=order.pk)

        if locked.status == ORDER_PAID:
            return False  # 已支付，幂等跳过
        if locked.status != ORDER_PENDING:
            return False  # 已取消/已发货等，不允许回写

        locked.status = ORDER_PAID
        locked.paid_at = paid_at or timezone.now()
        if trade_no:
            locked.alipay_trade_no = trade_no
        locked.status_seen = True
        locked.save(update_fields=['status', 'paid_at', 'alipay_trade_no', 'status_seen'])
        return True


# ---------------- 异步通知：验签 + 校验 + 落库 ----------------

def _parse_amount(raw):
    """把支付宝金额字符串解析为 Decimal；非法返回 None。"""
    try:
        return Decimal(str(raw))
    except (InvalidOperation, TypeError, ValueError):
        return None


def process_notify(post_data):
    """处理支付宝异步通知（notify_url）。

    流程：提取并剥离 sign / sign_type -> 公钥验签 -> 校验交易状态 ->
    匹配订单 -> 校验金额 -> 幂等落库。

    :param post_data: request.POST 的字典（QueryDict 可用 dict() 转换）
    :return: (reply, reason)
        reply: 'success' 表示已受理；'failure' 表示验签/校验失败，需人工排查。
        注意：支付宝要求受理成功回纯文本 ``success``，否则会按策略重复推送。
    """
    params = dict(post_data)
    sign = params.pop('sign', None)
    params.pop('sign_type', None)

    try:
        gateway = get_alipay_client()
    except AlipayConfigError as exc:
        # 配置问题属于服务端错误，不回 success，避免支付宝反复重试也无法恢复
        return 'failure', f'配置错误：{exc}'

    if not sign:
        return 'failure', '缺少签名参数 sign'

    # 公钥验签：验签不通过一律视为伪造通知，拒绝处理
    if not gateway.verify_notify(params, sign):
        return 'failure', '验签失败'

    trade_status = params.get('trade_status')
    out_trade_no = params.get('out_trade_no')
    trade_no = params.get('trade_no', '')
    total_amount_raw = params.get('total_amount')

    # 非支付成功的终态（如关闭、撤销）不改动订单，回 success 终止推送
    if trade_status not in PAID_TRADE_STATUS:
        return 'success', f'交易状态为 {trade_status}，非支付成功，忽略'

    order = Order.objects.filter(order_no=out_trade_no).first()
    if not order:
        return 'failure', f'订单不存在：{out_trade_no}'

    # 金额一致性校验，防止被篡改的通知把其他金额订单置为已支付
    notify_amount = _parse_amount(total_amount_raw)
    if notify_amount is not None and notify_amount != order.total_amount:
        return 'failure', (
            f'金额不一致：订单 {order.total_amount}，通知 {notify_amount}'
        )

    mark_order_paid(order, trade_no=trade_no)
    return 'success', '订单已支付'


# ---------------- 查询兜底：notify 丢失时主动对账 ----------------

def query_and_sync(order):
    """主动调用 alipay.trade.query 查询单笔订单，并按结果同步本地状态。

    用于前端轮询兜底：异步通知延迟或丢失时，以支付宝网关结果为准。

    :return: (is_paid, raw_result)
        is_paid: 网关确认已支付且本地已（或已处于）已支付
        raw_result: 网关原始返回，便于前端/日志排查
    """
    # 非支付宝渠道（如微信静态码订单）没有支付宝交易号，不再向支付宝网关查询
    if not (order.alipay_trade_no or (order.pay_method or '').startswith('alipay')):
        return order.status == ORDER_PAID, None

    gateway = get_alipay_client()
    result = gateway.query(
        out_trade_no=order.order_no,
        trade_no=order.alipay_trade_no or None,
    )

    if result.get('code') != '10000':
        return False, result

    if result.get('trade_status') in PAID_TRADE_STATUS:
        mark_order_paid(order, trade_no=result.get('trade_no', ''))
        return True, result

    return False, result