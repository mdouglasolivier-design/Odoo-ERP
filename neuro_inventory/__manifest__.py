{
    "name": "Xpat Inventory Management",
    "summary": "Inventory handling, stock counts, and quality inspections",
    "description": """
Manage product storage requirements, record inspections, and apply stock counts
through Odoo's native inventory adjustment workflow.
    """,
    "version": "19.0.1.0.0",
    "category": "Inventory",
    "author": "Xpat ERP",
    "license": "LGPL-3",
    "depends": ["stock", "web", "website"],
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "data/sequence.xml",
        "views/core_views.xml",
        "views/stock_views.xml",
        "views/product_template_views.xml",
        "views/website_home.xml",
        "views/menus.xml",
        "report/reports.xml",
    ],
    "demo": ["demo/demo.xml"],
    "installable": True,
    "application": True,
    "auto_install": False,
}