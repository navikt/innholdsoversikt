import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch


class InnholdsoversiktStatusTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        credentials = self.root / "credentials.json"
        credentials.write_text('{"project_id": "test"}', encoding="utf-8")
        with patch.dict(os.environ, {"GCP_BQ_OPPDATERING_CREDS": str(credentials)}):
            import main

        self.prepare = main.forbered_innholdsoversikt_datasett
        walk = os.walk
        self.enterContext(
            patch(
                "main.os.walk",
                side_effect=lambda path: walk(self.root / path.removeprefix("/tmp/")),
            )
        )

    def write_export(self, export, content_id, publish_from=None):
        directory = "archive" if export == "arkivert" else "www.nav.no"
        destination = self.root / f"enonic-{export}" / directory
        destination.mkdir(parents=True, exist_ok=True)
        (destination / f"{content_id}.json").write_text(
            json.dumps(
                {
                    "_id": content_id,
                    "_path": f"/{directory}/{content_id}",
                    "publish": {"from": publish_from},
                    "data": {"customPath": f"/{content_id}"},
                }
            ),
            encoding="utf-8",
        )

    def test_status_follows_export_regardless_of_publish_date(self):
        publish_from = "2026-01-01T00:00:00Z"
        self.write_export("publisert", "live", publish_from)
        self.write_export("avpublisert", "draft")
        self.write_export("avpublisert", "previously-live", publish_from)
        self.write_export("arkivert", "archived")

        result = self.prepare().set_index("_id")

        self.assertEqual(
            result["status"].to_dict(),
            {
                "live": "publisert",
                "draft": "avpublisert",
                "previously-live": "avpublisert",
                "archived": "arkivert",
            },
        )
        self.assertEqual(result.loc["previously-live", "publishFrom"], publish_from)

    def test_empty_unpublished_export_does_not_change_published_rows(self):
        self.write_export("publisert", "live", "2026-01-01T00:00:00Z")

        result = self.prepare()

        self.assertEqual(result["status"].tolist(), ["publisert"])
        self.assertEqual(result["level_1"].tolist(), ["live"])
