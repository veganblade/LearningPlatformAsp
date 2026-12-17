# main/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
import json
from datetime import datetime, timedelta
from django.db.models import Count, Sum, Q
from django.template.loader import render_to_string
from django.http import FileResponse

from django.contrib.auth import logout as auth_logout
from django.contrib.auth.views import LoginView
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.views.decorators.http import require_GET, require_POST
from .forms import (
    CustomLoginForm,
    ProfileEditForm,
    AdminProfileEditForm,
    CourseForm,
    LessonForm,
    ResourceForm,
    KnowledgeBaseForm,
    KnowledgeFolderForm,
    CourseStatusForm,
    QuickLessonForm,
    QuizForm,
)

from .models import (
    CustomUser,
    Course,
    Lesson,
    Resource,
    KnowledgeBase,
    KnowledgeFolder,
    Enrollment,
    StudentProgress,
    CourseCompletion,
    MaterialDownload,
    Quiz,
    Question,
    Option,
    QuizAttempt,
    Category,
)

import os
import re
from django.utils import timezone
import mimetypes
from django.db.models import Prefetch
from urllib.parse import quote
from django.conf import settings
from django.urls import reverse

# ==================== ГЛАВНАЯ СТРАНИЦА ====================

def index(request):
    """Главная страница"""
    active_courses = Course.objects.filter(status="active").order_by("title")[:12]
    all_courses = Course.objects.filter(status="active")

    context = {
        "active_courses": active_courses,
        "all_courses": all_courses,
        "courses_count": all_courses.count(),
    }

    return render(request, "main/homeIndex.html", context)


def courses(request):
    active_courses = Course.objects.filter(status="active")
    
    category_filter = request.GET.get('category')
    if category_filter:
        active_courses = active_courses.filter(category=category_filter)
    
    level_filter = request.GET.get('level')
    if level_filter:
        active_courses = active_courses.filter(level=level_filter)
    
    active_courses = active_courses.order_by("-created_at")
    
    # Получаем все категории, исключая NULL и пустые строки
    categories_raw = Course.objects.filter(
        status="active"
    ).exclude(
        category__isnull=True
    ).exclude(
        category__exact=''
    ).values_list('category', flat=True).distinct()
    
    # Нормализуем: удаляем пробелы по краям, приводим к нижнему регистру для группировки
    categories_dict = {}
    for cat in categories_raw:
        if cat and cat.strip():
            normalized = cat.strip().lower()
            if normalized not in categories_dict:
                categories_dict[normalized] = cat.strip()
    
    categories = sorted(categories_dict.values())
    
    completed_course_ids = []
    if request.user.is_authenticated and request.user.is_student():
        completed_course_ids = CourseCompletion.objects.filter(
            student=request.user
        ).values_list('course_id', flat=True)
    
    enrolled_course_ids = []
    if request.user.is_authenticated and request.user.is_student():
        enrolled_course_ids = Enrollment.objects.filter(
            student=request.user, course__in=active_courses, is_active=True
        ).values_list("course_id", flat=True)

    context = {
        "courses": active_courses,
        "categories": categories,
        "total_courses": active_courses.count(),
        "enrolled_course_ids": list(enrolled_course_ids),
        "completed_course_ids": list(completed_course_ids),
        "selected_category": category_filter,
        "selected_level": level_filter,
    }
    return render(request, "main/coursesIndex.html", context)


# ==================== ЛИЧНЫЙ КАБИНЕТ ====================

@login_required
def profile_view(request):
    """Личный кабинет пользователя"""
    user = request.user

    active_tasks = []
    if user.is_student():
        enrollments = Enrollment.objects.filter(student=user, is_active=True, completed=False)
        for enrollment in enrollments:
            course = enrollment.course
            lessons = course.lessons.all().order_by('order')
            first_incomplete_lesson = None
            for lesson in lessons:
                progress = StudentProgress.objects.filter(student=user, lesson=lesson).first()
                if not progress or not progress.is_completed:
                    first_incomplete_lesson = lesson
                    break
            if first_incomplete_lesson:
                total_lessons = lessons.count()
                completed_lessons = StudentProgress.objects.filter(
                    student=user, lesson__course=course, is_completed=True
                ).count()
                progress_percent = int((completed_lessons / total_lessons) * 100) if total_lessons > 0 else 0

                image_url = None
                if first_incomplete_lesson.thumbnail:
                    image_url = first_incomplete_lesson.thumbnail.url
                elif course.cover_image:
                    image_url = course.cover_image.url

                active_tasks.append({
                    'course': course,
                    'lesson': first_incomplete_lesson,
                    'teacher': course.teacher,
                    'teacher_email': course.teacher.email,
                    'progress': progress_percent,
                    'course_title': course.title,
                    'lesson_title': first_incomplete_lesson.title,
                    'teacher_full_name': course.teacher.get_full_name_display(),
                    'image_url': image_url,
                })

    my_courses = []
    if user.is_student():
        enrollments = Enrollment.objects.filter(student=user, is_active=True).select_related('course')
        for enrollment in enrollments:
            course = enrollment.course
            lessons = course.lessons.all().order_by('order')
            total_lessons = lessons.count()
            completed_lessons = StudentProgress.objects.filter(
                student=user, lesson__course=course, is_completed=True
            ).count()
            progress_percent = int((completed_lessons / total_lessons) * 100) if total_lessons > 0 else 0

            if progress_percent == 100:
                status_display = 'Курс пройден'
                badge_class = 'status-completed'
            elif progress_percent > 0:
                status_display = 'В процессе'
                badge_class = 'status-active'
            else:
                status_display = 'Не начат'
                badge_class = 'status-not-started'

            my_courses.append({
                'course': course,
                'progress': progress_percent,
                'total_lessons': total_lessons,
                'completed_lessons': completed_lessons,
                'status_display': status_display,
                'badge_class': badge_class,
                'cover_image': course.cover_image.url if course.cover_image else None,
                'teacher_name': course.teacher.get_full_name_display(),
            })

    if request.method == "POST":
        is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"

        if is_ajax:
            try:
                user.first_name = request.POST.get("first_name", user.first_name)
                user.last_name = request.POST.get("last_name", user.last_name)
                user.email = request.POST.get("email", user.email)
                user.phone = request.POST.get("phone", user.phone)
                user.department = request.POST.get("department", user.department)
                user.position = request.POST.get("position", user.position)
                user.city = request.POST.get("city", user.city)

                birth_date_str = request.POST.get("birth_date", "").strip()
                if birth_date_str:
                    try:
                        user.birth_date = datetime.strptime(birth_date_str, "%Y-%m-%d").date()
                    except ValueError:
                        user.birth_date = None
                else:
                    user.birth_date = None

                user.gender = request.POST.get("gender", user.gender)

                if request.POST.get('delete_photo') == 'true':
                    if user.photo:
                        user.photo.delete(save=False)
                        user.photo = None
                elif request.FILES.get('photo'):
                    if user.photo:
                        user.photo.delete(save=False)
                    user.photo = request.FILES['photo']

                user.save()

                last_name = user.last_name or ''
                first_name = user.first_name or ''
                initials = ''
                if last_name:
                    initials += last_name[0].upper()
                if first_name:
                    initials += first_name[0].upper()
                if not initials:
                    initials = '??'

                user_data = {
                    "full_name": f"{last_name} {first_name}".strip() or user.email,
                    "initials": initials,
                    "first_name": first_name,
                    "last_name": last_name,
                    "email": user.email,
                    "phone": user.phone or "Не указан",
                    "department": user.department or "Не указан",
                    "position": user.position or "Не указан",
                    "city": user.city or "Не указан",
                    "birth_date": user.birth_date.strftime("%d.%m.%Y") if user.birth_date else "Не указана",
                    "gender": user.get_gender_display() or "Не указан",
                    "photo_url": user.photo.url if user.photo else None,
                }

                return JsonResponse({
                    "success": True,
                    "message": "✅ Данные профиля успешно обновлены!",
                    "user_data": user_data,
                })

            except Exception as e:
                import traceback
                traceback.print_exc()
                return JsonResponse({"success": False, "errors": str(e)}, status=400)

        else:
            user.first_name = request.POST.get("first_name", user.first_name)
            user.last_name = request.POST.get("last_name", user.last_name)
            user.email = request.POST.get("email", user.email)
            user.phone = request.POST.get("phone", user.phone)
            user.department = request.POST.get("department", user.department)
            user.position = request.POST.get("position", user.position)
            user.city = request.POST.get("city", user.city)

            birth_date_str = request.POST.get("birth_date", "").strip()
            if birth_date_str:
                try:
                    user.birth_date = datetime.strptime(birth_date_str, "%Y-%m-%d").date()
                except ValueError:
                    user.birth_date = None
            else:
                user.birth_date = None

            user.gender = request.POST.get("gender", user.gender)

            if request.POST.get('delete_photo') == 'true':
                if user.photo:
                    user.photo.delete(save=False)
                    user.photo = None
            elif request.FILES.get('photo'):
                if user.photo:
                    user.photo.delete(save=False)
                user.photo = request.FILES['photo']

            user.save()
            messages.success(request, "✅ Данные профиля успешно обновлены!")
            return redirect("profile")

    context = {
        "user": user,
        "user_fullname": f"{user.last_name} {user.first_name}".strip() or user.email,
        "user_initials": f"{user.last_name[0] if user.last_name else ''}{user.first_name[0] if user.first_name else ''}".upper() or "??",
        "user_email": user.email,
        "user_phone": user.phone or "Не указан",
        "user_department": user.department or "Не указан",
        "user_position": user.position or "Не указан",
        "user_city": user.city or "Не указан",
        "user_birth_date": user.birth_date.strftime("%d.%m.%Y") if user.birth_date else "Не указана",
        "user_gender": user.get_gender_display() or "Не указан",
        "active_tasks": active_tasks,
        "my_courses": my_courses,
    }

    return render(request, "main/profileIndex.html", context)


