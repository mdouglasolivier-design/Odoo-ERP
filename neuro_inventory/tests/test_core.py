from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestXpatInventory(TransactionCase):
    def _create_inventory_manager(self):
        return self.env["res.users"].with_context(no_reset_password=True).create(
            {
                "name": "Xpat Inventory Manager",
                "login": "xpat_inventory_manager_test",
                "group_ids": [
                    Command.set(
                        [
                            self.env.ref("base.group_user").id,
                            self.env.ref(
                                "neuro_inventory.group_neuro_inventory_manager"
                            ).id,
                        ]
                    )
                ],
            }
        )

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

    def test_inventory_request_approval_creates_native_transfer(self):
        warehouse = self.env.ref("stock.warehouse0")
        destination = self.env["stock.location"].create(
            {
                "name": "Xpat Request Destination",
                "location_id": warehouse.view_location_id.id,
                "usage": "internal",
                "company_id": warehouse.company_id.id,
            }
        )
        product = self.env["product.template"].create(
            {"name": "Requested Product", "is_storable": True}
        ).product_variant_id
        request = self.env["xpat.inventory.request"].create(
            {
                "warehouse_id": warehouse.id,
                "source_location_id": warehouse.lot_stock_id.id,
                "destination_location_id": destination.id,
                "line_ids": [
                    Command.create(
                        {
                            "product_id": product.id,
                            "quantity": 3,
                        }
                    )
                ],
            }
        )

        request.action_submit()
        request.with_user(self._create_inventory_manager()).action_approve()

        self.assertEqual(request.state, "approved")
        self.assertEqual(len(request.picking_ids), 1)
        self.assertEqual(
            request.picking_ids.xpat_inventory_request_id,
            request,
        )
        self.assertEqual(
            request.line_ids.move_ids.product_uom_qty,
            3,
        )

    def test_count_session_applies_count_through_stock_quants(self):
        location = self.env.ref("stock.stock_location_stock")
        product = self.env["product.template"].create(
            {"name": "Cycle Count Product", "is_storable": True}
        ).product_variant_id
        session = self.env["xpat.stock.count.session"].create(
            {
                "warehouse_id": location.warehouse_id.id,
                "location_id": location.id,
                "line_ids": [
                    Command.create(
                        {
                            "product_id": product.id,
                            "counted_quantity": 4,
                            "counted": True,
                        }
                    )
                ],
            }
        )

        session.action_start()
        session.with_user(self._create_inventory_manager()).action_validate()

        self.assertEqual(session.state, "done")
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
        self.assertEqual(quant.quantity, 4)

    def test_inventory_alert_detects_quantity_below_product_minimum(self):
        location = self.env.ref("stock.stock_location_stock")
        product = self.env["product.template"].create(
            {
                "name": "Low Stock Product",
                "is_storable": True,
                "xpat_minimum_quantity": 5,
            }
        ).product_variant_id
        self.env["stock.quant"]._update_available_quantity(
            product,
            location,
            2,
        )
        alert = self.env["xpat.inventory.alert"].create(
            {
                "product_id": product.id,
                "location_id": location.id,
            }
        )

        alert.action_check_stock()

        self.assertEqual(alert.current_quantity, 2)
        self.assertTrue(alert.is_below_minimum)
        self.assertEqual(alert.state, "open")

    def test_inventory_user_only_sees_xpat_inventory_menus(self):
        user = self.env["res.users"].with_context(no_reset_password=True).create(
            {
                "name": "Xpat Inventory User",
                "login": "xpat_inventory_test_user",
                "group_ids": [
                    Command.set(
                        [
                            self.env.ref("base.group_user").id,
                            self.env.ref(
                                "neuro_inventory.group_neuro_inventory_user"
                            ).id,
                        ]
                    )
                ],
            }
        )
        menus = self.env["ir.ui.menu"].with_user(user)
        visible_menu_ids = menus._visible_menu_ids()
        inventory_menu_ids = set(
            menus.sudo()
            .search(
                [
                    (
                        "id",
                        "child_of",
                        self.env.ref("neuro_inventory.menu_neuro_inventory_root").id,
                    )
                ]
            )
            .ids
        )

        self.assertIn(
            self.env.ref("neuro_inventory.menu_neuro_inventory_root").id,
            visible_menu_ids,
        )
        self.assertTrue(set(visible_menu_ids).issubset(inventory_menu_ids))
        self.assertTrue(
            {
                self.env.ref("neuro_inventory.menu_xpat_stock_transfers").id,
                self.env.ref("neuro_inventory.menu_xpat_stock_receipts").id,
                self.env.ref("neuro_inventory.menu_xpat_stock_deliveries").id,
                self.env.ref("neuro_inventory.menu_xpat_stock_physical_inventory").id,
                self.env.ref("neuro_inventory.menu_xpat_stock_product_catalog").id,
                self.env.ref("neuro_inventory.menu_xpat_stock_on_hand").id,
                self.env.ref("neuro_inventory.menu_xpat_custom_workflows").id,
            }.issubset(visible_menu_ids)
        )
        self.assertNotIn(
            self.env.ref("neuro_inventory.menu_xpat_stock_configuration").id,
            visible_menu_ids,
        )

    def test_inventory_manager_sees_native_stock_configuration_menus(self):
        manager = self._create_inventory_manager()
        visible_menu_ids = self.env["ir.ui.menu"].with_user(manager)._visible_menu_ids()

        self.assertTrue(
            {
                self.env.ref("neuro_inventory.menu_xpat_stock_configuration").id,
                self.env.ref("neuro_inventory.menu_xpat_stock_warehouses").id,
                self.env.ref("neuro_inventory.menu_xpat_stock_locations").id,
                self.env.ref("neuro_inventory.menu_xpat_stock_operation_types").id,
                self.env.ref("neuro_inventory.menu_xpat_stock_replenishment").id,
                self.env.ref("neuro_inventory.menu_xpat_stock_reordering_rules").id,
                self.env.ref("neuro_inventory.menu_xpat_stock_reporting").id,
                self.env.ref("neuro_inventory.menu_xpat_stock_moves_analysis").id,
            }.issubset(visible_menu_ids)
        )
