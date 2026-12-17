# main/forms.py
from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserChangeForm
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
import re
from .models import Course, Lesson, Resource, KnowledgeBase, KnowledgeFolder, CourseMaterial, LessonMaterial, Category


# Получаем модель пользователя
User = get_user_model()

class CustomLoginForm(AuthenticationForm):
    remember_me = forms.BooleanField(
        required=False,
        initial=False,
        widget=forms.CheckboxInput(attrs={'class': 'checkbox'})
    )
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({
            'class': 'form-input',
            'placeholder': ' ',
            'id': 'id_username',
            'autofocus': True
        })
        self.fields['password'].widget.attrs.update({
            'class': 'form-input',
            'placeholder': ' ',
            'id': 'id_password'
        })

class ProfileEditForm(UserChangeForm):
    password = None
    
    class Meta:
        model = User
        fields = [
            'first_name',
            'last_name',
            'email',
            'phone',
            'department',
            'position',
            'city',
            'birth_date',
            'gender', 
            'photo',
        ]
        widgets = {
            'first_name': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Введите ваше имя'
            }),
            'last_name': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Введите вашу фамилию'
            }),
            'email': forms.EmailInput(attrs={
                'class': 'form-input',
                'placeholder': 'Ваш email',
                'readonly': 'readonly'
            }),
            'phone': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': '+7 (999) 123-45-67'
            }),
            'department': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Например: Отдел 3D проектирования'
            }),
            'position': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Например: Программист 3 категории'
            }),
            'city': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Ваш город'}),
            'birth_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'gender': forms.Select(attrs={'class': 'form-input'}),
            'photo': forms.ClearableFileInput(attrs={'class': 'form-input-file'}),
        }
        labels = {
            'first_name': 'Имя',
            'last_name': 'Фамилия',
            'email': 'Электронная почта',
            'phone': 'Телефон',
            'department': 'Отдел',
            'position': 'Должность',
            'city': 'Город',
            'birth_date': 'Дата рождения',
            'gender': 'Пол',
            'photo': 'Фото профиля',
        }
    
    def clean_phone(self):
        phone = self.cleaned_data.get('phone', '').strip()
        if phone:
            digits = re.sub(r'\D', '', phone)
            if digits.startswith('7') or digits.startswith('8'):
                if len(digits) != 11:
                    raise ValidationError(
                        'Введите корректный российский номер телефона (11 цифр). '
                        'Пример: +7 (999) 123-45-67'
                    )
                formatted = f'+7 ({digits[1:4]}) {digits[4:7]}-{digits[7:9]}-{digits[9:]}'
                return formatted
            elif digits.startswith('9') and len(digits) == 10:
                formatted = f'+7 ({digits[0:3]}) {digits[3:6]}-{digits[6:8]}-{digits[8:]}'
                return formatted
            elif digits:
                raise ValidationError('Введите корректный номер телефона')
        return phone
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['email'].required = True

