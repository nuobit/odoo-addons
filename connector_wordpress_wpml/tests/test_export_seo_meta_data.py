# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import base64
from io import BytesIO
from unittest.mock import Mock, patch

from PIL import Image

from odoo.addons.component.tests.common import TransactionComponentCase


class TestExportSeoMetaData(TransactionComponentCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # WPML refuses a backend language without its WPML code
        english = cls.env.ref("base.lang_en")
        english.wordpress_wpml_lang_code = "en"
        spanish = cls.env["res.lang"]._activate_lang("es_ES")
        spanish.wordpress_wpml_lang_code = "es"
        cls.backend = cls.env["wordpress.backend"].create(
            {
                "name": "WordPress WPML test backend",
                "url": "http://127.0.0.1:1",
                "username": "odoo.test",
                "application_password": "test",
                "lang_ids": [(6, 0, [english.id, spanish.id])],
            }
        )

    @staticmethod
    def _image_data(color):
        stream = BytesIO()
        Image.new("RGB", (8, 8), color).save(stream, format="PNG")
        return base64.b64encode(stream.getvalue())

    @staticmethod
    def _wordpress_answer(media_id):
        response = Mock(ok=True, status_code=200, headers={})
        response.json.return_value = {
            "id": media_id,
            "source_url": f"https://shop.example.test/{media_id}.png",
        }
        return response

    def test_bound_image_without_texts_is_updated_with_empty_texts_in_each_language(
        self,
    ):
        template = self.env["product.template"].create({"name": "Mask"})
        image = self.env["product.image"].create(
            {
                "name": "Mask image",
                "product_tmpl_id": template.id,
                "image_1920": self._image_data("blue"),
            }
        )
        attachment = self.env["ir.attachment"].search(
            [
                ("res_model", "=", "product.image"),
                ("res_id", "=", image.id),
                ("res_field", "=", "image_1920"),
            ]
        )
        self.env["wordpress.ir.attachment"].create(
            {
                "odoo_id": attachment.id,
                "backend_id": self.backend.id,
                "wordpress_idattachment": 9001,
                "wordpress_source_url": "https://shop.example.test/9001.png",
                "wordpress_lang": "en",
            }
        )
        self.env["wordpress.ir.attachment"].create(
            {
                "odoo_id": attachment.id,
                "backend_id": self.backend.id,
                "wordpress_idattachment": 9002,
                "wordpress_source_url": "https://shop.example.test/9002.png",
                "wordpress_lang": "es",
            }
        )
        answers = [self._wordpress_answer(9001), self._wordpress_answer(9002)]
        # Stop only at the HTTP boundary; run the real exporter, mapper and adapter
        with patch("requests.put", side_effect=answers) as put:
            self.env["wordpress.ir.attachment"].export_record(self.backend, attachment)
        self.assertEqual(
            [(args, kwargs["params"]) for args, kwargs in put.call_args_list],
            [
                (
                    ("http://127.0.0.1:1/wp-json/wp/v2/media/9001",),
                    {"title": "", "alt_text": ""},
                ),
                (
                    ("http://127.0.0.1:1/wp-json/wp/v2/media/9002",),
                    {"title": "", "alt_text": ""},
                ),
            ],
        )
