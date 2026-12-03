import json
import os
import sqlite3
import unittest
from contextlib import redirect_stdout
from datetime import date
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import generate_data as feeder


class ConfigFilesTest(unittest.TestCase):
    def setUp(self):
        sqlite3.register_converter("DATE", lambda value: date.fromisoformat(value.decode()))
        db = sqlite3.connect(":memory:", detect_types=sqlite3.PARSE_DECLTYPES)
        self.addCleanup(db.close)
        self.db = db
        db.executescript(Path(__file__).with_name("config_fixture.sql").read_text(encoding="utf-8"))
        def execute_query(sql):
            return db.execute(sql).fetchall()

        query_patch = patch.object(feeder, "execute_query", execute_query)
        query_patch.start()
        self.addCleanup(query_patch.stop)

        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(temp.name)
        self.output = Path("output/config")

    def read(self, section, dataset):
        path = self.output / section / f"test_{dataset}.json"
        return json.loads(path.read_text(encoding="utf-8"))

    def test_classes_are_collected_once_per_dataset(self):
        with redirect_stdout(StringIO()):
            feeder.generate_classes_json_files()
        self.assertEqual(self.read("classes", "north"), {
            "data": {"id": 1, "name": "TEST NORTH", "description": "series A"},
            "classes": [
                {"id": 10, "name": "forest", "description": "native"},
                {"id": 20, "name": "water"},
            ],
        })
        self.assertEqual(self.read("classes", "south")["classes"], [
            {"id": 30, "name": "field", "description": "open"},
        ])
        self.assertEqual(self.read("classes", "empty")["classes"], [])

    def test_filter_file_contains_dataset_fields_at_the_root(self):
        with redirect_stdout(StringIO()):
            feeder.generate_filter_json_files()
        self.assertEqual(self.read("filters", "south"), {
            "id": 2, "name": "TEST SOUTH", "description": "series B",
        })
        self.assertEqual(self.read("filters", "empty"), {"id": 3, "name": "TEST EMPTY"})

    def test_lois_are_only_associated_layers_with_empty_name_lists(self):
        with redirect_stdout(StringIO()):
            feeder.generate_lois_json_files()
        self.assertEqual(self.read("lois", "north")["lois"], [
            {"gid": 1, "name": "uf", "loinames": []},
            {"gid": 2, "name": "mun", "loinames": []},
            {"gid": 3, "name": "consunit", "loinames": []},
        ])
        self.assertEqual(self.read("lois", "south")["lois"], [
            {"gid": 3, "name": "consunit", "loinames": []},
            {"gid": 4, "name": "indi", "loinames": []},
            {"gid": 5, "name": "other", "loinames": []},
        ])
        self.assertEqual(self.read("lois", "empty")["lois"], [])

    def test_periods_are_normalized_deduplicated_and_ordered_per_dataset(self):
        with redirect_stdout(StringIO()):
            feeder.generate_periods_json_files()
        self.assertEqual(self.read("periods", "north")["periods"], [
            {"startDate": {"year": 1500, "month": 8, "day": 10},
             "endDate": {"year": 2000, "month": 7, "day": 31}, "features": []},
            {"startDate": {"year": 2023, "month": 8, "day": 1},
             "endDate": {"year": 2024, "month": 7, "day": 31}, "features": []},
        ])
        self.assertEqual(self.read("periods", "south")["periods"], [
            {"startDate": {"year": 1499, "month": 7, "day": 31},
             "endDate": {"year": 1500, "month": 8, "day": 1}, "features": []},
            {"startDate": {"year": 1500, "month": 8, "day": 10},
             "endDate": {"year": 2007, "month": 7, "day": 31}, "features": []},
            {"startDate": {"year": 2024, "month": 2, "day": 29},
             "endDate": {"year": 2025, "month": 1, "day": 15}, "features": []},
        ])
        self.assertEqual(self.read("periods", "empty")["periods"], [])

    def test_loinames_include_only_nonnull_municipality_and_state_codes(self):
        with redirect_stdout(StringIO()):
            feeder.generate_loinames_json_files()
        north = {layer["name"]: layer for layer in self.read("loinames", "north")["lois"]}
        self.assertEqual(set(north), {"uf", "mun", "consunit"})
        self.assertEqual(north["uf"], {
            "gid": 1, "name": "uf", "loinames": [
                {"gid": 101, "loiname": "Mato Grosso"},
                {"gid": 112, "loiname": "Goiás", "codibge": 52},
            ],
        })
        self.assertEqual(north["consunit"]["loinames"], [
            {"gid": 105, "loiname": "Reserva Azul"},
        ])
        self.assertEqual(self.read("loinames", "south")["lois"], [
            {"gid": 3, "name": "consunit", "loinames": []},
            {"gid": 4, "name": "indi", "loinames": [
                {"gid": 106, "loiname": "Área Sul"}, {"gid": 113, "loiname": "Aldeia Norte"},
            ]},
            {"gid": 5, "name": "other", "loinames": [{"gid": 114, "loiname": "Outra área"}]},
        ])
        self.assertEqual(self.read("loinames", "empty")["lois"], [])

    def test_loinames_reject_invalid_state_codes(self):
        for code in (99, 5100001):
            with self.subTest(code=code):
                self.db.execute("UPDATE loinames SET codibge = ? WHERE gid = 112", (code,))
                with self.assertRaisesRegex(ValueError, f"Goiás.*{code}"):
                    feeder.generate_loinames_json_files()
                self.assertFalse(self.output.exists())

    def test_loinames_reject_missing_municipality_code(self):
        self.db.execute("UPDATE loinames SET codibge = NULL WHERE gid = 115")
        with self.assertRaisesRegex(ValueError, "Rio Azul_Goiás.*115.*codibge"):
            feeder.generate_loinames_json_files()
        self.assertFalse(self.output.exists())

    def test_dashboard_can_read_municipality_names_and_state_suffixes(self):
        with redirect_stdout(StringIO()):
            feeder.generate_loinames_json_files()
        municipalities = next(layer for layer in self.read("loinames", "north")["lois"]
                              if layer["name"] == "mun")
        self.assertEqual(municipalities["gid"], 2)
        parsed = []
        for entry in municipalities["loinames"]:
            # The dashboard reads the municipality and state at indices 0 and 1.
            municipality, state = entry["loiname"].split("_")
            parsed.append((entry["gid"], municipality, state, entry["codibge"]))
        self.assertEqual(parsed, [
            (102, "Vila Nova", "Mato Grosso", 5100001),
            (103, "Vila Nova", "Goiás", 5200001),
            (104, "Lago Azul", "mAtO gRoSsO", 5100002),
            (107, "Serra Azul", "Mato Grosso", 5100003),
            (108, "Porto do Vale inválido", "Goiás", 5200002),
            (109, "Porto do Vale", "Goiás", 5200003),
            (110, "Vila", "Mato Grosso", 5100004),
            (111, "Serra de Dentro", "Mato Grosso", 5100005),
            (115, "Rio Azul", "Goiás", 5200004),
        ])