class AdminProfileEditForm(UserChangeForm):
    password = None
    
    class Meta:
        model = User
        fields = [
            'first_name',
            'last_name',
            'email',
            'phone',
            'department',
            'position',
            'role',
            'teacher'
        ]
        widgets = {
            'first_name': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Введите ваше имя'
            }),
            'last_name': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Введите вашу фамилию'
            }),
            'email': forms.EmailInput(attrs={
                'class': 'form-input',
                'placeholder': 'Ваш email'
            }),
            'phone': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': '+7 (999) 123-45-67'
            }),
            'department': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Например: Отдел 3D проектирования'
            }),
            'position': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Например: Программист 3 категории'
            }),
            'role': forms.Select(attrs={
                'class': 'form-input',
            }),
            'teacher': forms.Select(attrs={
                'class': 'form-input',
            }),
        }
        labels = {
            'first_name': 'Имя',
            'last_name': 'Фамилия',
            'email': 'Электронная почта',
            'phone': 'Телефон',
            'department': 'Отдел',
            'position': 'Должность',
            'role': 'Роль',
            'teacher': 'Преподаватель (для студентов)',
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['teacher'].queryset = User.objects.filter(role='teacher')
        self.fields['email'].required = True
    
    def clean(self):
        cleaned_data = super().clean()
        role = cleaned_data.get('role')
        teacher = cleaned_data.get('teacher')
        if role == 'student' and not teacher:
            raise ValidationError({
                'teacher': 'Для студента необходимо указать преподавателя'
            })
        if role != 'student' and teacher:
            cleaned_data['teacher'] = None
        return cleaned_data

# ФОРМЫ ДЛЯ ПРЕПОДАВАТЕЛЕЙ

class CourseForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = [
            'title', 'description', 'short_description', 
            'category', 'tags', 'level', 'status',
            'cover_image', 'promo_video', 'icon'
        ]
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Название курса'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-input',
                'rows': 4,
                'placeholder': 'Подробное описание курса'
            }),
            'short_description': forms.Textarea(attrs={
                'class': 'form-input',
                'rows': 2,
                'placeholder': 'Краткое описание (до 200 символов)'
            }),
            'category': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Категория курса'
            }),
            'tags': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'тег1, тег2, тег3'
            }),
            'level': forms.Select(attrs={'class': 'form-input'}),
            'status': forms.Select(attrs={'class': 'form-input'}),
            'cover_image': forms.ClearableFileInput(attrs={
                'class': 'form-input-file'
            }),
            'promo_video': forms.URLInput(attrs={
                'class': 'form-input',
                'placeholder': 'https://youtube.com/...'
            }),
            'icon': forms.Select(attrs={'class': 'form-input'}),
        }
        labels = {
            'title': 'Название курса',
            'description': 'Описание',
            'short_description': 'Краткое описание',
            'category': 'Категория',
            'tags': 'Теги',
            'level': 'Уровень сложности',
            'status': 'Статус',
            'cover_image': 'Обложка курса',
            'promo_video': 'Промо-видео (URL)',
            'icon': 'Иконка курса',
        }
    
    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
    
    def save(self, commit=True):
        course = super().save(commit=False)
        if self.user and not course.pk:
            course.teacher = self.user
        if commit:
            course.save()
        return course

class LessonForm(forms.ModelForm):
    class Meta:
        model = Lesson
        fields = [
            'course', 'title', 'lesson_type', 'description',
            'content', 'tags', 'order', 'is_free',
            'video_url', 'video_file', 'duration', 'thumbnail'
        ]
        widgets = {
            'course': forms.Select(attrs={'class': 'form-input'}),
            'title': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Название урока'
            }),
            'lesson_type': forms.Select(attrs={'class': 'form-input'}),
            'description': forms.Textarea(attrs={
                'class': 'form-input',
                'rows': 3,
                'placeholder': 'Краткое описание урока'
            }),
            'content': forms.Textarea(attrs={
                'class': 'form-input',
                'rows': 10,
                'placeholder': 'Содержание урока (поддерживается HTML)'
            }),
            'tags': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'тег1, тег2, тег3'
            }),
            'order': forms.NumberInput(attrs={
                'class': 'form-input',
                'min': 1
            }),
            'is_free': forms.CheckboxInput(attrs={
                'class': 'form-checkbox'
            }),
            'video_url': forms.URLInput(attrs={
                'class': 'form-input',
                'placeholder': 'https://youtube.com/...'
            }),
            'video_file': forms.ClearableFileInput(attrs={
                'class': 'form-input-file'
            }),
            'duration': forms.NumberInput(attrs={
                'class': 'form-input',
                'placeholder': 'в минутах',
                'min': 1
            }),
            'thumbnail': forms.ClearableFileInput(attrs={
                'class': 'form-input-file'
            }),
        }
        labels = {
            'course': 'Курс',
            'title': 'Название урока',
            'lesson_type': 'Тип урока',
            'description': 'Описание',
            'content': 'Содержание',
            'tags': 'Теги',
            'order': 'Порядковый номер',
            'is_free': 'Бесплатный урок',
            'video_url': 'Ссылка на видео',
            'video_file': 'Файл видео',
            'duration': 'Длительность (мин)',
            'thumbnail': 'Превью',
        }
    
    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if self.user:
            self.fields['course'].queryset = Course.objects.filter(teacher=self.user)

