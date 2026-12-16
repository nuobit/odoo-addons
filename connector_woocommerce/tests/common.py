# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import copy
from contextlib import contextmanager
from datetime import timedelta
from unittest.mock import patch

from freezegun import freeze_time

from odoo import fields
from odoo.modules.graph import Graph
from odoo.modules.migration import MigrationManager
from odoo.modules.module import load_information_from_description_file
from odoo.tests import Form
from odoo.tools import config

from odoo.addons.component.tests.common import SavepointComponentCase

# What the HTML editor leaves in a field nobody typed in, a real text with a
# colour the export converts, and that text as WooCommerce receives it.
PLACEHOLDER = "<p><br></p>"
TEXT = '<p style="color: rgb(255, 0, 0);">Real text</p>'
TEXT_HEX = '<p style="color: #FF0000;">Real text</p>'


class BlankHtmlMigrationMixin:
    """Run the real migration and inspect the jobs of the two export buttons."""

    def setUp(self):
        super().setUp()
        freezer = freeze_time("2030-01-01 12:00:00")
        self.clock = freezer.start()
        self.addCleanup(freezer.stop)

    def _start_incremental_exports(self):
        self.env["product.template"].flush()
        self.env["product.product"].flush()
        self.clock.tick(timedelta(seconds=1))
        self.backend.export_product_tmpl_since()
        self.backend.export_products_since()
        self.clock.tick(timedelta(seconds=1))

    def _assert_export_selection(self, binding_model, action, expected):
        jobs = self.env["queue.job"]
        domain = [
            ("model_name", "=", binding_model),
            ("method_name", "=", "export_batch"),
        ]
        before = jobs.search(domain)
        action()
        created = jobs.search(domain) - before
        self.assertEqual(len(created), 1)
        selected = (
            self.env[expected._name]
            .with_context(active_test=False)
            .search(created.kwargs["domain"])
        )
        self.assertEqual(selected.sorted("id"), expected.sorted("id"))


