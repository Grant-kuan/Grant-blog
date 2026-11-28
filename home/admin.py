import secrets
import string

from django.conf import settings
from django.contrib import admin, messages
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.core.mail import send_mail
from django.utils.html import format_html

from .models import Article, CarouselImage, CarouselSlide, Category, Photo

User = get_user_model()

# 随机密码字符集：去掉容易看错的 0/O、1/l，仍同时含字母和数字
PASSWORD_ALPHABET = 'abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ23456789'


def _generate_random_password(length=12):
    return ''.join(secrets.choice(PASSWORD_ALPHABET) for _ in range(length))

# Django 默认已注册用户模型；先卸载再换成站点自己的用户列表配置。
# 注意：密码只保存哈希，后台任何位置都不显示、也无法还原明文。
admin.site.unregister(User)


@admin.register(User)
class BlogUserAdmin(BaseUserAdmin):
    """注册用户列表：只展示账号、邮箱、状态和时间，不展示密码明文。"""

    list_display = ('username', 'email', 'is_staff', 'is_active', 'date_joined', 'last_login')
    list_filter = ('is_staff', 'is_active', 'date_joined')
    search_fields = ('username', 'email')
    ordering = ('-date_joined',)
    actions = ('reset_random_password',)

    @admin.action(description='重置为随机密码并邮件通知用户')
    def reset_random_password(self, request, queryset):
        """给选中的用户生成 12 位随机密码，邮件发送；不把明文回显到后台。"""
        sent, skipped = [], []

        for user in queryset:
            if not user.email:
                skipped.append('%s（无邮箱）' % user.username)
                continue

            raw_password = _generate_random_password()
            user.set_password(raw_password)
            user.save(update_fields=['password'])
            # Django 会话里存了密码哈希摘要，改密后旧会话自动失效，无需额外清理。

            subject = '【匡·博客】密码已重置'
            body = (
                '你好，%s：\n\n'
                '管理员已为你重置博客密码。你的新随机密码是：\n\n'
                '    %s\n\n'
                '请尽快登录并在个人中心修改为自己记得住的密码。\n'
                '如果这不是你本人操作，请联系站点管理员。\n\n'
                '—— 匡·博客'
            ) % (user.username, raw_password)

            try:
                send_mail(
                    subject, body, settings.DEFAULT_FROM_EMAIL, [user.email],
                    fail_silently=False,
                )
                sent.append(user.username)
            except Exception:
                skipped.append('%s（邮件发送失败）' % user.username)

        if sent:
            self.message_user(
                request,
                '已为 %d 位用户重置随机密码并发送邮件：%s' % (len(sent), '、'.join(sent)),
                level=messages.SUCCESS,
            )
        if skipped:
            self.message_user(
                request,
                '以下用户未处理：%s' % '、'.join(skipped),
                level=messages.WARNING,
            )


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'order', 'article_total')
    prepopulated_fields = {'slug': ('name',)}
    ordering = ('order',)

    @admin.display(description='文章数')
    def article_total(self, obj):
        return obj.articles.count()


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ('thumb', 'title', 'category', 'author', 'views', 'is_featured', 'created_at')
    list_filter = ('category', 'is_featured', 'created_at')
    search_fields = ('title', 'summary', 'content', 'tags')
    list_editable = ('is_featured',)
    fieldsets = (
        ('基础信息', {'fields': ('title', 'slug', 'category', 'author', 'tags')}),
        ('展示内容', {'fields': ('summary', 'cover_image', 'cover', 'content', 'is_featured')}),
    )

    @admin.display(description='封面')
    def thumb(self, obj):
        if not obj.cover_url:
            return '—'
        return format_html(
            '<img src="{}" style="height:44px;width:66px;object-fit:cover;border-radius:4px">',
            obj.cover_url,
        )


@admin.register(Photo)
class PhotoAdmin(admin.ModelAdmin):
    list_display = ('thumb', 'title', 'category', 'order', 'created_at')
    list_filter = ('category',)
    search_fields = ('title', 'description')

    @admin.display(description='预览')
    def thumb(self, obj):
        if not obj.image_url:
            return '—'
        return format_html(
            '<img src="{}" style="height:44px;width:66px;object-fit:cover;border-radius:4px">',
            obj.image_url,
        )


class CarouselImageInline(admin.TabularInline):
    model = CarouselImage
    extra = 3
    fields = ('image', 'caption_title', 'order')
    verbose_name = '轮播图片'
    verbose_name_plural = '轮播图片'


@admin.register(CarouselSlide)
class CarouselSlideAdmin(admin.ModelAdmin):
    list_display = ('thumb', 'title', 'image_count', 'order', 'is_active', 'created_at')
    list_editable = ('order', 'is_active')
    list_filter = ('is_active', 'created_at')
    search_fields = ('title', 'images__caption_title')
    inlines = [CarouselImageInline]
    fieldsets = (
        ('单元信息', {'fields': ('title',)}),
        ('发布设置', {'fields': ('order', 'is_active')}),
    )

    @admin.display(description='图片数')
    def image_count(self, obj):
        return obj.image_count

    @admin.display(description='预览')
    def thumb(self, obj):
        if not obj.image_url:
            return '—'
        return format_html(
            '<img src="{}" style="height:44px;width:88px;object-fit:cover;border-radius:4px">',
            obj.image_url,
        )
