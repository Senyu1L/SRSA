"""Built-in mock assets for the minimal runnable SRSA skeleton."""

SCHEMA = {
    "sales": {
        "description": "Sales fact table with order-level metrics.",
        "columns": {
            "order_id": "Unique order identifier.",
            "product_id": "Referenced product.",
            "store_id": "Referenced store.",
            "sale_date": "Date of the transaction.",
            "quantity": "Units sold.",
            "revenue": "Transaction revenue amount.",
        },
        "neighbors": ["products", "stores"],
    },
    "products": {
        "description": "Product dimension table.",
        "columns": {
            "product_id": "Primary key.",
            "product_name": "Product display name.",
            "category": "Product category.",
        },
        "neighbors": ["sales"],
    },
    "stores": {
        "description": "Store dimension table.",
        "columns": {
            "store_id": "Primary key.",
            "store_name": "Store display name.",
            "region": "Store region.",
        },
        "neighbors": ["sales"],
    },
}

EXAMPLES = [
    {
        "question": "What are the top selling products this month?",
        "sql": (
            "SELECT p.product_name, SUM(s.quantity) AS total_quantity "
            "FROM sales s JOIN products p ON s.product_id = p.product_id "
            "WHERE DATE_TRUNC('month', s.sale_date) = DATE_TRUNC('month', CURRENT_DATE) "
            "GROUP BY p.product_name ORDER BY total_quantity DESC LIMIT 5;"
        ),
        "tags": ["products", "ranking", "monthly"],
    },
    {
        "question": "Which stores had the lowest revenue in the last 30 days?",
        "sql": (
            "SELECT st.store_name, SUM(s.revenue) AS total_revenue "
            "FROM sales s JOIN stores st ON s.store_id = st.store_id "
            "WHERE s.sale_date >= CURRENT_DATE - INTERVAL '30 days' "
            "GROUP BY st.store_name ORDER BY total_revenue ASC LIMIT 5;"
        ),
        "tags": ["stores", "revenue", "ranking"],
    },
]

METRICS = {
    "sales": "sales volume",
    "revenue": "revenue",
    "quantity": "sales volume",
}

ALIASES = {
    "best-selling": "sales volume",
    "top selling": "sales volume",
    "performed poorly": "revenue",
    "recently": "last 30 days",
    "this month": "current month",
}

MOCK_RESULTS = {
    "product_ranking": {
        "columns": ["product_name", "total_quantity"],
        "rows": [
            {"product_name": "Laptop Pro 13", "total_quantity": 128},
            {"product_name": "Wireless Mouse", "total_quantity": 117},
            {"product_name": "USB-C Hub", "total_quantity": 96},
        ],
    },
    "store_low_revenue": {
        "columns": ["store_name", "total_revenue"],
        "rows": [
            {"store_name": "Downtown West", "total_revenue": 12040.0},
            {"store_name": "North Point", "total_revenue": 13870.0},
            {"store_name": "Airport Kiosk", "total_revenue": 15210.0},
        ],
    },
    "generic_count": {
        "columns": ["count"],
        "rows": [{"count": 42}],
    },
}
