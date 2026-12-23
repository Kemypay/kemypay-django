"""Guards on what this public repository contains: no internal name, no other contact address, no real-looking key,
crypto shown first."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import List

import kemypay_django

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", ".mypy_cache", "build", "dist", "var"}
SKIP_FILES = {"OPEN_QUESTIONS.md", ".env"}
SKIP_SUFFIXES = {".png", ".jpg", ".pyc", ".ico", ".sqlite3"}

# Internal names are checked by their SHA-256 fingerprint, so this public file never spells them out.
FORBIDDEN_FINGERPRINTS = {
    "7f9f0fee24a32d38",
    "32c002a10b29b0e3",
    "e0cdb825437213f3",
    "6fc5dc837b912078",
    "697e7458abc07661",
    "e112c4b7454aa135",
    "95a5bde3268419e6",
    "cb4043b2b7f31179",
    "7584adda721543c1",
}
WORD = re.compile(r"[a-z0-9]+(?:\.[a-z0-9]+)*")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-z]{2,}")
REAL_KEY = re.compile(r"\b(sk|pk)_(live|test)_(?!fake_)[A-Za-z0-9]{12,}")


def files() -> List[Path]:
    out = []
    for path in ROOT.rglob("*"):
        if any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts) or not path.is_file():
            continue
        if path.name in SKIP_FILES or path.suffix in SKIP_SUFFIXES or path.name == Path(__file__).name:
            continue
        out.append(path)
    return out


def fingerprint(word: str) -> str:
    return hashlib.sha256(word.encode()).hexdigest()[:16]


def test_names_no_payment_provider_or_internal_service() -> None:
    for path in files():
        words = WORD.findall(path.read_text(encoding="utf-8").lower())
        assert [w for w in words if fingerprint(w) in FORBIDDEN_FINGERPRINTS] == [], path


def test_worldwide_positioning() -> None:
    for path in files():
        text = path.read_text(encoding="utf-8").lower()
        assert "africa" not in text and "diaspora" not in text and "afrique" not in text, path


def test_hi_at_kemypay_is_the_only_contact() -> None:
    for path in files():
        for email in EMAIL.findall(path.read_text(encoding="utf-8")):
            assert email == "hi@kemypay.com", f"{path}: {email}"


def test_no_real_looking_key() -> None:
    for path in files():
        assert not REAL_KEY.search(path.read_text(encoding="utf-8")), path


def test_readme_shows_crypto_before_mobile_money() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert readme.index("crypto_payments.create") < readme.index("mobile_money_collections.create")
    assert readme.index("example-crypto.png") < readme.index("example-mobile-money.png")
    assert readme.lower().index("crypto") < readme.lower().index("mobile money")


def test_versions_match() -> None:
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert f'version = "{kemypay_django.VERSION}"' in pyproject
    assert f"## {kemypay_django.VERSION} — " in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")


def test_readme_images_are_absolute_and_exist() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    base = "https://raw.githubusercontent.com/Kemypay/kemypay-django/main/docs/screenshots/"
    images = re.findall(r'<img src="([^"]+)"', readme)
    assert images
    for image in images:
        assert image.startswith(base), image
        path = ROOT / "docs" / "screenshots" / image[len(base):]
        assert path.is_file() and path.stat().st_size < 300_000, path


def test_example_prices_usd_first() -> None:
    views = (ROOT / "examples" / "shop" / "shop" / "views.py").read_text(encoding="utf-8")
    assert views.index('"USD"') < views.index('"XAF"')
    template = (ROOT / "examples" / "shop" / "shop" / "templates" / "shop" / "checkout.html").read_text(encoding="utf-8")
    assert template.index('id="tab-crypto"') < template.index('id="tab-mm"')
