# Zmiany w Grafit

## 1.0.21

- **Licznik kontekstu** zmienia się na bieżąco (w trakcie czytania promptu i pisania odpowiedzi), a nie dopiero po odpowiedzi

## 1.0.20

- **Streszczanie długiego czatu jest dużo szybsze:** prośba o streszczenie idzie na końcu czatu, który model ma już w pamięci, zamiast jako nowy, długi tekst do przeczytania od zera

## 1.0.19

- **Auto tryb pracy:** to, czego polecenie zabrania („nie uruchamiaj Blendera”, „bez generowania FBX”), nie wybiera już trybu, a zadanie o plikach źródłowych (np. `.cs`) zostaje trybem kod

## 1.0.18

- **Czat:** po sprawdzeniu (testy, build, Unity) opis wykonanej pracy nie jest już zwijany, a „kopiuj odpowiedź” kopiuje go razem z opisem poprawek

## 1.0.17

- Instrukcja uzupełniona o zmiany z wersji 1.0.13–1.0.16 (propy, kolidery, kompilacja Unity)

## 1.0.16

- **Unity po zmianie skryptów:** gdy edytor jest zamknięty, Grafit może skompilować projekt w tle (za zgodą) i oddać błędy modelowi; gdy jest otwarty, mały skrypt w `Assets/Editor` (dodawany za zgodą) każe mu skompilować bez przełączania okna

## 1.0.15

- **Unity:** Grafit czyta też `Logs/Editor.log` z folderu projektu (wybiera nowszy log) – wcześniej pisał „brak błędów”, choć projekt się nie kompilował
- **„Błędy z gry”** pokazuje teraz także błędy kompilacji

## 1.0.14

- **Propy:** pod gotowym propem jest „↻ wygeneruj ten prop jeszcze raz” – uruchamia skrypt ponownie bez pytania modelu (wcześniej Blender ruszał tylko po zmianie skryptu); po udanym generowaniu stare pliki propa są usuwane (kopia FBX zostaje w `.grafit/backups`)
- **Kolidery:** obiekt z „Collider” w nazwie staje się w Unity prawdziwym koliderem (skrypt w `Assets/Editor` – Grafit zapyta o jego aktualizację) i nie zasłania już podglądu

## 1.0.13

- **Podgląd 3D:** części przylegające do powierzchni nie wyglądają już jak kratka z trójkątów
- **Propy:** po eksporcie Grafit szuka ścian leżących na tej samej płaszczyźnie (migotałyby w Unity) i odsyła je modelowi do poprawy

## 1.0.12

- „Praca: auto” nie wybiera już PCB dla modelu 3D tylko dlatego, że w opisie jest słowo „płytka”

## 1.0.11

- **Szybszy prompt w długim czacie:** przy nowej wiadomości model nie powinien już czytać od nowa poprzedniego zadania. Grafit zostawia wcześniejsze „myślenie”, a notatki projektu (ROADMAP.md, CLAUDE.md) bierze z początku czatu. Wyłącznik w Ustawieniach → Aplikacja

## 1.0.10

- **Propy:** jedna zgoda na prop (poprawki ruszają same, po 3 nieudanych próbach pytanie do Ciebie)
- Skrypt Blendera nie uruchamia się bez piaskownicy: potrzebny `bwrap` i Blender spoza Flatpaka

## 1.0.9

- **Uprawnienia:** nowa karta zamiast „Zmiany: pytaj / auto”: pytaj, zatwierdzaj za mnie, uruchamiaj automatycznie, oraz piaskownica Niski / Wysoki dla testów i builda
- **Poprawka bezpieczeństwa:** skrypt Blendera mógł zmienić pliki (np. `.prefab`) w folderze propów i odczytać Twoje pliki. Teraz pisze tylko do katalogu tymczasowego, a katalog domowy jest dla niego ukryty

## 1.0.8

- Po aktualizacji ROADMAP.md i CLAUDE.md opis zadania nie zwija się: zostaje na końcu, a „kopiuj odpowiedź” kopiuje właśnie jego. Krok z notatkami jest zwinięty nad nim.