class WooCommerceCase(SavepointComponentCase):
    """Backend, discount pricelist and bound products without any HTTP call."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._write_dates = {}
        cls.langs = cls._setup_languages()
        cls.discount_pricelist = cls.env["product.pricelist"].create(
            {"name": "WooCommerce discount pricelist"}
        )
        cls.other_pricelist = cls.env["product.pricelist"].create(
            {"name": "Other pricelist"}
        )
        cls.backend = cls.env["woocommerce.backend"].create(
            {
                "name": "WooCommerce test backend",
                "url": "http://127.0.0.1:1",
                "consumer_key": "ck_test",
                "consumer_secret": "cs_test",
                "lang_ids": [(6, 0, cls.langs.ids)],
                "language_id": cls.langs[0].id,
                "client_order_ref_prefix": "WC",
                "stock_location_ids": [
                    (6, 0, cls.env.ref("stock.stock_location_stock").ids)
                ],
                "discount_pricelist_id": cls.discount_pricelist.id,
            }
        )
        cls.category = cls.env["product.category"].create(
            {"name": "WooCommerce test category"}
        )
        cls.template = cls._create_template("WooCommerce bound product", 1001)
        cls.unbound_template = cls._create_template("WooCommerce unbound product")

    @classmethod
    def _setup_languages(cls):
        """The export languages of the backend, the default one first."""
        return cls.env.ref("base.lang_en")

    @classmethod
    def _create_template(cls, name, woocommerce_idproduct=None, list_price=100.0):
        template = cls.env["product.template"].create(
            {
                "name": name,
                "list_price": list_price,
                "categ_id": cls.category.id,
                "woocommerce_enabled": True,
            }
        )
        if woocommerce_idproduct:
            cls.env["woocommerce.product.template"].create(
                cls._template_binding_values(template, woocommerce_idproduct)
            )
        cls._remember_write_dates(template)
        return template

    @classmethod
    def _template_binding_values(cls, template, woocommerce_idproduct):
        return {
            "odoo_id": template.id,
            "backend_id": cls.backend.id,
            "woocommerce_idproduct": woocommerce_idproduct,
        }

    @classmethod
    def _bind_variant(cls, variant, woocommerce_idproduct):
        return cls.env["woocommerce.product.product"].create(
            cls._variant_binding_values(variant, woocommerce_idproduct)
        )

    @classmethod
    def _variant_binding_values(cls, variant, woocommerce_idproduct):
        return {
            "odoo_id": variant.id,
            "backend_id": cls.backend.id,
            "woocommerce_idproduct": woocommerce_idproduct,
            "woocommerce_idparent": woocommerce_idproduct + 1,
        }

    def _create_variable_template(self):
        attribute = self.env["product.attribute"].create({"name": "Size"})
        values = self.env["product.attribute.value"].create(
            [
                {"name": "Small", "attribute_id": attribute.id},
                {"name": "Large", "attribute_id": attribute.id},
            ]
        )
        self.env["woocommerce.product.attribute"].create(
            {
                "odoo_id": attribute.id,
                "backend_id": self.backend.id,
                "woocommerce_idattribute": 3001,
            }
        )
        template = self._create_template("Variable product", 1003)
        template.write(
            {
                "taxes_id": [(5, 0, 0)],
                "attribute_line_ids": [
                    (
                        0,
                        0,
                        {
                            "attribute_id": attribute.id,
                            "value_ids": [(6, 0, values.ids)],
                        },
                    ),
                ],
            }
        )
        return template

    @staticmethod
    def _variant(template, value_name):
        return template.product_variant_ids.filtered(
            lambda v: v.product_template_attribute_value_ids.mapped("name")
            == [value_name]
        ).ensure_one()

    def _mapped_values(self, model_name, product):
        with self.backend.work_on(model_name) as work:
            mapper = work.component(usage="export.mapper")
            # The exporter maps the actual product, not its binding.
            return mapper.map_record(product).values()

    def _export_payload(self, model_name, product, external_id):
        data = self._mapped_values(model_name, product)
        with self.backend.work_on(model_name) as work:
            adapter = work.component(usage="backend.adapter")
            # Stop only at the external API boundary; run real formatting.
            with patch.object(type(adapter), "_exec", return_value={}) as call:
                adapter.write(external_id, data)
            call.assert_called_once()
            args, kwargs = call.call_args
            self.assertEqual(args[0], "put")
            return kwargs["data"]

    def _run_migration(self, module, target_version, installed_version):
        graph = Graph()
        module_info = load_information_from_description_file(module)
        package = graph.add_node(module, {**module_info, "version": target_version})
        graph.update_from_db(self.env.cr)
        # Describe an upgrade even when this suite runs during a fresh install.
        # Change only the graph node, not the installed module record: the real
        # manager skips nodes that retain the "to install" state.
        package.installed_version = installed_version
        package.state = "to upgrade"
        package.update = True
        MigrationManager(self.env.cr, graph).migrate_module(package, "post")

    @classmethod
    def _remember_write_dates(cls, template):
        variants = template.with_context(active_test=False).product_variant_ids
        for records in (template, variants):
            for record in records:
                cls._write_dates[
                    record._name, record.id
                ] = record.woocommerce_write_date

    def _create_rule(self, pricelist=None, **values):
        vals = {
            "pricelist_id": (pricelist or self.discount_pricelist).id,
            "applied_on": "1_product",
            "product_tmpl_id": self.template.id,
            "compute_price": "fixed",
            "fixed_price": 80.0,
        }
        vals.update(values)
        return self.env["product.pricelist.item"].create(vals)

    def _translate(self, record, field_name, value):
        """Save the Spanish translation of a field as the translation dialog
        does, without writing the record it translates: opening the dialog
        inserts the record's missing translations, saving it writes the
        Spanish one. The test class activates Spanish: the dialog offers only
        active languages."""
        action = self.env["ir.translation"].translate_fields(
            record._name, record.id, field_name
        )
        translation = self.env["ir.translation"].search(
            action["domain"]
            + [
                ("name", "=", action["context"]["search_default_name"]),
                ("lang", "=", "es_ES"),
            ]
        )
        self.assertEqual(len(translation), 1)
        translation.write({"value": value})
        return translation

    def assert_touched(self, records):
        for record in records:
            self.assertNotEqual(
                record.woocommerce_write_date,
                self._write_dates[record._name, record.id],
                "%s should have been marked for export" % record.display_name,
            )

    def assert_untouched(self, records):
        for record in records:
            self.assertEqual(
                record.woocommerce_write_date,
                self._write_dates[record._name, record.id],
                "%s should not have been marked for export" % record.display_name,
            )

    def _new_jobs(self, model_name, method_name, run):
        """The ``method_name`` jobs of ``model_name`` that ``run`` queues."""
        job_model = self.env["queue.job"]
        domain = [("model_name", "=", model_name), ("method_name", "=", method_name)]
        # A request flushes when it ends, and the computations it runs then may
        # queue jobs: flushing on both sides counts the jobs of ``run`` alone.
        self.env["base"].flush()
        before = job_model.search(domain)
        run()
        self.env["base"].flush()
        return job_model.search(domain) - before

    def _new_job(self, model_name, method_name, run):
        jobs = self._new_jobs(model_name, method_name, run)
        self.assertEqual(len(jobs), 1)
        return jobs


class WooCommerceOrderCase(WooCommerceCase):
    """Shop orders of storable products, taken through the delivery flow."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "WooCommerce customer"})
        cls.product_1 = cls._create_storable_product("WooCommerce product 1")
        cls.product_2 = cls._create_storable_product("WooCommerce product 2")
        cls.product_3 = cls._create_storable_product("WooCommerce product 3")

    @classmethod
    def _create_storable_product(cls, name):
        product = cls.env["product.product"].create({"name": name, "type": "product"})
        cls.env["stock.quant"]._update_available_quantity(
            product, cls.env.ref("stock.stock_location_stock"), 100.0
        )
        return product

    def _create_order(self, quantities):
        """A shop order as the import creates it, with ``quantities`` by product."""
        return self.env["sale.order"].create(
            {
                "partner_id": self.partner.id,
                "is_woocommerce": True,
                "order_line": [
                    (0, 0, {"product_id": product.id, "product_uom_qty": quantity})
                    for product, quantity in quantities.items()
                ],
            }
        )

    def _bind_order(self, order, woocommerce_idsaleorder):
        return self.env["woocommerce.sale.order"].create(
            {
                "odoo_id": order.id,
                "backend_id": self.backend.id,
                "woocommerce_idsaleorder": woocommerce_idsaleorder,
                "woocommerce_status": "processing",
            }
        )

    def _validate(self, picking, quantities=None, backorder=True):
        """Validate ``picking`` as the user does: the done ``quantities`` by
        product, everything by default, and ``backorder`` as the answer to the
        backorder question when something is left."""
        picking.action_assign()
        for move in picking.move_lines:
            move.quantity_done = (
                quantities.get(move.product_id, 0.0)
                if quantities is not None
                else move.product_uom_qty
            )
        action = picking.button_validate()
        if action is not True:
            self.assertEqual(action["res_model"], "stock.backorder.confirmation")
            wizard = Form(
                self.env[action["res_model"]].with_context(action["context"])
            ).save()
            if backorder:
                wizard.process()
            else:
                wizard.process_cancel_backorder()

    def _create_return(self, picking, quantities=None, to_refund=True):
        """Return ``picking`` as the user does with the return wizard: the
        ``quantities`` by product, everything by default, and ``to_refund`` as
        the «Update quantities on SO/PO» answer. The return is left open."""
        wizard = Form(
            self.env["stock.return.picking"].with_context(
                active_ids=picking.ids,
                active_id=picking.id,
                active_model="stock.picking",
            )
        ).save()
        for line in wizard.product_return_moves:
            if quantities is not None:
                line.quantity = quantities.get(line.product_id, 0.0)
            line.to_refund = to_refund
        action = wizard.create_returns()
        return self.env["stock.picking"].browse(action["res_id"])


