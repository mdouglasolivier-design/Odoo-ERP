
from odoo import fields, models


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