# ==================== АДМИН-ПАНЕЛЬ ====================

from django.utils import timezone

@login_required
def admin_panel(request):
    if not request.user.is_admin():
        return redirect("profile")

    users = CustomUser.objects.all().order_by("-date_joined")
    now = timezone.now()

    for user in users:
        user.is_online_flag = user.is_online()
        if user.last_activity:
            local_time = timezone.localtime(user.last_activity)
            user.last_activity_formatted = local_time.strftime("%d.%m.%Y %H:%M")
        else:
            user.last_activity_formatted = "Никогда"
        user.last_activity_timestamp = user.last_activity.timestamp() if user.last_activity else 0

    stats = {
        "total_users": users.count(),
        "admins": users.filter(role="admin").count(),
        "teachers": users.filter(role="teacher").count(),
        "students": users.filter(role="student").count(),
    }

    context = {
        "users": users,
        "stats": stats,
    }

    return render(request, "main/adminPanel.html", context)


# ==================== ПАНЕЛЬ ПРЕПОДАВАТЕЛЯ ====================

@login_required
def teacher_panel(request):
    if not request.user.is_teacher():
        return redirect("profile")

    teacher = request.user
    filter_param = request.GET.get('filter', 'mine')
    search_query = request.GET.get('search', '').strip()
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

    my_materials_count = KnowledgeBase.objects.filter(author=teacher).count()

    my_courses = Course.objects.filter(teacher=teacher).order_by("-created_at")
    student_ids = Enrollment.objects.filter(course__in=my_courses).values_list("student", flat=True).distinct()
    my_students = CustomUser.objects.filter(id__in=student_ids, role="student")
    for student in my_students:
        student.enrollments_count = Enrollment.objects.filter(student=student).count()

    if filter_param == 'all':
        knowledge_items = KnowledgeBase.objects.filter(
            Q(author=teacher) | Q(is_public=True)
        ).distinct().order_by("-created_at")
    else:
        knowledge_items = KnowledgeBase.objects.filter(author=teacher).order_by("-created_at")

    if search_query:
        knowledge_items = knowledge_items.filter(
            Q(title__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(tags__icontains=search_query)
        )

    recent_knowledge = knowledge_items[:5]

    context = {
        "my_courses": my_courses,
        "my_students": my_students,
        "recent_knowledge": recent_knowledge,
        "knowledge_items": knowledge_items,
        "courses_count": my_courses.count(),
        "students_count": my_students.count(),
        "my_materials_count": my_materials_count,
        "filter_param": filter_param,
        "search_query": search_query,
    }

    if is_ajax:
        return render(request, "main/knowledge/teacher_panel_knowledge_items.html", context)

    return render(request, "main/teacherPanel.html", context)


# ==================== УПРАВЛЕНИЕ КУРСАМИ ====================

@login_required
def course_create(request):
    if not request.user.is_teacher():
        return redirect("profile")

    if request.method == "POST":
        form = CourseForm(request.POST, request.FILES, user=request.user)
        if form.is_valid():
            course = form.save()
            messages.success(request, f'Курс "{course.title}" успешно создан!')
            return redirect("teacher_panel")
    else:
        form = CourseForm(user=request.user)

    return render(request, "main/course_form.html", {"form": form, "title": "Создание нового курса"})


@login_required
def course_edit(request, pk):
    if not request.user.is_teacher():
        return redirect("profile")

    course = get_object_or_404(Course, pk=pk, teacher=request.user)

    if request.method == "POST":
        form = CourseForm(request.POST, request.FILES, instance=course, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, f'Курс "{course.title}" успешно обновлён!')
            return redirect("teacher_panel")
    else:
        form = CourseForm(instance=course, user=request.user)

    return render(request, "main/course_form.html", {"form": form, "title": f"Редактирование курса: {course.title}", "course": course})


@login_required
def course_delete(request, pk):
    if not request.user.is_teacher():
        return redirect("profile")

    course = get_object_or_404(Course, pk=pk, teacher=request.user)

    if request.method == "POST":
        course_title = course.title
        course.delete()
        messages.success(request, f'Курс "{course_title}" успешно удалён!')
        return redirect("teacher_panel")

    return render(request, "main/teacherConfirmDelete.html", {"course": course, "title": "Удаление курса"})


# ==================== УПРАВЛЕНИЕ БАЗОЙ ЗНАНИЙ ====================

@login_required
def knowledge_create(request):
    if not request.user.is_teacher():
        return redirect("profile")

    if request.method == "POST":
        form = KnowledgeBaseForm(request.POST, request.FILES, user=request.user)
        if form.is_valid():
            knowledge = form.save()
            messages.success(request, f'Материал "{knowledge.title}" успешно добавлен!')
            return redirect("teacher_panel")
    else:
        form = KnowledgeBaseForm(user=request.user)

    return render(request, "main/knowledge/knowledge_form.html", {"form": form, "title": "Добавление материала в базу знаний"})


@login_required
def knowledge_edit(request, pk):
    if not request.user.is_teacher():
        return redirect("profile")

    knowledge = get_object_or_404(KnowledgeBase, pk=pk)

    if knowledge.author != request.user and not request.user.is_admin():
        messages.error(request, 'У вас нет прав на редактирование этого материала.')
        return redirect('knowledge_list')

    if request.method == "POST":
        form = KnowledgeBaseForm(request.POST, request.FILES, instance=knowledge, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, f'Материал "{knowledge.title}" успешно обновлён!')
            return redirect("teacher_panel")
    else:
        form = KnowledgeBaseForm(instance=knowledge, user=request.user)

    return render(request, "main/knowledge/knowledge_form.html", {"form": form, "title": f"Редактирование материала: {knowledge.title}", "knowledge": knowledge})


@login_required
def knowledge_delete(request, pk):
    if not request.user.is_teacher():
        return redirect("profile")

    knowledge = get_object_or_404(KnowledgeBase, pk=pk)

    if knowledge.author != request.user and not request.user.is_admin():
        messages.error(request, 'У вас нет прав на удаление этого материала.')
        return redirect('knowledge_list')

    if request.method == "POST":
        knowledge_title = knowledge.title
        knowledge.delete()
        messages.success(request, f'Материал "{knowledge_title}" успешно удалён!')
        return redirect("teacher_panel")

    return render(request, "main/teacherConfirmDelete.html", {"knowledge": knowledge, "title": "Удаление материала"})


@login_required
def folder_create(request):
    if not request.user.is_teacher():
        return redirect("profile")

    if request.method == "POST":
        form = KnowledgeFolderForm(request.POST)
        if form.is_valid():
            folder = form.save()
            messages.success(request, f'Папка "{folder.name}" успешно создана!')
            return redirect("teacher_panel")
    else:
        form = KnowledgeFolderForm()

    return render(request, "main/knowledge/folder_form.html", {"form": form, "title": "Создание новой папки"})


# ==================== АУТЕНТИФИКАЦИЯ ====================

class CustomLoginView(LoginView):
    form_class = CustomLoginForm
    template_name = "main/authIndex.html"

    def form_valid(self, form):
        remember_me = form.cleaned_data.get("remember_me", False)
        if remember_me:
            self.request.session.set_expiry(1209600)
        else:
            self.request.session.set_expiry(0)
        return super().form_valid(form)


def logout_view(request):
    auth_logout(request)
    return redirect("home")


# ==================== УПРАВЛЕНИЕ УРОКАМИ ====================

@login_required
def course_detail(request, pk):
    if not request.user.is_teacher():
        return redirect("profile")

    course = get_object_or_404(Course, pk=pk, teacher=request.user)
    lessons = course.lessons.all().order_by("created_at")

    return render(request, "main/courseDetail.html", {
        "course": course,
        "lessons": lessons,
        "total_lessons": lessons.count(),
        "total_materials": Resource.objects.filter(lesson__course=course).count(),
    })


# ==================== ЗАПИСЬ НА КУРС ====================

@login_required
@require_POST
def enroll_course(request, pk):
    if not request.user.is_student():
        return JsonResponse({"success": False, "error": "Только студенты могут записываться на курсы"}, status=403)

    course = get_object_or_404(Course, pk=pk, status="active")

    if Enrollment.objects.filter(student=request.user, course=course).exists():
        return JsonResponse({"success": False, "error": f'Вы уже записаны на курс "{course.title}"'}, status=400)

    Enrollment.objects.create(student=request.user, course=course, is_active=True)
    return JsonResponse({"success": True, "message": f'Вы успешно записались на курс "{course.title}"!'})


# ==================== ИЗУЧЕНИЕ КУРСА СТУДЕНТОМ ====================

@login_required
def study_course(request, pk):
    if not request.user.is_student():
        messages.error(request, "Только студенты могут изучать курсы")
        return redirect("courses")

    course = get_object_or_404(Course, pk=pk, status="active")
    enrollment = Enrollment.objects.filter(student=request.user, course=course, is_active=True).first()

    if not enrollment:
        messages.error(request, "Вы не записаны на этот курс")
        return redirect("courses")

    lessons = course.lessons.all().order_by("order")

    progress = StudentProgress.objects.filter(
        student=request.user, lesson__course=course
    ).select_related("lesson")
    progress_dict = {p.lesson_id: p for p in progress}

    course_tags = [tag.strip() for tag in course.tags.split(',') if tag.strip()]
    completed_lessons_count = StudentProgress.objects.filter(
        student=request.user, lesson__course=course, is_completed=True
    ).count()

    context = {
        "course": course,
        "enrollment": enrollment,
        "lessons": lessons,
        "progress_dict": progress_dict,
        "teacher_email": course.teacher.email,
        "course_tags": course_tags,
        "completed_lessons_count": completed_lessons_count,
    }
    return render(request, "main/studyCourse.html", context)


@login_required
def study_lesson(request, pk):
    if not request.user.is_student():
        messages.error(request, "Только студенты могут изучать уроки")
        return redirect("courses")

    lesson = get_object_or_404(Lesson, pk=pk)
    course = lesson.course

    enrollment = Enrollment.objects.filter(
        student=request.user, course=course, is_active=True
    ).first()

    if not enrollment:
        messages.error(request, "Вы не записаны на этот курс")
        return redirect("courses")

    progress, created = StudentProgress.objects.get_or_create(
        student=request.user, lesson=lesson, defaults={"is_completed": False}
    )

    all_lessons = list(course.lessons.all().order_by("order"))
    current_index = None
    for i, l in enumerate(all_lessons):
        if l.id == lesson.id:
            current_index = i
            break

    prev_lesson = all_lessons[current_index - 1] if current_index is not None and current_index > 0 else None
    next_lesson = all_lessons[current_index + 1] if current_index is not None and current_index < len(all_lessons) - 1 else None

    resources = lesson.resources.all()

    first_video_resource = next((r for r in resources if r.resource_type == 'video' and r.file), None)
    has_material_video = first_video_resource is not None

    video_stream_url = None
    if first_video_resource:
        video_stream_url = reverse('video_stream', kwargs={'file_path': first_video_resource.file.name})

    lesson_video_stream_url = None
    if lesson.video_file:
        lesson_video_stream_url = reverse('video_stream', kwargs={'file_path': lesson.video_file.name})

    course_tags = [tag.strip() for tag in course.tags.split(",") if tag.strip()]
    quiz = Quiz.objects.filter(lesson=lesson).first()
    questions = None
    attempt = None
    if quiz:
        questions = quiz.questions.prefetch_related(Prefetch('options', queryset=Option.objects.order_by('id'))).order_by('order')
        attempt = QuizAttempt.objects.filter(student=request.user, quiz=quiz).first()

    context = {
        "lesson": lesson,
        "course": course,
        "progress": progress,
        "prev_lesson": prev_lesson,
        "next_lesson": next_lesson,
        "resources": resources,
        "enrollment": enrollment,
        "has_material_video": has_material_video,
        "first_video_resource": first_video_resource,
        "course_tags": course_tags,
        "quiz": quiz,
        "questions": questions,
        "attempt": attempt,
        "teacher_email": lesson.course.teacher.email,
        "video_stream_url": video_stream_url,
        "lesson_video_stream_url": lesson_video_stream_url,
    }
    return render(request, "main/studyLesson.html", context)


@login_required
@require_POST
def complete_lesson(request, pk):
    if not request.user.is_student():
        return JsonResponse({"success": False, "error": "Только студенты могут изучать уроки"}, status=403)

    lesson = get_object_or_404(Lesson, pk=pk)
    course = lesson.course

    enrollment = Enrollment.objects.filter(
        student=request.user, course=course, is_active=True
    ).first()
    if not enrollment:
        return JsonResponse({"success": False, "error": "Вы не записаны на этот курс"}, status=403)

    progress, created = StudentProgress.objects.update_or_create(
        student=request.user,
        lesson=lesson,
        defaults={"is_completed": True, "completed_at": timezone.now()},
    )

    all_lessons = list(course.lessons.all().order_by("order"))
    current_index = None
    for i, l in enumerate(all_lessons):
        if l.id == lesson.id:
            current_index = i
            break

    next_lesson = None
    if current_index is not None and current_index < len(all_lessons) - 1:
        next_lesson = all_lessons[current_index + 1]

    response_data = {"success": True, "message": "Урок отмечен как изученный"}
    if next_lesson:
        response_data["next_lesson_url"] = f"/lesson/{next_lesson.pk}/"

    return JsonResponse(response_data)


# ==================== СТАТИСТИКА ====================

@login_required
@require_POST
@csrf_exempt
def mark_course_completed(request, course_id):
    try:
        course = get_object_or_404(Course, id=course_id)
        enrollment = Enrollment.objects.get(student=request.user, course=course, is_active=True)

        data = json.loads(request.body)
        days_spent = data.get("days_spent", 1)
        videos_watched = data.get("videos_watched", 0)
        materials_downloaded = data.get("materials_downloaded", 0)
        total_lessons = data.get("total_lessons", 0)
        statistics = data.get("statistics", {})

        completion, created = CourseCompletion.objects.update_or_create(
            student=request.user,
            course=course,
            defaults={
                "completed_at": timezone.now(),
                "days_spent": days_spent,
                "videos_watched": videos_watched,
                "materials_downloaded": materials_downloaded,
                "total_lessons": total_lessons,
                "statistics": statistics,
            },
        )

        enrollment.completed = True
        enrollment.completed_at = timezone.now()
        enrollment.save()

        return JsonResponse({"success": True, "completion_id": completion.id, "message": "Курс отмечен как завершённый"})

    except Enrollment.DoesNotExist:
        return JsonResponse({"success": False, "error": "Запись на курс не найдена"}, status=404)
    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)}, status=500)


