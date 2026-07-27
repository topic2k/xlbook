from __future__ import annotations

from typing import Optional

from .. import const
from . import ComponentsDB, MODUL_TYPE_SPECS
from .db import _props_with_values, _DEFAULT_MODUL_SPEC


def init_sample_database(path: Optional[str] = None, force: bool = False) -> str:
    """Erzeugt eine Beispiel-DB. Gibt den Pfad zurueck.

    Wenn die DB bereits Daten enthaelt und ``force`` False ist, wird sie
    unveraendert zurueckgegeben.
    """
    db = ComponentsDB(path)
    try:
        if not db.is_empty() and not force:
            return db.path
        if force:
            db._conn.execute('DELETE FROM component_props')
            db._conn.execute('DELETE FROM components')
            db._conn.commit()

        # ---- Netzteile ------------------------------------------------
        g_nt = db.add_component(const.KIND_GROUP, 'Netzteile', position=0)
        nt_extra = db.add_component(
            const.KIND_NETZTEIL, 'Netzteil 1', parent_id=g_nt, position=0,
            props=_props_with_values(const.KIND_NETZTEIL, {
                const.KEY_STANDORT: 'Technikraum UG',
                const.KEY_HERSTELLER: 'FG',
                const.KEY_MODELL: 'FG24204',
                const.KEY_EINBAUDATUM: '2022-05-12',
                'sicherung': 'UV-UG/F12',
                'anzahl_akkus': 2,
                'akku_hersteller': 'Yuasa',
                'akku_typ': 'NP12-12',
                'akku_datum': '2025-02-10',
                'ruhestrom': '120 mA',
                'alarmstrom': '450 mA',
                'ladespannung': '27,3 V',
                'akkuspannung': '26,8 V',
                'spannung_10min': '24,1 V',
            }),
        )
        nt_bmz1 = db.add_component(
            const.KIND_NETZTEIL, 'Netzteil BMZ 1', parent_id=g_nt, position=1,
            props=_props_with_values(const.KIND_NETZTEIL, {
                const.KEY_STANDORT: 'BMZ-Raum EG',
                const.KEY_HERSTELLER: 'Notifier',
                const.KEY_MODELL: 'NF-PSU',
                const.KEY_EINBAUDATUM: '2023-09-01',
                'sicherung': 'UV-EG/F3',
                'anzahl_akkus': 2,
                'akku_hersteller': 'Yuasa',
                'akku_typ': 'NP17-12',
                'akku_datum': '2025-01-20',
                'ruhestrom': '95 mA',
                'alarmstrom': '380 mA',
                'ladespannung': '27,4 V',
                'akkuspannung': '26,9 V',
                'spannung_10min': '24,5 V',
            }),
        )
        nt_bmz2 = db.add_component(
            const.KIND_NETZTEIL, 'Netzteil BMZ 2', parent_id=g_nt, position=2,
            props=_props_with_values(const.KIND_NETZTEIL, {
                const.KEY_STANDORT: 'BMZ-Raum 1. OG',
                const.KEY_HERSTELLER: 'Esser',
                const.KEY_MODELL: 'IQ8-PSU',
                const.KEY_EINBAUDATUM: '2024-04-15',
                'sicherung': 'UV-OG/F7',
                'anzahl_akkus': 2,
                'akku_hersteller': 'Panasonic',
                'akku_typ': 'LC-R127R2PG',
                'akku_datum': '2025-03-05',
                'ruhestrom': '110 mA',
                'alarmstrom': '420 mA',
                'ladespannung': '27,5 V',
                'akkuspannung': '27,0 V',
                'spannung_10min': '24,3 V',
            }),
        )
        # Variable wird beim Verlinken weiter unten genutzt; hier markieren.
        _ = nt_extra

        # ---- BMZ's ----------------------------------------------------
        g_bmz = db.add_component(const.KIND_GROUP, "BMZ's", position=1)
        bmz1 = db.add_component(
            const.KIND_BMZ, 'BMZ 1', parent_id=g_bmz, position=0,
            props=_props_with_values(const.KIND_BMZ, {
                const.KEY_STANDORT: 'BMZ-Raum EG',
                const.KEY_HERSTELLER: 'Notifier',
                const.KEY_MODELL: 'NF3000',
                const.KEY_EINBAUDATUM: '2023-09-01',
                'sicherung': 'UV-EG/F3',
                'vernetzt': '1',
                'netzteil_id': nt_bmz1,
            }),
        )
        ring1 = db.add_component(const.KIND_RING, 'Ring 1', parent_id=bmz1, position=0,
                                 props=[])
        # Ring 1 -> Melder
        g_melder = db.add_component(const.KIND_GROUP, 'Melder', parent_id=ring1, position=0)
        db.add_component(
            const.KIND_MELDER, 'Melder 1', parent_id=g_melder, position=0,
            props=_props_with_values(const.KIND_MELDER, {
                const.KEY_TYP: 'OOH',
                const.KEY_EINBAUDATUM: '2023-09-01',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_HARDWAREADRESSE: 1,
                const.KEY_GRUPPENNUMMER: 1,
                const.KEY_MELDERNUMMER: 1,
                const.KEY_MELDERTEXT: 'Foyer EG',
            }),
        )
        db.add_component(
            const.KIND_MELDER, 'Melder 2', parent_id=g_melder, position=1,
            props=_props_with_values(const.KIND_MELDER, {
                const.KEY_TYP: 'OOH',
                const.KEY_EINBAUDATUM: '2023-09-01',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_HARDWAREADRESSE: 2,
                const.KEY_GRUPPENNUMMER: 1,
                const.KEY_MELDERNUMMER: 2,
                const.KEY_MELDERTEXT: 'Flur EG',
            }),
        )
        db.set_zone_text(bmz1, const.KIND_MELDER, 1, 'Foyer / Flur EG')
        # Ring 1 -> Module (je ein Beispielmodul pro bekanntem Modul-Typ).
        g_modul = db.add_component(const.KIND_GROUP, 'Module', parent_id=ring1, position=1)

        # M701: keine eigene Gruppen-/Meldernummer, ein Ausgang.
        m_m701 = db.add_component(
            const.KIND_MODUL, 'Modul M701', parent_id=g_modul, position=0,
            props=_props_with_values(const.KIND_MODUL, {
                const.KEY_TYP: 'M701',
                const.KEY_EINBAUDATUM: '2023-09-01',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_HARDWAREADRESSE: 11,
                const.KEY_MELDERTEXT: 'RWA-Ausgang',
            }),
        )
        db.add_component(
            const.KIND_AUSGANG, 'Ausgang 1', parent_id=m_m701, position=0,
            props=_props_with_values(const.KIND_AUSGANG, {
                const.KEY_FUNKTION: 'Ansteuerung RWA',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_GRUPPENNUMMER: 5,
                const.KEY_MELDERNUMMER: 1,
            }),
        )

        # M710: keine eigene Gruppen-/Meldernummer, ein Eingang.
        m_m710 = db.add_component(
            const.KIND_MODUL, 'Modul M710', parent_id=g_modul, position=1,
            props=_props_with_values(const.KIND_MODUL, {
                const.KEY_TYP: 'M710',
                const.KEY_EINBAUDATUM: '2023-09-01',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_HARDWAREADRESSE: 12,
                const.KEY_MELDERTEXT: 'Netzteil-Störmeldung',
            }),
        )
        m_m710_eingang = db.add_component(
            const.KIND_EINGANG, 'Eingang 1', parent_id=m_m710, position=0,
            props=_props_with_values(const.KIND_EINGANG, {
                const.KEY_FUNKTION: 'Stoerung Netzteil 1',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_GRUPPENNUMMER: 6,
                const.KEY_MELDERNUMMER: 1,
            }),
        )
        db.set_prop(nt_extra, 'eingang_id', str(m_m710_eingang))

        # M720: keine eigene Gruppen-/Meldernummer, zwei Eingaenge.
        m_m720 = db.add_component(
            const.KIND_MODUL, 'Modul M720', parent_id=g_modul, position=2,
            props=_props_with_values(const.KIND_MODUL, {
                const.KEY_TYP: 'M720',
                const.KEY_EINBAUDATUM: '2023-09-01',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_HARDWAREADRESSE: 13,
                const.KEY_MELDERTEXT: 'Technik-Störungen',
            }),
        )
        db.add_component(
            const.KIND_EINGANG, 'Eingang 1', parent_id=m_m720, position=0,
            props=_props_with_values(const.KIND_EINGANG, {
                const.KEY_FUNKTION: 'Stoerung Lueftung',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_GRUPPENNUMMER: 7,
                const.KEY_MELDERNUMMER: 1,
            }),
        )
        db.add_component(
            const.KIND_EINGANG, 'Eingang 2', parent_id=m_m720, position=1,
            props=_props_with_values(const.KIND_EINGANG, {
                const.KEY_FUNKTION: 'Stoerung Heizung',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_GRUPPENNUMMER: 7,
                const.KEY_MELDERNUMMER: 2,
            }),
        )

        # M721: keine eigene Gruppen-/Meldernummer, zwei Eingaenge + ein Ausgang.
        m_m721 = db.add_component(
            const.KIND_MODUL, 'Modul M721', parent_id=g_modul, position=3,
            props=_props_with_values(const.KIND_MODUL, {
                const.KEY_TYP: 'M721',
                const.KEY_EINBAUDATUM: '2023-09-01',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_HARDWAREADRESSE: 14,
                const.KEY_MELDERTEXT: 'Türsteuerung',
            }),
        )
        db.add_component(
            const.KIND_EINGANG, 'Eingang 1', parent_id=m_m721, position=0,
            props=_props_with_values(const.KIND_EINGANG, {
                const.KEY_FUNKTION: 'Tuerkontakt',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_GRUPPENNUMMER: 8,
                const.KEY_MELDERNUMMER: 1,
            }),
        )
        db.add_component(
            const.KIND_EINGANG, 'Eingang 2', parent_id=m_m721, position=1,
            props=_props_with_values(const.KIND_EINGANG, {
                const.KEY_FUNKTION: 'Sabotagekontakt',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_GRUPPENNUMMER: 8,
                const.KEY_MELDERNUMMER: 2,
            }),
        )
        db.add_component(
            const.KIND_AUSGANG, 'Ausgang 1', parent_id=m_m721, position=2,
            props=_props_with_values(const.KIND_AUSGANG, {
                const.KEY_FUNKTION: 'Ansteuerung Tuer',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_GRUPPENNUMMER: 8,
                const.KEY_MELDERNUMMER: 3,
            }),
        )

        # eK 4/2: hat eigene Gruppen-/Meldernummer, vier Eingaenge + zwei Ausgaenge.
        m_ek = db.add_component(
            const.KIND_MODUL, 'Modul eK 4/2', parent_id=g_modul, position=4,
            props=_props_with_values(const.KIND_MODUL, {
                const.KEY_TYP: 'eK 4/2',
                const.KEY_EINBAUDATUM: '2023-09-01',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_HARDWAREADRESSE: 15,
                const.KEY_GRUPPENNUMMER: 9,
                const.KEY_MELDERNUMMER: 1,
                const.KEY_MELDERTEXT: 'Technikmodul eK 4/2',
            }),
        )
        for i in range(4):
            db.add_component(
                const.KIND_EINGANG, f'Eingang {i + 1}', parent_id=m_ek, position=i,
                props=_props_with_values(const.KIND_EINGANG, {
                    const.KEY_FUNKTION: f'Eingang {i + 1}',
                    const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                    const.KEY_GRUPPENNUMMER: 9,
                    const.KEY_MELDERNUMMER: i + 2,
                }),
            )
        for i in range(2):
            db.add_component(
                const.KIND_AUSGANG, f'Ausgang {i + 1}', parent_id=m_ek, position=4 + i,
                props=_props_with_values(const.KIND_AUSGANG, {
                    const.KEY_FUNKTION: f'Ausgang {i + 1}',
                    const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                    const.KEY_GRUPPENNUMMER: 9,
                    const.KEY_MELDERNUMMER: 6 + i,
                }),
            )

        # ---- Weitere Ringe an BMZ 1 ----------------------------------
        def _populate_simple_ring(ring_id: int, group_no: int,
                                  melder_count: int,
                                  modul_specs: list[tuple[str, str]]) -> None:
            """Legt in einem Ring eine Melder-Gruppe (mit ``melder_count``
            Meldern) und eine Modul-Gruppe (mit den in ``modul_specs``
            angegebenen Modulen ``(typ, name)``) an.

            ``group_no`` wird als Gruppennummer fuer Melder/Eingaenge/
            Ausgaenge der ohne eigene Nummer ausgestatteten Module
            verwendet.
            """
            g_meld = db.add_component(const.KIND_GROUP, 'Melder', parent_id=ring_id, position=0)
            for i in range(melder_count):
                db.add_component(
                    const.KIND_MELDER, f'Melder {i + 1}', parent_id=g_meld, position=i,
                    props=_props_with_values(const.KIND_MELDER, {
                        const.KEY_TYP: 'OOH',
                        const.KEY_EINBAUDATUM: '2023-09-01',
                        const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                        const.KEY_HARDWAREADRESSE: i + 1,
                        const.KEY_GRUPPENNUMMER: group_no,
                        const.KEY_MELDERNUMMER: i + 1,
                        const.KEY_MELDERTEXT: f'Meldertext {group_no}.{i + 1}',
                    }),
                )
            if not modul_specs:
                return
            g_mod = db.add_component(const.KIND_GROUP, 'Module', parent_id=ring_id, position=1)
            for mi, (mtyp, mname) in enumerate(modul_specs):
                spec_ = MODUL_TYPE_SPECS.get(mtyp, _DEFAULT_MODUL_SPEC)
                m_props = {
                    const.KEY_TYP: mtyp,
                    const.KEY_EINBAUDATUM: '2023-09-01',
                    const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                    const.KEY_HARDWAREADRESSE: 100 + group_no * 10 + mi,
                    const.KEY_MELDERTEXT: mname,
                }
                if spec_.get('has_own_number'):
                    m_props[const.KEY_GRUPPENNUMMER] = group_no + 10 + mi
                    m_props[const.KEY_MELDERNUMMER] = 1
                m_id = db.add_component(
                    const.KIND_MODUL, mname, parent_id=g_mod, position=mi,
                    props=_props_with_values(const.KIND_MODUL, m_props),
                )
                # Eingaenge
                for ei in range(int(spec_.get('max_inputs', 0))):
                    db.add_component(
                        const.KIND_EINGANG, f'Eingang {ei + 1}',
                        parent_id=m_id, position=ei,
                        props=_props_with_values(const.KIND_EINGANG, {
                            const.KEY_FUNKTION: f'Eingang {ei + 1}',
                            const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                            const.KEY_GRUPPENNUMMER: group_no + 20 + mi,
                            const.KEY_MELDERNUMMER: ei + 1,
                        }),
                    )
                # Ausgaenge
                base = int(spec_.get('max_inputs', 0))
                for oi in range(int(spec_.get('max_outputs', 0))):
                    db.add_component(
                        const.KIND_AUSGANG, f'Ausgang {oi + 1}',
                        parent_id=m_id, position=base + oi,
                        props=_props_with_values(const.KIND_AUSGANG, {
                            const.KEY_FUNKTION: f'Ausgang {oi + 1}',
                            const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                            const.KEY_GRUPPENNUMMER: group_no + 20 + mi,
                            const.KEY_MELDERNUMMER: base + oi + 1,
                        }),
                    )

        ring2 = db.add_component(const.KIND_RING, 'Ring 2', parent_id=bmz1, position=1, props=[])
        _populate_simple_ring(
            ring2, group_no=2, melder_count=4,
            modul_specs=[('M710', 'Modul 1'), ('M720', 'Modul 2')],
        )
        ring3 = db.add_component(const.KIND_RING, 'Ring 3', parent_id=bmz1, position=2, props=[])
        _populate_simple_ring(
            ring3, group_no=3, melder_count=6,
            modul_specs=[('M701', 'Modul 1'), ('eK 4/2', 'Modul 2')],
        )

        # ---- BMZ 2 ----------------------------------------------------
        bmz2 = db.add_component(
            const.KIND_BMZ, 'BMZ 2', parent_id=g_bmz, position=1,
            props=_props_with_values(const.KIND_BMZ, {
                const.KEY_STANDORT: 'BMZ-Raum 1. OG',
                const.KEY_HERSTELLER: 'Esser',
                const.KEY_MODELL: 'IQ8Control C',
                const.KEY_EINBAUDATUM: '2024-04-15',
                'sicherung': 'UV-OG/F7',
                'vernetzt': '1',
                const.KEY_NETZTEIL_ID: nt_bmz2,
            }),
        )
        bmz2_ring1 = db.add_component(const.KIND_RING, 'Ring 1', parent_id=bmz2, position=0, props=[])
        _populate_simple_ring(
            bmz2_ring1, group_no=11, melder_count=5,
            modul_specs=[('M721', 'Modul 1')],
        )
        bmz2_ring2 = db.add_component(const.KIND_RING, 'Ring 2', parent_id=bmz2, position=1, props=[])
        _populate_simple_ring(
            bmz2_ring2, group_no=12, melder_count=3,
            modul_specs=[('M710', 'Modul 1'), ('M701', 'Modul 2')],
        )

        # ---- Sonstiges ------------------------------------------------
        g_fw = db.add_component(const.KIND_GROUP, 'Sonstiges', position=2)
        db.add_component(
            const.KIND_HAUPTMELDER, 'Hauptmelder', parent_id=g_fw, position=0,
            props=_props_with_values(const.KIND_HAUPTMELDER, {
                const.KEY_STANDORT: 'Feuerwehr-Zugang Haupteingang',
                'konzessionaer': 'Bosch',
                'min': 'FPI-510123',
                'kennwort': 'geheim',
            }),
        )
        db.add_component(
            const.KIND_FIBS, 'FIBS', parent_id=g_fw, position=1,
            props=_props_with_values(const.KIND_FIBS, {
                const.KEY_STANDORT: 'Feuerwehr-Informationszentrale',
                const.KEY_HERSTELLER: 'Sysco',
                const.KEY_MODELL: 'FIBS-2',
                const.KEY_EINBAUDATUM: '2023-09-01',
                'laufkartengroesse': 'A4',
            }),
        )
        db.add_component(
            const.KIND_SCHLUESSELDEPOT, 'Schlüsseldepot', parent_id=g_fw, position=2,
            props=_props_with_values(const.KIND_SCHLUESSELDEPOT, {
                const.KEY_STANDORT: 'Fassade Haupteingang',
                const.KEY_HERSTELLER: 'Kruse',
                const.KEY_MODELL: 'SD3',
                const.KEY_EINBAUDATUM: '2023-09-01',
            }),
        )
        db.add_component(
            const.KIND_FREISCHALTELEMENT, 'Freischaltelement', parent_id=g_fw, position=3,
            props=_props_with_values(const.KIND_FREISCHALTELEMENT, {
                const.KEY_STANDORT: 'Feuerwehr-Zugang Haupteingang',
                const.KEY_HERSTELLER: 'Kruse',
                const.KEY_MODELL: 'FSE 2003',
                const.KEY_EINBAUDATUM: '2023-09-01',
            }),
        )
        db.add_component(
            const.KIND_WACHDIENST, 'Wachdienst', parent_id=g_fw, position=4,
            props=_props_with_values(const.KIND_WACHDIENST, {
                'name': 'Sicherheitsdienst Musterstadt',
                'telefonnummer': '+49 123 456789',
                'ident_nr': 'WD-4711',
                'kennwort': 'Brandmeldeanlage',
                'linienbelegung': '[{"nr": "1", "bezeichnung": "Haupteingang"}, {"nr": "2", "bezeichnung": "Nebeneingang"}]',
                'bemerkungen': 'Interventionszeit ca. 20 Minuten.',
            }),
        )

        return db.path
    finally:
        db.close()
