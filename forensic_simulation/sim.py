import sqlite3
import json
import random
import numpy as np
from faker import Faker
from datetime import datetime, timedelta
import math

fake = Faker()
DB_NAME = "final_sim.db"

CONFIG = {
    "num_customers": 500,
    "num_orders": 3000,
    "num_products": 100,
    "num_employees": 50,
    "num_suppliers": 20,
    "num_sensors": 50,
    "days_sensor_data": 30,
    "days_stock_data": 365,
    "embedding_dim": 384,
}

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    # LAYER 1: RELATIONAL
    cursor.execute("DROP TABLE IF EXISTS customers")
    cursor.execute("""
    CREATE TABLE customers (
        id INTEGER PRIMARY KEY,
        name TEXT,
        email TEXT,
        phone TEXT,
        segment TEXT,
        region TEXT,
        ltv REAL,
        signup_date TEXT,
        active INTEGER,
        risk_score REAL,
        satisfaction REAL,
        total_orders INTEGER,
        total_spent REAL
    )""")

    cursor.execute("DROP TABLE IF EXISTS orders")
    cursor.execute("""
    CREATE TABLE orders (
        id TEXT PRIMARY KEY,
        customer_id INTEGER,
        order_date TEXT,
        total_amount REAL,
        discount REAL,
        status TEXT,
        shipping_cost REAL,
        delivery_days INTEGER,
        is_returned INTEGER,
        payment_method TEXT,
        FOREIGN KEY(customer_id) REFERENCES customers(id)
    )""")

    cursor.execute("DROP TABLE IF EXISTS products")
    cursor.execute("""
    CREATE TABLE products (
        id INTEGER PRIMARY KEY,
        name TEXT,
        category TEXT,
        subcategory TEXT,
        price REAL,
        cost REAL,
        margin REAL,
        stock INTEGER,
        rating REAL,
        reviews INTEGER,
        launch_date TEXT,
        lifecycle TEXT
    )""")

    cursor.execute("DROP TABLE IF EXISTS order_items")
    cursor.execute("""
    CREATE TABLE order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id TEXT,
        product_id INTEGER,
        quantity INTEGER,
        unit_price REAL,
        discount_applied REAL,
        FOREIGN KEY(order_id) REFERENCES orders(id),
        FOREIGN KEY(product_id) REFERENCES products(id)
    )""")

    cursor.execute("DROP TABLE IF EXISTS employees")
    cursor.execute("""
    CREATE TABLE employees (
        id INTEGER PRIMARY KEY,
        name TEXT,
        department TEXT,
        position TEXT,
        hire_date TEXT,
        salary REAL,
        performance REAL,
        tenure_months INTEGER,
        manager_id INTEGER,
        FOREIGN KEY(manager_id) REFERENCES employees(id)
    )""")

    cursor.execute("DROP TABLE IF EXISTS suppliers")
    cursor.execute("""
    CREATE TABLE suppliers (
        id INTEGER PRIMARY KEY,
        name TEXT,
        category TEXT,
        quality_score REAL,
        delivery_rate REAL,
        contract_value REAL,
        lead_time INTEGER,
        active INTEGER
    )""")

    cursor.execute("DROP TABLE IF EXISTS support_tickets")
    cursor.execute("""
    CREATE TABLE support_tickets (
        id INTEGER PRIMARY KEY,
        customer_id INTEGER,
        employee_id INTEGER,
        created_date TEXT,
        resolved_date TEXT,
        priority TEXT,
        category TEXT,
        resolution_hours REAL,
        satisfaction INTEGER,
        escalation_count INTEGER,
        FOREIGN KEY(customer_id) REFERENCES customers(id),
        FOREIGN KEY(employee_id) REFERENCES employees(id)
    )""")

    # LAYER 2: DOCUMENT
    cursor.execute("DROP TABLE IF EXISTS customers_json")
    cursor.execute("""
    CREATE TABLE customers_json (
        id TEXT PRIMARY KEY,
        data TEXT
    )""")

    cursor.execute("DROP TABLE IF EXISTS orders_json")
    cursor.execute("""
    CREATE TABLE orders_json (
        id TEXT PRIMARY KEY,
        data TEXT
    )""")

    # LAYER 3: GRAPH
    cursor.execute("DROP TABLE IF EXISTS graph_nodes")
    cursor.execute("""
    CREATE TABLE graph_nodes (
        id TEXT PRIMARY KEY,
        label TEXT,
        properties TEXT
    )""")

    cursor.execute("DROP TABLE IF EXISTS graph_edges")
    cursor.execute("""
    CREATE TABLE graph_edges (
        source_id TEXT,
        target_id TEXT,
        relationship_type TEXT,
        properties TEXT
    )""")

    # LAYER 4: TIME-SERIES
    cursor.execute("DROP TABLE IF EXISTS sensor_data")
    cursor.execute("""
    CREATE TABLE sensor_data (
        timestamp TEXT,
        sensor_id TEXT,
        temperature REAL,
        humidity REAL,
        pressure REAL,
        battery REAL,
        location TEXT
    )""")

    cursor.execute("DROP TABLE IF EXISTS stock_prices")
    cursor.execute("""
    CREATE TABLE stock_prices (
        timestamp TEXT,
        symbol TEXT,
        open REAL,
        high REAL,
        low REAL,
        close REAL,
        volume INTEGER
    )""")

    cursor.execute("DROP TABLE IF EXISTS web_analytics")
    cursor.execute("""
    CREATE TABLE web_analytics (
        timestamp TEXT,
        page_url TEXT,
        user_id TEXT,
        session_id TEXT,
        bounce INTEGER,
        time_on_page INTEGER,
        referrer TEXT
    )""")

    # LAYER 5: VECTOR
    cursor.execute("DROP TABLE IF EXISTS documents_vectors")
    cursor.execute("""
    CREATE TABLE documents_vectors (
        id TEXT PRIMARY KEY,
        text TEXT,
        embedding BLOB,
        metadata TEXT
    )""")

    cursor.execute("DROP TABLE IF EXISTS product_vectors")
    cursor.execute("""
    CREATE TABLE product_vectors (
        id TEXT PRIMARY KEY,
        name TEXT,
        description TEXT,
        embedding BLOB,
        category TEXT
    )""")

    cursor.execute("DROP TABLE IF EXISTS customer_vectors")
    cursor.execute("""
    CREATE TABLE customer_vectors (
        id TEXT PRIMARY KEY,
        name TEXT,
        traits TEXT,
        embedding BLOB,
        segment TEXT
    )""")

    # LAYER 6: SPECIAL
    cursor.execute("DROP TABLE IF EXISTS geospatial")
    cursor.execute("""
    CREATE TABLE geospatial (
        id INTEGER PRIMARY KEY,
        name TEXT,
        latitude REAL,
        longitude REAL,
        region TEXT,
        country TEXT,
        city TEXT,
        postal_code TEXT,
        timezone TEXT
    )""")

    cursor.execute("DROP TABLE IF EXISTS hierarchy")
    cursor.execute("""
    CREATE TABLE hierarchy (
        id INTEGER PRIMARY KEY,
        name TEXT,
        level INTEGER,
        parent_id INTEGER,
        path TEXT,
        metadata TEXT
    )""")

    # LAYER 7: METADATA
    cursor.execute("DROP TABLE IF EXISTS metadata")
    cursor.execute("""
    CREATE TABLE metadata (
        key TEXT PRIMARY KEY,
        value TEXT,
        description TEXT,
        last_updated TEXT
    )""")

    conn.commit()
    return conn

