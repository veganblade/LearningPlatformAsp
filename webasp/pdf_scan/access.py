from django.conf import settings


def private_tag_check_allowed(user):
    if not getattr(user, 'is_authenticated', False):
        return False
    allowed = set()
    for item in getattr(settings, 'TAG_CHECK_PRIVATE_USERS', ()) or ():
        name = str(item).strip().casefold()
        if name:
            allowed.add(name)
    if not allowed:
        return False
    names = {
        (getattr(user, 'username', '') or '').strip().casefold(),
        (getattr(user, 'email', '') or '').strip().casefold(),
    }
    names.discard('')
    return bool(names & allowed)
