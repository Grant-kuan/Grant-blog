"""支付宝当面付视图：出码、异步回调、订单查询兜底。

路由：
- POST /pay/alipay/precreate/<order_no>/  顾客端：下单后换取支付二维码
- POST /pay/alipay/notify/                支付宝异步通知（免登录、免 CSRF）
- POST /pay/alipay/query/<order_no>/      顾客端：主动查询支付结果（通知兜底）
"""
import logging

from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .alipay_config import AlipayConfigError
from .alipay_service import (
    AlipayGatewayError, precreate, process_notify, query_and_sync,
)
from .customer_auth import customer_required, get_customer
from .models import ORDER_PAID, ORDER_PENDING, PAY_METHODS, Order

logger = logging.getLogger('mall.alipay')


def _load_owned_order(request, order_no):
    """校验登录顾客与订单归属，返回 (order, error_response)；出错时 error_response 非空。

    这是纯 AJAX 接口，订单不存在时返回 JSON 404 而非 HTML 页面。
    """
    customer = get_customer(request)
    order = Order.objects.filter(order_no=order_no).first()
    if order is None:
        return None, JsonResponse({'ok': False, 'message': '订单不存在。'}, status=404)
    if order.customer_id != customer.id:
        return None, JsonResponse({'ok': False, 'message': '无权操作该订单。'}, status=403)
    if order.is_deleted:
        return None, JsonResponse({'ok': False, 'message': '订单已删除。'}, status=400)
    order.expire_if_overdue()
    return order, None


@customer_required
@require_POST
def alipay_precreate(request, order_no):
    """当面付预下单：返回支付宝付款码（qr_code），前端用它生成二维码供顾客扫码。"""
    order, err = _load_owned_order(request, order_no)
    if err:
        return err

    if order.status != ORDER_PENDING:
        return JsonResponse({'ok': False, 'message': '当前订单状态不可支付。'}, status=400)

    try:
        result = precreate(order)
    except AlipayConfigError as exc:
        logger.warning('支付宝配置错误：%s', exc)
        return JsonResponse({'ok': False, 'message': str(exc)}, status=503)
    except AlipayGatewayError as exc:
        logger.error('支付宝出码失败 order=%s：%s', order_no, exc)
        return JsonResponse({'ok': False, 'message': str(exc)}, status=502)
    except Exception as exc:  # 网络/SDK 未知异常
        logger.exception('支付宝出码异常 order=%s', order_no)
        return JsonResponse({'ok': False, 'message': '支付通道暂时不可用，请稍后重试。'}, status=500)

    return JsonResponse({
        'ok': True,
        'order_no': order.order_no,
        'qr_code': result['qr_code'],
        'qr_data_url': result['qr_data_url'],
        'total_amount': result['total_amount'],
    })


@csrf_exempt
def alipay_notify(request):
    """支付宝异步通知回调：验签通过后幂等落库。

    该地址必须公网可访问（https）。回调不带前端登录态，因此用 @csrf_exempt 放行。
    受理成功回纯文本 ``success``；验签/校验失败回 ``failure``，支付宝会按策略重推。
    """
    if request.method != 'POST':
        return HttpResponse('failure', content_type='text/plain; charset=utf-8')

    try:
        reply, reason = process_notify(request.POST.dict())
    except Exception as exc:  # 兜底：任何未捕获异常都不要回 HTML 500
        logger.exception('支付宝回调处理异常：%s', exc)
        return HttpResponse('failure', content_type='text/plain; charset=utf-8')

    logger.info('支付宝回调 reply=%s reason=%s', reply, reason)
    return HttpResponse(reply, content_type='text/plain; charset=utf-8')


@customer_required
def alipay_query(request, order_no):
    """查询兜底：前端轮询调用，以支付宝网关结果为准同步本地订单状态。"""
    order, err = _load_owned_order(request, order_no)
    if err:
        return err

    # 本地已是已支付，直接返回，不必再请求网关
    if order.status == ORDER_PAID:
        return JsonResponse({'ok': True, 'paid': True, 'status': order.status, 'order_no': order.order_no})

    try:
        is_paid, _raw = query_and_sync(order)
    except AlipayConfigError as exc:
        return JsonResponse({'ok': False, 'message': str(exc)}, status=503)
    except Exception as exc:
        logger.exception('支付宝查询异常 order=%s', order_no)
        return JsonResponse({'ok': False, 'message': '查询支付结果失败，请稍后重试。'}, status=500)

    order.refresh_from_db()
    return JsonResponse({
        'ok': True,
        'paid': is_paid,
        'status': order.status,
        'order_no': order.order_no,
    })


@customer_required
@require_POST
def change_pay_method(request, order_no):
    """待支付订单切换支付方式：仅本人、仅待支付可改，同步更新订单支付方式。"""
    order, err = _load_owned_order(request, order_no)
    if err:
        return err
    if order.status != ORDER_PENDING:
        return JsonResponse({'ok': False, 'message': '当前订单状态不可更换支付方式。'}, status=400)

    pay_method = (request.POST.get('pay_method') or '').strip()
    if pay_method not in dict(PAY_METHODS):
        return JsonResponse({'ok': False, 'message': '无效的支付方式。'}, status=400)

    order.pay_method = pay_method
    order.save(update_fields=['pay_method'])
    return JsonResponse({'ok': True, 'pay_method': order.pay_method})
