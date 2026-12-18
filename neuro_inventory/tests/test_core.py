from odoo.tests import TransactionCase, tagged
from odoo.exceptions import ValidationError


@tagged("post_install", "-at_install")
class TestInventoryItem(TransactionCase):
    def test_reference_valuation_and_low_stock(self):
        item = self.env["inventory.item"].create(
            {
                "name": "Test Item",
                "quantity": 4,
                "minimum_quantity": 5,
                "unit_cost": 12.5,
            }
        )

        self.assertTrue(item.reference.startswith("INV/"))
        self.assertEqual(item.valuation, 50)
        self.assertTrue(item.is_low_stock)

    def test_quantity_adjustment(self):
        item = self.env["inventory.item"].create(
            {"name": "Adjustable Item", "quantity": 2}
        )
        wizard = self.env["inventory.adjustment"].create(
            {"item_id": item.id, "new_quantity": 7}
        )

        wizard.action_apply()

        self.assertEqual(item.quantity, 7)

    def test_negative_quantity_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.env["inventory.item"].create(
                {"name": "Invalid Item", "quantity": -1}
            )