@login_required
@require_POST
def track_material_download(request):
    try:
        data = json.loads(request.body)
        material_id = data.get("material_id")
        course_id = data.get("course_id")

        material = get_object_or_404(KnowledgeBase, id=material_id)
        course = Course.objects.filter(id=course_id).first() if course_id else None

        MaterialDownload.objects.create(student=request.user, material=material, course=course)

        material.downloads += 1
        material.save()

        return JsonResponse({"success": True, "message": "Скачивание отслежено"})
    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)}, status=500)


@login_required
def get_user_statistics(request):
    try:
        completed_courses = CourseCompletion.objects.filter(student=request.user).select_related("course").order_by("-completed_at")
        completed_data = [
            {
                "id": comp.id, "course_id": comp.course.id, "course_title": comp.course.title,
                "completed_at": comp.completed_at.strftime("%d.%m.%Y"), "days_spent": comp.days_spent,
                "videos_watched": comp.videos_watched, "materials_downloaded": comp.materials_downloaded,
                "total_lessons": comp.total_lessons,
            }
            for comp in completed_courses
        ]

        active_enrollments = Enrollment.objects.filter(student=request.user, is_active=True).select_related("course")
        active_data = []
        for enroll in active_enrollments:
            completed_lessons = StudentProgress.objects.filter(
                student=request.user, lesson__course=enroll.course, is_completed=True
            ).count()
            total_lessons = Lesson.objects.filter(course=enroll.course).count()
            total_watch_time = StudentProgress.objects.filter(
                student=request.user, lesson__course=enroll.course
            ).aggregate(total=Sum("watch_time"))["total"] or timedelta()
            total_seconds = int(total_watch_time.total_seconds())
            hours = total_seconds // 3600
            minutes = (total_seconds % 3600) // 60
            progress = int((completed_lessons / total_lessons * 100)) if total_lessons > 0 else 0

            active_data.append({
                "id": enroll.id, "course_id": enroll.course.id, "course_title": enroll.course.title,
                "enrolled_at": enroll.enrolled_at.strftime("%d.%m.%Y"), "progress": progress,
                "completed_lessons": completed_lessons, "total_lessons": total_lessons,
                "watch_time": f"{hours}ч {minutes}мин" if hours > 0 else f"{minutes}мин",
            })

        total_downloads = MaterialDownload.objects.filter(student=request.user).count()
        total_completed_lessons = StudentProgress.objects.filter(student=request.user, is_completed=True).count()
        total_watch_time_all = StudentProgress.objects.filter(student=request.user).aggregate(total=Sum("watch_time"))["total"] or timedelta()
        total_seconds_all = int(total_watch_time_all.total_seconds())
        total_hours = total_seconds_all // 3600
        total_minutes = (total_seconds_all % 3600) // 60

        return JsonResponse({
            "success": True,
            "completed_courses": completed_data,
            "active_courses": active_data,
            "statistics": {
                "total_completed_courses": len(completed_data),
                "total_active_courses": len(active_data),
                "total_downloads": total_downloads,
                "total_completed_lessons": total_completed_lessons,
                "total_watch_time": f"{total_hours}ч {total_minutes}мин" if total_hours > 0 else f"{total_minutes}мин",
            }
        })
    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)}, status=500)


