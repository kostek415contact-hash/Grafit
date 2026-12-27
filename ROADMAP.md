# Roadmap – Grafit

## Teraz
- [ ] Przed 1.0.0: testy autora na karcie graficznej (T01–T68) i decyzja o wydaniu
- [ ] Testy z prawdziwym modelem na karcie graficznej (jakość narzędzi, pamięć, hibernacja)
- [ ] Dopracowanie wyglądu według uwag ze zrzutów

## Propy do gier (FBX, potem PBR; PCB bez zmian)
Ustalone: Blender z dnf, zawias i kolider jako osobne obiekty, prefaby tylko za zgodą, jedna zgoda na prop
(3 nieudane próby, potem pytanie).
- [x] Etap 1: skrypt w piaskownicy, pisze tylko do katalogu tymczasowego, bez piaskownicy nie rusza
- [ ] Etap 2: sprzątanie osieroconego llama-server, zapis stanu propa po zamknięciu
- [ ] Etap 3: tryb „Propy” jako osobny moduł; model pisze tylko w Tools/Props
- [ ] Etap 4: plik wymagań (zatwierdza autor, model czyta) i biblioteka propkit (metry)
- [ ] Etap 5: walidator: import FBX od nowa, krótka lista błędów
- [ ] Etap 6: widok: propy po lewej, rozmowa i diff w środku, 3D i mapy po prawej
- [ ] Etap 7: PBR

## Następne
- [ ] Założyć projekt COPR i sprawdzić aktualizację przez `dnf`


### Po Etapie 7 – później
- [ ] Sprawdzić u siebie: serwery MCP, hooki, agentów, portfel na tokeny i KiCad z prawdziwymi programami
- [ ] Sprawdzić u siebie: Git, błędy kompilacji Unity, wklejanie i przeciąganie plików

### Etap 9 – zmiany ręczne
- [ ] Poprawki i zmiany zgłaszane po testach (lista od autora)
- [ ] Wygląd interfejsu (do dopracowania)

## Zrobione
- [x] Etap 1: uruchamianie llama-server, czat ze strumieniem, sesje, Kontynuuj
- [x] Etap 2: projekt, narzędzia plikowe, diff z zatwierdzaniem, blokady
- [x] Etap 3: budżet VRAM, biblioteka modeli, zapamiętywanie ustawień, licznik kontekstu
- [x] Etap 4: dokumenty projektu, API_SUMMARY.md, układ w stylu Unsloth, wszystko w jednym oknie,
      testy i build za zgodą, lista zadań, aktualizacje z GitHub
- [x] Etap 5: hibernacja, programy na GPU, pomiar profilu, statystyki, budowanie RPM w GitHub Actions
- [x] Etap 6: pliki przez @, kompakcja kontekstu, cofanie całego zadania
- [x] Etap 7 (część): propy 3D – skrypt Blendera w piaskownicy, FBX, podgląd, skrypt prefabów Unity
- [x] Etap 7 (część): obrazy przez ComfyUI z usypianiem modelu
- [x] Etap 7: tryby UI (makiety HTML z podglądem) i PCB (netlista KiCad, BOM, kontrola pinów)
- [x] Etap 8: internet za zgodą, model sieciowy, powiadomienia i zasobnik, komendy i skille Claude Code (bez hooków i MCP)
- [x] 0.13.1: sprawdzone z prawdziwym llama-server (mały losowy model na CPU); poprawione „Kontynuuj”,
      uszkodzone argumenty narzędzi i streszczanie
- [x] 0.14.0: ustawienia modelu jak w Unsloth Studio (suwaki, szacunek pamięci, kary, ziarno, budżet
      rozumowania, szablon, mmap, punkty kontrolne, LoRA, wizja z obrazami przez @)
- [x] 0.14.1: centrum modeli w kartach (ulubione, warianty), ponowne uruchomienie po aktualizacji
- [x] 0.14.2: nowy układ okna (pasek boczny z projektami, pole czatu z przełącznikami), model wczytywany
      przez wybór z listy, panel z prawej: roadmapa, zmiany, podglądy
