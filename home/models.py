"""博客数据模型：分类、文章、图库照片。"""
from django.conf import settings
from django.core.files.storage import default_storage
from django.core.validators import FileExtensionValidator
from django.db import models
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone

# 后台可上传的图片格式：都是浏览器能直接渲染的常见格式（含 SVG）
IMAGE_EXTENSIONS = ['jpg', 'jpeg', 'png', 'gif', 'webp', 'bmp', 'svg', 'avif','heic']
image_validator = FileExtensionValidator(
    IMAGE_EXTENSIONS,
    message='仅支持这些图片格式：' + ' / '.join(IMAGE_EXTENSIONS),
)


def resolve_image_url(value):
    """把封面 / 图库图片字段解析成能直接给 <img src> 用的地址。

    内置占位图（img/xxx.svg）走 STATIC_URL；后台上传的文件走 MEDIA_URL；
    带 http(s):// 或 / 开头的外链原样返回。模板和 JSON 接口共用这一套规则。
    """
    if not value:
        return ''
    name = str(getattr(value, 'name', value)).strip()
    if not name:
        return ''
    if name.startswith(('http://', 'https://', '//', '/')):
        return name
    if name.startswith('static/'):
        return static(name[len('static/'):])
    if name.startswith('img/'):
        return static(name)
    storage = getattr(value, 'storage', default_storage)
    try:
        return storage.url(name)
    except Exception:
        return static(name)


class Category(models.Model):
    """栏目：新闻 / 文化 / 影像 / 生活 …"""

    name = models.CharField('名称', max_length=20, unique=True)
    slug = models.SlugField('标识', max_length=30, unique=True, help_text='用于 URL，建议英文，如 news')
    intro = models.CharField('栏目简介', max_length=120, blank=True)
    order = models.PositiveIntegerField('排序', default=0, help_text='数字越小越靠前')

    class Meta:
        verbose_name = '栏目'
        verbose_name_plural = '栏目'
        ordering = ['order', 'id']

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('home:category', args=[self.slug])


class Article(models.Model):
    """博客文章。"""

    title = models.CharField('标题', max_length=120)
    slug = models.SlugField('URL 标识', max_length=140, unique=True, allow_unicode=True)
    category = models.ForeignKey(
        Category, verbose_name='所属栏目', on_delete=models.PROTECT, related_name='articles'
    )
    summary = models.CharField('摘要', max_length=220, help_text='列表页展示的一段话')
    content = models.TextField('正文', help_text='空行分段，详情页会自动拆成段落')
    # 封面两种来源：后台直接上传 cover_image（优先），或填静态占位图路径 cover
    cover_image = models.FileField(
        '封面图片', upload_to='covers/%Y/%m/', max_length=200, blank=True,
        validators=[image_validator],
        help_text='在后台直接上传图片，支持 ' + ' / '.join(IMAGE_EXTENSIONS) + '；上传后前台优先用它。',
    )
    cover = models.CharField(
        '封面路径', max_length=200, default='img/cover-1.svg', blank=True,
        help_text='内置占位图路径，如 img/cover-1.svg；没上传封面图片时用这个。',
    )
    tags = models.CharField('标签', max_length=120, blank=True, help_text='多个标签用英文逗号分隔')
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name='作者', null=True, blank=True,
        on_delete=models.SET_NULL, related_name='articles',
    )
    is_featured = models.BooleanField('首页推荐', default=False)
    views = models.PositiveIntegerField('阅读量', default=0)
    created_at = models.DateTimeField('发布时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '文章'
        verbose_name_plural = '文章'
        ordering = ['-created_at']
        indexes = [models.Index(fields=['-created_at'])]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse('home:article', args=[self.slug])

    @property
    def tag_list(self):
        return [t.strip() for t in self.tags.replace('，', ',').split(',') if t.strip()]

    @property
    def cover_url(self):
        """前台 <img src> 可直接用的封面地址（上传图走 /media/，占位图走 /static/）。"""
        return resolve_image_url(self.cover_image or self.cover) or static('img/cover-1.svg')

    @property
    def read_minutes(self):
        """粗略估算阅读时长（按每分钟 400 字）。"""
        return max(1, round(len(self.content) / 400))


class Photo(models.Model):
    """图库照片。"""

    title = models.CharField('标题', max_length=60)
    image = models.FileField(
        '图片', upload_to='images/%Y/%m/', max_length=200,
        validators=[image_validator],
        help_text='支持 ' + ' / '.join(IMAGE_EXTENSIONS) + '；文件名尽量用英文，避免中文乱码。',
    )
    description = models.CharField('说明', max_length=120, blank=True)
    category = models.ForeignKey(
        Category, verbose_name='所属栏目', null=True, blank=True,
        on_delete=models.SET_NULL, related_name='photos',
    )
    order = models.PositiveIntegerField('排序', default=0)
    created_at = models.DateTimeField('收录时间', default=timezone.now, blank=True)

    class Meta:
        verbose_name = '图库照片'
        verbose_name_plural = '图库照片'
        ordering = ['order', '-created_at']

    def __str__(self):
        return self.title

    @property
    def image_url(self):
        """前台 <img src> 可直接用的图库地址。"""
        return resolve_image_url(self.image)


class CarouselSlide(models.Model):
    """首页轮播单元：一个单元内可上传多张图片，前端按顺序自动切换。"""

    title = models.CharField('单元标题', max_length=120)
    order = models.PositiveIntegerField('排序', default=0, help_text='数字越小越靠前')
    is_active = models.BooleanField('启用', default=True)
    created_at = models.DateTimeField('添加时间', default=timezone.now, blank=True)

    class Meta:
        verbose_name = '首页轮播单元'
        verbose_name_plural = '首页轮播单元'
        ordering = ['order', 'id']

    def __str__(self):
        return self.title

    @property
    def image_url(self):
        """兼容字段：取组内第一张图片。"""
        first = self.images.first()
        return first.image_url if first else ''

    @property
    def image_count(self):
        return self.images.count()


class CarouselImage(models.Model):
    """轮播单元内的单张图片；标题可留空继承所属单元。"""

    slide = models.ForeignKey(
        CarouselSlide, verbose_name='所属单元', on_delete=models.CASCADE,
        related_name='images',
    )
    image = models.FileField(
        '图片', upload_to='banners/%Y/%m/', max_length=200,
        validators=[image_validator],
        help_text='建议横版或方图；支持 ' + ' / '.join(IMAGE_EXTENSIONS) + '。',
    )
    caption_title = models.CharField('图片标题', max_length=120, blank=True)
    order = models.PositiveIntegerField('单元内排序', default=0, help_text='数字越小越靠前')
    created_at = models.DateTimeField('添加时间', default=timezone.now, blank=True)

    class Meta:
        verbose_name = '轮播图片'
        verbose_name_plural = '轮播图片'
        ordering = ['order', 'id']

    def __str__(self):
        return '%s 图片 #%s' % (self.slide.title, self.pk)

    @property
    def image_url(self):
        return resolve_image_url(self.image)

    @property
    def title(self):
        return self.caption_title or self.slide.title