## 1.0.7
- **GAME_DESIGN.md** jest uzupełniany, gdy zadanie zmienia mechanikę gry, i zawsze czeka na Twoją zgodę, także przy „Zmiany: auto”

## 1.0.6
- **Czytanie tego samego w kółko:** w długiej rozmowie model tracił to, co właśnie przeczytał, i czytał od nowa (błąd od 1.0.4). Teraz świeże wyniki zostają, a powtarzane czytanie jest zatrzymywane
- **ROADMAP.md i CLAUDE.md** są aktualizowane po zadaniu, które zmieniło pliki (CLAUDE.md tylko gdy zmieniły się zasady lub budowa projektu); w trybie „Zmiany: pytaj” nadal czekają na zgodę
- **Kopie zapasowe Grafit nie trafiają już do `API_SUMMARY.md`, wyszukiwania i listy plików** (w projektach z regułami zapisanymi przez starszą wersję zapychały kontekst)

## 1.0.5
- **Ustawienia zostają po aktualizacji i ponownym uruchomieniu:** ilość i płynność animacji, ich wstrzymanie, historia pobierania oraz „Zmiany: auto”

## 1.0.4
- **Długie zadania:** model znacznie rzadziej czyta całą rozmowę od nowa (dłuższe „Przetwarzam prompt”) po zapełnieniu kontekstu; starsze wyniki narzędzi są usuwane większymi porcjami

## 1.0.3
- **Pole wiadomości** ma właściwą wysokość także przy innej czcionce (było o linię za niskie i nie przeszło budowanie na GitHubie)

## 1.0.2
- **Czat otwiera się na końcu rozmowy.** Zdarzało się, że po uruchomieniu widok stawał na początku

## 1.0.1
- **Pole wiadomości** rośnie razem z tekstem (do około 40% wysokości okna), więc długie polecenie widać w całości

## 1.0.0
Pierwsze pełne wydanie Grafit.

- **Kodowanie z lokalnym modelem:** czat, narzędzia do plików, zatwierdzanie zmian, punkty przywracania, testy po zmianie
- **Modele:** pobieranie, ustawienia i profile dla każdego modelu, hibernacja, monitor
- **Prop 3D, UI, obrazy**, pluginy, internet za zgodą, automatyczne testy programu
- **PCB to wersja niedopracowana: mogą być błędy** w połączeniach, rozmieszczeniu i ścieżkach. Przed zamówieniem sprawdź płytkę w KiCad

## 0.32.10
- **Ustawienia:** „Limit myślenia” jest przy kontekście w ustawieniach modelu (osobno dla każdego profilu)
- **Powiadomienie** „Odpowiedź gotowa” pojawia się dopiero, gdy skończą się też płytka, sprawdzenia i poprawki
- **PCB:** części dopisane drugi raz obok gotowego bloku oraz części bez żadnego połączenia to błąd, który model musi poprawić

## 0.32.9
- **Czat:** długa odpowiedź jest odświeżana rzadziej, żeby okno nie stawało. Lista zmian nie zwija się w trakcie pracy, a tekst do kopiowania nie zapełnia pamięci


## 0.32.8
- **Czat:** przycisk „kopiuj odpowiedź” i kopiowanie raportów. Gdy praca kończy się bez słowa (np. limit kroków), model dostaje jedną prośbę o podsumowanie. Długa lista zmian jest zwinięta
- **PCB:** błędy ERC wewnątrz gotowych bloków nie wracają do modelu. Nóżki symbolu, których nie ma w obudowie, są oznaczane jako nieużywane

## 0.32.7
- **Czat:** nieudane sprawdzenie i poprawka mieszczą się w jednej odpowiedzi, z jedną listą zmian i jednym licznikiem tok/s na końcu. Opis sprzed sprawdzenia zwija się pod strzałką

## 0.32.6
- **PCB:** przy nieistniejącej obudowie model dostaje podobne nazwy z KiCad. Przy zwartej części z dwiema nóżkami dostaje wskazówkę, z której sieci ją usunąć
- **Testy i kolejka zadań:** zatrzymanie przez zabezpieczenie przed pętlą to niezaliczony punkt z opisem, a nie „przerwane przez Ciebie”. Następne punkty wykonują się dalej

