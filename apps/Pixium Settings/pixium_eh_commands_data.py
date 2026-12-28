"""EasyHelper: важные команды, их подробные описания и переводы."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
from pixium_eh_i18n import _eh_reg_rows, reg_desc
from pixium_eh_i18n_tables import DESC_TR


# ── самые важные команды (отдельный подсвеченный блок вверху вкладки «Команды»)
IMPORTANT_TITLE = "MOST IMPORTANT COMMANDS"

IMPORTANT_CMDS = ("pixium upgrader", "sudo apt update", "sudo apt full-upgrade",
                  "sudo apt dist-upgrade", "sudo apt install <пакет>")

PIXIUM_DESC = "Обновляет PixiumOS её собственной командой."

DESC_TR["pixium upgrader"] = ("Upgrades PixiumOS with its own command.", "使用 PixiumOS 自带命令升级系统。")

reg_desc([("pixium upgrader", "Оновлює PixiumOS її власною командою.",
           "Met à niveau PixiumOS avec sa propre commande.", "Actualiza PixiumOS con su propio comando.",
           "Atualiza o PixiumOS com o comando próprio dele.", "Aktualisiert PixiumOS mit dem eigenen Befehl.",
           "Päivittää PixiumOS:n sen omalla komennolla.", "Memutakhirkan PixiumOS dengan perintahnya sendiri.",
           "PixiumOS को उसकी अपनी कमांड से अपग्रेड करता है।", "PixiumOS 전용 명령어로 시스템을 업그레이드합니다.",
           "PixiumOS'u kendi komutuyla yükseltir.", "PixiumOS 専用のコマンドでシステムを更新します。")])

# подробности: (ru, en, zh); для остальных языков показывается английский
IMPORTANT_DETAILS = {
    "pixium upgrader": (
        "Это команда именно PixiumOS, в других дистрибутивах её нет. Перед запуском сохраните открытые файлы "
        "и не выключайте компьютер до конца обновления. В песочнице команда может не работать.",
        "This command is specific to PixiumOS and does not exist on other distributions. Save your open files "
        "first and keep the computer on until it finishes. It may not work in the sandbox.",
        "这是 PixiumOS 专有命令，其他发行版没有。运行前请保存文件，完成前不要关机。在沙盒中可能无法使用。"),
    "sudo apt update": (
        "С неё стоит начинать: без свежего списка apt может не увидеть новые версии. Ошибки в выводе обычно "
        "означают, что нет интернета или не отвечает один из репозиториев.",
        "Start here: without a fresh list apt may not see new versions. Errors in the output usually mean "
        "there is no internet connection or one of the repositories is not responding.",
        "建议先执行它：列表过旧时 apt 可能看不到新版本。输出中的错误通常表示没有网络或某个软件源无响应。"),
    "sudo apt full-upgrade": (
        "Запускайте после sudo apt update. Перед тем как нажать Y, прочитайте список удаляемых пакетов: "
        "если там что-то важное, ответьте n.",
        "Run it after sudo apt update. Before pressing Y, read the list of packages to be removed: "
        "if something important is there, answer n.",
        "请在 sudo apt update 之后运行。按 Y 之前查看将被删除的软件包列表；若有重要内容，请输入 n。"),
    "sudo apt dist-upgrade": (
        "Делает по сути то же, что full-upgrade, поэтому достаточно одной из двух. Встречается в старых "
        "инструкциях. На новый выпуск системы сама по себе не переводит.",
        "Does essentially the same as full-upgrade, so one of the two is enough. You will see it in older "
        "guides. By itself it does not move you to a new system release.",
        "作用基本等同于 full-upgrade，二者用一个即可。常见于旧教程。它本身不会升级到新的系统版本。"),
    "sudo apt install <пакет>": (
        "Замените <пакет> на имя программы; можно указать несколько через пробел. Имя ищется через apt search. "
        "Для скачанного файла укажите путь: sudo apt install ./file.deb",
        "Replace <package> with the program name; you can list several separated by spaces. Find names with "
        "apt search. For a downloaded file give its path: sudo apt install ./file.deb",
        "将 <软件包> 换成程序名，多个名称用空格分隔。可用 apt search 查找。安装下载的文件：sudo apt install ./file.deb"),
}

# ── переводы блока важных команд: uk, fr, es, pt, de, fi, id, hi, ko, tr, ja
IMPORTANT_TR_ADDED = True

_eh_reg_rows([("MOST IMPORTANT COMMANDS", "НАЙВАЖЛИВІШІ КОМАНДИ", "COMMANDES LES PLUS IMPORTANTES",
    "COMANDOS MÁS IMPORTANTES", "COMANDOS MAIS IMPORTANTES", "DIE WICHTIGSTEN BEFEHLE", "TÄRKEIMMÄT KOMENNOT",
    "PERINTAH TERPENTING", "सबसे ज़रूरी कमांड", "가장 중요한 명령어", "EN ÖNEMLİ KOMUTLAR", "最も重要なコマンド")])

reg_desc([
("sudo apt update",
 "Оновлює список доступних пакунків. Програми не змінює.",
 "Actualise la liste des paquets disponibles. Ne modifie aucun programme.",
 "Actualiza la lista de paquetes disponibles. No cambia ningún programa.",
 "Atualiza a lista de pacotes disponíveis. Não altera nenhum programa.",
 "Aktualisiert die Liste verfügbarer Pakete. Programme bleiben unverändert.",
 "Päivittää saatavilla olevien pakettien luettelon. Ei muuta ohjelmia.",
 "Memperbarui daftar paket yang tersedia. Tidak mengubah program.",
 "उपलब्ध पैकेजों की सूची ताज़ा करता है। कोई प्रोग्राम नहीं बदलता।",
 "설치 가능한 패키지 목록을 새로 고칩니다. 프로그램은 바꾸지 않습니다.",
 "Mevcut paketlerin listesini yeniler. Programları değiştirmez.",
 "利用可能なパッケージの一覧を更新します。プログラムは変更しません。"),
("sudo apt full-upgrade",
 "Повне оновлення: за потреби видаляє старі пакунки та встановлює нові.",
 "Mise à niveau complète : supprime ou installe des paquets si nécessaire.",
 "Actualización completa: elimina o instala paquetes si hace falta.",
 "Atualização completa: remove ou instala pacotes se necessário.",
 "Vollständiges Upgrade: entfernt oder installiert bei Bedarf Pakete.",
 "Täysi päivitys: poistaa tai asentaa paketteja tarvittaessa.",
 "Pemutakhiran penuh: menghapus atau memasang paket bila perlu.",
 "पूरा अपग्रेड: ज़रूरत होने पर पैकेज हटाता या इंस्टॉल करता है।",
 "전체 업그레이드: 필요하면 패키지를 삭제하거나 새로 설치합니다.",
 "Tam yükseltme: gerekirse paket kaldırır veya kurar.",
 "完全アップグレード：必要に応じてパッケージを削除・追加します。"),
("sudo apt dist-upgrade",
 "Стара назва full-upgrade. Оновлює всю систему з урахуванням залежностей.",
 "Ancien nom de full-upgrade. Met à niveau tout le système en gérant les dépendances.",
 "Nombre antiguo de full-upgrade. Actualiza todo el sistema resolviendo dependencias.",
 "Nome antigo do full-upgrade. Atualiza todo o sistema resolvendo dependências.",
 "Alter Name von full-upgrade. Aktualisiert das ganze System samt Abhängigkeiten.",
 "full-upgraden vanha nimi. Päivittää koko järjestelmän riippuvuuksineen.",
 "Nama lama full-upgrade. Memutakhirkan seluruh sistem beserta dependensinya.",
 "full-upgrade का पुराना नाम। निर्भरताएँ सुलझाते हुए पूरा सिस्टम अपग्रेड करता है।",
 "full-upgrade의 옛 이름입니다. 의존성을 해결하며 시스템 전체를 업그레이드합니다.",
 "full-upgrade'in eski adı. Bağımlılıkları çözerek tüm sistemi yükseltir.",
 "full-upgrade の旧名称です。依存関係を解決してシステム全体を更新します。"),
("sudo apt install <пакет>",
 "Встановлює програму за назвою пакунка.", "Installe un programme d’après le nom du paquet.",
 "Instala un programa por el nombre del paquete.", "Instala um programa pelo nome do pacote.",
 "Installiert ein Programm über den Paketnamen.", "Asentaa ohjelman paketin nimellä.",
 "Memasang program berdasarkan nama paket.", "पैकेज के नाम से प्रोग्राम इंस्टॉल करता है।",
 "패키지 이름으로 프로그램을 설치합니다.", "Programı paket adıyla kurar.", "パッケージ名でプログラムをインストールします。"),
])

_DETAIL_TR = {
"pixium upgrader": (
 "Команда лише для PixiumOS. Спершу збережіть файли й не вимикайте комп’ютер до кінця. У пісочниці може не працювати.",
 "Commande propre à PixiumOS. Enregistrez vos fichiers et n’éteignez pas avant la fin. Peut ne pas marcher dans le bac à sable.",
 "Comando propio de PixiumOS. Guarda tus archivos y no apagues hasta que termine. Puede no funcionar en el sandbox.",
 "Comando exclusivo do PixiumOS. Salve os arquivos e não desligue até terminar. Pode não funcionar no sandbox.",
 "Nur in PixiumOS. Dateien speichern und bis zum Ende nicht ausschalten. Funktioniert in der Sandbox eventuell nicht.",
 "Vain PixiumOS:n komento. Tallenna tiedostot äläkä sammuta ennen loppua. Ei ehkä toimi hiekkalaatikossa.",
 "Khusus PixiumOS. Simpan berkas dan jangan matikan sampai selesai. Mungkin tidak berfungsi di sandbox.",
 "यह सिर्फ़ PixiumOS की कमांड है। फ़ाइलें सहेजें और पूरा होने तक बंद न करें। सैंडबॉक्स में शायद न चले।",
 "PixiumOS 전용입니다. 파일을 저장하고 끝날 때까지 끄지 마세요. 샌드박스에서는 안 될 수 있습니다.",
 "Yalnızca PixiumOS'a özgüdür. Dosyaları kaydedin, bitene kadar kapatmayın. Korumalı alanda çalışmayabilir.",
 "PixiumOS 専用です。ファイルを保存し、完了まで電源を切らないでください。サンドボックスでは動かない場合があります。"),
"sudo apt update": (
 "Починайте з неї. Помилки зазвичай означають, що немає інтернету або не відповідає репозиторій.",
 "Commencez par elle. Les erreurs signalent souvent une absence d’Internet ou un dépôt injoignable.",
 "Empieza por aquí. Los errores suelen indicar falta de internet o un repositorio que no responde.",
 "Comece por ele. Erros costumam indicar falta de internet ou um repositório sem resposta.",
 "Damit beginnen. Fehler bedeuten meist: kein Internet oder eine Paketquelle antwortet nicht.",
 "Aloita tästä. Virheet johtuvat yleensä verkon puutteesta tai vastaamattomasta ohjelmalähteestä.",
 "Mulai dari sini. Galat biasanya berarti tidak ada internet atau repositori tidak merespons.",
 "शुरुआत इसी से करें। त्रुटि का मतलब अक्सर इंटरनेट न होना या रिपॉज़िटरी का जवाब न देना है।",
 "먼저 실행하세요. 오류는 대개 인터넷이 없거나 저장소가 응답하지 않는다는 뜻입니다.",
 "Önce bunu çalıştırın. Hatalar genelde internet yokluğu veya yanıt vermeyen depo demektir.",
 "最初に実行します。エラーは通常、ネット未接続かリポジトリの無応答が原因です。"),
"sudo apt full-upgrade": (
 "Запускайте після sudo apt update. Перед Y перегляньте, що буде видалено; якщо там важливе — n.",
 "Après sudo apt update. Avant Y, vérifiez ce qui sera supprimé ; si c’est important, tapez n.",
 "Tras sudo apt update. Antes de pulsar Y, revisa qué se eliminará; si es importante, responde n.",
 "Após sudo apt update. Antes do Y, veja o que será removido; se for importante, responda n.",
 "Nach sudo apt update. Vor Y die zu entfernenden Pakete prüfen; bei Wichtigem n eingeben.",
 "Aja sudo apt update ensin. Tarkista poistettavat ennen Y:tä; jos tärkeää, vastaa n.",
 "Setelah sudo apt update. Sebelum Y, periksa yang akan dihapus; jika penting, jawab n.",
 "sudo apt update के बाद चलाएँ। Y से पहले हटने वाले पैकेज देखें; कुछ ज़रूरी हो तो n दें।",
 "sudo apt update 후 실행하세요. Y 전에 삭제 목록을 확인하고 중요한 것이 있으면 n을 입력하세요.",
 "sudo apt update'ten sonra çalıştırın. Y'den önce kaldırılacaklara bakın; önemliyse n yazın.",
 "sudo apt update の後に実行。Y の前に削除一覧を確認し、重要なものがあれば n を入力します。"),
"sudo apt dist-upgrade": (
 "Робить по суті те саме, що full-upgrade, тож досить однієї. Новий випуск системи сама не встановлює.",
 "Fait essentiellement comme full-upgrade : une seule suffit. Ne passe pas à une nouvelle version du système.",
 "Hace prácticamente lo mismo que full-upgrade: basta con uno. No pasa a una nueva versión del sistema.",
 "Faz praticamente o mesmo que o full-upgrade: basta um. Não muda para uma nova versão do sistema.",
 "Entspricht im Wesentlichen full-upgrade; eines genügt. Wechselt nicht auf eine neue Systemversion.",
 "Käytännössä sama kuin full-upgrade, joten yksi riittää. Ei vaihda uuteen järjestelmäversioon.",
 "Pada dasarnya sama dengan full-upgrade, cukup salah satu. Tidak naik ke rilis sistem baru.",
 "लगभग full-upgrade जैसा ही है, इसलिए एक काफ़ी है। नए सिस्टम रिलीज़ पर नहीं ले जाता।",
 "full-upgrade와 사실상 같아 하나면 충분합니다. 새 시스템 버전으로 올리지는 않습니다.",
 "Özünde full-upgrade ile aynıdır, biri yeter. Yeni bir sistem sürümüne geçirmez.",
 "実質 full-upgrade と同じで、どちらか一方で十分です。新しいリリースには移行しません。"),
"sudo apt install <пакет>": (
 "Замініть <пакет> на назву програми (кілька — через пробіл). Пошук: apt search. Файл: sudo apt install ./file.deb",
 "Remplacez <paquet> par le nom (plusieurs : avec des espaces). Recherche : apt search. Fichier : sudo apt install ./file.deb",
 "Cambia <paquete> por el nombre (varios, con espacios). Buscar: apt search. Archivo: sudo apt install ./file.deb",
 "Troque <pacote> pelo nome (vários, com espaços). Busca: apt search. Arquivo: sudo apt install ./file.deb",
 "<Paket> durch den Namen ersetzen (mehrere mit Leerzeichen). Suche: apt search. Datei: sudo apt install ./file.deb",
 "Korvaa <paketti> nimellä (useat välilyönnein). Haku: apt search. Tiedosto: sudo apt install ./file.deb",
 "Ganti <paket> dengan nama (beberapa dipisah spasi). Cari: apt search. Berkas: sudo apt install ./file.deb",
 "<पैकेज> की जगह नाम लिखें (कई हों तो स्पेस से)। खोज: apt search। फ़ाइल: sudo apt install ./file.deb",
 "<패키지>를 이름으로 바꾸세요(여러 개는 공백으로 구분). 검색: apt search. 파일: sudo apt install ./file.deb",
 "<paket> yerine adı yazın (birden çoksa boşlukla). Arama: apt search. Dosya: sudo apt install ./file.deb",
 "<パッケージ> を名前に置き換えます（複数は空白区切り）。検索：apt search。ファイル：sudo apt install ./file.deb"),
}

_eh_reg_rows([(IMPORTANT_DETAILS[c][1], *t) for c, t in _DETAIL_TR.items()])
