import os
from pathlib import Path


def strip_path_quotes(path):
    path = (path or '').strip()
    if len(path) >= 2 and path[0] == path[-1] and path[0] in ('"', "'"):
        return path[1:-1].strip()
    return path


def fold_path(path):
    path = (path or '').replace('\\', '/').strip()
    while path.endswith('/') and path not in ('/', '//'):
        path = path[:-1]
    return path


def parse_path_lines(text):
    lines = []
    seen = set()
    for raw in (text or '').splitlines():
        line = strip_path_quotes(raw)
        if not line:
            continue
        key = fold_path(line).casefold()
        if key in seen:
            continue
        seen.add(key)
        lines.append(line)
    return lines


def apply_share_map(user_path, share_map):
    folded = fold_path(user_path)
    folded_key = folded.casefold()
    ranked = sorted(share_map or (), key=lambda pair: len(fold_path(pair[0])), reverse=True)
    for src, dst in ranked:
        src_f = fold_path(src).casefold()
        if folded_key == src_f:
            return dst
        if folded_key.startswith(src_f + '/'):
            return fold_path(dst) + folded[len(src_f):]
    return user_path


def _as_os_path(path):
    if os.name == 'nt':
        folded = fold_path(path)
        if folded.startswith('//'):
            return folded.replace('/', '\\')
        return path
    return fold_path(path)


def allowed_roots(share_map):
    roots = []
    for _src, dst in share_map or ():
        candidate = Path(_as_os_path(dst))
        try:
            roots.append(candidate.resolve())
        except OSError:
            roots.append(candidate)
    return roots


class SharePathError(ValueError):
    pass


def resolve_share_path(raw, share_map, size_limit):
    line = strip_path_quotes(raw)
    if not line:
        raise SharePathError('Пустая строка.')

    path = Path(_as_os_path(apply_share_map(line, share_map)))
    try:
        real = path.resolve()
    except OSError as exc:
        raise SharePathError('Не удалось открыть «%s»: %s' % (line, exc)) from exc

    roots = allowed_roots(share_map)
    if not roots or not any(_is_under(real, root) for root in roots):
        raise SharePathError('Путь вне разрешённой сетевой папки: %s' % line)
    if not real.is_file():
        raise SharePathError('Файл не найден: %s' % line)
    if not real.name.lower().endswith('.pdf'):
        raise SharePathError('«%s» — не PDF.' % real.name)
    if real.stat().st_size > size_limit:
        cap = size_limit // (1024 * 1024)
        raise SharePathError('«%s» больше %s МБ.' % (real.name, cap))
    return real


def _is_under(real, root):
    try:
        real.relative_to(root)
        return True
    except ValueError:
        return False