@login_required
def get_course_completion_status(request, course_id):
    try:
        completed = CourseCompletion.objects.filter(student=request.user, course_id=course_id).exists()
        enrollment = Enrollment.objects.filter(student=request.user, course_id=course_id).first()
        return JsonResponse({
            "success": True,
            "completed": completed,
            "enrollment_completed": enrollment.completed if enrollment else False,
        })
    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)}, status=500)


# ==================== API ДЛЯ УРОКОВ И РЕСУРСОВ ====================

@login_required
@require_POST
def api_create_lesson(request):
    if not request.user.is_teacher():
        return JsonResponse({"success": False, "error": "Доступ запрещен"}, status=403)

    try:
        data = json.loads(request.body)
        course_id = data.get("course_id")
        title = data.get("title")
        lesson_type = data.get("lesson_type", "video")
        description = data.get("description", "")
        order = data.get("order", 0)
        is_free = data.get("is_free", False)

        if not course_id or not title:
            return JsonResponse({"success": False, "error": "course_id и title обязательны"}, status=400)

        course = get_object_or_404(Course, pk=course_id, teacher=request.user)

        lesson = Lesson.objects.create(
            course=course,
            title=title,
            description=description,
            lesson_type=lesson_type,
            order=order,
            is_free=is_free,
        )

        return JsonResponse({"success": True, "lesson_id": lesson.pk})
    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)}, status=500)


@login_required
@require_POST
def api_delete_lesson(request):
    if not request.user.is_teacher():
        return JsonResponse({"success": False, "error": "Доступ запрещен"}, status=403)

    try:
        data = json.loads(request.body)
        lesson_id = data.get("lesson_id")
        lesson = get_object_or_404(Lesson, pk=lesson_id, course__teacher=request.user)
        lesson.delete()
        return JsonResponse({"success": True})
    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)}, status=500)


@login_required
@require_POST
def api_update_lesson(request):
    if not request.user.is_teacher():
        return JsonResponse({"success": False, "error": "Доступ запрещен"}, status=403)

    try:
        data = json.loads(request.body)
        lesson_id = data.get("lesson_id")
        title = data.get("title")
        lesson_type = data.get("lesson_type")
        description = data.get("description", "")

        lesson = get_object_or_404(Lesson, pk=lesson_id, course__teacher=request.user)
        lesson.title = title
        lesson.lesson_type = lesson_type
        lesson.description = description
        lesson.save()

        return JsonResponse({"success": True})
    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)}, status=500)


