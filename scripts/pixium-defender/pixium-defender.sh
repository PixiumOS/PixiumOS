#!/usr/bin/env bash
# ══════════════════════════════════════════════════════════════════════════════
#  Pixium Defender — лёгкий локальный антивирус для Ubuntu / Ubuntu-based / Rhino
#  Один файл. Без ClamAV, без pip-пакетов, без сети.
#  Использует только то, что уже есть в Ubuntu Desktop: bash, python3 (стандартная
#  библиотека), системный GTK3 (окна) и systemd (фоновая работа).
#
#  Установка (пароль нужен один раз, потому что пишем в /usr/share):
#      sudo bash pixium-defender.sh install
#  Дальше из любой папки, без пароля:
#      pixium-defender quick scan
#      pixium-defender full scan
#      pixium-defender help
# ══════════════════════════════════════════════════════════════════════════════
SELF="$(readlink -f -- "${BASH_SOURCE[0]}")"
PY=/usr/bin/python3
if [ ! -x "$PY" ]; then
    echo "Pixium Defender: не найден $PY" >&2
    exit 1
fi
exec "$PY" -I -c '
import sys
path = sys.argv[1]
code = open(path, encoding="utf-8").read().split("\n#__PYTHON__\n", 1)[1]
sys.argv = [path] + sys.argv[2:]
exec(compile(code, "pixium-defender", "exec"), globals())
' "$SELF" "$@"
exit 1
#__PYTHON__
import base64, binascii, bz2, ctypes, fcntl, gzip, hashlib, io, json, lzma
import multiprocessing, os, pwd, random, re, select, shutil, signal, stat
import struct, subprocess, sys, tarfile, time, zipfile, zlib
from collections import OrderedDict

VERSION = "1.0"
SELF = sys.argv[0]
NAME = "pixium-defender"
INSTALL_DIR = "/usr/share/pixium-defender"
INSTALLED = INSTALL_DIR + "/pixium-defender.sh"
BIN_LINK = "/usr/bin/pixium-defender"
UNIT_FILE = "/etc/systemd/user/pixium-defender.service"
AUTOSTART = "/etc/xdg/autostart/pixium-defender.desktop"

HOME = os.path.expanduser("~")
USER = pwd.getpwuid(os.getuid()).pw_name


def xdg(var, default):
    return os.environ.get(var) or os.path.join(HOME, default)


CONF_DIR = os.path.join(xdg("XDG_CONFIG_HOME", ".config"), NAME)
DATA_DIR = os.path.join(xdg("XDG_DATA_HOME", ".local/share"), NAME)
STATE_DIR = os.path.join(xdg("XDG_STATE_HOME", ".local/state"), NAME)
QUAR_DIR = os.path.join(DATA_DIR, "quarantine")
# Язык общий с EasyHelper: тот же файл ~/.local/share/easyhelper/settings.json (ключ "lang")
SETTINGS = os.path.join(xdg("XDG_DATA_HOME", ".local/share"), "easyhelper", "settings.json")
ALLOW = os.path.join(CONF_DIR, "allow.json")
PENDING = os.path.join(STATE_DIR, "pending.json")
HEARTBEAT = os.path.join(STATE_DIR, "heartbeat")
LOG = os.path.join(STATE_DIR, "defender.log")

# ───────────────────────────── языки ─────────────────────────────
LANGUAGES = [
    ("ru", "Русский", "Russian", "ru"),
    ("uk", "Українська", "Ukrainian", "uk"),
    ("en", "English", "English", "en"),
    ("fr", "Français", "French", "fr"),
    ("es", "Español", "Spanish", "es"),
    ("pt", "Português", "Portuguese", "pt"),
    ("de", "Deutsch", "German", "de"),
    ("fi", "Suomi", "Finnish", "fi"),
    ("id", "Bahasa Indonesia", "Indonesian", "id"),
    ("zh_CN", "简体中文", "Chinese (Mandarin)", "zh-CN"),
    ("hi", "हिन्दी", "Hindi", "hi"),
    ("ko", "한국어", "Korean", "ko"),
    ("tr", "Türkçe", "Turkish", "tr"),
    ("ja", "日本語", "Japanese", "ja"),
]
LANG_INDEX = {l[0]: l for l in LANGUAGES}
LANGS = [(l[0], l[1]) for l in LANGUAGES]        # код -> название на своём языке
LANG_POS = {l[0]: i for i, l in enumerate(LANGUAGES)}
RTL_LANGS = set()


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            v = json.load(f)
        return v if isinstance(v, type(default)) else default
    except (OSError, ValueError):
        return default


def save_json(path, value):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(value, f)
    os.replace(tmp, path)


def default_lang():
    code = load_json(SETTINGS, {}).get("lang")
    if code in LANG_INDEX:
        return code
    env = os.environ.get("LC_ALL") or os.environ.get("LANG") or "ru"
    return "uk" if env.startswith("uk") else "en" if env.startswith("en") else "ru"


def save_lang(code):
    """Записывает язык в общий файл настроек, не трогая остальные ключи."""
    data = load_json(SETTINGS, {})
    data["lang"] = code
    save_json(SETTINGS, data)


CUR = default_lang()

