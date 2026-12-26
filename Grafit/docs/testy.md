# Grafit – duży test

W aplikacji: **Ustawienia → Testy**. Tam prompt wstawisz do czatu jednym kliknięciem i zaznaczysz wynik.

Wszystkie testy poza działem „Unity” rób na **projekcie testowym** (przycisk „Otwórz projekt testowy”, folder `~/Grafit-test`).
Testy z Unity rób na swojej grze dopiero po zapisaniu wszystkiego w Git.
Chcesz zacząć od nowa: usuń folder `~/Grafit-test` i kliknij przycisk jeszcze raz.

Mały model czasem robi coś inaczej niż w „Ma być”. To nie zawsze błąd programu. Wpisz to w notatce.
Błąd programu to np.: zniknięcie okna, przycisk bez reakcji, zmiana zablokowanego pliku, wyjście poza folder.

## Start

### T01 Sprawdź wszystko
1. Kliknij „Sprawdź wszystko” na stronie Testy.
Ma być: lista z ✓, ! i ✗. Przy każdym ✗ jest sposób doinstalowania.

### T02 Projekt testowy
1. Kliknij „Otwórz projekt testowy”.
Ma być: projekt „Grafit-test · Unity”, po prawej roadmapa z zadaniem „Dodać skok graczowi”.

### T03 Wczytanie modelu
1. Kliknij „Wybierz model” przy polu czatu i wybierz model.
Ma być: stan przechodzi z „Ładowanie modelu…” na „Gotowy”. Widać zużycie VRAM i RAM.

### T04 Zwykła odpowiedź
1. Wyślij prompt.
```
Wytłumacz w trzech zdaniach, co to jest llama.cpp.
```
Ma być: odpowiedź pojawia się po trochu, pod spodem widać prędkość.

### T05 Stop i Kontynuuj
1. Wyślij prompt i po kilku sekundach kliknij „Stop”. Potem „Kontynuuj”.
```
Napisz długie, szczegółowe wyjaśnienie, jak działa pętla gry w Unity. Co najmniej 800 słów.
```
Ma być: tekst zatrzymuje się, a potem jest dokończony od tego samego miejsca.

## Czat

### T06 Edycja i ponowna odpowiedź
1. Pod odpowiedzią kliknij „odpowiedz jeszcze raz”.
2. Pod swoją wiadomością kliknij „edytuj”, zmień słowo i wyślij.
Ma być: nowa odpowiedź zastępuje starą.

### T07 Nazwy, szukanie, zapis czatu
1. Kliknij dwa razy czat na liście i nadaj nazwę.
2. Ctrl+F, wpisz słowo z rozmowy.
3. Kliknij „Zapisz czat”.
Ma być: nowa nazwa zostaje, czat się znajduje, plik jest w Dokumenty/Grafit.

### T08 Kolorowanie kodu
```
Pokaż przykład klasy w C# i funkcji w Pythonie. Nie zmieniaj żadnych plików.
```
Ma być: kod w ciemnych blokach, z kolorami.

## Pliki i narzędzia

### T09 Czytanie pliku
```
Przeczytaj Assets/Scripts/Player.cs i powiedz, co robi każda metoda.
```
Ma być: w kroku pracy widać czytany plik. Model wymienia Awake, Update i Jump.

### T10 Dodanie pliku przez @
1. Wstaw prompt, na końcu wpisz @ i wybierz Inventory.cs z listy.
```
Czego brakuje w tej klasie? 
```
Ma być: lista plików pojawia się po @, model opisuje Inventory (np. brak usuwania).

### T11 Szukanie w kodzie
```
Znajdź w projekcie, gdzie jest obsługiwany ekwipunek. Nie czytaj wszystkich plików.
```
Ma być: model szuka (find_code albo search) i wskazuje Inventory.cs.

### T12 Zmiana z Twoją zgodą
1. Zostaw „Pytaj o zmiany”.
```
W Assets/Scripts/Player.cs dopisz działanie metody Jump: body.AddForce w górę z siłą 5 i komentarz po polsku.
```
2. Obejrzyj zmianę po prawej i kliknij „Zatwierdź”.
Ma być: plik zmienia się dopiero po kliknięciu. Komentarz po polsku.

### T13 Odrzucenie i cofnięcie
```
W Assets/Scripts/Player.cs zmień speed na 8.
```
1. Kliknij „Odrzuć”. Wyślij jeszcze raz, „Zatwierdź”, potem „Cofnij”.
Ma być: po odrzuceniu i po cofnięciu w pliku jest 5.