@login_required
@require_POST
def api_resource_create(request):
    if not request.user.is_teacher():
        return JsonResponse({"success": False, "error": "Доступ запрещен"}, status=403)

    try:
        lesson_id = request.POST.get("lesson_id")
        title = request.POST.get('title', '')
        if not title and request.FILES.get('file'):
            title = request.FILES['file'].name
        resource_type = request.POST.get("resource_type")
        url = request.POST.get("url", "")
        file = request.FILES.get("file")

        lesson = get_object_or_404(Lesson, pk=lesson_id, course__teacher=request.user)

        if lesson.resources.count() >= 10:
            return JsonResponse({"success": False, "error": "Нельзя добавить более 10 материалов"}, status=400)

        if file and file.size > 10 * 1024 * 1024 * 1024:
            return JsonResponse({"success": False, "error": "Файл слишком большой. Максимальный размер 10 ГБ"}, status=400)

        if resource_type == 'quiz':
            existing_resource = Resource.objects.filter(
                lesson=lesson, resource_type='quiz'
            ).first()
            if existing_resource:
                return JsonResponse({
                    "success": True,
                    "resource_id": existing_resource.pk,
                    "message": "Тест уже существует"
                })

        resource = Resource.objects.create(
            lesson=lesson,
            title=title,
            resource_type=resource_type,
            url=url if url else None,
        )

        if resource_type == 'quiz':
            quiz, created = Quiz.objects.get_or_create(
                lesson=lesson, defaults={'description': ''}
            )
            resource.quiz = quiz
            resource.save(update_fields=['quiz'])
            return JsonResponse({
                "success": True,
                "resource_id": resource.pk,
                "message": "Тест создан"
            })

        if file:
            ext = os.path.splitext(file.name)[1]
            filename = f"resources/lesson_{lesson_id}_{int(timezone.now().timestamp())}{ext}"
            resource.file = file
            resource.save()

        return JsonResponse({
            "success": True,
            "resource_id": resource.pk,
            "message": "Материал успешно добавлен"
        })
    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)}, status=500)


@login_required
@require_POST
def api_resource_delete(request):
    if not request.user.is_teacher():
        return JsonResponse({"success": False, "error": "Доступ запрещен"}, status=403)
    try:
        data = json.loads(request.body)
        resource_id = data.get("resource_id")
        resource = get_object_or_404(Resource, pk=resource_id, lesson__course__teacher=request.user)
        resource.delete()
        return JsonResponse({"success": True})
    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)}, status=500)


@login_required
def api_resource_list(request):
    try:
        lesson_id = request.GET.get("lesson_id")
        if not lesson_id:
            return JsonResponse({"success": False, "error": "lesson_id не передан"}, status=400)

        lesson = get_object_or_404(Lesson, pk=lesson_id)
        if lesson.course.teacher != request.user:
            return JsonResponse({"success": False, "error": "У вас нет доступа к этому уроку"}, status=403)

        resources = lesson.resources.all().order_by("order", "created_at")
        resources_data = []
        for r in resources:
            resource_data = {
                "id": r.id,
                "title": r.title,
                "resource_type": r.resource_type,
                "type_display": dict(Resource.RESOURCE_TYPE_CHOICES).get(r.resource_type, r.resource_type),
                "icon": {
                    "file": "📁",
                    "image": "🖼️",
                    "link": "🔗",
                    "video": "🎬",
                    "quiz": "📋",
                }.get(r.resource_type, "📄"),
            }

            if r.resource_type == "link":
                resource_data["url"] = r.url or ""
            elif r.resource_type in ("file", "image", "video"):
                if r.file:
                    resource_data["file_url"] = r.file.url
                elif r.url:
                    resource_data["url"] = r.url
            elif r.resource_type == "quiz":
                pass
            resources_data.append(resource_data)

        return JsonResponse({"success": True, "resources": resources_data})
    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)}, status=500)


# ==================== УПРАВЛЕНИЕ ТЕСТАМИ ====================

@login_required
def quiz_manage(request, lesson_id):
    lesson = get_object_or_404(Lesson, pk=lesson_id, course__teacher=request.user)
    quiz, created = Quiz.objects.get_or_create(lesson=lesson)

    if request.method == 'POST':
        form = QuizForm(request.POST, instance=quiz)
        if form.is_valid():
            form.save()
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'success': True, 'message': 'Настройки теста сохранены'})
            messages.success(request, 'Настройки теста сохранены')
            return redirect('quiz_manage', lesson_id=lesson.id)
        else:
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'success': False, 'errors': form.errors}, status=400)
    else:
        form = QuizForm(instance=quiz)

    questions = quiz.questions.prefetch_related(Prefetch('options', queryset=Option.objects.order_by('id'))).order_by('order')
    context = {
        'lesson': lesson,
        'quiz': quiz,
        'form': form,
        'questions': questions,
    }
    return render(request, 'main/quizManage.html', context)


@login_required
@require_POST
def quiz_question_add(request, lesson_id):
    lesson = get_object_or_404(Lesson, pk=lesson_id, course__teacher=request.user)
    quiz = get_object_or_404(Quiz, lesson=lesson)
    data = json.loads(request.body)
    question = Question.objects.create(
        quiz=quiz,
        text=data['text'],
        question_type=data['question_type'],
        order=data.get('order', 0)
    )
    return JsonResponse({'success': True, 'question_id': question.pk})


@login_required
@require_POST
def quiz_question_delete(request, question_id):
    question = get_object_or_404(Question, pk=question_id, quiz__lesson__course__teacher=request.user)
    question.delete()
    return JsonResponse({'success': True})


@login_required
@require_POST
def quiz_option_add(request, question_id):
    question = get_object_or_404(Question, pk=question_id, quiz__lesson__course__teacher=request.user)
    data = json.loads(request.body)
    option = Option.objects.create(
        question=question,
        text=data['text'],
        is_correct=data.get('is_correct', False)
    )
    return JsonResponse({'success': True, 'option_id': option.pk})


@login_required
@require_POST
def quiz_option_delete(request, option_id):
    option = get_object_or_404(Option, pk=option_id, question__quiz__lesson__course__teacher=request.user)
    option.delete()
    return JsonResponse({'success': True})


def quiz_questions_list(request, lesson_id):
    lesson = get_object_or_404(Lesson, pk=lesson_id)
    quiz = get_object_or_404(Quiz, lesson=lesson)
    questions = quiz.questions.prefetch_related(Prefetch('options', queryset=Option.objects.order_by('id'))).order_by('order')
    data = [{
        'id': q.id,
        'text': q.text,
        'type': q.question_type,
        'type_display': q.get_question_type_display(),
        'order': q.order,
        'image_url': q.image.url if q.image else None,
        'options': [{'id': o.id, 'text': o.text, 'is_correct': o.is_correct} for o in q.options.order_by('id')]
    } for q in questions]
    return JsonResponse({'questions': data})


@login_required
def take_quiz(request, lesson_id):
    lesson = get_object_or_404(Lesson, pk=lesson_id)
    quiz = get_object_or_404(Quiz, lesson=lesson)
    questions = quiz.questions.prefetch_related(Prefetch('options', queryset=Option.objects.order_by('id'))).order_by('order')
    context = {
        'lesson': lesson,
        'quiz': quiz,
        'questions': questions,
    }
    return render(request, 'main/take_quiz.html', context)


