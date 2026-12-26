# Radar Administracji | Ctrl+Alt+Polska

Pierwsza wersja narzędzia do analizy sądowej kontroli administracji. Uruchomiona w stylistyce CAP: grafit, czerwień, biel, responsywny interfejs. Statyczny frontend bez zewnętrznych usług, śledzenia i kluczy API.

## Co działa w 0.1

- **Przegląd kraju**: rzeczywiste statystyki NSA/WSA z raportu 2025, trendy 2022–2025, wszystkie 16 WSA i rozbicie wpływu skarg na akty/czynności i bezczynność.
- **Instytucje**: wszystkie 156 pozycji z tabel V–VII (91 organów/kategorii centralnych, 49 SKO, 16 pozycji IAS wg siedziby WSA); wyszukiwanie, filtr liczebności, sortowanie, porównanie maksymalnie trzech pozycji, obliczanie wskaźnika i eksport CSV. Mianownik to skargi załatwione wyrokiem, nie wszystkie decyzje urzędu.
- **Eksplorator**: 36 rzeczywistych orzeczeń z CBOSA z lat 2025–2026. Celowa, niewielka i niereprezentatywna próba, nie pełne archiwum. Metadane z kart/indeksu, część posiada datę wpływu, prawomocność i własne streszczenie. Filtry, wyszukiwanie słów (nie wyszukiwanie semantyczne), rozkład wyników, mediana czasu od wpływu do orzeczenia, bezpośredni link do oryginału, CSV.
- **Import**: JSON w formacie Radaru do 20 MB w przeglądarce lokalnie; po odświeżeniu wracają dane startowe. Większe pliki: CLI do SQLite, jawne mapowanie pól, identyfikator orzeczenia jako klucz, transakcyjny import i eksport podzbiorów.

## Uruchomienie

```sh
npm run serve  # http://127.0.0.1:8788
npm test       # testy Node + Python, bez API
```

GitHub Pages: wybierz Settings → Pages → Deploy from a branch → main, /docs. Nie jest potrzebny build. Repo zawiera tylko publiczne dane/opracowania i kod, bez kluczy. Dla niezależnego backendu później można podmienić źródło data/cases.json na paginowany endpoint oparty na SQLite.

## Źródła i transparentność

