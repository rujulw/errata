"""Store immutable original files in the sources tree."""

import hashlib
import os
import stat
import tempfile
from pathlib import Path


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def store_original(source: Path, sources: Path) -> Path:
    """Copy an original to a SHA-256 path and return its stored path."""
    sources.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        digest = hashlib.sha256()
        with source.open("rb") as original:
            with tempfile.NamedTemporaryFile(
                mode="wb", prefix=".incoming-", dir=sources, delete=False
            ) as temporary:
                temporary_path = Path(temporary.name)
                for chunk in iter(lambda: original.read(1024 * 1024), b""):
                    temporary.write(chunk)
                    digest.update(chunk)

        checksum = digest.hexdigest()
        destination = sources / checksum[:2] / f"{checksum}{source.suffix.lower()}"
        destination.parent.mkdir(exist_ok=True)
        temporary_path.chmod(0o444)
        try:
            os.link(temporary_path, destination)
        except FileExistsError:
            mode = destination.lstat().st_mode
            if (
                not stat.S_ISREG(mode)
                or mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH)
                or _sha256_file(destination) != checksum
            ):
                raise FileExistsError(
                    f"stored original differs: {destination}"
                ) from None
        return destination
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