- [x] 0.14.3: ustawienia w jednej karcie (grupy, wyszukiwarka, przełączniki), strona „Monitor” (model, procesor,
      pamięć, karta graficzna, dysk i sieć, kontekst, ostatnie zapytania)
- [x] 0.14.4: diagnostyka na jednej stronie w kartach (programy na karcie, hibernacja, pomiar profilu, statystyki)
- [x] 0.14.5: ustawienia i profile należą do modelu (koło zębate w Centrum modeli, „Ustawienia modelu”),
      opis pod ⓘ przy każdej opcji, przywracanie domyślnej wartości
- [x] 0.14.6: lista modeli jako panel przy polu czatu, wybór profilu przy każdym modelu, ustawienia
      i profile w tym samym panelu (jak w Unslocie)
- [x] 0.14.7: motywy (Ustawienia → Wygląd), czytelniejszy czat: myślenie, kroki pracy, pluginy i zmiany
      w plikach w blokach zwijanych strzałką
- [x] 0.15.0: centrum pluginów (katalogi z GitHuba: komendy i umiejętności) oraz pobieranie modeli GGUF
      z Hugging Face w Centrum modeli
- [x] 0.15.1: Centrum modeli jak w Unslocie (na topie, lista w dwóch kolumnach, strona modelu z wyborem
      kwantyzacji i opisem), pluginy w kartach, katalog pluginów wczytuje się od razu
- [x] 0.15.2: opis modelu z zakładki „Na tym komputerze” (▶ uruchamia od razu), ustawienia modelu
  wewnątrz Centrum modeli, zdjęcia w opisach, strona pluginu z listą komend i umiejętności.
- [x] 0.15.3: ekran Projekt od nowa: projekty jako karty, ustawienia w kartach z opisami
- [x] 0.16.0: serwery MCP i hooki z pluginów (włączane ręcznie, w piaskownicy), ERC/DRC przez KiCad,
      ekran Obrazy od nowa z galerią
- [x] 0.17.0: Git w aplikacji, błędy kompilacji Unity wracają do modelu, przeciąganie i wklejanie plików,
      szukanie w treści i zapis czatów, tokeny w portfelu systemowym, wybór narzędzi MCP, agenci z pluginów
- [x] 0.18.0: edycja i powtarzanie odpowiedzi, nazwy czatów, skróty, kolorowanie składni, Git pull i gałęzie,
      błędy z trybu Play, instrukcja w aplikacji, kopia zapasowa
- [x] 0.19.0: karta „Nowa wersja / Co nowego”, tryb planu, punkty przywracania, indeks kodu, terminal,
      dyktowanie, interfejs po angielsku, dokumentacja w `docs/`
- [x] 0.19.1: strona Testy (53 testy z promptami), sprawdzanie programów, raport błędu
- [x] Duży test na prawdziwym modelu i poprawki z raportu
- [x] 1.0.0: pierwsze pełne wydanie
- [ ] PCB: rozmieszczenie (kondensatory przy układach), ścieżki, czyste ERC i DRC
- [x] 0.26.0: animacje na wszystkie święta w roku
- [x] 0.27.0: pytania od modelu, PDF, edytor plików, porządek w pasku, jedno okno, więcej świąt
- [x] 0.31.0: suwak cząsteczek do 300%
- [x] 0.32.0: wybór płynności animacji, 30 lub 60 klatek na sekundę
- [x] 0.30.0: nowa skala ilości cząsteczek
- [x] 0.29.0: ilość cząsteczek, poprawki przed 1.0.0, spójność dokumentacji
- [x] 0.28.0: „Popraw to” w edytorze, klikalne nazwy plików w czacie, kolejne święta
- [x] 0.25.0: dekoracje świąteczne (śnieg, lampki, sanie)
- [x] 0.24.0: Freerouting i płytka w 3D, przewody na schemacie, pliki dla COPR, zrzut ekranu, kolejka o godzinie, porównanie modeli, pamięć projektu, przegląd zmian przed commitem
- [x] 0.23.0: widok Podgląd, obracane modele 3D, pliki produkcyjne PCB, kolejka zadań, pełne testy automatyczne
