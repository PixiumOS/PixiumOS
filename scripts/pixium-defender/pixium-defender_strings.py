"""Таблица переводов интерфейса (только данные, без логики).

Каждый ключ — кортеж строк в порядке LANGUAGES:
ru, uk, en, fr, es, pt, de, fi, id, zh_CN, hi, ko, tr, ja.
"""

TEXT = {
    # ── причины срабатывания ──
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
    # ── уровни угрозы и советы ──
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
    # ── кнопки, подтверждения и результаты действий ──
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
    # ── ошибки ──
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
    # ── подписи окна ──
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
