"""`--locale`: the product speaks one language, front and back."""
import pytest

from stapel_tools._frontend_templates import (
    MONOLITH_NAV_I18N_EN,
    MONOLITH_NAV_I18N_RU,
    STOREFRONT_I18N_EN,
    STOREFRONT_I18N_RU,
)
from stapel_tools.create_project import create_project


def _create(tmp_path, locale):
    create_project(
        name="app", project_type="monolith", title="App", url="https://x.dev",
        company_name="X", company_email="x@x.dev",
        modules=["core", "auth", "profiles", "notifications"],
        output_dir=tmp_path, use_submodules=False, init_git=False, locale=locale,
    )
    return tmp_path / "app"


def test_russian_copy_covers_every_english_key():
    assert set(STOREFRONT_I18N_RU) == set(STOREFRONT_I18N_EN)
    assert set(MONOLITH_NAV_I18N_RU) == set(MONOLITH_NAV_I18N_EN)


def test_ru_project_runs_in_russian(tmp_path):
    proj = _create(tmp_path, "ru")
    modules = (proj / "frontend/src/modules.tsx").read_text()
    assert 'createI18n({ locale: "ru" })' in modules
    for pkg, name in (("auth", "Auth"), ("profiles", "Profiles"), ("notifications", "Notifications")):
        assert f'import {{ register{name}I18nRu }} from "@stapel/{pkg}-react/i18n/ru";' in modules
        # the English floor first, the real catalogue after it
        assert modules.index(f"register{name}I18n(i18n);") < modules.index(f"register{name}I18nRu(i18n);")
    assert "registerShellI18nRu(i18n);" in modules
    assert 'registerStorefrontI18n(i18n, "ru");' in modules
    assert 'i18n.registerBundle("en"' not in modules
    assert "По этому адресу ничего нет" in (proj / "frontend/src/i18n/keys.ts").read_text()
    assert '<html lang="ru">' in (proj / "frontend/index.html").read_text()
    base = (proj / "svc-app/config/settings/base.py").read_text()
    assert 'LANGUAGE_CODE = "ru"' in base and 'LANGUAGES = [("ru", "Русский")]' in base
    # one language: the picker is routed, off the menu
    assert '"/app/settings/language": "hidden"' in (proj / "frontend/stapel.composition.json").read_text()


def test_en_project_is_unchanged(tmp_path):
    proj = _create(tmp_path, "en")
    modules = (proj / "frontend/src/modules.tsx").read_text()
    assert 'createI18n({ locale: "en" })' in modules and "/i18n/ru" not in modules
    assert "LANGUAGE_CODE" not in (proj / "svc-app/config/settings/base.py").read_text()


def test_unknown_locale_is_refused(tmp_path):
    with pytest.raises(SystemExit):
        _create(tmp_path, "de")
