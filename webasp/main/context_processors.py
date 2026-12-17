# main/context_processors.py
from main.models import Course, KnowledgeFolder, KnowledgeBase, Category

def navigation_data(request):
    # ===== КУРСЫ =====
    # Все активные курсы, отсортированные по названию
    all_courses = Course.objects.filter(status='active').order_by('title')
    all_courses_count = all_courses.count()
    
    # Разбиваем на три колонки
    courses_count = all_courses.count()
    chunk_size = (courses_count + 2) // 3  # округление вверх
    courses_col1 = all_courses[:chunk_size]
    courses_col2 = all_courses[chunk_size:chunk_size*2]
    courses_col3 = all_courses[chunk_size*2:]

    # Для обратной совместимости (если где-то используется recent_courses)
    recent_courses = all_courses[:12]

    # ===== КАТЕГОРИИ БАЗЫ ЗНАНИЙ =====
    all_categories = Category.objects.all().order_by('name')
    categories_count = all_categories.count()
    chunk_size_cat = (categories_count + 2) // 3
    categories_col1 = all_categories[:chunk_size_cat]
    categories_col2 = all_categories[chunk_size_cat:chunk_size_cat*2]
    categories_col3 = all_categories[chunk_size_cat*2:]

    if request.user.is_authenticated:
        total_knowledge_count = KnowledgeBase.objects.count()
    else:
        total_knowledge_count = KnowledgeBase.objects.filter(is_public=True).count()

    return {
        'recent_courses': recent_courses,
        'all_courses_count': all_courses_count,
        'courses_col1': courses_col1,
        'courses_col2': courses_col2,
        'courses_col3': courses_col3,
        'categories_col1': categories_col1,
        'categories_col2': categories_col2,
        'categories_col3': categories_col3,
        'total_knowledge_count': total_knowledge_count,
    }