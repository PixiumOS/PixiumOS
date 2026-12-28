"""Что и с какими правами должно лежать в системе после установки помощника."""
from pixeltweak_assets import CPU_APPLY_SRC, HELPER_SRC, POLICY_XML
from pixeltweak_config import CACHECLEAN_SCRIPT, CPU_APPLY_PATH, HELPER_PATH, POLICY_PATH


# Минимальный шаблон cacheclean.sh. Используется ТОЛЬКО если файла нет вовсе —
# существующий (кастомный) скрипт никогда не перезаписывается.
CACHE_SCRIPT_SRC = "#!/bin/sh\nsync\necho 3 > /proc/sys/vm/drop_caches\n"

# Что должно лежать в системе (путь, содержимое, права)
BOOTSTRAP_FILES = [
    (HELPER_PATH, HELPER_SRC, 0o755),
    (CPU_APPLY_PATH, CPU_APPLY_SRC, 0o755),
    (CACHECLEAN_SCRIPT, CACHE_SCRIPT_SRC, 0o755),
    (POLICY_PATH, POLICY_XML, 0o644),
]
 
# Файлы из BOOTSTRAP_FILES, которые создаются только если их ещё нет и никогда не
# перезаписываются (пользовательский cacheclean.sh с уведомлениями и т. п.)
PRESERVE_IF_EXISTS = {CACHECLEAN_SCRIPT}