class ResourceForm(forms.ModelForm):
    class Meta:
        model = Resource
        fields = ['lesson', 'title', 'resource_type', 'file', 'url', 'order']
        widgets = {
            'lesson': forms.Select(attrs={'class': 'form-input'}),
            'title': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Название материала'
            }),
            'resource_type': forms.Select(attrs={'class': 'form-input'}),
            'file': forms.ClearableFileInput(attrs={
                'class': 'form-input-file'
            }),
            'url': forms.URLInput(attrs={
                'class': 'form-input',
                'placeholder': 'https://...'
            }),
            'order': forms.NumberInput(attrs={
                'class': 'form-input',
                'min': 1
            }),
        }
        labels = {
            'lesson': 'Урок',
            'title': 'Название',
            'resource_type': 'Тип материала',
            'file': 'Файл',
            'url': 'URL',
            'order': 'Порядковый номер',
        }
    
    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if self.user:
            self.fields['lesson'].queryset = Lesson.objects.filter(
                course__teacher=self.user
            )

class KnowledgeBaseForm(forms.ModelForm):
    class Meta:
        model = KnowledgeBase
        fields = [
            'title', 'description', 'tags',
            'department', 'folder', 'file', 'file_type', 'is_public'
        ]
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Название материала'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-input',
                'rows': 4,
                'placeholder': 'Описание материала'
            }),
            'tags': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'тег1, тег2, тег3'
            }),
            'department': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Отдел'
            }),
            'folder': forms.Select(attrs={'class': 'form-input'}),
            'file': forms.ClearableFileInput(attrs={
                'class': 'form-input-file'
            }),
            'file_type': forms.Select(attrs={'class': 'form-input'}),
            'is_public': forms.CheckboxInput(attrs={
                'class': 'form-checkbox'
            }),
        }
        labels = {
            'title': 'Название',
            'description': 'Описание',
            'category': 'Категория',
            'tags': 'Теги',
            'department': 'Отдел',
            'folder': 'Папка',
            'file': 'Файл',
            'file_type': 'Тип файла',
            'is_public': 'Публичный доступ',
        }
    
    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)

    def save(self, commit=True):
        instance = super().save(commit=False)
        if self.user:
            instance.author = self.user
        if instance.folder and instance.folder.category:
            instance.category = instance.folder.category
        else:
            instance.category = None
        if commit:
            instance.save()
        return instance


class KnowledgeFolderForm(forms.ModelForm):
    class Meta:
        model = KnowledgeFolder
        fields = ['name', 'description', 'parent', 'category']   # order убран
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Название папки'}),
            'description': forms.Textarea(attrs={'class': 'form-input', 'rows': 3, 'placeholder': 'Описание папки'}),
            'parent': forms.Select(attrs={'class': 'form-input'}),
            'category': forms.Select(attrs={'class': 'form-input'}),
        }
        labels = {
            'name': 'Название',
            'description': 'Описание',
            'parent': 'Родительская папка',
            'category': 'Категория',
        }

    def clean_parent(self):
        parent = self.cleaned_data.get('parent')
        category = self.cleaned_data.get('category')
        if parent and category and parent.category != category:
            raise forms.ValidationError("Родительская папка должна быть в той же категории.")
        return parent

class CourseStatusForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = ['status']
        widgets = {
            'status': forms.Select(attrs={
                'class': 'form-input',
                'onchange': 'this.form.submit()'
            }),
        }
        labels = {
            'status': 'Статус',
        }