TEXT = {
    # ключ: тексты по порядку LANGUAGES — ru, uk, en, fr, es, pt, de, fi, id, zh_CN, hi, ko, tr, ja
    "eicar": (
        "Стандартный тестовый вирус EICAR. Сам по себе безвреден: так проверяют антивирусы.",  # ru
        "Стандартний тестовий вірус EICAR. Сам по собі нешкідливий: так перевіряють антивіруси.",  # uk
        "Standard EICAR antivirus test file. Harmless by itself; used to test antiviruses.",  # en
        "Fichier de test antivirus standard EICAR. Inoffensif en lui-même ; sert à tester les antivirus.",  # fr
        "Archivo de prueba estándar EICAR para antivirus. Inofensivo por sí solo; sirve para probar antivirus.",  # es
        "Arquivo de teste padrão EICAR para antivírus. Inofensivo por si só; serve para testar antivírus.",  # pt
        "Standard-Testdatei EICAR für Virenscanner. Allein harmlos; dient zum Testen von Virenscannern.",  # de
        "Tavallinen EICAR-virustestitiedosto. Itsessään vaaraton; käytetään virustorjuntaohjelmien testaamiseen.",  # fi
        "File uji antivirus standar EICAR. Tidak berbahaya sendiri; dipakai untuk menguji antivirus.",  # id
        "标准 EICAR 杀毒测试文件。本身无害，用于测试杀毒软件。",  # zh_CN
        "मानक EICAR एंटीवायरस टेस्ट फ़ाइल। यह अपने आप में हानिरहित है; एंटीवायरस जाँचने के लिए होती है।",  # hi
        "표준 EICAR 백신 테스트 파일입니다. 그 자체로는 무해하며 백신을 시험하는 데 쓰입니다.",  # ko
        "Standart EICAR antivirüs test dosyası. Kendi başına zararsızdır; antivirüsleri denemek için kullanılır.",  # tr
        "標準的なEICARウイルス対策テスト用ファイルです。それ自体は無害で、ウイルス対策ソフトのテストに使われます。",  # ja
    ),
    "eicar_in": (
        "Внутри файла есть тестовая строка EICAR.",  # ru
        "Усередині файлу є тестовий рядок EICAR.",  # uk
        "The file contains the EICAR test string.",  # en
        "Le fichier contient la chaîne de test EICAR.",  # fr
        "El archivo contiene la cadena de prueba EICAR.",  # es
        "O arquivo contém a sequência de teste EICAR.",  # pt
        "Die Datei enthält den EICAR-Teststring.",  # de
        "Tiedosto sisältää EICAR-testimerkkijonon.",  # fi
        "File berisi string uji EICAR.",  # id
        "文件包含 EICAR 测试字符串。",  # zh_CN
        "फ़ाइल में EICAR टेस्ट स्ट्रिंग है।",  # hi
        "파일에 EICAR 테스트 문자열이 들어 있습니다.",  # ko
        "Dosya EICAR test metnini içeriyor.",  # tr
        "ファイルにEICARテスト文字列が含まれています。",  # ja
    ),
    "revshell": (
        "Обратная оболочка: даёт чужому компьютеру управлять вашим.",  # ru
        "Зворотна оболонка: дає чужому комп’ютеру керувати вашим.",  # uk
        "Reverse shell: lets a remote machine control yours.",  # en
        "Reverse shell : permet à un ordinateur distant de contrôler le vôtre.",  # fr
        "Reverse shell: permite que un equipo remoto controle el tuyo.",  # es
        "Reverse shell: permite que um computador remoto controle o seu.",  # pt
        "Reverse Shell: Ein fremder Rechner kann Ihren Computer fernsteuern.",  # de
        "Reverse shell: antaa toisen koneen hallita omaa konettasi.",  # fi
        "Reverse shell: memungkinkan komputer lain mengendalikan komputer Anda.",  # id
        "反向 Shell：让远程电脑控制你的电脑。",  # zh_CN
        "रिवर्स शेल: किसी दूर के कंप्यूटर को आपका कंप्यूटर चलाने देता है।",  # hi
        "리버스 셸: 원격 컴퓨터가 내 컴퓨터를 조종할 수 있게 합니다.",  # ko
        "Ters kabuk (reverse shell): uzaktaki bir bilgisayarın sizinkini yönetmesini sağlar.",  # tr
        "リバースシェル：遠隔のコンピューターがあなたのコンピューターを操作できるようにします。",  # ja
    ),
    "pipe_sh": (
        "Скачивает код из сети и сразу выполняет его.",  # ru
        "Завантажує код з мережі й одразу виконує його.",  # uk
        "Downloads code and executes it immediately.",  # en
        "Télécharge du code et l’exécute aussitôt.",  # fr
        "Descarga código y lo ejecuta de inmediato.",  # es
        "Baixa código e o executa imediatamente.",  # pt
        "Lädt Code herunter und führt ihn sofort aus.",  # de
        "Lataa koodin ja suorittaa sen heti.",  # fi
        "Mengunduh kode lalu langsung menjalankannya.",  # id
        "下载代码并立即执行。",  # zh_CN
        "कोड डाउनलोड करके तुरंत चला देता है।",  # hi
        "코드를 내려받아 바로 실행합니다.",  # ko
        "Kodu indirir ve hemen çalıştırır.",  # tr
        "コードをダウンロードして、すぐに実行します。",  # ja
    ),
    "drop_run": (
        "Скачивает файл во временную папку, делает программой и запускает.",  # ru
        "Завантажує файл у тимчасову теку, робить програмою та запускає.",  # uk
        "Downloads into a temp folder, makes it executable and runs it.",  # en
        "Télécharge dans un dossier temporaire, rend exécutable et lance.",  # fr
        "Descarga en una carpeta temporal, lo hace ejecutable y lo lanza.",  # es
        "Baixa para uma pasta temporária, torna executável e executa.",  # pt
        "Lädt in einen temporären Ordner herunter, macht die Datei ausführbar und startet sie.",  # de
        "Lataa tilapäiskansioon, tekee tiedostosta suoritettavan ja käynnistää sen.",  # fi
        "Mengunduh ke folder sementara, menjadikannya dapat dieksekusi, lalu menjalankannya.",  # id
        "下载到临时文件夹，设为可执行并运行。",  # zh_CN
        "अस्थायी फ़ोल्डर में डाउनलोड करता है, चलने योग्य बनाता है और चलाता है।",  # hi
        "임시 폴더에 내려받아 실행 가능하게 만든 뒤 실행합니다.",  # ko
        "Geçici klasöre indirir, çalıştırılabilir yapar ve çalıştırır.",  # tr
        "一時フォルダーにダウンロードし、実行可能にして実行します。",  # ja
    ),
    "b64_exec": (
        "Выполняет скрытую (закодированную) команду.",  # ru
        "Виконує приховану (закодовану) команду.",  # uk
        "Executes a hidden (encoded) command.",  # en
        "Exécute une commande cachée (encodée).",  # fr
        "Ejecuta un comando oculto (codificado).",  # es
        "Executa um comando oculto (codificado).",  # pt
        "Führt einen versteckten (codierten) Befehl aus.",  # de
        "Suorittaa piilotetun (koodatun) komennon.",  # fi
        "Menjalankan perintah tersembunyi (terenkode).",  # id
        "执行隐藏（已编码）的命令。",  # zh_CN
        "छिपी हुई (एन्कोडेड) कमांड चलाता है।",  # hi
        "숨겨진(인코딩된) 명령을 실행합니다.",  # ko
        "Gizlenmiş (kodlanmış) bir komutu çalıştırır.",  # tr
        "隠された（エンコードされた）コマンドを実行します。",  # ja
    ),
    "b64_hidden": (
        "Внутри закодированного блока спрятан опасный код.",  # ru
        "Усередині закодованого блоку схований небезпечний код.",  # uk
        "Dangerous code is hidden inside an encoded block.",  # en
        "Du code dangereux est caché dans un bloc encodé.",  # fr
        "Código peligroso oculto dentro de un bloque codificado.",  # es
        "Código perigoso escondido dentro de um bloco codificado.",  # pt
        "Gefährlicher Code ist in einem codierten Block versteckt.",  # de
        "Vaarallinen koodi on piilotettu koodattuun lohkoon.",  # fi
        "Kode berbahaya disembunyikan di dalam blok terenkode.",  # id
        "危险代码被藏在编码块中。",  # zh_CN
        "खतरनाक कोड एन्कोडेड ब्लॉक के अंदर छिपा है।",  # hi
        "위험한 코드가 인코딩된 블록 안에 숨어 있습니다.",  # ko
        "Tehlikeli kod, kodlanmış bir bloğun içine gizlenmiş.",  # tr
        "危険なコードがエンコードされたブロックの中に隠されています。",  # ja
    ),
    "wipe": (
        "Команда уничтожения данных или диска.",  # ru
        "Команда знищення даних або диска.",  # uk
        "Command that destroys data or a whole disk.",  # en
        "Commande qui détruit des données ou un disque entier.",  # fr
        "Comando que destruye datos o un disco completo.",  # es
        "Comando que destrói dados ou um disco inteiro.",  # pt
        "Befehl, der Daten oder einen ganzen Datenträger zerstört.",  # de
        "Komento, joka tuhoaa tietoja tai koko levyn.",  # fi
        "Perintah yang menghancurkan data atau seluruh disk.",  # id
        "会销毁数据或整个磁盘的命令。",  # zh_CN
        "डेटा या पूरी डिस्क नष्ट करने वाली कमांड।",  # hi
        "데이터나 디스크 전체를 파괴하는 명령입니다.",  # ko
        "Verileri veya diskin tamamını yok eden komut.",  # tr
        "データやディスク全体を破壊するコマンドです。",  # ja
    ),
    "wipe_home": (
        "Удаляет всю домашнюю папку.",  # ru
        "Видаляє всю домашню теку.",  # uk
        "Deletes the entire home folder.",  # en
        "Supprime tout le dossier personnel.",  # fr
        "Borra toda la carpeta personal.",  # es
        "Apaga toda a pasta pessoal.",  # pt
        "Löscht den gesamten Home-Ordner.",  # de
        "Poistaa koko kotikansion.",  # fi
        "Menghapus seluruh folder home.",  # id
        "删除整个主文件夹。",  # zh_CN
        "पूरा होम फ़ोल्डर मिटा देता है।",  # hi
        "홈 폴더 전체를 삭제합니다.",  # ko
        "Ev klasörünün tamamını siler.",  # tr
        "ホームフォルダー全体を削除します。",  # ja
    ),
    "forkbomb": (
        "Fork-бомба: намертво вешает компьютер.",  # ru
        "Fork-бомба: намертво вішає комп’ютер.",  # uk
        "Fork bomb: freezes the computer.",  # en
        "Fork bomb : fige l’ordinateur.",  # fr
        "Fork bomb: bloquea el equipo.",  # es
        "Fork bomb: trava o computador.",  # pt
        "Fork-Bombe: Lässt den Computer einfrieren.",  # de
        "Fork-pommi: jäädyttää tietokoneen.",  # fi
        "Fork bomb: membuat komputer macet.",  # id
        "Fork 炸弹：会让电脑卡死。",  # zh_CN
        "Fork बम: कंप्यूटर को जाम कर देता है।",  # hi
        "Fork 폭탄: 컴퓨터를 멈추게 합니다.",  # ko
        "Fork bombası: bilgisayarı dondurur.",  # tr
        "フォーク爆弾：コンピューターをフリーズさせます。",  # ja
    ),
    "miner": (
        "Признаки скрытого майнера криптовалюты.",  # ru
        "Ознаки прихованого майнера криптовалюти.",  # uk
        "Signs of a cryptocurrency miner.",  # en
        "Signes d’un mineur de cryptomonnaie.",  # fr
        "Señales de un minero de criptomonedas.",  # es
        "Sinais de um minerador de criptomoedas.",  # pt
        "Anzeichen für einen Kryptowährungs-Miner.",  # de
        "Merkkejä kryptovaluutan louhijasta.",  # fi
        "Tanda-tanda penambang mata uang kripto.",  # id
        "发现加密货币挖矿迹象。",  # zh_CN
        "क्रिप्टोकरेंसी माइनर के संकेत।",  # hi
        "암호화폐 채굴 프로그램의 흔적입니다.",  # ko
        "Kripto para madencisi belirtileri.",  # tr
        "暗号資産マイナーの兆候があります。",  # ja
    ),
    "preload": (
        "Подмена системных библиотек (приём руткитов).",  # ru
        "Підміна системних бібліотек (прийом руткітів).",  # uk
        "System library hijacking (rootkit technique).",  # en
        "Détournement de bibliothèque système (technique de rootkit).",  # fr
        "Secuestro de una biblioteca del sistema (técnica de rootkit).",  # es
        "Sequestro de biblioteca do sistema (técnica de rootkit).",  # pt
        "Kapern von Systembibliotheken (Rootkit-Technik).",  # de
        "Järjestelmäkirjastojen kaappaus (rootkit-tekniikka).",  # fi
        "Pembajakan pustaka sistem (teknik rootkit).",  # id
        "劫持系统库（rootkit 手法）。",  # zh_CN
        "सिस्टम लाइब्रेरी की हाइजैकिंग (रूटकिट तकनीक)।",  # hi
        "시스템 라이브러리 가로채기(루트킷 기법)입니다.",  # ko
        "Sistem kitaplığının ele geçirilmesi (rootkit yöntemi).",  # tr
        "システムライブラリの乗っ取り（ルートキットの手口）です。",  # ja
    ),
    "persist": (
        "Прописывает себя в автозапуск вместе с загрузкой кода.",  # ru
        "Прописує себе в автозапуск разом із завантаженням коду.",  # uk
        "Installs itself into autostart together with remote code.",  # en
        "S’installe au démarrage automatique avec du code distant.",  # fr
        "Se instala en el inicio automático junto con código remoto.",  # es
        "Instala-se na inicialização automática junto com código remoto.",  # pt
        "Installiert sich zusammen mit Remote-Code im Autostart.",  # de
        "Asentaa itsensä automaattikäynnistykseen etäkoodin kanssa.",  # fi
        "Memasang dirinya ke autostart bersama kode jarak jauh.",  # id
        "将自己连同远程代码一起加入开机自启。",  # zh_CN
        "रिमोट कोड के साथ खुद को ऑटोस्टार्ट में डाल लेता है।",  # hi
        "원격 코드와 함께 자동 시작에 스스로를 설치합니다.",  # ko
        "Uzaktan kodla birlikte kendini otomatik başlatmaya ekler.",  # tr
        "リモートコードとともに、自動起動に自身を登録します。",  # ja
    ),
    "sshkey": (
        "Добавляет чужой ключ для входа по SSH.",  # ru
        "Додає чужий ключ для входу по SSH.",  # uk
        "Adds an SSH key that allows remote login.",  # en
        "Ajoute une clé SSH permettant une connexion à distance.",  # fr
        "Añade una clave SSH que permite el acceso remoto.",  # es
        "Adiciona uma chave SSH que permite acesso remoto.",  # pt
        "Fügt einen SSH-Schlüssel hinzu, der Fernzugriff erlaubt.",  # de
        "Lisää SSH-avaimen, joka sallii etäkirjautumisen.",  # fi
        "Menambahkan kunci SSH yang memungkinkan login jarak jauh.",  # id
        "添加允许远程登录的 SSH 密钥。",  # zh_CN
        "ऐसी SSH कुंजी जोड़ता है जिससे दूर से लॉगिन हो सके।",  # hi
        "원격 로그인을 허용하는 SSH 키를 추가합니다.",  # ko
        "Uzaktan girişe izin veren bir SSH anahtarı ekler.",  # tr
        "リモートログインを可能にするSSHキーを追加します。",  # ja
    ),
    "hide": (
        "Стирает историю команд (заметает следы).",  # ru
        "Стирає історію команд (замітає сліди).",  # uk
        "Wipes command history (covers tracks).",  # en
        "Efface l’historique des commandes (masque ses traces).",  # fr
        "Borra el historial de comandos (oculta sus huellas).",  # es
        "Apaga o histórico de comandos (esconde seus rastros).",  # pt
        "Löscht den Befehlsverlauf (verwischt Spuren).",  # de
        "Tyhjentää komentohistorian (peittää jäljet).",  # fi
        "Menghapus riwayat perintah (menutupi jejak).",  # id
        "清除命令历史（掩盖痕迹）。",  # zh_CN
        "कमांड इतिहास मिटाता है (निशान छिपाने के लिए)।",  # hi
        "명령 기록을 지웁니다(흔적 감추기).",  # ko
        "Komut geçmişini siler (izleri gizler).",  # tr
        "コマンド履歴を消去します（痕跡を隠します）。",  # ja
    ),
    "unguard": (
        "Отключает защиту системы (брандмауэр, AppArmor).",  # ru
        "Вимикає захист системи (брандмауер, AppArmor).",  # uk
        "Disables system protection (firewall, AppArmor).",  # en
        "Désactive la protection du système (pare-feu, AppArmor).",  # fr
        "Desactiva la protección del sistema (cortafuegos, AppArmor).",  # es
        "Desativa a proteção do sistema (firewall, AppArmor).",  # pt
        "Schaltet den Systemschutz ab (Firewall, AppArmor).",  # de
        "Poistaa järjestelmän suojauksen käytöstä (palomuuri, AppArmor).",  # fi
        "Menonaktifkan perlindungan sistem (firewall, AppArmor).",  # id
        "关闭系统防护（防火墙、AppArmor）。",  # zh_CN
        "सिस्टम सुरक्षा बंद करता है (फ़ायरवॉल, AppArmor)।",  # hi
        "시스템 보호 기능(방화벽, AppArmor)을 끕니다.",  # ko
        "Sistem korumasını kapatır (güvenlik duvarı, AppArmor).",  # tr
        "システム保護（ファイアウォール、AppArmor）を無効にします。",  # ja
    ),
    "stealer": (
        "Читает ключи или пароли и отправляет их по сети.",  # ru
        "Читає ключі чи паролі та надсилає їх мережею.",  # uk
        "Reads keys or passwords and sends them over the network.",  # en
        "Lit des clés ou des mots de passe et les envoie sur le réseau.",  # fr
        "Lee claves o contraseñas y las envía por la red.",  # es
        "Lê chaves ou senhas e as envia pela rede.",  # pt
        "Liest Schlüssel oder Passwörter und sendet sie über das Netzwerk.",  # de
        "Lukee avaimia tai salasanoja ja lähettää ne verkkoon.",  # fi
        "Membaca kunci atau kata sandi lalu mengirimnya lewat jaringan.",  # id
        "读取密钥或密码并通过网络发送。",  # zh_CN
        "कुंजियाँ या पासवर्ड पढ़कर नेटवर्क पर भेजता है।",  # hi
        "키나 비밀번호를 읽어 네트워크로 보냅니다.",  # ko
        "Anahtarları veya parolaları okuyup ağ üzerinden gönderir.",  # tr
        "キーやパスワードを読み取り、ネットワークで送信します。",  # ja
    ),
    "ransom": (
        "Поведение вымогателя: шифрует файлы и удаляет оригиналы.",  # ru
        "Поведінка вимагача: шифрує файли та видаляє оригінали.",  # uk
        "Ransomware behaviour: encrypts files and removes originals.",  # en
        "Comportement de rançongiciel : chiffre les fichiers et supprime les originaux.",  # fr
        "Comportamiento de ransomware: cifra archivos y elimina los originales.",  # es
        "Comportamento de ransomware: criptografa arquivos e remove os originais.",  # pt
        "Verhalten von Ransomware: verschlüsselt Dateien und löscht die Originale.",  # de
        "Kiristysohjelman toimintaa: salaa tiedostot ja poistaa alkuperäiset.",  # fi
        "Perilaku ransomware: mengenkripsi file dan menghapus file asli.",  # id
        "勒索软件行为：加密文件并删除原件。",  # zh_CN
        "रैनसमवेयर जैसा व्यवहार: फ़ाइलें एन्क्रिप्ट करता है और मूल फ़ाइलें हटा देता है।",  # hi
        "랜섬웨어 행동: 파일을 암호화하고 원본을 지웁니다.",  # ko
        "Fidye yazılımı davranışı: dosyaları şifreler ve orijinallerini siler.",  # tr
        "ランサムウェアの挙動：ファイルを暗号化し、元のファイルを削除します。",  # ja
    ),
    "note": (
        "Похоже на записку вымогателя.",  # ru
        "Схоже на записку вимагача.",  # uk
        "Looks like a ransom note.",  # en
        "Ressemble à une demande de rançon.",  # fr
        "Parece una nota de rescate.",  # es
        "Parece uma nota de resgate.",  # pt
        "Sieht aus wie eine Lösegeldforderung.",  # de
        "Näyttää kiristysviestiltä.",  # fi
        "Terlihat seperti surat tebusan.",  # id
        "看起来像勒索信。",  # zh_CN
        "फिरौती के नोट जैसा दिखता है।",  # hi
        "랜섬 안내문처럼 보입니다.",  # ko
        "Fidye notuna benziyor.",  # tr
        "身代金要求メッセージのように見えます。",  # ja
    ),
    "keylog": (
        "Перехватывает нажатия клавиш и отправляет их.",  # ru
        "Перехоплює натискання клавіш і надсилає їх.",  # uk
        "Captures keystrokes and sends them away.",  # en
        "Enregistre les frappes au clavier et les envoie ailleurs.",  # fr
        "Captura las pulsaciones del teclado y las envía fuera.",  # es
        "Captura o que é digitado no teclado e envia para fora.",  # pt
        "Zeichnet Tastenanschläge auf und sendet sie weg.",  # de
        "Tallentaa näppäinpainallukset ja lähettää ne pois.",  # fi
        "Merekam ketikan tombol dan mengirimkannya.",  # id
        "记录按键并发送出去。",  # zh_CN
        "कीस्ट्रोक पकड़कर बाहर भेजता है।",  # hi
        "키 입력을 가로채 외부로 보냅니다.",  # ko
        "Tuş vuruşlarını kaydeder ve dışarı gönderir.",  # tr
        "キー入力を記録して外部に送信します。",  # ja
    ),
    "webshell": (
        "Веб-шелл: удалённое выполнение команд на сервере.",  # ru
        "Веб-шел: віддалене виконання команд на сервері.",  # uk
        "Web shell: remote command execution.",  # en
        "Web shell : exécution de commandes à distance.",  # fr
        "Web shell: ejecución remota de comandos.",  # es
        "Web shell: execução remota de comandos.",  # pt
        "Web-Shell: Ausführung von Befehlen aus der Ferne.",  # de
        "Web shell: komentojen suorittaminen etänä.",  # fi
        "Web shell: eksekusi perintah dari jarak jauh.",  # id
        "Web shell：远程执行命令。",  # zh_CN
        "Web shell: दूर से कमांड चलाना।",  # hi
        "웹 셸: 원격 명령 실행입니다.",  # ko
        "Web shell: uzaktan komut çalıştırma.",  # tr
        "Webシェル：遠隔からコマンドを実行します。",  # ja
    ),
    "powershell": (
        "Опасный сценарий Windows (PowerShell).",  # ru
        "Небезпечний сценарій Windows (PowerShell).",  # uk
        "Dangerous Windows PowerShell script.",  # en
        "Script Windows PowerShell dangereux.",  # fr
        "Script de Windows PowerShell peligroso.",  # es
        "Script perigoso do Windows PowerShell.",  # pt
        "Gefährliches Windows-PowerShell-Skript.",  # de
        "Vaarallinen Windows PowerShell -skripti.",  # fi
        "Skrip Windows PowerShell yang berbahaya.",  # id
        "危险的 Windows PowerShell 脚本。",  # zh_CN
        "खतरनाक Windows PowerShell स्क्रिप्ट।",  # hi
        "위험한 Windows PowerShell 스크립트입니다.",  # ko
        "Tehlikeli Windows PowerShell betiği.",  # tr
        "危険なWindows PowerShellスクリプトです。",  # ja
    ),
    "launcher": (
        "Ярлык, который тайно запускает опасную команду.",  # ru
        "Ярлик, що таємно запускає небезпечну команду.",  # uk
        "Launcher that secretly runs a dangerous command.",  # en
        "Lanceur qui exécute en secret une commande dangereuse.",  # fr
        "Lanzador que ejecuta en secreto un comando peligroso.",  # es
        "Inicializador que executa em segredo um comando perigoso.",  # pt
        "Starter, der heimlich einen gefährlichen Befehl ausführt.",  # de
        "Käynnistin, joka suorittaa salaa vaarallisen komennon.",  # fi
        "Peluncur yang diam-diam menjalankan perintah berbahaya.",  # id
        "暗中运行危险命令的启动器。",  # zh_CN
        "चुपके से खतरनाक कमांड चलाने वाला लॉन्चर।",  # hi
        "위험한 명령을 몰래 실행하는 실행기입니다.",  # ko
        "Tehlikeli bir komutu gizlice çalıştıran başlatıcı.",  # tr
        "危険なコマンドをこっそり実行するランチャーです。",  # ja
    ),
    "double_ext": (
        "Двойное расширение: программа маскируется под документ.",  # ru
        "Подвійне розширення: програма маскується під документ.",  # uk
        "Double extension: a program disguised as a document.",  # en
        "Double extension : un programme déguisé en document.",  # fr
        "Doble extensión: un programa disfrazado de documento.",  # es
        "Extensão dupla: um programa disfarçado de documento.",  # pt
        "Doppelte Dateiendung: Ein Programm tarnt sich als Dokument.",  # de
        "Kaksoispääte: ohjelma on naamioitu asiakirjaksi.",  # fi
        "Ekstensi ganda: program yang menyamar sebagai dokumen.",  # id
        "双重扩展名：程序伪装成文档。",  # zh_CN
        "दोहरा एक्सटेंशन: प्रोग्राम को दस्तावेज़ जैसा दिखाया गया है।",  # hi
        "이중 확장자: 프로그램이 문서로 위장하고 있습니다.",  # ko
        "Çift uzantı: belge gibi görünen bir program.",  # tr
        "二重拡張子：書類に見せかけたプログラムです。",  # ja
    ),
    "rtlo": (
        "В имени скрытый символ, переворачивающий текст.",  # ru
        "В імені прихований символ, що перевертає текст.",  # uk
        "The name contains a hidden text-reversing character.",  # en
        "Le nom contient un caractère caché qui inverse le texte.",  # fr
        "El nombre contiene un carácter oculto que invierte el texto.",  # es
        "O nome contém um caractere oculto que inverte o texto.",  # pt
        "Der Name enthält ein verstecktes Zeichen zur Textumkehrung.",  # de
        "Nimi sisältää piilotetun tekstin suunnan vaihtavan merkin.",  # fi
        "Nama berisi karakter tersembunyi yang membalik teks.",  # id
        "名称中含有隐藏的文字反转字符。",  # zh_CN
        "नाम में टेक्स्ट उलटने वाला छिपा अक्षर है।",  # hi
        "이름에 글자 방향을 뒤집는 숨은 문자가 들어 있습니다.",  # ko
        "Ad, metni ters çeviren gizli bir karakter içeriyor.",  # tr
        "名前に、文字の向きを逆にする隠し文字が含まれています。",  # ja
    ),
    "fake_type": (
        "Под видом картинки или документа лежит программа.",  # ru
        "Під виглядом картинки чи документа лежить програма.",  # uk
        "A program is disguised as a picture or document.",  # en
        "Un programme est déguisé en image ou en document.",  # fr
        "Un programa se hace pasar por una imagen o un documento.",  # es
        "Um programa está disfarçado de imagem ou documento.",  # pt
        "Ein Programm tarnt sich als Bild oder Dokument.",  # de
        "Ohjelma on naamioitu kuvaksi tai asiakirjaksi.",  # fi
        "Program menyamar sebagai gambar atau dokumen.",  # id
        "程序伪装成图片或文档。",  # zh_CN
        "प्रोग्राम को चित्र या दस्तावेज़ जैसा दिखाया गया है।",  # hi
        "프로그램이 그림이나 문서로 위장하고 있습니다.",  # ko
        "Bir program resim veya belge gibi gösteriliyor.",  # tr
        "プログラムが画像や書類に見せかけられています。",  # ja
    ),
    "packed": (
        "Программа упакована (UPX), содержимое скрыто.",  # ru
        "Програму запаковано (UPX), вміст прихований.",  # uk
        "Packed executable (UPX); contents are hidden.",  # en
        "Exécutable compressé (UPX) ; son contenu est caché.",  # fr
        "Ejecutable empaquetado (UPX); su contenido está oculto.",  # es
        "Executável compactado (UPX); o conteúdo está oculto.",  # pt
        "Gepackte ausführbare Datei (UPX); der Inhalt ist verborgen.",  # de
        "Pakattu suoritettava tiedosto (UPX); sisältö on piilotettu.",  # fi
        "File eksekusi yang dipaketkan (UPX); isinya disembunyikan.",  # id
        "加壳的可执行文件（UPX），内容被隐藏。",  # zh_CN
        "पैक किया गया एक्ज़ीक्यूटेबल (UPX); सामग्री छिपी है।",  # hi
        "압축된 실행 파일(UPX)이며 내용이 숨겨져 있습니다.",  # ko
        "Paketlenmiş çalıştırılabilir dosya (UPX); içeriği gizli.",  # tr
        "パックされた実行ファイル（UPX）です。中身は隠されています。",  # ja
    ),
    "botnet": (
        "Строки, характерные для ботнета.",  # ru
        "Рядки, характерні для ботнету.",  # uk
        "Strings typical for a botnet.",  # en
        "Chaînes typiques d’un botnet.",  # fr
        "Cadenas típicas de una botnet.",  # es
        "Textos típicos de uma botnet.",  # pt
        "Zeichenfolgen, die typisch für ein Botnetz sind.",  # de
        "Botnetille tyypillisiä merkkijonoja.",  # fi
        "String yang khas untuk botnet.",  # id
        "僵尸网络常见的字符串。",  # zh_CN
        "बॉटनेट के विशिष्ट स्ट्रिंग।",  # hi
        "봇넷에서 흔히 보이는 문자열입니다.",  # ko
        "Botnet için tipik metinler.",  # tr
        "ボットネットに典型的な文字列があります。",  # ja
    ),
    "tmp_elf": (
        "Неизвестная программа лежит во временной папке.",  # ru
        "Невідома програма лежить у тимчасовій теці.",  # uk
        "Unknown program in a temporary folder.",  # en
        "Programme inconnu dans un dossier temporaire.",  # fr
        "Programa desconocido en una carpeta temporal.",  # es
        "Programa desconhecido em uma pasta temporária.",  # pt
        "Unbekanntes Programm in einem temporären Ordner.",  # de
        "Tuntematon ohjelma tilapäiskansiossa.",  # fi
        "Program tidak dikenal di folder sementara.",  # id
        "临时文件夹中的未知程序。",  # zh_CN
        "अस्थायी फ़ोल्डर में अज्ञात प्रोग्राम।",  # hi
        "임시 폴더에 있는 알 수 없는 프로그램입니다.",  # ko
        "Geçici klasörde bilinmeyen program.",  # tr
        "一時フォルダー内の不明なプログラムです。",  # ja
    ),
    "hidden_elf": (
        "Скрытая программа в домашней папке.",  # ru
        "Прихована програма в домашній теці.",  # uk
        "Hidden program in the home folder.",  # en
        "Programme caché dans le dossier personnel.",  # fr
        "Programa oculto en la carpeta personal.",  # es
        "Programa oculto na pasta pessoal.",  # pt
        "Verstecktes Programm im Home-Ordner.",  # de
        "Piilotettu ohjelma kotikansiossa.",  # fi
        "Program tersembunyi di folder home.",  # id
        "主文件夹中的隐藏程序。",  # zh_CN
        "होम फ़ोल्डर में छिपा प्रोग्राम।",  # hi
        "홈 폴더에 있는 숨은 프로그램입니다.",  # ko
        "Ev klasöründe gizli program.",  # tr
        "ホームフォルダー内の隠しプログラムです。",  # ja
    ),
    "inject": (
        "Windows-программа умеет внедряться в чужие процессы.",  # ru
        "Windows-програма вміє впроваджуватись у чужі процеси.",  # uk
        "Windows program able to inject into other processes.",  # en
        "Programme Windows capable de s’injecter dans d’autres processus.",  # fr
        "Programa de Windows capaz de inyectarse en otros procesos.",  # es
        "Programa do Windows capaz de se injetar em outros processos.",  # pt
        "Windows-Programm, das sich in andere Prozesse einschleusen kann.",  # de
        "Windows-ohjelma, joka voi tunkeutua muihin prosesseihin.",  # fi
        "Program Windows yang dapat menyusup ke proses lain.",  # id
        "能注入其他进程的 Windows 程序。",  # zh_CN
        "दूसरी प्रक्रियाओं में घुसने में सक्षम Windows प्रोग्राम।",  # hi
        "다른 프로세스에 침투할 수 있는 Windows 프로그램입니다.",  # ko
        "Başka işlemlere kod enjekte edebilen Windows programı.",  # tr
        "他のプロセスにコードを注入できるWindowsプログラムです。",  # ja
    ),
    "pdf_js": (
        "PDF сам запускает скрипт при открытии.",  # ru
        "PDF сам запускає скрипт під час відкриття.",  # uk
        "PDF runs a script automatically when opened.",  # en
        "Le PDF exécute un script automatiquement à l’ouverture.",  # fr
        "El PDF ejecuta un script automáticamente al abrirse.",  # es
        "O PDF executa um script automaticamente ao ser aberto.",  # pt
        "Das PDF führt beim Öffnen automatisch ein Skript aus.",  # de
        "PDF suorittaa skriptin automaattisesti avattaessa.",  # fi
        "PDF menjalankan skrip secara otomatis saat dibuka.",  # id
        "PDF 打开时会自动运行脚本。",  # zh_CN
        "PDF खुलते ही अपने आप स्क्रिप्ट चलाती है।",  # hi
        "PDF를 열면 스크립트가 자동으로 실행됩니다.",  # ko
        "PDF, açılınca otomatik olarak bir betik çalıştırıyor.",  # tr
        "PDFが開くと自動的にスクリプトを実行します。",  # ja
    ),
    "pdf_launch": (
        "PDF пытается запускать программы.",  # ru
        "PDF намагається запускати програми.",  # uk
        "PDF tries to launch programs.",  # en
        "Le PDF tente de lancer des programmes.",  # fr
        "El PDF intenta lanzar programas.",  # es
        "O PDF tenta iniciar programas.",  # pt
        "Das PDF versucht, Programme zu starten.",  # de
        "PDF yrittää käynnistää ohjelmia.",  # fi
        "PDF mencoba menjalankan program.",  # id
        "PDF 试图启动程序。",  # zh_CN
        "PDF प्रोग्राम चलाने की कोशिश करती है।",  # hi
        "PDF가 프로그램을 실행하려고 합니다.",  # ko
        "PDF programları başlatmaya çalışıyor.",  # tr
        "PDFがプログラムを起動しようとします。",  # ja
    ),
    "macro_auto": (
        "Документ с макросом, который запускается сам.",  # ru
        "Документ із макросом, що запускається сам.",  # uk
        "Document with an auto-running macro.",  # en
        "Document avec une macro à exécution automatique.",  # fr
        "Documento con una macro de ejecución automática.",  # es
        "Documento com macro de execução automática.",  # pt
        "Dokument mit automatisch startendem Makro.",  # de
        "Asiakirja, jossa on automaattisesti käynnistyvä makro.",  # fi
        "Dokumen dengan makro yang berjalan otomatis.",  # id
        "带自动运行宏的文档。",  # zh_CN
        "अपने आप चलने वाले मैक्रो वाला दस्तावेज़।",  # hi
        "자동 실행 매크로가 있는 문서입니다.",  # ko
        "Otomatik çalışan makrolu belge.",  # tr
        "自動実行されるマクロを含む書類です。",  # ja
    ),
    "macro": (
        "Документ содержит макросы.",  # ru
        "Документ містить макроси.",  # uk
        "Document contains macros.",  # en
        "Le document contient des macros.",  # fr
        "El documento contiene macros.",  # es
        "O documento contém macros.",  # pt
        "Dokument enthält Makros.",  # de
        "Asiakirja sisältää makroja.",  # fi
        "Dokumen berisi makro.",  # id
        "文档包含宏。",  # zh_CN
        "दस्तावेज़ में मैक्रो हैं।",  # hi
        "문서에 매크로가 들어 있습니다.",  # ko
        "Belge makro içeriyor.",  # tr
        "書類にマクロが含まれています。",  # ja
    ),
    "bomb": (
        "Похоже на «архивную бомбу».",  # ru
        "Схоже на «архівну бомбу».",  # uk
        "Looks like an archive bomb.",  # en
        "Ressemble à une bombe d’archive.",  # fr
        "Parece una bomba de archivo comprimido.",  # es
        "Parece uma bomba de arquivo compactado.",  # pt
        "Sieht aus wie eine Archivbombe.",  # de
        "Näyttää arkistopommilta.",  # fi
        "Terlihat seperti bom arsip.",  # id
        "看起来像压缩炸弹。",  # zh_CN
        "आर्काइव बम जैसा दिखता है।",  # hi
        "압축 폭탄처럼 보입니다.",  # ko
        "Arşiv bombasına benziyor.",  # tr
        "アーカイブ爆弾のように見えます。",  # ja
    ),
    "enc_zip": (
        "Зашифрованный архив с программой — проверить содержимое нельзя.",  # ru
        "Зашифрований архів із програмою — перевірити вміст неможливо.",  # uk
        "Encrypted archive with a program; contents cannot be checked.",  # en
        "Archive chiffrée contenant un programme ; impossible de vérifier son contenu.",  # fr
        "Archivo cifrado con un programa; no se puede comprobar su contenido.",  # es
        "Arquivo criptografado com um programa; não é possível verificar o conteúdo.",  # pt
        "Verschlüsseltes Archiv mit einem Programm; der Inhalt kann nicht geprüft werden.",  # de
        "Salattu arkisto, jossa on ohjelma; sisältöä ei voi tarkistaa.",  # fi
        "Arsip terenkripsi berisi program; isinya tidak dapat diperiksa.",  # id
        "含有程序的加密压缩包，无法检查内容。",  # zh_CN
        "प्रोग्राम वाला एन्क्रिप्टेड आर्काइव; सामग्री जाँची नहीं जा सकती।",  # hi
        "프로그램이 든 암호화된 압축 파일이라 내용을 검사할 수 없습니다.",  # ko
        "İçinde program bulunan şifreli arşiv; içerik denetlenemiyor.",  # tr
        "プログラムを含む暗号化アーカイブです。中身は確認できません。",  # ja
    ),
    "p_deleted": (
        "Работающая программа удалила свой файл из временной папки.",  # ru
        "Запущена програма видалила свій файл із тимчасової теки.",  # uk
        "A running program deleted its own file from a temp folder.",  # en
        "Un programme en cours d’exécution a supprimé son propre fichier d’un dossier temporaire.",  # fr
        "Un programa en ejecución borró su propio archivo de una carpeta temporal.",  # es
        "Um programa em execução apagou o próprio arquivo de uma pasta temporária.",  # pt
        "Ein laufendes Programm hat seine eigene Datei aus einem temporären Ordner gelöscht.",  # de
        "Käynnissä oleva ohjelma poisti oman tiedostonsa tilapäiskansiosta.",  # fi
        "Program yang sedang berjalan menghapus file miliknya sendiri dari folder sementara.",  # id
        "正在运行的程序从临时文件夹删除了自己的文件。",  # zh_CN
        "चल रहे प्रोग्राम ने अस्थायी फ़ोल्डर से अपनी फ़ाइल खुद मिटा दी।",  # hi
        "실행 중인 프로그램이 임시 폴더에서 자기 파일을 삭제했습니다.",  # ko
        "Çalışan bir program kendi dosyasını geçici klasörden sildi.",  # tr
        "実行中のプログラムが、一時フォルダーから自身のファイルを削除しました。",  # ja
    ),
    "p_tmp": (
        "Программа запущена из временной папки.",  # ru
        "Програму запущено з тимчасової теки.",  # uk
        "A program is running from a temporary folder.",  # en
        "Un programme s’exécute depuis un dossier temporaire.",  # fr
        "Un programa se ejecuta desde una carpeta temporal.",  # es
        "Um programa está sendo executado a partir de uma pasta temporária.",  # pt
        "Ein Programm läuft aus einem temporären Ordner.",  # de
        "Ohjelma on käynnissä tilapäiskansiosta.",  # fi
        "Program berjalan dari folder sementara.",  # id
        "有程序正从临时文件夹运行。",  # zh_CN
        "एक प्रोग्राम अस्थायी फ़ोल्डर से चल रहा है।",  # hi
        "프로그램이 임시 폴더에서 실행되고 있습니다.",  # ko
        "Bir program geçici klasörden çalışıyor.",  # tr
        "プログラムが一時フォルダーから実行されています。",  # ja
    ),
    "sys_preload": (
        "Файл /etc/ld.so.preload не пуст: так прячутся руткиты.",  # ru
        "Файл /etc/ld.so.preload не порожній: так ховаються руткіти.",  # uk
        "/etc/ld.so.preload is not empty: rootkits hide this way.",  # en
        "/etc/ld.so.preload n’est pas vide : les rootkits se cachent ainsi.",  # fr
        "/etc/ld.so.preload no está vacío: los rootkits se ocultan así.",  # es
        "/etc/ld.so.preload não está vazio: rootkits se escondem assim.",  # pt
        "/etc/ld.so.preload ist nicht leer: So verstecken sich Rootkits.",  # de
        "/etc/ld.so.preload ei ole tyhjä: rootkitit piilottavat itsensä näin.",  # fi
        "/etc/ld.so.preload tidak kosong: rootkit bersembunyi dengan cara ini.",  # id
        "/etc/ld.so.preload 不是空的：rootkit 常用此法隐藏自己。",  # zh_CN
        "/etc/ld.so.preload खाली नहीं है: रूटकिट इसी तरह छिपते हैं।",  # hi
        "/etc/ld.so.preload 가 비어 있지 않습니다: 루트킷이 이렇게 숨습니다.",  # ko
        "/etc/ld.so.preload boş değil: rootkitler bu yolla gizlenir.",  # tr
        "/etc/ld.so.preload が空ではありません。ルートキットはこの方法で隠れます。",  # ja
    ),
    "lv4": (
        "КРИТИЧЕСКАЯ УГРОЗА",  # ru
        "КРИТИЧНА ЗАГРОЗА",  # uk
        "CRITICAL THREAT",  # en
        "MENACE CRITIQUE",  # fr
        "AMENAZA CRÍTICA",  # es
        "AMEAÇA CRÍTICA",  # pt
        "KRITISCHE BEDROHUNG",  # de
        "KRIITTINEN UHKA",  # fi
        "ANCAMAN KRITIS",  # id
        "严重威胁！",  # zh_CN
        "अत्यंत गंभीर खतरा!",  # hi
        "치명적인 위협!",  # ko
        "KRİTİK TEHDİT",  # tr
        "【重大な脅威】",  # ja
    ),
    "lv3": (
        "СИЛЬНАЯ УГРОЗА",  # ru
        "СИЛЬНА ЗАГРОЗА",  # uk
        "HIGH THREAT",  # en
        "MENACE ÉLEVÉE",  # fr
        "AMENAZA ALTA",  # es
        "AMEAÇA ALTA",  # pt
        "HOHE BEDROHUNG",  # de
        "KORKEA UHKA",  # fi
        "ANCAMAN TINGGI",  # id
        "高危威胁！",  # zh_CN
        "बड़ा खतरा!",  # hi
        "높은 위협!",  # ko
        "YÜKSEK TEHDİT",  # tr
        "【高い脅威】",  # ja
    ),
    "lv2": (
        "СРЕДНЯЯ УГРОЗА",  # ru
        "СЕРЕДНЯ ЗАГРОЗА",  # uk
        "MEDIUM THREAT",  # en
        "MENACE MOYENNE",  # fr
        "AMENAZA MEDIA",  # es
        "AMEAÇA MÉDIA",  # pt
        "MITTLERE BEDROHUNG",  # de
        "KESKITASON UHKA",  # fi
        "ANCAMAN SEDANG",  # id
        "中等威胁！",  # zh_CN
        "मध्यम खतरा!",  # hi
        "중간 위협!",  # ko
        "ORTA TEHDİT",  # tr
        "【中程度の脅威】",  # ja
    ),
    "lv1": (
        "СТРАННЫЙ ФАЙЛ",  # ru
        "ДИВНИЙ ФАЙЛ",  # uk
        "SUSPICIOUS FILE",  # en
        "FICHIER SUSPECT",  # fr
        "ARCHIVO SOSPECHOSO",  # es
        "ARQUIVO SUSPEITO",  # pt
        "VERDÄCHTIGE DATEI",  # de
        "EPÄILYTTÄVÄ TIEDOSTO",  # fi
        "FILE MENCURIGAKAN",  # id
        "可疑文件！",  # zh_CN
        "संदिग्ध फ़ाइल!",  # hi
        "의심스러운 파일!",  # ko
        "ŞÜPHELİ DOSYA",  # tr
        "【不審なファイル】",  # ja
    ),
    "adv4": (
        "Не открывайте этот файл. Лучше удалить.",  # ru
        "Не відкривайте цей файл. Краще видалити.",  # uk
        "Do not open this file. Deleting is advised.",  # en
        "N’ouvrez pas ce fichier. Il est conseillé de le supprimer.",  # fr
        "No abras este archivo. Se recomienda eliminarlo.",  # es
        "Não abra este arquivo. Recomendamos excluí-lo.",  # pt
        "Öffnen Sie diese Datei nicht. Löschen wird empfohlen.",  # de
        "Älä avaa tätä tiedostoa. Poistaminen on suositeltavaa.",  # fi
        "Jangan buka file ini. Disarankan untuk menghapusnya.",  # id
        "请勿打开此文件。建议删除。",  # zh_CN
        "यह फ़ाइल न खोलें। इसे हटाना बेहतर है।",  # hi
        "이 파일을 열지 마세요. 삭제를 권장합니다.",  # ko
        "Bu dosyayı açmayın. Silmeniz önerilir.",  # tr
        "このファイルを開かないでください。削除をおすすめします。",  # ja
    ),
    "adv3": (
        "Не запускайте. Если не вы это создали — в карантин.",  # ru
        "Не запускайте. Якщо це створили не ви — у карантин.",  # uk
        "Do not run it. If you did not create it, quarantine it.",  # en
        "Ne l’exécutez pas. Si vous ne l’avez pas créé, mettez-le en quarantaine.",  # fr
        "No lo ejecutes. Si no lo creaste tú, ponlo en cuarentena.",  # es
        "Não o execute. Se você não o criou, coloque-o em quarentena.",  # pt
        "Nicht ausführen. Wenn Sie sie nicht selbst erstellt haben, verschieben Sie sie in Quarantäne.",  # de
        "Älä suorita sitä. Jos et tehnyt sitä itse, siirrä se karanteeniin.",  # fi
        "Jangan jalankan. Jika bukan Anda yang membuatnya, karantina file ini.",  # id
        "请勿运行。如果不是你创建的，请隔离。",  # zh_CN
        "इसे न चलाएँ। अगर आपने नहीं बनाई, तो क्वारंटीन करें।",  # hi
        "실행하지 마세요. 직접 만든 파일이 아니라면 격리하세요.",  # ko
        "Çalıştırmayın. Kendiniz oluşturmadıysanız karantinaya alın.",  # tr
        "実行しないでください。自分で作成していなければ、隔離してください。",  # ja
    ),
    "adv2": (
        "Проверьте, откуда файл. Сомневаетесь — в карантин.",  # ru
        "Перевірте, звідки файл. Сумніваєтесь — у карантин.",  # uk
        "Check where it came from. If unsure, quarantine it.",  # en
        "Vérifiez d’où il vient. En cas de doute, mettez-le en quarantaine.",  # fr
        "Comprueba de dónde viene. Si tienes dudas, ponlo en cuarentena.",  # es
        "Verifique de onde ele veio. Em caso de dúvida, coloque-o em quarentena.",  # pt
        "Prüfen Sie, woher sie stammt. Im Zweifel in Quarantäne verschieben.",  # de
        "Tarkista, mistä se tuli. Jos olet epävarma, siirrä karanteeniin.",  # fi
        "Periksa asalnya. Jika ragu, karantina saja.",  # id
        "检查它的来源。不确定就隔离。",  # zh_CN
        "जाँचें कि यह कहाँ से आई। पक्का न हो तो क्वारंटीन करें।",  # hi
        "출처를 확인하세요. 잘 모르겠으면 격리하세요.",  # ko
        "Nereden geldiğini kontrol edin. Emin değilseniz karantinaya alın.",  # tr
        "入手元を確認してください。不明な場合は隔離してください。",  # ja
    ),
    "adv1": (
        "Возможно, всё в порядке. Решать вам.",  # ru
        "Можливо, все гаразд. Вирішувати вам.",  # uk
        "It may be fine. Your call.",  # en
        "Il est peut-être sain. À vous de décider.",  # fr
        "Puede que no pase nada. Tú decides.",  # es
        "Pode estar tudo bem. Você decide.",  # pt
        "Sie ist vielleicht harmlos. Sie entscheiden.",  # de
        "Se voi olla harmiton. Päätös on sinun.",  # fi
        "Mungkin aman. Terserah Anda.",  # id
        "可能没问题。由你决定。",  # zh_CN
        "शायद सब ठीक है। फ़ैसला आपका।",  # hi
        "문제없을 수도 있습니다. 직접 판단하세요.",  # ko
        "Sorun olmayabilir. Karar sizin.",  # tr
        "問題ない可能性もあります。判断はあなたにお任せします。",  # ja
    ),
    "untouched": (
        "Ничего не изменено. Без вашего разрешения ничего не произойдёт.",  # ru
        "Нічого не змінено. Без вашого дозволу нічого не станеться.",  # uk
        "Nothing was changed. Nothing happens without your permission.",  # en
        "Rien n’a été modifié. Rien ne se passe sans votre accord.",  # fr
        "No se cambió nada. No ocurre nada sin tu permiso.",  # es
        "Nada foi alterado. Nada acontece sem a sua permissão.",  # pt
        "Nichts wurde geändert. Ohne Ihre Erlaubnis geschieht nichts.",  # de
        "Mitään ei muutettu. Mitään ei tapahdu ilman lupaasi.",  # fi
        "Tidak ada yang diubah. Tidak ada yang terjadi tanpa izin Anda.",  # id
        "未做任何更改。未经你许可不会执行任何操作。",  # zh_CN
        "कुछ भी नहीं बदला गया। आपकी अनुमति के बिना कुछ नहीं होता।",  # hi
        "아무것도 변경되지 않았습니다. 허락 없이는 아무 일도 일어나지 않습니다.",  # ko
        "Hiçbir şey değiştirilmedi. Siz izin vermeden hiçbir şey yapılmaz.",  # tr
        "何も変更されていません。許可なく実行されることはありません。",  # ja
    ),
    "delete": (
        "Удалить файл",  # ru
        "Видалити файл",  # uk
        "Delete file",  # en
        "Supprimer le fichier",  # fr
        "Eliminar archivo",  # es
        "Excluir arquivo",  # pt
        "Datei löschen",  # de
        "Poista tiedosto",  # fi
        "Hapus file",  # id
        "删除文件",  # zh_CN
        "फ़ाइल हटाएँ",  # hi
        "파일 삭제",  # ko
        "Dosyayı sil",  # tr
        "ファイルを削除",  # ja
    ),
    "quar": (
        "В карантин",  # ru
        "У карантин",  # uk
        "Quarantine",  # en
        "Quarantaine",  # fr
        "Cuarentena",  # es
        "Quarentena",  # pt
        "Quarantäne",  # de
        "Karanteeni",  # fi
        "Karantina",  # id
        "隔离",  # zh_CN
        "क्वारंटीन",  # hi
        "격리",  # ko
        "Karantina",  # tr
        "隔離",  # ja
    ),
    "allow": (
        "Это безопасно",  # ru
        "Це безпечно",  # uk
        "Mark as safe",  # en
        "Marquer comme sûr",  # fr
        "Marcar como seguro",  # es
        "Marcar como seguro",  # pt
        "Als sicher markieren",  # de
        "Merkitse turvalliseksi",  # fi
        "Tandai aman",  # id
        "标记为安全",  # zh_CN
        "सुरक्षित मानें",  # hi
        "안전으로 표시",  # ko
        "Güvenli say",  # tr
        "安全にする",  # ja
    ),
    "later": (
        "Позже",  # ru
        "Пізніше",  # uk
        "Later",  # en
        "Plus tard",  # fr
        "Más tarde",  # es
        "Depois",  # pt
        "Später",  # de
        "Myöhemmin",  # fi
        "Nanti",  # id
        "稍后",  # zh_CN
        "बाद में",  # hi
        "나중에",  # ko
        "Sonra",  # tr
        "後で",  # ja
    ),
    "stop_all": (
        "Остальные не показывать",  # ru
        "Решту не показувати",  # uk
        "Hide the remaining",  # en
        "Masquer le reste",  # fr
        "Ocultar el resto",  # es
        "Ocultar os demais",  # pt
        "Restliche ausblenden",  # de
        "Piilota loput",  # fi
        "Sembunyikan sisanya",  # id
        "隐藏其余提示",  # zh_CN
        "बाकी छिपाएँ",  # hi
        "나머지 숨기기",  # ko
        "Kalanları gizle",  # tr
        "残りを非表示",  # ja
    ),
    "kill": (
        "Остановить процесс",  # ru
        "Зупинити процес",  # uk
        "Stop process",  # en
        "Arrêter le processus",  # fr
        "Detener proceso",  # es
        "Parar processo",  # pt
        "Prozess beenden",  # de
        "Lopeta prosessi",  # fi
        "Hentikan proses",  # id
        "结束进程",  # zh_CN
        "प्रक्रिया रोकें",  # hi
        "프로세스 중지",  # ko
        "İşlemi durdur",  # tr
        "プロセスを停止",  # ja
    ),
    "yes_del": (
        "Да, удалить навсегда",  # ru
        "Так, видалити назавжди",  # uk
        "Yes, delete forever",  # en
        "Oui, supprimer définitivement",  # fr
        "Sí, eliminar para siempre",  # es
        "Sim, excluir para sempre",  # pt
        "Ja, endgültig löschen",  # de
        "Kyllä, poista pysyvästi",  # fi
        "Ya, hapus permanen",  # id
        "是，永久删除",  # zh_CN
        "हाँ, हमेशा के लिए हटाएँ",  # hi
        "예, 영구 삭제",  # ko
        "Evet, kalıcı olarak sil",  # tr
        "はい、完全に削除",  # ja
    ),
    "yes_kill": (
        "Да, остановить",  # ru
        "Так, зупинити",  # uk
        "Yes, stop it",  # en
        "Oui, l’arrêter",  # fr
        "Sí, detenerlo",  # es
        "Sim, parar",  # pt
        "Ja, beenden",  # de
        "Kyllä, lopeta",  # fi
        "Ya, hentikan",  # id
        "是，结束它",  # zh_CN
        "हाँ, रोक दें",  # hi
        "예, 중지",  # ko
        "Evet, durdur",  # tr
        "はい、停止する",  # ja
    ),
    "cancel": (
        "Отмена",  # ru
        "Скасувати",  # uk
        "Cancel",  # en
        "Annuler",  # fr
        "Cancelar",  # es
        "Cancelar",  # pt
        "Abbrechen",  # de
        "Peruuta",  # fi
        "Batal",  # id
        "取消",  # zh_CN
        "रद्द करें",  # hi
        "취소",  # ko
        "İptal",  # tr
        "キャンセル",  # ja
    ),
    "close": (
        "Закрыть",  # ru
        "Закрити",  # uk
        "Close",  # en
        "Fermer",  # fr
        "Cerrar",  # es
        "Fechar",  # pt
        "Schließen",  # de
        "Sulje",  # fi
        "Tutup",  # id
        "关闭",  # zh_CN
        "बंद करें",  # hi
        "닫기",  # ko
        "Kapat",  # tr
        "閉じる",  # ja
    ),
    "ask_del": (
        "Удалить этот файл? Вернуть его будет нельзя.",  # ru
        "Видалити цей файл? Повернути його буде неможливо.",  # uk
        "Delete this file? This cannot be undone.",  # en
        "Supprimer ce fichier ? Cette action est irréversible.",  # fr
        "¿Eliminar este archivo? No se puede deshacer.",  # es
        "Excluir este arquivo? Isso não pode ser desfeito.",  # pt
        "Diese Datei löschen? Das kann nicht rückgängig gemacht werden.",  # de
        "Poistetaanko tämä tiedosto? Tätä ei voi peruuttaa.",  # fi
        "Hapus file ini? Tindakan ini tidak dapat dibatalkan.",  # id
        "删除此文件？此操作无法撤销。",  # zh_CN
        "यह फ़ाइल हटाएँ? इसे वापस नहीं किया जा सकता।",  # hi
        "이 파일을 삭제할까요? 되돌릴 수 없습니다.",  # ko
        "Bu dosya silinsin mi? Bu işlem geri alınamaz.",  # tr
        "このファイルを削除しますか？元に戻せません。",  # ja
    ),
    "ask_kill": (
        "Остановить этот процесс?",  # ru
        "Зупинити цей процес?",  # uk
        "Stop this process?",  # en
        "Arrêter ce processus ?",  # fr
        "¿Detener este proceso?",  # es
        "Parar este processo?",  # pt
        "Diesen Prozess beenden?",  # de
        "Lopetetaanko tämä prosessi?",  # fi
        "Hentikan proses ini?",  # id
        "结束此进程？",  # zh_CN
        "यह प्रक्रिया रोकें?",  # hi
        "이 프로세스를 중지할까요?",  # ko
        "Bu işlem durdurulsun mu?",  # tr
        "このプロセスを停止しますか？",  # ja
    ),
    "done_del": (
        "✓ Файл удалён.",  # ru
        "✓ Файл видалено.",  # uk
        "✓ File deleted.",  # en
        "✓ Fichier supprimé.",  # fr
        "✓ Archivo eliminado.",  # es
        "✓ Arquivo excluído.",  # pt
        "✓ Datei gelöscht.",  # de
        "✓ Tiedosto poistettu.",  # fi
        "✓ File dihapus.",  # id
        "✓ 文件已删除。",  # zh_CN
        "✓ फ़ाइल हटा दी गई।",  # hi
        "✓ 파일을 삭제했습니다.",  # ko
        "✓ Dosya silindi.",  # tr
        "✓ ファイルを削除しました。",  # ja
    ),
    "done_quar": (
        "✓ Файл в карантине. Вернуть: pixium-defender quarantine list",  # ru
        "✓ Файл у карантині. Повернути: pixium-defender quarantine list",  # uk
        "✓ File quarantined. See: pixium-defender quarantine list",  # en
        "✓ Fichier mis en quarantaine. Voir : pixium-defender quarantine list",  # fr
        "✓ Archivo puesto en cuarentena. Ver: pixium-defender quarantine list",  # es
        "✓ Arquivo colocado em quarentena. Veja: pixium-defender quarantine list",  # pt
        "✓ Datei in Quarantäne verschoben. Siehe: pixium-defender quarantine list",  # de
        "✓ Tiedosto siirretty karanteeniin. Katso: pixium-defender quarantine list",  # fi
        "✓ File dikarantina. Lihat: pixium-defender quarantine list",  # id
        "✓ 文件已隔离。查看：pixium-defender quarantine list",  # zh_CN
        "✓ फ़ाइल क्वारंटीन हो गई। देखें: pixium-defender quarantine list",  # hi
        "✓ 파일을 격리했습니다. 확인: pixium-defender quarantine list",  # ko
        "✓ Dosya karantinaya alındı. Bakın: pixium-defender quarantine list",  # tr
        "✓ ファイルを隔離しました。確認：pixium-defender quarantine list",  # ja
    ),
    "done_allow": (
        "✓ Запомнил: этот файл безопасен.",  # ru
        "✓ Запам’ятав: цей файл безпечний.",  # uk
        "✓ Remembered as safe.",  # en
        "✓ Mémorisé comme sûr.",  # fr
        "✓ Recordado como seguro.",  # es
        "✓ Lembrado como seguro.",  # pt
        "✓ Als sicher gespeichert.",  # de
        "✓ Muistettu turvallisena.",  # fi
        "✓ Diingat sebagai aman.",  # id
        "✓ 已记为安全。",  # zh_CN
        "✓ सुरक्षित के रूप में याद रखा गया।",  # hi
        "✓ 안전한 파일로 기억했습니다.",  # ko
        "✓ Güvenli olarak kaydedildi.",  # tr
        "✓ 安全として記憶しました。",  # ja
    ),
    "done_kill": (
        "✓ Процесс остановлен.",  # ru
        "✓ Процес зупинено.",  # uk
        "✓ Process stopped.",  # en
        "✓ Processus arrêté.",  # fr
        "✓ Proceso detenido.",  # es
        "✓ Processo parado.",  # pt
        "✓ Prozess beendet.",  # de
        "✓ Prosessi lopetettu.",  # fi
        "✓ Proses dihentikan.",  # id
        "✓ 进程已结束。",  # zh_CN
        "✓ प्रक्रिया रोक दी गई।",  # hi
        "✓ 프로세스를 중지했습니다.",  # ko
        "✓ İşlem durduruldu.",  # tr
        "✓ プロセスを停止しました。",  # ja
    ),
    "e_gone": (
        "Файла уже нет.",  # ru
        "Файлу вже немає.",  # uk
        "The file no longer exists.",  # en
        "Le fichier n’existe plus.",  # fr
        "El archivo ya no existe.",  # es
        "O arquivo não existe mais.",  # pt
        "Die Datei existiert nicht mehr.",  # de
        "Tiedostoa ei ole enää olemassa.",  # fi
        "File sudah tidak ada.",  # id
        "文件已不存在。",  # zh_CN
        "फ़ाइल अब मौजूद नहीं है।",  # hi
        "파일이 더 이상 없습니다.",  # ko
        "Dosya artık yok.",  # tr
        "ファイルは既に存在しません。",  # ja
    ),
    "e_changed": (
        "Файл изменился после проверки. Действие отменено, проверьте заново.",  # ru
        "Файл змінився після перевірки. Дію скасовано, перевірте знову.",  # uk
        "The file changed since the scan. Action cancelled; scan again.",  # en
        "Le fichier a changé depuis l’analyse. Action annulée ; relancez l’analyse.",  # fr
        "El archivo cambió desde el análisis. Acción cancelada; vuelve a analizar.",  # es
        "O arquivo mudou desde a verificação. Ação cancelada; verifique novamente.",  # pt
        "Die Datei hat sich seit dem Scan geändert. Aktion abgebrochen; bitte erneut scannen.",  # de
        "Tiedosto on muuttunut skannauksen jälkeen. Toiminto peruttiin; skannaa uudelleen.",  # fi
        "File berubah sejak pemindaian. Tindakan dibatalkan; pindai ulang.",  # id
        "扫描后文件已更改。操作已取消，请重新扫描。",  # zh_CN
        "स्कैन के बाद फ़ाइल बदल गई। कार्रवाई रद्द; फिर से स्कैन करें।",  # hi
        "검사 후 파일이 바뀌었습니다. 작업을 취소했으니 다시 검사하세요.",  # ko
        "Dosya taramadan sonra değişti. İşlem iptal edildi; yeniden tarayın.",  # tr
        "スキャン後にファイルが変更されました。操作は取り消されました。もう一度スキャンしてください。",  # ja
    ),
    "e_perm": (
        "Нет прав: это системный файл. Pixium Defender пароли не запрашивает.",  # ru
        "Немає прав: це системний файл. Pixium Defender паролів не запитує.",  # uk
        "No permission: system file. Pixium Defender never asks for passwords.",  # en
        "Permission refusée : fichier système. Pixium Defender ne demande jamais de mot de passe.",  # fr
        "Sin permiso: archivo del sistema. Pixium Defender nunca pide contraseñas.",  # es
        "Sem permissão: arquivo do sistema. O Pixium Defender nunca pede senhas.",  # pt
        "Keine Berechtigung: Systemdatei. Pixium Defender fragt nie nach Passwörtern.",  # de
        "Ei oikeuksia: järjestelmätiedosto. Pixium Defender ei koskaan kysy salasanoja.",  # fi
        "Tidak ada izin: file sistem. Pixium Defender tidak pernah meminta kata sandi.",  # id
        "没有权限：系统文件。Pixium Defender 从不索要密码。",  # zh_CN
        "अनुमति नहीं: सिस्टम फ़ाइल। Pixium Defender कभी पासवर्ड नहीं माँगता।",  # hi
        "권한 없음: 시스템 파일입니다. Pixium Defender는 비밀번호를 절대 묻지 않습니다.",  # ko
        "İzin yok: sistem dosyası. Pixium Defender asla parola istemez.",  # tr
        "権限がありません：システムファイルです。Pixium Defenderがパスワードを求めることはありません。",  # ja
    ),
    "e_other": (
        "Не получилось:",  # ru
        "Не вдалося:",  # uk
        "Failed:",  # en
        "Échec :",  # fr
        "Error:",  # es
        "Falha:",  # pt
        "Fehlgeschlagen:",  # de
        "Epäonnistui:",  # fi
        "Gagal:",  # id
        "失败：",  # zh_CN
        "विफल:",  # hi
        "실패:",  # ko
        "Başarısız: ",  # tr
        "失敗しました：",  # ja
    ),
    "object": (
        "Объект",  # ru
        "Об’єкт",  # uk
        "Object",  # en
        "Objet",  # fr
        "Objeto",  # es
        "Objeto",  # pt
        "Objekt",  # de
        "Kohde",  # fi
        "Objek",  # id
        "对象",  # zh_CN
        "ऑब्जेक्ट",  # hi
        "개체",  # ko
        "Nesne",  # tr
        "対象",  # ja
    ),
    "inside": (
        "внутри",  # ru
        "всередині",  # uk
        "inside",  # en
        "dans",  # fr
        "dentro de",  # es
        "dentro de",  # pt
        "in",  # de
        "sisällä",  # fi
        "di dalam",  # id
        "位于",  # zh_CN
        "के अंदर",  # hi
        "내부",  # ko
        "içinde",  # tr
        "内",  # ja
    ),
    "win": (
        "предупреждение",  # ru
        "попередження",  # uk
        "warning",  # en
        "alerte",  # fr
        "advertencia",  # es
        "aviso",  # pt
        "Warnung",  # de
        "varoitus",  # fi
        "peringatan",  # id
        "警告",  # zh_CN
        "चेतावनी",  # hi
        "경고",  # ko
        "uyarı",  # tr
        "警告",  # ja
    ),
    "lang_tip": (
        "Язык интерфейса",  # ru
        "Мова інтерфейсу",  # uk
        "Interface language",  # en
        "Langue de l’interface",  # fr
        "Idioma de la interfaz",  # es
        "Idioma da interface",  # pt
        "Sprache der Oberfläche",  # de
        "Käyttöliittymän kieli",  # fi
        "Bahasa antarmuka",  # id
        "界面语言",  # zh_CN
        "इंटरफ़ेस की भाषा",  # hi
        "인터페이스 언어",  # ko
        "Arayüz dili",  # tr
        "インターフェースの言語",  # ja
    ),
    "lang_search": (
        "Поиск языка…",  # ru
        "Пошук мови…",  # uk
        "Search language…",  # en
        "Rechercher une langue…",  # fr
        "Buscar idioma…",  # es
        "Pesquisar idioma…",  # pt
        "Sprache suchen…",  # de
        "Hae kieltä…",  # fi
        "Cari bahasa…",  # id
        "搜索语言…",  # zh_CN
        "भाषा खोजें…",  # hi
        "언어 검색…",  # ko
        "Dil ara…",  # tr
        "言語を検索…",  # ja
    ),
}


