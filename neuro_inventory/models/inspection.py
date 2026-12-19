from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class InventoryInspection(models.Model):
    _name = "neuro.inventory.inspection"
    _description = "Xpat Inventory Quality Inspection"
    _order = "inspection_date desc, id desc"
    _check_company_auto = True

    name = fields.Char(
        string="Inspection Reference",
        required=True,
        copy=False,
        readonly=True,
        default="New",
        index=True,
    )
    product_id = fields.Many2one(
        "product.product",
        required=True,
        ondelete="restrict",
        check_company=True,
        domain=[("product_tmpl_id.neuro_requires_quality_check", "=", True)],
    )
    lot_id = fields.Many2one(
        "stock.lot",
        string="Lot / Serial Number",
        ondelete="restrict",
        check_company=True,
        domain="[('product_id', '=', product_id)]",
    )
    location_id = fields.Many2one(
        "stock.location",
        string="Inspection Location",
        check_company=True,
        domain=[("usage", "in", ["internal", "transit"])],
    )
    company_id = fields.Many2one(
        "res.company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    inspection_date = fields.Date(
        required=True,
        default=fields.Date.context_today,
        index=True,
    )
    sample_quantity = fields.Float(
        required=True,
        default=1.0,
        digits="Product Unit",
    )
    inspector_id = fields.Many2one(
        "res.users",
        string="Inspector",
        required=True,
        default=lambda self: self.env.user,
    )
    state = fields.Selection(
        [
            ("draft", "To Inspect"),
            ("passed", "Passed"),
            ("failed", "Failed"),
        ],
        required=True,
        default="draft",
        index=True,
    )
    notes = fields.Text()

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = (
                    self.env["ir.sequence"].next_by_code(
                        "neuro.inventory.inspection"
                    )
                    or _("New")
                )
        return super().create(vals_list)

    @api.constrains("product_id", "lot_id", "sample_quantity")
    def _check_inspection_values(self):
        for inspection in self:
            if (
                inspection.product_id
                and not inspection.product_id.product_tmpl_id.neuro_requires_quality_check
            ):
                raise ValidationError(
                    _("This product is not configured to require a quality inspection.")
                )
            if (
                inspection.lot_id
                and inspection.lot_id.product_id != inspection.product_id
            ):
                raise ValidationError(
                    _("The selected lot or serial number belongs to another product.")
                )
            if inspection.sample_quantity <= 0:
                raise ValidationError(_("Sample quantity must be greater than zero."))

    def action_mark_passed(self):
        self._ensure_to_inspect()
        self.write({"state": "passed"})

    def action_mark_failed(self):
        self._ensure_to_inspect()
        self.write({"state": "failed"})

    def _ensure_to_inspect(self):
        if any(inspection.state != "draft" for inspection in self):
            raise UserError(_("Only inspections awaiting inspection can be completed."))
