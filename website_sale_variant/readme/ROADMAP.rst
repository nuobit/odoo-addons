* A product with an attribute that creates its variants dynamically has no
  variant until one is created, by an order or by the website's own pages, so
  it cannot be published before: its *Published* box follows its variants, and
  it has none. One published when the module is installed keeps its box until
  its first variant is created, and cannot be archived while it keeps it:
  untick it first.
* Written without the active test (``active_test`` False in the context), a
  product whose attribute lines are all archived counts as a product with
  variants, so a change of its own *Published* box is refused: Odoo's own
  variant generation reads the archived lines in that context too.
* A default value set for the *Published* box of a product or of a variant,
  by a user or passed in the context by another module, is not supported. The
  product's own default publishes a new product created from the product's
  form or model, with its variant; it refuses every new product with variants,
  unless the variant's own default is ticked too, and it is not applied to a
  product created from its variant. The variant's own default publishes a
  product created from its variant and, when a user set it, every variant of a
  new product with variants; it is not applied to a product without variants
  created from the product's form or model. A value given under one of the two
  names of the product's box, ``is_published`` and ``website_published``, can
  lose to a default set under the other, or, given to the creation of a
  variant, be refused as the two names with different values. The website's
  ``_default_is_published`` is not read for a product: the product's box has
  no default, so a module that overrides it publishes nothing.
* One write on a variant that archives it and unticks the box of its product,
  ``is_published`` or ``website_published``, instead of its own,
  ``variant_is_published``, is refused as the archiving of a published product:
  Odoo checks the archiving before it passes the product's box on to the
  variant. Untick it first, and archive it then. An import of variants with
  both columns is such a write.
* Updating the module changes no record: a variant whose *Published* box a
  version before 14.0.0.1.2 left ticked while the variant or its product was
  archived keeps it, and so may the box of its product. An archived variant
  that keeps it does not count while archived; its product cannot be archived,
  and the variant cannot be unarchived alone while its product is archived;
  unarchiving the product, or the variant under an active product, publishes
  it again. An active variant that keeps it under an archived product keeps
  that product's box ticked. Untick it by hand on the variant, archived or not.
