from odoo.tests import TransactionCase, tagged
from odoo.exceptions import ValidationError


@tagged("post_install", "-at_install")
class TestNeuroInventory(TransactionCase):
    def test_inventory_metadata_defaults(self):
        product = self.env["product.template"].create({"name": "Test Product"})

        self.assertEqual(product.neuro_storage_class, "ambient")
        self.assertFalse(product.neuro_requires_quality_check)
        self.assertFalse(product.neuro_handling_instructions)

    def test_inventory_metadata_can_be_configured(self):
        product = self.env["product.template"].create(
            {
                "name": "Temperature-Sensitive Product",
                "neuro_storage_class": "chilled",
                "neuro_requires_quality_check": True,
                "neuro_handling_instructions": "Keep refrigerated.",
            }
        )

        self.assertEqual(product.neuro_storage_class, "chilled")
        self.assertTrue(product.neuro_requires_quality_check)
        self.assertEqual(product.neuro_handling_instructions, "Keep refrigerated.")

    def test_inspection_reference_and_result(self):
        product = self.env["product.template"].create(
            {
                "name": "Inspection Product",
                "neuro_requires_quality_check": True,
            }
        ).product_variant_id
        inspection = self.env["neuro.inventory.inspection"].create(
            {"product_id": product.id}
        )

        self.assertTrue(inspection.name.startswith("NINSP/"))
        inspection.action_mark_passed()
        self.assertEqual(inspection.state, "passed")

    def test_tracked_stock_adjustment_requires_a_lot(self):
        product = self.env["product.template"].create(
            {"name": "Tracked Product", "is_storable": True}
        ).product_variant_id
        product.tracking = "lot"
        wizard = self.env["neuro.inventory.adjustment"].create(
            {
                "product_id": product.id,
                "location_id": self.env.ref("stock.stock_location_stock").id,
                "counted_quantity": 1,
            }
        )

        with self.assertRaises(ValidationError):
            wizard.action_apply()

    def test_stock_adjustment_uses_native_quant(self):
        product = self.env["product.template"].create(
            {"name": "Counted Product", "is_storable": True}
        ).product_variant_id
        location = self.env.ref("stock.stock_location_stock")
        wizard = self.env["neuro.inventory.adjustment"].create(
            {
                "product_id": product.id,
                "location_id": location.id,
                "counted_quantity": 6,
            }
        )

        wizard.action_apply()

        quant = self.env["stock.quant"].search(
            [
                ("product_id", "=", product.id),
                ("location_id", "=", location.id),
                ("lot_id", "=", False),
                ("package_id", "=", False),
                ("owner_id", "=", False),
            ],
            limit=1,
        )
        self.assertEqual(quant.quantity, 6)
