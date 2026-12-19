from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class ProductTemplate(models.Model):
    _inherit = "product.template"

    neuro_storage_class = fields.Selection(
        selection=[
            ("ambient", "Ambient"),
            ("chilled", "Chilled"),
            ("frozen", "Frozen"),
            ("fragile", "Fragile"),
            ("hazardous", "Hazardous"),
            ("secure", "Secure Storage"),
        ],
        string="Storage Classification",
        default="ambient",
        help="Defines the recommended storage conditions for this product.",
    )

    neuro_requires_quality_check = fields.Boolean(
        string="Requires Quality Inspection",
        default=False,
        help="Indicates whether this product requires quality inspection.",
    )

    neuro_handling_instructions = fields.Text(
        string="Handling Instructions",
        help="Special instructions for storing and handling this product.",
    )

    xpat_minimum_quantity = fields.Float(
        string="Xpat Minimum Quantity",
        default=0.0,
        digits="Product Unit",
        help="Minimum on-hand quantity used by Xpat Inventory stock alerts.",
    )

    @api.constrains("xpat_minimum_quantity")
    def _check_xpat_minimum_quantity(self):
        if any(product.xpat_minimum_quantity < 0 for product in self):
            raise ValidationError(_("Xpat minimum quantity cannot be negative."))
