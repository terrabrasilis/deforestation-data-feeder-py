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
        ])
        self.assertEqual(self.read("lois", "empty")["lois"], [])

    def test_periods_use_both_dates_and_are_ordered_per_dataset(self):
        with redirect_stdout(StringIO()):
            feeder.generate_periods_json_files()
        self.assertEqual(self.read("periods", "north")["periods"], [
            {"startDate": {"year": 1500, "month": 8, "day": 10},
             "endDate": {"year": 2000, "month": 7, "day": 31}, "features": []},
            {"startDate": {"year": 2023, "month": 8, "day": 1},
             "endDate": {"year": 2024, "month": 7, "day": 31}, "features": []},
        ])
        self.assertEqual(self.read("periods", "south")["periods"], [
            {"startDate": {"year": 1500, "month": 7, "day": 31},
             "endDate": {"year": 1500, "month": 8, "day": 1}, "features": []},
            {"startDate": {"year": 2024, "month": 2, "day": 29},
             "endDate": {"year": 2025, "month": 1, "day": 15}, "features": []},
        ])
        self.assertEqual(self.read("periods", "empty")["periods"], [])

    def test_loinames_use_geographic_gid_and_keep_any_nonnull_codibge(self):
        with redirect_stdout(StringIO()):
            feeder.generate_loinames_json_files()
        north = {layer["name"]: layer for layer in self.read("loinames", "north")["lois"]}
        self.assertEqual(set(north), {"uf", "mun", "consunit"})
        self.assertEqual(north["uf"], {
            "gid": 1, "name": "uf", "loinames": [{"gid": 101, "loiname": "Mato Grosso"}],
        })
        self.assertEqual(north["consunit"]["loinames"], [
            {"gid": 105, "loiname": "Reserva Azul", "codibge": 71},
        ])
        self.assertEqual(self.read("loinames", "south")["lois"], [
            {"gid": 3, "name": "consunit", "loinames": []},
            {"gid": 4, "name": "indi", "loinames": [{"gid": 106, "loiname": "Área Sul"}]},
        ])
        self.assertEqual(self.read("loinames", "empty")["lois"], [])

    def test_municipalities_normalize_missing_and_invalid_state_suffixes(self):
        with redirect_stdout(StringIO()):
            feeder.generate_loinames_json_files()
        municipalities = next(layer for layer in self.read("loinames", "north")["lois"]
                              if layer["name"] == "mun")
        self.assertEqual(municipalities, {
            "gid": 2, "name": "mun", "loinames": [
                {"gid": 102, "loiname": "Vila Nova_Mato Grosso", "codibge": 5100001},
                {"gid": 103, "loiname": "Vila Nova_Goiás", "codibge": 5200001},
                {"gid": 104, "loiname": "Lago Azul_mAtO gRoSsO", "codibge": 5100002},
                {"gid": 107, "loiname": "Serra Azul_Mato Grosso", "codibge": 5100003},
                {"gid": 108, "loiname": "Porto_do Vale_Goiás", "codibge": 5200002},
            ],
        })
