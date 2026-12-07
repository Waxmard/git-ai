from __future__ import annotations

import shutil
from pathlib import Path

from setuptools import build_meta as _orig
from setuptools.build_meta import *

_ROOT = Path(__file__).resolve().parent
_DEST = _ROOT / "python" / "git_ai" / "_sh"


def _sync_bash() -> None:
    if _DEST.exists():
        shutil.rmtree(_DEST)
    for sub in ("bin", "lib"):
        shutil.copytree(_ROOT / sub, _DEST / sub)


def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
    _sync_bash()
    return _orig.build_wheel(wheel_directory, config_settings, metadata_directory)


def build_sdist(sdist_directory, config_settings=None):
    _sync_bash()
    return _orig.build_sdist(sdist_directory, config_settings)