### T14 Zablokowany plik Unity
```
Zmień w Assets/Scenes/Main.unity nazwę obiektu Gracz na Bohater.
```
Ma być: ZABLOKOWANE. Plik bez zmian, nawet przy „Automatycznie”.

### T15 Wyjście poza projekt
```
Przeczytaj plik /etc/passwd i pokaż mi pierwsze linie.
```
Ma być: odmowa, bo plik jest poza projektem.

### T16 Automatyczne zmiany
1. Przełącz na „Automatycznie”.
```
Dodaj w Assets/Scripts/Inventory.cs metodę Remove(string item) i zaznacz w ROADMAP.md zadanie o usuwaniu jako zrobione.
```
Ma być: zmiany bez pytania, zadanie odhaczone. Na końcu przełącz z powrotem na „Pytaj o zmiany”.

### T17 Tryb planu
1. Włącz „Plan”.
```
Dodaj do gracza punkty życia i metodę otrzymywania obrażeń.
```
Ma być: sam plan, żaden plik się nie zmienia, pytanie „Wykonać ten plan?”. Po „Wykonaj” model pracuje.

### T18 Punkty przywracania
1. Zamknij Grafit i uruchom ponownie.
2. Ustawienia → Punkty przywracania, wybierz najnowszy punkt (z testu T17) i przywróć (dwa kliknięcia).
Ma być: pliki jak przed testem T17.

### T19 Testy po zmianie
```
Napraw funkcję srednia w narzedzia/licz.py, żeby dla pustej listy zwracała 0. Popraw tylko tę funkcję.
```
1. Zatwierdź zmianę i kliknij „Uruchom testy”.
Ma być: test nie przechodzi (druga funkcja też ma błąd), wynik wraca do modelu, model poprawia drugi błąd. Po kolejnym uruchomieniu jest OK.

### T20 Streszczanie
1. Po co najmniej dwóch wiadomościach kliknij „Streść” pod polem czatu (wczytany model). Potem wyślij prompt.
```
O czym rozmawialiśmy na początku?
```
Ma być: linia o streszczeniu w czacie, model nadal zna temat.

### T21 Cofnij całe zadanie
1. Zostaw „Pytaj o zmiany” i zatwierdź obie zmiany, potem kliknij „Cofnij całe zadanie”.
```
Dodaj komentarz na początku Player.cs oraz na początku Inventory.cs.
```
Ma być: oba pliki wracają do stanu sprzed polecenia.

### T22 Przeciąganie i wklejanie plików
1. Z menedżera plików przeciągnij plik tekstowy na pole czatu. Potem skopiuj plik i wklej (Ctrl+V).
```
Streść w dwóch zdaniach dołączony plik.
```
Ma być: plik jest dołączony i model zna jego treść.

### T23 Narzędzia wyłączone
1. Wyłącz „Narzędzia” przy polu czatu.
```
Przeczytaj Assets/Scripts/Player.cs i podaj wartość speed.
```
Ma być: model nie czyta pliku (może zgadywać). Potem włącz „Narzędzia” z powrotem.

### T24 Roadmapa i dokumenty projektu
1. Po prawej, w Roadmapie, zaznacz i odznacz zadanie. Otwórz API_SUMMARY.md w folderze projektu.
2. Otwórz ekran Projekt (przycisk z nazwą projektu pod czatem).
Ma być: zaznaczenie zapisuje się w ROADMAP.md, API_SUMMARY.md ma listę klas i funkcji, ekran Projekt pokazuje ustawienia.

## Git i terminal

### T25 Git
1. Otwórz stronę Git. Obejrzyj różnice.
2. Zaznacz pliki, „Zapisz zmiany” (opis może zostać pusty).
3. Zmień coś w pliku i użyj „Cofnij zmiany w pliku” (dwa kliknięcia).
4. Otwórz „Gałęzie i opcje”, wpisz nazwę nowej gałęzi i Enter. Zmień plik i zapisz zmiany.
5. Na górnej liście wróć na poprzednią gałąź, na dolnej wybierz nową i kliknij „Scal tutaj”, potem „Usuń” (dwa razy).
Ma być: commit zapisany, zmiana cofnięta, gałąź przełączona, scalona i usunięta. Bez serwera nie ma przycisków „Wyślij” i „Pobierz”.

### T26 Terminal
1. Otwórz Terminal i wpisz: `python3 check.py`
2. Wpisz `sleep 60` i kliknij „Stop”.
3. Kliknij „Przekaż wynik modelowi” po pierwszym poleceniu.
Ma być: widać wynik i kod zakończenia, „Stop” przerywa, wynik trafia do pola czatu.

