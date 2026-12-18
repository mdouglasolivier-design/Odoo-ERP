from odoo import http
from odoo.http import request


class InventoryController(http.Controller):
    @http.route(
        "/inventory/items",
        type="json",
        auth="user",
        methods=["POST"],
    )
    def list_items(self):
        items = request.env["inventory.item"].search_read(
            [("active", "=", True)],
            ["name", "reference", "quantity", "minimum_quantity", "is_low_stock"],
            order="name, id",
        )
        return {"items": items}
