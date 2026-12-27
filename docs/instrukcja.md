# Grafit – instrukcja

[English version](manual.en.md) · skrót w aplikacji: **F1** · dla programisty: [budowa kodu](architektura.md)

Grafit to aplikacja do pracy z kodem i lokalnym modelem AI. Sam uruchamia `llama-server`, a model widzi tylko folder, który wybierzesz.

## Spis treści
1. [Instalacja](#instalacja)
2. [Pierwsze kroki](#pierwsze-kroki)
3. [Okno programu](#okno-programu)
4. [Modele i profile](#modele-i-profile)
5. [Czat](#czat)
6. [Zmiany w plikach i ochrona](#zmiany-w-plikach-i-ochrona)
7. [Projekt](#projekt)
8. [Rodzaje pracy: kod, prop 3D, UI, PCB](#rodzaje-pracy)
9. [Podgląd](#podgląd)
10. [Kolejka zadań](#kolejka-zadań)
11. [Testy automatyczne](#testy-automatyczne)
12. [Obrazy](#obrazy)
13. [Git, Terminal, Unity](#git-terminal-unity)
14. [Pluginy, internet, model sieciowy](#pluginy-internet-model-sieciowy)
15. [Pamięć karty, hibernacja, diagnostyka](#pamięć-karty-hibernacja-diagnostyka)
16. [Ustawienia](#ustawienia)
17. [Skróty, dane, kopia zapasowa](#skróty-dane-kopia-zapasowa)
18. [Gdy coś nie działa](#gdy-coś-nie-działa)

## Instalacja
**Wymagane:** Fedora, Python 3.10+, `python3-pyqt6`, `llama-server` z llama.cpp i model GGUF.

**Dodatkowe, według potrzeb:**

| Pakiet lub program | Do czego |
|---|---|
| `git` | strona Git |
| `bubblewrap` | piaskownica dla pluginów, propów i podglądu UI |
| `libsecret` | tokeny w portfelu systemowym |
| `python3-pyqt6-webengine` | podgląd makiet UI |
| KiCad | tryb PCB (biblioteki), ERC i DRC (KiCad 8+) |
| Blender | propy 3D |
| ComfyUI | obrazy |
| `python3-pywhispercpp`, `pipewire-utils` | dyktowanie |

**Z paczki RPM** (z zakładki Releases na GitHubie): `sudo dnf install ./grafit-<wersja>-1.noarch.rpm`

**Z repozytorium COPR** (aktualizacje razem z systemem): `sudo dnf copr enable <Twój-login>/grafit && sudo dnf install grafit`, później `sudo dnf upgrade`. Najpierw trzeba raz założyć projekt COPR (opis niżej).

### Założenie projektu COPR (raz, dla autora)
1. Zaloguj się na copr.fedorainfracloud.org kontem Fedory i utwórz projekt `grafit`, zaznaczając wersje Fedory, których używasz.
2. **Packages → New package → SCM**: Clone URL `https://github.com/kostek415contact-hash/Grafit.git`, sposób budowania **make srpm**, zaznacz automatyczne przebudowywanie.
3. **Settings → Integrations**: skopiuj adres webhooka. Na GitHubie: **Settings → Webhooks → Add webhook**, wklej go, typ `application/json`.
4. Pierwsze budowanie uruchom przyciskiem **Rebuild**.

Nową wersję `dnf` widzi dopiero po zmianie numeru wersji.

**Ze źródeł** (bez roota): `sh install.sh` w folderze projektu.

## Pierwsze kroki
1. Kliknij **Wybierz model** pod polem czatu. Model wczyta się sam. Modele pobierzesz w **Centrum modeli**.
2. Kliknij **Wybierz projekt** i wskaż folder. Model nie wyjdzie poza niego.
3. Napisz, co ma zrobić. **Ctrl+Enter** wysyła, **Ctrl+.** zatrzymuje.

Gdy Grafit nie znajdzie `llama-server`: **Ustawienia → Ogólne → Wykryj automatycznie** albo wskaż plik ręcznie.

Przy 8 GB VRAM zacznij od kontekstu 16 tys.

## Okno programu

Otwarte może być tylko jedno okno Grafit: ponowne uruchomienie pokazuje już działający program. W pasku bocznym rzadziej używane miejsca (Pluginy, Obrazy, Kolejka, Terminal, Monitor, Pobieranie) są pod **Więcej**.
- **Z lewej:** nowy czat, Centrum modeli, Pluginy, Obrazy, Git, Terminal, Monitor, Pobieranie, projekty i ostatnie czaty.
- **Na górze:** stan modelu, zużycie VRAM i RAM.
- **Pole czatu:** `+` dodaje plik lub obraz, mikrofon nagrywa, strzałka wysyła.
- **Przełączniki:**
  - **Uprawnienia** – co model może robić bez pytania i jak izolować kod (karta nad przyciskiem),
  - **Praca** – Auto, kod, prop 3D, UI albo PCB,
  - **Plan** – najpierw sam plan, bez zmian,
  - **Szukaj** – dostęp modelu do internetu,
  - **Narzędzia** – czy model może czytać i zmieniać pliki.
  Włączony przełącznik jest wypełniony i ma ✓.
- **Z prawej:** panel z zakładkami **Roadmapa**, **Zmiany** i **Podglądy**.

Ustawienia i inne strony otwierają się w tym samym oknie. **Esc** je zamyka.

## Modele i profile
**Centrum modeli** ma modele na tym komputerze i wyszukiwarkę Hugging Face. Pokazuje, czy model zmieści się w pamięci. Pobieranie można przerwać i wznowić, a plik jest sprawdzany sumą kontrolną.

**Koło zębate** przy modelu otwiera jego ustawienia. Każdy model ma własne **profile** (np. „Kodowanie”, „Długi kontekst”). Profil można dodać, skopiować, przemianować i usunąć. Pod ⓘ jest opis każdego pola.

**Eksport i import:** przycisk **⋯** obok profilu zapisuje go w `Dokumenty/Grafit/Profile/` albo dodaje stamtąd jako nowy profil (kliknij **Zapisz**, żeby został). Plik nigdy nie przenosi dodatkowych argumentów `llama-server`, adresu, portu ani ścieżek z komputera.

Najważniejsze pola:

| Pole | Znaczenie |
|---|---|
| Kontekst | ile tekstu model widzi naraz; więcej = więcej pamięci |
| Warstwy GPU | ile warstw liczy karta |
| Pamięć GPU | ręcznie albo z limitem VRAM (`--fit`) |
| Warstwy MoE na CPU | dla modeli MoE większych niż karta |
| Typ cache KV | `q8_0` oszczędza pamięć |
| Temperatura | 0,1–0,4 dla przewidywalnego kodu |
| Budżet rozumowania | limit myślenia po stronie serwera |
| Limit myślenia (tokeny) | przy kontekście: po tylu tokenach myślenia nad jednym krokiem Grafit pyta jeszcze raz, bez myślenia |
| Wizja, plik mmproj | czytanie obrazów |
| Dodatkowe argumenty | dowolne opcje `llama-server` |

**Usuwanie:** Centrum modeli → Na tym komputerze → kosz → **Usuń**. Plik znika z dysku na stałe.

## Czat
- **+** otwiera menu: plik z komputera (**Ctrl+U**), plik z projektu, stworzone pliki, zrzut ekranu (obszar albo cały), porównanie dwóch modeli, motyw, pluginy i internet.
- **Zrzut ekranu** robi Spectacle: Grafit chowa okno, Ty zaznaczasz, obraz trafia do wiadomości (model musi mieć wizję).
- **@** dodaje plik z projektu, **/** pokazuje komendy.
- **⧉ kopiuj** nad blokiem kodu wkłada kod do schowka.
- Pliki i obrazy można przeciągnąć albo wkleić (Ctrl+V). Do obrazów model musi mieć wizję.
- Czat pokazuje, co model myśli, czego używa i co zmienia. Strzałka zwija bloki.
- **edytuj** pod Twoją wiadomością, **odpowiedz jeszcze raz** pod odpowiedzią. Zmiany w plikach z poprzedniej próby zostają.
- Przycisk z **tok/s** pod odpowiedzią otwiera statystyki: czasy, tokeny, prompt, kontekst, powód zatrzymania.
- Gdy model pracuje, możesz oglądać inne czaty. Baner „Wróć do niego” przenosi z powrotem.
- **Długie myślenie:** po przekroczeniu limitu (domyślnie 6000 tokenów na krok) Grafit pyta jeszcze raz bez myślenia.
- **Długi czat:** starsza część jest zastępowana dla modelu streszczeniem (automatycznie lub przyciskiem „Streść”). Na ekranie i na dysku zostaje całość. Licznik **kontekst** w prawym dolnym rogu pokazuje zajęcie na bieżąco.
- Ołówek nad listą czatów (lub dwuklik) zmienia nazwę, lupa szuka w treści. **Zapisz czat** tworzy plik `.md` w Dokumentach.

**Pytania od modelu.** Gdy coś jest niejasne, model może zadać pytanie z 2–4 odpowiedziami do kliknięcia. Możesz też wpisać własną odpowiedź i nacisnąć Enter. „Zdecyduj sam” oddaje wybór modelowi.

**PDF.** Noty katalogowe i instrukcje w PDF dodasz tak jak inne pliki (`@nota.pdf` albo **+**); model czyta ich tekst stronami. Potrzebny jest `poppler-utils`. Skan bez tekstu dołącz jako zrzut ekranu.
- **⧉ kopiuj odpowiedź** kopiuje całą odpowiedź: opis pracy i, gdy po sprawdzeniu były poprawki, także ich opis.

## Edytor plików

**Pliki** w pasku bocznym: lista plików projektu z wyszukiwaniem i edytor w tym samym oknie. **Ctrl+S** zapisuje, poprzednia wersja trafia do `.grafit/backups/editor/`. Niezapisany tekst nie ginie po zamknięciu strony (plik ma kropkę ●). Jeśli plik w międzyczasie zmienił się na dysku, program zapyta przed nadpisaniem. Pliki chronione przed modelem Ty możesz edytować.

**Popraw to:** zaznacz fragment, kliknij, dopisz w czacie co jest źle i naciśnij Enter. Nazwy plików w czacie są klikalne i otwierają edytor (`Player.cs:12` od razu na linii 12).

## Zmiany w plikach i ochrona
- **Uprawnienia: pytaj** – każda zmiana czeka na Twoją zgodę w panelu z prawej.
- **Uprawnienia: zatwierdzaj** – zmiany zapisują się od razu, także po użyciu internetu. Treść ze strony może próbować sterować modelem, więc po pracy z siecią przejrzyj zmiany.
- **Uprawnienia: automatycznie** – jak wyżej, a skrypty Blendera ruszają bez pytania, gdy działa `bwrap`. Testy i build też, ale tylko przy piaskownicy **Wysoki**. Nie działa to w czacie, w którym był tekst z internetu.
- **Piaskownica: Niski** – testy i build ruszają bez izolacji, po Twojej zgodzie. **Wysoki** – działają w `bwrap`: bez sieci, katalog domowy ukryty, `.git`, `.grafit`, a w Unity `Assets`, `ProjectSettings` i `Packages` tylko do odczytu. Polecenie, które pobiera paczki z sieci albo pisze w tych folderach, wtedy nie przejdzie.
- Skrypt Blendera pisze tylko do katalogu tymczasowego, bez dostępu do katalogu domowego; do projektu trafiają FBX i podgląd. Bez `bwrap` albo z samym Blenderem z Flatpaka skrypt w ogóle się nie uruchamia. Na jeden prop zgadzasz się raz na czat: poprawki ruszają same, a po 3 nieudanych próbach Grafit pyta.
- **Cofanie:** pojedynczą zmianę albo „Cofnij całe zadanie” w panelu Zmiany. **Ustawienia → Punkty przywracania** przywracają pliki sprzed wybranego polecenia, także po restarcie (30 ostatnich).

**Model nigdy nie zmieni** (nawet za Twoją zgodą):
- folderów `.git`, `.grafit`, `.kod`,
- w Unity: scen, prefabów, `.meta`, `.asset`, materiałów, animacji, kontrolerów i `ProjectSettings`.

Własne blokady dodasz w `.grafit/rules.json` w projekcie:

```json
{
  "protected": ["config/secret.json", "vendor/**"],
  "readonly": ["docs/**"],
  "ignore_dirs": ["dist", "build"]
}
```

Lista w pliku **zastępuje** domyślną, więc zostaw w niej potrzebne wcześniejsze wpisy. Twardych blokad powyżej nie da się wyłączyć.

**Pamięć projektu:** gdy model ustali coś ważnego (polecenie, zasadę, pułapkę), może dopisać to do `CLAUDE.md` w sekcji „Ustalenia”. Zawsze czeka to na Twoją zgodę, także w trybie auto. W kolejce zadań i porównaniu takie wpisy są odrzucane.

## Projekt
- Model czyta i zmienia tylko pliki w wybranym folderze.
- `CLAUDE.md` (albo `PROJECT.md`, `AGENTS.md`), `ROADMAP.md` i `GAME_DESIGN.md` trafiają do poleceń dla modelu. `API_SUMMARY.md` aktualizuje się sam.
- Po zadaniu, które zmieniło pliki, model robi dodatkowy krok i uzupełnia `ROADMAP.md`, a `CLAUDE.md` tylko gdy zmieniły się zasady lub budowa projektu (chyba że zrobił to sam). W trybie „Uprawnienia: pytaj” czeka to na zgodę. `GAME_DESIGN.md` zmienia się tylko przy zmianie mechaniki gry i zawsze czeka na zgodę, w każdym trybie. Wyłącza się to razem z tworzeniem notatek w ustawieniach projektu.
- **Szybszy prompt w długim czacie** (Ustawienia → Aplikacja, domyślnie włączone): serwer pamięta przeczytany początek rozmowy tylko wtedy, gdy się nie zmienia. Dlatego Grafit zostawia myślenie z poprzednich zadań, a `ROADMAP.md` i `CLAUDE.md` wysyła w wersji z początku czatu. Po ręcznej zmianie zasad zacznij nowy czat. Gdy brakuje miejsca, najpierw wypada stare myślenie.
- Zadania z `ROADMAP.md` (sekcja „Teraz”) widać nad polem czatu.
- **Testy i build:** ustaw polecenia w ustawieniach projektu. Po zmianie Grafit pyta, czy je uruchomić. Błędy wracają do modelu (do 3 prób). Testy wykonują kod projektu, więc najpierw czytaj zmiany.
- Jedno polecenie to najwyżej 25 kroków narzędzi.

## Rodzaje pracy
**Praca: Auto** rozpoznaje rodzaj z Twojej wiadomości. Możesz też wybrać ręcznie. To, czego zabraniasz („nie uruchamiaj Blendera”), nie wpływa na wybór, a zadanie o plikach źródłowych (np. `.cs`) zostaje trybem kod.

- **Kod** – zwykła praca z plikami.
- **Prop 3D** – model pisze skrypt Blendera (`Tools/Props/`). Po Twojej zgodzie powstaje FBX i podgląd; dla Unity także skrypt tworzący prefaby.
  - Pod gotowym propem jest **↻ wygeneruj ten prop jeszcze raz**: uruchamia zapisany skrypt ponownie, bez modelu. Po udanym generowaniu stare pliki propa są zastępowane (kopia FBX zostaje w `.grafit/backups`, pliki `.meta` Unity zostają).
  - Po eksporcie Grafit szuka ścian leżących na tej samej płaszczyźnie (migotałyby w grze) i odsyła je modelowi do poprawy.
  - Obiekt z „Collider” w nazwie jest w FBX, ale nie w podglądzie. Skrypt prefabów w `Assets/Editor` robi z niego w Unity Box Collider; gdy masz starszą wersję skryptu, Grafit zapyta o aktualizację. Gotowych prefabów skrypt nie nadpisuje – stary usuń i zbuduj od nowa.
- **UI** – makieta HTML w `Tools/UI/` z podglądem w czacie (bez JavaScriptu i sieci).
- **PCB** – model opisuje układ w `Tools/PCB/*.json`. Grafit sprawdza footprinty, pady i nazwy pinów w bibliotekach KiCad, a potem zapisuje w `pcb/` netlistę, schemat (`.kicad_sch`), listę części, tabelę połączeń i płytkę `.kicad_pcb` ze ścieżkami.

**Pliki produkcyjne:** w widoku **Podgląd** wybierz płytkę i kliknij **Pliki produkcyjne**. W folderze płytki powstaje `produkcja/`:
- `…-gerber.zip` – gerbery i wiercenia do wysłania do fabryki,
- `…-pozycje.csv` – położenie części (montaż),
- `…-zakupy.csv` – lista części do zamówienia, z kolumną „Z zapasem”.

Z KiCad 8+ Grafit najpierw uruchamia DRC i ostrzega o błędach. Lista zakupów nie ma numerów sklepowych: części dobierasz sam.

**ERC i DRC** (KiCad 8+) uruchamiają się same po zrobieniu płytki. Błędy schematu (ERC) wracają do modelu, najwyżej 3 razy. Błędy płytki (DRC) dostajesz w czacie: układ ścieżek robi Grafit, więc model ich nie poprawi.

**Schemat:** małe sieci sygnałowe (do 6 pinów) są narysowane przewodami. Zasilanie, duże sieci i połączenia, których nie da się czysto poprowadzić, łączą etykiety z nazwami sieci. Gdy zapiszesz go w KiCad, Grafit już go nie nadpisze.

**Gotowe bloki**, które model dodaje zamiast projektować je od nowa:

| Blok | Co to jest | Porty |
|---|---|---|
| `usb_c` | gniazdo USB-C (USB 2.0) z rezystorami CC | VBUS, GND, DP, DM |
| `usb_uart` | konwerter USB–UART CH340C na 3,3 V | 3V3, GND, DP, DM, TXD, RXD, DTR, RTS |
| `auto_reset` | automatyczne wejście w bootloader (ESP) | DTR, RTS, EN, IO0 |
| `ldo_3v3` | zasilanie 3,3 V (AMS1117-3.3) | VIN, 3V3, GND |
| `led` | dioda LED z rezystorem | IN, GND |
| `button_reset` | przycisk z podciągnięciem i kondensatorem | SIG, 3V3, GND |

**Ważne przy PCB:** to wersja niedopracowana i mogą być błędy. sprawdzanie wyłapuje tylko oczywiste błędy (np. sieć `IO5` na pinie `IO16`, zamienione D+ i D−, odwróconą diodę LED). Nie mówi, czy układ działa. Przed zamówieniem sprawdź schemat z kartami katalogowymi i uruchom DRC. Przy 230 V ścieżki prowadzisz sam.

Przycisk **Sprawdź w KiCad** uruchamia ERC i DRC (KiCad 8+), gdy w projekcie są pliki KiCad, także te wygenerowane.

**Lepsze ścieżki (Freerouting):** pobierz `freerouting.jar` z github.com/freerouting/freerouting, zainstaluj Javę i wskaż plik w **Ustawienia → Narzędzia**. Grafit prowadzi wtedy płytkę jeszcze raz tym programem i bierze jego wynik tylko, gdy połączył wszystko. Sprawdzone z wersjami 1.9.0 i 2.0.1 oraz KiCad 7. Wersja 1.9 pokazuje na chwilę swoje okno.

## Podgląd
**Podgląd** w pasku po lewej to duży widok w tym samym oknie: płytki, schematy, modele 3D i obrazy z projektu. Filtr u góry wybiera rodzaj.

- **Płytki i obrazy:** kółko powiększa, przeciąganie przesuwa, dwuklik pokazuje całość.
- **Modele 3D** (OBJ, STL): przeciąganie obraca, prawy przycisk przesuwa, kółko powiększa. **Siatka** pokazuje trójkąty. To prosty widok bez tekstur i świateł ze sceny.
- **FBX:** nowe propy dostają model do obracania od razu. Starsze przerobisz przyciskiem **Przygotuj model 3D** (potrzebny Blender).
- **Płytka w 3D** (przy płytce): laminat, miedź, otwory i elementy jako bryły. Wysokości są przybliżone.
- Na dole napiszesz, co poprawić; **Do czatu** wstawia to z nazwą pliku do pola czatu.

Mała wersja podglądu zostaje w panelu z prawej; **⤢** otwiera duży widok.

## Kolejka zadań
**Kolejka zadań** w pasku po lewej: dopisz zadania i kliknij **Uruchom kolejkę**. Model robi je po kolei, każde w osobnym czacie i w projekcie, który był otwarty przy dodawaniu.

- Zmiany w plikach wchodzą bez pytania. Cofniesz je w **Ustawienia → Punkty przywracania**.
- Pliki chronione zostają zablokowane. Internet jest wyłączony. Na inne pytania odpowiedź brzmi „nie”.
- Testy projektu i Blender działają tylko po zaznaczeniu pola, bo uruchamiają kod napisany przez model.
- Komputer nie zasypia w trakcie. Można na koniec uśpić model. Na jedno zadanie jest najwyżej 30 minut.
- Na końcu dostajesz raport: co zrobione, co nie i jakie pliki się zmieniły. „Zrobione” znaczy, że model skończył, a nie że wynik jest dobry.

**O wybranej godzinie:** ustaw godzinę i kliknij **Uruchom o tej godzinie**. Grafit musi być otwarty, a komputer włączony (Grafit nie pozwala mu zasnąć). Model wczyta się sam, jeśli był wybrany.

## Porównanie modeli
**+ → Porównaj dwa modele…**: wybierz dwa modele i opisz zadanie. Każdy model pracuje po kolei na osobnej kopii projektu, więc Twoje pliki się nie zmieniają. Na końcu w czacie są czas, tokeny, tok/s, zmienione pliki, odpowiedzi i foldery kopii. Jakość oceniasz sam.

Kopia pomija m.in. `.git`, `Library`, `build` i `node_modules`; limit to 500 MB. Trzymane jest 5 ostatnich porównań. Internet i uruchamianie kodu są wyłączone.

## Testy automatyczne
**Ustawienia → Testy → Testuj automatycznie**, potem **Wszystkie**, **Bez modelu** albo **Tylko PCB**. Testy z internetem włączasz osobno. Całość z modelem może trwać kilka godzin.

Prawie cała lista z `docs/testy.md` działa sama. Ręcznie zostają: dyktowanie, zasobnik i powiadomienia, model sieciowy, kolejka zadań. Testy, którym brakuje programu (Blender, ComfyUI, KiCad), są pominięte z powodem.

Testy działają w osobnym folderze `~/Grafit-test-auto`, tworzonym od nowa. Zmiany są automatyczne, a część testów uruchamia kod napisany przez model. Przycisk stop przerywa całość. Raport zaczyna się od błędów. Wygląd i jakość tekstów oceniasz sam.

Pliki, które zrobiły testy automatyczne z modelem, zostają w folderze `Grafit-test-auto-wyniki` w katalogu domowym: obejrzysz je w **Podgląd → Wyniki testów**, a zip obok można komuś wysłać. Następny przebieg testów usuwa te pliki i czaty z poprzedniego, więc zip wyślij albo skopiuj przed nim.

## Obrazy
- **Tworzenie:** opis po angielsku i **Generuj**. Model językowy jest na ten czas usypiany.
- **Modele:** osobne centrum modeli obrazów. **Użyj** wybiera model i ustawia rozmiar, kroki i CFG.

Potrzebne jest ComfyUI (domyślnie `~/ComfyUI`, zmiana w **Ustawienia → Narzędzia**).

## Git, Terminal, Unity
**Git:** zaznacz pliki i kliknij **Zapisz zmiany** (commit). **Wyślij** i **Pobierz** są widoczne, gdy projekt ma serwer. W **Gałęzie i opcje** tworzysz, scalasz i usuwasz gałęzie. **Przegląd przez model** przed commitem: model czyta zaznaczone zmiany w nowym czacie i wskazuje błędy, niczego nie zmieniając. **Cofnij zmiany w pliku** zostawia kopię w `.grafit/backups/git`. Wszystko tylko po Twoim kliknięciu.

**Terminal:** Twoje polecenia w folderze projektu. Model nie ma do niego dostępu. **Przekaż wynik modelowi** wstawia wynik do czatu. Programy, które o coś pytają (np. `sudo`), tu nie zadziałają.

**Unity po zmianie skryptów:**

- **Edytor otwarty:** Grafit może dodać (za zgodą, raz) skrypt `Assets/Editor/GrafitRefresh.cs`, dzięki któremu Unity kompiluje bez przełączania okna. Po dodaniu przełącz się na Unity ten jeden raz. Bez skryptu przełącz się na Unity sam.
- **Edytor zamknięty:** Grafit pyta, czy skompilować projekt w tle. Unity uruchamia przy tym skrypty edytora z projektu, dlatego potrzebna jest zgoda. Nie działa to z piaskownicą „Wysoki”. Własna komenda testów lub builda ma pierwszeństwo.

Błędy kompilacji Grafit czyta z nowszego z logów: `Logs/Editor.log` w projekcie albo `~/.config/unity3d/Editor.log`, i pyta, czy przekazać je modelowi. **Błędy z gry** pokazuje błędy kompilacji, a gdy ich nie ma – błędy z trybu Play.

## Pluginy, internet, model sieciowy
**Pluginy:** format Claude Code (komendy, umiejętności, agenci, serwery MCP, hooki). Serwery MCP i hooki działają dopiero po włączeniu na stronie pluginu. To obcy kod. Programy lokalne działają w piaskownicy: folder domowy jest ukryty, projekt tylko do odczytu, hooki bez internetu. Czytane są też `.claude/commands` i `.claude/skills` z projektu i katalogu domowego.

**Internet** (domyślnie wyłączony, **Ustawienia → Internet**): pytanie przy każdym zapytaniu albo lista dozwolonych domen. Domyślnie szuka przez DuckDuckGo, można podać własny SearXNG. Adresy lokalne są blokowane. Gdy wyszukiwarka odmawia, Grafit robi 10 minut przerwy.

**Model sieciowy** (opcjonalny): API zgodne z OpenAI. Treść czatu i fragmenty plików wychodzą wtedy z komputera.

## Pamięć karty, hibernacja, diagnostyka
- **Monitor:** wykresy GPU, VRAM, RAM i CPU.
- **Hibernacja:** model zwalnia pamięć i zapisuje cache na dysk. Może to robić sam, gdy uruchomisz program z listy obserwowanych (np. grę lub Unity).
- **Ustawienia → Diagnostyka:** programy na karcie, pomiar profilu (tok/s) i statystyki.
- **Ustawienia → Logi:** komunikaty `llama-server`.

## Ustawienia
| Strona | Co tam jest |
|---|---|
| Ogólne | `llama-server`, powiadomienia, zasobnik, opisy commitów |
| Kontekst | streszczanie długich czatów |
| Wygląd | motyw, kolory, czcionka, język, widok kroków i myślenia |
| Narzędzia | ścieżki Blendera i ComfyUI |
| Internet, Model sieciowy | dostęp do sieci |
| Aktualizacje, Co nowego | nowe wersje i lista zmian |
| Dyktowanie | czego brakuje, pobranie modelu mowy |
| Punkty przywracania, Kopia zapasowa | cofanie i kopie |
| Diagnostyka, Logi, Testy | sprawdzanie programu |

**Aktualizacje** instalują się tylko po kliknięciu. Przy instalacji z RPM Grafit pobiera paczkę i pokazuje komendę.

**Dyktowanie:** `sudo dnf install python3-pywhispercpp pipewire-utils`, potem **Ustawienia → Dyktowanie → Pobierz model mowy** (ok. 500 MB). Nagranie nie wychodzi z komputera i jest kasowane po zamianie na tekst.

**Dekoracje świąteczne** w trybie „Automatycznie” pojawiają się same w dni świąt: Sylwester i Nowy Rok, Trzech Króli, tłusty czwartek, walentynki, Dzień Kobiet, pierwszy dzień wiosny, prima aprilis, Dni Babci i Dziadka, pizzy, kota, mężczyzn, liczby π, czekolady, Ziemi, flagi, strażaka, elektryka, energetyka, kawy, nauczyciela, kundelka, przytulania, wody, backupu, krótkofalowca, książki, Europy, pszczół, ręcznika, przyjaciela, lata, psa, emoji, rocznica Powstania, jesieni, zwierząt, łącznościowca, administratora, kolejarza, Barbórka, ostatki, Popielec, Niedziela Palmowa, Wielkanoc, śmigus-dyngus, majówka, Dzień Matki, Dzień Dziecka, Zielone Świątki, Boże Ciało, Dzień Ojca, 15 sierpnia, Dzień Programisty, Dzień Chłopaka, Halloween, Wszystkich Świętych i Zaduszki, 11 listopada, andrzejki, mikołajki i Boże Narodzenie (1 grudnia – 5 stycznia). Są rysowane w tle, pod tekstem; suwak **Ilość cząsteczek** ustawia, ile ich jest (5–300%, domyślnie 25%), a **Płynność animacji** to 30 albo 60 klatek na sekundę (domyślnie 30; 60 bierze około dwa razy więcej procesora). Przełącznik **Stój, gdy model pracuje** (domyślnie wyłączony) zatrzymuje dekoracje na czas odpowiedzi. W **Ustawienia → Wygląd** wybierasz „Automatycznie” albo „Wyłączone”; szybki wyłącznik jest w **+ → Motyw**. Animacje stają, gdy okno jest zminimalizowane albo pracujesz w innym programie, i nie przeszkadzają w klikaniu.

## Skróty, dane, kopia zapasowa
| Klawisze | Działanie |
|---|---|
| Ctrl+Enter | wyślij |
| Ctrl+N | nowy czat |
| Ctrl+U | plik z komputera |
| Ctrl+F | szukaj w czatach |
| Ctrl+. | stop |
| Ctrl+R | odpowiedz jeszcze raz |
| Ctrl+Shift+A / Ctrl+Shift+R | zatwierdź / odrzuć zmianę |
| F1 | instrukcja |

| Dane | Gdzie |
|---|---|
| ustawienia i profile | `~/.config/grafit` |
| czaty, model mowy | `~/.local/share/grafit` |
| kopie zapasowe | `Dokumenty/Grafit/Kopie` |
| kopie plików, punkty przywracania, reguły | `.grafit/` w projekcie |

**Kopia zapasowa** obejmuje ustawienia, profile i czaty. Nie ma w niej tokenów ani kluczy.

## Gdy coś nie działa
- **Model się nie wczytuje:** zajrzyj do **Logów**. Najczęściej brakuje pamięci: zmniejsz kontekst.
- **Odpowiedź długo się nie zaczyna:** pasek stanu pokazuje procent czytania promptu. Długi czat czyta się dłużej.
- **Model źle używa narzędzi:** spróbuj trybu **Plan** albo większego modelu.
- **Obraz nie działa w czacie:** obok modelu musi być **Widzi obrazy**.
- **Dyktowanie:** strona **Dyktowanie** mówi, czego brakuje.
- **Zgłaszanie błędu:** **Ustawienia → Testy** ma listę testów i zapisuje raport.
