{
    "name": "NEURO Inventory Management",
    "summary": "Extended inventory management for NEURO ERP",
    "description": """
        
        Initial features:
        - Storage classification
        - Quality inspection requirements
        - Product handling instructions
    """,

    "version": "19.0.1.0.0",
    "category": "Inventory",
    "author": "NEURO ERP",
    "license": "LGPL-3",

    "depends": [
        "stock",
    ],

    "data": [
        "views/product_template_views.xml",
    ],

    "installable": True,
    "application": False,
    "auto_install": False,
}