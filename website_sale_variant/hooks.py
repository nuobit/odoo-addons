# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl)


def post_init_hook(env):
    # Nothing archived is published: only the active variants of an active
    # published product take its Published
    env["product.product"].search(
        [
            ("product_tmpl_id.active", "=", True),
            ("product_tmpl_id.is_published", "=", True),
        ]
    ).write({"variant_is_published": True})
    # Then the box of a published product follows its variants: one that is
    # archived, or whose variants are all archived, ends unpublished; the search
    # looks for a product's variants archived ones included. A product with no
    # variant yet, whose attributes create them on demand, keeps its box
    templates = (
        env["product.template"]
        .with_context(active_test=False)
        .search(
            [
                ("is_published", "=", True),
                "|",
                ("active", "=", False),
                ("product_variant_ids", "!=", False),
            ]
        )
    )
    env.add_to_compute(templates._fields["is_published"], templates)
