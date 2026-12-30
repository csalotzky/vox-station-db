import unittest

from station_ingest.countries.ru import latin, register_rows

HEADER = "<tr><th>Категория радиостанции</th><th>Местонахождение редакции</th><th>Наименование радиостанции</th><th>Код PI</th></tr>"


def page(*rows):
    body = "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows)
    return {"url": "https://example.test/", "retrieved_on": "2026-12-30", "content": f"<table>{HEADER}{body}</table>"}


class RussianRegisterTests(unittest.TestCase):
    def test_rows_and_cyrillic_lookalike_letter(self):
        rows = register_rows(page(("Локальная радиостанция", "Урал", "Радио Один", "7191"),
                                  ("", "Центр", "Радио Пи FM", "771\u0410")))
        self.assertEqual([row["code"] for _, row in rows], ["7191", "771A"])
        self.assertEqual(rows[1][1]["pi"], "771\u0410")
        self.assertEqual(rows[1][1]["category"], "")

    def test_duplicate_and_invalid_codes_are_rejected(self):
        with self.assertRaises(ValueError):
            register_rows(page(("", "Урал", "Раз", "7191"), ("", "Урал", "Два", "7191")))
        with self.assertRaises(ValueError):
            register_rows(page(("", "Урал", "Раз", "71G1")))

    def test_latin_spelling_for_matching(self):
        self.assertEqual(latin("Юмор ФМ"), "yumor fm")


if __name__ == "__main__":
    unittest.main()
