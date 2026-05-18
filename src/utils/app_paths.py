import os
import shutil
import sys

from src.utils.resource_path import resource_path

_PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..")
)


def is_bundled() -> bool:
    return getattr(sys, "frozen", False) or hasattr(sys, "_MEIPASS")


def get_app_dir() -> str:
    if is_bundled():
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        app_dir = os.path.join(exe_dir, "MSPlayRoom")
        try:
            os.makedirs(app_dir, exist_ok=True)
            return app_dir
        except OSError:
            pass
        base = os.getenv("LOCALAPPDATA") or os.path.expanduser("~")
        return os.path.join(base, "MSPlayRoom")
    return _PROJECT_ROOT


def get_data_dir() -> str:
    return os.path.join(get_app_dir(), "data")


def get_covers_dir() -> str:
    return os.path.join(get_app_dir(), "covers")


def get_backgrounds_dir() -> str:
    return os.path.join(get_app_dir(), "backgrounds")


def get_games_json() -> str:
    return os.path.join(get_data_dir(), "games.json")


def ensure_app_dirs() -> None:
    os.makedirs(get_data_dir(), exist_ok=True)
    os.makedirs(get_covers_dir(), exist_ok=True)
    os.makedirs(get_backgrounds_dir(), exist_ok=True)


def _filename(stored_path: str | None) -> str | None:
    if not stored_path:
        return None
    name = os.path.basename(stored_path.replace("\\", "/"))
    return name or None


def canonical_cover_path(path: str | None) -> str | None:
    """Valor gravado no games.json (só o nome do arquivo)."""
    return _filename(path)


def canonical_background_path(path: str | None) -> str | None:
    return _filename(path)


def _legacy_candidates(stored_path: str, media_kind: str) -> list[str]:
    filename = _filename(stored_path)
    if not filename:
        return []

    dest_dir = get_covers_dir() if media_kind == "covers" else get_backgrounds_dir()
    candidates: list[str] = []
    seen: set[str] = set()

    def add(path: str | None) -> None:
        if not path:
            return
        key = os.path.normcase(os.path.abspath(path))
        if key not in seen:
            seen.add(key)
            candidates.append(path)

    add(stored_path)
    add(os.path.join(dest_dir, filename))
    add(os.path.join(_PROJECT_ROOT, stored_path))
    add(os.path.join(_PROJECT_ROOT, "assets", media_kind, filename))
    add(os.path.join(_PROJECT_ROOT, media_kind, filename))

    local_app = os.path.join(os.getenv("LOCALAPPDATA") or "", "MSPlayRoom")
    if local_app:
        add(os.path.join(local_app, media_kind, filename))
        add(os.path.join(local_app, "assets", media_kind, filename))

    if not os.path.isabs(stored_path):
        try:
            add(resource_path(stored_path))
        except Exception:
            pass

    return candidates


def migrate_user_data_from_localappdata() -> None:
    """Mantém capas/fundos baixados antes da pasta ao lado do .exe."""
    if not is_bundled():
        return

    local_app = os.path.join(os.getenv("LOCALAPPDATA") or "", "MSPlayRoom")
    if not os.path.isdir(local_app):
        return

    app_dir = get_app_dir()
    if os.path.normcase(local_app) == os.path.normcase(app_dir):
        return

    for sub in ("covers", "backgrounds", "data"):
        src = os.path.join(local_app, sub)
        dst = os.path.join(app_dir, sub)
        if not os.path.isdir(src):
            continue
        try:
            os.makedirs(dst, exist_ok=True)
            for name in os.listdir(src):
                src_file = os.path.join(src, name)
                dst_file = os.path.join(dst, name)
                if os.path.isfile(src_file) and not os.path.isfile(dst_file):
                    shutil.copy2(src_file, dst_file)
        except OSError:
            continue


def _resolve_to_dir(stored_path: str | None, dest_dir: str, media_kind: str) -> str | None:
    if not stored_path:
        return None

    ensure_app_dirs()
    filename = _filename(stored_path)
    if not filename:
        return None

    target = os.path.join(dest_dir, filename)
    if os.path.isfile(target):
        return target

    for candidate in _legacy_candidates(stored_path, media_kind):
        if os.path.isfile(candidate):
            if os.path.normcase(os.path.abspath(candidate)) != os.path.normcase(target):
                try:
                    shutil.copy2(candidate, target)
                except OSError:
                    return candidate
            if os.path.isfile(target):
                return target
            return candidate

    return None


def resolve_cover_path(stored_path: str | None) -> str | None:
    return _resolve_to_dir(stored_path, get_covers_dir(), "covers")


def resolve_background_path(stored_path: str | None) -> str | None:
    return _resolve_to_dir(stored_path, get_backgrounds_dir(), "backgrounds")


def migrate_games_json_if_needed(target_path: str) -> None:
    """Copia games.json legado para o diretório persistente do app."""
    if os.path.isfile(target_path):
        return

    legacy_sources = [
        os.path.join(_PROJECT_ROOT, "data", "games.json"),
    ]
    if is_bundled():
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        legacy_sources.extend([
            os.path.join(exe_dir, "data", "games.json"),
            os.path.join(
                os.getenv("LOCALAPPDATA") or "",
                "MSPlayRoom",
                "data",
                "games.json",
            ),
        ])

    for source in legacy_sources:
        if source and os.path.isfile(source):
            try:
                os.makedirs(os.path.dirname(target_path), exist_ok=True)
                shutil.copy2(source, target_path)
                return
            except OSError:
                continue


def _init_app_storage() -> None:
    ensure_app_dirs()
    migrate_user_data_from_localappdata()


_init_app_storage()