## 0.32.5
- Poprawione: po nieudanym sprawdzeniu (np. płytki) model kontynuuje to samo zadanie. Dostaje przypomnienie, o co prosiłeś, a w czacie nie zaczyna się nowa odpowiedź

## 0.32.4
- Poprawione: **Podgląd → Wyniki testów** nie działał po kliknięciu, tak samo przycisk **Siatka** w widoku 3D
- Poprawione: wbudowane złącze USB-C dawało błąd z nowszymi bibliotekami KiCad
- **PCB:** zamieniona cewka i styk przekaźnika SRD to teraz błąd; model dostaje opis nóżek
- **Obrazy:** bez wybranego modelu brany jest najpierw plik .safetensors
- **Prop 3D i PCB:** dokładniejsze wskazówki dla modelu (wymiary kostki, zaciski śrubowe)

## 0.32.3
- Poprawione: nowy przebieg testów automatycznych startuje na czysto. Czaty i zachowane pliki z poprzedniego są usuwane

## 0.32.2
- **Wyniki testów:** pliki z każdego testu są zachowywane (dotąd kasował je następny). Widać je w **Podgląd → Wyniki testów**, a obok powstaje zip do wysłania
- Poprawione: prośba o mebel lub przedmiot (np. stolik, półkę, krzesełko) włącza tryb Prop 3D
- **PCB:** złącza szpilkowe opisane słowami są znajdowane w bibliotece KiCad
- **Testy automatyczne:** raport mówi, dlaczego płytka nie powstała
- **Obrazy:** błąd ComfyUI pokazuje przyczynę i nazwę modelu

## 0.32.1
- Poprawione: animacje zamierały, gdy model pracował. Przełącznik **Stój, gdy model pracuje** jest teraz domyślnie wyłączony
- Ten przełącznik jest też w **+ → Motyw**, a podczas pierwszych trzech odpowiedzi przypomina o nim dolny pasek

## 0.32.0
- **Mniejsze zużycie procesora:** dekoracje stoją, gdy model pracuje (można wyłączyć), a śnieg i fajerwerki rysują się oszczędniej
- **Płynność animacji:** w Ustawieniach (wygląd) do wyboru 30 albo 60 klatek na sekundę, domyślnie 30. 60 jest płynniejsze, ale dekoracje biorą około dwa razy więcej procesora

## 0.31.0
- **Płynniejsze animacje:** 30 klatek na sekundę zamiast 15, sanie i płatki nie skaczą
- **Ilość cząsteczek**: suwak sięga 300%. To, co w 0.29.0 było przy 300%, jest teraz przy 80%, więc na końcu skali jest dużo więcej

## 0.30.0
- Poprawione: tuż po włączeniu komputera tekst wiadomości w czacie mógł być pusty
- **Ilość cząsteczek** ma nową skalę: 5–100%. Dawne 300% to teraz 80%, a 100% daje jeszcze więcej; domyślnie 25% (tyle co dotąd)

## 0.29.0
- **Ilość cząsteczek** w Ustawieniach → Wygląd: od 25% do 300%
- Edytor: szkic nie ginie, gdy plik usunięto albo zmieniono; zapis zmienionego pliku najpierw pyta
- Poprawione: przełączniki ucięte po zmianie wielkości liter, gwiazdki `**` na stronie „Co nowego”, komunikaty edytora po angielsku
- Nazwy plików w tekście odpowiedzi wyglądają jak odnośniki
- Plan testów: nowe punkty T61–T68; nowy zrzut ekranu i opis w README

## 0.28.0
- Dekoracje świąteczne są **w tle**, pod tekstem; śniegu jest dużo mniej (poprawiony błąd, przez który płatki zostawały na ekranie)
- W Ustawieniach dekoracje mają tylko **Automatycznie** i **Wyłączone**
- W edytorze zaznaczasz fragment i klikasz **Popraw to**
- **Nazwa pliku w czacie** otwiera go w edytorze, także na podanej linii
- Kolejne święta, m.in. Dzień Backupu, Książki, Pszczół, Psa, Administratora i rocznica Powstania Warszawskiego