def generate_embedding(dim=384):
    return [random.uniform(-1, 1) for _ in range(dim)]

def get_segment_ltv(segment):
    ltv_map = {
        "Enterprise": random.uniform(50000, 200000),
        "Mid-Market": random.uniform(10000, 50000),
        "SMB": random.uniform(1000, 10000),
        "Startup": random.uniform(500, 5000),
    }
    return ltv_map.get(segment, random.uniform(100, 1000))

def get_segment_churn(segment):
    churn_map = {
        "Enterprise": random.uniform(0.02, 0.08),
        "Mid-Market": random.uniform(0.05, 0.15),
        "SMB": random.uniform(0.10, 0.30),
        "Startup": random.uniform(0.15, 0.40),
    }
    return churn_map.get(segment, random.uniform(0.10, 0.30))

def populate_relational(conn):
    cursor = conn.cursor()
    segments = ['Enterprise', 'Mid-Market', 'SMB', 'Startup']
    regions = ['North America', 'Europe', 'APAC', 'LATAM']
    statuses = ['Completed', 'Shipped', 'Processing', 'Cancelled', 'Refunded']
    payment_methods = ['Credit Card', 'Invoice', 'Wire Transfer', 'PayPal']
    customer_ids = []

    for i in range(1, CONFIG["num_customers"] + 1):
        segment = random.choice(segments)
        ltv = get_segment_ltv(segment)
        cursor.execute("""
            INSERT INTO customers
            (id, name, email, phone, segment, region, ltv, signup_date, active, risk_score, satisfaction, total_orders, total_spent)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            i, fake.company(), fake.email(), fake.phone_number(), segment,
            random.choice(regions), ltv,
            fake.date_between(start_date='-3y', end_date='today').isoformat(),
            random.choice([1, 1, 1, 0]), get_segment_churn(segment),
            random.uniform(2.0, 5.0), int(ltv / 5000) + random.randint(0, 10),
            ltv * random.uniform(0.7, 1.3)
        ))
        customer_ids.append(i)

    product_ids = []
    categories = {
        'Electronics': ['Laptops', 'Monitors', 'Accessories', 'Audio'],
        'Software': ['SaaS', 'Desktop', 'Mobile', 'Cloud'],
        'Hardware': ['Servers', 'Storage', 'Networking', 'Peripherals'],
        'Services': ['Consulting', 'Support', 'Training', 'Implementation'],
        'Office': ['Furniture', 'Supplies', 'Equipment', 'Printing']
    }
    lifecycle = ['Growth', 'Mature', 'Decline']

    for i in range(1, CONFIG["num_products"] + 1):
        category = random.choice(list(categories.keys()))
        subcategory = random.choice(categories[category])
        price = random.uniform(10, 5000)
        cost = price * random.uniform(0.3, 0.7)
        margin = ((price - cost) / price) * 100
        cursor.execute("""
            INSERT INTO products
            (id, name, category, subcategory, price, cost, margin, stock, rating, reviews, launch_date, lifecycle)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            i, f"{fake.word().title()} {subcategory}", category, subcategory,
            price, cost, margin, random.randint(0, 500),
            round(random.uniform(2.5, 5.0), 1), random.randint(5, 500),
            fake.date_between(start_date='-2y', end_date='today').isoformat(),
            random.choice(lifecycle)
        ))
        product_ids.append(i)

    for i in range(1, CONFIG["num_orders"] + 1):
        order_id = f"ORD-{i:04d}"
        customer_id = random.choice(customer_ids)
        cursor.execute("SELECT segment FROM customers WHERE id = ?", (customer_id,))
        segment = cursor.fetchone()[0]

        if segment == 'Enterprise':
            amount = random.uniform(1000, 10000)
            discount = random.uniform(0.05, 0.20)
        elif segment == 'Mid-Market':
            amount = random.uniform(100, 1000)
            discount = random.uniform(0.02, 0.10)
        else:
            amount = random.uniform(10, 100)
            discount = random.uniform(0, 0.05)

        is_returned = 1 if discount > 0.15 and random.random() < 0.15 else 0

        cursor.execute("""
            INSERT INTO orders
            (id, customer_id, order_date, total_amount, discount, status, shipping_cost, delivery_days, is_returned, payment_method)
            VALUES (?,?,?,?,?,?,?,?,?,?)
        """, (
            order_id, customer_id,
            fake.date_between(start_date='-1y', end_date='today').isoformat(),
            amount, discount, random.choice(statuses),
            random.uniform(5, 50), random.randint(1, 10),
            is_returned, random.choice(payment_methods)
        ))

        for _ in range(random.randint(1, 5)):
            product_id = random.choice(product_ids)
            quantity = random.randint(1, 5)
            cursor.execute("SELECT price FROM products WHERE id = ?", (product_id,))
            unit_price = cursor.fetchone()[0]
            cursor.execute("""
                INSERT INTO order_items (order_id, product_id, quantity, unit_price, discount_applied)
                VALUES (?,?,?,?,?)
            """, (order_id, product_id, quantity, unit_price, random.uniform(0, 0.15)))

    departments = ['Sales', 'Support', 'Engineering', 'Marketing', 'Operations']

    for i in range(1, CONFIG["num_employees"] + 1):
        department = random.choice(departments)
        hire_date = fake.date_between(start_date='-10y', end_date='today')
        tenure_months = (datetime.now().date() - hire_date).days / 30
        performance = min(5, 3 + tenure_months * 0.05 + random.uniform(-0.5, 0.5))
        cursor.execute("""
            INSERT INTO employees
            (id, name, department, position, hire_date, salary, performance, tenure_months, manager_id)
            VALUES (?,?,?,?,?,?,?,?,?)
        """, (
            i, fake.name(), department, random.choice(['Director', 'Manager', 'Senior', 'Junior']),
            hire_date.isoformat(), random.uniform(40000, 120000),
            round(min(5, max(1, performance)), 2), int(tenure_months),
            random.choice([None] + list(range(1, CONFIG["num_employees"] + 1))) if i > 10 else None
        ))

    supplier_categories = ['Electronics', 'Office', 'Software', 'Hardware', 'Services']

    for i in range(1, CONFIG["num_suppliers"] + 1):
        cursor.execute("""
            INSERT INTO suppliers
            (id, name, category, quality_score, delivery_rate, contract_value, lead_time, active)
            VALUES (?,?,?,?,?,?,?,?)
        """, (
            i, fake.company(), random.choice(supplier_categories),
            round(random.uniform(3.0, 5.0), 1), round(random.uniform(0.7, 1.0), 2),
            round(random.uniform(50000, 500000), 2), random.randint(1, 30),
            random.choice([1, 1, 1, 0])
        ))

    priorities = ['Low', 'Medium', 'High', 'Critical']
    ticket_categories = ['Technical', 'Billing', 'Product', 'Account', 'General']

    for i in range(1, 1001):
        customer_id = random.choice(customer_ids)
        employee_id = random.randint(1, CONFIG["num_employees"])
        priority = random.choice(priorities)
        created = fake.date_between(start_date='-6m', end_date='today')

        cursor.execute("SELECT segment FROM customers WHERE id = ?", (customer_id,))
        segment = cursor.fetchone()[0]

        if segment == 'Enterprise':
            resolution_hours = random.uniform(2, 8)
        elif segment == 'Mid-Market':
            resolution_hours = random.uniform(4, 24)
        else:
            resolution_hours = random.uniform(8, 72)

        if priority == 'Critical':
            resolution_hours = resolution_hours * 0.5

        resolved = created + timedelta(hours=resolution_hours)

        cursor.execute("""
            INSERT INTO support_tickets
            (id, customer_id, employee_id, created_date, resolved_date, priority, category,
             resolution_hours, satisfaction, escalation_count)
            VALUES (?,?,?,?,?,?,?,?,?,?)
        """, (
            i, customer_id, employee_id,
            created.isoformat(), resolved.isoformat(), priority,
            random.choice(ticket_categories), resolution_hours,
            random.randint(1, 5) if random.random() > 0.3 else None,
            random.randint(0, 3)
        ))

