# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import base64
from io import BytesIO
from unittest.mock import Mock, patch

from PIL import Image

from .common import WordPressCase


class TestExportSeoMetaData(WordPressCase):
    def setUp(self):
        super().setUp()
        self.template = self.env["product.template"].create({"name": "Mask"})

    @staticmethod
    def _image_data(color):
        stream = BytesIO()
        Image.new("RGB", (8, 8), color).save(stream, format="PNG")
        return base64.b64encode(stream.getvalue())

    def _create_image(self, title=False, alternate_text=False):
        return self.env["product.image"].create(
            {
                "name": "Mask image",
                "product_tmpl_id": self.template.id,
                "image_1920": self._image_data("blue"),
                "title": title,
                "alternate_text": alternate_text,
            }
        )

    def _attachment(self, record, field):
        attachment = self.env["ir.attachment"].search(
            [
                ("res_model", "=", record._name),
                ("res_id", "=", record.id),
                ("res_field", "=", field),
            ]
        )
        self.assertEqual(len(attachment), 1)
        return attachment

    @staticmethod
    def _wordpress_answer(media_id):
        response = Mock(ok=True, status_code=201, headers={})
        response.json.return_value = {
            "id": media_id,
            "source_url": f"https://shop.example.test/{media_id}.png",
        }
        return response

    def test_mapper_gives_no_value_for_empty_texts(self):
        attachment = self._attachment(self._create_image(), "image_1920")
        with self.backend.work_on("wordpress.ir.attachment") as work:
            mapper = work.component(usage="export.mapper")
            values = mapper.map_record(attachment).values(for_create=True)
        self.assertIsNone(values["title"])
        self.assertIsNone(values["alt_text"])

    def test_new_image_without_texts_is_uploaded_with_empty_texts(self):
        attachment = self._attachment(self._create_image(), "image_1920")
        # Stop only at the HTTP boundary; run the real exporter, mapper and adapter
        with patch("requests.post", return_value=self._wordpress_answer(9001)) as post:
            self.env["wordpress.ir.attachment"].export_record(self.backend, attachment)
        args, kwargs = post.call_args
        self.assertEqual(args, ("http://127.0.0.1:1/wp-json/wp/v2/media",))
        self.assertEqual(kwargs["params"], {"title": "", "alt_text": ""})
        self.assertEqual(kwargs["data"], attachment.raw)
        self.assertEqual(
            kwargs["headers"],
            {
                "content-disposition": (
                    f"attachment; filename={attachment.checksum}.png"
                ),
                "content-type": "image/png",
            },
        )

    def test_bound_image_without_texts_is_updated_with_empty_texts(self):
        attachment = self._attachment(self._create_image(), "image_1920")
        self.env["wordpress.ir.attachment"].create(
            {
                "odoo_id": attachment.id,
                "backend_id": self.backend.id,
                "wordpress_idattachment": 9001,
                "wordpress_source_url": "https://shop.example.test/9001.png",
            }
        )
        with patch("requests.put", return_value=self._wordpress_answer(9001)) as put:
            self.env["wordpress.ir.attachment"].export_record(self.backend, attachment)
        args, kwargs = put.call_args
        self.assertEqual(args, ("http://127.0.0.1:1/wp-json/wp/v2/media/9001",))
        self.assertEqual(kwargs["params"], {"title": "", "alt_text": ""})

    def test_image_with_a_title_only_is_uploaded_with_an_empty_alt_text(self):
        image = self._create_image(title="Mask, front view")
        attachment = self._attachment(image, "image_1920")
        with patch("requests.post", return_value=self._wordpress_answer(9001)) as post:
            self.env["wordpress.ir.attachment"].export_record(self.backend, attachment)
        _args, kwargs = post.call_args
        self.assertEqual(
            kwargs["params"], {"title": "Mask, front view", "alt_text": ""}
        )

    def test_image_with_an_alt_text_only_is_uploaded_with_an_empty_title(self):
        image = self._create_image(alternate_text="A blue mask seen from the front")
        attachment = self._attachment(image, "image_1920")
        with patch("requests.post", return_value=self._wordpress_answer(9001)) as post:
            self.env["wordpress.ir.attachment"].export_record(self.backend, attachment)
        _args, kwargs = post.call_args
        self.assertEqual(
            kwargs["params"],
            {"title": "", "alt_text": "A blue mask seen from the front"},
        )

    def test_image_with_both_texts_is_uploaded_with_them_unchanged(self):
        image = self._create_image(
            title="Mask, front view", alternate_text="A blue mask seen from the front"
        )
        attachment = self._attachment(image, "image_1920")
        with patch("requests.post", return_value=self._wordpress_answer(9001)) as post:
            self.env["wordpress.ir.attachment"].export_record(self.backend, attachment)
        _args, kwargs = post.call_args
        self.assertEqual(
            kwargs["params"],
            {
                "title": "Mask, front view",
                "alt_text": "A blue mask seen from the front",
            },
        )

    def test_file_without_texts_is_uploaded_without_them(self):
        self.template.image_1920 = self._image_data("blue")
        attachment = self._attachment(self.template, "image_1920")
        with patch("requests.post", return_value=self._wordpress_answer(9001)) as post:
            self.env["wordpress.ir.attachment"].export_record(self.backend, attachment)
        _args, kwargs = post.call_args
        self.assertEqual(kwargs["params"], {})
