"""Install the full index front end only after a validated manifest exists."""
from pathlib import Path
import json,shutil
root=Path(__file__).resolve().parents[1]
docs=root/"docs"
m=json.loads((docs/"data/full-index/manifest.json").read_text())
assert m["coverage"]=="full_archive"
for p in (root/"index-ui").iterdir():
    if p.is_file():shutil.copyfile(p,docs/p.name)
p=docs/"index.html";s=p.read_text()
s=s.replace("NSA RADAR 0.2","NSA RADAR 0.3").replace("Radar Administracji · v0.2","Radar Administracji · v0.3")
s=s.replace('href="style.css?v=02-20261226"','href="style.css?v=03-20261227"').replace('src="app.js?v=02-20261226"','src="app.js?v=03-20261227"')
old='<a href="#cases" data-tab="cases">Orzeczenia</a>'
assert old in s
s=s.replace(old,'<a href="index-search.html">Orzeczenia</a><a href="#cases" data-tab="cases">Przykłady</a>')
s=s.replace('<a href="#cases">Wyszukiwarka 36 wybranych orzeczeń</a>', '<a href="index-search.html">Przeszukaj pełny indeks orzeczeń</a> · <a href="#cases">36 opracowanych przykładów</a>')
s=s.replace('<h2>Znajdź orzeczenie</h2>','<h2>Wybrane orzeczenia: przykłady</h2>')
s=s.replace('Szukaj po sygnaturze, organie, temacie lub treści opisu.', 'Przeglądaj wybrane przykłady i opracowania. <a href="index-search.html">Przejdź do pełnej wyszukiwarki metadanych</a>.')
s=s.replace('Wyszukiwanie poszczególnych orzeczeń na razie obejmuje odrębny zbiór pilotażowy.', 'Pełny indeks metadanych obejmuje wszystkie orzeczenia w tym archiwum. <a href="index-search.html">Otwórz wyszukiwarkę</a>. Odrębny zbiór 36 przykładów zawiera bezpośrednio zweryfikowane odnośniki.')
p.write_text(s)
