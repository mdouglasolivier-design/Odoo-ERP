from odoo import api, models


class IrUiMenu(models.Model):
    _inherit = "ir.ui.menu"

    @api.model
    def _visible_menu_ids(self, debug=False):
        visible_menu_ids = super()._visible_menu_ids(debug=debug)
        if not self.env.user.has_group(
            "neuro_inventory.group_neuro_inventory_user"
        ):
            return visible_menu_ids

        root_menu = self.env.ref(
            "neuro_inventory.menu_neuro_inventory_root",
            raise_if_not_found=False,
        )
        if not root_menu:
            return visible_menu_ids

        inventory_menu_ids = self.sudo().search(
            [("id", "child_of", root_menu.id)]
        ).ids
        return frozenset(visible_menu_ids.intersection(inventory_menu_ids))