## 0.27.0
- Model może **zadać pytanie** z odpowiedziami do kliknięcia
- **PDF** (noty katalogowe) w czacie i w odczycie plików
- **Edytor plików** w oknie programu (**Pliki** w pasku bocznym), z kopią przed zapisem
- Krótszy pasek boczny: rzadziej używane pod **Więcej**
- Można otworzyć tylko **jedno okno** programu
- Nowe święta, m.in. Dzień Elektryka, Barbórka, Dzień Kota, Dzień Babci i Dziadka

## 0.26.0
- **Wszystkie święta:** 24 okazje w roku mają własne animacje i powitanie (m.in. Wielkanoc z zającem, fajerwerki w sylwestra, Halloween z duchem, znicze 1 listopada). Ruchome święta liczą się same
- W **Ustawienia → Wygląd → Dekoracje świąteczne** można obejrzeć każde święto od razu

## 0.25.0
- **Święta:** padający śnieg, lampki i przelatujące sanie. W grudniu włączają się same; wyłączysz je w **+ → Motyw → Śnieg i lampki** albo w Ustawieniach → Wygląd

## 0.24.0
- PCB: ścieżki może prowadzić **Freerouting** (Ustawienia → Narzędzia); widok **Płytka w 3D** w Podglądzie
- PCB: schemat ma narysowane przewody, a etykiety zostają tam, gdzie tak czytelniej
- Pliki dla repozytorium **COPR** (`.copr/Makefile`), żeby aktualizować przez `dnf`
- Menu **+**: **Zrzut ekranu** i **Porównaj dwa modele**
- **Kolejka zadań** może wystartować o wybranej godzinie
- Model może dopisać ustalenie do `CLAUDE.md`, zawsze za Twoją zgodą
- Strona Git: **Przegląd przez model** przed commitem

## 0.23.1
- Nowe menu pod **+**: plik z komputera (Ctrl+U), plik z projektu, stworzone pliki, motyw, pluginy i internet
- Wybór plików z komputera jest stroną w oknie programu, bez okienka systemowego

## 0.23.0
- Nowy widok **Podgląd** w oknie programu: płytki, schematy, modele 3D i obrazy
- Własny obracany widok modeli 3D (OBJ, STL; FBX przez Blendera)
- PCB: **Pliki produkcyjne** – gerbery w zipie, pozycje części i lista zakupów
- **Kolejka zadań**: model robi zadania, gdy Cię nie ma, i zostawia raport
- Testy automatyczne obejmują prawie całą listę (ręcznie: dyktowanie, zasobnik, model sieciowy, kolejka)

## 0.22.0
- Testy automatyczne z prawdziwym modelem: **Ustawienia → Testy → Testuj automatycznie** (sześć zadań, sprawdzenie wyników, raport)
- PCB: podgląd płytki i schematu w panelu **Podglądy**, z powiększaniem i przesuwaniem
- PCB: ERC i DRC uruchamiają się same po zrobieniu płytki (KiCad 8+); błędy schematu wracają do modelu
- Pełna modułowość: okno to osobne części z własnym stanem, duże pliki podzielone (żaden ponad 400 linii), testy tego pilnują
- Dodany plik `LICENSE` (GPL-3.0)

## 0.21.0
- Przycisk „kopiuj” przy blokach kodu w czacie
- Eksport i import profili modeli (przycisk ⋯ przy profilu)
- PCB: powstaje schemat KiCad (`.kicad_sch`)
- PCB: gotowe bloki (USB-C, USB–UART, auto-reset, zasilanie 3,3 V, LED, przycisk)
- Pełna przebudowa kodu na pakiety warstwowe; pętla agenta działa osobno od okna (opis w `docs/architektura.md`)
- Poprawione: po zatrzymaniu pętli narzędzi przy kilku wywołaniach naraz czat mógł zostać zajęty
- Nowe README, angielskie jako główne (`README.pl.md` po polsku)

## 0.20.1
- Pełna dokumentacja po polsku i angielsku: instrukcja, budowa kodu i README
- Podzielone pozostałe duże pliki (modele, pluginy, ustawienia)
- Poprawione nieaktualne napisy w ustawieniach internetu i w pomocy (Git)

