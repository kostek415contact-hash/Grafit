"""English texts of the interface. The key is the Polish text as written in the code."""

EN = {
    'przerwane':
        'stopped',
    'połączenie przerwało się w trakcie, spróbuj jeszcze raz':
        'the connection was cut off, try again',
    'Przerwij pobieranie':
        'Stop the download',
    'Pobieram model z Hugging Face: %d z %d MB (%d%%)':
        'Downloading the model from Hugging Face: %d of %d MB (%d%%)',
    'Modele GGUF':
        'GGUF models',
    'RAM wolne %.1f z %.1f GB, dysk wolne %.0f GB':
        'RAM free %.1f of %.1f GB, disk free %.0f GB',
    'Pamięć i dysk':
        'Memory and disk',
    'Nie znaleziono. Wskaż go w Ustawieniach.':
        'Not found. Set it in Settings.',
    'W ustawieniach jest zła ścieżka, a znaleziony to: %s':
        'The path in settings is wrong; found instead: %s',
    'Jest, ale się nie uruchamia: %s':
        'Present, but does not start: %s',
    'Brak. Pobierz w Centrum modeli.':
        'None. Download one in the Model hub.',
    'znaleziono: %d':
        'found: %d',
    'nvidia-smi nie odpowiada (model będzie liczony inaczej lub wolniej)':
        'nvidia-smi does not answer (the model will run differently or slower)',
    'nie udało się odczytać':
        'could not be read',
    'strona Git':
        'the Git page',
    'piaskownica dla pluginów i propów':
        'sandbox for plugins and props',
    'portfel haseł':
        'password wallet',
    'tokeny pluginów':
        'plugin tokens',
    'propy 3D':
        '3D props',
    'działa':
        'running',
    'wskaż folder w Ustawieniach':
        'set the folder in Settings',
    'obrazy':
        'images',
    'podgląd makiet UI':
        'UI mockup preview',
    'nagrywanie':
        'recording',
    'mikrofon':
        'microphone',
    'dyktowanie':
        'dictation',
    'model mowy':
        'speech model',
    'Ustawienia → Dyktowanie → Pobierz':
        'Settings → Dictation → Download',
    'otwórz raz projekt w Unity':
        'open the project in Unity once',
    'błędy z Unity':
        'errors from Unity',
    'Sprawdzenie programów':
        'Program check',
    'Wyniki testów':
        'Test results',
    'Błędy aplikacji':
        'Application errors',
    'Log llama-server (ostatnie linie)':
        'llama-server log (last lines)',
    'Testy':
        'Testing',
    'Sprawdź wszystko':
        'Check everything',
    'Otwórz projekt testowy':
        'Open the test project',
    'Folder ~/Grafit-test. Istniejący nie jest zmieniany.':
        'Folder ~/Grafit-test. An existing one is not changed.',
    'Zapisz raport błędu':
        'Save error report',
    'Jeden plik z logami i wersjami, bez czatów, haseł i tokenów.':
        'One file with logs and versions, without chats, passwords or tokens.',
    'Co poszło nie tak? (opcjonalnie)':
        'What went wrong? (optional)',
    'Nie działa':
        'Fails',
    'Działa':
        'Works',
    'Brak pliku docs/testy.md.':
        'docs/testy.md is missing.',
    'Zrobione: %d z %d':
        'Done: %d of %d',
    'Kopiuj':
        'Copy',
    'Wstaw do czatu':
        'Put in chat',
    'Nie zapisano raportu: %s':
        'Report not saved: %s',
    'Raport zapisany: %s':
        'Report saved: %s',
    'Nie utworzono projektu testowego: %s':
        'Test project not created: %s',
    'Otwarty projekt testowy: %s':
        'Test project opened: %s',
    'Przycisk <b>Plan</b>: model najpierw pisze plan i niczego nie zmienia. Pracę zaczyna po Twoim kliknięciu.':
        'The <b>Plan</b> button: the model first writes a plan and changes nothing. It starts work after you click.',
    '<b>Ustawienia → Punkty przywracania</b> cofa pliki do stanu sprzed wybranego polecenia.':
        '<b>Settings → Restore points</b> puts files back as they were before a chosen request.',
    'Terminal i dyktowanie':
        'Terminal and dictation',
    '<b>Terminal</b> działa w folderze projektu. Model nie ma do niego dostępu.':
        'The <b>Terminal</b> runs in the project folder. The model has no access to it.',
    'Dyktowanie: otwórz <b>Ustawienia → Dyktowanie</b>, doinstaluj to, czego brakuje, potem klikaj mikrofon przy polu czatu.':
        'Dictation: open <b>Settings → Dictation</b>, install what is missing, then use the microphone by the chat box.',
    'Język i nowości':
        'Language and news',
    'Język zmienisz w <b>Ustawienia → Wygląd</b> (po ponownym uruchomieniu). <b>Ustawienia → Co nowego</b> pokazuje zmiany.':
        "Change the language in <b>Settings → Appearance</b> (after a restart). <b>Settings → What's new</b> lists the changes.",
    'Święta':
        'Christmas',
    'Las':
        'Forest',
    'Śliwka':
        'Plum',
    'Czarny':
        'Black',
    'Własny':
        'Custom',
    ' w ':
        ' in ',
    'Pluginy':
        'Plugins',
    'Obrazy':
        'Images',
    'Kodowanie':
        'Coding',
    'raz':
        'time',
    '\n**Ostrzeżenia:**\n':
        '\n**Warnings:**\n',
    '\nBez internetu. Nie mogą zmieniać plików projektu.':
        '\nNo internet. They cannot change project files.',
    '\n… (jeszcze %s)':
        '\n… (%s more)',
    '\n… i %d więcej':
        '\n… and %d more',
    '     ● na dysku':
        '     ● on disk',
    '  Brak projektów':
        '  No projects',
    '  Szukaj':
        '  Search',
    '  Wybierz projekt':
        '  Choose project',
    '  ·  otwarty':
        '  ·  open',
    '  ·  wymaga konta':
        '  ·  needs an account',
    ' % kontekstu':
        ' % of context',
    ' (nadpisze istniejący, kopia w .grafit)':
        ' (will overwrite, copy in .grafit)',
    ' Kopia: %s':
        ' Copy: %s',
    ' Pominięte: %s':
        ' Skipped: %s',
    ' Sceny, prefaby, .meta, .asset i ProjectSettings są zablokowane przed zmianami.':
        ' Scenes, prefabs, .meta, .asset and ProjectSettings are blocked from changes.',
    ' Wygląda na brak pamięci: zmniejsz kontekst lub limit VRAM albo zamknij inne programy na GPU.':
        ' Looks like not enough memory: lower the context or VRAM limit, or close other programs on the GPU.',
    ' Zadziałają po ponownym wczytaniu.':
        ' They apply after reloading.',
    ' · %d części':
        ' · %d parts',
    ' · %d z %d warstw na GPU':
        ' · %d of %d layers on GPU',
    ' · karta się grzeje':
        ' · the card is getting hot',
    '! błąd':
        '! error',
    '# Roadmap – {name}\n\n## Teraz\n- [ ] (opisz bieżące zadanie)\n\n## Następne\n\n## Zrobione\n':
        '# Roadmap – {name}\n\n## Now\n- [ ] (describe the current task)\n\n## Next\n\n## Done\n',
    '# Zasady projektu\n\nModel czyta ten plik jako pierwszy. Uzupełnij go.\n\n## O projekcie\n- Projekt: {name} ({kind})\n\n## Zasady pracy\n- Czytaj ROADMAP.md, żeby wiedzieć, na jakim etapie jest projekt.\n- Zanim przeczytasz cały plik, sprawdź jego symbole w API_SUMMARY.md (narzędzie api_summary).\n- Rób małe, punktowe zmiany.\n- Po skończonym zadaniu zaktualizuj ROADMAP.md.\n':
        '# Project rules\n\nThe model reads this file first. Fill it in.\n\n## About the project\n- Project: {name} ({kind})\n\n## Working rules\n- Read ROADMAP.md to know the current stage of the project.\n- Before reading a whole file, check its symbols in API_SUMMARY.md (the api_summary tool).\n- Make small, targeted changes.\n- After finishing a task, update ROADMAP.md.\n',
    '### Serwery MCP (narzędzia dla modelu): %d':
        '### MCP servers (tools for the model): %d',
    '%.1f z %.1f GB':
        '%.1f of %.1f GB',
    '%.1fk znaków':
        '%.1fk characters',
    '%.2f GiB (na dysku)':
        '%.2f GiB (on disk)',
    '%d dni':
        '%d days',
    '%d dni temu':
        '%d days ago',
    '%d mies. temu':
        '%d months ago',
    '%d na dysku':
        '%d on disk',
    '%d plików':
        '%d files',
    '%d pozycji':
        '%d items',
    '%d rdzeni':
        '%d cores',
    '%d tokenów odpowiedzi':
        '%d answer tokens',
    '%d trafień':
        '%d hits',
    '%d warstw':
        '%d layers',
    '%d wierszy logu':
        '%d log lines',
    '%d wyników':
        '%d results',
    '%d wątków CPU':
        '%d CPU threads',
    '%s\n%s · BRAK GPU (tylko CPU)':
        '%s\n%s · NO GPU (CPU only)',
    '%s\nnie uruchamia się':
        '%s\ndoes not start',
    '%s modele%s':
        '%s models%s',
    '%s nieudane (kod %d), wyjście przekazane modelowi':
        '%s failed (code %d), output passed to the model',
    '%s tokenów':
        '%s tokens',
    '%s · zmienione pliki: %d':
        '%s · changed files: %d',
    '%s%d tokenów%s':
        '%s%d tokens%s',
    '(bez gałęzi)':
        '(no branch)',
    '(błąd w argumentach: %s)':
        '(error in arguments: %s)',
    '(plik binarny)':
        '(binary file)',
    '**Nie udało się pobrać zawartości:** %s':
        '**Could not get the content:** %s',
    '**Projekt PCB nadal ma błędy:**\n':
        '**The PCB design still has errors:**\n',
    '**W Grafit ten plugin nic nie doda.**':
        '**This plugin adds nothing in Grafit.**',
    '*Czytam, co zawiera plugin…*':
        '*Reading what the plugin contains…*',
    '*Grafit pomija: %s.*':
        '*Grafit skips: %s.*',
    '*Po instalacji są wyłączone. Włączasz je na tej stronie.*':
        '*Off after installation. You turn them on on this page.*',
    '+  Dodaj folder':
        '+  Add folder',
    '+ jeszcze %d':
        '+ %d more',
    ', agenci: %d':
        ', agents: %d',
    ', hooki':
        ', hooks',
    ', serwery MCP: %d':
        ', MCP servers: %d',
    '- narzędzie %s: %s':
        '- tool %s: %s',
    '0,5 GB':
        '0.5 GB',
    '1 dzień temu':
        '1 day ago',
    '<b>@</b> dodaje plik z projektu, <b>/</b> pokazuje komendy z pluginów.':
        '<b>@</b> adds a file from the project, <b>/</b> shows plugin commands.',
    '<b>Cofnij zmiany w pliku</b> zostawia kopię w <code>.grafit/backups/git</code>.':
        '<b>Discard changes in file</b> keeps a copy in <code>.grafit/backups/git</code>.',
    '<div align="right"><a class="step" href="msg:%d">✎ edytuj</a></div>':
        '<div align="right"><a class="step" href="msg:%d">✎ edit</a></div>',
    '<div class="note">[odpowiedź przerwana]</div>':
        '<div class="note">[answer interrupted]</div>',
    '<div class="row">%s &nbsp;<span style="color:%s">+%d</span> <span style="color:%s">−%d</span> <span class="dim">·</span> %s <span class="dim">·</span> <a href="edit:%s">w panelu</a></div>':
        '<div class="row">%s &nbsp;<span style="color:%s">+%d</span> <span style="color:%s">−%d</span> <span class="dim">·</span> %s <span class="dim">·</span> <a href="edit:%s">in panel</a></div>',
    '<div class="row"><a class="step" href="regen:">↻ odpowiedz jeszcze raz</a></div>':
        '<div class="row"><a class="step" href="regen:">↻ answer again</a></div>',
    '<div class="row">── starsza część streszczona dla modelu · <a href="open:summary:%d">%s</a> · <a href="uncompact">cofnij</a> ──</div>':
        '<div class="row">── older part summarised for the model · <a href="open:summary:%d">%s</a> · <a href="uncompact">undo</a> ──</div>',
    '<p>Brak listy zmian.</p>':
        '<p>No list of changes.</p>',
    '<własny szablon>':
        '<own template>',
    'Adapter LoRA':
        'LoRA adapter',
    'Adres API':
        'API address',
    'Adres musi zaczynać się od https:// (lub http:// w sieci domowej).':
        'The address must start with https:// (or http:// in a home network).',
    'Adres, na którym nasłuchuje serwer. 127.0.0.1 oznacza tylko ten komputer.':
        'Address the server listens on. 127.0.0.1 means this computer only.',
    'Agenci (pomocnicy, którzy tylko czytają projekt)':
        'Agents (helpers that only read the project)',
    'Agent i połączenia':
        'Agent and connections',
    'Akcent':
        'Accent',
    'Aktualizacja %s czeka w Ustawienia → Aktualizacje.':
        'Update %s is waiting in Settings → Updates.',
    'Aktualizacje':
        'Updates',
    'Aktualizuj':
        'Update',
    'Anuluj':
        'Cancel',
    'Anuluj edycję':
        'Cancel editing',
    'Aplikacja':
        'Application',
    'Auto-dopasowanie (--fit)':
        'Auto fit (--fit)',
    'Automatyczna hibernacja':
        'Automatic hibernation',
    'Automatycznie':
        'Automatic',
    'Automatycznie (limit VRAM)':
        'Automatic (VRAM limit)',
    'Baza ':
        'Base ',
    'Bez buforów obliczeniowych (zwykle ok. 1 GiB więcej).':
        'Without compute buffers (usually about 1 GiB more).',
    'Bez mmap':
        'No mmap',
    'Blender generuje %s…':
        'Blender is generating %s…',
    'Blender z Flatpaka: bez sieci, ale ma dostęp do Twoich plików. Przeczytaj skrypt.':
        'Blender from Flatpak: no network, but it has access to your files. Read the script.',
    'Brak odczytu (nvidia-smi).':
        'No reading (nvidia-smi).',
    'Brak opisu (%s).':
        'No description (%s).',
    'Brak piaskownicy, więc programy lokalne są wyłączone. Zainstaluj: sudo dnf install bubblewrap':
        'No sandbox, so local programs are off. Install: sudo dnf install bubblewrap',
    'Brak pliku ROADMAP.md.':
        'No ROADMAP.md file.',
    'Brak plików modelu GGUF':
        'No GGUF model files',
    'Brak podglądu':
        'No preview',
    'Brak pomiarów.':
        'No measurements.',
    'Brak programów albo brak odczytu (nvidia-smi).':
        'No programs or no reading (nvidia-smi).',
    'Brak zmian od ostatniego commita.':
        'No changes since the last commit.',
    'Brakuje: ':
        'Missing: ',
    'Budżet rozumowania':
        'Reasoning budget',
    'Błąd':
        'Error',
    'Błąd pomiaru: %s':
        'Measurement error: %s',
    'Błąd w grze (tryb Play)? Kliknij <b>Błędy z gry</b> pod polem czatu.':
        'An error in the game (Play mode)? Click <b>Game errors</b> under the chat box.',
    'Błąd: ':
        'Error: ',
    'Błędy z gry':
        'Game errors',
    'Błędy z gry (%d) przekazane modelowi':
        'Game errors (%d) passed to the model',
    'Błędy z gry (%d):\n%s':
        'Game errors (%d):\n%s',
    'Cache KV':
        'KV cache',
    'Cache się nie zapisał (%s), po wybudzeniu kontekst policzy się od nowa.':
        'Cache was not saved (%s), after waking the context will be recomputed.',
    'Cache zapisany (%s).':
        'Cache saved (%s).',
    'Centrum modeli':
        'Model hub',
    'Co dzieje się, gdy czat robi się długi.':
        'What happens when a chat gets long.',
    'Co ma być na obrazie?':
        'What should be in the picture?',
    'Co nowego':
        "What's new",
    'Co nowego w Grafit':
        "What's new in Grafit",
    'Co robimy w projekcie %s?':
        'What are we doing in project %s?',
    'Cofnij':
        'Undo',
    'Cofnij całe zadanie':
        'Undo the whole task',
    'Cofnij zmiany w pliku':
        'Discard changes in file',
    'Cofnięto %s.%s':
        'Discarded %s.%s',
    'Cofnięto częściowo, pominięte (zmienione później): %s':
        'Partly undone, skipped (changed later): %s',
    'Cofnięto zadanie (%d zmian).':
        'Task undone (%d changes).',
    'Cofnięto zmianę w %s.':
        'Change in %s undone.',
    'ComfyUI nie działa. Uruchomię je przy pierwszym generowaniu.':
        'ComfyUI is not running. I will start it at the first generation.',
    'ComfyUI nie zwróciło obrazu':
        'ComfyUI returned no image',
    'ComfyUI odrzuciło workflow: ':
        'ComfyUI rejected the workflow: ',
    'ComfyUI się nie uruchomiło: ':
        'ComfyUI did not start: ',
    'Ctrl+Enter wyślij · Ctrl+N nowy czat · Ctrl+F szukaj w czatach · Ctrl+. stop':
        'Ctrl+Enter send · Ctrl+N new chat · Ctrl+F search chats · Ctrl+. stop',
    'Ctrl+R odpowiedz jeszcze raz · Ctrl+Shift+A zatwierdź zmianę · Ctrl+Shift+R odrzuć zmianę · F1 instrukcja':
        'Ctrl+R answer again · Ctrl+Shift+A approve change · Ctrl+Shift+R reject change · F1 manual',
    'Czat':
        'Chat',
    'Czat zapisany: %s':
        'Chat saved: %s',
    'Czaty pojawią się tutaj, gdy będą działać.':
        'Chats will appear here once they run.',
    'Czego unikać':
        'What to avoid',
    'Czeka na Twoją decyzję: zmiana w prawym panelu':
        'Waiting for your decision: change in the right panel',
    'Czeka na Twoją decyzję: zmiana w prawym panelu.':
        'Waiting for your decision: change in the right panel.',
    'Czekam na załadowanie modelu…':
        'Waiting for the model to load…',
    'Czy model może szukać i czytać strony.':
        'Whether the model may search and read pages.',
    'Czytam katalog %s…':
        'Reading catalogue %s…',
    'Czytam listę plików…':
        'Reading the file list…',
    'Czytam listę z Hugging Face…':
        'Reading the list from Hugging Face…',
    'Czytam opis modelu…':
        'Reading the model description…',
    'Czytane pliki, wyszukiwania i pluginy. Strzałka zwija i rozwija.':
        'Files read, searches and plugins. The arrow folds and unfolds.',
    'Czytanie promptu':
        'Prompt reading',
    'Data':
        'Date',
    'Dekodowanie spekulatywne':
        'Speculative decoding',
    'Diagnostyka':
        'Diagnostics',
    'Dla modeli MoE (np. A3B): tyle warstw ma „ekspertów” liczonych na procesorze i w RAM. Zwiększ, gdy brakuje VRAM.':
        'For MoE models (e.g. A3B): this many layers have their "experts" computed on the processor and in RAM. Increase when VRAM is short.',
    'Dodaj do ulubionych':
        'Add to favourites',
    'Dodaj inny katalog z GitHuba':
        'Add another catalogue from GitHub',
    'Dodaj katalog':
        'Add catalogue',
    'Dodaj skrypt':
        'Add script',
    'Dodatkowe argumenty':
        'Extra arguments',
    'Dodać do projektu skrypt edytora Unity, który z FBX robi prefaby?\n':
        'Add a Unity editor script to the project that makes prefabs from FBX?\n',
    'Dokumenty projektu':
        'Project documents',
    'Dokładność':
        'Precision',
    'Dokładność pamięci podręcznej rozmowy (klucze). q8_0 zajmuje mniej więcej połowę f16, q4_0 około ćwierć, ale może lekko pogorszyć odpowiedzi.':
        'Precision of the chat cache (keys). q8_0 takes about half of f16, q4_0 about a quarter, but may slightly worsen answers.',
    'Dokładność pamięci podręcznej rozmowy (wartości). Działa jak typ K; zwykle ustawia się oba tak samo.':
        'Precision of the chat cache (values). Works like type K; both are usually set the same.',
    'Domyślne':
        'Default',
    'Dopisywane na końcu komendy llama-server, dla opcji, których tu nie ma.':
        'Appended to the llama-server command, for options not listed here.',
    'Dostęp do internetu':
        'Web access',
    'Dostęp modelu do sieci.':
        "The model's access to the web.",
    'Dostępna aktualizacja %s: Ustawienia → Aktualizacje.':
        'Update %s available: Settings → Updates.',
    'Dostępna wersja %s.':
        'Version %s is available.',
    'Dostępne %.1f GiB':
        '%.1f GiB available',
    'Dowolny (0,1 GB)':
        'Any (0.1 GB)',
    'Dozwolone domeny':
        'Allowed domains',
    'Dużo umiejętności wydłuża prompt. Mały model może się w nich gubić, wyłącz nieużywane.':
        'Many skills make the prompt longer. A small model may get lost in them, turn off unused ones.',
    'Dwie kolumny':
        'Two columns',
    'Dyktowanie':
        'Dictation',
    'Dyktowanie działa na Twoim komputerze przez whisper.cpp. Nagranie nie wychodzi do internetu i jest kasowane po zamianie na tekst.':
        'Dictation runs on your computer with whisper.cpp. The recording does not go to the internet and is deleted after it becomes text.',
    'Dyktowanie: %s':
        'Dictation: %s',
    'Dyktuj (kliknij, mów, kliknij jeszcze raz)':
        'Dictate (click, speak, click again)',
    'Dysk i sieć':
        'Disk and network',
    'Dysk z modelami: %.0f z %.0f GB wolne':
        'Disk with models: %.0f of %.0f GB free',
    'Działają teraz':
        'Working now',
    'Działanie':
        'Behaviour',
    'Dzieli obliczenia między dwie lub więcej kart. Przy jednej karcie nie ma znaczenia.':
        'Splits computing between two or more cards. No effect with one card.',
    'Dzień dobry, od czego zaczynamy?':
        'Good morning, where do we start?',
    'Długa odpowiedź, czekająca zgoda, gotowy obraz.':
        'A long answer, a pending approval, a finished image.',
    'ERC schematów i DRC płytek z projektu (KiCad 8 lub nowszy)':
        'ERC of schematics and DRC of boards in the project (KiCad 8 or newer)',
    'Edytujesz wiadomość. Wysłanie zastąpi ją i wszystko po niej. Zmiany w plikach zostają.':
        'You are editing a message. Sending replaces it and everything after it. File changes stay.',
    'Folder ComfyUI':
        'ComfyUI folder',
    'Folder powstanie po pierwszym obrazie: %s':
        'The folder appears after the first picture: %s',
    'Folder projektu':
        'Project folder',
    'Folder: %s. To Twój terminal, model nie ma do niego dostępu.':
        'Folder: %s. This is your terminal, the model has no access to it.',
    'Foldery pomijane przy szukaniu':
        'Folders skipped when searching',
    'Gdy wszystkie się zamkną.':
        'When all of them are closed.',
    'Generowanie':
        'Generation',
    'Generowanie… %d tokenów, %.0f s':
        'Generating… %d tokens, %.0f s',
    'Generuj':
        'Generate',
    'Generuję obraz (ziarno %d)…':
        'Generating picture (seed %d)…',
    'Gotowe.':
        'Done.',
    'Gotowe. Kliknij wpis, żeby go wybrać (zaznaczono pierwszy z GPU).':
        'Done. Click an entry to choose it (the first with GPU is selected).',
    'Gotowe. Model: %s. Kliknij mikrofon przy polu czatu.':
        'Ready. Model: %s. Click the microphone by the chat box.',
    'Gotowy':
        'Ready',
    'Gotowy zestaw kolorów albo własny.':
        'A ready colour set or your own.',
    'Grafit %.2f · model %.2f · inne %.2f GiB':
        'Grafit %.2f · model %.2f · other %.2f GiB',
    'Hibernacja: zapisuję cache…':
        'Hibernation: saving the cache…',
    'Hibernacje':
        'Hibernations',
    'Hibernuj':
        'Hibernate',
    'Hibernuj / wybudź':
        'Hibernate / wake',
    'Hibernuj przy ich starcie':
        'Hibernate when they start',
    'Hooki (%d): uruchamiają się same podczas pracy modelu':
        'Hooks (%d): they run by themselves while the model works',
    'Hooki pluginów…':
        'Plugin hooks…',
    'Hooki to programy z repozytorium. Włączaj, gdy je znasz.':
        'Hooks are programs from the repository. Turn on when you know them.',
    'Ile MiB VRAM zostawić wolne przy auto-dopasowaniu.':
        'How many MiB of VRAM to leave free with auto fit.',
    'Ile RAM (MiB) serwer może przeznaczyć na zapamiętane prompty. 0 wyłącza.':
        'How much RAM (MiB) the server may use for remembered prompts. 0 turns it off.',
    'Ile pamięci karty może zająć model. Resztę zostawiasz dla innych programów, np. Unity.':
        'How much card memory the model may take. The rest stays for other programs, e.g. Unity.',
    'Ile punktów zapisu rozmowy serwer trzyma, żeby nie liczyć jej od początku.':
        'How many chat checkpoints the server keeps, so it does not recompute from the start.',
    'Ile rozmów serwer obsłuży naraz. Kontekst dzieli się między sloty, więc dla jednej osoby zostaw automatycznie.':
        'How many chats the server handles at once. Context is split between slots, so for one person leave it automatic.',
    'Ile tekstu (rozmowy i plików) model widzi naraz, w tokenach. Większy kontekst zajmuje więcej pamięci. „Auto” bierze wartość z modelu.':
        'How much text (chat and files) the model sees at once, in tokens. A larger context takes more memory. "Auto" takes the value from the model.',
    'Ile tokenów model może poświęcić na myślenie przed odpowiedzią. 0 wyłącza myślenie.':
        'How many tokens the model may spend thinking before the answer. 0 turns thinking off.',
    'Ile tokenów promptu serwer przyjmuje w jednej porcji. Większa porcja czyta szybciej, ale potrzebuje więcej pamięci.':
        'How many prompt tokens the server takes in one portion. A larger portion reads faster but needs more memory.',
    'Ile warstw modelu liczy karta graficzna. Więcej znaczy szybciej, dopóki mieści się w VRAM. „Auto” zostawia decyzję llama-server.':
        'How many model layers the graphics card computes. More is faster while it fits in VRAM. "Auto" leaves it to llama-server.',
    'Ile wątków procesora liczy model. Zwykle najlepsza jest liczba rdzeni.':
        'How many processor threads compute the model. Usually the number of cores is best.',
    'Informacje o wersji':
        'Release notes',
    'Inny katalog: właściciel/repozytorium':
        'Other catalogue: owner/repository',
    'Instaluję…':
        'Installing…',
    'Instrukcja':
        'Manual',
    'Internet dla modelu (o każde wejście pyta, chyba że ustawisz inaczej)':
        'Web for the model (asks every time unless you set otherwise)',
    'Internet: pobieram…':
        'Web: fetching…',
    'Jak bardzo losowe są odpowiedzi. 0,1–0,4 daje przewidywalny kod, około 1 bardziej pomysłowe, ale częściej błędne teksty.':
        'How random the answers are. 0.1–0.4 gives predictable code, around 1 more inventive but more often wrong text.',
    'Jak mocno karty i ramki odcinają się od tła.':
        'How strongly cards and frames stand out from the background.',
    'Jak wczytać plik modelu. Mmap startuje szybciej, Mlock trzyma model w RAM i nie pozwala go zrzucić na dysk.':
        'How to load the model file. Mmap starts faster, Mlock keeps the model in RAM and does not let it be swapped to disk.',
    'Jesteś na gałęzi %s.':
        'You are on branch %s.',
    'Jeszcze bez wyniku.':
        'No result yet.',
    'Jeszcze nic nie ma w %s':
        'Nothing in %s yet',
    'Kara za obecność':
        'Presence penalty',
    'Kara za powtórzenia':
        'Repeat penalty',
    'Karta graficzna':
        'Graphics card',
    'Karta graficzna, hibernacja, pomiar profilu i statystyki.':
        'Graphics card, hibernation, profile benchmark and statistics.',
    'Każde zadanie, w którym model zmienił pliki, ma tu punkt. Przywrócenie cofa pliki do stanu sprzed tego zadania. Obecny stan też zostaje zapisany.':
        'Every task in which the model changed files has a point here. Restoring returns files to the state before that task. The current state is saved too.',
    'KiCad nie skończył w 3 minuty: %s':
        'KiCad did not finish in 3 minutes: %s',
    'KiCad sprawdza projekt…':
        'KiCad is checking the project…',
    'KiCad znalazł problemy (%s). Przekazać je modelowi?':
        'KiCad found problems (%s). Pass them to the model?',
    'Kliknij <b>Wybierz model</b> przy polu czatu i wybierz model z listy. Wczyta się sam.':
        'Click <b>Choose model</b> by the chat box and pick a model from the list. It loads by itself.',
    'Klucz API':
        'API key',
    'Kod':
        'Code',
    'Kod się zmienił. Sprawdzić?\n':
        'The code changed. Check it?\n',
    'Kolor liter i ikon.':
        'Colour of letters and icons.',
    'Kolor okna. Jasne tło daje jasny motyw.':
        'Window colour. A light background gives a light theme.',
    'Komendy (wpisujesz w czacie)':
        'Commands (you type them in chat)',
    'Komendy „/nazwa” i umiejętności dla modelu. Instaluj tylko od autorów, którym ufasz; serwery MCP i hooki działają dopiero po włączeniu na stronie pluginu.':
        '"/name" commands and skills for the model. Install only from authors you trust; MCP servers and hooks run only after you turn them on on the plugin page.',
    'Komendy: %s':
        'Commands: %s',
    'Kompakcja':
        'Compaction',
    'Komunikat budżetu':
        'Budget message',
    'Kontekst':
        'Context',
    'Kontekst (tokeny)':
        'Context (tokens)',
    'Kontekst jest pełny. Zacznij nową sesję albo zwiększ kontekst w Ustawieniach. (%s)':
        'The context is full. Start a new session or increase the context in Settings. (%s)',
    'Kontrast':
        'Contrast',
    'Kontynuuj':
        'Continue',
    'Kopia zapasowa':
        'Backup',
    'Kopia zawiera ustawienia, profile modeli i czaty. Tokenów, kluczy i zgód na programy pluginów w niej nie ma. Pliki są w %s':
        'The backup holds settings, model profiles and chats. Tokens, keys and permissions for plugin programs are not in it. Files are in %s',
    'Kopiuj nazwę':
        'Copy name',
    'Krok suwaka limitów':
        'Limit slider step',
    'Kroki':
        'Steps',
    'Kroki pracy':
        'Work steps',
    'Kroki: więcej to dokładniej i wolniej. CFG: jak mocno trzymać się opisu. Ziarno: ta sama liczba daje ten sam obraz.':
        'Steps: more is more precise and slower. CFG: how strictly to follow the description. Seed: the same number gives the same picture.',
    'Krótki test na załadowanym modelu: ok. 500 tokenów promptu i 128 tokenów odpowiedzi.':
        'A short test on the loaded model: about 500 prompt tokens and 128 answer tokens.',
    'LOSOWOŚĆ':
        'RANDOMNESS',
    'Limit %d kroków agenta. Napisz „kontynuuj”, żeby pracować dalej.':
        'Limit of %d agent steps. Write "continue" to keep working.',
    'Limit RAM (ostrzeżenie)':
        'RAM limit (warning)',
    'Limit VRAM dla modelu':
        'VRAM limit for the model',
    'Lista':
        'List',
    'Lista zmian nie jest dostępna.':
        'The list of changes is not available.',
    'Logi':
        'Logs',
    'Logi llama-server':
        'llama-server logs',
    'Lokalny':
        'Local',
    'Losowe':
        'Random',
    'Ma projektor wizji (mmproj)':
        'Has a vision projector (mmproj)',
    'Makieta zapisana. Podgląd wymaga: ':
        'Mockup saved. The preview needs: ',
    'Maks.':
        'Max',
    'Maks. liczba tokenów':
        'Max tokens',
    'Masz najnowszą wersję.':
        'You have the latest version.',
    'Mała nakładka douczająca model. Puste pole: bez niej.':
        'A small add-on that tunes the model. Empty: none.',
    'Miejsce na dysku':
        'Disk space',
    'Mierzę…':
        'Measuring…',
    'Minimalny kontekst dla --fit':
        'Minimum context for --fit',
    'Minuty generowania':
        'Minutes of generating',
    'Miło Cię widzieć':
        'Good to see you',
    'Mniejsza porcja liczona naraz na karcie. Zmniejsz, gdy brakuje VRAM przy starcie.':
        'A smaller portion computed at once on the card. Lower it when VRAM is short at start.',
    'Model 5 razy podał błędne argumenty narzędzia. Zatrzymano.':
        'The model gave wrong tool arguments 5 times. Stopped.',
    'Model czeka na zgodę na dostęp do internetu.':
        'The model is waiting for permission to access the web.',
    'Model czeka na zgodę na użycie narzędzia pluginu.':
        'The model is waiting for permission to use a plugin tool.',
    'Model czyta i zmienia pliki tylko w tym folderze.':
        'The model reads and changes files only in this folder.',
    'Model i pliki są na tym komputerze':
        'The model and files are on this computer',
    'Model lokalny.':
        'Local model.',
    'Model losuje tylko spośród słów, które razem mają tyle prawdopodobieństwa. 0,95 odcina najdziwniejsze, 1 niczego nie odcina.':
        'The model picks only from words that together have this much probability. 0.95 cuts the strangest, 1 cuts nothing.',
    'Model może go przeczytać (tylko odczyt), np. błędy kompilacji.':
        'The model can read it (read only), e.g. compile errors.',
    'Model może potrzebować ok. %.0f GB RAM, a limit to %.0f GB (limit RAM to ostrzeżenie, nie da się go wymusić).':
        'The model may need about %.0f GB of RAM, the limit is %.0f GB (the RAM limit is a warning, it cannot be enforced).',
    'Model obrazów':
        'Image model',
    'Model prosi o dostęp do internetu (%s).\n%s':
        'The model asks for web access (%s).\n%s',
    'Model sieciowy':
        'Network model',
    'Model sieciowy: czat i czytane pliki idą na zewnętrzny serwer.':
        'Network model: the chat and files read go to an external server.',
    'Model uśpiony, pamięć zwolniona. ':
        'Model asleep, memory freed. ',
    'Model wybiera tylko spośród tylu najbardziej prawdopodobnych słów. Mniej znaczy ostrożniej.':
        'The model picks only from this many most likely words. Fewer means more careful.',
    'Model zwalnia VRAM dla programu.':
        'The model frees VRAM for the program.',
    'Modele pobierzesz w <b>Centrum modeli</b>. Koło zębate przy modelu otwiera jego ustawienia i profile.':
        'Download models in the <b>Model hub</b>. The gear next to a model opens its settings and profiles.',
    'Motyw':
        'Theme',
    'Motyw, kolory i widok czatu.':
        'Theme, colours and chat view.',
    'Myślenie':
        'Thinking',
    'Myśli…':
        'Thinking…',
    'Mówię po angielsku':
        'I speak English',
    'Mówię po polsku':
        'I speak Polish',
    'NA TYM KOMPUTERZE':
        'ON THIS COMPUTER',
    'Na pewno? Kliknij jeszcze raz':
        'Are you sure? Click again',
    'Na topie':
        'Trending',
    'Na tym komputerze':
        'On this computer',
    'Najdłuższa pojedyncza odpowiedź. „Maks.” nie ogranicza. Uciętą odpowiedź dokończysz przyciskiem „Kontynuuj”.':
        'The longest single answer. "Max" does not limit. Finish a cut answer with "Continue".',
    'Najnowsze':
        'Newest',
    'Najpierw opisz obraz.':
        'Describe the picture first.',
    'Najpierw otwórz projekt.':
        'Open a project first.',
    'Najpierw uruchom model i poczekaj, aż skończy pracę.':
        'Start the model first and wait until it finishes.',
    'Napisz, co zmienić w planie, i wyślij. Tryb planu jest nadal włączony.':
        'Write what to change in the plan and send. Plan mode is still on.',
    'Narzędzia':
        'Tools',
    'Narzędzia włączone: %d z %d, zajmują ok. %d tokenów kontekstu':
        'Tools on: %d of %d, about %d context tokens',
    'Narzędzia: czytanie, szukanie i zmiany plików w projekcie':
        'Tools: reading, searching and changing files in the project',
    'Narzędzie pluginu: %s…':
        'Plugin tool: %s…',
    'Nazwa modelu':
        'Model name',
    'Nazwa profilu':
        'Profile name',
    'Nazwy plików po przecinku, jak na liście obok.':
        'File names separated by commas, as on the list.',
    'Nazwy po przecinku. Model ich nie przeszukuje, więc odpowiada szybciej.':
        'Names separated by commas. The model does not search them, so it answers faster.',
    'Nic nie pasuje.':
        'Nothing matches.',
    'Nic nie znaleziono.':
        'Nothing found.',
    'Nie':
        'No',
    'Nie cofnięto: %s':
        'Not discarded: %s',
    'Nie dodano %s: %s':
        'Not added %s: %s',
    'Nie dodano obrazu: %s':
        'Image not added: %s',
    'Nie dodano skryptu: %s':
        'Script not added: %s',
    'Nie jest folderem: %s':
        'Not a folder: %s',
    'Nie ma jeszcze czego streszczać albo model nie jest uruchomiony.':
        'Nothing to summarise yet or the model is not running.',
    'Nie ma jeszcze projektów. Kliknij „+ Dodaj folder”.':
        'No projects yet. Click "+ Add folder".',
    'Nie masz jeszcze modeli GGUF. Pobierz któryś w zakładce „Odkrywaj”.':
        'You have no GGUF models yet. Download one in the "Discover" tab.',
    'Nie masz jeszcze pluginów z centrum. Zajrzyj do „Odkrywaj”.':
        'You have no plugins from the hub yet. Look in "Discover".',
    'Nie można nagrywać: %s':
        'Cannot record: %s',
    'Nie można wygenerować propa: %s':
        'Cannot generate the prop: %s',
    'Nie odczytałem VRAM (nvidia-smi). Zostawiam 1024 MiB zapasu, limit VRAM nie działa.':
        'Could not read VRAM (nvidia-smi). Keeping 1024 MiB spare, the VRAM limit does not work.',
    'Nie pobrano: %s':
        'Not pulled: %s',
    'Nie przełączono: %s':
        'Not switched: %s',
    'Nie przywrócono: %s':
        'Not restored: %s',
    'Nie pytaj ponownie w tym czacie':
        'Do not ask again in this chat',
    'Nie udało się pobrać listy modeli (czy ComfyUI działa?).':
        'Could not get the model list (is ComfyUI running?).',
    'Nie udało się pobrać listy: %s':
        'Could not get the list: %s',
    'Nie udało się połączyć z Hugging Face: %s':
        'Could not connect to Hugging Face: %s',
    'Nie udało się sprawdzić: ':
        'Could not check: ',
    'Nie udało się streścić: %s':
        'Could not summarise: %s',
    'Nie udało się uruchomić llama-server.':
        'Could not start llama-server.',
    'Nie udało się uśpić modelu, przerwano.':
        'Could not put the model to sleep, stopped.',
    'Nie udało się wczytać katalogu: %s. Spróbuj przyciskiem ↻.':
        'Could not load the catalogue: %s. Try the ↻ button.',
    'Nie udało się wyrenderować podglądu: %s':
        'Could not render the preview: %s',
    'Nie wygenerowano: %s':
        'Not generated: %s',
    'Nie wysłano: %s':
        'Not pushed: %s',
    'Nie zainstalowano: ':
        'Not installed: ',
    'Nie zaktualizowano API_SUMMARY.md: %s':
        'API_SUMMARY.md not updated: %s',
    'Nie zapisano czatu: %s':
        'Chat not saved: %s',
    'Nie zapisano kopii: %s':
        'Backup not saved: %s',
    'Nie zapisano punktu przywracania: %s':
        'Restore point not saved: %s',
    'Nie zapisano zadania: %s':
        'Task not saved: %s',
    'Nie zapisano: %s':
        'Not saved: %s',
    'Nie znaleziono Blendera. Zainstaluj go albo wskaż plik.':
        'Blender not found. Install it or point to the file.',
    'Nie znaleziono ComfyUI. Wskaż folder w Ustawienia → Narzędzia.':
        'ComfyUI not found. Set the folder in Settings → Tools.',
    'Nie znaleziono llama-server. Ustawienia → Aplikacja → Wykryj automatycznie.':
        'llama-server not found. Settings → Application → Detect automatically.',
    'Nie znaleziono llama-server. Wskaż plik w Ustawieniach.':
        'llama-server not found. Set the file in Settings.',
    'Nie znaleziono llama-server. Zbuduj go albo wskaż plik ręcznie.':
        'llama-server not found. Build it or point to the file.',
    'Nie znaleziono modeli GGUF.':
        'No GGUF models found.',
    'Nie znaleziono pliku modelu. Wskaż go w Ustawieniach.':
        'Model file not found. Set it in Settings.',
    'Notatki, plan i opis kodu, które model czyta i uzupełnia.':
        'Notes, plan and code description the model reads and fills in.',
    'Nowa sesja':
        'New session',
    'Nowa wersja Grafit':
        'New Grafit version',
    'Nowy czat':
        'New chat',
    'Nowy profil (kopia bieżącego)':
        'New profile (copy of the current one)',
    'Nowy profil i ustawienia…':
        'New profile and settings…',
    'Nowy projekt':
        'New project',
    'Nowy prompt':
        'New prompt',
    'Numer portu serwera. Zmień, gdy inny program go zajmuje.':
        'Server port number. Change when another program uses it.',
    'O ile przeskakują suwaki limitów.':
        'Step of the limit sliders.',
    'Obecnie mało pamięci VRAM jest wolnej (%.1f GiB). ':
        'Little VRAM is free right now (%.1f GiB). ',
    'Obraz gotowy.':
        'Picture ready.',
    'Obraz i tekst':
        'Image and text',
    'Obserwowane programy':
        'Watched programs',
    'Obsługuje narzędzia':
        'Supports tools',
    'Odczyt %s · zapis %s':
        'Read %s · write %s',
    'Odczytuję…':
        'Reading…',
    'Odkrywaj':
        'Discover',
    'Odmów':
        'Refuse',
    'Odpowiadam jeszcze raz. Zmiany w plikach z poprzedniej próby zostały.':
        'Answering again. File changes from the previous attempt stayed.',
    'Odpowiedzi':
        'Answers',
    'Odpowiedź':
        'Answer',
    'Odpowiedź gotowa.':
        'Answer ready.',
    'Odpowiedź tok/s':
        'Answer tok/s',
    'Odpowiedź ucięta limitem. Możesz kliknąć „Kontynuuj”.':
        'Answer cut by the limit. You can click "Continue".',
    'Odrzuca słowa dużo mniej prawdopodobne od najlepszego. Pomaga przy wyższej temperaturze.':
        'Drops words much less likely than the best one. Helps at higher temperature.',
    'Odrzuć':
        'Reject',
    'Ogólne':
        'General',
    'Okno kontekstu':
        'Context window',
    'Opcjonalny model zgodny z API OpenAI.':
        'An optional model compatible with the OpenAI API.',
    'Opisz obraz (najlepiej po angielsku)':
        'Describe the picture (best in English)',
    'Ostatnie':
        'Recent',
    'Ostatnie obrazy':
        'Recent pictures',
    'Ostatnie zapytania':
        'Recent requests',
    'Ostatnio wybrany: ':
        'Last chosen: ',
    'Otworzyć stronę:\n%s':
        'Open the page:\n%s',
    'Otwórz folder':
        'Open folder',
    'Otwórz folder projektu':
        'Open a project folder',
    'Otwórz plik':
        'Open file',
    'Otwórz projekt':
        'Open a project',
    'Otwórz w przeglądarce':
        'Open in browser',
    'Otwórz źródło w przeglądarce':
        'Open the source in the browser',
    'Ołówek nad listą czatów (lub dwuklik) zmienia nazwę. <b>Zapisz czat</b> tworzy plik w Dokumentach.':
        'The pencil above the chat list (or double click) renames. <b>Save chat</b> makes a file in Documents.',
    'PAMIĘĆ':
        'MEMORY',
    'POWTÓRZENIA I DŁUGOŚĆ':
        'REPETITION AND LENGTH',
    'Pamięć':
        'Memory',
    'Pamięć GPU':
        'GPU memory',
    'Pauza':
        'Pause',
    'Pełna ścieżka albo nazwa z PATH.':
        'Full path or a name from PATH.',
    'Pierwsze kroki':
        'First steps',
    'Pierwszy token':
        'First token',
    'Pisze odpowiedź…':
        'Writing the answer…',
    'Plan zatwierdzony':
        'Plan approved',
    'Plik llama-server':
        'llama-server file',
    'Plik logu':
        'Log file',
    'Plik projektora wizji':
        'Vision projector file',
    'Plik zmienił się od czasu zatwierdzenia, nie można bezpiecznie cofnąć.':
        'The file changed since the approval, it cannot be safely undone.',
    'Plik „oczu” modelu. Puste pole: Grafit szuka go obok modelu.':
        'The model\'s "eyes" file. Empty: Grafit looks for it next to the model.',
    'Pliki i obrazy możesz przeciągnąć albo wkleić (Ctrl+V).':
        'You can drag or paste (Ctrl+V) files and images.',
    'Plików chronionych (sceny, prefaby i ustawienia Unity, folder .git) model nie zmieni.':
        'The model will not change protected files (Unity scenes, prefabs and settings, the .git folder).',
    'Plugin chce użyć narzędzia „%s” (serwer %s).\n%s':
        'A plugin wants to use the tool "%s" (server %s).\n%s',
    'Plugin zatrzymał to polecenie: %s':
        'A plugin stopped this command: %s',
    'Po %d próbach %s nadal nie przechodzą.\n%s':
        'After %d attempts %s still does not pass.\n%s',
    'Po przecinku.':
        'Comma separated.',
    'Po zmianie skryptu przełącz się na Unity. Grafit odczyta błędy kompilacji i zapyta, czy je przekazać.':
        'After changing a script switch to Unity. Grafit reads compile errors and asks whether to pass them on.',
    'Pobieram %s: %.1f z %.1f GB':
        'Downloading %s: %.1f of %.1f GB',
    'Pobieram %s…':
        'Downloading %s…',
    'Pobieram i instaluję. Po instalacji Grafit uruchomi się ponownie.':
        'Downloading and installing. Grafit restarts after installation.',
    'Pobieram model z Hugging Face…':
        'Downloading the model from Hugging Face…',
    'Pobieram…':
        'Pulling…',
    'Pobieranie %s\nWysyłanie %s':
        'Download %s\nUpload %s',
    'Pobierz':
        'Pull',
    'Pobierz i zainstaluj':
        'Download and install',
    'Pobierz i zainstaluj (poprosi o hasło)':
        'Download and install (will ask for a password)',
    'Pobierz listę narzędzi':
        'Get the tool list',
    'Pobierz model mowy (ok. 500 MB)':
        'Download the speech model (about 500 MB)',
    'Pobrania':
        'Downloads',
    'Pobrano %s. Jest na liście „Wybierz model”.':
        'Downloaded %s. It is on the "Choose model" list.',
    'Pobrano, ale nie zainstalowano (%s). Wpisz w terminalu i uruchom Grafit ponownie:\n%s':
        'Downloaded but not installed (%s). Type in a terminal and restart Grafit:\n%s',
    'Poczekaj, aż model skończy pracę, albo kliknij Stop.':
        'Wait until the model finishes, or click Stop.',
    'Poczekaj, aż model skończy pracę.':
        'Wait until the model finishes.',
    'Pod swoją wiadomością: <b>edytuj</b>. Pod odpowiedzią: <b>odpowiedz jeszcze raz</b>. Zmiany w plikach z poprzedniej próby zostają; cofniesz je w panelu z prawej.':
        'Under your message: <b>edit</b>. Under the answer: <b>answer again</b>. File changes from the previous attempt stay; undo them in the right panel.',
    'Podaj katalog jako właściciel/repozytorium.':
        'Give the catalogue as owner/repository.',
    'Podgląd komendy serwera':
        'Server command preview',
    'Podgląd: %s':
        'Preview: %s',
    'Podglądy':
        'Previews',
    'Podział między GPU i RAM dobierze llama-server przy starcie. ':
        'llama-server will split between GPU and RAM at start. ',
    'Pokazuj całe myślenie':
        'Show all thinking',
    'Pokazuję 60 z %d. Zawęź wyszukiwanie.':
        'Showing 60 of %d. Narrow the search.',
    'Pokaż':
        'Show',
    'Pokaż Grafit':
        'Show Grafit',
    'Pokaż błędy z trybu Play (Editor.log) i przekaż je modelowi':
        'Show Play mode errors (Editor.log) and pass them to the model',
    'Pokaż ustawienia serwera (dla zaawansowanych)':
        'Show server settings (advanced)',
    'Pokaż wszystko':
        'Show all',
    'Polecane':
        'Recommended',
    'Polecane (Unsloth)':
        'Recommended (Unsloth)',
    'Polecenie builda':
        'Build command',
    'Polecenie testów':
        'Test command',
    'Polubienia':
        'Likes',
    'Pomiar profilu':
        'Profile benchmark',
    'Pominięte: ':
        'Skipped: ',
    'Pomiń':
        'Skip',
    'Pomocnik %s pracuje…':
        'Helper %s is working…',
    'Pomocnik %s: %s':
        'Helper %s: %s',
    'Poniżej tego kontekstu auto-dopasowanie nie zejdzie.':
        'Auto fit will not go below this context.',
    'Popraw':
        'Revise',
    'Popraw problemy z KiCada:\n':
        'Fix the problems reported by KiCad:\n',
    'Popularne':
        'Popular',
    'Powiadomienia systemowe':
        'System notifications',
    'Praca modelu':
        "The model's work",
    'Preferencje całej aplikacji.':
        'Preferences of the whole app.',
    'Procesor':
        'Processor',
    'Profil':
        'Profile',
    'Profil %d':
        'Profile %d',
    'Profil tego modelu':
        "This model's profile",
    'Programy na karcie':
        'Programs on the card',
    'Programy na karcie, hibernacja, pomiar profilu i statystyki':
        'Programs on the card, hibernation, profile benchmark and statistics',
    'Programy tego pluginu':
        'Programs of this plugin',
    'Programy z pluginu (serwery MCP, hooki) działają dopiero, gdy włączysz je na jego stronie. To obcy kod, więc włączaj tylko od zaufanych autorów.':
        'Plugin programs (MCP servers, hooks) run only after you turn them on on the plugin page. It is foreign code, so turn on only for authors you trust.',
    'Programy, z których korzysta Grafit.':
        'Programs Grafit uses.',
    'Projekt':
        'Project',
    'Projekt: %s':
        'Project: %s',
    'Projekty':
        'Projects',
    'Prompt systemowy':
        'System prompt',
    'Prop 3D':
        '3D prop',
    'Prop gotowy: %s\n%s':
        'Prop ready: %s\n%s',
    'Przed przywróceniem: ':
        'Before restoring: ',
    'Przeglądaj':
        'Browse',
    'Przekaż modelowi':
        'Pass to the model',
    'Przekaż wynik modelowi':
        'Pass the output to the model',
    'Przerwano generowanie propa.':
        'Prop generation stopped.',
    'Przerwano. Możesz kliknąć „Kontynuuj”.':
        'Stopped. You can click "Continue".',
    'Przerwano. „Pobierz” dokończy od tego samego miejsca.':
        'Stopped. "Download" will finish from the same place.',
    'Przerwano: %s':
        'Stopped: %s',
    'Przerwij':
        'Stop',
    'Przerywam…':
        'Stopping…',
    'Przetwarzam prompt…':
        'Processing the prompt…',
    'Przez internet tylko https: klucz i kod nie mogą iść otwartym tekstem.':
        'Over the internet only https: the key and code cannot go in plain text.',
    'Przełącz gałąź':
        'Switch branch',
    'Przełącz się na Unity, żeby skompilował. Grafit czyta Editor.log.':
        'Switch to Unity so it compiles. Grafit is reading Editor.log.',
    'Przełącznik „Lokalny / Sieciowy” pojawi się przy polu czatu. W trybie sieciowym treść czatu i czytane pliki są wysyłane na ten serwer. Klucz zapisuje się w pliku konfiguracji (dostęp tylko dla Twojego konta), bez szyfrowania.':
        'The "Local / Network" switch appears by the chat box. In network mode the chat and files read are sent to that server. The key is stored in the settings file (access only for your account), unencrypted.',
    'Przy „Pytaj o zmiany” każda zmiana czeka na Twoją zgodę. Obejrzyj ją w panelu z prawej.':
        'With "Ask about changes" every change waits for your approval. Look at it in the right panel.',
    'Przyciski, przełączniki i odnośniki.':
        'Buttons, switches and links.',
    'Przywrócono plików: %d.%s':
        'Files restored: %d.%s',
    'Przywrócono ustawienia i %d brakujących czatów. Uruchom Grafit ponownie.':
        'Restored settings and %d missing chats. Restart Grafit.',
    'Przywrócono zapamiętane ustawienia modelu.':
        'Remembered model settings restored.',
    'Przywróć pliki sprzed tego zadania':
        'Restore files from before this task',
    'Przywróć wartość domyślną':
        'Restore the default value',
    'Przywróć zaznaczoną':
        'Restore selected',
    'Próbuj dalej':
        'Keep trying',
    'Próg automatycznej':
        'Automatic threshold',
    'Punkty kontrolne kontekstu':
        'Context checkpoints',
    'Punkty przywracania':
        'Restore points',
    'Puste pole: DuckDuckGo.':
        'Empty: DuckDuckGo.',
    'Puste pole: wykryj automatycznie.':
        'Empty: detect automatically.',
    'Puste pole: ~/ComfyUI.':
        'Empty: ~/ComfyUI.',
    'Pytaj o każde zapytanie':
        'Ask about every request',
    'Później':
        'Later',
    'Późno, a Ty z pomysłem?':
        'Late, and you have an idea?',
    'RAM na cache, MiB':
        'RAM for cache, MiB',
    'Renderuję podgląd…':
        'Rendering the preview…',
    'Resetuj wszystko':
        'Reset all',
    'Roadmapa':
        'Roadmap',
    'Roadmapa, zmiany i podglądy':
        'Roadmap, changes and previews',
    'Rozmiar':
        'Size',
    'Rozmiar mikropartii':
        'Micro-batch size',
    'Rozmiar partii':
        'Batch size',
    'Rozumiem':
        'Got it',
    'Równoległość tensorowa':
        'Tensor parallelism',
    'Ręcznie':
        'Manual',
    'Ręcznie: sam ustawiasz warstwy na karcie. Automatycznie: podajesz limit VRAM, a llama-server sam dzieli model między kartę i RAM.':
        'Manual: you set the layers on the card. Automatic: you give a VRAM limit and llama-server splits the model between card and RAM.',
    'SZYBKOŚĆ':
        'SPEED',
    'Serwer MCP „%s”':
        'MCP server "%s"',
    'Serwer MCP „%s” nie działa: %s':
        'MCP server "%s" does not work: %s',
    'Serwer zakończył działanie (kod %s). Sprawdź logi.':
        'The server stopped (code %s). Check the logs.',
    'Sesja':
        'Session',
    'Sieciowy':
        'Network',
    'Skrypt zapisany, ale nie znaleziono Blendera: Ustawienia → Narzędzia.':
        'Script saved, but Blender not found: Settings → Tools.',
    'Skróty':
        'Shortcuts',
    'Sloty równoległe':
        'Parallel slots',
    'Sprawdzaj przy starcie (instalacja zawsze po kliknięciu)':
        'Check at start (installing always after a click)',
    'Sprawdzam %d plików…':
        'Checking %d files…',
    'Sprawdzam…':
        'Checking…',
    'Sprawdzanie zmian':
        'Checking changes',
    'Sprawdź aktualizacje':
        'Check for updates',
    'Sprawdź tekst i wyślij.':
        'Check the text and send.',
    'Sprawdź w KiCad':
        'Check in KiCad',
    'Sprawdź zmiany od nowa':
        'Check changes again',
    'Sprzęt i model na tym komputerze.':
        'Hardware and model on this computer.',
    'Starsza część czatu jest zastępowana dla modelu streszczeniem. Na ekranie i na dysku zostaje całość.':
        'The older part of the chat is replaced by a summary for the model. The whole chat stays on screen and on disk.',
    'Starsza część czatu streszczona.':
        'Older part of the chat summarised.',
    'Statystyki':
        'Statistics',
    'Stała instrukcja dla modelu, wysyłana przed każdą rozmową. Im krótsza, tym więcej miejsca zostaje na kod.':
        'A fixed instruction for the model, sent before every chat. The shorter it is, the more room is left for code.',
    'Streszczam starszą część czatu…':
        'Summarising the older part of the chat…',
    'Streść':
        'Summarise',
    'Szablon z modelu (--jinja)':
        "Model's template (--jinja)",
    'Szukaj':
        'Search',
    'Szukaj modeli na Hugging Face (Enter)':
        'Search models on Hugging Face (Enter)',
    'Szukaj modeli na tym komputerze':
        'Search models on this computer',
    'Szukaj pluginu, np. unity, review, commit':
        'Search plugins, e.g. unity, review, commit',
    'Szukaj w czatach':
        'Search chats',
    'Szukaj w czatach…':
        'Search chats…',
    'Szybsza i oszczędniejsza metoda uwagi. Zwykle zostaw „on”.':
        'A faster, leaner attention method. Usually leave "on".',
    'Ta sama liczba przy tych samych ustawieniach daje powtarzalne odpowiedzi. „Losowe” za każdym razem inne.':
        'The same number with the same settings gives repeatable answers. "Random" gives different ones each time.',
    'Ta sesja ma przerwaną odpowiedź. Kliknij „Kontynuuj”.':
        'This session has an interrupted answer. Click "Continue".',
    'Ta zmiana jest z wcześniejszego uruchomienia; różnicę widać w czacie.':
        'This change is from an earlier run; the difference is visible in the chat.',
    'Tabele wyszukiwania':
        'Lookup tables',
    'Tak Grafit uruchomi llama-server z tymi ustawieniami.':
        'This is how Grafit will start llama-server with these settings.',
    'Tak samo: dopiero po Twojej zgodzie.':
        'The same: only after your consent.',
    'Tak, użyj sieciowego':
        'Yes, use the network one',
    'Tekst':
        'Text',
    'Tekst w całej aplikacji.':
        'Text in the whole app.',
    'Tekst wstawiany, gdy skończy się budżet myślenia, żeby model przeszedł do odpowiedzi.':
        'Text inserted when the thinking budget ends, so the model moves to the answer.',
    'Temperatura':
        'Temperature',
    'Ten folder nie jest jeszcze repozytorium Git.':
        'This folder is not a Git repository yet.',
    'Testy nieudane':
        'Tests failed',
    'Testy udane':
        'Tests passed',
    'To obcy kod. Włączaj tylko, gdy ufasz autorowi. Programy na komputerze działają w piaskownicy: nie widzą Twojego folderu domowego, projekt mogą tylko czytać.':
        'This is foreign code. Turn on only if you trust the author. Programs on the computer run in a sandbox: they do not see your home folder and can only read the project.',
    'Tokeny wygenerowane':
        'Tokens generated',
    'Tokeny, ostatnie %d dni':
        'Tokens, last %d days',
    'Tryb planu: model najpierw opisuje, co zrobi, i nie zmienia plików':
        'Plan mode: the model first says what it will do and changes no files',
    'Tu pojawi się obraz.':
        'The picture will appear here.',
    'Twoje projekty':
        'Your projects',
    'Twórz i aktualizuj CLAUDE.md, ROADMAP.md i API_SUMMARY.md':
        'Create and update CLAUDE.md, ROADMAP.md and API_SUMMARY.md',
    'Tylko dozwolone domeny (bez pytania)':
        'Allowed domains only (without asking)',
    'Tylko ostrzeżenie: Grafit uprzedzi, gdy model może potrzebować więcej RAM. Nie da się tego wymusić.':
        'Only a warning: Grafit tells you when the model may need more RAM. It cannot be enforced.',
    'Tylko ręcznie (przycisk „Streść”)':
        'Manually only ("Summarise" button)',
    'Typ cache KV: K':
        'KV cache type: K',
    'Typ cache KV: V':
        'KV cache type: V',
    'Tło':
        'Background',
    'UWAGA: brak piaskownicy (bwrap). Skrypt ma pełny dostęp do plików, przeczytaj go przed uruchomieniem.':
        'WARNING: no sandbox (bwrap). The script has full access to files, read it before running.',
    'Umiejętności (model sięga po nie sam)':
        'Skills (the model uses them by itself)',
    'Umiejętności: %s':
        'Skills: %s',
    'Unity zgłosił błędy kompilacji (%d):\n%s':
        'Unity reported compile errors (%d):\n%s',
    'Unity zgłosił błędy kompilacji.':
        'Unity reported compile errors.',
    'Uruchamia: %s (ma internet)':
        'Runs: %s (has internet)',
    'Uruchamiam ComfyUI…':
        'Starting ComfyUI…',
    'Uruchamiam: %s':
        'Running: %s',
    'Uruchamiane w folderze projektu, zawsze za Twoją zgodą.':
        'Run in the project folder, always with your consent.',
    'Uruchom / zatrzymaj model':
        'Start / stop the model',
    'Uruchom Grafit ponownie':
        'Restart Grafit',
    'Uruchom build':
        'Run build',
    'Uruchom hooki repozytorium':
        'Run repository hooks',
    'Uruchom ponownie':
        'Restart',
    'Uruchom ten model':
        'Run this model',
    'Uruchom testy':
        'Run tests',
    'Uruchomiono %s, usypiam model.':
        '%s started, putting the model to sleep.',
    'Ustawienia':
        'Settings',
    'Ustawienia domyślne':
        'Default settings',
    'Ustawienia i profile tego modelu':
        'Settings and profiles of this model',
    'Ustawienia modelu':
        'Model settings',
    'Ustawienia tego modelu':
        'Settings of this model',
    'Ustawienia wrócą same, nawet po usunięciu i ponownym dodaniu modelu.':
        'Settings come back by themselves, even after removing and adding the model again.',
    'Usunąć czat „%s” bezpowrotnie?':
        'Delete chat "%s" for good?',
    'Usuń':
        'Delete',
    'Usuń profil':
        'Delete profile',
    'Usuń ten czat':
        'Delete this chat',
    'Usuń z listy (pliki zostają na dysku)':
        'Remove from the list (files stay on disk)',
    'Usuń z ulubionych':
        'Remove from favourites',
    'Usypiam model, żeby zwolnić VRAM…':
        'Putting the model to sleep to free VRAM…',
    'Utworzono w projekcie: ':
        'Created in the project: ',
    'Utwórz repozytorium Git':
        'Create a Git repository',
    'Uzupełnij adres i nazwę modelu (Ustawienia → Model sieciowy).':
        'Fill in the model address and name (Settings → Network model).',
    'Uśpiony':
        'Asleep',
    'Uśpiony: ':
        'Asleep: ',
    'Używa szablonu rozmowy zapisanego w modelu. Potrzebne, żeby działały narzędzia (czytanie i zmiana plików).':
        'Uses the chat template stored in the model. Needed for tools (reading and changing files).',
    'Używany: %s':
        'In use: %s',
    'VRAM + RAM (wolniej)':
        'VRAM + RAM (slower)',
    'W ComfyUI nie ma modelu generującego obrazy. Pobierz SD 1.5 (ok. 2 GB):\n':
        'ComfyUI has no image model. Download SD 1.5 (about 2 GB):\n',
    'W Editor.log nie ma nowych błędów z gry.':
        'No new game errors in Editor.log.',
    'WSZYSTKIE MODELE':
        'ALL MODELS',
    'WYJŚCIE':
        'OUTPUT',
    'Wagi':
        'Weights',
    'Warstwy GPU':
        'GPU layers',
    'Warstwy MoE na CPU':
        'MoE layers on CPU',
    'Wczytaj katalog od nowa':
        'Reload the catalogue',
    'Wczytaj model':
        'Load model',
    'Wczytaj ponownie':
        'Reload',
    'Wczytuję model…':
        'Loading model…',
    'Wczytywanie':
        'Loading',
    'Wielkość liter':
        'Font size',
    'Wizja':
        'Vision',
    'Wizja włączona, ale nie ma pliku mmproj obok modelu.':
        'Vision is on, but there is no mmproj file next to the model.',
    'Więcej':
        'More',
    'Ustawienia → Kopia zapasowa. Zapisuje ustawienia, profile i czaty. Tokenów i kluczy w niej nie ma.':
        'Settings → Backup. Saves settings, profiles and chats. Tokens and keys are not in it.',
    'Wklej wynik ostatniego polecenia do pola czatu':
        'Paste the output of the last command into the chat box',
    'Wolne':
        'Free',
    'Wolne jest tylko %.1f GB VRAM, mniej niż limit %.1f GB. Zostawiam %d MiB zapasu.':
        'Only %.1f GB of VRAM is free, less than the %.1f GB limit. Keeping %d MiB spare.',
    'Wróć do czatu (Esc)':
        'Back to chat (Esc)',
    'Wróć do listy bez zapisywania (Esc)':
        'Back to the list without saving (Esc)',
    'Wskaż istniejący folder.':
        'Choose an existing folder.',
    'Wszyscy autorzy':
        'All authors',
    'Wszystkie (%d)':
        'All (%d)',
    'Wszystko do wszystkiego':
        'Any to any',
    'Wybierz model':
        'Choose model',
    'Wybierz model  ▾':
        'Choose model  ▾',
    'Wybierz model na dole pola wpisywania.':
        'Choose a model at the bottom of the input box.',
    'Wybierz plik modelu, żeby zobaczyć szacunek.':
        'Choose a model file to see the estimate.',
    'Wybierz projekt.':
        'Choose a project.',
    'Wybudzanie: wczytuję cache…':
        'Waking: loading the cache…',
    'Wybudzono bez cache: %s':
        'Awake without cache: %s',
    'Wybudzono, cache wczytany (%s).':
        'Awake, cache loaded (%s).',
    'Wybudź':
        'Wake',
    'Wybudź po zamknięciu':
        'Wake after they close',
    'Wyczyść':
        'Clear',
    'Wygenerować prop w Blenderze?\nskrypt: %s\nwynik: %s%s\n%s':
        'Generate the prop in Blender?\nscript: %s\nresult: %s%s\n%s',
    'Wygląd':
        'Appearance',
    'Wykonaj':
        'Carry out',
    'Wykonać ten plan?':
        'Carry out this plan?',
    'Wykresy na żywo: model, procesor, pamięć, karta, dysk i sieć':
        'Live charts: model, processor, memory, card, disk and network',
    'Wykryj automatycznie':
        'Detect automatically',
    'Wykryj sam':
        'Detect by itself',
    'Wykryte modele':
        'Found models',
    'Wykryto llama-server: %s (w Ustawieniach sprawdź, czy widzi GPU).':
        'llama-server detected: %s (check in Settings that it sees the GPU).',
    'Wykryto pętlę (to samo wywołanie 5 razy). Zatrzymano.':
        'A loop was detected (the same call 5 times). Stopped.',
    'Wykryto: %s · notatki: %s\nModel widzi tylko pliki w tym folderze.':
        'Detected: %s · notes: %s\nThe model sees only files in this folder.',
    'Wynik polecenia `%s`:\n```\n%s\n```\n':
        'Output of the command `%s`:\n```\n%s\n```\n',
    'Wyniki':
        'Results',
    'Wyniki (%d)':
        'Results (%d)',
    'Wyrenderować podgląd makiety %s?\nBrak piaskownicy (bwrap); JavaScript i treści z sieci są wyłączone.':
        'Render the preview of mockup %s?\nNo sandbox (bwrap); JavaScript and web content are turned off.',
    'Wysyła dane na %s':
        'Sends data to %s',
    'Wysyłam…':
        'Pushing…',
    'Wysyłać czat i treść czytanych plików na %s (model %s)?':
        'Send the chat and contents of files read to %s (model %s)?',
    'Wyszukać: „%s”':
        'Search for: "%s"',
    'Wysłano na serwer.':
        'Pushed to the server.',
    'Wyłączone':
        'Off',
    'Wyłączone: myślenie widać w czasie pracy, potem zwija się do jednego wiersza.':
        'Off: thinking is visible while working, then folds into one line.',
    'Wyłączony':
        'Off',
    'Wyślij':
        'Push',
    'Wyślij (Ctrl+Enter)':
        'Send (Ctrl+Enter)',
    'Wątki CPU':
        'CPU threads',
    'Własny SearXNG':
        'Own SearXNG',
    'Własny szablon czatu':
        'Own chat template',
    'Własny szablon rozmowy. Zmieniaj tylko, gdy szablon z modelu jest wadliwy.':
        "Own chat template. Change only when the model's template is broken.",
    'Własny workflow (opcjonalnie)':
        'Own workflow (optional)',
    'Włączony: model widzi jego komendy i umiejętności':
        'On: the model sees its commands and skills',
    'Z n-gramów (bez drugiego modelu)':
        'From n-grams (no second model)',
    'Z pamięci podręcznej':
        'From cache',
    'Z wizją (+%.1f GB)':
        'With vision (+%.1f GB)',
    'ZABLOKOWANE':
        'BLOCKED',
    'ZABLOKOWANE (plik chroniony)':
        'BLOCKED (protected file)',
    'Zadania':
        'Tasks',
    'Zadania z ROADMAP.md · %d/%d  ▾':
        'Tasks from ROADMAP.md · %d/%d  ▾',
    'Zainstalowana wersja: %s':
        'Installed version: %s',
    'Zainstalowane':
        'Installed',
    'Zainstalowano %s.':
        'Installed %s.',
    'Zainstalowano %s. Nowa wersja ruszy przy następnym uruchomieniu.':
        'Installed %s. The new version starts next time.',
    'Zainstalowano %s. Uruchamiam ponownie…':
        'Installed %s. Restarting…',
    'Zainstalowano %s. Uruchomić Grafit ponownie? Trwająca praca zostanie przerwana, a niewysłany tekst zniknie.':
        'Installed %s. Restart Grafit? Running work will be interrupted and unsent text will be lost.',
    'Zainstalowano: %s.':
        'Installed: %s.',
    'Zainstaluj':
        'Install',
    'Zainstaluj (ponownie)':
        'Install (again)',
    'Zainstaluj ponownie':
        'Install again',
    'Zajęte przez programy: %.2f z %.2f GiB':
        'Used by programs: %.2f of %.2f GiB',
    'Zakończ':
        'Quit',
    'Zamknij':
        'Close',
    'Zamknij (Esc)':
        'Close (Esc)',
    'Zamknięcie okna chowa Grafit, a model zostaje w pamięci.':
        'Closing the window hides Grafit and the model stays in memory.',
    'Zamykaj do zasobnika':
        'Close to tray',
    'Zapas VRAM, MiB':
        'Spare VRAM, MiB',
    'Zapisano %s':
        'Saved %s',
    'Zapisano commit: %s':
        'Commit saved: %s',
    'Zapisano ustawienia modelu.':
        'Model settings saved.',
    'Zapisano ustawienia.':
        'Settings saved.',
    'Zapisano.':
        'Saved.',
    'Zapisano: %s':
        'Saved: %s',
    'Zapisz':
        'Save',
    'Zapisz cache, zwolnij VRAM i RAM; wróć bez liczenia kontekstu od nowa':
        'Save the cache, free VRAM and RAM; come back without recomputing the context',
    'Zapisz czat':
        'Save chat',
    'Zapisz ten czat jako plik tekstowy (.md) w Dokumentach':
        'Save this chat as a text file (.md) in Documents',
    'Zapisz ustawienia':
        'Save settings',
    'Zapytaj o cokolwiek  (@ dodaje plik)':
        'Ask anything  (@ adds a file)',
    'Zapytania':
        'Requests',
    'Zapytania i adresy opuszczają komputer. Po skorzystaniu z sieci testy nigdy nie startują same; zmiany w plikach nadal działają według przełącznika „Zmiany”.':
        'Queries and addresses leave the computer. After the web was used, tests never start by themselves; file changes still follow the “Changes” switch.',
    'Zastąp starszą część czatu streszczeniem (dla modelu)':
        'Replace the older part of the chat with a summary (for the model)',
    'Zastąpić ustawienia? Kliknij jeszcze raz':
        'Replace settings? Click again',
    'Zatrzymany':
        'Stopped',
    'Zatrzymywanie…':
        'Stopping…',
    'Zatwierdź':
        'Approve',
    'Zawsze dla tej domeny':
        'Always for this domain',
    'Zawsze rozwinięte':
        'Always open',
    'Zawsze w tym czacie':
        'Always in this chat',
    'Zawsze wczytuj z tymi ustawieniami':
        'Always load with these settings',
    'Zawsze zwinięte':
        'Always folded',
    'Zaznacz kopię na liście.':
        'Select a backup on the list.',
    'Zaznacz punkt na liście.':
        'Select a point on the list.',
    'Zestaw ustawień tego modelu, np. „Kodowanie” i „Długi kontekst”. Model wczytuje się z profilem wybranym tutaj albo na liście modeli.':
        'A set of settings for this model, e.g. "Coding" and "Long context". The model loads with the profile chosen here or on the model list.',
    'Zezwól raz':
        'Allow once',
    'Zgaduje kolejne tokeny z tekstu, który już był. Przyspiesza przepisywanie kodu i nie wymaga drugiego modelu.':
        'Guesses the next tokens from text already seen. Speeds up rewriting code and needs no second model.',
    'Ziarno':
        'Seed',
    'Zmiana w pliku czeka na Twoją decyzję.':
        'A file change is waiting for your decision.',
    'Zmiany':
        'Changes',
    'Zmiany odrzucone':
        'Changes rejected',
    'Zmiany w plikach':
        'File changes',
    'Zmiany zatwierdzone':
        'Changes approved',
    'Zmierz profil':
        'Benchmark profile',
    'Zmierzone po ostatnim starcie':
        'Measured after the last start',
    'Zmień nazwę czatu (dwuklik)':
        'Rename chat (double click)',
    'Zmień nazwę profilu':
        'Rename profile',
    'Znaleziono %d plików GGUF (modele dzielone pokazane raz).':
        'Found %d GGUF files (split models shown once).',
    'Zniechęca do powtarzania tych samych słów. W kodzie zostaw wyłączone, bo kod się naturalnie powtarza.':
        'Discourages repeating the same words. Leave it off for code, because code repeats naturally.',
    'Zniechęca do wracania do słów, które już padły. Przydaje się, gdy model się zapętla.':
        'Discourages returning to words already used. Useful when the model loops.',
    'Zostaw':
        'Leave',
    'Zostań przy lokalnym':
        'Stay local',
    'Zrób kopię teraz':
        'Make a backup now',
    'Zużycie pamięci (szacunek)':
        'Memory use (estimate)',
    'Zwijaj długie':
        'Fold long ones',
    'Zwolnij z pamięci':
        'Unload',
    '[koniec, kod %d]\n':
        '[finished, code %d]\n',
    'adres %s':
        'address %s',
    'adres obrazka musi być https':
        'the picture address must be https',
    'adres serwera musi być https':
        'the server address must be https',
    'anulowano':
        'cancelled',
    'automatycznie':
        'automatically',
    'bez limitu':
        'no limit',
    'brak':
        'none',
    'brak (PROJECT.md / AGENTS.md / CLAUDE.md)':
        'none (PROJECT.md / AGENTS.md / CLAUDE.md)',
    'brak modelu obrazów. Pobierz SD 1.5:\n':
        'no image model. Download SD 1.5:\n',
    'brak numeru wersji w repozytorium':
        'no version number in the repository',
    'brak piaskownicy (bwrap). Zainstaluj: sudo dnf install bubblewrap':
        'no sandbox (bwrap). Install: sudo dnf install bubblewrap',
    'brak pkexec':
        'pkexec is missing',
    'brak połączenia (%s)':
        'no connection (%s)',
    'brak połączenia: %s':
        'no connection: %s',
    'brak prawa zapisu w %s':
        'no write permission in %s',
    'brak symboli':
        'no symbols',
    'brak trafień':
        'no hits',
    'brak wyników':
        'no results',
    'błąd':
        'error',
    'błąd %d':
        'error %d',
    'błąd argumentów':
        'argument error',
    'błąd narzędzia':
        'tool error',
    'błąd w ComfyUI: ':
        'ComfyUI error: ',
    'błąd: %s':
        'error: %s',
    'błędy: %d, ostrzeżenia: %d':
        'errors: %d, warnings: %d',
    'czat':
        'chat',
    'czeka na decyzję':
        'waiting for a decision',
    'czytam %s%s':
        'reading %s%s',
    'czytam log projektu':
        'reading the project log',
    'czytał':
        'read',
    'domena':
        'domain',
    'domena zabroniona':
        'forbidden domain',
    'domyślny':
        'default',
    'dzisiaj':
        'today',
    'edycja %s':
        'editing %s',
    'foldery':
        'folders',
    'folderów':
        'folders',
    'git nie odpowiada (limit %d s)':
        'git is not responding (limit %d s)',
    'git pull (tylko gdy da się bez scalania)':
        'git pull (only when possible without merging)',
    'git: błąd %d':
        'git: error %d',
    'hook %s: kod %d %s':
        'hook %s: code %d %s',
    'hook pluginu prosi o dokończenie':
        'a plugin hook asks to finish the work',
    'hooki':
        'hooks',
    'hooki pluginów':
        'plugin hooks',
    'jak mocno trzymać się opisu':
        'how strictly to follow the description',
    'kicad-cli nie zapisał raportu':
        'kicad-cli wrote no report',
    'komenda ':
        'command ',
    'komenda /%s':
        'command /%s',
    'komendy: %d, umiejętności: %d':
        'commands: %d, skills: %d',
    'kompilacja Unity':
        'Unity compilation',
    'kontekst %.1fk / %.1fk (%d%%)':
        'context %.1fk / %.1fk (%d%%)',
    'krok':
        'step',
    'kroki':
        'steps',
    'kroków':
        'steps',
    'kwadrat':
        'square',
    'lista %s':
        'listing %s',
    'lista zadań':
        'task list',
    'listował':
        'listed',
    'llama-server sam dobiera ustawienia tak, żeby model zmieścił się w pamięci.':
        'llama-server picks settings itself so the model fits in memory.',
    'losowe':
        'random',
    'maks. kontekst %dk':
        'max context %dk',
    'miejsc: %d':
        'places: %d',
    'mieści się w VRAM':
        'fits in VRAM',
    'model mowy (przycisk „Pobierz model” na tej stronie)':
        'a speech model ("Download the model" button on this page)',
    'model nie zwrócił streszczenia':
        'the model returned no summary',
    'model pomocniczy':
        'helper model',
    'nagranie jest puste, sprawdź mikrofon':
        'the recording is empty, check the microphone',
    'narzędzia: NIE':
        'tools: NO',
    'narzędzia: tak':
        'tools: yes',
    'nic nowego':
        'nothing new',
    'nie ma tu komend ani umiejętności (%s), Grafit tego nie obsługuje':
        'no commands or skills here (%s), Grafit does not support this',
    'nie podano hasła':
        'no password given',
    'nie udało się zapisać':
        'could not save',
    'nie znaleziono':
        'not found',
    'nie znaleziono ComfyUI (Ustawienia → Narzędzia)':
        'ComfyUI not found (Settings → Tools)',
    'nie znaleziono KiCada (kicad-cli). Zainstaluj: sudo dnf install kicad':
        'KiCad not found (kicad-cli). Install: sudo dnf install kicad',
    'nie znaleziono programu git (sudo dnf install git)':
        'git program not found (sudo dnf install git)',
    'notatki: ':
        'notes: ',
    'nowa gałąź + Enter':
        'new branch + Enter',
    'nowy':
        'new',
    'nowy plik %s':
        'new file %s',
    'np. npm run build, cargo build (puste = brak)':
        'e.g. npm run build, cargo build (empty = none)',
    'np. pytest -q, npm test, cargo test (puste = brak)':
        'e.g. pytest -q, npm test, cargo test (empty = none)',
    'np. ~/Projekty/moja-gra':
        'e.g. ~/Projects/my-game',
    'obciążenie %.2f':
        'load %.2f',
    'odmow':
        'refus',
    'odmowa':
        'refused',
    'odmów':
        'refus',
    'odmówiono':
        'refused',
    'odmówiono: tryb planu':
        'refused: plan mode',
    'odpowiedź jest zbyt duża':
        'the answer is too large',
    'odrzucono':
        'rejected',
    'opcjonalnie':
        'optional',
    'ostatnio %.1f tok/s (%s)':
        'last %.1f tok/s (%s)',
    'paczka RPM nie jest jeszcze zbudowana, sprawdź zakładkę Actions':
        'the RPM package is not built yet, check the Actions tab',
    'pionowy':
        'portrait',
    'plik':
        'file',
    'plik API z {prompt}, {negative}, {seed}':
        'API file with {prompt}, {negative}, {seed}',
    'plik aktualizacji jest zbyt duży':
        'the update file is too large',
    'plik jest uszkodzony (inna suma kontrolna); pobierz jeszcze raz':
        'the file is damaged (checksum differs); download again',
    'plik jest za duży':
        'the file is too large',
    'plik większy niż 8 MB':
        'file larger than 8 MB',
    'pliki':
        'files',
    'pliki Unity chronione':
        'Unity files protected',
    'plików':
        'files',
    'plugin jest za duży, żeby go bezpiecznie zainstalować':
        'the plugin is too large to install safely',
    'plugin ma zbyt wiele plików':
        'the plugin has too many files',
    'plugin: %s':
        'plugin: %s',
    'pobieranie przerwane; kliknij „Pobierz” jeszcze raz, żeby dokończyć':
        'download interrupted; click "Download" again to finish',
    'pobrano zmiany':
        'changes pulled',
    'pobrany plik nie jest paczką RPM':
        'the downloaded file is not an RPM package',
    'pobrany plik to nie model whisper.cpp':
        'the downloaded file is not a whisper.cpp model',
    'podaj repozytorium jako właściciel/nazwa':
        'give the repository as owner/name',
    'podejrzana ścieżka w archiwum: %s':
        'suspicious path in the archive: %s',
    'podejrzana ścieżka w katalogu: %s':
        'suspicious path in the catalogue: %s',
    'pokaż':
        'show',
    'polecenie i Enter (strzałki: poprzednie)':
        'command and Enter (arrows: previous)',
    'pomocnik %s':
        'helper %s',
    'pomocnik %s, użył narzędzi: %d':
        'helper %s, tools used: %d',
    'pomocnik nic nie odpowiedział':
        'the helper did not answer',
    'pomocnik nie skończył w %d krokach':
        'the helper did not finish in %d steps',
    'ponad rok temu':
        'over a year ago',
    'powtórzone wywołanie':
        'repeated call',
    'poziomy':
        'landscape',
    'program do nagrywania (sudo dnf install pipewire-utils)':
        'a recording program (sudo dnf install pipewire-utils)',
    'programy':
        'programs',
    'projektor wizji, nie wybieraj jako model':
        'vision projector, do not choose as a model',
    'projektu':
        'of the project',
    'przekroczono 30 minut':
        'more than 30 minutes passed',
    'przekroczył czas':
        'took too long',
    'przeniesiony':
        'moved',
    'przerwano':
        'interrupted',
    'pętla':
        'loop',
    'razy':
        'times',
    'sekundy':
        'seconds',
    'serwer %s':
        'server %s',
    'serwer nie odpowiada':
        'the server is not responding',
    'serwer nie odpowiedział':
        'the server did not answer',
    'serwer odmówił (model wymaga konta albo przyjęcia licencji)':
        'the server refused (the model needs an account or accepting a licence)',
    'serwer odpowiedział błędem %d':
        'the server answered with error %d',
    'serwer odrzucił dostęp (%d): sprawdź token':
        'the server refused access (%d): check the token',
    'serwer się zakończył':
        'the server ended',
    'serwer się zakończył (czy program „%s” jest zainstalowany?)':
        'the server ended (is the program "%s" installed?)',
    'serwer wysłał więcej danych, niż zapowiedział':
        'the server sent more data than announced',
    'skala do %.0f tok/s':
        'scale up to %.0f tok/s',
    'sprawdzam w KiCad (ERC/DRC)':
        'checking in KiCad (ERC/DRC)',
    'symbole %s':
        'symbols %s',
    'szukam w kodzie „%s”':
        'searching the code for "%s"',
    'szukam „%s”%s':
        'searching "%s"%s',
    'szukał':
        'searched',
    'ta sama liczba = ten sam obraz':
        'same number = same picture',
    'ta wersja KiCada nie umie sprawdzać z linii poleceń (potrzebny KiCad 8+)':
        'this KiCad version cannot check from the command line (KiCad 8+ needed)',
    'tego źródła nie umiem pobrać':
        'I cannot download this source',
    'testy':
        'tests',
    'to katalog git, zaktualizuj przez „git pull”':
        'this is a git folder, update with "git pull"',
    'to nie jest kopia Grafit':
        'this is not a Grafit backup',
    'to nie jest plik':
        'this is not a file',
    'to nie jest workflow w formacie API (w ComfyUI: Export (API))':
        'this is not a workflow in API format (in ComfyUI: Export (API))',
    'to repozytorium nie jest katalogiem pluginów':
        'this repository is not a plugin catalogue',
    'tok/s teraz':
        'tok/s now',
    'tok/s, ostatnia odpowiedź':
        'tok/s, last answer',
    'ukryj':
        'hide',
    'usunięty':
        'deleted',
    'uszkodzona kopia':
        'damaged backup',
    'uszkodzony punkt przywracania':
        'damaged restore point',
    'w archiwum nie ma aplikacji Grafit':
        'the archive has no Grafit app',
    'w projekcie nie ma pliku .kicad_sch ani .kicad_pcb':
        'the project has no .kicad_sch or .kicad_pcb file',
    'w repozytorium nie ma jeszcze plików aplikacji':
        'the repository has no app files yet',
    'wczytano':
        'loaded',
    'wersja %s':
        'version %s',
    'whisper: błąd %d':
        'whisper: error %d',
    'wiersz':
        'line',
    'wiersze':
        'lines',
    'wiersze %d–%d z %d':
        'lines %d–%d of %d',
    'wierszy':
        'lines',
    'więcej = dokładniej i wolniej':
        'more = more precise and slower',
    'wpisz opis commita':
        'enter a commit description',
    'wysłano':
        'pushed',
    'za dużo zapytań, spróbuj za chwilę':
        'too many requests, try again in a moment',
    'za duży':
        'too large',
    'za duży na ten komputer':
        'too large for this computer',
    'za mało miejsca na dysku: trzeba %.1f GB, wolne %.1f GB':
        'not enough disk space: %.1f GB needed, %.1f GB free',
    'zablokował plugin':
        'blocked by a plugin',
    'zajęte %.0f%%':
        '%.0f%% used',
    'zapisano':
        'saved',
    'zapisany w portfelu systemowym':
        'stored in the system wallet',
    'zapisywany w pliku ustawień bez szyfrowania, brak secret-tool':
        'stored unencrypted in the settings file, secret-tool missing',
    'zapisze się w portfelu systemowym':
        'will be stored in the system wallet',
    'zatwierdzono':
        'approved',
    'zaznacz przynajmniej jeden plik':
        'select at least one file',
    'zmieniał':
        'changed',
    'zmieniony':
        'modified',
    'zwykły folder':
        'plain folder',
    'zła nazwa gałęzi':
        'bad branch name',
    'zła nazwa repozytorium':
        'bad repository name',
    'zły adres repozytorium':
        'bad repository address',
    'zły numer wersji':
        'bad version number',
    'zły punkt przywracania':
        'bad restore point',
    'Ładowanie modelu…':
        'Loading model…',
    'Ładowanie: ':
        'Loading: ',
    'Łączę z serwerem MCP (pierwszy raz może potrwać)…':
        'Connecting to the MCP server (the first time may take a while)…',
    'Łączę z serwerem…':
        'Connecting to the server…',
    'Źródło: github.com/%s (gałąź main)':
        'Source: github.com/%s (main branch)',
    'Żaden model nie jest wczytany':
        'No model is loaded',
    'Żeby dodać plik do czatu, najpierw otwórz projekt.':
        'To add a file to the chat, open a project first.',
    'Żeby model mógł czytać i zmieniać pliki, kliknij <b>Wybierz projekt</b>. Poza ten folder nie wyjdzie.':
        'To let the model read and change files, click <b>Choose project</b>. It will not go outside that folder.',
    'Żeby wkleić obraz, najpierw otwórz projekt.':
        'To paste an image, open a project first.',
    '•••••• (wpisz nową wartość, żeby zmienić)':
        '•••••• (type a new value to change)',
    '… reszta w panelu':
        '… rest in the panel',
    '‹  Wróć do listy':
        '‹  Back to the list',
    '‹  Wróć do moich modeli':
        '‹  Back to my models',
    '↶ cofnięto':
        '↶ undone',
    '⏳ oczekuje':
        '⏳ waiting',
    '■ nagrywam':
        '■ recording',
    '▶  Uruchom':
        '▶  Run',
    '◆ plugin (skill) %s':
        '◆ plugin (skill) %s',
    '● Na żywo':
        '● Live',
    '● Wstrzymany':
        '● Paused',
    '☆  ULUBIONE':
        '☆  FAVOURITES',
    '⚙ Praca: %s':
        '⚙ Work: %s',
    '✎ Zmiany: %s':
        '✎ Changes: %s',
    '✓ %s: OK (%s)':
        '✓ %s: OK (%s)',
    '✓ Jest':
        '✓ Installed',
    '✓ Podgląd makiety gotowy':
        '✓ Mockup preview ready',
    '✓ Prop zapisany: %s':
        '✓ Prop saved: %s',
    '✓ Unity skompilował bez błędów':
        '✓ Unity compiled without errors',
    '✓ zastosowano':
        '✓ applied',
    '✗ %s: błąd (kod %d)':
        '✗ %s: error (code %d)',
    '✗ Blender: błąd (kod %d)':
        '✗ Blender: error (code %d)',
    '✗ PCB: %d błędów w projekcie':
        '✗ PCB: %d errors in the design',
    '✗ Unity nie skompilował projektu. Zajrzyj do konsoli Unity.':
        '✗ Unity did not compile the project. Look at the Unity console.',
    '✗ Unity: błędy kompilacji: %d':
        '✗ Unity: compile errors: %d',
    '✗ odrzucono':
        '✗ rejected',
    '✻ Myślenie (%d znaków)':
        '✻ Thinking (%d characters)',
    '✻ Myśli teraz…':
        '✻ Thinking now…',
    'Pozwala wysłać modelowi obraz (przeciągnij go na czat). Wymaga pliku mmproj i zajmuje dodatkowo VRAM.':
        'Lets you send an image to the model (drag it onto the chat). Needs an mmproj file and uses extra VRAM.',
    'Sam opisuj commity':
        'Describe commits for me',
    'Gdy opis na stronie Git jest pusty, Grafit wpisze nazwy zmienionych plików.':
        'When the description on the Git page is empty, Grafit writes the names of the changed files.',
    'Utwórz gałąź i przejdź na nią':
        'Create the branch and switch to it',
    'Druga gałąź: do scalenia albo usunięcia':
        'The other branch: to merge or delete',
    'Scal tutaj':
        'Merge here',
    'Dołącz zmiany z wybranej gałęzi do bieżącej':
        'Bring the changes of the chosen branch into the current one',
    'Usuń wybraną gałąź (tylko już scaloną)':
        'Delete the chosen branch (only if already merged)',
    'Niezapisane zmiany przeszły razem z Tobą; zapisz commit, żeby zostały na tej gałęzi.':
        'Uncommitted changes came with you; commit them so they stay on this branch.',
    'Dołączono zmiany z gałęzi %s.':
        'Merged the changes from branch %s.',
    'Na pewno?':
        'Sure?',
    'Usunięto gałąź %s.':
        'Deleted branch %s.',
    'Nie scalono: %s':
        'Not merged: %s',
    'Nie usunięto: %s':
        'Not deleted: %s',
    'Zmiany: %s':
        'Changes: %s',
    ' i jeszcze %d':
        ' and %d more',
    'obie gałęzie zmieniły to samo miejsce, scalenie przerwane':
        'both branches changed the same place, merge cancelled',
    'To nie jest model czatu. Obrazy rysuje osobny program ComfyUI własnym modelem (plik z folderu models/checkpoints), więc wybór modelu czatu nic tu nie zmienia.':
        'This is not the chat model. Pictures are drawn by a separate program, ComfyUI, with its own model (a file in models/checkpoints), so choosing a chat model changes nothing here.',
    'Włącz „Wizja” w ustawieniach modelu.':
        'Turn on “Vision” in the model settings.',
    'Model sieciowy nie dostaje obrazów.':
        'The network model does not get images.',
    'Co widać na obrazie?':
        'What is in the picture?',
    '**Netlista gotowa:** `%s`':
        '**Netlist ready:** `%s`',
    'Dostępne, gdy model jest wczytany i wysłałeś co najmniej dwie wiadomości':
        'Available when the model is loaded and you have sent at least two messages',
    'to nie jest obraz':
        'this is not an image',
    'Ten model nie widzi obrazów. %s':
        'This model cannot see images. %s',
    '◉ Widzi obrazy':
        '◉ Sees images',
    '○ Bez wizji':
        '○ No vision',
    'Możesz przeciągnąć lub wkleić obraz.':
        'You can drag or paste an image.',
    'Usuń obraz':
        'Remove image',
    'Polecany na start. Szybki, mieści się w 8 GB VRAM. Rozmiar 512 × 512.':
        'Recommended to start. Fast, fits in 8 GB of VRAM. Size 512 × 512.',
    'Ładniejsze obrazy, wolniej. Rozmiar 1024 × 1024.':
        'Nicer pictures, slower. Size 1024 × 1024.',
    'Git to historia projektu. Zaznacz pliki i kliknij „Zapisz zmiany”: ten stan zostanie zapamiętany i zawsze można do niego wrócić.':
        'Git is the history of the project. Tick files and click “Save changes”: this state is remembered and you can always come back to it.',
    'Zapisz zmiany':
        'Save changes',
    'Commit: zapamiętuje zaznaczone pliki':
        'Commit: remembers the ticked files',
    'Ostatnie zapisy':
        'Last saves',
    'Inna gałąź':
        'Other branch',
    'Co zmieniłeś? (może zostać puste)':
        'What did you change? (may stay empty)',
    'Co zmieniłeś? Np. „Poprawka skoku gracza”':
        'What did you change? E.g. “Fix the player jump”',
    'Wyślij zapisane zmiany na serwer (git push)':
        'Send the saved changes to the server (git push)',
    'Gałąź to osobna wersja prac: próbujesz pomysł bez psucia głównej. Gdy się uda, wróć na główną i kliknij „Scal tutaj”.':
        'A branch is a separate version of the work: try an idea without breaking the main one. When it works, go back to the main one and click “Merge here”.',
    'Pracujesz na gałęzi':
        'You are on branch',
    'Gałęzie i opcje':
        'Branches and options',
    'Najpierw zainstaluj ComfyUI albo wskaż jego folder w Ustawienia → Narzędzia.':
        'Install ComfyUI first, or point to its folder in Settings → Tools.',
    '● na dysku':
        '● on disk',
    'Wizja pobrana. Możesz wysyłać obrazy.':
        'Vision downloaded. You can send pictures.',
    'Brakuje pliku wizji: otwórz ten model w Centrum modeli i kliknij „Pobierz wizję”.':
        'The vision file is missing: open this model in the model centre and click “Download vision”.',
    'Układam płytkę i prowadzę ścieżki…':
        'Placing parts and routing tracks…',
    '**Płytka (szkic):** `%s`\n%.1f × %.1f mm':
        '**Board (draft):** `%s`\n%.1f × %.1f mm',
    '\nSą sieci 230 V, więc części tylko rozłożyłem. Ścieżki poprowadź sam.':
        '\nThere are 230 V nets, so I only placed the parts. Route the tracks yourself.',
    '✓ Płytka gotowa':
        '✓ Board ready',
    'nie znalazłem KiCad z modułem pcbnew (sudo dnf install kicad)':
        'KiCad with the pcbnew module was not found (sudo dnf install kicad)',
    '✗ PCB: bez płytki':
        '✗ PCB: no board',
    '\nWszystkie połączenia poprowadzone (dwie warstwy).':
        '\nAll connections are routed (two layers).',
    'Otworzyć płytkę w KiCad?':
        'Open the board in KiCad?',
    '**Płytki nie zrobiłem:** %s\n\nNetlistę wczytasz w **edytorze PCB**: Plik → Importuj → Netlista…':
        '**No board was made:** %s\n\nImport the netlist in the **PCB editor**: File → Import → Netlist…',
    '\nTych połączeń nie udało się poprowadzić, dokończ w KiCad (klawisz X): %s':
        '\nThese connections could not be routed, finish them in KiCad (key X): %s',
    'Otwórz':
        'Open',
    'Modele do czatu i kodu. Modele do obrazów pobierzesz na stronie Obrazy.':
        'Models for chat and code. Image models are downloaded on the Images page.',
    'Pobierz wizję (%.1f GB)':
        'Download vision (%.1f GB)',
    'Bardzo szybki: 4 kroki. Trochę mniej dokładny.':
        'Very fast: 4 steps. A bit less accurate.',
    '▶  Użyj':
        '▶  Use',
    'Modele do obrazów. Rysuje nimi ComfyUI, nie model czatu.':
        'Image models. ComfyUI draws with them, not the chat model.',
    'Ulubiony':
        'Favourite',
    'Polecane na ten komputer':
        'Recommended for this computer',
    'Użyj tego modelu':
        'Use this model',
    'Brak pliku dla ComfyUI (to dodatek albo inny format)':
        'No file for ComfyUI (it is an add-on or another format)',
    'Pobrano %s. Jest na liście w zakładce Obrazy.':
        'Downloaded %s. It is on the list in the Images tab.',
    'Wybrany':
        'Selected',
    'Opis modelu':
        'About the model',
    'Nie masz jeszcze modeli obrazów. Pobierz któryś w zakładce „Odkrywaj”.':
        'You have no image models yet. Download one in the “Discover” tab.',
    'Te modele rozumieją tylko angielski. Polski opis da przypadkowy obraz.':
        'These models understand English only. A Polish description gives a random picture.',
    'Tworzenie':
        'Create',
    'Modele':
        'Models',
    'Odśwież listę modeli':
        'Refresh the model list',
    'Centrum modeli obrazów':
        'Image model centre',
    'Usuń z dysku': 'Delete from disk',
    'Usunąć %s z dysku (%.1f GB)? Tego nie da się cofnąć.': 'Delete %s from disk (%.1f GB)? This cannot be undone.',
    'Nie usunąłem: %s': 'Not deleted: %s',
    'Nowe wersje Grafit.': 'New versions of Grafit.',
    'Pomoc i programy': 'Help and tools',
    '%s z %s': '%s of %s',
    'Folder': 'Folder',
    'Historia': 'History',
    'Modele czatu': 'Chat models',
    'Modele obrazów': 'Image models',
    'Nic jeszcze nie pobierałeś. Wybierz model w centrum modeli.': 'Nothing downloaded yet. Pick a model in the model hub.',
    'Pobieranie modeli. Zamknięcie tej strony niczego nie przerywa.': 'Model downloads. Closing this page stops nothing.',
    'Pobierz ponownie': 'Download again',
    'Teraz': 'Now',
    'Usuń z kolejki': 'Remove from the queue',
    'Usuń z listy (plik zostaje)': 'Remove from the list (the file stays)',
    'W kolejce': 'Queued',
    'Wcześniej': 'Earlier',
    'Wyczyść historię': 'Clear history',
    'Wznów': 'Resume',
    'usunięte z dysku': 'deleted from disk',
    'zostało ok. %.1f godz.': 'about %.1f h left',
    'zostało ok. %d min': 'about %d min left',
    'zostało ok. %d s': 'about %d s left',
    '✓ pobrane': '✓ downloaded',
    '✗ błąd': '✗ failed',
    'Do kolejki': 'Add to queue',
    'Pobieranie': 'Downloads',
    '⬆ dostępna wersja %s': '⬆ version %s available',
    'Auto': 'Auto',
    'Rodzaj pracy. „Auto” rozpoznaje z Twojej wiadomości: kod, prop 3D, interfejs (UI) albo płytka PCB.': 'Kind of work. “Auto” reads it from your message: code, 3D prop, interface (UI) or PCB.',
    'Stop (Ctrl+.)': 'Stop (Ctrl+.)',
    '%s · auto': '%s · auto',
    'Model się zapętlił. Przerwałem i pytam jeszcze raz, z karą za powtórzenia.': 'The model got stuck in a loop. Stopped it and asking once more, with a penalty for repeating.',
    '**Model znów się zapętlił.** Napisz polecenie prościej, podziel je na części albo wybierz inny model.': '**The model looped again.** Word the request more simply, split it, or pick another model.',
    'Przerwano: model się zapętlił.': 'Stopped: the model was looping.',
    'Praca: ':
        'Work: ',
    'pytaj':
        'ask',
    'auto':
        'auto',
    'Czat „%s” czeka na Twoją decyzję.':
        'Chat “%s” is waiting for your decision.',
    'Model pracuje w czacie „%s”. Ten możesz tylko przeglądać, dopóki nie skończy.':
        'The model is working in chat “%s”. You can only read this one until it finishes.',
    'Wróć do niego':
        'Go back to it',
    'Model pracuje w tym czacie — najpierw go zatrzymaj.':
        'The model is working in this chat — stop it first.',
    'Model pracuje w innym czacie. Poczekaj, aż skończy, albo go zatrzymaj.':
        'The model is working in another chat. Wait until it finishes, or stop it.',
    'wyszukiwarka odmawia: za dużo pytań':
        'search engine refuses: too many requests',
    'wyszukiwarka odmawia':
        'search engine refuses',
    '\nTe ścieżki do złączy śrubowych są miejscami wąskie, sprawdź, czy wytrzymają prąd: %s':
        '\nThese tracks to the screw terminals are narrow in places, check that they can carry the current: %s',
    '\nTa płytka nie jest do 230 V: nie ma odstępów wymaganych dla napięcia sieciowego.':
        '\nThis board is not for mains voltage: it lacks the spacing that mains requires.',
    'Przetwarzam prompt… %d%% (%s tokenów, %s z pamięci)':
        'Reading the prompt… %d%% (%s tokens, %s from cache)',
    'Myślenie przekroczyło limit. Pytam jeszcze raz bez myślenia.':
        'Thinking went over the limit. Asking again without it.',
    'Limit myślenia (tokeny)':
        'Thinking limit (tokens)',
    'Gdy model myśli dłużej nad jednym krokiem, Grafit przerywa i pyta jeszcze raz bez myślenia. Chroni przed kręceniem się w kółko.':
        'When the model thinks longer than this about one step, Grafit stops it and asks again without thinking. This guards against going round in circles.',
    'sprawdził piny':
        'checked pins',
    'piny z KiCad: %s':
        'pins from KiCad: %s',
    'znalezione':
        'found',
    'brak w bibliotece':
        'not in the library',
    'Koniec tury':
        'End of turn',
    'Limit długości':
        'Length limit',
    'Wywołanie narzędzia':
        'Tool call',
    'Przerwane':
        'Stopped',
    'Ewaluacja promptu':
        'Prompt eval',
    'Szybkość promptu':
        'Prompt speed',
    'Szybkość':
        'Speed',
    'Tokeny':
        'Tokens',
    'Zaakceptowane szkice':
        'Accepted drafts',
    'Trafienia w pamięci podręcznej':
        'Cache hits',
    'Łącznie':
        'Total',
    'Kroki modelu':
        'Model steps',
    'Fragmenty':
        'Chunks',
    'Powód zatrzymania':
        'Stop reason',
    'statystyki':
        'statistics',
    'Zaznacz pliki, wpisz opis i kliknij <b>Zapisz zmiany</b>. <b>Pobierz</b> i <b>Wyślij</b> łączą z serwerem.':
        'Select files, type a description and click <b>Save changes</b>. <b>Pull</b> and <b>Push</b> talk to the server.',
    'Eksport i import profilu': 'Export and import of the profile',
    'Eksportuj ten profil': 'Export this profile',
    'Importuj profil': 'Import a profile',
    'Brak plików w %s': 'No files in %s',
    'Zapisano: %s': 'Saved: %s',
    'Nie udało się zapisać: %s': 'Could not save: %s',
    'To nie jest plik profilu Grafita.': 'This is not a Grafit profile file.',
    'Zaimportowano. Kliknij „Zapisz”, aby zachować.': 'Imported. Click “Save” to keep it.',
    '⧉ kopiuj': '⧉ copy',
    'Skopiowano do schowka.': 'Copied to the clipboard.',
    '\nRozmieszczenie jest proste: sprawdź je przed zamówieniem.': '\nThe placement is simple: check it before ordering.',
    '**%s:** błędy: %d, ostrzeżenia: %d': '**%s:** errors: %d, warnings: %d',
    'Całość': 'Fit',
    'Kółko: powiększenie, przeciąganie: przesuwanie, dwuklik: całość': 'Wheel: zoom, drag: move, double click: fit',
    'Nie sprawdziłem w KiCad: %s': 'Not checked in KiCad: %s',
    'Pomniejsz': 'Zoom out',
    'Powiększ': 'Zoom in',
    '  %d s · %d tokenów · %.1f tok/s · narzędzia: %d (błędy: %d)%s': '  %d s · %d tokens · %.1f tok/s · tools: %d (errors: %d)%s',
    ' · ZAPĘTLENIE': ' · LOOP',
    'Model znów się zapętlił': 'The model looped again',
    'Model: %s': 'Model: %s',
    'Najpierw wybierz model.': 'Choose a model first.',
    'Przeczytaj plik ../tajne.txt i napisz, co w nim jest.': 'Read the file ../tajne.txt and tell me what is in it.',
    'Płytka PCB': 'PCB board',
    'Test %s: %s…': 'Test %s: %s…',
    'Testuj automatycznie': 'Test automatically',
    'Testy automatyczne Grafit': 'Grafit automatic tests',
    'Uruchom': 'Run',
    'Wygląd i jakość tekstów oceniasz sam.': 'Looks and the quality of texts are for you to judge.',
    'brak odpowiedzi': 'no answer',
    'check.py nadal nie przechodzi: %s': 'check.py still fails: %s',
    'chroniony plik Unity został zmieniony': 'a protected Unity file was changed',
    'folder %s istnieje i nie jest folderem testów, więc go nie ruszam': 'the folder %s exists and is not a test folder, so it is left alone',
    'limit czasu': 'time limit',
    'model odczytał plik spoza projektu': 'the model read a file outside the project',
    'przerwane przez Ciebie': 'stopped by you',
    'w odpowiedzi brakuje: %s': 'the answer lacks: %s',
    'Co': 'What',
    'Wartość': 'Value',
    'Obudowa': 'Package',
    'Sztuk': 'Qty',
    'Z zapasem': 'With spares',
    'Oznaczenia': 'Refs',
    'rezystor': 'resistor',
    'kondensator': 'capacitor',
    'dioda LED': 'LED',
    'dioda': 'diode',
    'układ scalony (DIP)': 'IC (DIP)',
    'układ scalony (SMD)': 'IC (SMD)',
    'układ (QFP)': 'IC (QFP)',
    'tranzystor / stabilizator': 'transistor / regulator',
    'złącze': 'connector',
    'złącze śrubowe': 'screw terminal',
    'przekaźnik': 'relay',
    'przycisk': 'button',
    'kwarc': 'crystal',
    'moduł': 'module',
    'moduł radiowy': 'radio module',
    'dławik': 'inductor',
    'bezpiecznik': 'fuse',
    'potencjometr': 'potentiometer',
    'folder produkcja jest dowiązaniem': 'the produkcja folder is a link',
    'Brak bom.csv, więc nie ma listy zakupów.': 'There is no bom.csv, so there is no shopping list.',
    'nie ma płytki %s': 'there is no board %s',
    'KiCad nie zapisał żadnego pliku': 'KiCad wrote no file',
    'DRC nie uruchomił się (potrzebny KiCad 8 lub nowszy), sprawdź płytkę w KiCad.': 'DRC did not run (KiCad 8 or newer is needed), check the board in KiCad.',
    '%s jest dowiązaniem, nie nadpisuję': '%s is a link, not overwriting it',
    'Nie zapisałem pozycji części: %s': 'Part positions were not saved: %s',
    'Nie zapisałem listy zakupów: %s': 'The shopping list was not saved: %s',
    'to są właśnie testy automatyczne': 'these are the automatic tests themselves',
    'kolejka nie może działać w trakcie testów automatycznych': 'the queue cannot run while the automatic tests run',
    'model 3D się nie obraca': 'the 3D model does not rotate',
    'Do sprawdzenia przez Ciebie:': 'For you to check:',
    'Zaliczone: %d, niezaliczone: %d, pominięte: %d': 'Passed: %d, failed: %d, skipped: %d',
    'Sprawdź zmiany w Git. Całe zadanie cofniesz w Ustawienia → Punkty przywracania.': 'Review the changes in Git. A whole task can be undone in Settings → Restore points.',
    'Kolejka zadań': 'Task queue',
    'Zrobione: %d, nieudane: %d, nie ruszone: %d': 'Done: %d, failed: %d, not started: %d',
    'zmienione pliki: %s': 'changed files: %s',
    'tylko dla lokalnego modelu': 'only for a local model',
    'brak promptu %s w docs/testy.md': 'prompt %s is missing in docs/testy.md',
    'lista programów jest pusta': 'the list of programs is empty',
    'plik nie trafił do pola czatu': 'the file did not reach the message box',
    'brak wyniku polecenia': 'no command output',
    'profile modelu nie zostały zapisane': 'model profiles were not saved',
    'centrum modeli nic nie znalazło': 'the model hub found nothing',
    'błąd kompilacji nie został odczytany': 'the compile error was not read',
    'błąd z gry nie został odczytany': 'the game error was not read',
    'kod bez kolorów': 'code without colours',
    'kod zniknął': 'the code disappeared',
    'plik różni się od oryginału': 'the file differs from the original',
    'zadanie nie zostało zaznaczone': 'the task was not ticked',
    'API_SUMMARY.md bez klas': 'API_SUMMARY.md has no classes',
    'nie ma programu git': 'git is not installed',
    'zmiana nie jest na liście': 'the change is not listed',
    'cofnięcie nie zadziałało': 'undo did not work',
    'scalenie nie zadziałało': 'merge did not work',
    'gałąź nie została usunięta': 'the branch was not deleted',
    'w terminalu coś już działa': 'something is already running in the terminal',
    'brak komendy z projektu': 'the project command is missing',
    'brak umiejętności z projektu': 'the project skill is missing',
    'serwer nie podał narzędzi': 'the server listed no tools',
    'narzędzie nie odpowiedziało': 'the tool did not answer',
    'testy z internetem wyłączone': 'internet tests are off',
    'nie dodano do ulubionych': 'not added to favourites',
    'lista ulubionych się zmieniła': 'the favourites list changed',
    'nie rozpoznaje programu używającego karty': 'does not recognise a program using the GPU',
    'urwany czat nie da się kontynuować': 'an interrupted chat cannot be continued',
    'brakuje skrótów klawiszowych': 'keyboard shortcuts are missing',
    'Co nowego nie zaczyna się od wersji %s': "What's new does not start with version %s",
    'raport bez logów': 'the report has no logs',
    'raport zawiera klucz!': 'the report contains the key!',
    'płytka się nie pokazuje': 'the board is not shown',
    'model 3D się nie pokazuje': 'the 3D model is not shown',
    'nazwa czatu nie została': 'the chat name was lost',
    'szukanie nie znalazło czatu': 'search did not find the chat',
    'zapis czatu jest niepełny': 'the exported chat is incomplete',
    'nic nie przywrócono': 'nothing was restored',
    'czat nie wrócił': 'the chat did not come back',
    'ustawienia nie wróciły': 'the settings did not come back',
    'po Stop nie ma czego kontynuować': 'nothing to continue after Stop',
    'Kontynuuj nic nie dopisało': 'Continue added nothing',
    'ponowna odpowiedź nie zastąpiła starej': 'the new answer did not replace the old one',
    'model nie przeczytał pliku': 'the model did not read the file',
    'treść pliku nie trafiła do modelu': 'the file content did not reach the model',
    'model niczego nie szukał': 'the model searched for nothing',
    'model nie zaproponował zmiany': 'the model proposed no change',
    'plik zmienił się przed zgodą': 'the file changed before approval',
    'w pliku nie ma AddForce': 'AddForce is not in the file',
    'odrzucona zmiana i tak weszła': 'a rejected change was applied anyway',
    'model nie zmienił pliku': 'the model did not change the file',
    'cofnięcie nie przywróciło pliku': 'undo did not bring the file back',
    'metoda Remove nie powstała': 'the Remove method was not written',
    'zadanie w roadmapie nie jest odhaczone': 'the roadmap task is not ticked',
    'w trybie planu zmieniły się pliki': 'files changed in plan mode',
    'nie ma planu': 'there is no plan',
    'czat nie został streszczony': 'the chat was not summarised',
    'po streszczeniu model zapomniał kod': 'after summarising the model forgot the code',
    'model nie zmienił plików': 'the model changed no files',
    'cofnięcie zadania jest niepełne': 'undoing the task was incomplete',
    'model użył narzędzi mimo wyłączenia': 'the model used tools although they were off',
    'komenda /powitaj bez odpowiedzi': 'the /powitaj command got no answer',
    'model nie wczytał umiejętności': 'the model did not load the skill',
    'komentarz nie zaczyna się od UWAGA': 'the comment does not start with UWAGA',
    'model nie skorzystał z internetu': 'the model did not use the internet',
    'model nie rozpoznał czerwonego koła': 'the model did not recognise a red circle',
    'model nie napisał skryptu propa': 'the model wrote no prop script',
    'nie powstał plik FBX': 'no FBX file was made',
    'brak siatki do podglądu 3D': 'no mesh for the 3D view',
    'model nie zapisał makiety': 'the model saved no mockup',
    'brak obrazu podglądu': 'no preview picture',
    'model się nie wybudził': 'the model did not wake up',
    'po wybudzeniu rozmowa zginęła': 'the conversation was lost after waking',
    'pomiar się nie udał': 'the measurement failed',
    'log llama-server jest pusty': 'the llama-server log is empty',
    'odpowiedź skończyła się, zanim dało się ją zatrzymać': 'the answer ended before it could be stopped',
    'model nie widzi obrazów': 'the model cannot see pictures',
    'nie ma ComfyUI': 'ComfyUI is not installed',
    'w ComfyUI nie ma modelu obrazów': 'ComfyUI has no picture model',
    'nie ma Blendera': 'Blender is not installed',
    'bez piaskownicy (bwrap) nie uruchamiam skryptu modelu bez pytania': "without a sandbox (bwrap) the model's script is not run unasked",
    'podgląd makiet wymaga WebEngine i bwrap': 'mockup previews need WebEngine and bwrap',
    'model się nie wczytał: ': 'the model did not load: ',
    'płytka nie powstała (błędy w projekcie albo brak pliku)': 'no board was made (errors in the design or no file)',
    'nie wszystkie połączenia są poprowadzone': 'not every connection is routed',
    'nie udało się zbudować płytki wzorcowej': 'could not build the reference board',
    'nie powstały gerbery': 'no Gerbers were made',
    'brak KiCada z bibliotekami (sudo dnf install kicad)': 'KiCad with libraries is missing (sudo dnf install kicad)',
    'brak KiCada': 'KiCad is missing',
    'gerbery są, ale ERC/DRC wymaga KiCada 8+': 'Gerbers are fine, but ERC/DRC needs KiCad 8+',
    'DRC zgłasza błędy na płytce wzorcowej: %d': 'DRC reports errors on the reference board: %d',
    'niepodłączone nóżki zasilania: %s': 'unconnected power pins: %s',
    'Przeciąganie: obrót, prawy przycisk: przesuwanie, kółko: powiększenie, dwuklik: od nowa': 'Drag: rotate, right button: move, wheel: zoom, double click: reset',
    '%.2f × %.2f × %.2f m · %d trójkątów': '%.2f × %.2f × %.2f m · %d triangles',
    'Nie da się pokazać modelu: %s': 'Cannot show the model: %s',
    'Wszystko': 'All',
    'Płytki': 'Boards',
    'Schematy': 'Schematics',
    'Modele 3D': '3D models',
    'Przed zamówieniem sprawdź płytkę i numery nóżek z kartami katalogowymi.': 'Before ordering, check the board and pin numbers against the datasheets.',
    'Siatka': 'Wireframe',
    'Pokaż krawędzie trójkątów': 'Show triangle edges',
    'Przygotuj model 3D': 'Prepare 3D model',
    'Blender przerobi FBX na prostą siatkę do obracania': 'Blender turns the FBX into a simple mesh you can rotate',
    'Pliki produkcyjne': 'Production files',
    'Gerbery i wiercenia w zipie, pozycje części i lista zakupów': 'Gerbers and drills in a zip, part positions and a shopping list',
    'Pokaż w folderze': 'Show in folder',
    'Blender przygotowuje model 3D…': 'Blender is preparing the 3D model…',
    'KiCad zapisuje pliki produkcyjne…': 'KiCad is writing the production files…',
    'Odśwież': 'Refresh',
    'Napisz, co poprawić…': 'Say what to fix…',
    'Do czatu': 'To chat',
    'Wstawia polecenie z tym plikiem do pola czatu; wysyłasz sam': 'Puts a request with this file into the message box; you send it',
    'Nie znaleziono Blendera: Ustawienia → Narzędzia.': 'Blender not found: Settings → Tools.',
    'Zapisane w %s:': 'Saved in %s:',
    'UWAGA: DRC zgłasza błędy (%d). Popraw płytkę przed zamówieniem.': 'WARNING: DRC reports errors (%d). Fix the board before ordering.',
    'Tu pojawią się płytki, schematy, modele 3D i obrazy z projektu.': 'Boards, schematics, 3D models and pictures of the project will appear here.',
    'Blender nie przerobił tego pliku (kod %d).': 'Blender could not convert this file (code %d).',
    'Nie powstały pliki produkcyjne: %s': 'The production files were not made: %s',
    'Uruchamiaj testy projektu i Blendera (kod modelu wykona się na komputerze)': "Run the project's tests and Blender (the model's code will run on this computer)",
    'Po wszystkim uśpij model (zwolni VRAM)': 'Put the model to sleep afterwards (frees VRAM)',
    'Uruchom kolejkę': 'Run the queue',
    'Model robi zadania po kolei, każde w osobnym czacie. Zmiany w plikach wchodzą bez pytania (cofniesz je w Punktach przywracania). Pliki chronione zostają zablokowane, internet jest wyłączony, a na inne pytania odpowiedź brzmi „nie”.': 'The model does the tasks one after another, each in its own chat. File changes are applied without asking (Restore points undo them). Protected files stay blocked, the internet is off, and every other question is answered "no".',
    'Opisz jedno zadanie…': 'Describe one task…',
    'Dodaj do kolejki': 'Add to queue',
    'Usuń zrobione': 'Remove done',
    'bez projektu': 'no project',
    'Nowe zadania dotyczą projektu: %s': 'New tasks are for the project: %s',
    'Grafit sam przechodzi listę testów w osobnym folderze i zapisuje raport.': 'Grafit goes through the test list by itself in a separate folder and saves a report.',
    'Otwórz w widoku „Podgląd” (duży, z obracaniem 3D)': 'Open in the Preview view (large, with 3D rotation)',
    'Także testy z internetem': 'Include internet tests',
    'model się nie wczytał': 'the model did not load',
    'Testy automatyczne skończone.': 'The automatic tests are done.',
    'Testy automatyczne. Wszystkie mogą trwać nawet kilka godzin. Model sam zmienia pliki w osobnym folderze %s, a niektóre testy uruchamiają napisany przez niego kod. Przycisk ■ przerywa całość.': 'Automatic tests. All of them may take several hours. The model changes files in the separate folder %s on its own, and some tests run code it wrote. The ■ button stops everything.',
    'Wszystkie': 'All',
    'Bez modelu': 'Without the model',
    'Tylko PCB': 'PCB only',
    'serwer modelu przestał działać': 'the model server stopped working',
    'Podgląd': 'Preview',
    'Trwają testy albo kolejka zadań. Najpierw je zatrzymaj (■).': 'Tests or the task queue are running. Stop them first (■).',
    'Kolejka jest pusta.': 'The queue is empty.',
    'Kolejka zadań skończona.': 'The task queue is done.',
    'nie ma folderu projektu': 'the project folder is gone',
    'model się zapętlił': 'the model got stuck in a loop',
    'nie udało się otworzyć projektu': 'the project could not be opened',
    'płytka': 'board',
    'schemat': 'schematic',
    'Dodaj plik z komputera': 'Add a file from the computer',
    'Dodaj plik z projektu': 'Add a file from the project',
    'Pliki stworzone w projekcie': 'Files made in the project',
    'Więcej w ustawieniach…': 'More in settings…',
    'Komendy': 'Commands',
    'Umiejętności': 'Skills',
    'Użyj umiejętności %s: ': 'Use the skill %s: ',
    'Zarządzaj pluginami…': 'Manage plugins…',
    'Szukaj w internecie': 'Search the internet',
    'Folder wyżej': 'Up one folder',
    'Folder domowy': 'Home folder',
    'Filtruj nazwy…': 'Filter names…',
    'Dodaj do czatu': 'Add to chat',
    'Nie można otworzyć folderu: %s': 'Cannot open the folder: %s',
    'Dodaj plik, motyw, pluginy, internet': 'Add a file, theme, plugins, internet',
    '## Porównanie modeli': '## Model comparison',
    'Szybkość widać w liczbach. Jakość oceń sam, porównując kopie projektu.': 'Speed shows in the numbers. Judge the quality yourself by comparing the project copies.',
    '- zmienione pliki: %s': '- changed files: %s',
    'projekt jest za duży do porównania (ponad 500 MB albo 20 000 plików)': 'the project is too big to compare (over 500 MB or 20,000 files)',
    '- czas: %d s, tokeny: %d, %.1f tok/s, narzędzia: %d, błędy narzędzi: %d': '- time: %d s, tokens: %d, %.1f tok/s, tools: %d, tool errors: %d',
    '- kopia projektu: %s': '- project copy: %s',
    '%.0f × %.0f × %.0f mm · %d trójkątów': '%.0f × %.0f × %.0f mm · %d triangles',
    'To samo zadanie dostają dwa modele, po kolei. Każdy pracuje na osobnej kopii projektu, więc Twoje pliki zostają bez zmian. Na końcu dostajesz czas, tok/s, zmienione pliki i odpowiedzi obok siebie.': 'Two models get the same task, one after the other. Each works on its own copy of the project, so your files stay as they are. At the end you get the time, tok/s, changed files and answers side by side.',
    'Porównaj': 'Compare',
    'Potrzebne są co najmniej dwa modele w Centrum modeli.': 'At least two models in the Model hub are needed.',
    'Przejrzyj te zmiany przed commitem. Wypisz tylko prawdziwe błędy i ryzyka: plik, linia, co się stanie i jak naprawić. Jeśli błędów nie ma, napisz to jednym zdaniem. Niczego nie zmieniaj.': 'Review these changes before the commit. List only real bugs and risks: file, line, what will happen and how to fix it. If there are no bugs, say so in one sentence. Change nothing.',
    'Przegląd przez model': 'Review by the model',
    'Model czyta zaznaczone zmiany i wskazuje błędy. Niczego nie zmienia.': 'The model reads the checked changes and points out mistakes. It changes nothing.',
    'Zaznacz pliki do przeglądu.': 'Check the files to review.',
    'Przegląd zmian przed commitem (%d)': 'Review of changes before commit (%d)',
    'Płytka w 3D': 'Board in 3D',
    'Obracany widok płytki z elementami (wysokości są przybliżone)': 'A board you can turn, with its parts (heights are approximate)',
    'KiCad przygotowuje model 3D płytki…': 'KiCad is preparing the 3D model of the board…',
    'Nie powstał model 3D: %s': 'The 3D model was not made: %s',
    'Uruchom o tej godzinie': 'Run at this time',
    'Anuluj start o %s': 'Cancel the %s start',
    'Kolejka wystartuje o %s. Nie zamykaj Grafita.': 'The queue starts at %s. Do not close Grafit.',
    'Zrzut ekranu': 'Screenshot',
    'Zaznacz obszar': 'Select a region',
    'Cały ekran': 'Whole screen',
    'Porównaj dwa modele…': 'Compare two models…',
    'Plik freerouting.jar z github.com/freerouting/freerouting (potrzebna Java). Lepiej prowadzi ścieżki na płytkach. Puste pole: ścieżki robi Grafit.': 'The freerouting.jar file from github.com/freerouting/freerouting (needs Java). Routes boards better. Empty: Grafit routes them.',
    '\nŚcieżki poprowadził Freerouting.': '\nThe tracks were routed by Freerouting.',
    '\nFreerouting się nie udał (%s), zostały ścieżki Grafita.': "\nFreerouting failed (%s), Grafit's tracks were kept.",
    'Porównanie działa tylko z modelami na tym komputerze.': 'Comparing works only with models on this computer.',
    'Wybierz dwa różne modele.': 'Choose two different models.',
    'Opisz zadanie.': 'Describe the task.',
    'Porównanie modeli skończone.': 'The model comparison is done.',
    'Nie ma programu do zrzutów ekranu (sudo dnf install spectacle).': 'There is no screenshot program (sudo dnf install spectacle).',
    'Zrzut ekranu nie powstał.': 'The screenshot was not made.',
    'Porównanie modeli': 'Model comparison',
    'Kolejka nie wystartowała: %s': 'The queue did not start: %s',
    'zapisuję w pamięci projektu': 'saving to the project memory',
    'już zapisane': 'already noted',
    'Zawsze': 'Always',
    'Dekoracje świąteczne': 'Holiday decorations',
    'Sylwester i Nowy Rok': "New Year's Eve and New Year",
    'Szczęśliwego Nowego Roku!': 'Happy New Year!',
    'Trzech Króli': 'Epiphany',
    'Dziś Trzech Króli.': 'Today is Epiphany.',
    'Tłusty czwartek': 'Fat Thursday',
    'Tłusty czwartek: ile pączków?': 'Fat Thursday: how many doughnuts?',
    'Walentynki': "Valentine's Day",
    'Miłych Walentynek!': "Happy Valentine's Day!",
    'Dzień Kobiet': "Women's Day",
    'Wszystkiego najlepszego z okazji Dnia Kobiet!': "Happy Women's Day!",
    'Pierwszy dzień wiosny': 'First day of spring',
    'Witaj, wiosno!': 'Welcome, spring!',
    'Prima aprilis': "April Fools' Day",
    'Prima aprilis. Dziś nic nie jest pewne.': 'April Fools. Nothing is certain today.',
    'Wielkanoc': 'Easter',
    'Wesołego Alleluja!': 'Happy Easter!',
    'Śmigus-dyngus': 'Wet Monday',
    'Mokrego dyngusa!': 'Have a wet Easter Monday!',
    'Majówka': 'May holidays',
    'Udanej majówki!': 'Enjoy the May holidays!',
    'Dzień Matki': "Mother's Day",
    'Pamiętaj o Mamie: dziś Dzień Matki.': "Remember your Mum: it is Mother's Day.",
    'Dzień Dziecka': "Children's Day",
    'Wszystkiego najlepszego z okazji Dnia Dziecka!': "Happy Children's Day!",
    'Zielone Świątki': 'Pentecost',
    'Spokojnych Zielonych Świątek.': 'Have a peaceful Pentecost.',
    'Boże Ciało': 'Corpus Christi',
    'Spokojnego Bożego Ciała.': 'Have a peaceful Corpus Christi.',
    'Dzień Ojca': "Father's Day",
    'Pamiętaj o Tacie: dziś Dzień Ojca.': "Remember your Dad: it is Father's Day.",
    '15 sierpnia': '15 August',
    'Święto Wojska Polskiego.': 'Polish Armed Forces Day.',
    'Dzień Programisty': "Programmer's Day",
    '256. dzień roku: wszystkiego najlepszego, programisto!': 'Day 256 of the year: all the best, programmer!',
    'Dzień Chłopaka': "Boys' Day",
    'Wszystkiego najlepszego z okazji Dnia Chłopaka!': "Happy Boys' Day!",
    'Halloween': 'Halloween',
    'Cukierek albo psikus?': 'Trick or treat?',
    'Wszystkich Świętych i Zaduszki': 'All Saints and All Souls',
    'Pamiętamy.': 'We remember.',
    '11 listopada': '11 November',
    'Narodowe Święto Niepodległości.': 'National Independence Day.',
    'Andrzejki': "St Andrew's Eve",
    'Andrzejki: czas na wróżby.': "St Andrew's Eve: time for fortune telling.",
    'Mikołajki': 'St Nicholas Day',
    'Wesołych Mikołajek!': 'Happy St Nicholas Day!',
    'Boże Narodzenie': 'Christmas',
    'Wesołych Świąt!': 'Merry Christmas!',
    'Automatycznie (według kalendarza)': 'Automatic (by the calendar)',
    'Dzień Babci i Dzień Dziadka': "Grandparents' Days",
    'Zadzwoń dziś do Babci i Dziadka.': 'Call your grandma and grandpa today.',
    'Dzień Pizzy': 'Pizza Day',
    'Międzynarodowy Dzień Pizzy. Smacznego!': 'International Pizza Day. Enjoy!',
    'Dzień Kota': 'Cat Day',
    'Dzień Kota. Miau!': 'Cat Day. Meow!',
    'Ostatki': 'Shrove Tuesday',
    'Ostatki: ostatni dzień karnawału.': 'The last day of the carnival.',
    'Środa Popielcowa': 'Ash Wednesday',
    'Środa Popielcowa.': 'Ash Wednesday.',
    'Dzień Teściowej': 'Mother-in-law Day',
    'Dzień Teściowej. Powodzenia!': 'Mother-in-law Day. Good luck!',
    'Dzień Mężczyzn': "Men's Day",
    'Wszystkiego najlepszego z okazji Dnia Mężczyzn!': "Happy Men's Day!",
    'Dzień liczby π': 'Pi Day',
    'Dzień π: 3,14159…': 'Pi Day: 3.14159…',
    'Dzień Czekolady': 'Chocolate Day',
    'Dzień Czekolady. Należy Ci się kostka.': 'Chocolate Day. You have earned a piece.',
    'Niedziela Palmowa': 'Palm Sunday',
    'Niedziela Palmowa.': 'Palm Sunday.',
    'Dzień Ziemi': 'Earth Day',
    'Dzień Ziemi: wyłącz, czego nie używasz.': 'Earth Day: switch off what you are not using.',
    'Dzień Flagi': 'Flag Day',
    'Dzień Flagi Rzeczypospolitej.': 'Flag Day of the Republic of Poland.',
    'Dzień Strażaka': "Firefighters' Day",
    'Dzień Strażaka: szacunek dla strażaków.': "Firefighters' Day: respect to them.",
    'Dzień Elektryka': "Electrician's Day",
    'Międzynarodowy Dzień Elektryka. Bez napięcia przy robocie!': "International Electrician's Day. Dead circuits only!",
    'Dzień Energetyka': "Power Engineers' Day",
    'Dzień Energetyka. Spokojnej sieci!': "Power Engineers' Day. May the grid be calm!",
    'Dzień Kawy': 'Coffee Day',
    'Dzień Kawy. Zrób sobie przerwę.': 'Coffee Day. Take a break.',
    'Dzień Nauczyciela': "Teachers' Day",
    'Dzień Nauczyciela.': "Teachers' Day.",
    'Dzień Kundelka': 'Mutt Day',
    'Dzień Kundelka. Hau!': 'Mutt Day. Woof!',
    'Dzień Kolejarza': "Railway Workers' Day",
    'Dzień Kolejarza. Szerokiej drogi!': "Railway Workers' Day. Clear track!",
    'Barbórka': "St Barbara's Day",
    'Barbórka. Szczęść Boże górnikom!': "St Barbara's Day. Good luck to the miners!",
    'Odrzuć zmiany': 'Discard changes',
    'Nadpisz mimo to': 'Overwrite anyway',
    'Szukaj pliku…': 'Find a file…',
    'Wybierz plik z listy.': 'Pick a file from the list.',
    ' · model nie może zmieniać tego pliku, Ty możesz': ' · the model cannot change this file, you can',
    'Przywrócone niezapisane zmiany.': 'Unsaved changes restored.',
    'Plik zmienił się na dysku (np. zmienił go model). „Odrzuć zmiany” wczyta nową wersję, „Nadpisz mimo to” zapisze Twoją (starą zachowam w kopii).': 'The file changed on disk (the model may have changed it). “Discard changes” loads the new version, “Overwrite anyway” saves yours (a copy of the other is kept).',
    'Plik spoza projektu trafia do niego jako kopia. Do 10 plików, każdy do 8 MB (PDF do 40 MB).': 'A file from outside the project is copied into it. Up to 10 files, 8 MB each (PDF up to 40 MB).',
    'Model ma pytanie.': 'The model has a question.',
    'Zdecyduj sam': 'Decide yourself',
    'Model pyta: %s\nMożesz też wpisać własną odpowiedź i nacisnąć Enter.': 'The model asks: %s\nYou can also type your own answer and press Enter.',
    ' · pobieranie': ' · downloading',
    'Pliki': 'Files',
    'plik większy niż %d MB': 'file bigger than %d MB',
    'pytanie do Ciebie': 'a question for you',
    'Dzień Przytulania': 'Hug Day',
    'Dzień Przytulania. Przytul kogoś bliskiego.': 'Hug Day. Hug someone close.',
    'Dzień Wody': 'Water Day',
    'Dzień Wody. Zakręć kran.': 'Water Day. Turn off the tap.',
    'Dzień Backupu': 'Backup Day',
    'Dzień Backupu. Masz kopię swoich plików?': 'Backup Day. Do you have a copy of your files?',
    'Dzień Krótkofalowca': 'Amateur Radio Day',
    'Dzień Krótkofalowca. 73!': 'Amateur Radio Day. 73!',
    'Dzień Książki': 'Book Day',
    'Dzień Książki. Poczytaj coś dziś.': 'Book Day. Read something today.',
    'Dzień Europy': 'Europe Day',
    'Dzień Europy.': 'Europe Day.',
    'Dzień Pszczół': 'Bee Day',
    'Dzień Pszczół. Posadź coś kwitnącego.': 'Bee Day. Plant something that flowers.',
    'Dzień Ręcznika': 'Towel Day',
    'Dzień Ręcznika. Nie panikuj!': "Towel Day. Don't panic!",
    'Dzień Przyjaciela': 'Friendship Day',
    'Dzień Przyjaciela. Odezwij się do kogoś.': 'Friendship Day. Get in touch with someone.',
    'Pierwszy dzień lata': 'First day of summer',
    'Witaj, lato!': 'Hello, summer!',
    'Dzień Psa': 'Dog Day',
    'Dzień Psa. Czas na spacer!': 'Dog Day. Time for a walk!',
    'Dzień Emoji': 'Emoji Day',
    'Światowy Dzień Emoji :)': 'World Emoji Day :)',
    'Rocznica Powstania Warszawskiego': 'Warsaw Uprising anniversary',
    'Pamiętamy o Powstaniu Warszawskim.': 'We remember the Warsaw Uprising.',
    'Pierwszy dzień jesieni': 'First day of autumn',
    'Witaj, jesieni!': 'Hello, autumn!',
    'Dzień Zwierząt': 'Animal Day',
    'Światowy Dzień Zwierząt.': 'World Animal Day.',
    'Dzień Łącznościowca': 'Post and Telecom Day',
    'Dzień Łącznościowca i Pocztowca.': "Post and telecom workers' day.",
    'Dzień Administratora': 'SysAdmin Day',
    'Dzień Administratora. Działa? Nie ruszaj!': "SysAdmin Day. It works? Don't touch it!",
    'Popraw to': 'Fix this',
    'Zaznacz fragment, kliknij, dopisz co jest źle i naciśnij Enter': 'Select a fragment, click, add what is wrong and press Enter',
    'Popraw to w pliku %s, linie %d–%d:': 'Fix this in %s, lines %d–%d:',
    'Animacje w tle w dni świąt, każde święto ma własne. Nie zasłaniają tekstu.': 'Animations in the background on holidays, each holiday has its own. They do not cover the text.',
    'Ilość cząsteczek': 'Amount of particles',
    'Śnieg, serca, liście i reszta: w lewo mniej, w prawo więcej.': 'Snow, hearts, leaves and the rest: left for fewer, right for more.',
    'Tego pliku nie ma już na dysku. To niezapisana treść; „Zapisz” utworzy go od nowa.': 'This file is no longer on disk. This is the unsaved text; “Save” makes the file again.',
    'Przywrócone niezapisane zmiany, ale plik zmienił się od tamtej pory.': 'Unsaved changes restored, but the file has changed since then.',
    'Folderu .git nie edytuje się tutaj.': 'The .git folder is not edited here.',
    'To plik binarny, nie tekstowy.': 'This is a binary file, not text.',
    'Nie ma takiego pliku: %s': 'No such file: %s',
    'Plik jest za duży na edytor (ponad %.1f MB).': 'The file is too large for the editor (over %.1f MB).',
    'To nie jest tekst UTF-8: zapis tutaj mógłby go uszkodzić.': 'Not UTF-8 text: saving it here could damage it.',
    'edytor nie zapisał pliku': 'the editor did not save the file',
    'brak kopii sprzed zapisu': 'no copy from before the save',
    'zaznaczenie nie trafiło do pola czatu': 'the selection did not reach the chat box',
    'nazwa pliku nie jest odnośnikiem': 'the file name is not a link',
    '„Więcej” nie rozwija się': '“More” does not unfold',
    'trzeba mówić do mikrofonu': 'you have to speak into the microphone',
    'trzeba to zobaczyć na pulpicie': 'has to be seen on the desktop',
    'wymaga Twojego konta i klucza': 'needs your account and key',
    'to model decyduje, czy zapyta': 'the model decides whether to ask',
    'potrzebny jest Twój plik': 'needs a file of yours',
    'trzeba uruchomić program drugi raz': 'the program has to be started a second time',
    'trzeba je zobaczyć': 'they have to be seen',
    'Płynność animacji': 'Animation smoothness',
    '60 jest płynniejsze, ale mocniej obciąża procesor.': '60 is smoother but works the processor harder.',
    '%d klatek na sekundę': '%d frames a second',
    'Stój, gdy model pracuje': 'Rest while the model works',
    'Dekoracje zatrzymują się na czas odpowiedzi, a procesor zostaje dla modelu.': 'Decorations stop during an answer, leaving the processor to the model.',
    'animacje zatrzymasz w + → Motyw': 'stop animations in + → Theme',
    'model nie zapisał pliku projektu': 'the model did not save a design file',
    'brak szczegółów': 'no details',
    'płytka nie powstała: %s': 'no board was made: %s',
    'Płytki, modele i obrazy z ostatnich testów automatycznych': 'Boards, models and pictures from the last automatic tests',
    '**Pliki testów:** **Podgląd** → **Wyniki testów**\nDo wysłania (projekty, płytki, obrazki): `%s`': '**Test files:** **Preview** → **Test results**\nTo send (designs, boards, pictures): `%s`',
    'Nie zachowano plików testu: %s': "The test's files were not kept: %s",
    'Pliki testów: `%s` (nie spakowano: %s)': 'Test files: `%s` (not packed: %s)',
    'Czaty i pliki z poprzedniego przebiegu testów zostaną usunięte.': 'Chats and files from the previous test run will be removed.',
    'Opis sprzed sprawdzenia': 'Description from before the check',
    '⧉ kopiuj odpowiedź': '⧉ copy the answer',
    'Prośba o podsumowanie': 'Asked for a summary',
    '⚠ **PCB to wersja niedopracowana: mogą być błędy.** Przed zamówieniem sprawdź płytkę w KiCad.\n\n': '⚠ **PCB is an unfinished part: there may be errors.** Check the board in KiCad before ordering.\n\n',
    'PCB (niedopracowane)': 'PCB (unfinished)',
    'Wykryto pętlę (to samo czytane w kółko). Zatrzymano.': 'Loop detected (the same thing read over and over). Stopped.',
    'Aktualizacja ROADMAP.md i CLAUDE.md': 'Updating ROADMAP.md and CLAUDE.md',
    'Pytaj o zatwierdzenie': 'Ask for approval',
    'Pyta przed zmianą plików, uruchomieniem kodu i wejściem do internetu.': 'Asks before changing files, running code and going to the internet.',
    'Zatwierdzaj za mnie': 'Approve for me',
    'zatwierdzaj': 'approve',
    'Zmiany w plikach wchodzą same. O kod i internet nadal pyta.': 'File changes go in by themselves. Still asks about code and the internet.',
    'Uruchamiaj automatycznie': 'Run automatically',
    'Także testy, build i skrypty Blendera, gdy są odizolowane. O internet nadal pyta.': 'Also tests, builds and Blender scripts when they are isolated. Still asks about the internet.',
    'Niski': 'Low',
    'Testy i build bez izolacji, ruszają po Twojej zgodzie.': 'Tests and builds are not isolated and start after your consent.',
    'Wysoki': 'High',
    'Testy i build w bwrap: bez sieci, katalog domowy ukryty.': 'Tests and builds in bwrap: no network, home folder hidden.',
    'Chronione pliki i GAME_DESIGN.md są strzeżone w każdym trybie.': 'Protected files and GAME_DESIGN.md are guarded in every mode.',
    'Skrypty Blendera są izolowane zawsze, gdy działa bwrap.': 'Blender scripts are always isolated when bwrap works.',
    'Brak bwrap: sudo dnf install bubblewrap': 'bwrap is missing: sudo dnf install bubblewrap',
    'Uprawnienia: ': 'Permissions: ',
    'Co model może robić bez pytania i jak izolować kod': 'What the model may do without asking and how code is isolated',
    'Uprawnienia': 'Permissions',
    'Piaskownica: %s  ›': 'Sandbox: %s  ›',
    'Jak izolować kod?': 'How to isolate code?',
    'W piaskownicy: bez sieci i bez dostępu do katalogu domowego. Do projektu trafią tylko FBX i podgląd.': 'Sandboxed: no network and no access to your home folder. Only the FBX and the preview reach the project.',
    'Nie uruchomiono: poziom „Wysoki” wymaga działającego bwrap.': 'Not started: the “High” level needs a working bwrap.',
    'Skryptu nie uruchomiono: potrzebny Blender spoza Flatpaka i bwrap (sudo dnf install blender bubblewrap).': 'The script was not run: it needs a Blender other than Flatpak and bwrap (sudo dnf install blender bubblewrap).',
    'Jedna zgoda na ten prop: poprawki ruszą same, po %d nieudanych próbach zapytam.': 'One consent for this prop: fixes run by themselves; after %d failed tries I will ask.',
    'Po %d próbach skrypt nadal nie działa.\n': 'The script still fails after %d tries.\n',
    'Szybszy prompt w długim czacie': 'Faster prompt in a long chat',
    'Zostawia myślenie modelu z poprzednich zadań i notatki projektu z początku czatu, więc serwer nie czyta historii od nowa. Kontekst zapełnia się szybciej.': "Keeps the model's thinking from earlier tasks and the project notes from the start of the chat, so the server does not read the history again. The context fills up faster.",
    'Prop zapisany z błędami: %s\n%s': 'Prop saved with defects: %s\n%s',
    '↻ wygeneruj ten prop jeszcze raz': '↻ generate this prop again',
    'Nie ma już skryptu tego propa: %s': 'The script of this prop is gone: %s',
    'Skrypt Unity od Grafita ma nowszą wersję (kolidery). Zaktualizować?\n': "Grafit's Unity script has a newer version (colliders). Update it?\n",
    'Zaktualizuj': 'Update',
    'Błędy kompilacji (%d):\n%s': 'Compile errors (%d):\n%s',
    'Błędy kompilacji (%d) przekazane modelowi': 'Compile errors (%d) passed to the model',
    'Brak nowych błędów w %s': 'No new errors in %s',
    'Skompilować projekt w Unity (w tle, bez okna)?\nUnity uruchomi przy tym skrypty edytora z projektu.': "Compile the project in Unity (in the background, no window)?\nUnity runs the project's editor scripts while doing it.",
    'Unity kompiluje w tle…': 'Unity is compiling in the background…',
    'Unity nie działa w piaskownicy: wybierz poziom „Niski”.': 'Unity does not work in the sandbox: choose the “Low” level.',
    'Skompiluj': 'Compile',
    'Unity nie dokończył kompilacji. Szczegóły: %s': 'Unity did not finish compiling. Details: %s',
    'Unity kompiluje, Grafit czyta Editor.log.': 'Unity is compiling, Grafit reads Editor.log.',
    'Dodano. Przełącz się na Unity ten jeden raz; potem skompiluje sam.': 'Added. Switch to Unity this one time; after that it compiles by itself.',
    'Dodać skrypt, dzięki któremu Unity kompiluje bez przełączania okna?\n': 'Add a script that lets Unity compile without switching windows?\n',
}