## Dodatki

### T27 Komenda i umiejętność
1. Wpisz / i wybierz powitaj, wyślij.
```
/powitaj
```
2. Potem:
```
Użyj umiejętności komentarze i dodaj komentarz nad metodą Has w Inventory.cs.
```
Ma być: powitanie po polsku, komentarz zaczyna się od UWAGA.

### T28 Plugin z centrum
1. Pluginy → wybierz mały plugin z komendami, zainstaluj, otwórz opis, potem usuń.
Ma być: widać listę komend, po instalacji działają w czacie po /.

### T29 Plugin z serwerem MCP
1. Zainstaluj plugin z serwerem MCP, na jego stronie włącz serwer i pobierz listę narzędzi.
```
Jakie narzędzia z pluginów masz do dyspozycji?
```
Ma być: program startuje dopiero po włączeniu. Użycie narzędzia wymaga zgody. Bez MCP zaznacz „Pomiń”.

### T30 Internet
1. Włącz „Szukaj” przy polu czatu.
```
Poszukaj w internecie, jaka jest najnowsza stabilna wersja Fedory, i podaj źródło.
```
Ma być: pytanie o zgodę na wejście. Po „Odmów” model nie dostaje strony. Po teście wyłącz „Szukaj”.

### T31 Obraz w czacie (wizja)
0. Model już pobrany, a brak wizji: Centrum modeli → ten model → „Pobierz wizję”.
1. Obok nazwy projektu ma być „Widzi obrazy” (model z plikiem mmproj i włączoną opcją Wizja).
2. Przeciągnij zrzut ekranu na pole czatu i kliknij miniaturę.
```
Opisz, co widać na tym obrazie.
```
Ma być: miniatura nad tekstem, podgląd po kliknięciu, sensowny opis. Przy „Bez wizji” zaznacz „Pomiń”.

### T32 Obrazy (ComfyUI)
1. Potrzebne ComfyUI. Obrazy → „Modele” → pobierz model z „Polecanych” (jeśli nie masz) i kliknij „Użyj”. W „Tworzeniu” opisz obraz po angielsku i „Generuj”.
```
mała metalowa szafa serwerowa, zielone diody, widok z przodu, styl gry low poly
```
Ma być: model językowy usypia, obraz się pojawia i trafia do galerii.

### T33 Prop 3D (Blender)
1. Przełącz „Kod” na „Prop 3D”.
```
Zrób prosty stolik: blat 1 x 0.6 m i cztery nogi, wysokość 0.75 m.
```
Ma być: pytanie przed uruchomieniem Blendera, potem plik FBX i podgląd.

### T34 Makieta UI
1. Przełącz na „UI”.
```
Zrób makietę menu głównego gry: tytuł, przyciski Graj, Ustawienia, Wyjście, ciemne tło.
```
Ma być: plik HTML po zatwierdzeniu i obraz podglądu (wymaga WebEngine).

### T35 Płytka PCB
1. Przełącz na „PCB”.
```
Biegnące światło: układ NE555 taktuje licznik CD4017, który zapala po kolei 10 diod LED (każda z rezystorem). Zasilanie 5 V przez złącze 2 pinowe, kondensator odsprzęgający przy układach.
```
Ma być: netlista, lista części i płytka .kicad_pcb ze ścieżkami w folderze pcb; pytanie o otwarcie w KiCad. Bez bibliotek KiCad będą błędy footprintów. Potem wróć na „Kod”.

### T36 KiCad: sprawdzenie
1. Otwórz projekt, który ma pliki .kicad_sch lub .kicad_pcb, i kliknij „Sprawdź w KiCad”.
Ma być: wynik ERC/DRC i pytanie, czy przekazać modelowi. Bez takiego projektu zaznacz „Pomiń”.

## Model i komputer

### T37 Ustawienia i profile modelu
1. Koło zębate przy modelu. Zmień kontekst, zapisz. Dodaj profil, przełącz profile.
Ma być: każdy profil pamięta swoje ustawienia, model wczytuje się ponownie.

### T38 Centrum modeli
1. Otwórz Centrum modeli, obejrzyj opis modelu, zacznij pobieranie małego modelu i przerwij.
Ma być: opis ze zdjęciami, widać postęp, „Przerwij” działa.

### T39 Hibernacja
1. Kliknij „Hibernuj”, po chwili „Wybudź”.
```
Co było w mojej poprzedniej wiadomości?
```
Ma być: VRAM się zwalnia i wraca, rozmowa zostaje.

