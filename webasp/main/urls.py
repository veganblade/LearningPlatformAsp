from django.urls import path
from . import views
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('', views.index, name='home'),
    path('courses', views.courses, name='courses'),
    path('profile', views.profile_view, name='profile'),
    path('admin-panel/', views.admin_panel, name='admin_panel'),
    path('teacher-panel/', views.teacher_panel, name='teacher_panel'),

    # ========== API МАРШРУТЫ ==========
    path('api/lesson/create/', views.api_create_lesson, name='api_create_lesson'),
    path('api/lesson/delete/', views.api_delete_lesson, name='api_delete_lesson'),
    path('api/lesson/update/', views.api_update_lesson, name='api_update_lesson'),

    path('api/course/<int:course_id>/complete/', views.mark_course_completed, name='course_complete'),
    path('api/track/material/', views.track_material_download, name='track_material'),
    path('api/user/statistics/', views.get_user_statistics, name='user_statistics'),
    path('api/course/<int:course_id>/status/', views.get_course_completion_status, name='course_status'),

    path('api/resource/create/', views.api_resource_create, name='api_resource_create'),
    path('api/resource/delete/', views.api_resource_delete, name='api_resource_delete'),
    path('api/resource/list/', views.api_resource_list, name='api_resource_list'),

    # ========== НОВЫЕ МАРШРУТЫ ДЛЯ ТЕСТОВ ==========
    # Управление тестом (преподаватель) – оставлен для обратной совместимости
    path('teacher/lesson/<int:lesson_id>/quiz/', views.quiz_manage, name='quiz_manage'),
    path('api/quiz/question/add/<int:lesson_id>/', views.quiz_question_add, name='quiz_question_add'),
    path('api/quiz/question/<int:question_id>/delete/', views.quiz_question_delete, name='quiz_question_delete'),
    path('api/quiz/option/add/<int:question_id>/', views.quiz_option_add, name='quiz_option_add'),
    path('api/quiz/option/<int:option_id>/delete/', views.quiz_option_delete, name='quiz_option_delete'),
    path('api/quiz/questions/<int:lesson_id>/', views.quiz_questions_list, name='quiz_questions_list'),

    # Прохождение теста (студент)
    path('lesson/<int:lesson_id>/quiz/', views.take_quiz, name='take_quiz'),
    path('api/quiz/submit/<int:lesson_id>/', views.submit_quiz, name='submit_quiz'),

    # Обновление вопросов и вариантов (inline редактирование в модальном окне)
    path('api/quiz/question/update/', views.api_update_question, name='api_update_question'),
    path('api/quiz/option/update/', views.api_update_option, name='api_update_option'),

    # Модальное окно управления тестом (по ID ресурса)
    path('api/resource/<int:resource_id>/quiz/manage/content/', views.api_quiz_manage_content, name='api_quiz_manage_content'),

    # ========== ОСНОВНЫЕ МАРШРУТЫ ==========
    path('teacher/course/create/', views.course_create, name='course_create'),
    path('teacher/course/<int:pk>/edit/', views.course_edit, name='course_edit'),
    path('teacher/course/<int:pk>/delete/', views.course_delete, name='course_delete'),
    path('teacher/course/<int:pk>/', views.course_detail, name='course_detail'),

    path('teacher/knowledge/create/', views.knowledge_create, name='knowledge_create'),
    path('teacher/knowledge/<int:pk>/edit/', views.knowledge_edit, name='knowledge_edit'),
    path('teacher/knowledge/<int:pk>/delete/', views.knowledge_delete, name='knowledge_delete'),
    path('teacher/folder/create/', views.folder_create, name='folder_create'),

    path('course/enroll/<int:pk>/', views.enroll_course, name='enroll_course'),

    path('course/study/<int:pk>/', views.study_course, name='study_course'),
    path('lesson/<int:pk>/', views.study_lesson, name='study_lesson'),
    path('lesson/<int:pk>/complete/', views.complete_lesson, name='complete_lesson'),
    path('api/quiz/questions/reorder/', views.api_reorder_questions, name='api_reorder_questions'),

    # ========== БАЗА ЗНАНИЙ (ПРОСМОТР) ==========
    path('knowledge/', views.knowledge_list, name='knowledge_list'),
    path('knowledge/folder/<int:folder_id>/', views.knowledge_folder_detail, name='knowledge_folder'),
    path('knowledge/<int:pk>/', views.knowledge_detail, name='knowledge_detail'),
    path('knowledge/<int:pk>/download/', views.knowledge_download, name='knowledge_download'),

    # ========== API БАЗЫ ЗНАНИЙ ==========
    path('api/knowledge/folders/', views.api_knowledge_folders, name='api_knowledge_folders'),
    path('api/knowledge/materials/', views.api_knowledge_materials, name='api_knowledge_materials'),
    path('api/knowledge/folder/<int:pk>/', views.api_knowledge_folder_detail, name='api_knowledge_folder_detail'),

    path('knowledge/<int:pk>/view/', views.knowledge_view, name='knowledge_view'),
    path('my-courses/', views.my_courses, name='my_courses'),

    path('news/', views.news_list, name='news_list'),
    path('news/<int:pk>/', views.news_detail, name='news_detail'),
    path('news/create/', views.news_create, name='news_create'),
    path('news/<int:pk>/edit/', views.news_edit, name='news_edit'),
    path('news/<int:pk>/delete/', views.news_delete, name='news_delete'),
    # API
    path('api/news/<int:news_id>/react/', views.api_news_react, name='api_news_react'),
    path('api/news/<int:news_id>/comment/', views.api_news_comment, name='api_news_comment'),
    path('api/news/<int:news_id>/comment/<int:comment_id>/delete/', views.api_news_comment_delete, name='api_news_comment_delete'),

    path('api/quiz/question/<int:question_id>/upload_image/', views.api_quiz_question_upload_image, name='api_quiz_question_upload_image'),
    path('api/quiz/question/<int:question_id>/remove_image/', views.api_quiz_question_remove_image, name='api_quiz_question_remove_image'),
    path('api/quiz/question/<int:question_id>/clear_options/', views.api_question_clear_options, name='api_question_clear_options'),

    path('video-stream/<path:file_path>/', views.video_stream, name='video_stream'),

    path('faq/', views.faq_list, name='faq'),

    path('api/notifications/', views.get_notifications, name='api_notifications'),
    path('api/notifications/all/', views.get_all_notifications, name='api_notifications_all'),
    path('api/notification/<int:notification_id>/read/', views.mark_notification_read, name='api_notification_read'),
    path('api/notifications/read-all/', views.mark_all_notifications_read, name='api_notifications_read_all'),
]


if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)