def populate_documents(conn):
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, segment, region, ltv FROM customers LIMIT 100")
    customers = cursor.fetchall()

    for c_id, name, segment, region, ltv in customers:
        doc = {
            "_id": f"cust_{c_id}",
            "name": name,
            "segment": segment,
            "region": region,
            "ltv": ltv,
            "metadata": {
                "industry": random.choice(['Tech', 'Finance', 'Healthcare', 'Retail']),
                "source": random.choice(['referral', 'organic', 'social']),
                "tags": random.sample(['high-value', 'loyal', 'at-risk', 'enterprise', 'growth'], k=random.randint(1, 3))
            },
            "contacts": [
                {"name": fake.name(), "email": fake.email(), "role": random.choice(['CEO', 'CTO', 'Director'])}
                for _ in range(random.randint(1, 3))
            ],
            "preferences": {
                "communication": random.sample(['email', 'phone', 'portal'], k=random.randint(1, 2)),
                "notifications": random.choice([True, False])
            },
            "orders": [
                {"order_id": f"ORD-{random.randint(1000, 9999)}", "total": random.uniform(100, 5000)}
                for _ in range(random.randint(0, 5))
            ],
            "created_at": datetime.now().isoformat()
        }
        cursor.execute("INSERT INTO customers_json (id, data) VALUES (?,?)", (f"cust_{c_id}", json.dumps(doc)))

    cursor.execute("SELECT id, customer_id, total_amount, status FROM orders LIMIT 500")
    orders = cursor.fetchall()

    for o_id, c_id, amount, status in orders:
        doc = {
            "_id": o_id,
            "customer_id": str(c_id),
            "total": amount,
            "status": status,
            "items": [
                {"product": fake.word(), "quantity": random.randint(1, 5), "price": random.uniform(10, 500)}
                for _ in range(random.randint(1, 4))
            ],
            "shipping": {
                "method": random.choice(['standard', 'express', 'overnight']),
                "tracking": f"TRK-{random.randint(100000, 999999)}",
                "cost": random.uniform(5, 50)
            },
            "metadata": {
                "source": random.choice(['web', 'mobile', 'api']),
                "device": random.choice(['desktop', 'mobile', 'tablet'])
            }
        }
        cursor.execute("INSERT INTO orders_json (id, data) VALUES (?,?)", (o_id, json.dumps(doc)))