1. [Informacja o działalności sądów administracyjnych w 2025 r.](https://www.nsa.gov.pl/media/xkobpnm3/informacja-o-dzialalnosci-sa-w-2025-r.pdf), s. 14, 34–35, 192, 198–201 (numery drukowane). Podsumowania z tekstu i dane z tabel. Sumy wszystkich grup i 16 sądów porównane z wierszami ogółem.
2. [Centralna Baza Orzeczeń Sądów Administracyjnych](https://orzeczenia.nsa.gov.pl/). Każdy rekord posiada datę pozyskania i link do konkretnego orzeczenia, sygnaturę, sąd i datę rozstrzygnięcia. Sprawy stron zanonimizowane, bez łączenia tożsamości. Przetworzone metadane; nie jest to urzędowy zbiór ani porada prawna.
3. [Eksport masowy CBOSA](https://baza-orzeczenia.nsa.gov.pl/), [komunikat z 23.12.2026](https://www.nsa.gov.pl/aktualnosci/ogloszenia/komunikat-w-sprawie-udostepnienia-centralnej-bazy-orzeczen-sadow-administracyjnych-w-formie-pliku-do-pobrania/). W dniu tworzenia programu serwer plików nie odpowiadał z użytego środowiska (503 lub ERR_HTTP2). Nie zweryfikowano rozmiaru ani struktury oficjalnego pliku.
4. [Warunki ponownego wykorzystania NSA](https://www.nsa.gov.pl/bip/informacje-ogolne/2-informacje-ogolne/ponowne-wykorzystanie-informacji/): podajemy pochodzenie, datę pozyskania, datę wydania, sąd i sygnaturę oraz oznaczamy przetwarzanie. Nie sprzedajemy nieprzetworzonej kopii źródła.

## Import rzeczywistego pliku

Zainstaluj opcjonalny strumieniowy parser dla dużych dokumentów JSON:

```sh
python3 -m pip install -r requirements.txt
python3 scripts/import_cbosa.py inspect /ścieżka/eksport.zip --array item
```

Dla dokumentu z polem records (np. przykładowego) użyj `--array records.item`. Dla archiwum wieloplikowego wybierz `--member nazwa.json`. Dla JSONL/NDJSON parser działa bez dodatkowych bibliotek. Polecenie inspect wypisuje tylko nazwy pól i typy pierwszego rekordu (nie treść).

**Nie przyjmujemy, że przykładowe mapowanie odpowiada rzeczywistemu eksportowi CBOSA.** Po sprawdzeniu formatu wprowadź mapowanie ścieżek do pól w kopii scripts/mapping.example.json. Wymagamy identyfikatora, sygnatury, sądu, daty orzeczenia, organu, wyniku i prawidłowego URL orzeczenia. Brak danych o dacie wpływu/prawomocności nie jest traktowany jako zero ani wartość domyślna. Jeśli rzeczywisty eksport ma osobny identyfikator bez URL, potwierdź dokładny format adresów na podstawie kart źródłowych i dopiero dodaj adapter. Nie zgadujemy adresów. Dane wejściowe muszą mieć daty ISO YYYY-MM-DD.

```sh
# Test na rzeczywistych, przygotowanych metadanych z prototypu:
python3 scripts/import_cbosa.py import docs/data/cases.json --array records.item --db radar.db --retrieved 2026-12-26
python3 scripts/import_cbosa.py export --db radar.db --output subset.json --topic "Informacja publiczna" --limit 1000
# Otwórz zakładkę Źródła i import, wybierz subset.json.
```

Przy kolejnych plikach użyj tego samego DB: istniejący rekord zastępuje nowy rekord o tym samym identyfikatorze. Import domyślnie atomowy: błąd mapowania cofa zmiany. `--allow-rejects` świadomie dopuszcza odrzucenia; raport pokaże ich liczbę. `--replace` wyłącznie dla świadomie potwierdzonego kompletnego nowego zrzutu, najlepiej w osobnej bazie przed zamianą. Nie traktujemy przyrostu jako podstawy do usuwania brakujących pozycji. Format zmian/usunięć i sumy kontrolne NSA wymagają weryfikacji po uzyskaniu eksportu.

## Rozwój po uzyskaniu zrzutu

- Weryfikacja schematu i liczebności, powiązania WSA → NSA, duplikaty po ID dokumentu (nie po samej sygnaturze), zmian i usunięć.
- Rozpoznawanie organów z utrzymywanym słownikiem i identyfikacją jednostek, zamiast uznawania wszystkich burmistrzów za ten sam organ. Przypisanie niepewne oznaczone jako nieustalone.
- Klasyfikacja skutków wyroków i przyczyn oparta na sentencji z ręcznie zweryfikowaną próbką. Oddalenie kasacji nie jest automatycznie wygraną urzędu.
- Weryfikacja pokrycia między oficjalnym sprawozdaniem i zrzutem CBOSA, nie mieszamy liczby spraw z liczbą orzeczeń.
- Pełnotekstowy indeks SQLite FTS5 lub OpenSearch oraz wyszukiwanie semantyczne po przygotowanych fragmentach. Źródłowe cytaty i powiązanie z obowiązującą wersją przepisu z ELI; bez odanonimizowania stron. Chronologia i rozbieżności orzeczeń zamiast prognoz wygranej.
- Cotygodniowy przyrost i comiesięczny pełny plik według komunikatu NSA; automat po potwierdzeniu protokołu, testach i budżecie dysku. Nie uruchomiono automatycznego pobierania nieznanego archiwum.