@login_required
@require_POST
def submit_quiz(request, lesson_id):
    lesson = get_object_or_404(Lesson, pk=lesson_id)
    quiz = get_object_or_404(Quiz, lesson=lesson)
    data = json.loads(request.body)
    answers = data.get('answers', {})

    auto_graded = quiz.questions.filter(question_type__in=['single', 'multiple'])
    text_questions = quiz.questions.filter(question_type='text')
    all_questions = list(auto_graded) + list(text_questions)

    total = len(all_questions)
    score = 0
    results = []

    for question in auto_graded:
        correct_options = question.options.filter(is_correct=True)
        correct_ids = set(correct_options.values_list('id', flat=True))
        correct_texts = [opt.text for opt in correct_options]

        student_answer = answers.get(str(question.id), [])
        if isinstance(student_answer, str):
            student_answer = [student_answer]

        student_ids = set()
        for val in student_answer:
            try:
                student_ids.add(int(val))
            except (ValueError, TypeError):
                pass

        is_correct = correct_ids == student_ids
        if is_correct:
            score += 1

        student_texts = []
        if student_ids:
            student_options = Option.objects.filter(id__in=student_ids)
            student_texts = [opt.text for opt in student_options]
        else:
            student_texts = ['(не выбрано)']

        results.append({
            'question_id': question.id,
            'question_text': question.text,
            'question_type': question.question_type,
            'is_correct': is_correct,
            'correct_answers_text': correct_texts if correct_texts else ['(нет правильных ответов)'],
            'student_answers_text': student_texts,
        })

    for question in text_questions:
        student_text = answers.get(str(question.id), '').strip()
        correct_options = question.options.filter(is_correct=True)
        correct_texts = [opt.text for opt in correct_options]

        is_correct = any(
            student_text.lower() == correct.lower().strip()
            for correct in correct_texts
        )
        if is_correct:
            score += 1

        results.append({
            'question_id': question.id,
            'question_text': question.text,
            'question_type': question.question_type,
            'is_correct': is_correct,
            'correct_answers_text': correct_texts if correct_texts else ['(нет правильных ответов)'],
            'student_answers_text': [student_text] if student_text else ['(не введено)'],
        })

    percent = int((score / total) * 100) if total > 0 else 0
    grade_num, grade_desc = Quiz.get_grade(percent)
    grade_str = f"{grade_num} ({grade_desc})" if grade_num else "Без оценки"

    QuizAttempt.objects.create(
        student=request.user,
        quiz=quiz,
        score=score,
        total=total,
        percent=percent,
        passed=True,
        grade=grade_str,
        completed_at=timezone.now()
    )

    return JsonResponse({
        'success': True,
        'score': score,
        'total': total,
        'percent': percent,
        'grade': grade_str,
        'results': results,
    })


# ==================== API ДЛЯ МОДАЛЬНОГО ОКНА ТЕСТА ====================

def api_quiz_manage_content(request, resource_id):
    resource = get_object_or_404(Resource, pk=resource_id, lesson__course__teacher=request.user)
    if resource.resource_type != 'quiz':
        return HttpResponse('Ресурс не является тестом', status=400)

    if not resource.quiz:
        quiz, created = Quiz.objects.get_or_create(lesson=resource.lesson, defaults={'description': ''})
        resource.quiz = quiz
        resource.save(update_fields=['quiz'])

    quiz = resource.quiz
    form = QuizForm(instance=quiz)
    questions = quiz.questions.prefetch_related(Prefetch('options', queryset=Option.objects.order_by('id'))).order_by('order')
    context = {
        'resource': resource,
        'quiz': quiz,
        'form': form,
        'questions': questions,
    }
    html = render_to_string('main/quizManage.html', context, request=request)
    return HttpResponse(html)


@login_required
@require_POST
def api_update_question(request):
    if not request.user.is_teacher():
        return JsonResponse({'success': False, 'error': 'Доступ запрещен'}, status=403)
    try:
        data = json.loads(request.body)
        question_id = data.get('question_id')
        text = data.get('text')
        question_type = data.get('question_type')
        order = data.get('order')
        question = get_object_or_404(Question, pk=question_id, quiz__lesson__course__teacher=request.user)
        if text is not None:
            question.text = text
        if question_type is not None:
            question.question_type = question_type
        if order is not None:
            question.order = order
        question.save()
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
@require_POST
def api_update_option(request):
    if not request.user.is_teacher():
        return JsonResponse({'success': False, 'error': 'Доступ запрещен'}, status=403)
    try:
        data = json.loads(request.body)
        option_id = data.get('option_id')
        text = data.get('text')
        is_correct = data.get('is_correct')
        option = get_object_or_404(Option, pk=option_id, question__quiz__lesson__course__teacher=request.user)
        if text is not None:
            option.text = text
        if is_correct is not None:
            option.is_correct = is_correct
        option.save()
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
@require_POST
def api_reorder_questions(request):
    if not request.user.is_teacher():
        return JsonResponse({'success': False, 'error': 'Доступ запрещен'}, status=403)
    try:
        data = json.loads(request.body)
        lesson_id = data.get('lesson_id')
        question_ids = data.get('questions', [])
        lesson = get_object_or_404(Lesson, pk=lesson_id, course__teacher=request.user)
        quiz = get_object_or_404(Quiz, lesson=lesson)
        for index, qid in enumerate(question_ids):
            Question.objects.filter(pk=qid, quiz=quiz).update(order=index)
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


# ==================== ПРОСМОТР БАЗЫ ЗНАНИЙ ====================

def knowledge_list(request):
    materials = KnowledgeBase.objects.all().order_by('-created_at')

    category_param = request.GET.get('category')
    category_id = None
    if category_param:
        try:
            category_id = int(category_param)
            materials = materials.filter(category_id=category_id)
        except ValueError:
            category = Category.objects.filter(slug=category_param).first()
            if category:
                category_id = category.id
                materials = materials.filter(category_id=category_id)

    folder_param = request.GET.get('folder')
    folder_id = None
    if folder_param:
        try:
            folder_id = int(folder_param)
            materials = materials.filter(folder_id=folder_id)
        except ValueError:
            pass

    q = request.GET.get('q')
    if q:
        materials = materials.filter(
            Q(title__icontains=q) | Q(description__icontains=q) | Q(tags__icontains=q)
        )

    if not request.user.is_authenticated:
        materials = materials.filter(is_public=True)

    categories = Category.objects.all().order_by('name')
    folders = KnowledgeFolder.objects.all().order_by('name')
    if category_id:
        folders = folders.filter(category_id=category_id)

    context = {
        'materials': materials,
        'categories': categories,
        'folders': folders,
        'selected_category': category_id,
        'selected_folder': folder_id,
        'search_query': q,
        'total_materials': materials.count(),
    }
    return render(request, 'main/knowledge/knowledge_list.html', context)


def knowledge_folder_detail(request, folder_id):
    folder = get_object_or_404(KnowledgeFolder, pk=folder_id)

    subfolders = folder.subfolders.all().order_by('name')
    materials = folder.items.all().order_by('-created_at')

    if not request.user.is_authenticated:
        materials = materials.filter(is_public=True)

    context = {
        'folder': folder,
        'subfolders': subfolders,
        'materials': materials,
        'breadcrumb': get_folder_breadcrumb(folder),
    }
    return render(request, 'main/knowledge/knowledge_folder.html', context)


def get_folder_breadcrumb(folder):
    breadcrumb = []
    while folder:
        breadcrumb.append(folder)
        folder = folder.parent
    return reversed(breadcrumb)


def knowledge_detail(request, pk):
    material = get_object_or_404(KnowledgeBase, pk=pk)

    material.views += 1
    material.save(update_fields=['views'])

    courses_using = material.get_courses_using_material()
    lessons_using = material.get_lessons_using_material()

    context = {
        'material': material,
        'courses_using': courses_using,
        'lessons_using': lessons_using,
    }
    return render(request, 'main/knowledge/knowledge_detail.html', context)


@login_required
def knowledge_download(request, pk):
    material = get_object_or_404(KnowledgeBase, pk=pk)

    if not material.is_public and not request.user.is_teacher() and not request.user.is_admin():
        messages.error(request, 'У вас нет доступа к этому материалу')
        return redirect('knowledge_list')

    material.downloads += 1
    material.save(update_fields=['downloads'])

    MaterialDownload.objects.create(
        student=request.user,
        material=material,
        course=None
    )

    if material.file and os.path.exists(material.file.path):
        filename = os.path.basename(material.file.name)
        content_type, _ = mimetypes.guess_type(filename)
        if not content_type:
            content_type = 'application/octet-stream'

        response = FileResponse(
            open(material.file.path, 'rb'),
            content_type=content_type
        )
        encoded_filename = quote(filename)
        response['Content-Disposition'] = f"attachment; filename*=UTF-8''{encoded_filename}"
        return response
    else:
        messages.error(request, 'Файл не найден или удалён')
        return redirect('knowledge_detail', pk=pk)


