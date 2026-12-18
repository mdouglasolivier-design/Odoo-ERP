from odoo import http
from odoo.http import request


class InventoryInspectionController(http.Controller):
    @http.route(
        "/neuro_inventory/inspections",
        type="jsonrpc",
        auth="user",
        methods=["POST"],
    )
    def list_inspections(self):
        return request.env["neuro.inventory.inspection"].search_read(
            [],
            ["name", "product_id", "lot_id", "inspection_date", "state"],
            order="inspection_date desc, id desc",
            limit=100,
        )
