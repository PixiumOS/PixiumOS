"""Загрузка файлов-ресурсов: помощник, CPU-скрипт, установщик, polkit, CSS."""
import os


_APP_DIR = os.path.dirname(os.path.realpath(__file__))


def _load(name: str) -> str:
    """Прочитать файл-ресурс из папки приложения. Отсутствие файла — фатальная ошибка:
    пустую строку нельзя молча установить в систему вместо помощника."""
    with open(os.path.join(_APP_DIR, name), "r", encoding="utf-8") as fh:
        return fh.read()


HELPER_SRC = _load("pixeltweak_helper.py")
CPU_APPLY_SRC = _load("pixeltweak_cpu_apply.sh")
BOOTSTRAP_CODE = _load("pixeltweak_bootstrap.py")
POLICY_XML = _load("pixeltweak_policy.xml")
CSS_TEMPLATE = _load("pixeltweak_style.css")
