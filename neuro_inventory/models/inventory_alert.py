from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class InventoryAlert(models.Model):
    _name = "xpat.inventory.alert"
    _description = "Xpat Inventory Alert"
    _order = "state, check_date desc, id desc"
    _check_company_auto = True

    name = fields.Char(
        compute="_compute_name",
        store=True,
    )
    product_id = fields.Many2one(
        "product.product",
        required=True,
        ondelete="restrict",
        check_company=True,
        domain=[("is_storable", "=", True)],
        index=True,
    )
    location_id = fields.Many2one(
        "stock.location",
        required=True,
        ondelete="restrict",
        check_company=True,
        domain=[("usage", "=", "internal")],
        index=True,
    )
    warehouse_id = fields.Many2one(
        related="location_id.warehouse_id",
        store=True,
        readonly=True,
        index=True,
    )
    company_id = fields.Many2one(
        related="location_id.company_id",
        store=True,
        readonly=True,
        index=True,
    )
    minimum_quantity = fields.Float(
        related="product_id.product_tmpl_id.xpat_minimum_quantity",
        string="Minimum Quantity",
        readonly=True,
    )
    current_quantity = fields.Float(
        compute="_compute_current_quantity",
        string="On Hand",
        digits="Product Unit",
    )
    is_below_minimum = fields.Boolean(compute="_compute_is_below_minimum")
    state = fields.Selection(
        [
            ("open", "Open"),
            ("resolved", "Resolved"),
        ],
        required=True,
        default="open",
        index=True,
    )
    check_date = fields.Date(
        required=True,
        default=fields.Date.context_today,
    )
    notes = fields.Text()

    _product_location_unique = models.Constraint(
        "unique(product_id, location_id)",
        "Only one Xpat alert can exist per product and location.",
    )

    @api.depends("product_id", "location_id")
    def _compute_name(self):
        for alert in self:
            if alert.product_id and alert.location_id:
                alert.name = f"{alert.product_id.display_name} @ {alert.location_id.complete_name}"
            else:
                alert.name = _("New Inventory Alert")

    @api.depends("product_id", "location_id")
    def _compute_current_quantity(self):
        Quant = self.env["stock.quant"]
        for alert in self:
            quants = Quant.search(
                [
                    ("product_id", "=", alert.product_id.id),
                    ("location_id", "=", alert.location_id.id),
                ]
            )
            alert.current_quantity = sum(quants.mapped("quantity"))

    @api.depends("current_quantity", "minimum_quantity")
    def _compute_is_below_minimum(self):
        for alert in self:
            alert.is_below_minimum = (
                alert.minimum_quantity > 0
                and alert.current_quantity < alert.minimum_quantity
            )

    @api.constrains("product_id", "location_id")
    def _check_alert_target(self):
        for alert in self:
            if alert.product_id and not alert.product_id.is_storable:
                raise ValidationError(_("Inventory alerts require a storable product."))
            if alert.location_id and alert.location_id.usage != "internal":
                raise ValidationError(_("Inventory alerts require an internal location."))

    def action_check_stock(self):
        for alert in self:
            if alert.minimum_quantity <= 0:
                raise UserError(
                    _("Set a positive Xpat minimum quantity on the product first.")
                )
            alert.write(
                {
                    "state": "open" if alert.is_below_minimum else "resolved",
                    "check_date": fields.Date.context_today(alert),
                }
            )