def populate_graph(conn):
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM customers LIMIT 100")
    customer_ids = [row[0] for row in cursor.fetchall()]

    cursor.execute("SELECT id FROM orders LIMIT 200")
    order_ids = [row[0] for row in cursor.fetchall()]

    cursor.execute("SELECT id FROM products LIMIT 50")
    product_ids = [row[0] for row in cursor.fetchall()]

    for c_id in customer_ids:
        cursor.execute("INSERT INTO graph_nodes (id, label, properties) VALUES (?, ?, ?)",
                      (f"cust_{c_id}", "Customer", json.dumps({"name": f"Customer {c_id}"})))

    for o_id in order_ids:
        cursor.execute("INSERT INTO graph_nodes (id, label, properties) VALUES (?, ?, ?)",
                      (o_id, "Order", json.dumps({"total": random.uniform(10, 5000)})))

    for p_id in product_ids:
        cursor.execute("INSERT INTO graph_nodes (id, label, properties) VALUES (?, ?, ?)",
                      (f"prod_{p_id}", "Product", json.dumps({"name": f"Product {p_id}"})))

    for o_id in order_ids:
        c_id = random.choice(customer_ids)
        cursor.execute("INSERT INTO graph_edges (source_id, target_id, relationship_type, properties) VALUES (?, ?, ?, ?)",
                      (f"cust_{c_id}", o_id, "PURCHASED", json.dumps({"weight": 1.0})))

    for _ in range(300):
        o_id = random.choice(order_ids)
        p_id = random.choice(product_ids)
        cursor.execute("INSERT INTO graph_edges (source_id, target_id, relationship_type, properties) VALUES (?, ?, ?, ?)",
                      (o_id, f"prod_{p_id}", "CONTAINS", json.dumps({"quantity": random.randint(1, 5)})))

    for _ in range(50):
        c1 = random.choice(customer_ids)
        c2 = random.choice([c for c in customer_ids if c != c1])
        cursor.execute("INSERT INTO graph_edges (source_id, target_id, relationship_type, properties) VALUES (?, ?, ?, ?)",
                      (f"cust_{c1}", f"cust_{c2}", "REFERRED", json.dumps({"strength": random.uniform(0, 1)})))

