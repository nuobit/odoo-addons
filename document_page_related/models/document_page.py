# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import collections.abc

from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.osv import expression


class DocumentPage(models.Model):
    _inherit = "document.page"

    related_page_ids = fields.Many2many(
        comodel_name="document.page",
        relation="document_page_related_rel",
        column1="page_id",
        column2="related_page_id",
        string="Related Documents",
        domain="[('type', '=', 'content'), ('id', '!=', id)]",
    )

    @api.constrains("type", "related_page_ids")
    def _check_related_pages(self):
        # Every link counts, archived or hidden from the writer: they are searched
        # in the database, as the cache may hold only the links the writer can read
        all_pages = self.env["document.page"].sudo().with_context(active_test=False)
        for page in all_pages.browse(self.ids):
            citing_pages = all_pages.search([("related_page_ids", "in", page.ids)])
            has_related_pages = all_pages.search_count(
                [("id", "=", page.id), ("related_page_ids", "!=", False)]
            )
            has_related_categories = all_pages.search_count(
                [("id", "=", page.id), ("related_page_ids.type", "!=", "content")]
            )
            if page in citing_pages:
                raise ValidationError(
                    self.env._(
                        "A document cannot be related to itself: %s", page.display_name
                    )
                )
            if has_related_categories:
                raise ValidationError(
                    self.env._(
                        "%s cannot be related to a category. Remove the categories "
                        "from its list first; some may be archived or hidden from you.",
                        page.display_name,
                    )
                )
            if page.type != "content" and has_related_pages:
                raise ValidationError(
                    self.env._(
                        "%s has related documents, so it cannot be a category. Remove "
                        "them first; some may be archived or hidden from you.",
                        page.display_name,
                    )
                )
            if page.type != "content" and citing_pages:
                raise ValidationError(
                    self.env._(
                        "%s is a related document of other documents, so it cannot be "
                        "a category. Remove it from their lists first; some of those "
                        "documents may be archived or hidden from you.",
                        page.display_name,
                    )
                )

    @api.model_create_multi
    def create(self, vals_list):
        # A default value links pages as well, one from the context for instance
        default_value = self.default_get(["related_page_ids"]).get("related_page_ids")
        for vals in vals_list:
            value = vals.get("related_page_ids", default_value)
            self._check_related_pages_readable(value)
            self._rewrite_related_pages(value)
        return super().create(vals_list)

    def write(self, vals):
        if "related_page_ids" not in vals:
            return super().write(vals)
        self._check_related_pages_readable(vals["related_page_ids"])
        self._rewrite_related_pages(vals["related_page_ids"])
        # A new list replaces the links that the writer can read: the cache, which
        # the users of a transaction share, may hold those that another user reads
        self.invalidate_recordset(["related_page_ids"])
        res = super().write(vals)
        # and after the save it holds only the writer's: whoever reads it next,
        # the superuser included, reads it from the database again
        self.invalidate_recordset(["related_page_ids"])
        return res

    def copy_data(self, default=None):
        # A copy takes the links that the user copying can read, whatever the cache
        # holds
        self.invalidate_recordset(["related_page_ids"])
        return super().copy_data(default)

    @api.model
    def _where_calc(self, domain, active_test=True):
        # A search on the list finds the links to pages the user can read, archived
        # ones included, as Many2many.read finds them. read_group sends the browser
        # the domain it was given with each group: the changed leaves go in a new
        # list, as a query cannot be sent there
        domain = [self._get_readable_related_pages_leaf(element) for element in domain]
        return super()._where_calc(domain, active_test=active_test)

    def action_open_page(self):
        self.ensure_one()
        action = self.get_formview_action()
        # The list's context names the views of its Add dialog: they must not follow
        # the opened document, where another model's list or search would load them
        action["context"] = {
            key: value
            for key, value in action["context"].items()
            if not key.endswith("_view_ref")
        }
        return action

    @api.model
    def _get_named_page_ids(self, value):
        # The pages that a value of the list links, linked already or not. A recordset
        # or ids set the list, as (6, 0, ids) does. Ids come as Many2many.write_batch
        # takes them: a tuple, or a list whose first item is not a command
        if isinstance(value, models.BaseModel):
            commands = [(6, 0, value.ids)]
        elif isinstance(value, tuple):
            commands = [(6, 0, value)]
        elif (
            isinstance(value, list) and value and not isinstance(value[0], tuple | list)
        ):
            commands = [(6, 0, value)]
        else:
            commands = value or []
        # (4, id) adds a page and (6, 0, ids) sets the list; the other commands link
        # no page that exists already
        page_ids = []
        for command in commands:
            if command[0] == 4:
                page_ids.append(command[1])
            elif command[0] == 6:
                page_ids.extend(command[2])
        # Ids may come as text, which the database reads as numbers. Odoo would not
        # match a page browsed by its id as text with the row it reads: the read check
        # would refuse every such page, readable or not
        return [int(page_id) for page_id in page_ids]

    @api.model
    def _check_related_pages_readable(self, value):
        # The writer must be able to read every page that the value names, linked
        # already or not. This runs before _rewrite_related_pages writes the rows of
        # those pages and before the list is saved: a page they cannot read is never
        # written, and the error is the same for every such page, whatever its type
        pages = self.browse(self._get_named_page_ids(value))
        pages.check_access("read")

    @api.model
    def _rewrite_related_pages(self, value):
        # Two requests at the same time, one that adds a page to a list and one that
        # turns that page into a category, would both pass the check: each one sees
        # the database as it was when it started. Writing the page's row, unchanged,
        # makes both of them write it, so the database refuses the later one
        # (serialization failure), and the server runs it again: the check then sees
        # the other change
        page_ids = self._get_named_page_ids(value)
        if page_ids:
            self.env.cr.execute(
                "UPDATE document_page SET write_date = write_date WHERE id IN %s",
                (tuple(page_ids),),
            )

    @api.model
    def _get_readable_related_pages_leaf(self, element):
        # Odoo matches ids, or False, against the table of links, which also holds
        # the links to pages hidden from the user: the leaf is matched against the
        # pages that the user can read instead. A name and the domain of any are
        # searched as the user already
        if not expression.is_leaf(element) or element[0] != "related_page_ids":
            return element
        left, operator, right = expression.normalize_leaf(element)
        if operator in ("child_of", "parent_of"):
            # Odoo looks for these pages as the superuser, and any as the user
            return (left, "any", [("id", operator, right)])
        if operator in ("any", "not any") or isinstance(right, str):
            return element
        if right is False:
            # != False asks for some link and = False for none: to a page that the
            # user can read
            in_operator = (
                "in" if operator in expression.NEGATIVE_TERM_OPERATORS else "not in"
            )
            return (left, in_operator, self._get_readable_pages_query([]))
        # One id or any iterable of ids, a set or a query too: as a list
        ids = list(right) if isinstance(right, collections.abc.Iterable) else [right]
        return (left, operator, self._get_readable_pages_query([("id", "in", ids)]))

    @api.model
    def _get_readable_pages_query(self, domain):
        # The pages of the domain that the user can read, as Many2many.read finds
        # them in the database: the record rules decide, and archived pages count.
        # For the superuser _apply_ir_rules adds nothing: the constraint's searches
        # find every link
        query = self._where_calc(domain, active_test=False)
        self._apply_ir_rules(query, "read")
        return query
