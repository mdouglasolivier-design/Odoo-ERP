from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class StockCountSession(models.Model):
    _name = "xpat.stock.count.session"
    _description = "Xpat Stock Count Session"
    _order = "count_date desc, id desc"
    _check_company_auto = True

    name = fields.Char(
        string="Count Reference",
        required=True,
        copy=False,
        readonly=True,
        default="New",
        index=True,
    )
    warehouse_id = fields.Many2one(
        "stock.warehouse",
        required=True,
        ondelete="restrict",
        check_company=True,
        index=True,
    )
    company_id = fields.Many2one(
        related="warehouse_id.company_id",
        store=True,
        readonly=True,
        index=True,
    )
    location_id = fields.Many2one(
        "stock.location",
        string="Location to Count",
        required=True,
        check_company=True,
        domain="[('usage', '=', 'internal'), ('company_id', '=', company_id)]",
    )
    count_date = fields.Date(
        required=True,
        default=fields.Date.context_today,
        index=True,
    )
    counted_by_id = fields.Many2one(
        "res.users",
        required=True,
        default=lambda self: self.env.user,
    )
    line_ids = fields.One2many(
        "xpat.stock.count.line",
        "session_id",
        string="Count Lines",
        copy=True,
    )
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("in_progress", "In Progress"),
            ("done", "Validated"),
            ("cancelled", "Cancelled"),
        ],
        required=True,
        default="draft",
        index=True,
        copy=False,
    )
    notes = fields.Text()

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = (
                    self.env["ir.sequence"].next_by_code("xpat.stock.count.session")
                    or _("New")
                )
        return super().create(vals_list)

    @api.constrains("warehouse_id", "location_id", "company_id")
    def _check_count_location(self):
        for session in self:
            if session.location_id and session.location_id.usage != "internal":
                raise ValidationError(_("Stock counts require an internal location."))
            if (
                session.location_id
                and session.location_id.warehouse_id != session.warehouse_id
            ):
                raise ValidationError(
                    _("The count location must belong to the selected warehouse.")
                )

    def action_start(self):
        for session in self:
            if session.state != "draft":
                raise UserError(_("Only draft count sessions can be started."))
            if not session.line_ids:
                raise UserError(_("Add at least one count line before starting."))
            session._check_duplicate_lines()
            session.state = "in_progress"

    def action_validate(self):
        if not self.env.user.has_group(
            "neuro_inventory.group_neuro_inventory_manager"
        ):
            raise UserError(_("Only Xpat Inventory Managers can validate stock counts."))
        for session in self:
            if session.state != "in_progress":
                raise UserError(_("Only in-progress count sessions can be validated."))
            if not session.line_ids or any(not line.counted for line in session.line_ids):
                raise UserError(_("Mark every count line as counted before validation."))
            session._check_duplicate_lines()

            Quant = self.env["stock.quant"].with_context(inventory_mode=True)
            quants = Quant.browse()
            for line in session.line_ids:
                domain = [
                    ("product_id", "=", line.product_id.id),
                    ("location_id", "=", session.location_id.id),
                    ("lot_id", "=", line.lot_id.id or False),
                    ("package_id", "=", line.package_id.id or False),
                    ("owner_id", "=", line.owner_id.id or False),
                ]
                quant = Quant.search(domain, limit=1)
                if quant and quant.is_outdated:
                    raise UserError(
                        _(
                            "Stock moved for %(product)s after this count was recorded. "
                            "Refresh the on-hand quantity and count again.",
                            product=line.product_id.display_name,
                        )
                    )
                if quant:
                    quant.inventory_quantity = line.counted_quantity
                else:
                    quant = Quant.create(
                        {
                            "product_id": line.product_id.id,
                            "location_id": session.location_id.id,
                            "lot_id": line.lot_id.id,
                            "package_id": line.package_id.id,
                            "owner_id": line.owner_id.id,
                            "inventory_quantity": line.counted_quantity,
                        }
                    )
                quants |= quant

            result = quants.action_apply_inventory()
            if isinstance(result, dict):
                return result
            session.state = "done"
        return True

    def action_cancel(self):
        for session in self:
            if session.state not in ("draft", "in_progress"):
                raise UserError(_("Only open count sessions can be cancelled."))
            session.state = "cancelled"

    def _check_duplicate_lines(self):
        self.ensure_one()
        keys = [
            (
                line.product_id.id,
                line.lot_id.id,
                line.package_id.id,
                line.owner_id.id,
            )
            for line in self.line_ids
        ]
        if len(keys) != len(set(keys)):
            raise ValidationError(
                _("A product, lot, package, and owner can only be counted once per session.")
            )
