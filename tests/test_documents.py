
"""Required documents: image checks, upload/replace/view rules, and their effect on screening."""
import unittest

import config
from pipeline.exceptions import DocumentError
from services.documents import detect_image_type, format_size, validate_upload
from tests.helpers import login, make_client, png_bytes, upload, upload_required


APP = {
    "scholarship_id": 1,
    "student_no": "D-1",
    "name": "Doc Tester",
    "gwa": "1.3",
    "income": "70000",
    "province": "Pangasinan",
    "municipality": "Lingayen",
    "essay_score": "88",
}


class TestDocumentService(unittest.TestCase):
    def test_detects_png_jpeg_webp_by_signature(self):
        self.assertEqual(detect_image_type(png_bytes()[:16]), "png")
        self.assertEqual(
            detect_image_type(b"\xff\xd8\xff\xe0" + b"0" * 12), "jpeg"
        )
        self.assertEqual(
            detect_image_type(b"RIFF\x00\x00\x00\x00WEBPVP8 "), "webp"
        )
        self.assertIsNone(detect_image_type(b"%PDF-1.7 not an image"))

    def test_format_size_uses_kb_and_mb(self):
        self.assertEqual(format_size(500), "500 B")
        self.assertEqual(format_size(1536), "1.5 KB")
        self.assertEqual(format_size(5 * 1024 ** 2), "5.0 MB")

    def test_validate_upload_accepts_png(self):
        self.assertEqual(validate_upload("gwa_proof", png_bytes()), "png")

    def test_validate_upload_raises_document_error(self):
        too_big = png_bytes() + b"0" * config.MAX_UPLOAD_BYTES

        for doc_type, data in (
            ("gwa_proof", b""),
            ("gwa_proof", b"GIF89a....."),
            ("passport", png_bytes()),
            ("gwa_proof", too_big),
        ):
            with self.assertRaises(DocumentError):
                validate_upload(doc_type, data)

    def test_size_limit_boundary(self):
        exactly = png_bytes() + b"0" * (
            config.MAX_UPLOAD_BYTES - len(png_bytes())
        )
        self.assertEqual(len(exactly), config.MAX_UPLOAD_BYTES)
        self.assertEqual(validate_upload("gwa_proof", exactly), "png")


class TestDocumentAPI(unittest.TestCase):
    def setUp(self):
        self.client, self.tmp, self.patcher = make_client()
        login(self.client, "applicant01@scholar.test")
        self.app_id = self.client.post(
            "/api/applications", json=APP
        ).get_json()["id"]

    def tearDown(self):
        self.patcher.close()
        self.tmp.cleanup()

    def test_document_types_checklist(self):
        data = self.client.get("/api/document-types").get_json()
        required = {
            d["doc_type"]
            for d in data["document_types"]
            if d["required"]
        }
        self.assertEqual(required, {"gwa_proof", "residency_proof"})

    def test_upload_list_view_and_replace(self):
        first = upload(self.client, self.app_id, "gwa_proof")
        self.assertEqual(first.status_code, 201)
        self.assertEqual(
            first.get_json()["label"],
            config.DOCUMENT_TYPES["gwa_proof"],
        )

        listing = self.client.get(
            f"/api/applications/{self.app_id}/documents"
        ).get_json()
        self.assertEqual(listing["missing"], ["residency_proof"])

        image = self.client.get(first.get_json()["url"])
        try:
            self.assertEqual(image.status_code, 200)
            self.assertEqual(image.mimetype, "image/png")
        finally:
            image.close()

        again = upload(
            self.client, self.app_id, "gwa_proof"
        )  # replace, not duplicate
        self.assertEqual(again.status_code, 201)

        listing = self.client.get(
            f"/api/applications/{self.app_id}/documents"
        ).get_json()
        self.assertEqual(len(listing["documents"]), 1)

        old_image = self.client.get(first.get_json()["url"])
        try:
            self.assertEqual(old_image.status_code, 404)
        finally:
            old_image.close()

    def test_income_image_is_optional(self):
        upload_required(self.client, self.app_id)
        listing = self.client.get(
            f"/api/applications/{self.app_id}/documents"
        ).get_json()
        self.assertEqual(listing["missing"], [])

    def test_rejects_non_image_and_unknown_type_400(self):
        r = upload(
            self.client,
            self.app_id,
            "gwa_proof",
            data=b"%PDF-1.4",
            filename="x.png",
        )
        self.assertEqual(r.status_code, 400)
        self.assertIn("PNG", r.get_json()["error"])
        self.assertEqual(
            upload(self.client, self.app_id, "selfie").status_code,
            400,
        )

    def test_rejects_too_large_400(self):
        big = png_bytes() + b"0" * config.MAX_UPLOAD_BYTES
        r = upload(self.client, self.app_id, "gwa_proof", data=big)
        self.assertEqual(r.status_code, 400)
        self.assertIn("too large", r.get_json()["error"])

    def test_other_users_cannot_upload_or_view(self):
        doc = upload(
            self.client, self.app_id, "gwa_proof"
        ).get_json()

        self.client.post("/api/auth/logout")
        login(self.client, "applicant02@scholar.test")

        self.assertEqual(
            upload(self.client, self.app_id, "gwa_proof").status_code,
            403,
        )

        response = self.client.get(doc["url"])
        try:
            self.assertEqual(response.status_code, 404)
        finally:
            response.close()

    def test_staff_can_view_documents(self):
        doc = upload(
            self.client, self.app_id, "gwa_proof"
        ).get_json()

        self.client.post("/api/auth/logout")
        login(self.client, "committee01@scholar.test")

        response = self.client.get(doc["url"])
        try:
            self.assertEqual(response.status_code, 200)
        finally:
            response.close()

    def test_delete_document_while_pending(self):
        doc = upload(
            self.client, self.app_id, "gwa_proof"
        ).get_json()

        self.assertEqual(
            self.client.delete(
                f"/api/documents/{doc['id']}"
            ).status_code,
            204,
        )
        self.assertEqual(
            self.client.delete(
                f"/api/documents/{doc['id']}"
            ).status_code,
            404,
        )

    def test_missing_documents_keep_application_pending(self):
        upload(self.client, self.app_id, "gwa_proof")

        self.client.post("/api/auth/logout")
        login(self.client, "coordinator01@scholar.test")
        self.client.post("/api/pipeline/run")

        mine = self.client.get(
            f"/api/applications/{self.app_id}"
        ).get_json()

        self.assertEqual(mine["status"], "pending")
        self.assertIn("Barangay certificate", mine["reason"])
        self.assertIsNone(mine["rank"])

    def test_documents_locked_after_screening_409(self):
        upload_required(self.client, self.app_id)

        self.client.post("/api/auth/logout")
        login(self.client, "coordinator01@scholar.test")
        self.client.post("/api/pipeline/run")

        self.client.post("/api/auth/logout")
        login(self.client, "applicant01@scholar.test")

        self.assertEqual(
            upload(
                self.client, self.app_id, "income_proof"
            ).status_code,
            409,
        )


if __name__ == "__main__":
    unittest.main()