def tx(key, lang=None):
    row = TEXT.get(key)
    if not row:
        return key
    return row[LANG_POS.get(lang or CUR, 2)]


def L(ru, uk, en):
    """Сообщения терминала: ru / uk, для остальных языков — английский."""
    return (ru, uk, en)[{"ru": 0, "uk": 1}.get(CUR, 2)]


def clean(s):
    """Безопасный для показа текст: без управляющих и «переворачивающих» символов."""
    s = s.encode("utf-8", "replace").decode("utf-8")
    return re.sub("[\x00-\x1f\x7f​-‏‪-‮⁦-⁩]", "?", s)


def log(msg):
    try:
        os.makedirs(STATE_DIR, mode=0o700, exist_ok=True)
        if os.path.exists(LOG) and os.path.getsize(LOG) > 1_000_000:
            os.replace(LOG, LOG + ".1")
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(time.strftime("%F %T ") + clean(msg) + "\n")
    except OSError:
        pass


# ══════════════════════════ ДВИЖОК ══════════════════════════
# Тестовая строка собирается из частей, чтобы антивирусы не ругались на сам этот файл.
EICAR = (r"X5O!P%@AP[4\PZX54(P^)7CC)7}$" + "EICAR-STANDARD-" + "ANTIVIRUS-TEST-FILE!$H+H*").encode()