# ==================== API БАЗЫ ЗНАНИЙ ====================

@require_GET
def api_knowledge_folders(request):
    parent_id = request.GET.get('parent')
    if parent_id is None or parent_id == '' or parent_id == '0':
        folders = KnowledgeFolder.objects.filter(parent__isnull=True)
    else:
        try:
            parent_id = int(parent_id)
            folders = KnowledgeFolder.objects.filter(parent_id=parent_id)
        except ValueError:
            return JsonResponse({'error': 'Неверный формат parent_id'}, status=400)

    data = []
    for folder in folders:
        if request.user.is_authenticated:
            materials_count = folder.items.count()
        else:
            materials_count = folder.items.filter(is_public=True).count()

        data.append({
            'id': folder.id,
            'name': folder.name,
            'description': folder.description,
            'parent_id': folder.parent_id,
            'has_children': folder.subfolders.exists(),
            'materials_count': materials_count,
        })
    return JsonResponse({'folders': data})


@require_GET
def api_knowledge_materials(request):
    folder_id = request.GET.get('folder')
    search = request.GET.get('search', '').strip()
    category = request.GET.get('category', '').strip()

    if request.user.is_authenticated:
        materials = KnowledgeBase.objects.all()
    else:
        materials = KnowledgeBase.objects.filter(is_public=True)

    if folder_id:
        try:
            folder_id = int(folder_id)
            materials = materials.filter(folder_id=folder_id)
        except ValueError:
            return JsonResponse({'error': 'Неверный формат folder_id'}, status=400)

    if category:
        materials = materials.filter(category__slug=category)

    if search:
        materials = materials.filter(
            Q(title__icontains=search) |
            Q(description__icontains=search) |
            Q(tags__icontains=search)
        )

    materials = materials.order_by('-created_at')

    data = []
    for material in materials:
        data.append({
            'id': material.id,
            'title': material.title,
            'description': material.description,
            'file_type': material.file_type,
            'file_type_display': material.get_file_type_display(),
            'category': material.category.name if material.category else None,
            'category_id': material.category_id,
            'folder_id': material.folder_id,
            'folder_name': material.folder.name if material.folder else None,
            'created_at': material.created_at.strftime('%d.%m.%Y'),
            'updated_at': material.updated_at.strftime('%d.%m.%Y'),
            'is_public': material.is_public,
            'downloads': material.downloads,
            'views': material.views,
            'author': material.author.get_full_name_display() if material.author else None,
            'file_url': material.file.url if material.file else None,
            'tags': [tag.strip() for tag in material.tags.split(',') if tag.strip()] if material.tags else [],
        })
    return JsonResponse({'materials': data})


@require_GET
def api_knowledge_folder_detail(request, pk):
    try:
        folder = KnowledgeFolder.objects.get(pk=pk)
    except KnowledgeFolder.DoesNotExist:
        return JsonResponse({'error': 'Папка не найдена'}, status=404)

    data = {
        'id': folder.id,
        'name': folder.name,
        'description': folder.description,
        'parent_id': folder.parent_id,
        'parent_name': folder.parent.name if folder.parent else None,
    }
    return JsonResponse(data)


@login_required
def knowledge_view(request, pk):
    material = get_object_or_404(KnowledgeBase, pk=pk)

    if not material.is_public and not request.user.is_teacher() and not request.user.is_admin():
        messages.error(request, 'У вас нет доступа к этому материалу')
        return redirect('knowledge_list')

    if material.file and os.path.exists(material.file.path):
        filename = os.path.basename(material.file.name)
        content_type, _ = mimetypes.guess_type(filename)
        if not content_type:
            content_type = 'application/octet-stream'
        response = FileResponse(
            open(material.file.path, 'rb'),
            content_type=content_type
        )
        encoded_filename = quote(filename)
        response['Content-Disposition'] = f"inline; filename*=UTF-8''{encoded_filename}"
        return response
    else:
        messages.error(request, 'Файл не найден')
        return redirect('knowledge_detail', pk=pk)


@login_required
def my_courses(request):
    if not request.user.is_student():
        messages.error(request, 'Эта страница доступна только студентам')
        return redirect('profile')

    user = request.user
    enrollments = Enrollment.objects.filter(student=user, is_active=True).select_related('course')

    courses_data = []
    for enrollment in enrollments:
        course = enrollment.course
        lessons = course.lessons.all().order_by('order')
        total_lessons = lessons.count()
        completed_lessons = StudentProgress.objects.filter(
            student=user, lesson__course=course, is_completed=True
        ).count()
        progress_percent = int((completed_lessons / total_lessons) * 100) if total_lessons > 0 else 0

        if progress_percent == 100:
            status_display = 'Курс пройден'
            badge_class = 'status-completed'
        elif progress_percent > 0:
            status_display = 'В процессе'
            badge_class = 'status-active'
        else:
            status_display = 'Не начат'
            badge_class = 'status-not-started'

        courses_data.append({
            'course': course,
            'progress': progress_percent,
            'total_lessons': total_lessons,
            'completed_lessons': completed_lessons,
            'status_display': status_display,
            'badge_class': badge_class,
            'cover_image': course.cover_image.url if course.cover_image else None,
            'teacher_name': course.teacher.get_full_name_display(),
        })

    filter_status = request.GET.get('status')
    if filter_status:
        if filter_status == 'active':
            courses_data = [c for c in courses_data if 0 < c['progress'] < 100]
        elif filter_status == 'completed':
            courses_data = [c for c in courses_data if c['progress'] == 100]
        elif filter_status == 'not_started':
            courses_data = [c for c in courses_data if c['progress'] == 0]

    context = {
        'courses_data': courses_data,
        'filter_status': filter_status,
    }
    return render(request, 'main/myCourses.html', context)


# ==================== НОВОСТИ ====================

from django.contrib.admin.views.decorators import staff_member_required
from .models import News, NewsComment, NewsReaction, REACTION_CHOICES
from .forms import NewsForm

def news_list(request):
    news_list = News.objects.all()
    context = {
        'news_list': news_list,
    }
    return render(request, 'main/news/news_list.html', context)


def news_detail(request, pk):
    news = get_object_or_404(News, pk=pk)
    comments = news.comments.all().order_by('created_at')

    reaction_counts = news.get_reactions_count()
    user_reaction = news.get_user_reaction(request.user) if request.user.is_authenticated else None

    reaction_data = []
    for key, emoji in REACTION_CHOICES:
        reaction_data.append({
            'key': key,
            'emoji': emoji,
            'count': reaction_counts.get(key, 0),
            'active': user_reaction == key
        })

    context = {
        'news': news,
        'comments': comments,
        'reaction_data': reaction_data,
        'user_reaction': user_reaction,
    }
    return render(request, 'main/news/news_detail.html', context)


@staff_member_required
def news_create(request):
    if request.method == 'POST':
        form = NewsForm(request.POST, request.FILES)
        if form.is_valid():
            news = form.save(commit=False)
            news.author = request.user
            news.save()
            messages.success(request, 'Новость успешно создана!')
            return redirect('news_detail', pk=news.pk)
    else:
        form = NewsForm()
    return render(request, 'main/news/news_form.html', {'form': form, 'title': 'Создание новости'})


