"""图形验证码：登录用 6 位数字，注册/重置用 6 位字母+数字，渲染成 PNG。

验证码存在 session 里（登录 login_captcha、注册 register_captcha），
表单校验通过后立即作废，避免同一张图被反复使用。
"""
import io
import random
import secrets

from PIL import Image, ImageDraw, ImageFont

LOGIN_LENGTH = 6
LOGIN_CHARSET = '0123456789'
REGISTER_LENGTH = 6
# 去掉容易看错的 I、O、0、1，降低“输对了却被判错”的概率
REGISTER_CHARSET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'

CODE_LENGTH = LOGIN_LENGTH          # 兼容旧引用
IMG_WIDTH = 124
IMG_HEIGHT = 46
SESSION_KEY = 'login_captcha'
REGISTER_SESSION_KEY = 'register_captcha'
RESET_SESSION_KEY = 'reset_captcha'

# 每种验证码的长度、字符集与中文名称
CODE_SPECS = {
    SESSION_KEY: {
        'length': LOGIN_LENGTH,
        'charset': LOGIN_CHARSET,
        'name': '数字验证码',
        'mode': 'digits',
    },
    REGISTER_SESSION_KEY: {
        'length': REGISTER_LENGTH,
        'charset': REGISTER_CHARSET,
        'name': '字母+数字验证码',
        'mode': 'alnum',
    },
    RESET_SESSION_KEY: {
        'length': REGISTER_LENGTH,
        'charset': REGISTER_CHARSET,
        'name': '字母+数字验证码',
        'mode': 'alnum',
    },
}

# 字体按平台依次尝试，找不到就退回 Pillow 内置字体
_FONT_CANDIDATES = (
    r'C:\Windows\Fonts\arialbd.ttf',
    r'C:\Windows\Fonts\arial.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
    '/System/Library/Fonts/Supplemental/Arial Bold.ttf',
)

# 字符配色（与站点配色一致，保证对比度）
_CHAR_COLORS = (
    (22, 71, 64),
    (31, 95, 82),
    (60, 74, 69),
    (150, 78, 42),
)

_BG = (250, 247, 240)


def new_code(length=LOGIN_LENGTH, charset=LOGIN_CHARSET):
    """生成验证码（用 secrets，避免可预测）。"""
    return ''.join(secrets.choice(charset) for _ in range(length))


def ensure_code(request, key=SESSION_KEY, force=False):
    """保证 session 里有验证码；force=True 时强制换一张。"""
    spec = CODE_SPECS.get(key, CODE_SPECS[SESSION_KEY])
    code = request.session.get(key)
    if code and len(code) != spec['length']:
        force = True                      # 长度变了（旧版本的码）直接换新
    if force or not code:
        code = new_code(spec['length'], spec['charset'])
        request.session[key] = code
    return code


def clear_code(request, key=SESSION_KEY):
    request.session.pop(key, None)


def _load_font(size):
    for path in _FONT_CANDIDATES:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 10.1
        return ImageFont.load_default()


def render(code, width=IMG_WIDTH, height=IMG_HEIGHT):
    """把验证码渲染成 PNG 字节流。"""
    # 字母比数字宽；位数越多字号越小，避免相邻字符挤在一起
    if any(ch.isalpha() for ch in code):
        font = _load_font(24 if len(code) > 4 else 26)
    else:
        font = _load_font(24 if len(code) > 4 else 30)
    image = Image.new('RGB', (width, height), _BG)
    draw = ImageDraw.Draw(image)

    # 背景干扰线
    for _ in range(3):
        x1 = random.randint(-10, width // 3)
        y1 = random.randint(0, height)
        x2 = random.randint(width // 2, width + 10)
        y2 = random.randint(0, height)
        draw.line([(x1, y1), (x2, y2)], fill=(214, 224, 218), width=1)

    # 噪点
    for _ in range(46):
        x = random.randint(0, width - 1)
        y = random.randint(0, height - 1)
        draw.point((x, y), fill=(random.randint(170, 215),) * 3)

    # 逐位绘制，带轻微旋转与上下抖动
    slot = (width - 12) / max(len(code), 1)
    for index, char in enumerate(code):
        glyph = Image.new('RGBA', (36, 50), (0, 0, 0, 0))
        glyph_draw = ImageDraw.Draw(glyph)
        bbox = glyph_draw.textbbox((0, 0), char, font=font)
        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]
        glyph_draw.text(
            ((36 - text_w) / 2 - bbox[0], (50 - text_h) / 2 - bbox[1]),
            char,
            font=font,
            fill=_CHAR_COLORS[index % len(_CHAR_COLORS)] + (255,),
        )
        glyph = glyph.rotate(random.uniform(-13, 13))
        offset_x = int(6 + slot * index + (slot - 36) / 2 + random.randint(-2, 2))
        offset_y = random.randint(0, 5)
        image.paste(glyph, (offset_x, offset_y), glyph)

    buffer = io.BytesIO()
    image.save(buffer, format='PNG', optimize=True)
    return buffer.getvalue()
