# main/admin.py
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.utils.html import format_html
from .models import (
    CustomUser, Course, Lesson, Resource, 
    Enrollment, StudentProgress, KnowledgeBase, KnowledgeFolder,
    CourseMaterial, LessonMaterial, CourseIcon,
    Quiz, Question, Option, QuizAttempt, Category
)

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'icon')
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ('name',)
    fields = ('name', 'slug', 'icon')

# ============ КАСТОМНЫЙ ПОЛЬЗОВАТЕЛЬ ============
@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    list_display = ('email', 'first_name', 'last_name', 'role', 'department', 'position', 'is_staff', 'date_joined')
    list_filter = ('role', 'is_staff', 'is_superuser', 'is_active', 'department')
    search_fields = ('email', 'first_name', 'last_name', 'phone', 'department')
    
    fieldsets = (
        (None, {'fields': ('email', 'password', 'username')}),
        ('Персональная информация', {'fields': ('first_name', 'last_name', 'phone')}),
        ('Рабочая информация', {'fields': ('department', 'position')}),
        ('Роли и доступы', {'fields': ('role', 'teacher', 'is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Важные даты', {'fields': ('last_login', 'date_joined')}),
    )
    
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'username', 'password1', 'password2', 'first_name', 'last_name', 'role', 'department', 'position'),
        }),
    )
    
    ordering = ('-date_joined',)
    
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "teacher":
            kwargs["queryset"] = CustomUser.objects.filter(role='teacher')
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

# ============ КУРСЫ ============
@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'level', 'status', 'teacher', 'created_at', 'students_count')
    list_filter = ('status', 'category', 'level', 'created_at', 'teacher')
    search_fields = ('title', 'description', 'short_description', 'tags')
    prepopulated_fields = {'slug': ('title',)}
    readonly_fields = ('created_at', 'updated_at', 'published_at')
    
    fieldsets = (
        ('Основная информация', {
            'fields': ('title', 'slug', 'description', 'short_description', 'category', 'tags', 'level', 'status', 'teacher', 'icon')
        }),
        ('Медиа', {
            'fields': ('cover_image', 'promo_video'),
            'classes': ('collapse',)
        }),
        ('Даты', {
            'fields': ('created_at', 'updated_at', 'published_at'),
            'classes': ('collapse',)
        }),
    )
    
    def students_count(self, obj):
        return obj.students.count()
    students_count.short_description = 'Студентов'

# ============ ИКОНКИ КУРСОВ ============
@admin.register(CourseIcon)
class CourseIconAdmin(admin.ModelAdmin):
    list_display = ('icon', 'name', 'description')
    search_fields = ('name', 'description')

# ============ УРОКИ ============
@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ('title', 'course', 'lesson_type', 'order', 'is_free', 'views', 'resources_count')
    list_filter = ('lesson_type', 'is_free', 'course')
    search_fields = ('title', 'description', 'content', 'tags')
    ordering = ('course', 'order')
    readonly_fields = ('views',)
    
    fieldsets = (
        ('Основная информация', {
            'fields': ('course', 'title', 'lesson_type', 'description', 'content', 'tags', 'order', 'is_free')
        }),
        ('Видео', {
            'fields': ('video_url', 'video_file', 'duration', 'thumbnail'),
            'classes': ('collapse',)
        }),
        ('Материалы', {
            'fields': ('attachments',),
            'classes': ('collapse',)
        }),
        ('Статистика', {
            'fields': ('views',),
            'classes': ('collapse',)
        }),
    )
    
    def resources_count(self, obj):
        return obj.resources.count()
    resources_count.short_description = 'Материалов'

# ============ МАТЕРИАЛЫ УРОКОВ ============
@admin.register(Resource)
class ResourceAdmin(admin.ModelAdmin):
    list_display = ('title', 'lesson', 'resource_type', 'order', 'file_size_display')
    list_filter = ('resource_type', 'lesson__course')
    search_fields = ('title', 'description')
    
    @admin.display(description='Размер файла')
    def file_size_display(self, obj):
        if obj.file:
            try:
                size_kb = obj.file.size / 1024
                return f"{size_kb:.1f} KB"
            except (FileNotFoundError, OSError, ValueError):
                return "файл отсутствует"
        return "-"

# ============ ТЕСТЫ (НОВЫЕ МОДЕЛИ) ============
@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = ('lesson', 'description')
    search_fields = ('lesson__title', 'description')
    raw_id_fields = ('lesson',)

@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('quiz', 'text', 'question_type', 'order')
    list_filter = ('question_type',)
    search_fields = ('text',)

@admin.register(Option)
class OptionAdmin(admin.ModelAdmin):
    list_display = ('question', 'text', 'is_correct')

@admin.register(QuizAttempt)
class QuizAttemptAdmin(admin.ModelAdmin):
    list_display = ('student', 'quiz', 'score', 'total', 'percent', 'grade', 'completed_at')
    list_filter = ('passed',)
    search_fields = ('student__email',)
    readonly_fields = ('started_at',)

# ============ МАТЕРИАЛЫ КУРСОВ ============
@admin.register(CourseMaterial)
class CourseMaterialAdmin(admin.ModelAdmin):
    list_display = ('course', 'material', 'order', 'is_required')
    list_filter = ('course', 'is_required')
    search_fields = ('course__title', 'material__title')
    ordering = ('course', 'order')