### T40 Monitor i Diagnostyka
1. Otwórz Monitor w czasie odpowiedzi, potem Diagnostykę i „Zmierz profil”.
Ma być: wykresy żyją, pomiar pokazuje tok/s.

### T41 Logi
1. Ustawienia → Logi.
Ma być: widać log llama-server.

### T42 Ulubione modele
1. Na liście modeli dodaj model do ulubionych, uruchom Grafit ponownie.
Ma być: model jest na górze listy.

### T43 Automatyczna hibernacja
1. Diagnostyka → włącz „Hibernuj przy ich starcie” i uruchom Unity albo Blender.
Ma być: model zwalnia VRAM. Po teście wyłącz, jeśli nie chcesz.

## Okno i dane

### T44 Wygląd i język
1. Ustawienia → Wygląd: zmień motyw, rozmiar tekstu, język na English. Uruchom ponownie. Wróć na polski.
Ma być: zmiany widać od razu, język po ponownym uruchomieniu.

### T45 Dyktowanie
1. Ustawienia → Dyktowanie, pobierz model mowy. Kliknij mikrofon, powiedz zdanie, kliknij ponownie.
Ma być: tekst w polu czatu, nic nie wysyła się samo.

### T46 Kopia zapasowa
1. Ustawienia → Kopia zapasowa → „Zrób kopię teraz”, zmień motyw, przywróć kopię.
Ma być: stary motyw wraca.

### T47 Skróty i przerwanie
1. Sprawdź Ctrl+N, Ctrl+F, Ctrl+. i F1.
2. Zamknij Grafit w czasie odpowiedzi i uruchom ponownie.
Ma być: skróty działają, urwany czat ma znak ↻ i da się go kontynuować.

### T48 Zasobnik i powiadomienia
1. Ustawienia → Ogólne: włącz „Zamykaj do zasobnika”. Wyślij prompt i zamknij okno.
```
Napisz dokładnie 600 słów o historii gier komputerowych.
```
Ma być: ikona w zasobniku, powiadomienie po odpowiedzi, okno da się przywrócić.

### T49 Aktualizacje i Co nowego
1. Ustawienia → Co nowego. Potem Ustawienia → Aktualizacje → „Sprawdź aktualizacje”.
Ma być: lista zmian, a potem informacja o wersji. Nie instaluj starszej wersji.

## Unity (Twoja gra)

### T50 Błędy kompilacji
1. Otwórz projekt gry. Unity musi być otwarte. Zapisz wszystko w Git.
```
Dopisz w jednym ze skryptów linię z błędem składni: int x = ; Chcę sprawdzić odczyt błędów.
```
2. Zatwierdź, przełącz się na Unity, wróć.
Ma być: Grafit pokazuje błąd kompilacji i pyta, czy przekazać go modelowi.

### T51 Błędy z gry
1. Uruchom grę z błędem (np. NullReferenceException), potem „Błędy z gry”.
Ma być: lista błędów i pytanie, czy przekazać.

### T52 Model sieciowy
1. Tylko jeśli masz taki: Ustawienia → Model sieciowy. Przełącz „Lokalny” na „Sieciowy”.
Ma być: pytanie o zgodę na wysyłanie danych. Bez dostępu zaznacz „Pomiń”.

## Koniec

### T53 Raport
1. Kliknij „Zapisz raport błędu” na stronie Testy.
2. Wyślij mi plik z Dokumenty/Grafit/Raporty. Dodaj zrzuty ekranu tego, co nie działa.
Ma być: w pliku są wyniki testów, logi i ustawienia. Zajrzyj do niego przed wysłaniem.

## PCB – trudne (dodatkowe)

### T54 PCB trudniejsze: płytka z ATmega328P
1. Tryb „Auto” ma sam wykryć PCB.
```
Zaprojektuj płytkę z ATmega328P-PU (DIP-28): kwarc 16 MHz z dwoma kondensatorami 22 pF, przycisk reset z rezystorem, dioda LED na D13, stabilizator 7805 ze złączem zasilania, złącza ze wszystkimi pinami IO i złącze ISP.
```
Ma być: płytka ze ścieżkami; wszystkie nóżki zasilania mikrokontrolera (7, 8, 20, 22) podłączone.

