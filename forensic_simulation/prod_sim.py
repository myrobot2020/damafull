import sqlite3
import json
import random
import datetime
from datetime import timedelta

DB_NAME = "dama_prod.db"

# --- SCHEMA DEFINITION ---
def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    # 1. Users Table (The Foundation)
    cursor.execute("DROP TABLE IF EXISTS users")
    cursor.execute("""
    CREATE TABLE users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE,
        tier TEXT, -- 'GOLD', 'PLATINUM'
        signup_date TEXT,
        last_active TEXT,
        preferred_lang TEXT DEFAULT 'en',
        onboarding_completed INTEGER DEFAULT 0
    )""")

    # 2. Sutta Master (The Content)
    cursor.execute("DROP TABLE IF EXISTS suttas")
    cursor.execute("""
    CREATE TABLE suttas (
        sutta_id TEXT PRIMARY KEY, -- e.g., 'AN 1.1'
        title TEXT,
        content_en TEXT,
        content_zh TEXT,
        word_count INTEGER,
        difficulty_level INTEGER -- 1 to 5
    )""")

    # 3. Behavioral Logs (High-frequency Pulse)
    cursor.execute("DROP TABLE IF EXISTS behavioral_logs")
    cursor.execute("""
    CREATE TABLE behavioral_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        event_type TEXT, -- 'PLAY_AUDIO', 'SCROLL_SUTTA', 'OPEN_IMAGE', 'CHAT_QUERY'
        timestamp TEXT,
        sutta_id TEXT,
        dwell_time_ms INTEGER,
        metadata TEXT, -- JSON for specific event details
        FOREIGN KEY(user_id) REFERENCES users(id),
        FOREIGN KEY(sutta_id) REFERENCES suttas(sutta_id)
    )""")

    # 4. Progress & Milestones (Retention)
    cursor.execute("DROP TABLE IF EXISTS user_progress")
    cursor.execute("""
    CREATE TABLE user_progress (
        user_id INTEGER,
        sutta_id TEXT,
        is_completed INTEGER DEFAULT 0,
        completion_date TEXT,
        times_read INTEGER DEFAULT 0,
        PRIMARY KEY(user_id, sutta_id),
        FOREIGN KEY(user_id) REFERENCES users(id),
        FOREIGN KEY(sutta_id) REFERENCES suttas(sutta_id)
    )""")

    # 5. Agent Operations (Audit Trail for RAG)
    cursor.execute("DROP TABLE IF EXISTS agent_operations")
    cursor.execute("""
    CREATE TABLE agent_operations (
        op_id TEXT PRIMARY KEY,
        agent_name TEXT, -- 'translate-agent', 'judge-agent', etc.
        user_id INTEGER,
        input_query TEXT,
        output_answer TEXT,
        token_usage INTEGER,
        latency_ms INTEGER,
        confidence_score REAL,
        timestamp TEXT,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )""")

    conn.commit()
    return conn

# --- DATA SIMULATION ---
def simulate_data(conn):
    cursor = conn.cursor()

    # 1. Populate Suttas (Reference Data)
    sutta_ids = [f"AN {i}.{j}" for i in range(1, 4) for j in range(1, 21)]
    for sid in sutta_ids:
        cursor.execute("INSERT INTO suttas (sutta_id, title, word_count, difficulty_level) VALUES (?, ?, ?, ?)",
                       (sid, f"Teachings on {sid}", random.randint(500, 3000), random.randint(1, 5)))

    # 2. Simulate 30 Days of History
    start_date = datetime.datetime.now() - timedelta(days=30)
    users = []

    # Create 50 Users with varied signup dates
    for i in range(1, 51):
        signup = start_date + timedelta(days=random.randint(0, 15))
        tier = 'PLATINUM' if random.random() > 0.7 else 'GOLD'
        users.append({
            "id": i,
            "email": f"user{i}@example.com",
            "tier": tier,
            "signup": signup
        })
        cursor.execute("INSERT INTO users (id, email, tier, signup_date) VALUES (?, ?, ?, ?)",
                       (i, f"user{i}@example.com", tier, signup.isoformat()))

    # Generate Behavioral Logs
    for day in range(30):
        current_day = start_date + timedelta(days=day)

        for user in users:
            # Skip if user hasn't signed up yet
            if user["signup"] > current_day:
                continue

            # Activity chance (Power users vs Casuals)
            activity_prob = 0.8 if user["tier"] == 'PLATINUM' else 0.4
            if random.random() > activity_prob:
                continue

            # Simulate several events per session
            num_events = random.randint(3, 15)
            for e in range(num_events):
                event_time = current_day + timedelta(hours=random.randint(0, 23), minutes=random.randint(0, 59))
                event_type = random.choice(['PLAY_AUDIO', 'SCROLL_SUTTA', 'OPEN_IMAGE', 'CHAT_QUERY'])
                sid = random.choice(sutta_ids)

                cursor.execute("""
                    INSERT INTO behavioral_logs (user_id, event_type, timestamp, sutta_id, dwell_time_ms)
                    VALUES (?, ?, ?, ?, ?)
                """, (user["id"], event_type, event_time.isoformat(), sid, random.randint(10000, 300000)))

                # If they finished reading/listening, update progress
                if random.random() > 0.9:
                    cursor.execute("""
                        INSERT INTO user_progress (user_id, sutta_id, is_completed, completion_date, times_read)
                        VALUES (?, ?, 1, ?, 1)
                        ON CONFLICT(user_id, sutta_id) DO UPDATE SET
                            times_read = times_read + 1,
                            completion_date = excluded.completion_date
                    """, (user["id"], sid, event_time.isoformat()))

                # If it was a CHAT_QUERY, log agent operation
                if event_type == 'CHAT_QUERY':
                    cursor.execute("""
                        INSERT INTO agent_operations (op_id, agent_name, user_id, input_query, confidence_score, timestamp)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (f"op_{day}_{user['id']}_{e}", 'translate-agent', user["id"], "What is the meaning of this sutta?", random.uniform(0.7, 0.99), event_time.isoformat()))

    conn.commit()

if __name__ == "__main__":
    print(f"Creating production-grade database: {DB_NAME}")
    connection = init_db()
    print("Simulating 30 days of user behavior...")
    simulate_data(connection)
    print("✅ Simulation complete. Database is live.")
    connection.close()
