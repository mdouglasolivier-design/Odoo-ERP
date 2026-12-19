from odoo import Command, api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class InventoryRequest(models.Model):
    _name = "xpat.inventory.request"
    _description = "Xpat Inventory Request"
    _order = "request_date desc, id desc"
    _check_company_auto = True

    name = fields.Char(
        string="Request Reference",
        required=True,
        copy=False,
        readonly=True,
        default="New",
        index=True,
    )
    warehouse_id = fields.Many2one(
        "stock.warehouse",
        required=True,
        ondelete="restrict",
        check_company=True,
        index=True,
    )
    company_id = fields.Many2one(
        related="warehouse_id.company_id",
        store=True,
        readonly=True,
        index=True,
    )
    source_location_id = fields.Many2one(
        "stock.location",
        string="Source Location",
        required=True,
        check_company=True,
        domain="[('usage', '=', 'internal'), ('company_id', '=', company_id)]",
    )
    destination_location_id = fields.Many2one(
        "stock.location",
        string="Destination Location",
        required=True,
        check_company=True,
        domain="[('usage', '=', 'internal'), ('company_id', '=', company_id)]",
    )
    request_date = fields.Date(
        required=True,
        default=fields.Date.context_today,
        index=True,
    )
    requested_by_id = fields.Many2one(
        "res.users",
        required=True,
        default=lambda self: self.env.user,
    )
    approved_by_id = fields.Many2one("res.users", readonly=True, copy=False)
    approval_date = fields.Datetime(readonly=True, copy=False)
    line_ids = fields.One2many(
        "xpat.inventory.request.line",
        "request_id",
        string="Products",
        copy=True,
    )
    picking_ids = fields.One2many(
        "stock.picking",
        "xpat_inventory_request_id",
        string="Transfers",
        readonly=True,
    )
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("submitted", "Submitted"),
            ("approved", "Approved"),
            ("rejected", "Rejected"),
            ("done", "Done"),
            ("cancelled", "Cancelled"),
        ],
        required=True,
        default="draft",
        index=True,
        copy=False,
    )
    reason = fields.Text(string="Request Reason")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = (
                    self.env["ir.sequence"].next_by_code("xpat.inventory.request")
                    or _("New")
                )
            if vals.get("warehouse_id") and not vals.get("source_location_id"):
                warehouse = self.env["stock.warehouse"].browse(vals["warehouse_id"])
                vals["source_location_id"] = warehouse.lot_stock_id.id
        return super().create(vals_list)

    @api.constrains(
        "warehouse_id",
        "source_location_id",
        "destination_location_id",
        "company_id",
    )
    def _check_request_locations(self):
        for request in self:
            if (
                request.source_location_id
                and request.destination_location_id
                and request.source_location_id == request.destination_location_id
            ):
                raise ValidationError(
                    _("Source and destination locations must be different.")
                )
            for location in (
                request.source_location_id,
                request.destination_location_id,
            ):
                if not location:
                    continue
                if location.usage != "internal":
                    raise ValidationError(
                        _("Inventory requests require internal stock locations.")
                    )
                if location.company_id and location.company_id != request.company_id:
                    raise ValidationError(
                        _("Request locations must belong to the selected warehouse company.")
                    )
                if location.warehouse_id != request.warehouse_id:
                    raise ValidationError(
                        _("Both locations must belong to the selected warehouse.")
                    )

    def action_submit(self):
        for request in self:
            if request.state != "draft":
                raise UserError(_("Only draft requests can be submitted."))
            request._check_ready_for_approval()
            request.state = "submitted"

    def action_approve(self):
        self.ensure_one()
        self._ensure_inventory_manager()
        if self.state != "submitted":
            raise UserError(_("Only submitted requests can be approved."))
        self._check_ready_for_approval()
        picking_type = self.warehouse_id.int_type_id
        if not picking_type:
            raise UserError(_("The selected warehouse has no internal transfer type."))

        move_commands = []
        for line in self.line_ids:
            move_commands.append(
                Command.create(
                    {
                        "product_id": line.product_id.id,
                        "product_uom_qty": line.quantity,
                        "product_uom": line.product_uom_id.id,
                        "location_id": self.source_location_id.id,
                        "location_dest_id": self.destination_location_id.id,
                        "company_id": self.company_id.id,
                        "xpat_inventory_request_line_id": line.id,
                    }
                )
            )
        picking = self.env["stock.picking"].create(
            {
                "picking_type_id": picking_type.id,
                "location_id": self.source_location_id.id,
                "location_dest_id": self.destination_location_id.id,
                "company_id": self.company_id.id,
                "origin": self.name,
                "xpat_inventory_request_id": self.id,
                "move_ids": move_commands,
            }
        )
        picking.action_confirm()
        picking.action_assign()
        self.write(
            {
                "state": "approved",
                "approved_by_id": self.env.user.id,
                "approval_date": fields.Datetime.now(),
            }
        )
        return {
            "type": "ir.actions.act_window",
            "name": _("Internal Transfer"),
            "res_model": "stock.picking",
            "res_id": picking.id,
            "view_mode": "form",
        }

    def action_reject(self):
        self._ensure_inventory_manager()
        for request in self:
            if request.state != "submitted":
                raise UserError(_("Only submitted requests can be rejected."))
            request.state = "rejected"

    def action_mark_done(self):
        self._ensure_inventory_manager()
        for request in self:
            if request.state != "approved":
                raise UserError(_("Only approved requests can be completed."))
            if not request.picking_ids or any(
                picking.state != "done" for picking in request.picking_ids
            ):
                raise UserError(
                    _("Complete all linked internal transfers before closing the request.")
                )
            request.state = "done"

    def action_cancel(self):
        for request in self:
            if request.state not in ("draft", "submitted", "rejected", "approved"):
                raise UserError(_("This request can no longer be cancelled."))
            if any(picking.state == "done" for picking in request.picking_ids):
                raise UserError(
                    _("A request with a completed transfer cannot be cancelled.")
                )
            open_pickings = request.picking_ids.filtered(
                lambda picking: picking.state not in ("cancel", "done")
            )
            if open_pickings:
                open_pickings.action_cancel()
            request.state = "cancelled"

    def _check_ready_for_approval(self):
        self.ensure_one()
        if not self.line_ids:
            raise UserError(_("Add at least one product before submitting the request."))
        if not self.warehouse_id.int_type_id:
            raise UserError(_("The selected warehouse has no internal transfer type."))
        if self.source_location_id == self.destination_location_id:
            raise UserError(_("Source and destination locations must be different."))
        if (
            self.source_location_id.warehouse_id != self.warehouse_id
            or self.destination_location_id.warehouse_id != self.warehouse_id
        ):
            raise UserError(_("Both locations must belong to the selected warehouse."))

    def _ensure_inventory_manager(self):
        if not self.env.user.has_group(
            "neuro_inventory.group_neuro_inventory_manager"
        ):
            raise UserError(_("Only Xpat Inventory Managers can approve requests."))