## 0.20.0
- Czat działa płynniej: w trakcie odpowiedzi przerysowywany jest tylko ostatni fragment, a nie cała rozmowa
- Lista czatów nie czyta przy każdym odświeżeniu wszystkich zapisanych rozmów
- Kod okna głównego podzielony na osobne pliki tematyczne (`grafit/window/`, opis w `docs/architektura.md`); działanie bez zmian

## 0.19.14
- PCB: Grafit porównuje schemat z nazwami pinów w bibliotekach KiCad i odrzuca oczywiste błędy: zły numer pinu, pin NC, zamienione D+/D-, masa nie na tym pinie, odwrócona dioda LED, element podłączony tylko jednym końcem
- PCB: naprawiona niepołączona masa przy gniazdach, w których dwa pady leżą w tym samym miejscu (np. USB-C)

## 0.19.13
- „Automatycznie” zatwierdza zmiany w plikach także po użyciu internetu; o internet pyta jak dotąd
- Piny dowolnego układu model czyta z bibliotek KiCad na komputerze (zamiast pamiętać je lub szukać w sieci); tak samo sprawdzane jest zasilanie i obudowa
- Usunięte piny konkretnych układów, wpisane wcześniej na sztywno
- Limit myślenia: po przekroczeniu model jest pytany jeszcze raz bez myślenia (Ustawienia → Wygląd → Czat)
- Postęp czytania promptu w procentach; pod każdą odpowiedzią przycisk z tok/s, który otwiera nakładkę z pełnymi statystykami
- Suwak czatu można przeciągać także w trakcie pisania odpowiedzi
- PCB: gdy jednej nóżki nie da się podłączyć, reszta sieci i tak dostaje ścieżki

## 0.19.12
- PCB: złącza śrubowe na górnej i dolnej krawędzi płytki, przekaźniki tuż za nimi
- PCB: szersze ścieżki zasilania (do 1 mm) i do złączy śrubowych (do 2 mm), tam gdzie jest miejsce
- PCB: model zna piny CH340C, ESP32-WROOM-32, USB-C i układ automatycznego resetu
- Gdy wyszukiwarka odmawia (za dużo pytań), Grafit przestaje ją pytać na 10 minut i mówi to modelowi

## 0.19.11
- Nowy pasek pod polem czatu: włączone przełączniki są wypełnione i mają ✓, wybory to „Zmiany: …” i „Praca: …”
- Wybór modelu przeniósł się pod pole czatu, na prawo
- Możesz przeglądać inne czaty i otworzyć nowy, gdy model pracuje; baner prowadzi z powrotem
- Gdy „Automatycznie” jest wstrzymane przez treści z internetu, widać to i możesz zezwolić dla tego czatu
- Czat nie skacze: okno „Myśli teraz” ma stałą wysokość, a lista kroków nie zwija się w trakcie pracy
- PCB: model zna piny przekaźnika SANYOU SRD

## 0.19.10
- Zapętlony model (w kółko to samo) jest przerywany sam i pytany jeszcze raz z karą za powtórzenia
- PCB: model dostaje gotowe piny ATmega328P i złącza ISP, żeby nad nimi nie krążył
- Czytelniejszy pasek pod polem czatu: grupy, podświetlone włączone opcje, „Stop” w miejscu „Wyślij”

## 0.19.9
- Ustawienia otwierają się nad bieżącą stroną, z widocznym tłem; po zamknięciu wracasz tam, gdzie byłeś
- Tryb „Auto”: Grafit sam rozpoznaje kod, prop 3D, UI albo PCB (ręczny wybór został)
- Trzy trudniejsze testy PCB (T54–T56); ścieżki trzymają się dalej od otworów

## 0.19.8
- Nowa strona „Pobieranie”: postęp, prędkość i czas, kolejka, historia i wznawianie
- O nowej wersji mówi karta w prawym dolnym rogu, także gdy Grafit jest już włączony
- Menu „Więcej” zniknęło: te strony są w Ustawieniach
- PCB: kontrola popularnych układów (np. NE555, CD4017): zła obudowa i brak zasilania wracają do modelu jako błąd