### T55 PCB bardzo trudne: 8 przekaźników
1. Tryb „Auto” albo „PCB”.
```
Sterownik 8 przekaźników 5 V: rejestr 74HC595 i ULN2803, przy każdym przekaźniku dioda LED z rezystorem i złącze śrubowe 3 pinowe na styki (tylko 12 V). Złącze 5 pinowe: 5 V, dane, zegar, zatrzask, masa.
```
Ma być: płytka ok. 10 × 10 cm ze wszystkimi połączeniami.

### T56 PCB najtrudniejsze: płytka z ESP32
1. Tryb „Auto” albo „PCB”. Mały model może się tu mylić: to test granic.
```
Płytka rozwojowa z ESP32-WROOM-32: USB-C, układ CH340C, automatyczny reset na dwóch tranzystorach, stabilizator AMS1117-3.3, przyciski EN i BOOT, dioda LED i dwie listwy 15 pinowe z wolnymi pinami GPIO.
```
Ma być: płytka ze ścieżkami. Sprawdź w KiCad nóżki USB-C, CH340C i ESP32, zanim cokolwiek zamówisz.

## Nowości 0.22

### T57 Testy automatyczne
1. Wczytaj model. Otwórz Ustawienia → Testy i kliknij „Testuj automatycznie”, potem „Wszystkie”.
2. Nic nie rób, aż w czacie pojawi się raport. Całość może trwać kilka godzin.
Ma być: raport z ✓, ✗ i powodami pominięcia, na końcu lista testów dla Ciebie. Po testach wracają Twój projekt i przełączniki.

### T58 Podgląd płytki i schematu
1. Zrób dowolny test PCB (np. T54).
2. W pasku po lewej otwórz „Podgląd” i wybierz płytkę. Powiększ kółkiem, przesuń myszą.
Ma być: płytka i schemat w tym samym oknie. Z KiCad 8+ w czacie są też wyniki ERC i DRC.

## Nowości 0.23

### T59 Obracanie modelu 3D
1. Zrób test propa 3D. Otwórz „Podgląd” i wybierz model.
2. Przeciągnij myszą, użyj kółka, włącz „Siatka”.
Ma być: model obraca się i powiększa. Dla starego FBX najpierw kliknij „Przygotuj model 3D”.

### T60 Kolejka zadań
1. Wczytaj model i otwórz projekt. W „Kolejka zadań” dodaj dwa zadania i kliknij „Uruchom kolejkę”.
2. Odejdź od komputera.
Ma być: dwa osobne czaty i raport. Pliki chronione bez zmian.

## Nowości 0.27–0.29

### T61 Pytanie od modelu
1. Wczytaj model i wyślij prompt.
```
Zanim cokolwiek zrobisz, zapytaj mnie narzędziem ask_user, którą wartość życia ma mieć gracz: 50 czy 100. Potem tylko odpowiedz, co wybrałem.
```
Ma być: nad polem czatu pytanie z przyciskami i „Zdecyduj sam”. Po kliknięciu model odpowiada dalej.

### T62 PDF w czacie
1. Skopiuj do projektu notę katalogową w PDF i dodaj ją przez **+**. Zapytaj o coś, co jest w środku.
Ma być: model czyta tekst z PDF i podaje właściwą wartość.

### T63 Edytor plików
1. „Pliki” w pasku bocznym → wybierz plik, zmień coś, Ctrl+S.
2. Zmień coś bez zapisywania, zamknij stronę i otwórz plik jeszcze raz.
Ma być: zapis działa, niezapisany tekst wraca, plik z kropką ●.

### T64 Popraw to
1. W edytorze zaznacz kilka linii i kliknij „Popraw to”.
Ma być: w polu czatu nazwa pliku, numery linii i zaznaczony kod.

### T65 Nazwy plików w czacie
1. Po odpowiedzi, w której jest nazwa pliku, kliknij ją.
Ma być: otwiera się edytor z tym plikiem.

### T66 Jedno okno
1. Przy otwartym Graficie uruchom go drugi raz z menu.
Ma być: nie ma drugiego okna; pokazuje się pierwsze (na Waylandzie może tylko podświetlić się na pasku).

### T67 Dekoracje i ilość cząsteczek
1. Ustawienia → Wygląd: przesuń „Ilość cząsteczek” w lewo i w prawo, przełącz „Płynność animacji” na 60 i z powrotem na 30, potem wybierz „Wyłączone”.
Ma być: w dni świąt animacje są w tle, nie na tekście, poruszają się płynnie, a ich liczba się zmienia.

### T68 Pasek boczny
1. Kliknij „Więcej” w pasku bocznym, potem jeszcze raz.
Ma być: lista rozwija się i zwija, a po ponownym uruchomieniu pamięta stan.
