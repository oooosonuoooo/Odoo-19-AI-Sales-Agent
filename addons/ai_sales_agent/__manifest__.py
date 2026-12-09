{
    "name": "Odoo AI Sales Agent",
    "summary": "A permission-aware Sales assistant with cited local knowledge",
    "version": "19.0.1.0.0",
    "category": "Sales/Sales",
    "author": "Tuhin Das",
    "website": "https://github.com/oooosonuoooo/Odoo-19-AI-Sales-Agent",
    "license": "LGPL-3",
    "depends": ["sale_management", "web"],
    "data": [
        "security/ai_sales_agent_security.xml",
        "security/ir.model.access.csv",
        "views/ai_sales_agent_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "ai_sales_agent/static/src/js/ai_sales_agent.js",
            "ai_sales_agent/static/src/xml/ai_sales_agent.xml",
            "ai_sales_agent/static/src/scss/ai_sales_agent.scss",
        ],
    },
    "application": True,
    "installable": True,
    "auto_install": False,
}