def rx(p):
    return re.compile(p.encode(), re.I | re.M)


# (ключ, баллы, список шаблонов: достаточно любого)
SCRIPT_RULES = [
    ("revshell", 95, [rx(r"(ba|z)?sh\s+-i\s*[0-9]?>&\s*/dev/(tcp|udp)/"),
                      rx(r"/dev/(tcp|udp)/[^\s/]+/\d+\s+0>&1"),
                      rx(r"\bn(c|cat)\b[^\n|;]{0,80}\s-[ec]\s+/(usr/)?bin/(ba|da|z)?sh"),
                      rx(r"mkfifo\s+\S+[^\n]{0,120}/bin/(ba)?sh\s+-i[^\n]{0,120}\bn(c|cat)\b"),
                      rx(r"socat\b[^\n]{0,120}exec:[\"']?(/bin/)?(ba)?sh[^\n]{0,120}tcp")]),
    ("pipe_sh", 45, [rx(r"\b(curl|wget)\b[^\n|;&]{0,200}\|\s*(sudo\s+)?(ba|z|da)?sh\b"),
                     rx(r"\b(ba)?sh\s+(-c\s+)?[\"']?(<\(|\$\()\s*(curl|wget)\b")]),
    ("drop_run", 75, [rx(r"\b(curl|wget)\b[^\n]{0,200}(/tmp/|/dev/shm/|/var/tmp/)[\s\S]{0,200}?chmod\s+(\+x|[0-7]?7[0-7]{2})[\s\S]{0,200}?(/tmp/|/dev/shm/|/var/tmp/|\./)")]),
    ("b64_exec", 80, [rx(r"base64\s+(-d|--decode)[^\n]{0,80}\|\s*(sudo\s+)?(ba|z|da)?sh\b"),
                      rx(r"\beval\s+[\"']?\$\([^\n)]{0,300}base64\s+(-d|--decode)"),
                      rx(r"\bexec\s*\(\s*(base64\.b64decode|__import__\(['\"]base64['\"]\))")]),
    ("wipe", 95, [rx(r"\brm\s+(-[a-z]*r[a-z]*f[a-z]*|-[a-z]*f[a-z]*r[a-z]*)\s+(--no-preserve-root\s+)?/\*?(\s|;|$)"),
                  rx(r"\brm\s+[^\n]{0,40}--no-preserve-root"),
                  rx(r"\bdd\s+[^\n]{0,80}if=/dev/(zero|u?random)[^\n]{0,80}of=/dev/(sd|nvme|vd|mmcblk)"),
                  rx(r"^[^#\n]{0,80}>\s*/dev/(sd[a-z]|nvme\dn\d)\b")]),
    ("wipe_home", 75, [rx(r"\brm\s+-(rf|fr)\s+[\"']?(~|\$HOME|\$\{HOME\})[\"']?/?\*?\s*($|;|&)")]),
    ("forkbomb", 90, [rx(r"(\S{1,12})\s*\(\)\s*\{\s*\1\s*\|\s*\1\s*&\s*\}\s*;\s*\1")]),
    ("miner", 75, [rx(r"stratum\d?\+(tcp|ssl|tls)://"), rx(r"\bxmrig\b[^\n]{0,200}(-o\s|--url)"), rx(r"--donate-level[= ]\d")]),
    ("preload", 85, [rx(r"(>>?|\btee\s+(-a\s+)?|\b(cp|mv|ln)\s+[^\n]{0,80}\s)\s*/etc/ld\.so\.preload")]),
    ("persist", 75, [rx(r"(crontab\s+-|/etc/cron|/var/spool/cron)[^\n]{0,200}(curl|wget|base64|/dev/tcp)"),
                     rx(r"(curl|wget|base64|/dev/tcp)[^\n]{0,200}\|\s*crontab\b")]),
    ("sshkey", 50, [rx(r"ssh-(rsa|ed25519)\s+[A-Za-z0-9+/=]{40,}[^\n]{0,120}>>?\s*\S*authorized_keys")]),
    ("hide", 30, [rx(r"^\s*(history\s+-c\b|unset\s+HISTFILE|export\s+HISTFILE=/dev/null)"),
                  rx(r"(rm|shred)\s+[^\n]{0,40}\.bash_history")]),
    ("unguard", 40, [rx(r"\bufw\s+disable\b"), rx(r"systemctl\s+(stop|disable|mask)\s+(--now\s+)?(ufw|apparmor|firewalld)\b"),
                     rx(r"\bsetenforce\s+0\b")]),
    ("note", 70, [rx(r"(your (files|data) (have been|are) encrypted|ваши файлы (были )?зашифрованы|ваші файли зашифровано)[\s\S]{0,800}?(bitcoin|\bbtc\b|monero|\.onion)")]),
    ("webshell", 85, [rx(r"\b(eval|assert|system|passthru|shell_exec|exec)\s*\(\s*(base64_decode\s*\(\s*)?\$_(GET|POST|REQUEST|COOKIE)\b")]),
    ("powershell", 75, [rx(r"powershell[^\n]{0,120}\s-(e|enc|encodedcommand)\s+[A-Za-z0-9+/=]{40,}"),
                        rx(r"(IEX|Invoke-Expression)[^\n]{0,120}(DownloadString|Invoke-WebRequest|\biwr\b)"),
                        rx(r"vssadmin(\.exe)?\s+delete\s+shadows")]),
]
SECRETS = rx(r"(\.ssh/id_(rsa|ed25519|ecdsa)\b|Login Data\b|logins\.json|key4\.db|wallet\.dat|\.gnupg/private|/etc/shadow)")
SENDS = rx(r"(\bcurl\b[^\n]{0,200}\s(-F|-T|-d|--data\S*|--upload-file|--form)\b|requests\.post\s*\(|\bwget\b[^\n]{0,120}--post-(file|data)|discord(app)?\.com/api/webhooks|api\.telegram\.org/bot|/dev/tcp/)")
ENCRYPTS = rx(r"(openssl\s+enc\b|gpg\s+[^\n]{0,80}(-c\b|--symmetric))")
MASSLOOP = rx(r"(\bfor\b[^\n]{0,120}\bin\b|\bfind\b[^\n]{0,200}(-exec|\|\s*while))")
REMOVES = rx(r"(\brm\s+(-f\s+)?[\"']?\$|\bshred\b|-delete\b)")
KEYGRAB = rx(r"(pynput\.keyboard|xinput\s+(--)?test\b|/dev/input/event\d)")