## 0.19.7
- Usuwanie modeli z dysku: przycisk kosza w „Na tym komputerze” (modele czatu i obrazów)
- PCB: dużo lepsze prowadzenie ścieżek (kilkanaście razy szybciej, przesuwa wcześniejsze ścieżki, gdy coś się nie mieści)
- PCB: omija strefę anteny (np. ESP32) i radzi sobie z gęstymi układami (nóżki co 0,5 mm)

## 0.19.6
- Obrazy → Modele: centrum modeli obrazów jak dla czatu („Odkrywaj” i „Na tym komputerze”, wyszukiwanie, opis, pobieranie)
- Po wybraniu modelu Grafit sam ustawia rozmiar, kroki i CFG
- Ostrzeżenie, gdy opis obrazu jest po polsku (modele rozumieją angielski)

## 0.19.5
- PCB: Grafit sam układa części i prowadzi ścieżki na dwóch warstwach (szkic płytki .kicad_pcb); przy 230 V tylko układa
- Wizja: przy modelu już pobranym Centrum modeli ma przycisk „Pobierz wizję”
- Obrazy: pobieranie modelu obrazów (SD 1.5, SDXL) prosto na stronie, lista pokazuje to, co jest na dysku
- Git: prostsza strona z opisem; gałęzie i hooki schowane pod „Gałęzie i opcje”
- Testy: stary opis błędu znika, gdy zaznaczysz „Działa” w nowej wersji

## 0.19.4
- Czat trzyma się końca odpowiedzi, także przy długim kodzie; przewinięcie w górę zatrzymuje widok
- Lista po @ pokazuje wszystkie pliki (przewijana) i otwiera się też zaraz po „?” lub „.”
- Obrazy: miniatury nad tekstem, podgląd po kliknięciu, „✕” usuwa; obok projektu widać „Widzi obrazy” / „Bez wizji”
- Git: scalanie i usuwanie gałęzi, spacje w nazwie zamieniane na „-”, pusty opis commita wypełnia się sam
- „Streść” jest zawsze widoczny (szary, gdy jeszcze nie ma co streszczać)
- Strona Obrazy wyjaśnia, że ComfyUI ma własny model; PCB pokazuje krok po kroku, gdzie w KiCad wczytać netlistę

## 0.19.3
- Dyktowanie działa z pakietem python3-pywhispercpp (whisper-cpp z Fedory nie ma programu)

## 0.19.2
- Dyktowanie: pasek postępu pobierania, „Przerwij”, koniec z podwójnym pobieraniem

## 0.19.1
- Więcej → Testy: lista testów z gotowymi promptami i osobnym projektem testowym
- „Sprawdź wszystko”: czego brakuje i jak to doinstalować
- „Zapisz raport błędu”: jeden plik bez haseł i czatów
- Nieoczekiwany błąd nie zamyka już aplikacji, tylko trafia do dziennika
- Lista zmian także po angielsku

## 0.19.0
- Okienko „Nowa wersja” i „Co nowego” z listą zmian
- Tryb planu: model najpierw pisze plan, a Ty go zatwierdzasz
- Punkty przywracania plików, działają też po ponownym uruchomieniu
- Indeks kodu: model szybciej znajduje właściwe miejsce w projekcie
- Terminal w oknie
- Dyktowanie głosem przez lokalny whisper.cpp
- Interfejs po polsku albo po angielsku
- Dokumentacja w folderze docs

## 0.18.0
- Edycja wiadomości i „odpowiedz jeszcze raz”
- Własne nazwy czatów, skróty klawiszowe, kolorowanie kodu
- Git: pobieranie zmian i gałęzie
- Błędy z trybu Play w Unity
- Instrukcja w aplikacji i kopia zapasowa

## 0.17.0
- Git w aplikacji
- Błędy kompilacji Unity wracają do modelu
- Przeciąganie i wklejanie plików, szukanie w czatach i ich zapis
- Tokeny w portfelu systemowym, wybór narzędzi MCP, agenci z pluginów

## 0.16.0
- Serwery MCP i hooki z pluginów
- Sprawdzanie schematów i płytek w KiCad
- Nowy ekran Obrazy z galerią
