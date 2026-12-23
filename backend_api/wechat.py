"""微信小程序登录对接：code 换取 openid / unionid（jscode2session）。

仅使用 Python 标准库，不引入额外 HTTP 依赖。AppID / AppSecret 由 Django
settings 从环境变量注入，这里不硬编码任何凭证。
"""

import json
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings

CODE2SESSION_URL = "https://api.weixin.qq.com/sns/jscode2session"
REQUEST_TIMEOUT = 8


class WechatAuthError(Exception):
    """微信登录流程中的可预期错误，detail 可直接返回给前端。"""

    def __init__(self, detail, errcode=None):
        super().__init__(detail)
        self.detail = detail
        self.errcode = errcode


def code2session(code):
    """用 uni.login 返回的 code 换取微信会话信息。

    返回 {"openid": str, "unionid": str, "session_key": str}；
    配置缺失、code 无效或微信服务异常时抛出 WechatAuthError。
    """
    appid = settings.WECHAT_APPID
    secret = settings.WECHAT_APPSECRET
    if not appid or not secret:
        raise WechatAuthError("微信登录未配置 AppID / AppSecret")
    if not code:
        raise WechatAuthError("缺少微信登录凭证 code")

    query = urllib.parse.urlencode(
        {
            "appid": appid,
            "secret": secret,
            "js_code": code,
            "grant_type": "authorization_code",
        }
    )
    url = f"{CODE2SESSION_URL}?{query}"

    try:
        with urllib.request.urlopen(url, timeout=REQUEST_TIMEOUT) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as error:
        raise WechatAuthError("微信服务暂时不可用，请稍后重试") from error

    errcode = payload.get("errcode")
    if errcode not in (None, 0):
        raise WechatAuthError(
            payload.get("errmsg") or "微信登录凭证无效",
            errcode=errcode,
        )

    openid = (payload.get("openid") or "").strip()
    if not openid:
        raise WechatAuthError("微信登录未返回 openid")

    return {
        "openid": openid,
        "unionid": (payload.get("unionid") or "").strip(),
        "session_key": (payload.get("session_key") or "").strip(),
    }
