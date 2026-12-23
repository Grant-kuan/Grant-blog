"""微信支付（Native v3）预留通道。

当前项目尚未接入微信支付商户资料，顾客端微信仍展示静态收款码。
待商户号 / appid / APIv3 密钥 / 商户私钥与证书就绪后，在此实现：

- ``native_create(order)``：调 ``POST https://api.mch.weixin.qq.com/v3/pay/transactions/native``
  统一下单，返回 ``code_url``（前端再渲染成二维码）。
- ``verify_notify(headers, body)``：用微信平台证书验签并解密回调报文。
- ``query_and_sync(order)``：以 v3 查询接口
  ``GET /v3/pay/transactions/out-trade-no/{out_trade_no}`` 兜底对账。

所需配置见 settings 中 ``WECHAT_*`` 占位项。
"""


class WechatPayError(Exception):
    """微信支付网关返回业务失败或网络异常。"""


class WechatPayConfigError(Exception):
    """微信支付商户资料未配置或不完整。"""


def _require_config():
    """校验微信支付必备配置；缺失时抛 WechatPayConfigError。"""
    from django.conf import settings

    missing = []
    if not getattr(settings, 'WECHAT_MCH_ID', ''):
        missing.append('WECHAT_MCH_ID')
    if not getattr(settings, 'WECHAT_APPID', ''):
        missing.append('WECHAT_APPID')
    if not getattr(settings, 'WECHAT_API_V3_KEY', ''):
        missing.append('WECHAT_API_V3_KEY')
    if not getattr(settings, 'WECHAT_PRIVATE_KEY_PATH', ''):
        missing.append('WECHAT_PRIVATE_KEY_PATH')
    if missing:
        raise WechatPayConfigError('微信支付未配置：' + '、'.join(missing))


def native_create(order):
    """Native 下单占位：返回 code_url。接入商户后在此请求 v3 统一下单接口。"""
    _require_config()
    raise NotImplementedError('微信 Native 下单尚未实现，待商户资料接入后补齐。')


def verify_notify(headers, body):
    """回调验签占位：接入后用微信平台证书验签并解密报文。"""
    raise NotImplementedError('微信回调验签尚未实现。')