class QuickLessonForm(forms.ModelForm):
    class Meta:
        model = Lesson
        fields = ['course', 'title', 'description', 'lesson_type']
        widgets = {
            'course': forms.Select(attrs={'class': 'form-input'}),
            'title': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Название урока'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-input',
                'rows': 2,
                'placeholder': 'Описание урока'
            }),
            'lesson_type': forms.Select(attrs={'class': 'form-input'}),
        }
        labels = {
            'course': 'Курс',
            'title': 'Название урока',
            'description': 'Описание',
            'lesson_type': 'Тип урока',
        }
    
    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if self.user:
            self.fields['course'].queryset = Course.objects.filter(teacher=self.user)

class BaseMaterialForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if self.user:
            self.fields['material'].queryset = KnowledgeBase.objects.filter(
                author=self.user
            ).order_by('-created_at')

class CourseMaterialForm(BaseMaterialForm):
    class Meta:
        model = CourseMaterial
        fields = ['material', 'order', 'is_required', 'description']
        widgets = {
            'material': forms.Select(attrs={
                'class': 'form-input',
                'data-placeholder': 'Выберите материал...'
            }),
            'order': forms.NumberInput(attrs={
                'class': 'form-input',
                'min': 0,
                'placeholder': '0'
            }),
            'is_required': forms.CheckboxInput(attrs={
                'class': 'form-checkbox'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-input',
                'rows': 3,
                'placeholder': 'Описание материала для этого курса (необязательно)'
            }),
        }
        labels = {
            'material': 'Материал',
            'order': 'Порядок',
            'is_required': 'Обязательный',
            'description': 'Описание для курса',
        }

class LessonMaterialForm(BaseMaterialForm):
    class Meta:
        model = LessonMaterial
        fields = ['material', 'order']
        widgets = {
            'material': forms.Select(attrs={
                'class': 'form-input',
                'data-placeholder': 'Выберите материал...'
            }),
            'order': forms.NumberInput(attrs={
                'class': 'form-input',
                'min': 0,
                'placeholder': '0'
            }),
        }
        labels = {
            'material': 'Материал',
            'order': 'Порядок',
        }

class MaterialChoiceForm(forms.Form):
    ADD_TO_CHOICES = [
        ('knowledge_base', '📁 Только в базу знаний'),
        ('course', '📚 В курс (и базу знаний)'),
        ('lesson', '🎬 В урок (и базу знаний)'),
    ]
    
    add_to = forms.ChoiceField(
        choices=ADD_TO_CHOICES,
        widget=forms.RadioSelect(attrs={'class': 'form-radio'}),
        label='Куда добавить материал?',
        initial='knowledge_base'
    )
    
    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        if self.user:
            self.fields['course'] = forms.ModelChoiceField(
                queryset=Course.objects.filter(teacher=self.user),
                required=False,
                widget=forms.Select(attrs={
                    'class': 'form-input',
                    'data-placeholder': 'Выберите курс...'
                }),
                label='Курс'
            )
            
            self.fields['lesson'] = forms.ModelChoiceField(
                queryset=Lesson.objects.filter(course__teacher=self.user),
                required=False,
                widget=forms.Select(attrs={
                    'class': 'form-input',
                    'data-placeholder': 'Выберите урок...'
                }),
                label='Урок'
            )

from .models import Quiz, Question, Option

class QuizForm(forms.ModelForm):
    class Meta:
        model = Quiz
        fields = ['description']   # оставляем только описание
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
        }
        labels = {
            'description': 'Описание теста',
        }


# main/forms.py
from .models import News

class NewsForm(forms.ModelForm):
    class Meta:
        model = News
        fields = ['title', 'content', 'image', 'is_pinned']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Заголовок новости'}),
            'content': forms.Textarea(attrs={'class': 'form-input', 'rows': 10, 'placeholder': 'Содержание новости...'}),
            'image': forms.ClearableFileInput(attrs={'class': 'form-input-file'}),
            'is_pinned': forms.CheckboxInput(attrs={'class': 'form-checkbox'}),
        }
        labels = {
            'title': 'Заголовок',
            'content': 'Содержание',
            'image': 'Изображение',
            'is_pinned': 'Закреплено',
        }