# ============ МАТЕРИАЛЫ УРОКОВ (из базы знаний) ============
@admin.register(LessonMaterial)
class LessonMaterialAdmin(admin.ModelAdmin):
    list_display = ('lesson', 'material', 'order')
    list_filter = ('lesson__course',)
    search_fields = ('lesson__title', 'material__title')
    ordering = ('lesson', 'order')

# ============ ЗАПИСИ НА КУРСЫ ============
@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ('student', 'course', 'enrolled_at', 'is_active', 'completed', 'completed_at')
    list_filter = ('is_active', 'completed', 'enrolled_at', 'course')
    search_fields = ('student__email', 'student__first_name', 'student__last_name', 'course__title')
    raw_id_fields = ('student', 'course')
    readonly_fields = ('enrolled_at',)
    
    fieldsets = (
        ('Основная информация', {
            'fields': ('student', 'course')
        }),
        ('Статус', {
            'fields': ('is_active', 'completed', 'completed_at')
        }),
        ('Даты', {
            'fields': ('enrolled_at',),
            'classes': ('collapse',)
        }),
    )
    
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "student":
            kwargs["queryset"] = CustomUser.objects.filter(role='student')
        elif db_field.name == "course":
            kwargs["queryset"] = Course.objects.filter(status='active')
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

# ============ ПРОГРЕСС СТУДЕНТОВ ============
@admin.register(StudentProgress)
class StudentProgressAdmin(admin.ModelAdmin):
    list_display = ('student', 'lesson', 'is_completed', 'completed_at', 'last_watched')
    list_filter = ('is_completed', 'lesson__course')
    search_fields = ('student__email', 'lesson__title')
    raw_id_fields = ('student', 'lesson')
    readonly_fields = ('last_watched',)
    
    fieldsets = (
        ('Основная информация', {
            'fields': ('student', 'lesson')
        }),
        ('Прогресс', {
            'fields': ('is_completed', 'completed_at', 'watch_time')
        }),
        ('Даты', {
            'fields': ('last_watched',),
            'classes': ('collapse',)
        }),
    )

# ============ БАЗА ЗНАНИЙ ============
@admin.register(KnowledgeBase)
class KnowledgeBaseAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'file_type', 'author', 'downloads', 'views', 'created_at', 'file_preview')
    list_filter = ('category', 'file_type', 'is_public', 'created_at')
    search_fields = ('title', 'description', 'tags', 'department')
    readonly_fields = ('downloads', 'views', 'file_size', 'created_at', 'updated_at')
    raw_id_fields = ('author',)
    
    fieldsets = (
        ('Основная информация', {
            'fields': ('title', 'description', 'category', 'tags', 'department', 'folder')
        }),
        ('Файл', {
            'fields': ('file', 'file_type', 'file_size')
        }),
        ('Доступ', {
            'fields': ('is_public', 'author')
        }),
        ('Статистика', {
            'fields': ('downloads', 'views'),
            'classes': ('collapse',)
        }),
        ('Даты', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def file_preview(self, obj):
        if obj.file:
            return format_html('<a href="{}" target="_blank">📄 Открыть</a>', obj.file.url)
        return "-"
    file_preview.short_description = 'Файл'

# ============ ПАПКИ БАЗЫ ЗНАНИЙ ============
@admin.register(KnowledgeFolder)
class KnowledgeFolderAdmin(admin.ModelAdmin):
    list_display = ('name', 'parent', 'items_count')
    list_filter = ('parent',)
    search_fields = ('name', 'description')
    
    def items_count(self, obj):
        return obj.items.count()
    items_count.short_description = 'Материалов'

# ============ ДОПОЛНИТЕЛЬНЫЕ НАСТРОЙКИ ============
admin.site.site_header = "ASP-AQUA Система корпоративного обучения"
admin.site.site_title = "ASP-AQUA Админ-панель"
admin.site.index_title = "Управление системой обучения"

# Группировка моделей в админке
from django.contrib.admin import AdminSite

def get_app_list(self, request, app_label=None):
    app_dict = self._build_app_dict(request, app_label)
    
    custom_order = {
        'main': [
            'CustomUser',
            'CourseIcon',
            'Course',
            'Lesson',
            'Resource',
            'Quiz',              # <-- тесты добавлены в порядок
            'Question',
            'Option',
            'QuizAttempt',
            'KnowledgeBase',
            'KnowledgeFolder',
            'CourseMaterial',
            'LessonMaterial',
            'Enrollment',
            'StudentProgress',
        ]
    }
    
    if 'main' in app_dict:
        main_app = app_dict['main']
        if 'models' in main_app:
            ordered_models = []
            for model_name in custom_order.get('main', []):
                for model in main_app['models']:
                    if model['object_name'] == model_name:
                        ordered_models.append(model)
                        break
            
            for model in main_app['models']:
                if model['object_name'] not in custom_order.get('main', []):
                    ordered_models.append(model)
            
            main_app['models'] = ordered_models
    
    return list(app_dict.values())

admin.AdminSite.get_app_list = get_app_list

from .models import FAQ

@admin.register(FAQ)
class FAQAdmin(admin.ModelAdmin):
    list_display = ('question', 'order', 'is_active', 'created_at')
    list_filter = ('is_active',)
    search_fields = ('question', 'answer')
    ordering = ('order',)