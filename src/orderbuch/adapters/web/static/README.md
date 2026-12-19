# Bibliotheken für den Browser

Jede Bibliothek liegt als unveränderte, minifizierte Datei einer festen
Version in diesem Verzeichnis (ADR-0007). Ein Update tauscht die Datei
und die Zeile hier aus; `tests/web/test_analysis.py` prüft die
Prüfsummen. `charts.js` und `theme.js` sind eigener Code des Orderbuchs.

| Datei | Bibliothek | Version | Lizenz | Quelle | SHA-256 |
| --- | --- | --- | --- | --- | --- |
| `htmx.min.js` | htmx | 2.0.4 | 0BSD | npm-Paket `htmx.org`, `dist/htmx.min.js`, über https://unpkg.com/htmx.org@2.0.4/dist/htmx.min.js | `e209dda5c8235479f3166defc7750e1dbcd5a5c1808b7792fc2e6733768fb447` |
| `echarts.min.js` | Apache ECharts | 6.1.0 | Apache-2.0 | npm-Paket `echarts`, `dist/echarts.min.js`, über https://unpkg.com/echarts@6.1.0/dist/echarts.min.js | `b66b25aeb4df84e33199dc21694014d336d222cbd9deb0e5a7c14bd6aa0d0fd0` |