@staff_member_required
def news_edit(request, pk):
    news = get_object_or_404(News, pk=pk)
    if request.method == 'POST':
        form = NewsForm(request.POST, request.FILES, instance=news)
        if form.is_valid():
            form.save()
            messages.success(request, 'Новость обновлена!')
            return redirect('news_detail', pk=news.pk)
    else:
        form = NewsForm(instance=news)
    return render(request, 'main/news/news_form.html', {'form': form, 'title': 'Редактирование новости', 'news': news})


@staff_member_required
def news_delete(request, pk):
    news = get_object_or_404(News, pk=pk)
    if request.method == 'POST':
        news.delete()
        messages.success(request, 'Новость удалена!')
        return redirect('news_list')
    return render(request, 'main/news/news_confirm_delete.html', {'news': news})


# ==================== API НОВОСТЕЙ ====================

@require_POST
def api_news_react(request, news_id):
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Unauthorized'}, status=401)

    news = get_object_or_404(News, pk=news_id)
    reaction_type = request.POST.get('reaction')

    if reaction_type not in dict(REACTION_CHOICES):
        return JsonResponse({'error': 'Invalid reaction'}, status=400)

    existing = NewsReaction.objects.filter(news=news, user=request.user).first()

    if existing:
        if existing.reaction_type == reaction_type:
            existing.delete()
            user_reaction = None
        else:
            existing.reaction_type = reaction_type
            existing.save()
            user_reaction = reaction_type
    else:
        NewsReaction.objects.create(news=news, user=request.user, reaction_type=reaction_type)
        user_reaction = reaction_type

    from django.db.models import Count
    counts_qs = NewsReaction.objects.filter(news=news).values('reaction_type').annotate(total=Count('id'))
    counts = {item['reaction_type']: item['total'] for item in counts_qs}
    for key, _ in REACTION_CHOICES:
        if key not in counts:
            counts[key] = 0

    return JsonResponse({
        'success': True,
        'counts': counts,
        'user_reaction': user_reaction,
    })


@require_POST
def api_news_comment(request, news_id):
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Unauthorized'}, status=401)

    news = get_object_or_404(News, pk=news_id)
    text = request.POST.get('text', '').strip()
    if not text:
        return JsonResponse({'error': 'Empty comment'}, status=400)

    comment = NewsComment.objects.create(news=news, user=request.user, text=text)

    return JsonResponse({
        'success': True,
        'comment': {
            'id': comment.id,
            'user_full_name': comment.user.get_full_name_display(),
            'user_initials': comment.user.get_initials(),
            'user_photo_url': comment.user.photo.url if comment.user.photo else None,
            'text': comment.text,
            'created_at': comment.created_at.strftime('%d.%m.%Y %H:%M'),
            'is_owner': True,
        }
    })


@require_POST
def api_news_comment_delete(request, news_id, comment_id):
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Unauthorized'}, status=401)

    comment = get_object_or_404(NewsComment, id=comment_id, news_id=news_id)

    if comment.user != request.user and not request.user.is_staff:
        return JsonResponse({'error': 'Permission denied'}, status=403)

    comment.delete()
    comments_count = NewsComment.objects.filter(news_id=news_id).count()

    return JsonResponse({
        'success': True,
        'comments_count': comments_count,
    })


# ==================== API ДЛЯ ТЕСТОВ (ИЗОБРАЖЕНИЯ) ====================

@login_required
@require_POST
def api_quiz_question_upload_image(request, question_id):
    if not request.user.is_teacher():
        return JsonResponse({'success': False, 'error': 'Доступ запрещен'}, status=403)

    question = get_object_or_404(Question, pk=question_id, quiz__lesson__course__teacher=request.user)

    if request.FILES.get('image'):
        question.image = request.FILES['image']
        question.save()
        return JsonResponse({
            'success': True,
            'image_url': question.image.url,
        })
    return JsonResponse({'success': False, 'error': 'Файл не передан'}, status=400)


@login_required
@require_POST
def api_quiz_question_remove_image(request, question_id):
    if not request.user.is_teacher():
        return JsonResponse({'success': False, 'error': 'Доступ запрещен'}, status=403)

    question = get_object_or_404(Question, pk=question_id, quiz__lesson__course__teacher=request.user)
    if question.image:
        question.image.delete(save=False)
        question.image = None
        question.save()
        return JsonResponse({'success': True})
    return JsonResponse({'success': False, 'error': 'Изображение не найдено'}, status=404)


@login_required
@require_POST
def api_question_clear_options(request, question_id):
    question = get_object_or_404(Question, pk=question_id, quiz__lesson__course__teacher=request.user)
    question.options.all().delete()
    return JsonResponse({'success': True})


# ==================== ВИДЕО-ПОТОК С ПОДДЕРЖКОЙ ПЕРЕМОТКИ ====================

def video_stream(request, file_path):
    """
    Отдает видеофайл с поддержкой HTTP Range запросов для перемотки.
    file_path — относительный путь внутри MEDIA_ROOT.
    """
    full_path = os.path.join(settings.MEDIA_ROOT, file_path)
    if not os.path.exists(full_path):
        return HttpResponse(status=404)

    size = os.path.getsize(full_path)
    range_header = request.META.get('HTTP_RANGE', '').strip()

    if not range_header:
        response = HttpResponse(open(full_path, 'rb'), content_type=mimetypes.guess_type(full_path)[0] or 'application/octet-stream')
        response['Content-Length'] = size
        response['Accept-Ranges'] = 'bytes'
        return response

    m = re.match(r'bytes=(\d+)-(\d*)', range_header)
    if not m:
        return HttpResponseBadRequest()

    start = int(m.group(1))
    end = m.group(2)
    if end:
        end = int(end)
    else:
        end = size - 1

    if start >= size or end >= size:
        return HttpResponse(status=416)

    length = end - start + 1
    with open(full_path, 'rb') as f:
        f.seek(start)
        data = f.read(length)

    response = HttpResponse(data, status=206, content_type=mimetypes.guess_type(full_path)[0] or 'application/octet-stream')
    response['Content-Length'] = str(length)
    response['Content-Range'] = f'bytes {start}-{end}/{size}'
    response['Accept-Ranges'] = 'bytes'
    return response


from .models import FAQ

def faq_list(request):
    faqs = FAQ.objects.filter(is_active=True).order_by('order', 'created_at')
    context = {
        'faqs': faqs,
    }
    return render(request, 'main/faq.html', context)

from .models import Notification

@login_required
@require_GET
def get_notifications(request):
    """Возвращает последние 10 уведомлений для колокольчика."""
    notifications = Notification.objects.filter(user=request.user)[:10]
    data = [{
        'id': n.id,
        'title': n.title,
        'message': n.message,
        'category': n.category,
        'type': n.type,
        'link': n.link or '',
        'is_read': n.is_read,
        'created_at': timezone.localtime(n.created_at).strftime('%d.%m.%Y %H:%M'),
    } for n in notifications]
    return JsonResponse({'notifications': data})


@login_required
@require_GET
def get_all_notifications(request):
    """Все уведомления пользователя (для страницы/вкладки)."""
    notifications = Notification.objects.filter(user=request.user)
    data = [{
        'id': n.id,
        'title': n.title,
        'message': n.message,
        'category': n.category,
        'type': n.type,
        'link': n.link or '',
        'is_read': n.is_read,
        'created_at': timezone.localtime(n.created_at).strftime('%d.%m.%Y %H:%M'),
    } for n in notifications]
    return JsonResponse({'notifications': data})


@login_required
@require_POST
def mark_notification_read(request, notification_id):
    n = get_object_or_404(Notification, pk=notification_id, user=request.user)
    n.is_read = True
    n.save(update_fields=['is_read'])
    return JsonResponse({'success': True})


@login_required
@require_POST
def mark_all_notifications_read(request):
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    return JsonResponse({'success': True})