def populate_timeseries(conn):
    cursor = conn.cursor()

    start = datetime.now() - timedelta(days=CONFIG["days_sensor_data"])
    locations = ['Warehouse-A', 'Factory-B', 'Office-C', 'Outdoor-D']

    for sensor_id in range(1, CONFIG["num_sensors"] + 1):
        for i in range(CONFIG["days_sensor_data"] * 288):
            ts = start + timedelta(minutes=i*5)
            temperature = 15 + 20 * math.sin(i/100) + random.uniform(-2, 2)
            humidity = 30 + 50 * math.sin(i/50) + random.uniform(-5, 5)
            pressure = 980 + 40 * math.sin(i/200) + random.uniform(-2, 2)
            battery = max(0, 100 - (i % 500) * 0.05 + random.uniform(-2, 2))

            cursor.execute("INSERT INTO sensor_data VALUES (?,?,?,?,?,?,?)", (
                ts.isoformat(), f"SENS-{sensor_id:03d}",
                temperature, humidity, pressure, battery,
                random.choice(locations)
            ))

    symbols = ['AAPL', 'GOOGL', 'MSFT', 'AMZN', 'TSLA', 'NVDA', 'META']
    start_date = datetime.now() - timedelta(days=CONFIG["days_stock_data"])

    for symbol in symbols:
        price = random.uniform(50, 500)
        for day in range(CONFIG["days_stock_data"]):
            date = start_date + timedelta(days=day)
            price = price * (1 + random.uniform(-0.03, 0.03))

            cursor.execute("INSERT INTO stock_prices VALUES (?,?,?,?,?,?,?)", (
                date.isoformat(), symbol,
                price * (1 + random.uniform(-0.01, 0.01)),
                price * (1 + random.uniform(0, 0.02)),
                price * (1 - random.uniform(0, 0.02)),
                price, random.randint(100000, 10000000)
            ))

    pages = ['/home', '/products', '/pricing', '/blog', '/contact', '/about']
    start_date = datetime.now() - timedelta(days=30)

    for day in range(30):
        for hour in range(24):
            ts = start_date + timedelta(days=day, hours=hour)
            visitors = int(100 + 50 * math.sin(hour/24 * 2 * math.pi) + 30 * math.sin(day/30 * 2 * math.pi))

            for _ in range(visitors // 10 + 1):
                cursor.execute("INSERT INTO web_analytics VALUES (?,?,?,?,?,?,?)", (
                    ts.isoformat(), random.choice(pages),
                    f"user_{random.randint(1, 1000)}",
                    f"sess_{random.randint(1, 10000)}",
                    random.choice([0, 1]), random.randint(5, 300),
                    random.choice(['google.com', 'linkedin.com', 'direct', 'twitter.com', 'facebook.com'])
                ))

def populate_vectors(conn):
    cursor = conn.cursor()
    dim = CONFIG["embedding_dim"]

    documents = [
        ("doc1", "Customer retention strategies for SaaS businesses", {"source": "blog"}),
        ("doc2", "Enterprise sales methodology for complex B2B deals", {"source": "training"}),
        ("doc3", "AI-driven customer segmentation using behavioral data", {"source": "research"}),
        ("doc4", "Cloud migration strategies for legacy systems", {"source": "whitepaper"}),
        ("doc5", "Data privacy compliance in financial services", {"source": "compliance"}),
        ("doc6", "DevOps best practices for microservices", {"source": "guide"}),
        ("doc7", "Employee engagement and retention best practices", {"source": "hr"}),
        ("doc8", "Product-led growth strategies", {"source": "business"}),
        ("doc9", "Machine learning model deployment patterns", {"source": "technical"}),
        ("doc10", "Digital transformation case studies", {"source": "business"})
    ]

    for doc_id, text, metadata in documents:
        embedding = generate_embedding(dim)
        cursor.execute("INSERT INTO documents_vectors VALUES (?,?,?,?)",
                      (doc_id, text, json.dumps(embedding), json.dumps(metadata)))

    products = [
        ("prod1", "Enterprise Platform", "Full-featured B2B platform with AI", "Software"),
        ("prod2", "Data Analytics Suite", "Real-time analytics and visualization", "Analytics"),
        ("prod3", "Customer Success Portal", "Engagement and retention platform", "Customer Success"),
        ("prod4", "Cloud Infrastructure", "Scalable cloud computing platform", "Infrastructure"),
        ("prod5", "AI Assistant", "Intelligent virtual assistant", "AI")
    ]

    for prod_id, name, desc, category in products:
        embedding = generate_embedding(dim)
        cursor.execute("INSERT INTO product_vectors VALUES (?,?,?,?,?)",
                      (prod_id, name, desc, json.dumps(embedding), category))

    cursor.execute("SELECT id, name, segment FROM customers LIMIT 50")
    customers = cursor.fetchall()

    for c_id, name, segment in customers:
        traits = {
            "industry": random.choice(['Tech', 'Finance', 'Healthcare', 'Retail']),
            "size": random.choice(['Small', 'Medium', 'Large']),
            "region": random.choice(['NA', 'EU', 'APAC']),
            "behavior": random.choice(['active', 'at_risk', 'dormant'])
        }
        embedding = generate_embedding(dim)
        cursor.execute("INSERT INTO customer_vectors VALUES (?,?,?,?,?)",
                      (f"cust_{c_id}", name, json.dumps(traits), json.dumps(embedding), segment))

def populate_special(conn):
    cursor = conn.cursor()

    locations = [
        ("Acme Corp", 40.7128, -74.0060, "Northeast", "USA", "New York", "10001", "EST"),
        ("Tech Solutions", 51.5074, -0.1278, "Europe", "UK", "London", "EC1A", "GMT"),
        ("Startup Inc", 35.6762, 139.6503, "APAC", "Japan", "Tokyo", "100-0001", "JST"),
        ("Global Finance", 37.7749, -122.4194, "West", "USA", "San Francisco", "94105", "PST"),
        ("Data Corp", 48.8566, 2.3522, "Europe", "France", "Paris", "75001", "CET"),
        ("Cloud Systems", 52.5200, 13.4050, "Europe", "Germany", "Berlin", "10115", "CET"),
        ("AI Solutions", 34.0522, -118.2437, "West", "USA", "Los Angeles", "90001", "PST"),
        ("Blockchain Inc", 25.2048, 55.2708, "Middle East", "UAE", "Dubai", "00000", "GST")
    ]

    for name, lat, lon, region, country, city, postal, tz in locations:
        cursor.execute("""
            INSERT INTO geospatial (name, latitude, longitude, region, country, city, postal_code, timezone)
            VALUES (?,?,?,?,?,?,?,?)
        """, (name, lat, lon, region, country, city, postal, tz))

    hierarchy = [
        (1, "CEO", 0, None, "/1", json.dumps({"title": "Chief Executive Officer"})),
        (2, "VP Engineering", 1, 1, "/1/2", json.dumps({"title": "VP Engineering"})),
        (3, "VP Sales", 1, 1, "/1/3", json.dumps({"title": "VP Sales"})),
        (4, "VP Marketing", 1, 1, "/1/4", json.dumps({"title": "VP Marketing"})),
        (5, "VP Finance", 1, 1, "/1/5", json.dumps({"title": "VP Finance"})),
        (6, "Director Engineering", 2, 2, "/1/2/6", json.dumps({"title": "Director Engineering"})),
        (7, "Senior Manager", 3, 3, "/1/3/7", json.dumps({"title": "Senior Manager"})),
        (8, "Manager Engineering", 3, 6, "/1/2/6/8", json.dumps({"title": "Manager Engineering"})),
        (9, "Lead Developer", 4, 8, "/1/2/6/8/9", json.dumps({"title": "Lead Developer"})),
        (10, "Senior Developer", 4, 8, "/1/2/6/8/10", json.dumps({"title": "Senior Developer"}))
    ]

    for id, name, level, parent_id, path, metadata in hierarchy:
        cursor.execute("""
            INSERT INTO hierarchy (id, name, level, parent_id, path, metadata)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (id, name, level, parent_id, path, metadata))

def populate_metadata(conn):
    cursor = conn.cursor()

    metadata = [
        ("schema_version", "2.0", "Database schema version", datetime.now().isoformat()),
        ("created_by", "final_sim.py", "Creator", datetime.now().isoformat()),
        ("total_customers", str(CONFIG["num_customers"]), "Total customers", datetime.now().isoformat()),
        ("total_orders", str(CONFIG["num_orders"]), "Total orders", datetime.now().isoformat()),
        ("total_products", str(CONFIG["num_products"]), "Total products", datetime.now().isoformat()),
        ("total_employees", str(CONFIG["num_employees"]), "Total employees", datetime.now().isoformat()),
        ("total_suppliers", str(CONFIG["num_suppliers"]), "Total suppliers", datetime.now().isoformat()),
        ("avg_ltv", "45000.00", "Average customer LTV", datetime.now().isoformat()),
        ("data_quality_score", "0.95", "Data quality metric", datetime.now().isoformat()),
        ("security_classification", "PII", "Data classification", datetime.now().isoformat()),
        ("retention_policy", "7 years", "Data retention", datetime.now().isoformat()),
        ("last_audit_date", datetime.now().isoformat(), "Last audit", datetime.now().isoformat())
    ]

    cursor.executemany("""
        INSERT INTO metadata (key, value, description, last_updated)
        VALUES (?, ?, ?, ?)
    """, metadata)

if __name__ == "__main__":
    connection = init_db()
    print("Populating data...")
    populate_relational(connection)
    print("  Relational data")
    populate_documents(connection)
    print("  Document data")
    populate_graph(connection)
    print("  Graph data")
    populate_timeseries(connection)
    print("  Time-series data")
    populate_vectors(connection)
    print("  Vector data")
    populate_special(connection)
    print("  Special data")
    populate_metadata(connection)
    print("  Metadata")
    connection.commit()
    connection.close()
    print(f"✅ Database '{DB_NAME}' created with 7 layers.")