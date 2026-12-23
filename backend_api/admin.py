from django.contrib import admin
from django.db.models import F, Func, IntegerField, OuterRef, Subquery, Value
from django.utils.html import format_html, format_html_join

from .models import Account, ApiToken, BackendSettings, FinanceSnapshot, FrontendUser

admin.site.site_header = "记账本管理"
admin.site.site_title = "记账本管理"
admin.site.index_title = "数据管理"


@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    """记账本账号资料：密码 / 权限挂在 auth_user，这里只管理扩展资料。"""

    ordering = ("-created_at",)
    list_display = (
        "user",
        "phone",
        "nickname",
        "frontend_auth_type_display",
        "created_at",
        "is_active",
        "is_staff",
    )
    search_fields = ("user__username", "phone", "nickname")
    list_filter = ("user__is_active", "user__is_staff")
    readonly_fields = ("id", "created_at", "legacy_salt", "legacy_password_hash")
    fieldsets = (
        (None, {"fields": ("user", "phone", "nickname", "openid", "unionid")}),
        ("迁移兜底", {"fields": ("legacy_salt", "legacy_password_hash")}),
        ("时间", {"fields": ("created_at",)}),
    )

    def get_queryset(self, request):
        frontend_users = FrontendUser.objects.filter(phone=OuterRef("phone"))
        return super().get_queryset(request).annotate(
            frontend_auth_type=Subquery(frontend_users.values("auth_type")[:1]),
            frontend_created_at=Subquery(frontend_users.values("created_at")[:1]),
        )

    @admin.display(description="启用")
    def is_active(self, obj):
        return obj.user.is_active

    @admin.display(description="管理员")
    def is_staff(self, obj):
        return obj.user.is_staff

    @admin.display(description="前端账号类型")
    def frontend_auth_type_display(self, obj):
        choices = dict(FrontendUser._meta.get_field("auth_type").choices)
        return choices.get(obj.frontend_auth_type, "未关联")

    @admin.display(description="前端注册时间", ordering="frontend_created_at")
    def frontend_created_at_display(self, obj):
        return obj.frontend_created_at or "—"