SCRIPT_EXT = {".sh", ".bash", ".zsh", ".fish", ".run", ".py", ".pyw", ".pl", ".rb", ".php", ".phtml", ".js", ".mjs",
              ".vbs", ".ps1", ".bat", ".cmd", ".hta", ".desktop", ".service", ".timer", ".lua", ".command"}
RC_NAMES = {".bashrc", ".profile", ".bash_profile", ".bash_login", ".bash_logout", ".zshrc", ".zprofile", ".xprofile",
            ".xinitrc", "rc.local", "crontab", "postinst", "preinst", "prerm", "postrm", "autorun.inf"}
MEDIA_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".mp3", ".mp4", ".mkv", ".avi", ".pdf", ".txt",
             ".doc", ".docx", ".xls", ".xlsx", ".odt", ".ods"}
DOUBLE_EXT = re.compile(r"\.(pdf|docx?|xlsx?|pptx?|odt|jpe?g|png|gif|mp[34]|avi|txt|zip)\s*\.(exe|scr|com|bat|cmd|vbs|js|ps1|sh|desktop|run|hta|jar|elf|bin)$", re.I)
EXEC_EXT = re.compile(r"\.(exe|scr|com|bat|cmd|vbs|js|ps1|hta|jar|sh|run|desktop|msi|lnk)$", re.I)
B64 = re.compile(rb"[A-Za-z0-9+/]{40,}={0,2}")
TEMP_DIRS = ("/tmp/", "/var/tmp/", "/dev/shm/")

QUICK = dict(limit=4 << 20, depth=2, entries=500, total=48 << 20)
FULL = dict(limit=48 << 20, depth=4, entries=8000, total=512 << 20)


def match_script(data):
    hits = []
    # строки-комментарии не считаются кодом
    body = re.sub(rb"(?m)^[ \t]*#(?!!).*$", b"", data)
    for key, score, pats in SCRIPT_RULES:
        if any(p.search(body) for p in pats):
            hits.append((score, key))
    if SECRETS.search(body) and SENDS.search(body):
        hits.append((85, "stealer"))
    if ENCRYPTS.search(body) and MASSLOOP.search(body) and REMOVES.search(body):
        hits.append((80, "ransom"))
    if KEYGRAB.search(body) and (SENDS.search(body) or b"smtplib" in body):
        hits.append((70, "keylog"))
    if b"socket" in body and re.search(rb"\.connect\s*\(", body) and re.search(rb"dup2\s*\(", body) \
            and re.search(rb"(/bin/(ba)?sh|pty\.spawn)", body):
        hits.append((95, "revshell"))
    return hits


class Budget:
    def __init__(self, cfg):
        self.entries = cfg["entries"]
        self.total = cfg["total"]


def analyze(data, name, cfg, path="", mode=0, depth=0, budget=None, fobj=None, size=None):
    """Возвращает список (баллы, ключ_причины, имя_внутри_архива). Ничего не запускает и не пишет."""
    out = []
    size = len(data) if size is None else size
    base = os.path.basename(name)
    low = base.lower()
    ext = os.path.splitext(low)[1]

    def add(score, key):
        out.append((score, key, ""))

    at = data.find(EICAR)
    if at == 0 and size <= 128 and not data[len(EICAR):].strip():
        add(100, "eicar")
        return out
    if at >= 0:
        add(30, "eicar_in")

    if DOUBLE_EXT.search(low):
        add(72, "double_ext")
    if "‮" in base:
        add(75, "rtlo")

    head = data[:8]
    is_elf = head.startswith(b"\x7fELF")
    is_pe = head.startswith(b"MZ") and len(data) > 0x40 and \
        data[struct.unpack_from("<I", data, 0x3c)[0]:][:4] == b"PE\0\0"

    if ext in MEDIA_EXT and (is_elf or is_pe):
        add(80, "fake_type")
    elif ext in MEDIA_EXT - {".txt"} and head.startswith(b"#!"):
        add(55, "fake_type")

    if is_elf:
        if b"UPX!" in data[:4096] or b"$Info: This file is packed with the UPX" in data:
            add(45, "packed")
        if re.search(rb"stratum\d?\+(tcp|ssl|tls)://[\w.-]{4,}:\d", data) or (b"donate-level" in data and b"randomx" in data.lower()):
            add(75, "miner")
        if re.search(rb"/bin/busybox (MIRAI|ECCHI|GAFGYT|SATORI)", data):
            add(95, "botnet")
        if path.startswith(TEMP_DIRS) and not path.startswith("/tmp/.mount_"):
            add(35, "tmp_elf")
        elif depth == 0 and base.startswith(".") and path.startswith(HOME + "/") and mode & 0o111:
            add(45, "hidden_elf")
    elif is_pe:
        apis = sum(a in data for a in (b"CreateRemoteThread", b"WriteProcessMemory", b"VirtualAllocEx",
                                       b"NtUnmapViewOfSection", b"SetWindowsHookEx", b"GetAsyncKeyState"))
        if apis >= 3:
            add(60, "inject")
        if b"UPX0" in data[:4096] and apis >= 1:
            add(40, "packed")
        if re.search(rb"vssadmin(\.exe)?\s+delete\s+shadows", data, re.I):
            add(90, "ransom")
    elif head.startswith(b"%PDF"):
        if re.search(rb"/Launch\b", data):
            add(60, "pdf_launch")
        if re.search(rb"/(JavaScript|JS)\b", data) and re.search(rb"/(OpenAction|AA)\b", data):
            add(45, "pdf_js")

    # ── архивы ──
    kind = None
    if head.startswith(b"PK\x03\x04"):
        kind = "zip"
    elif head.startswith((b"\x1f\x8b", b"BZh", b"\xfd7zXZ\0")) or data[257:262] == b"ustar":
        kind = "tar"
    elif head.startswith(b"!<arch>\n"):
        kind = "ar"
    if kind and depth < cfg["depth"]:
        budget = budget or Budget(cfg)
        stream = fobj if fobj is not None else io.BytesIO(data)
        try:
            stream.seek(0)
            out.extend(scan_archive(kind, stream, data, base, cfg, depth, budget))
        except (OSError, ValueError, EOFError, RuntimeError, KeyError, NotImplementedError, struct.error,
                zipfile.BadZipFile, tarfile.TarError, lzma.LZMAError, zlib.error):
            pass
        return out

    # ── скрипты и тексты ──
    textish = not (is_elf or is_pe) and b"\0" not in data[:4096]
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        data = data.decode("utf-16", "ignore").encode()
        textish = True
    scripty = textish and (head.startswith(b"#!") or ext in SCRIPT_EXT or low in RC_NAMES or bool(mode & 0o111)
                           or "/autostart/" in path or "/cron" in path or "/systemd/user/" in path)
    if textish:
        if scripty:
            hits = match_script(data)
            for m in list(B64.finditer(data))[:40]:
                blob = m.group()[:200000]
                try:
                    dec = base64.b64decode(blob + b"=" * (-len(blob) % 4))
                except (binascii.Error, ValueError):
                    continue
                if EICAR in dec:
                    hits.append((80, "b64_hidden"))
                elif b"\0" not in dec[:200] and any(s >= 50 for s, _ in match_script(dec)):
                    hits.append((85, "b64_hidden"))
                    break
            if ext == ".desktop" and hits:
                hits.append((80, "launcher"))
            out.extend((s, k, "") for s, k in hits)
        else:
            for key, score, pats in SCRIPT_RULES:
                if key == "note" and any(p.search(data) for p in pats):
                    add(score, key)
        if head.startswith(b"{\\rtf") and b"\\objdata" in data:
            add(40, "macro")
    return out


def scan_archive(kind, stream, data, base, cfg, depth, budget):
    found = []

    def child(member_name, blob, size, mode=0):
        for s, k, inner in analyze(blob, member_name, cfg, "", mode, depth + 1, budget, size=size):
            found.append((s, k, member_name + (" › " + inner if inner else "")))

    def take(size):
        if budget.entries <= 0 or budget.total <= 0:
            return 0
        n = min(size, cfg["limit"], budget.total)
        budget.entries -= 1
        budget.total -= n
        return n

    if kind == "zip":
        with zipfile.ZipFile(stream) as z:
            infos = z.infolist()
            usize = sum(i.file_size for i in infos)
            csize = sum(i.compress_size for i in infos) or 1
            if usize > 2 << 30 and usize / csize > 200:
                found.append((50, "bomb", ""))
            for i in infos:
                low = i.filename.lower()
                if low.endswith("vbaproject.bin"):
                    blob = z.read(i) if i.file_size < 8 << 20 and not i.flag_bits & 1 else b""
                    auto = re.search(rb"(Auto_?Open|Document_?Open|Workbook_?Open)", blob.replace(b"\0", b""), re.I)
                    found.append((60 if auto else 30, "macro_auto" if auto else "macro", ""))
                if i.is_dir():
                    continue
                if i.flag_bits & 1:
                    if EXEC_EXT.search(low):
                        found.append((45, "enc_zip", i.filename))
                    continue
                if DOUBLE_EXT.search(low):
                    found.append((72, "double_ext", i.filename))
                n = take(i.file_size)
                if budget.entries <= 0:
                    break
                if not n:
                    continue
                with z.open(i) as f:
                    child(i.filename, f.read(n), i.file_size, i.external_attr >> 16)
    elif kind == "ar":
        stream.seek(8)
        while budget.entries > 0:
            h = stream.read(60)
            if len(h) < 60:
                break
            mname = h[:16].decode("latin1").strip().rstrip("/")
            msize = int(h[48:58])
            if msize < 0:
                break
            after = stream.tell() + msize + (msize & 1)
            n = take(msize)
            if n:
                child(mname, stream.read(n), msize)
            stream.seek(after)
    else:
        try:
            tf = tarfile.open(fileobj=stream, mode="r|*")
            first = tf.next()
        except tarfile.TarError:
            first = None
        if first is not None:
            m = first
            with tf:
                while m is not None and budget.entries > 0 and budget.total > 0:
                    if m.isfile():
                        n = take(m.size)
                        if n:
                            child(m.name, tf.extractfile(m).read(n), m.size, m.mode)
                    m = tf.next()
        else:
            opener = {b"\x1f\x8b": gzip.GzipFile, b"BZ": bz2.BZ2File, b"\xfd7": lzma.LZMAFile}.get(data[:2])
            if opener:
                stream.seek(0)
                f = opener(fileobj=stream) if opener is gzip.GzipFile else opener(stream)
                n = take(cfg["limit"])
                if n:
                    blob = f.read(n)
                    child(re.sub(r"\.(gz|bz2|xz)$", "", base), blob, len(blob))
    return found


def sha256_file(path):
    h = hashlib.sha256()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise OSError("not a regular file")
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


try:
    SELF_HASH = sha256_file(os.path.realpath(SELF))
except OSError:
    SELF_HASH = ""


def path_allowed(path):
    """«Это безопасно» запоминается и по пути — но только для обычных данных (не программ и не скриптов).
    Так файл, который постоянно меняется (например, история буфера обмена), не вызывает тревогу снова."""
    if path.startswith("/etc/") or path not in set(load_json(ALLOW, {}).values()):
        return False
    low = os.path.basename(path).lower()
    if os.path.splitext(low)[1] in SCRIPT_EXT or low in RC_NAMES or EXEC_EXT.search(low) \
            or any(s in path for s in ("/autostart/", "/cron", "/systemd/user/")):
        return False
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as f:
            st = os.fstat(f.fileno())
            if not stat.S_ISREG(st.st_mode) or st.st_mode & 0o111:
                return False
            head = f.read(8)
    except OSError:
        return False
    return not head.startswith((b"\x7fELF", b"MZ", b"#!", b"%PDF", b"PK"))


def level_of(score):
    return 4 if score >= 90 else 3 if score >= 70 else 2 if score >= 40 else 1 if score >= 25 else 0