class WooCommerceSaleOrderImportCase(WooCommerceCase):
    """Shop orders imported by the order importer, only the shop's API faked."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.card = cls.env["account.payment.mode"].create(
            {
                "name": "WooCommerce card",
                "bank_account_link": "variable",
                "payment_method_id": cls.env.ref(
                    "account.account_payment_method_manual_in"
                ).id,
            }
        )
        cls.backend.payment_mode_ids = [
            (
                0,
                0,
                {"woocommerce_payment_mode": "redsys", "payment_mode_id": cls.card.id},
            )
        ]
        cls.salesperson = cls.env["res.users"].create(
            {"name": "WooCommerce salesperson", "login": "salesperson_test"}
        )
        cls.immediate_payment = cls.env.ref("account.account_payment_term_immediate")

    def _address_block(self, first_name, last_name, **values):
        """A checkout address block as the shop's API sends it, the given
        ``values`` over an address in Barcelona with no company and no phone."""
        return {
            "first_name": first_name,
            "last_name": last_name,
            "company": "",
            "address_1": "Carrer de Mallorca 1",
            "address_2": "",
            "city": "Barcelona",
            "state": "B",
            "postcode": "08001",
            "country": "ES",
            "phone": "",
            **values,
        }

    def _shop_order(self, order_id, billing, shipping, meta_data=()):
        """A paid shop order of one unit of the bound product, as the shop's
        API sends it, with its ``billing`` and ``shipping`` blocks."""
        return {
            "id": order_id,
            "customer_id": 0,
            "status": "processing",
            "currency": self.env.company.currency_id.name,
            "payment_method": "redsys",
            "customer_note": "",
            "billing": billing,
            "shipping": shipping,
            "meta_data": list(meta_data),
            "line_items": [
                {
                    "id": order_id * 10,
                    "name": "WooCommerce bound product",
                    "product_id": 1001,
                    "variation_id": 0,
                    "sku": "",
                    "quantity": 1,
                    "subtotal": "100.00",
                    "total": "100.00",
                    "total_tax": "0.00",
                    "taxes": [],
                }
            ],
            "shipping_lines": [],
        }

    def _import_order(self, order):
        """Import ``order`` as its job does, the shop's API answering with it,
        and return what the job returns."""
        with self.backend.work_on("woocommerce.sale.order") as work:
            adapter = work.component(usage="backend.adapter")
        # The adapter reorganizes what it reads in place: each read gets a copy
        with patch.object(
            type(adapter),
            "_exec",
            side_effect=lambda *args, **kwargs: [copy.deepcopy(order)],
        ):
            return self.env["woocommerce.sale.order"].import_record(
                self.backend, [order["id"]], fields.Datetime.now()
            )

    @contextmanager
    def _job_transaction(self):
        """Run the block as a job runs on a server, and give the mock of its
        ``cr.commit``: a commit keeps what the job did until then, and an error
        undoes what it did after its last commit. Each commit releases a
        savepoint and opens the next one, and an error goes back to the last
        one, as Odoo's own ``cr.savepoint`` does."""
        self.env["base"].flush()
        self.cr.precommit.run()
        self.cr.execute("SAVEPOINT job")

        def commit():
            self.env["base"].flush()
            self.cr.precommit.run()
            self.cr.execute("RELEASE SAVEPOINT job")
            self.cr.execute("SAVEPOINT job")

        with patch.dict(config.options, {"test_enable": False}), patch.object(
            self.cr, "commit", side_effect=commit
        ) as cr_commit:
            try:
                yield cr_commit
            except Exception:
                self.env.clear()
                self.cr.precommit.clear()
                self.cr.execute("ROLLBACK TO SAVEPOINT job")
                raise
        self.cr.execute("RELEASE SAVEPOINT job")

    def _imported_order(self, order):
        return (
            self.env["woocommerce.sale.order"]
            .search(
                [
                    ("backend_id", "=", self.backend.id),
                    ("woocommerce_idsaleorder", "=", order["id"]),
                ]
            )
            .odoo_id
        )

    def _all_contacts(self):
        return self.env["res.partner"].with_context(active_test=False).search([])


