# Abhängigkeiten und Lizenzen

Übersicht aller von **xlbook** verwendeten Pakete und deren Lizenzen.

Die Mindestversion ist Python 3.11: `wxPython` 4.4.0 und `odfdo` 3.28.0 setzen beide mindestens Python 3.11 voraus.

---

## Laufzeit-Abhängigkeiten (`dependencies`)

| Paket | Version (Mindest) | Lizenz | Lizenztyp | Quelle / Projekt |
|---|---|---|---|---|
| [defaultlist](https://pypi.org/project/defaultlist/) | ≥ 1.2.0 | MIT | Permissiv | https://github.com/c0fec0de/defaultlist |
| [lxml](https://pypi.org/project/lxml/) | ≥ 6.2.1, < 6.3.0 | BSD-3-Clause | Permissiv | https://lxml.de/ |
| [odfdo](https://pypi.org/project/odfdo/) | ≥ 3.28.0 | Apache-2.0 | Permissiv | https://github.com/jdum/odfdo |
| [openpyxl](https://pypi.org/project/openpyxl/) | ≥ 3.1.5 | MIT | Permissiv | https://openpyxl.readthedocs.io/ |
| [wxPython](https://pypi.org/project/wxPython/) | ≥ 4.4.0 | wxWindows Library Licence | LGPL + Ausnahme¹ | https://wxpython.org/ |
| [xlrd](https://pypi.org/project/xlrd/) | ≥ 2.0.2 | BSD-3-Clause | Permissiv | https://xlrd.readthedocs.io/ |

¹ Die wxWindows Library Licence basiert auf der LGPL, enthält jedoch eine ausdrückliche Ausnahme, die es erlaubt, abgeleitete Werke in binärer Form unter eigenen Bedingungen zu vertreiben – auch in proprietären Produkten.

---

## Entwicklungs-Abhängigkeiten (`dev`)

| Paket | Version | Lizenz | Lizenztyp | Quelle / Projekt |
|---|---|---|---|---|
| [pytest](https://pypi.org/project/pytest/) | nicht festgelegt (uv.lock: 9.2.0) | MIT | Permissiv | https://pytest.org/ |

---

## Transitive Abhängigkeiten (indirekt)

| Paket | Wird benötigt von | Lizenz | Lizenztyp |
|---|---|---|---|
| [lxml](https://pypi.org/project/lxml/) | odfdo | BSD-3-Clause | Permissiv |

> **Hinweis:** `lxml` ist sowohl direkte als auch transitive Abhängigkeit (via `odfdo`).

---

## Lizenz-Kurzübersicht

| Lizenz | Bedeutung |
|---|---|
| **MIT** | Sehr permissiv; Nutzung, Änderung und Weitergabe (auch kommerziell) erlaubt; Lizenztext muss beigelegt werden. |
| **BSD-3-Clause** | Permissiv; ähnlich MIT; zusätzlich darf der Name des Urhebers nicht für Werbezwecke verwendet werden. |
| **Apache-2.0** | Permissiv; erlaubt kommerzielle Nutzung; enthält explizite Patent-Lizenzgewährung und Haftungsausschluss. |
| **wxWindows Library Licence** | LGPL-basiert mit Ausnahme für proprietäre Binärverteilung; OSI-anerkannt. |

---

*Erstellt: 2026-12-25 – Angaben ohne Gewähr, maßgeblich sind die jeweiligen Lizenztexte der Pakete.*
