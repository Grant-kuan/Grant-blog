"""支付宝当面付配置与网关薄封装（适配官方 alipay-sdk-python 3.7 AOP 客户端）。

依赖：``pip install alipay-sdk-python``（安装时会带入 ``rsa`` 依赖）。

私钥/公钥既可以在 settings 里放 PEM 完整字符串（含 ``-----BEGIN/END-----``），
也可以放 ``.pem`` 文件的绝对路径；这里统一读取成字符串交给 SDK。
配置缺失时抛出 :class:`AlipayConfigError`，由视图层转换为友好提示。
"""
import json
import os

from django.conf import settings


class AlipayConfigError(Exception):
    """支付宝配置缺失或非法。"""


def _read_key(value, path, label):
    """优先用内联字符串；为空则从文件读取；两者都空则抛配置错误。"""
    if value and value.strip():
        return value.strip()
    if path and os.path.exists(path):
        with open(path, 'r', encoding='utf-8') as f:
            return f.read().strip()
    raise AlipayConfigError(f'支付宝{label}未配置：请检查 settings 环境变量或密钥文件路径。')


def _build_client():
    """按 settings 构建官方 DefaultAlipayClient，并连同支付宝公钥返回薄封装。"""
    try:
        from alipay.aop.api.AlipayClientConfig import AlipayClientConfig
        from alipay.aop.api.DefaultAlipayClient import DefaultAlipayClient
    except ImportError as exc:
        raise AlipayConfigError('未安装支付宝 SDK，请先执行：pip install alipay-sdk-python') from exc

    if not getattr(settings, 'ALIPAY_ENABLED', False):
        raise AlipayConfigError('支付宝支付未开启（ALIPAY_ENABLED=False）。')

    app_id = getattr(settings, 'ALIPAY_APP_ID', '')
    if not app_id:
        raise AlipayConfigError('支付宝 ALIPAY_APP_ID 未配置。')

    private_key = _read_key(
        settings.ALIPAY_APP_PRIVATE_KEY,
        settings.ALIPAY_APP_PRIVATE_KEY_PATH,
        '应用私钥',
    )
    public_key = _read_key(
        settings.ALIPAY_PUBLIC_KEY,
        settings.ALIPAY_PUBLIC_KEY_PATH,
        '支付宝公钥',
    )

    cfg = AlipayClientConfig()
    cfg.app_id = app_id
    cfg.sign_type = settings.ALIPAY_SIGN_TYPE
    cfg.app_private_key = private_key
    cfg.alipay_public_key = public_key
    cfg.server_url = settings.ALIPAY_GATEWAY
    cfg.charset = 'utf-8'
    cfg.timeout = settings.ALIPAY_GATEWAY_TIMEOUT

    client = DefaultAlipayClient(cfg)
    return AlipayGateway(client, public_key)


class AlipayGateway:
    """对官方客户端的薄封装：出码、查询、回调验签，统一返回解析后的 dict。"""

    def __init__(self, client, public_key):
        self._client = client
        self._public_key = public_key

    # ---- alipay.trade.precreate 当面付预下单，返回付款码 ----
    def precreate(self, biz_content, notify_url=None):
        from alipay.aop.api.request.AlipayTradePrecreateRequest import AlipayTradePrecreateRequest

        req = AlipayTradePrecreateRequest()
        req.biz_content = biz_content  # dict -> 内部 Model
        if notify_url:
            req.notify_url = notify_url
        raw = self._client.execute(req)
        return self._parse(raw, 'alipay_trade_precreate_response')

    # ---- alipay.trade.query 订单查询兜底 ----
    def query(self, out_trade_no, trade_no=None):
        from alipay.aop.api.request.AlipayTradeQueryRequest import AlipayTradeQueryRequest

        biz = {'out_trade_no': out_trade_no}
        if trade_no:
            biz['trade_no'] = trade_no
        req = AlipayTradeQueryRequest()
        req.biz_content = biz
        raw = self._client.execute(req)
        return self._parse(raw, 'alipay_trade_query_response')

    # ---- 异步通知公钥验签 ----
    def verify_notify(self, params, sign):
        from alipay.aop.api.util.SignatureUtils import get_sign_content, verify_with_rsa

        if not sign:
            return False
        content = get_sign_content(params).encode('utf-8')
        try:
            return bool(verify_with_rsa(self._public_key, content, sign))
        except Exception:
            return False

    @staticmethod
    def _parse(raw, node):
        """网关返回信封 JSON，取业务节点；解析失败则原样返回。"""
        try:
            envelope = json.loads(raw)
        except (TypeError, ValueError):
            return {}
        return envelope.get(node, envelope)


_GATEWAY = None
_GATEWAY_KEY = None


def get_alipay_client():
    """返回网关薄封装（进程内按 app_id + 网关地址缓存，避免每次请求重复读密钥、解析 PEM）。"""
    global _GATEWAY, _GATEWAY_KEY
    key = (getattr(settings, 'ALIPAY_APP_ID', ''), getattr(settings, 'ALIPAY_GATEWAY', ''))
    if _GATEWAY is None or _GATEWAY_KEY != key:
        _GATEWAY = _build_client()
        _GATEWAY_KEY = key
    return _GATEWAY