"""
Выпускает новый WorkerToken для пользователя (личная очередь на ВМ-обработчике).

Примеры:
    python manage.py issue_worker_token ann --label "личный ВМ-токен"
    python manage.py issue_worker_token --all

Сырой токен печатается ОДИН РАЗ в консоль — сервер хранит только SHA-256
хэш и не может показать его повторно. Скопируйте JSON в WORKER_TOKENS_JSON
в .env воркера на ВМ: {"<id_пользователя>": "<этот_токен>"}.
"""
import json

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from pdf_scan.models import WorkerToken

User = get_user_model()


class Command(BaseCommand):
    help = 'Выпускает WorkerToken: один пользователь или --all (JSON в консоль).'

    def add_arguments(self, parser):
        parser.add_argument(
            'username', nargs='?', default='',
            help='логин пользователя; не нужен вместе с --all',
        )
        parser.add_argument(
            '--all', action='store_true',
            help='выпустить токен каждому активному пользователю, напечатать JSON',
        )
        parser.add_argument('--label', default='', help='метка для админки, например "ВМ 211"')

    def handle(self, *args, **options):
        all_users = options['all']
        username = (options['username'] or '').strip()
        if all_users and username:
            raise CommandError('Укажите либо логин, либо --all, не оба.')
        if not all_users and not username:
            raise CommandError('Укажите логин или флаг --all.')

        if all_users:
            self._issue_all(options['label'])
            return

        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            raise CommandError('Пользователь %r не найден' % username)

        mapping = self._issue_users([user], options['label'])
        self._print_one(user, mapping[str(user.pk)])

    def _issue_all(self, label):
        users = list(User.objects.filter(is_active=True).order_by('pk'))
        if not users:
            raise CommandError('Нет активных пользователей.')
        mapping = self._issue_users(users, label or 'массовый выпуск')
        self.stdout.write(json.dumps(mapping, ensure_ascii=False, indent=2))
        self.stderr.write(self.style.WARNING(
            'Сохраните JSON сейчас — повторно показать сырые токены нельзя.'
        ))

    def _issue_users(self, users, label):
        mapping = {}
        for user in users:
            _obj, raw = WorkerToken.issue(user, label=label)
            mapping[str(user.pk)] = raw
        return mapping

    def _print_one(self, user, raw):
        self.stdout.write(self.style.SUCCESS(
            'Токен для %s (user id=%s) выпущен:' % (user.username, user.pk)
        ))
        self.stdout.write(raw)
        self.stdout.write(self.style.WARNING(
            'Сохраните его сейчас — повторно показать нельзя, хранится только хэш.'
        ))
