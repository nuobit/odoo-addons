A product with variants (a product with attributes) is published from
its variants:

1.  Tick *Published* in the *eCommerce* tab of each variant to show. The
    product is published as soon as one of its active variants is.
2.  Untick it on each variant not to show. The product is unpublished
    once none of its active variants is published.

The product's own *Published* box, in its *eCommerce* tab, shows that
state. It is read-only on the form, and an import or code that would
change it is refused; the known issues name the cases that differ. Such
a product starts unpublished, as its new variants do: creating it
published is refused.

The website gives the product's box a second name, *Visible on current
website*. An import that gives both columns with different values is
refused: give only one of them, or the same value to both.

A product without variants is published from its own *Published* box,
which publishes its single variant too, and the other way round. Created
published, from its form, from its variant's form or by an import, it
starts with its variant published.

Nothing archived is published, and no archiving unpublishes anything:
archiving a published product or variant is refused. Untick its
*Published* first, on a product with variants on each published variant,
as the message names them, and then archive it. The same holds when Odoo
archives a variant by itself, such as one already sold whose attribute
value is removed. While a product or a variant is archived, ticking
*Published* on it is refused too, and so is moving a published variant
to an archived product: unarchive it first. Unarchiving publishes
nothing: tick *Published* again, on a product with variants on each
variant to show.

A variant added to a product later, and every variant of a duplicated
product, starts unpublished.

Odoo's own website reads only the product's box, so it offers every
variant of a published product; a variant's own box is read by the
modules that publish variants one by one, such as the WooCommerce
connector.