class WooCommerceSaleOrderConcurrentImportCase(WooCommerceSaleOrderImportCase):
    """Order imports in transactions of their own, as jobs that run at the same
    time. They commit on a backend of their own, and what they commit is
    deleted after each test. A test writes nothing in its own environment: the
    environments of every cursor share one cache and one list of pending
    writes, which a commit on another cursor would write there."""

    def setUp(self):
        super().setUp()
        with self.registry.cursor() as cr:
            env = self.env(cr=cr)
            self.committed_card_id = (
                env["account.payment.mode"]
                .create(
                    {
                        "name": "WooCommerce committed card",
                        "bank_account_link": "variable",
                        "payment_method_id": env.ref(
                            "account.account_payment_method_manual_in"
                        ).id,
                    }
                )
                .id
            )
            self.committed_backend_id = (
                env["woocommerce.backend"]
                .create(
                    {
                        "name": "WooCommerce committed backend",
                        "url": "http://127.0.0.1:1",
                        "consumer_key": "ck_test",
                        "consumer_secret": "cs_test",
                        "lang_ids": [(6, 0, env.ref("base.lang_en").ids)],
                        "language_id": env.ref("base.lang_en").id,
                        "client_order_ref_prefix": "WC",
                        "stock_location_ids": [
                            (6, 0, env.ref("stock.stock_location_stock").ids)
                        ],
                        "payment_mode_ids": [
                            (
                                0,
                                0,
                                {
                                    "woocommerce_payment_mode": "redsys",
                                    "payment_mode_id": self.committed_card_id,
                                },
                            )
                        ],
                    }
                )
                .id
            )
        self.addCleanup(self._delete_committed_records)

    def _delete_committed_records(self):
        """Delete what the test committed: the contacts imported on its backend,
        the addresses and the customers they hang from, then the backend and its
        payment mode."""
        with self.registry.cursor() as cr:
            env = self.env(cr=cr)
            addresses = (
                env["woocommerce.res.partner"]
                .with_context(active_test=False)
                .search([("backend_id", "=", self.committed_backend_id)])
                .odoo_id
            )
            (addresses | addresses.parent_id).unlink()
            env["woocommerce.backend"].browse(self.committed_backend_id).unlink()
            env["account.payment.mode"].browse(self.committed_card_id).unlink()

    def _import_order_contacts(self, env, order):
        """Import the customer and the addresses of ``order`` in ``env``, as its
        job does before the order itself, the shop's API answering with it."""
        backend = env["woocommerce.backend"].browse(self.committed_backend_id)
        with backend.work_on("woocommerce.sale.order") as work:
            adapter = work.component(usage="backend.adapter")
            with patch.object(
                type(adapter),
                "_exec",
                side_effect=lambda *args, **kwargs: [copy.deepcopy(order)],
            ):
                external_data = adapter.read([order["id"]])
            importer = work.component(usage="record.direct.importer")
            importer._import_dependencies(external_data, fields.Datetime.now())