def scan_file(path, cfg):
    """None — чисто; dict — находка; False — файл не удалось прочитать."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return False
    try:
        with os.fdopen(fd, "rb") as f:
            st = os.fstat(f.fileno())
            if not stat.S_ISREG(st.st_mode):
                return None
            data = f.read(cfg["limit"])
            if st.st_size > len(data):
                if data.startswith((b"\x7fELF", b"MZ", b"%PDF")):
                    f.seek(max(len(data), st.st_size - (1 << 20)))
                    data += f.read(1 << 20)
            hits = analyze(data, path, cfg, path, st.st_mode, fobj=f, size=st.st_size)
    except OSError:
        return False
    except Exception as e:  # повреждённый файл не должен ронять защиту
        log("scan error %s: %r" % (path, e))
        return False
    if not hits:
        return None
    hits.sort(key=lambda h: -h[0])
    keys = list(OrderedDict((h[1], h[2]) for h in reversed(hits)).items())[::-1]
    score = min(100, hits[0][0] + min(20, 8 * (len(keys) - 1)))
    # системные файлы из пакетов: сообщаем только о серьёзном
    if st.st_uid == 0 and path.startswith(("/usr/", "/bin/", "/sbin/", "/lib", "/snap/", "/boot/")) and score < 90:
        return None
    if not level_of(score):
        return None
    try:
        digest = sha256_file(path)
    except OSError:
        return False
    if digest == SELF_HASH or digest in load_json(ALLOW, {}) or path_allowed(path):
        return None
    return dict(kind="file", path=path, level=level_of(score), reasons=keys[:4], sha=digest)


def check_processes():
    found = []
    for pid in filter(str.isdigit, os.listdir("/proc")):
        p = "/proc/" + pid
        if int(pid) == os.getpid():
            continue
        try:
            if os.stat(p).st_uid != os.getuid() and os.getuid() != 0:
                continue
            exe = os.readlink(p + "/exe")
            with open(p + "/cmdline", "rb") as f:
                cmd = f.read(4096).replace(b"\0", b" ")
            with open(p + "/stat") as f:
                started = f.read().rsplit(")", 1)[1].split()[19]
        except (OSError, IndexError):
            continue
        reasons, score = [], 0
        real = exe.replace(" (deleted)", "")
        if real.startswith(TEMP_DIRS) and not real.startswith("/tmp/.mount_"):
            if exe.endswith(" (deleted)"):
                score, reasons = 75, [("p_deleted", "")]
            else:
                score, reasons = 45, [("p_tmp", "")]
        if re.search(rb"stratum\d?\+(tcp|ssl|tls)://", cmd):
            score, reasons = max(score, 75), reasons + [("miner", "")]
        if re.match(rb"\S*(ba|z|da)?sh\s+-i\b.*/dev/(tcp|udp)/|\S*\bn(c|cat)\s.*-e\s+/(usr/)?bin/", cmd):
            score, reasons = 95, reasons + [("revshell", "")]
        if score:
            found.append(dict(kind="process", path=real, pid=int(pid), started=started, level=level_of(score),
                              reasons=reasons, sha="proc:%s:%s" % (pid, started)))
    try:
        with open("/etc/ld.so.preload", "rb") as f:
            raw = f.read(4096)
        if re.sub(rb"(?m)#.*$", b"", raw).strip():
            digest = hashlib.sha256(raw).hexdigest()
            if digest not in load_json(ALLOW, {}):
                found.append(dict(kind="file", path="/etc/ld.so.preload", level=3, reasons=[("sys_preload", "")], sha=digest))
    except OSError:
        pass
    return found


# ══════════════════════════ ДЕЙСТВИЯ (только по кнопке) ══════════════════════════
def still_same(f):
    if not os.path.lexists(f["path"]):
        return "e_gone"
    try:
        return None if sha256_file(f["path"]) == f["sha"] else "e_changed"
    except PermissionError:
        return "e_perm"
    except OSError:
        return "e_changed"


def act(f, what):
    """Возвращает (успех, ключ_сообщения, подробности)."""
    try:
        if what == "allow":
            a = load_json(ALLOW, {})
            a[f["sha"]] = f["path"]
            save_json(ALLOW, a)
            return True, "done_allow", ""
        if what == "kill":
            with open("/proc/%d/stat" % f["pid"]) as s:
                if s.read().rsplit(")", 1)[1].split()[19] != f["started"]:
                    return False, "e_changed", ""
            os.kill(f["pid"], signal.SIGKILL)
            log("stopped process %d %s" % (f["pid"], f["path"]))
            return True, "done_kill", ""
        err = still_same(f)
        if err:
            return False, err, ""
        if what == "delete":
            os.unlink(f["path"])
            log("deleted by user: " + f["path"])
            return True, "done_del", ""
        if what == "quarantine":
            if not os.access(os.path.dirname(f["path"]), os.W_OK):
                return False, "e_perm", ""
            os.makedirs(QUAR_DIR, mode=0o700, exist_ok=True)
            qid = "%s-%s" % (time.strftime("%Y%m%d%H%M%S"), f["sha"][:8])
            dst = os.path.join(QUAR_DIR, qid + ".locked")
            mode = stat.S_IMODE(os.lstat(f["path"]).st_mode)
            shutil.move(f["path"], dst)
            os.chmod(dst, 0)
            save_json(os.path.join(QUAR_DIR, qid + ".json"), dict(path=f["path"], mode=mode, sha=f["sha"]))
            log("quarantined: " + f["path"])
            return True, "done_quar", ""
    except FileNotFoundError:
        return False, "e_gone", ""
    except ProcessLookupError:
        return False, "e_gone", ""
    except PermissionError:
        return False, "e_perm", ""
    except OSError as e:
        return False, "e_other", str(e)
    return False, "e_other", what


# ══════════════════════════ ОКНА (системный GTK3 напрямую, ctypes) ══════════════════════════
FONT5 = {  # собственный пиксельный шрифт 5×7 для логотипа
    "P": "11110 10001 10001 11110 10000 10000 10000", "I": "11111 00100 00100 00100 00100 00100 11111",
    "X": "10001 10001 01010 00100 01010 10001 10001", "U": "10001 10001 10001 10001 10001 10001 01110",
    "M": "10001 11011 10101 10101 10001 10001 10001", "D": "11110 10001 10001 10001 10001 10001 11110",
    "E": "11111 10000 10000 11110 10000 10000 11111", "F": "11111 10000 10000 11110 10000 10000 10000",
    "N": "10001 11001 11001 10101 10011 10011 10001", "R": "11110 10001 10001 11110 10100 10010 10001",
    " ": "000 000 000 000 000 000 000",
}
ICONS = {  # # — цвет уровня, o — тёмный, + — блик
    4: ["....########....", "..############..", ".##++##########.", ".#++###########.", "################",
        "##oooo####oooo##", "##oooo####oooo##", "##oooo####oooo##", "######o##o######", ".#####oooo#####.",
        "..############..", "...##########...", "...##o##o##o#...", "...##o##o##o#...", "....########....", "................"],
    3: [".......##.......", "......####......", "......####......", ".....##++##.....", ".....#+oo##.....",
        "....##+oo###....", "....###oo###....", "...####oo####...", "...####oo####...", "..#####oo#####..",
        "..############..", ".######oo######.", ".######oo######.", "################", "################", "................"],
    2: [".......##.......", "......####......", ".....##++##.....", "....##++####....", "...##++oo####...",
        "..##+##oo#####..", ".#######oo#####.", "########oo######", "########oo######", ".##############.",
        "..#####oo#####..", "...####oo####...", "....########....", ".....######.....", "......####......", ".......##......."],
    1: ["....########....", "...##++######...", "..##++########..", "..###oooooo###..", "..##oo####oo##..",
        "..########oo##..", "..########oo##..", "..######ooo###..", "..#####oo#####..", "..#####oo#####..",
        "..############..", "..#####oo#####..", "..#####oo#####..", "...##########...", "....########....", "................"],
}
LEVEL_COLOR = {4: "#ef4444", 3: "#f97316", 2: "#facc15", 1: "#a855f7"}
GRADIENT = [(0xf9, 0x73, 0x16), (0xe4, 0x6b, 0x50), (0xd0, 0x64, 0x86), (0xba, 0x5c, 0xc0), (0xa8, 0x55, 0xf7)]


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 4)

    def rect(self, x, y, w, h, c):
        line = bytes(c) + b"\xff"
        for yy in range(max(0, y), min(self.h, y + h)):
            a, b = max(0, x), min(self.w, x + w)
            if b > a:
                self.px[(yy * self.w + a) * 4:(yy * self.w + b) * 4] = line * (b - a)


def logo_canvas(text, s):
    glyphs = [FONT5[ch].split() for ch in text]
    cols = sum(len(g[0]) + 1 for g in glyphs) - 1
    c = Canvas(cols * s + s, 7 * s + s)
    cells, x = [], 0
    for g in glyphs:
        cells += [(x + i, j) for j, row in enumerate(g) for i, v in enumerate(row) if v == "1"]
        x += len(g[0]) + 1
    for i, j in cells:  # жёсткая пиксельная тень, как в EasyHelper
        c.rect(i * s + s // 2 + 1, j * s + s // 2 + 1, s, s, (0x0d, 0x09, 0x16))
    for i, j in cells:  # градиент оранжевый → фиолетовый, как в EasyHelper
        t = i / max(1, cols - 1) * (len(GRADIENT) - 1)
        k = min(int(t), len(GRADIENT) - 2)
        col = tuple(round(a + (b - a) * (t - k)) for a, b in zip(GRADIENT[k], GRADIENT[k + 1]))
        c.rect(i * s, j * s, s, s, col)
    return c


def grad(t):
    """Цвет градиента оранжевый -> фиолетовый, t от 0 до 1."""
    t = max(0.0, min(1.0, t)) * (len(GRADIENT) - 1)
    k = min(int(t), len(GRADIENT) - 2)
    return tuple(round(a + (b - a) * (t - k)) for a, b in zip(GRADIENT[k], GRADIENT[k + 1]))


def icon_canvas(level, s=6):
    c = Canvas(16 * s, 16 * s)
    for j, row in enumerate(ICONS[level]):
        for i, ch in enumerate(row):
            base = grad((i + j) / 30)
            cmap = {"#": base, "o": (0x18, 0x13, 0x26), "+": tuple(min(255, v + 90) for v in base)}
            if ch in cmap:
                c.rect(i * s, j * s, s, s, cmap[ch])
    return c


def stripe_canvas(level, phase, w=480, h=12):
    c = Canvas(w, h)
    for y in range(0, h, 4):
        for x in range(0, w, 4):
            on = ((x + y) // 4 + phase) % 6 < 3
            c.rect(x, y, 4, 4, grad(x / (w - 4)) if on else (0x2a, 0x21, 0x42))
    return c


def meter_canvas(level, w=240, h=14):
    c = Canvas(w, h)
    for i in range(4):
        x0 = i * (w // 4)
        for x in range(x0, x0 + w // 4 - 6):
            c.rect(x, 0, 1, h, grad(x / (w - 7)) if i < level else (0x3a, 0x30, 0x58))
    return c


CSS = """
* { font-family: 'Pixelify Sans', 'Silkscreen', 'Unifont', 'DejaVu Sans Mono', monospace; }
window { background-color:#181326; color:#e8e3f3; }
label { color:#e8e3f3; font-size:14px; }
.level { font-size:22px; font-weight:bold; color:@LV@; }
.dim { color:#8f88a6; font-size:12px; }
.card { background-color:#2a2142; border:2px solid #4a3d6e; border-left:6px solid @LV@; box-shadow:4px 4px 0 #0d0916; padding:10px 12px; }
.name { color:#d8b4fe; font-weight:bold; }
.cmdbox { background-color:#1e182f; border:2px solid #4a3d6e; border-bottom-width:4px; padding:8px 10px; }
.cmd { font-family:'Unifont','DejaVu Sans Mono',monospace; font-size:13px; color:#e9d5ff; }
button { background-image:none; background-color:#181326; color:#e8e3f3; border:2px solid #4a3d6e; border-radius:0;
         box-shadow:3px 3px 0 #0d0916; padding:7px 12px; text-shadow:none; -gtk-icon-shadow:none; }
button label { color:inherit; }
button:hover { background-color:#34285a; }
button:active { box-shadow:none; }
button:focus { border-color:#d8b4fe; }
button.danger { background-color:#dc2626; border-color:#7f1d1d; }
button.danger:hover { background-color:#ef4444; }
button.danger label { color:#ffffff; }
button.accent { background-color:#a855f7; border-color:#6b21a8; }
button.accent:hover { background-color:#b66cfa; }
button.accent label { color:#ffffff; }
button.danger:focus, button.accent:focus { border-color:#ffffff; }
popover, popover.background { background-color:#3c3c3c; color:#ececec; border:1px solid #6e6e6e; }
popover label { color:#ececec; font-size:14px; }
popover .dim { color:#a8a8a8; font-size:12px; }
popover list, popover row, popover scrolledwindow, popover viewport { background-color:transparent; border-radius:0; }
popover row:hover { background-color:#555555; }
popover entry { background-color:#2b2b2b; color:#ececec; border:2px solid #6e6e6e; border-radius:0; box-shadow:none; }
popover entry:focus { border-color:#bdbdbd; }
window { background-image:linear-gradient(to bottom right, alpha(#c2410c,0.22), alpha(#7e22ce,0.22)); }
.card { border-image:linear-gradient(to bottom, #f97316, #a855f7) 1; }
.cmdbox { border-image:linear-gradient(to right, #f97316, #a855f7) 1; }
button { border-image:linear-gradient(to right, #f97316, #a855f7) 1; }
button:hover { background-image:linear-gradient(to right, alpha(#c2410c,0.45), alpha(#7e22ce,0.45)); }
button.danger, button.accent { background-image:linear-gradient(to right, #c2410c, #7e22ce); border-image:none; }
button.danger { border-color:#fdba74; }
button.accent { border-color:#6b21a8; }
button.danger:hover, button.accent:hover { background-image:linear-gradient(to right, #cf4510, #9333ea); }
button:focus { border-image:none; border-color:#ffffff; }
popover, popover.background { background-color:#181326; border-color:#7e22ce;
    background-image:linear-gradient(to bottom right, alpha(#c2410c,0.25), alpha(#7e22ce,0.25)); }
popover row:hover { background-image:linear-gradient(to right, #c2410c, #7e22ce); }
popover entry { background-color:#2a2142; border-color:#4a3d6e; }
popover entry:focus { border-color:#f97316; }
popover scrollbar slider { background-image:linear-gradient(to bottom, #c2410c, #7e22ce); }
tooltip, tooltip.background { background-color:#2a2142; border:2px solid #7e22ce; }
"""


class Gtk:
    def __init__(self):
        P, I, S, B = ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_int
        self.g = ctypes.CDLL("libgtk-3.so.0")
        self.gdk = ctypes.CDLL("libgdk-3.so.0")
        self.pb = ctypes.CDLL("libgdk_pixbuf-2.0.so.0")
        self.glib = ctypes.CDLL("libglib-2.0.so.0")
        self.gobj = ctypes.CDLL("libgobject-2.0.so.0")

        def sig(lib, name, res, *args):
            f = getattr(lib, name)
            f.restype, f.argtypes = res, list(args)

        g = self.g
        for name, args in dict(
                gtk_window_set_title=(P, S), gtk_window_set_resizable=(P, B), gtk_window_set_keep_above=(P, B),
                gtk_window_set_position=(P, I), gtk_window_set_urgency_hint=(P, B), gtk_window_present=(P,),
                gtk_window_resize=(P, I, I), gtk_container_add=(P, P), gtk_container_set_border_width=(P, ctypes.c_uint),
                gtk_box_pack_start=(P, P, B, B, ctypes.c_uint), gtk_box_pack_end=(P, P, B, B, ctypes.c_uint),
                gtk_box_set_homogeneous=(P, B), gtk_label_set_xalign=(P, ctypes.c_float), gtk_label_set_line_wrap=(P, B),
                gtk_label_set_line_wrap_mode=(P, I), gtk_label_set_max_width_chars=(P, I), gtk_label_set_selectable=(P, B),
                gtk_label_set_justify=(P, I), gtk_label_set_text=(P, S), gtk_button_set_label=(P, S),
                gtk_style_context_add_class=(P, S), gtk_widget_show_all=(P,), gtk_widget_show=(P,), gtk_widget_hide=(P,),
                gtk_widget_set_halign=(P, I), gtk_widget_set_no_show_all=(P, B), gtk_widget_grab_focus=(P,),
                gtk_widget_set_size_request=(P, I, I), gtk_image_set_from_pixbuf=(P, P),
                gtk_style_context_add_provider_for_screen=(P, P, ctypes.c_uint), gtk_main=(), gtk_main_quit=(),
                gtk_menu_button_set_popover=(P, P), gtk_popover_popdown=(P,), gtk_widget_set_tooltip_text=(P, S),
                gtk_entry_set_placeholder_text=(P, S), gtk_list_box_set_selection_mode=(P, I),
                gtk_list_box_set_activate_on_single_click=(P, B), gtk_list_box_set_filter_func=(P, P, P, P),
                gtk_list_box_invalidate_filter=(P,), gtk_scrolled_window_set_policy=(P, I, I),
                gtk_scrolled_window_set_min_content_height=(P, I), gtk_scrolled_window_set_min_content_width=(P, I),
                gtk_widget_set_margin_top=(P, I), gtk_widget_set_margin_bottom=(P, I),
                gtk_widget_set_margin_start=(P, I), gtk_widget_set_margin_end=(P, I), gtk_widget_set_hexpand=(P, B),
                gtk_widget_set_default_direction=(I,)).items():
            sig(g, name, None, *args)
        sig(g, "gtk_init_check", B, P, P)
        sig(g, "gtk_window_new", P, I)
        sig(g, "gtk_box_new", P, I, I)
        sig(g, "gtk_label_new", P, S)
        sig(g, "gtk_button_new_with_label", P, S)
        sig(g, "gtk_image_new", P)
        sig(g, "gtk_menu_button_new", P)
        sig(g, "gtk_popover_new", P, P)
        sig(g, "gtk_search_entry_new", P)
        sig(g, "gtk_entry_get_text", S, P)
        sig(g, "gtk_list_box_new", P)
        sig(g, "gtk_list_box_row_get_index", I, P)
        sig(g, "gtk_scrolled_window_new", P, P, P)
        sig(g, "gtk_widget_get_style_context", P, P)
        sig(g, "gtk_css_provider_new", P)
        sig(g, "gtk_css_provider_load_from_data", B, P, S, ctypes.c_ssize_t, P)
        sig(self.gdk, "gdk_screen_get_default", P)
        sig(self.gdk, "gdk_set_program_class", None, S)
        sig(self.pb, "gdk_pixbuf_new_from_data", P, P, I, B, I, I, I, I, P, P)
        sig(self.pb, "gdk_pixbuf_copy", P, P)
        sig(self.glib, "g_set_prgname", None, S)
        sig(self.glib, "g_timeout_add", ctypes.c_uint, ctypes.c_uint, P, P)
        sig(self.glib, "g_idle_add", ctypes.c_uint, P, P)
        sig(self.gobj, "g_signal_connect_data", ctypes.c_ulong, P, S, P, P, P, I)
        self.keep = []
        self.glib.g_set_prgname(NAME.encode())
        self.gdk.gdk_set_program_class(NAME.encode())
        if not g.gtk_init_check(None, None):
            raise RuntimeError("no display")

    def connect(self, widget, signal_name, fn):
        def tramp(*_):
            fn()
            return 0
        cb = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(tramp)
        self.keep.append(cb)
        self.gobj.g_signal_connect_data(widget, signal_name.encode(), ctypes.cast(cb, ctypes.c_void_p), None, None, 0)

    def clicked(self, widget, fn):
        cb = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p)(lambda *_: fn())
        self.keep.append(cb)
        self.gobj.g_signal_connect_data(widget, b"clicked", ctypes.cast(cb, ctypes.c_void_p), None, None, 0)

    def signal(self, widget, name, fn):
        """Сигнал без аргументов-значений: fn() (например, search-changed)."""
        cb = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p)(lambda *_: fn())
        self.keep.append(cb)
        self.gobj.g_signal_connect_data(widget, name.encode(), ctypes.cast(cb, ctypes.c_void_p), None, None, 0)

    def row_activated(self, listbox, fn):
        """row-activated: fn(индекс_строки)."""
        cb = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(
            lambda _lb, row, _d: fn(self.g.gtk_list_box_row_get_index(row)))
        self.keep.append(cb)
        self.gobj.g_signal_connect_data(listbox, b"row-activated", ctypes.cast(cb, ctypes.c_void_p), None, None, 0)

    def idle(self, fn):
        cb = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p)(lambda *_: (fn(), 0)[1])
        self.keep.append(cb)
        self.glib.g_idle_add(ctypes.cast(cb, ctypes.c_void_p), None)

    def every(self, ms, fn):
        cb = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p)(lambda *_: (fn(), 1)[1])
        self.keep.append(cb)
        self.glib.g_timeout_add(ms, ctypes.cast(cb, ctypes.c_void_p), None)

    def pixbuf(self, c):
        raw = (ctypes.c_ubyte * len(c.px)).from_buffer_copy(c.px)
        self.keep.append(raw)
        return self.pb.gdk_pixbuf_new_from_data(raw, 0, 1, 8, c.w, c.h, c.w * 4, None, None)

    def image(self, canvas):
        w = self.g.gtk_image_new()
        self.g.gtk_image_set_from_pixbuf(w, self.pixbuf(canvas))
        return w

    def css_class(self, w, name):
        self.g.gtk_style_context_add_class(self.g.gtk_widget_get_style_context(w), name.encode())

    def label(self, text="", cls=None, center=False, select=False):
        w = self.g.gtk_label_new(clean(text).encode() if text else b"")
        self.g.gtk_label_set_line_wrap(w, 1)
        self.g.gtk_label_set_line_wrap_mode(w, 2)
        self.g.gtk_label_set_max_width_chars(w, 48)
        self.g.gtk_label_set_xalign(w, 0.5 if center else 0.0)
        self.g.gtk_label_set_justify(w, 2 if center else 0)
        if select:
            self.g.gtk_label_set_selectable(w, 1)
        if cls:
            self.css_class(w, cls)
        return w

    def set_text(self, w, text):
        self.g.gtk_label_set_text(w, text.encode("utf-8", "replace"))

    def button(self, cls=None):
        w = self.g.gtk_button_new_with_label(b"")
        if cls:
            self.css_class(w, cls)
        return w

    def box(self, vertical=True, spacing=0):
        return self.g.gtk_box_new(1 if vertical else 0, spacing)

    def pack(self, box, *widgets, expand=False):
        for w in widgets:
            self.g.gtk_box_pack_start(box, w, expand, 1, 0)


def show_alert(f, index=1, total=1):
    """Окно предупреждения. Код: 0 — закрыто, 10 — «остальные не показывать», 3 — нет графики."""
    try:
        ui = Gtk()
    except (OSError, RuntimeError, AttributeError):
        return 3
    g, level = ui.g, f["level"]
    g.gtk_widget_set_default_direction(2 if CUR.split("_")[0] in RTL_LANGS else 1)
    state = {"mode": "ask", "result": None, "phase": 0, "rc": 0, "confirm": None}

    provider = g.gtk_css_provider_new()
    css = CSS.replace("@LV@", LEVEL_COLOR[level]).encode()
    g.gtk_css_provider_load_from_data(provider, css, len(css), None)
    g.gtk_style_context_add_provider_for_screen(ui.gdk.gdk_screen_get_default(), provider, 800)

    win = g.gtk_window_new(0)
    g.gtk_window_set_resizable(win, 0)
    g.gtk_window_set_keep_above(win, 1)
    g.gtk_window_set_position(win, 1)
    g.gtk_window_set_urgency_hint(win, 1)
    g.gtk_container_set_border_width(win, 20)
    root = ui.box(spacing=12)
    g.gtk_widget_set_size_request(root, 480, -1)
    g.gtk_container_add(win, root)

    top = ui.box(False, 8)
    counter = ui.label("%d / %d" % (index, total) if total > 1 else "", "dim")
    lang_btn = g.gtk_menu_button_new()
    ui.pack(top, counter)
    g.gtk_box_pack_end(top, lang_btn, 0, 0, 0)

    stripe = ui.image(stripe_canvas(level, 0))
    icon = ui.image(icon_canvas(level))
    title = ui.image(logo_canvas("PIXIUM DEFENDER", 4))
    head = ui.label(cls="level", center=True)
    meter = ui.image(meter_canvas(level))

    card = ui.box(spacing=6)
    ui.css_class(card, "card")
    why = ui.label(cls="name")
    advice = ui.label()
    ui.pack(card, why, advice)

    pathbox = ui.box(spacing=4)
    ui.css_class(pathbox, "cmdbox")
    obj = ui.label(cls="dim")
    shown = f["path"] if len(f["path"]) < 300 else "…" + f["path"][-297:]
    if f["kind"] == "process":
        shown += "   [PID %d]" % f["pid"]
    ui.pack(pathbox, obj, ui.label(shown, "cmd", select=True))

    status = ui.label(cls="dim", center=True)
    row1, row2 = ui.box(False, 10), ui.box(False, 10)
    for r in (row1, row2):
        g.gtk_box_set_homogeneous(r, 1)
    primary = ui.button("danger")
    quar = ui.button("accent")
    allow = ui.button()
    later = ui.button()
    skip = ui.button()
    yes = ui.button("danger")
    no = ui.button()
    close = ui.button("accent")
    is_proc = f["kind"] == "process"
    system_file = f["path"] == "/etc/ld.so.preload"
    ask_widgets = [row2]
    if not system_file:
        ui.pack(row1, primary, expand=True)
        ask_widgets.append(row1)
        if not is_proc:
            ui.pack(row1, quar, expand=True)
    ui.pack(row2, allow, later, expand=True)
    row3 = ui.box(False, 10)
    g.gtk_box_set_homogeneous(row3, 1)
    ui.pack(row3, no, yes, expand=True)

    ui.pack(root, top, stripe, icon, title, head, meter, card, pathbox, status, row1, row2, row3, skip, close)

    # ── выбор языка: всплывающее окно с поиском и списком (как в EasyHelper), серое ──
    pop = g.gtk_popover_new(None)
    pbox = ui.box(spacing=6)
    for side in ("top", "bottom", "start", "end"):
        getattr(g, "gtk_widget_set_margin_" + side)(pbox, 8)
    search = g.gtk_search_entry_new()
    lbox = g.gtk_list_box_new()
    g.gtk_list_box_set_selection_mode(lbox, 0)
    g.gtk_list_box_set_activate_on_single_click(lbox, 1)
    checks = []
    for code, native, eng, _g in LANGUAGES:
        h = ui.box(False, 10)
        for side in ("top", "bottom"):
            getattr(g, "gtk_widget_set_margin_" + side)(h, 4)
        for side in ("start", "end"):
            getattr(g, "gtk_widget_set_margin_" + side)(h, 6)
        n = g.gtk_label_new(native.encode())
        g.gtk_label_set_xalign(n, 0)
        g.gtk_widget_set_hexpand(n, 1)
        g.gtk_box_pack_start(h, n, 1, 1, 0)
        if eng != native:
            e = g.gtk_label_new(eng.encode())
            ui.css_class(e, "dim")
            g.gtk_box_pack_start(h, e, 0, 0, 0)
        ck = g.gtk_label_new(b"")
        g.gtk_box_pack_start(h, ck, 0, 0, 0)
        checks.append(ck)
        g.gtk_container_add(lbox, h)

    def lang_filter(row, _data):
        q = (g.gtk_entry_get_text(search) or b"").decode("utf-8", "replace").strip().lower()
        if not q:
            return 1
        code, native, eng, _g = LANGUAGES[g.gtk_list_box_row_get_index(row)]
        return 1 if q in (native + " " + eng + " " + code).lower() else 0

    filter_cb = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)(lang_filter)
    ui.keep.append(filter_cb)
    g.gtk_list_box_set_filter_func(lbox, ctypes.cast(filter_cb, ctypes.c_void_p), None, None)
    ui.signal(search, "search-changed", lambda: g.gtk_list_box_invalidate_filter(lbox))

    sw = g.gtk_scrolled_window_new(None, None)
    g.gtk_scrolled_window_set_policy(sw, 2, 1)
    g.gtk_scrolled_window_set_min_content_height(sw, 360)
    g.gtk_scrolled_window_set_min_content_width(sw, 320)
    g.gtk_container_add(sw, lbox)
    ui.pack(pbox, search)
    ui.pack(pbox, sw, expand=True)
    g.gtk_container_add(pop, pbox)
    g.gtk_widget_show_all(pbox)
    g.gtk_menu_button_set_popover(lang_btn, pop)

    def render():
        g.gtk_window_set_title(win, ("Pixium Defender — " + tx("win")).encode())
        g.gtk_button_set_label(lang_btn, ("🌐 " + LANG_INDEX[CUR][1]).encode())
        g.gtk_widget_set_tooltip_text(lang_btn, tx("lang_tip").encode())
        g.gtk_entry_set_placeholder_text(search, tx("lang_search").encode())
        for (code, _n, _e, _g2), ck in zip(LANGUAGES, checks):
            ui.set_text(ck, "✓" if code == CUR else "  ")
        ui.set_text(head, tx("lv%d" % level))
        lines = []
        for key, inner in f["reasons"]:
            lines.append("▪ " + tx(key) + (" (%s: %s)" % (tx("inside"), clean(inner)[-120:]) if inner else ""))
        ui.set_text(why, "\n".join(lines))
        ui.set_text(advice, "→ " + tx("adv%d" % level))
        ui.set_text(obj, tx("object") + ":")
        for w, k in ((primary, "kill" if is_proc else "delete"), (quar, "quar"), (allow, "allow"), (later, "later"),
                     (skip, "stop_all"), (no, "cancel"), (close, "close"),
                     (yes, "yes_kill" if is_proc else "yes_del")):
            g.gtk_button_set_label(w, tx(k).encode())
        mode = state["mode"]
        if mode == "ask":
            msg = tx("untouched")
        elif mode == "confirm":
            msg = "⚠ " + tx("ask_kill" if is_proc else "ask_del")
        else:
            ok, key, extra = state["result"]
            msg = tx(key) + ((" " + extra) if extra else "")
        ui.set_text(status, msg)
        for w in ask_widgets:
            (g.gtk_widget_show if mode == "ask" else g.gtk_widget_hide)(w)
        (g.gtk_widget_show if mode == "ask" and total > index else g.gtk_widget_hide)(skip)
        (g.gtk_widget_show if mode == "confirm" else g.gtk_widget_hide)(row3)
        (g.gtk_widget_show if mode == "done" else g.gtk_widget_hide)(close)
        g.gtk_window_resize(win, 520, 100)
        g.gtk_widget_grab_focus({"ask": later, "confirm": no, "done": close}[mode])

    def to(mode):
        state["mode"] = mode
        render()

    def run(what):
        state["result"] = act(f, what)
        to("done")

    def pick_lang(i):
        """Выбор языка из списка: применяется сразу и записывается в общий файл настроек (его читает и EasyHelper)."""
        global CUR
        code = LANGUAGES[i][0]
        g.gtk_popover_popdown(pop)

        def apply():
            global CUR
            if code == CUR:
                return
            CUR = code
            try:
                save_lang(code)
            except OSError:
                pass
            g.gtk_widget_set_default_direction(2 if CUR.split("_")[0] in RTL_LANGS else 1)
            render()
        ui.idle(apply)

    def finish(rc=0):
        state["rc"] = rc
        g.gtk_main_quit()

    ui.row_activated(lbox, pick_lang)
    ui.clicked(primary, lambda: to("confirm"))
    ui.clicked(yes, lambda: run("kill" if is_proc else "delete"))
    ui.clicked(no, lambda: to("ask"))
    ui.clicked(quar, lambda: run("quarantine"))
    ui.clicked(allow, lambda: run("allow"))
    ui.clicked(later, finish)
    ui.clicked(close, finish)
    ui.clicked(skip, lambda: finish(10))
    ui.connect(win, "delete-event", finish)

    if level >= 3:  # тревожные уровни: бегущая полоса
        def blink():
            state["phase"] = (state["phase"] + 1) % 6
            g.gtk_image_set_from_pixbuf(stripe, ui.pixbuf(stripe_canvas(level, state["phase"])))
            del ui.keep[-1:]
        frames = [ui.pixbuf(stripe_canvas(level, p)) for p in range(6)]

        def blink():
            state["phase"] = (state["phase"] + 1) % 6
            g.gtk_image_set_from_pixbuf(stripe, frames[state["phase"]])
        ui.every(180 if level == 4 else 350, blink)

    g.gtk_widget_show_all(win)
    render()
    g.gtk_window_present(win)
    g.gtk_main()
    return state["rc"]


def gui_env():
    env = dict(os.environ)
    env.setdefault("XDG_RUNTIME_DIR", "/run/user/%d" % os.getuid())
    try:
        out = subprocess.run(["systemctl", "--user", "show-environment"], capture_output=True, text=True,
                             timeout=5, env=env).stdout
    except (OSError, subprocess.SubprocessError):
        out = ""
    for line in out.splitlines():
        k, _, v = line.partition("=")
        if k in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "DBUS_SESSION_BUS_ADDRESS"):
            env[k] = v[2:-1] if v.startswith("$'") else v
    return env


def has_display(env):
    return bool(env.get("DISPLAY") or env.get("WAYLAND_DISPLAY"))


def alert_process(f, env, index=1, total=1):
    payload = json.dumps(dict(f, index=index, total=total))
    return subprocess.Popen(["/usr/bin/env", "bash", SELF, "__alert", payload], env=env)


def notify(env, f):
    if shutil.which("notify-send"):
        try:
            subprocess.run(["notify-send", "-u", "critical" if f["level"] >= 3 else "normal", "-a", "Pixium Defender",
                            "Pixium Defender: " + tx("lv%d" % f["level"]), clean(f["path"])], env=env, timeout=5)
        except (OSError, subprocess.SubprocessError):
            pass


# ══════════════════════════ ФОНОВАЯ ЗАЩИТА ══════════════════════════
SKIP_NAMES = {".cache", "node_modules", ".git", "__pycache__", "Cache", "CacheStorage", "Code Cache", "GPUCache",
              "cache2", ".npm", ".cargo", ".rustup", ".gradle", ".m2", "site-packages", ".venv", "venv", "shadercache",
              ".mozilla", "google-chrome", "chromium", "BraveSoftware", "steamapps", ".thumbnails"}
SKIP_PATHS = {DATA_DIR, STATE_DIR, CONF_DIR}
PARTIAL = (".part", ".crdownload", ".partial", ".opdownload")
IN_ATTRIB, IN_CLOSE_WRITE, IN_MOVED_TO, IN_CREATE = 0x4, 0x8, 0x80, 0x100
IN_Q_OVERFLOW, IN_IGNORED, IN_ISDIR = 0x4000, 0x8000, 0x40000000
IN_ONLYDIR, IN_DONT_FOLLOW = 0x01000000, 0x02000000


def user_dirs():
    names = ["Downloads", "Desktop", "Загрузки", "Завантаження", "Рабочий стол", "Стільниця"]
    found = []
    try:
        with open(os.path.join(HOME, ".config/user-dirs.dirs"), encoding="utf-8") as f:
            for m in re.finditer(r'XDG_(DOWNLOAD|DESKTOP)_DIR="\$HOME/([^"]+)"', f.read()):
                found.append(os.path.join(HOME, m.group(2)))
    except OSError:
        pass
    found += [os.path.join(HOME, n) for n in names]
    return [d for d in OrderedDict.fromkeys(found) if os.path.isdir(d)]


def hot_dirs():
    extra = [".config/autostart", ".local/bin", ".config/systemd/user", ".local/share/applications"]
    return user_dirs() + [p for p in (os.path.join(HOME, e) for e in extra) if os.path.isdir(p)]


def removable_roots():
    out = []
    for base in ("/media/" + USER, "/run/media/" + USER, "/mnt"):
        try:
            out += [e.path for e in os.scandir(base) if e.is_dir(follow_symlinks=False)]
        except OSError:
            pass
    return out


def walk(root, skip=True, max_depth=40):
    stack = [(root, 0)]
    while stack:
        d, depth = stack.pop()
        try:
            entries = list(os.scandir(d))
        except OSError:
            continue
        yield d, entries
        if depth < max_depth:
            for e in entries:
                try:
                    if e.is_dir(follow_symlinks=False) and e.path not in SKIP_PATHS and not (skip and e.name in SKIP_NAMES):
                        stack.append((e.path, depth + 1))
                except OSError:
                    pass


class Daemon:
    MAX_WATCHES = 40000

    def __init__(self):
        self.libc = ctypes.CDLL(None, use_errno=True)
        self.libc.inotify_add_watch.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_uint32]
        self.fd = self.libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
        if self.fd < 0:
            raise OSError(ctypes.get_errno(), "inotify_init1")
        self.wd = {}
        self.queue = OrderedDict()           # путь -> когда проверять
        self.alerts = [a for a in load_json(PENDING, []) if isinstance(a, dict)]
        self.seen = {(a.get("path"), a.get("sha")) for a in self.alerts}
        self.window = None
        self.current = None
        self.next_try = 0
        self.notified = set()
        self.mounts = set()

    def watch(self, d):
        if len(self.wd) >= self.MAX_WATCHES:
            return
        mask = IN_ATTRIB | IN_CLOSE_WRITE | IN_MOVED_TO | IN_CREATE | IN_ONLYDIR | IN_DONT_FOLLOW
        w = self.libc.inotify_add_watch(self.fd, os.fsencode(d), mask)
        if w >= 0:
            self.wd[w] = d

    def add_tree(self, root, since=None):
        for d, entries in walk(root):
            self.watch(d)
            if since is not None:
                for e in entries:
                    try:
                        st = e.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    if stat.S_ISREG(st.st_mode) and max(st.st_mtime, st.st_ctime) >= since:
                        self.push(e.path, 0)

    def push(self, path, delay=0.7):
        if path.endswith(PARTIAL) or any(path.startswith(s + "/") for s in SKIP_PATHS):
            return
        self.queue[path] = time.time() + delay
        self.queue.move_to_end(path)

    def report(self, f):
        key = (f["path"], f["sha"])
        if key in self.seen:
            return
        self.seen.add(key)
        self.alerts.append(f)
        self.alerts.sort(key=lambda a: -a["level"])
        log("FOUND level %d: %s [%s]" % (f["level"], f["path"], ",".join(r[0] for r in f["reasons"])))
        self.persist()

    def persist(self):
        items = ([self.current] if self.current else []) + self.alerts
        try:
            save_json(PENDING, items[:200])
        except OSError as e:
            log("cannot save queue: %s" % e)

    def pump_windows(self):
        global CUR
        if self.window is not None:
            rc = self.window.poll()
            if rc is None:
                return
            if rc == 3 or rc < 0 or rc == 1:   # окно не открылось — повторим позже
                self.alerts.insert(0, self.current)
                self.next_try = time.time() + 20
            self.window = self.current = None
            self.persist()
        if not self.alerts or time.time() < self.next_try:
            return
        CUR = default_lang()
        f = self.alerts[0]
        if f["kind"] == "file" and not os.path.lexists(f["path"]):
            self.alerts.pop(0)
            self.seen.discard((f["path"], f["sha"]))
            self.persist()
            return
        if f["kind"] == "file" and (f["sha"] in load_json(ALLOW, {}) or path_allowed(f["path"])):
            self.alerts.pop(0)         # уже отмечено как безопасное — не показываем
            self.persist()
            return
        env = gui_env()
        if (f["path"], f["sha"]) not in self.notified:
            self.notified.add((f["path"], f["sha"]))
            notify(env, f)
        if not has_display(env):
            self.next_try = time.time() + 20
            return
        self.current = self.alerts.pop(0)
        self.window = alert_process(self.current, env, 1, 1 + len(self.alerts))

    def read_events(self):
        try:
            buf = os.read(self.fd, 65536)
        except BlockingIOError:
            return
        pos = 0
        while pos + 16 <= len(buf):
            w, mask, _, n = struct.unpack_from("iIII", buf, pos)
            name = os.fsdecode(buf[pos + 16:pos + 16 + n].rstrip(b"\0"))
            pos += 16 + n
            if mask & IN_Q_OVERFLOW:
                for d in hot_dirs():
                    self.add_tree(d, time.time() - 120)
                continue
            if mask & IN_IGNORED:
                self.wd.pop(w, None)
                continue
            d = self.wd.get(w)
            if not d or not name:
                continue
            path = os.path.join(d, name)
            if mask & IN_ISDIR:
                if mask & (IN_CREATE | IN_MOVED_TO) and name not in SKIP_NAMES:
                    self.add_tree(path, 0)
            elif mask & (IN_CLOSE_WRITE | IN_MOVED_TO | IN_ATTRIB):
                self.push(path)

    def run(self):
        os.makedirs(STATE_DIR, mode=0o700, exist_ok=True)
        lock = open(os.path.join(STATE_DIR, "daemon.lock"), "w")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            print(L("Защита уже работает.", "Захист уже працює.", "Protection is already running."))
            return 0
        try:
            os.nice(10)
        except OSError:
            pass
        try:
            last = float(open(HEARTBEAT).read())
        except (OSError, ValueError):
            last = None
        started = time.time()
        since = last - 60 if last else None
        # сначала самые опасные места
        for d in hot_dirs():
            self.add_tree(d, since if since is not None else 0)
        self.mounts = set(removable_roots())
        for d in self.mounts:
            self.add_tree(d, since)
        for d in ("/tmp", "/var/tmp", "/dev/shm"):
            self.add_tree(d, since)
        self.add_tree(HOME, since)
        for n in RC_NAMES:
            p = os.path.join(HOME, n)
            if os.path.isfile(p):
                self.push(p, 0)
        log("protection started, watching %d folders" % len(self.wd))
        t_beat = t_proc = t_mount = 0
        while True:
            now = time.time()
            timeout = 0 if self.queue and next(iter(self.queue.values())) <= now else 1.0
            if select.select([self.fd], [], [], timeout)[0]:
                self.read_events()
            now = time.time()
            for _ in range(20):
                if not self.queue:
                    break
                path, due = next(iter(self.queue.items()))
                if due > now:
                    break
                del self.queue[path]
                r = scan_file(path, QUICK)
                if r:
                    self.report(r)
                time.sleep(0.002)  # не мешаем остальным программам
            if now - t_proc > 60:
                t_proc = now
                for f in check_processes():
                    self.report(f)
            if now - t_mount > 10:
                t_mount = now
                cur = set(removable_roots())
                for d in cur - self.mounts:
                    self.add_tree(d, 0)
                self.mounts = cur
            if now - t_beat > 30 and not self.queue:
                t_beat = now
                try:
                    with open(HEARTBEAT, "w") as f:
                        f.write(str(max(started, now - 5)))
                except OSError:
                    pass
            self.pump_windows()


# ══════════════════════════ РУЧНОЕ СКАНИРОВАНИЕ ══════════════════════════
NET_FS = {"nfs", "nfs4", "cifs", "smb3", "smbfs", "fuse.sshfs", "fuse.rclone", "davfs", "fuse.gvfsd-fuse",
          "9p", "ceph", "glusterfs", "afs", "fuse.s3fs"}
PSEUDO_FS = {"proc", "sysfs", "devtmpfs", "devpts", "cgroup", "cgroup2", "squashfs", "debugfs", "tracefs",
             "securityfs", "pstore", "bpf", "configfs", "fusectl", "mqueue", "hugetlbfs", "autofs", "overlay_skip",
             "fuse.portal", "binfmt_misc", "efivarfs"}


def excluded_mounts():
    out = {"/proc", "/sys", "/dev/pts", "/snap", "/timeshift", "/var/lib/docker", "/var/lib/flatpak/repo"}
    try:
        with open("/proc/mounts") as f:
            for line in f:
                _, mnt, fs = line.split()[:3]
                if fs in NET_FS | PSEUDO_FS and mnt != "/":
                    out.add(mnt.replace("\\040", " "))
    except OSError:
        pass
    return out


def fmt_time(sec):
    sec = int(max(0, sec))
    h, m, s = sec // 3600, sec % 3600 // 60, sec % 60
    if h:
        return L("%d ч %02d мин", "%d год %02d хв", "%d h %02d min") % (h, m)
    if m:
        return L("%d мин %02d с", "%d хв %02d с", "%d min %02d s") % (m, s)
    return L("%d с", "%d с", "%d s") % s


def collect(full, extra_roots=None):
    files, seen, denied = [], set(), 0
    tty = sys.stdout.isatty()

    def consider(path, st, cfg):
        key = (st.st_dev, st.st_ino)
        if stat.S_ISREG(st.st_mode) and key not in seen and st.st_size:
            seen.add(key)
            files.append((path, min(st.st_size, cfg["limit"]) + 40000))
            if tty and len(files) % 2000 == 0:
                print("\r\033[K" + L("Подсчёт файлов: %d", "Підрахунок файлів: %d", "Counting files: %d") % len(files), end="", flush=True)

    def add_root(root, cfg, depth=40, recent=None, skip=False, exclude=()):
        nonlocal denied
        if os.path.isfile(root):
            consider(root, os.lstat(root), cfg) if not os.path.islink(root) else None
            return
        if not os.access(root, os.R_OK | os.X_OK):
            denied += os.path.isdir(root)
            return
        stack = [(root, 0)]
        while stack:
            d, lv = stack.pop()
            try:
                it = list(os.scandir(d))
            except OSError:
                denied += 1
                continue
            for e in it:
                try:
                    st = e.stat(follow_symlinks=False)
                except OSError:
                    continue
                if stat.S_ISDIR(st.st_mode):
                    if lv < depth and e.path not in exclude and e.path not in SKIP_PATHS and not (skip and e.name in SKIP_NAMES):
                        stack.append((e.path, lv + 1))
                elif recent is None or max(st.st_mtime, st.st_ctime) > recent or (recent and st.st_mode & 0o111):
                    consider(e.path, st, cfg)

    if extra_roots is not None:
        for r in extra_roots:
            add_root(os.path.abspath(r), FULL)
    elif full:
        add_root("/", FULL, 60, exclude=excluded_mounts())
    else:
        for d in hot_dirs():
            add_root(d, QUICK, 6, skip=True)
        for d in ("/tmp", "/var/tmp", "/dev/shm"):
            add_root(d, QUICK, 6, skip=True)
        for d in removable_roots():
            add_root(d, QUICK, 4, skip=True)
        for d in ("/etc/cron.d", "/etc/cron.hourly", "/etc/cron.daily", "/etc/systemd/system", "/etc/xdg/autostart",
                  "/etc/profile.d", "/usr/local/bin", "/usr/local/sbin"):
            add_root(d, QUICK, 3)
        for n in sorted(RC_NAMES):
            p = os.path.join(HOME, n)
            if os.path.isfile(p):
                add_root(p, QUICK)
        add_root(HOME, QUICK, 6, recent=time.time() - 30 * 86400, skip=True)
    if tty:
        print("\r\033[K", end="")
    return files, denied


_JOB_CFG = QUICK


def _worker_init(cfg):
    global _JOB_CFG
    _JOB_CFG = cfg
    signal.signal(signal.SIGINT, signal.SIG_IGN)


def _worker(item):
    return item, scan_file(item[0], _JOB_CFG)


def manual_scan(full, roots=None, gui=True):
    cfg = FULL if (full or roots is not None) else QUICK
    title = L("ПОЛНОЕ СКАНИРОВАНИЕ", "ПОВНЕ СКАНУВАННЯ", "FULL SCAN") if full else \
        L("ПРОВЕРКА", "ПЕРЕВІРКА", "CHECK") if roots is not None else \
        L("БЫСТРОЕ СКАНИРОВАНИЕ", "ШВИДКЕ СКАНУВАННЯ", "QUICK SCAN")
    color = sys.stdout.isatty()

    def paint(code, s):
        return "\033[%sm%s\033[0m" % (code, s) if color else s

    print(paint("1;35", "▓▒░ PIXIUM DEFENDER ░▒▓  " + title))
    try:
        os.nice(10 if full else 5)
    except OSError:
        pass
    t0 = time.time()
    files, denied = collect(full, roots)
    total = sum(w for _, w in files)
    workers = max(1, min(8, (os.cpu_count() or 2) - 1))
    print(L("Файлов к проверке: %d (%.1f ГБ читаемых данных)", "Файлів до перевірки: %d (%.1f ГБ даних)",
            "Files to scan: %d (%.1f GB to read)") % (len(files), total / 1e9))
    if not files:
        estimate = 0
    else:
        sample = random.sample(files, min(len(files), 120))
        s0, done = time.time(), 0
        for path, weight in sample:
            scan_file(path, cfg)
            done += weight
            if time.time() - s0 > (6 if full else 1.5):
                break
        estimate = total / max(1.0, done / max(0.001, time.time() - s0)) / (workers * 0.8 if workers > 1 else 1)
    if full:
        print(paint("1;33", L("⏳ Примерное время: %s (уточняется по ходу). Остановить: Ctrl+C",
                              "⏳ Орієнтовний час: %s (уточнюється в процесі). Зупинити: Ctrl+C",
                              "⏳ Estimated time: %s (refined while running). Stop: Ctrl+C")
                    % fmt_time(estimate * 1.15 + 1)))

    found, unreadable, done, count = [], 0, 0, 0
    found += check_processes() if roots is None else []
    last = 0
    s0 = time.time()
    pool = None
    interrupted = False
    try:
        if workers > 1 and len(files) > 64:
            pool = multiprocessing.get_context("fork").Pool(workers, _worker_init, (cfg,), maxtasksperchild=2000)
            results = pool.imap_unordered(_worker, files, chunksize=4)
        else:
            results = ((i, scan_file(i[0], cfg)) for i in files)
        for (path, weight), r in results:
            done += weight
            count += 1
            if r is False:
                unreadable += 1
            elif r:
                found.append(r)
                if color:
                    print("\r\033[K", end="")
                print(paint("1;31" if r["level"] >= 3 else "1;33",
                            "‼ %s: %s" % (tx("lv%d" % r["level"]), clean(r["path"]))), flush=True)
            now = time.time()
            if color and (now - last > 0.3 or count == len(files)):
                last = now
                part = done / max(1, total)
                left = (now - s0) / max(1e-6, part) * (1 - part)
                eta = fmt_time(left) if now - s0 > 3 else "…"
                bar = "█" * int(part * 24) + "░" * (24 - int(part * 24))
                print("\r\033[K%s %3d%%  %d/%d  %s %s" % (bar, part * 100, count, len(files),
                      L("осталось", "залишилось", "left"), eta), end="", flush=True)
    except KeyboardInterrupt:
        interrupted = True
    finally:
        if pool:
            pool.terminate()
            pool.join()
    if color:
        print("\r\033[K", end="")
    found.sort(key=lambda f: -f["level"])
    if interrupted:
        print(paint("1;33", L("Сканирование прервано.", "Сканування перервано.", "Scan interrupted.")))
    print("─" * 56)
    print(L("Проверено: %d   Время: %s   Не прочитано: %d", "Перевірено: %d   Час: %s   Не прочитано: %d",
            "Scanned: %d   Time: %s   Unreadable: %d") % (count - unreadable, fmt_time(time.time() - t0), unreadable + denied))
    if not found:
        print(paint("1;32", L("✓ Угроз не обнаружено в проверенных файлах.", "✓ Загроз у перевірених файлах не виявлено.",
                              "✓ No threats found in the scanned files.")))
        return 130 if interrupted else 0
    print(paint("1;31", L("Найдено: %d", "Знайдено: %d", "Found: %d") % len(found)))
    for f in found:
        print("  [%d/4] %s" % (f["level"], clean(f["path"])))
        for key, inner in f["reasons"]:
            print("        • " + tx(key) + (" (%s)" % clean(inner) if inner else ""))
    log("manual scan: %d found" % len(found))
    if gui:
        env = gui_env()
        if has_display(env):
            print(L("Открываю окна предупреждений…", "Відкриваю вікна попереджень…", "Opening warning windows…"))
            for i, f in enumerate(found, 1):
                try:
                    rc = alert_process(f, env, i, len(found)).wait()
                except KeyboardInterrupt:
                    break
                if rc == 10:
                    break
                if rc == 3:
                    gui = False
                    break
        else:
            gui = False
    if not gui:
        print(L("Файлы не изменялись.", "Файли не змінювалися.", "No files were modified."))
    return 2


# ══════════════════════════ УСТАНОВКА И КОМАНДЫ ══════════════════════════
UNIT = """[Unit]
Description=Pixium Defender background protection
ConditionUser=!@system
StartLimitIntervalSec=0

[Service]
ExecStart=/usr/bin/env bash %s daemon
Restart=always
RestartSec=5
Nice=10
IOSchedulingClass=idle
CPUWeight=20
MemoryHigh=250M
NoNewPrivileges=yes

[Install]
WantedBy=default.target
""" % INSTALLED

DESKTOP = """[Desktop Entry]
Type=Application
Name=Pixium Defender
Exec=/usr/bin/pixium-defender session
NoDisplay=true
Terminal=false
X-GNOME-Autostart-enabled=true
"""


def user_systemctl(user, *args):
    uid = pwd.getpwnam(user).pw_uid
    run = "/run/user/%d" % uid
    cmd = ["systemctl", "--user", *args]
    if os.getuid() != uid:
        cmd = ["runuser", "-u", user, "--", "env", "XDG_RUNTIME_DIR=" + run,
               "DBUS_SESSION_BUS_ADDRESS=unix:path=%s/bus" % run, *cmd]
    try:
        return subprocess.run(cmd, capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def need_root(cmd):
    if os.geteuid() != 0:
        print("Пароль нужен только сейчас: запись в /usr/share.")
        os.execvp("sudo", ["sudo", "/usr/bin/env", "bash", SELF, cmd])


def write_file(path, text, mode=0o644):
    os.makedirs(os.path.dirname(path), mode=0o755, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    os.chmod(path, mode)


def install():
    need_root("install")
    os.umask(0o022)
    os.makedirs(INSTALL_DIR, mode=0o755, exist_ok=True)
    os.chmod(INSTALL_DIR, 0o755)
    if os.path.realpath(SELF) != INSTALLED:
        shutil.copyfile(SELF, INSTALLED + ".new")
        os.chmod(INSTALLED + ".new", 0o755)
        os.replace(INSTALLED + ".new", INSTALLED)
    if os.path.lexists(BIN_LINK):
        os.unlink(BIN_LINK)
    os.symlink(INSTALLED, BIN_LINK)
    write_file(UNIT_FILE, UNIT)
    write_file(AUTOSTART, DESKTOP)
    ok = subprocess.run(["systemctl", "--global", "enable", "pixium-defender.service"]).returncode == 0
    print("✓ Файл: " + INSTALLED)
    print("✓ Команда: pixium-defender")
    print(("✓ Автозапуск для всех пользователей включён" if ok else "✗ Не удалось включить автозапуск (systemd)"))
    user = os.environ.get("SUDO_USER")
    if user and user != "root":
        user_systemctl(user, "daemon-reload")
        if user_systemctl(user, "restart", "pixium-defender.service"):
            print("✓ Защита уже работает в фоне")
        else:
            print("! Защита запустится после следующего входа в систему")
    print("\nПроверка:  pixium-defender test")
    return 0 if ok else 1


def uninstall():
    need_root("uninstall")
    user = os.environ.get("SUDO_USER")
    if user and user != "root":
        user_systemctl(user, "stop", "pixium-defender.service")
    subprocess.run(["systemctl", "--global", "disable", "pixium-defender.service"])
    for p in (UNIT_FILE, AUTOSTART, BIN_LINK, INSTALLED):
        if os.path.lexists(p):
            os.unlink(p)
    try:
        os.rmdir(INSTALL_DIR)
    except OSError:
        pass
    if user and user != "root":
        user_systemctl(user, "daemon-reload")
    print("Pixium Defender удалён. Карантин и настройки в домашней папке сохранены.")
    return 0


def quarantine(args):
    items = {}
    try:
        for n in sorted(os.listdir(QUAR_DIR)):
            if n.endswith(".json"):
                items[n[:-5]] = load_json(os.path.join(QUAR_DIR, n), {})
    except OSError:
        pass
    if not args or args[0] == "list":
        if not items:
            print(L("Карантин пуст.", "Карантин порожній.", "Quarantine is empty."))
        for k, v in items.items():
            print(k, " ", clean(v.get("path", "?")))
        if items:
            print("\npixium-defender quarantine restore ID | delete ID")
        return 0
    if len(args) == 2 and args[0] in ("restore", "delete") and args[1] in items:
        meta = items[args[1]]
        blob = os.path.join(QUAR_DIR, args[1] + ".locked")
        word = L("Восстановить", "Відновити", "Restore") if args[0] == "restore" else L("Удалить навсегда", "Видалити назавжди", "Delete forever")
        try:
            if input("%s %s? [y/N] " % (word, clean(meta.get("path", "?")))).strip().lower() not in ("y", "yes", "д", "да", "т", "так"):
                return 1
            if args[0] == "restore":
                if os.path.lexists(meta["path"]):
                    print(L("На этом месте уже есть файл.", "На цьому місці вже є файл.", "A file already exists there."))
                    return 1
                os.makedirs(os.path.dirname(meta["path"]), exist_ok=True)
                os.chmod(blob, 0o600)
                shutil.move(blob, meta["path"])
                os.chmod(meta["path"], meta["mode"])
                a = load_json(ALLOW, {})
                a[meta["sha"]] = meta["path"]
                save_json(ALLOW, a)
            else:
                os.unlink(blob)
            os.unlink(os.path.join(QUAR_DIR, args[1] + ".json"))
            print("✓")
            return 0
        except (OSError, KeyError, EOFError) as e:
            print(tx("e_other"), e)
            return 1
    print("pixium-defender quarantine [list | restore ID | delete ID]")
    return 1


HELP = """▓▒░ PIXIUM DEFENDER %s ░▒▓

  pixium-defender quick scan      quick check of risky places and processes
  pixium-defender full scan       deep scan of the whole disk (with time estimate)
  pixium-defender check PATH      check a file or folder
  pixium-defender status          is background protection running
  pixium-defender log             recent events
  pixium-defender test            create an EICAR test file in "Downloads"
  pixium-defender demo [1-4]      show the warning window of the chosen level (touches nothing)
  pixium-defender quarantine      quarantine: list | restore ID | delete ID
  pixium-defender allow reset     forget all "this is safe" marks
  pixium-defender lang CODE       interface language: ru uk en fr es pt de fi id zh_CN hi ko tr ja
  pixium-defender start | stop    turn protection on / off (no password)
  sudo bash pixium-defender.sh install
  sudo pixium-defender uninstall

  Option --no-gui: terminal output only, no windows.
""" % VERSION


def main(argv):
    global CUR
    gui = "--no-gui" not in argv
    argv = [a for a in argv if a != "--no-gui"]
    cmd = argv[0] if argv else "help"
    rest = argv[1:]
    pair = sorted(argv[:2])
    if pair == ["quick", "scan"] or argv == ["quick"]:
        return manual_scan(False, gui=gui)
    if pair == ["full", "scan"] or argv == ["full"]:
        return manual_scan(True, gui=gui)
    if cmd in ("check", "scan") and rest:
        missing = [p for p in rest if not os.path.exists(p)]
        if missing:
            print(tx("e_gone"), clean(missing[0]))
            return 1
        return manual_scan(False, roots=rest, gui=gui)
    if cmd == "daemon":
        if os.getuid() == 0:
            print("daemon: не запускайте от root")
            return 1
        return Daemon().run()
    if cmd == "__alert" and rest:
        f = json.loads(rest[0])
        return show_alert(f, f.pop("index", 1), f.pop("total", 1))
    if cmd == "demo":
        level = int(rest[0]) if rest and rest[0] in "1234" and rest[0] else 4
        key = {4: "eicar", 3: "stealer", 2: "pipe_sh", 1: "hide"}[level]
        # несуществующий путь: кнопки демо-окна ничего не могут изменить
        f = dict(kind="file", path="/nonexistent/demo-file.sh", level=level, reasons=[(key, "")], sha="demo-%d" % level)
        rc = show_alert(f)
        if rc == 3:
            print(L("Нет графического сеанса.", "Немає графічного сеансу.", "No graphical session."))
        return rc
    if cmd == "session":
        subprocess.run(["systemctl", "--user", "import-environment", "DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY"],
                       stderr=subprocess.DEVNULL)
        return subprocess.run(["systemctl", "--user", "start", "pixium-defender.service"]).returncode
    if cmd == "install":
        return install()
    if cmd == "uninstall":
        return uninstall()
    if cmd in ("start", "stop"):
        ok = user_systemctl(USER, cmd, "pixium-defender.service")
        print("✓" if ok else "✗ systemctl --user %s pixium-defender" % cmd)
        return 0 if ok else 1
    if cmd == "status":
        on = False
        try:
            with open(os.path.join(STATE_DIR, "daemon.lock"), "a") as lk:
                try:
                    fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except OSError:
                    on = True
        except OSError:
            pass
        print(L("● Защита работает", "● Захист працює", "● Protection is running") if on else
              L("○ Защита НЕ работает  (pixium-defender start)", "○ Захист НЕ працює  (pixium-defender start)",
                "○ Protection is NOT running  (pixium-defender start)"))
        print(L("Ожидают решения: ", "Очікують рішення: ", "Waiting for decision: ") + str(len(load_json(PENDING, []))))
        return 0 if on else 1
    if cmd == "log":
        try:
            with open(LOG, encoding="utf-8", errors="replace") as f:
                print("".join(f.readlines()[-40:]), end="")
        except OSError:
            print("—")
        return 0
    if cmd == "test":
        dirs = user_dirs()
        d = dirs[0] if dirs else HOME
        p = os.path.join(d, "virus_test.com")
        try:
            with open(p, "xb") as f:
                f.write(EICAR + b"\n")
        except FileExistsError:
            print(L("Файл уже есть: ", "Файл уже є: ", "File already exists: ") + p)
            return 1
        print(L("Создан тестовый файл: ", "Створено тестовий файл: ", "Test file created: ") + p)
        print(L("Через пару секунд должно появиться окно.", "За кілька секунд має з’явитися вікно.",
                "A window should appear in a few seconds."))
        return 0
    if cmd == "quarantine":
        return quarantine(rest)
    if argv == ["allow", "reset"]:
        save_json(ALLOW, {})
        print("✓")
        return 0
    if cmd == "lang" and rest and rest[0] in LANG_INDEX:
        CUR = rest[0]
        save_lang(CUR)
        print("✓ " + LANG_INDEX[CUR][1])
        return 0
    print(HELP)
    return 0 if cmd in ("help", "-h", "--help") else 1


try:
    sys.exit(main(sys.argv[1:]))
except KeyboardInterrupt:
    sys.exit(130)
