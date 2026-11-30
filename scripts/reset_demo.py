"""Borra los registros y borradores generados por las demos.

No elimina las trazas locales ni los documentos internos. Úsalo antes de grabar el
vídeo para que los identificadores empiecen de nuevo en 0001.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from agent import config  # noqa: E402


def main() -> int:
    config.ensure_dirs()
    deleted: list[str] = []
    for folder, pattern in (
        (config.REGISTRY_DIR, "*.jsonl"),
        (config.DRAFTS_DIR, "*.md"),
    ):
        for path in sorted(folder.glob(pattern)):
            path.unlink()
            deleted.append(path.relative_to(config.BASE_DIR).as_posix())

    if deleted:
        print(f"Borrados {len(deleted)} ficheros:")
        for item in deleted:
            print(f" - {item}")
    else:
        print("No había registros ni borradores que borrar.")
    print("Las trazas locales de data/trazas/ se conservan.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
