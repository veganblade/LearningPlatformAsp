from .access import private_tag_check_allowed


def private_tag_check(request):
    return {
        'can_tag_check_private': private_tag_check_allowed(getattr(request, 'user', None)),
    }
