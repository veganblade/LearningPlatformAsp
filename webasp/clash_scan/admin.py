from django.contrib import admin
from .models import ClashJob, ClashTest, ClashResult, ClashFilterRule


@admin.register(ClashJob)
class ClashJobAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'original_filename', 'file_type', 'status', 'total_clashes', 'created_at')
    list_filter = ('status', 'file_type')
    search_fields = ('original_filename', 'user__email')
    readonly_fields = ('created_at', 'parsed_at')


@admin.register(ClashTest)
class ClashTestAdmin(admin.ModelAdmin):
    list_display = ('id', 'job', 'name', 'total')
    search_fields = ('name',)


@admin.register(ClashResult)
class ClashResultAdmin(admin.ModelAdmin):
    list_display = ('id', 'test', 'status', 'distance', 'item1', 'item2')
    list_filter = ('status',)
    search_fields = ('item1', 'item2', 'guid1', 'guid2')


@admin.register(ClashFilterRule)
class ClashFilterRuleAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'user', 'name',
        'disc1_contains', 'disc2_contains',
        'condition', 'tolerance_mm',
        'action', 'priority', 'is_active',
    )
    list_filter = ('condition', 'action', 'is_active')
    search_fields = ('name', 'disc1_contains', 'disc2_contains')