@admin.register(FinanceSnapshot)
class FinanceSnapshotAdmin(admin.ModelAdmin):
    list_display = ("user", "snapshot_summary", "updated_at")
    search_fields = ("user__username", "user__account__phone")
    readonly_fields = ("data_preview", "updated_at")
    fields = ("user", "data_preview", "updated_at")

    class Media:
        css = {"all": ("backend_api/finance_snapshot.css",)}
        js = ("backend_api/finance_snapshot.js",)

    def get_queryset(self, request):
        # 列表页不回传大 JSON 全文：各分类条目数由数据库侧 JSON_LENGTH 算成注解，
        # 摘要直接读注解值；完整 data 仅在详情页（change 视图）按需读取。
        qs = super().get_queryset(request).select_related("user")

        for key, alias in (
            ("accounts", "cnt_accounts"),
            ("categories", "cnt_categories"),
            ("records", "cnt_records"),
            ("notes", "cnt_notes"),
        ):
            qs = qs.annotate(
                **{
                    alias: Func(
                        F("data"),
                        Value("$." + key),
                        function="JSON_LENGTH",
                        output_field=IntegerField(),
                    )
                }
            )
        # 列表不回传大 JSON；完整 data 在详情页读取。
        return qs.only("id", "user", "updated_at")

    @admin.display(description="数据概览")
    def snapshot_summary(self, obj):
        counts = {
            "accounts": getattr(obj, "cnt_accounts", 0) or 0,
            "categories": getattr(obj, "cnt_categories", 0) or 0,
            "records": getattr(obj, "cnt_records", 0) or 0,
            "notes": getattr(obj, "cnt_notes", 0) or 0,
        }
        return format_html(
            "账户 {} · 分类 {} · 账单 {} · 备忘录 {}",
            counts["accounts"],
            counts["categories"],
            counts["records"],
            counts["notes"],
        )

    @admin.display(description="前端数据")
    def data_preview(self, obj):
        data = obj.data if isinstance(obj.data, dict) else {}
        profile = data.get("profile") if isinstance(data.get("profile"), dict) else {}
        sections = []
        profile_nickname = profile.get("nickname")
        profile_motto = profile.get("motto")
        if profile_nickname or profile_motto:
            sections.append(
                self._section(
                    "个人资料",
                    ["昵称", "个性签名"],
                    [[profile_nickname or "—", profile_motto or "—"]],
                )
            )

        records = sorted(
            self._items(data, "records"),
            key=lambda item: str(item.get("date") or ""),
            reverse=True,
        )
        account_rows = [
            [
                "{} {}".format(item.get("icon", ""), item.get("name", "未命名账户")).strip(),
                self._money(item.get("balance")),
            ]
            for item in self._items(data, "accounts")
            if self._record_count(item, records, "accountId", "accountName") > 0
        ]
        if account_rows:
            sections.append(self._section("账户", ["账户", "余额"], account_rows))

        categories = self._items(data, "categories")
        for category_type, title in (("expense", "支出分类"), ("income", "收入分类")):
            category_rows = []
            for item in categories:
                if item.get("type") != category_type:
                    continue
                record_count = self._record_count(
                    item,
                    records,
                    "categoryId",
                    "categoryName",
                    category_type,
                )
                if not record_count:
                    continue
                category_name = "{} {}".format(
                    item.get("icon", ""), item.get("name", "未命名分类")
                ).strip()
                if category_type == "expense":
                    category_rows.append([category_name, record_count])
                else:
                    category_rows.append([category_name])
            if category_rows:
                headers = ["分类", "数量"] if category_type == "expense" else ["分类"]
                sections.append(self._section(title, headers, category_rows))

        record_rows = [
            [
                item.get("date") or "—",
                "收入" if item.get("type") == "income" else "支出",
                "{} {}".format(item.get("categoryIcon", ""), item.get("categoryName", "—")).strip(),
                self._money(item.get("amount")),
                item.get("accountName") or "—",
                item.get("note") or "—",
            ]
            for item in records
        ]
        if record_rows:
            sections.append(
                self._section(
                    "账单",
                    ["日期", "类型", "分类", "金额", "账户", "备注"],
                    record_rows,
                    total=len(records),
                )
            )

        budgets = data.get("budgets") if isinstance(data.get("budgets"), dict) else {}
        budget_rows = [
            [month, self._money(amount)]
            for month, amount in sorted(budgets.items())
        ]
        if budget_rows:
            sections.append(
                self._section("预算", ["月份", "预算"], budget_rows)
            )

        notes = self._items(data, "notes")
        note_rows = [
            [
                item.get("title") or "无标题",
                item.get("categoryName") or "—",
                item.get("content") or "—",
                item.get("updatedAt") or item.get("createdAt") or "—",
            ]
            for item in notes
        ]
        if note_rows:
            sections.append(
                self._section(
                    "备忘录",
                    ["标题", "分类", "内容", "更新时间"],
                    note_rows,
                    total=len(notes),
                )
            )
        return format_html(
            '<div class="grant-snapshot-preview">{}</div>',
            format_html_join("", "{}", ((section,) for section in sections)),
        )

    @staticmethod
    def _items(data, key):
        value = data.get(key)
        return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []

    @staticmethod
    def _record_count(item, records, id_field, name_field, record_type=None):
        count = 0
        for record in records:
            if record_type is not None and record.get("type") != record_type:
                continue
            item_id = item.get("id")
            if item_id and record.get(id_field) == item_id:
                count += 1
            elif item.get("name") and record.get(name_field) == item.get("name"):
                count += 1
        return count

    @staticmethod
    def _money(value):
        try:
            return "¥{:,.2f}".format(float(value or 0))
        except (TypeError, ValueError):
            return "—"

    @staticmethod
    def _section(title, headers, rows, total=None):
        if total is not None and total > len(rows):
            note = format_html('<p class="grant-snapshot-more">显示前 {} 条，共 {} 条</p>', len(rows), total)
        else:
            note = ""
        if not rows:
            body = format_html('<p class="grant-snapshot-empty">暂无数据</p>')
        else:
            header_html = format_html_join(
                "",
                "<th>{}</th>",
                ((header,) for header in headers),
            )
            row_html = format_html_join(
                "",
                "<tr>{}</tr>",
                (
                    (
                        format_html_join("", "<td>{}</td>", ((value,) for value in row)),
                    )
                    for row in rows
                ),
            )
            body = format_html(
                '<div class="grant-snapshot-table-wrap"><table class="grant-snapshot-table"><thead><tr>{}</tr></thead><tbody>{}</tbody></table></div>',
                header_html,
                row_html,
            )
        return format_html(
            '<section class="grant-snapshot-section"><h2>{}</h2>{}{}</section>',
            title,
            body,
            note,
        )


@admin.register(ApiToken)
class ApiTokenAdmin(admin.ModelAdmin):
    list_display = ("user", "created_at")
    search_fields = ("user__username", "user__account__phone")
    readonly_fields = ("key", "created_at")


@admin.register(BackendSettings)
class BackendSettingsAdmin(admin.ModelAdmin):
    list_display = ("id", "primary_user")
    autocomplete_fields = ("primary_user",)
