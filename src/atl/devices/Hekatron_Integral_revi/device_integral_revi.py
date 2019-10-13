# -*- coding: utf-8 -*-


class Device():
    def finalize_entry(self):
        for col in self.columns:
            try:
                if col.valueGetter not in self.evententry:
                    self.evententry[col.valueGetter] = ''
            except KeyError:
                self.post_msg += 'KeyError(%s): %s' % (repr(col.valueGetter), repr(self.evententry))

        # Unbekannte Ereignisse melden

        # 'Liste' informieren
        self.post_new_entry(self.evententry)
