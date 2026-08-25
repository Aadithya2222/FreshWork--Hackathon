import sqlite3

def run_migration():
    conn = sqlite3.connect("actionmesh.db")
    cursor = conn.cursor()
    try:
        print("Creating agent_subtasks table...")
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS agent_subtasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            request_id VARCHAR(100) NOT NULL,
            intent VARCHAR(100) NOT NULL,
            agent_name VARCHAR(100) NOT NULL,
            status VARCHAR(100) NOT NULL,
            recommended_action VARCHAR(150),
            decision_status VARCHAR(100),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)

        print("Creating policy_evaluations table...")
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS policy_evaluations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            request_id VARCHAR(100) NOT NULL,
            subtask_id INTEGER,
            policy_id INTEGER,
            rule_id INTEGER,
            agent VARCHAR(100) NOT NULL,
            result VARCHAR(100),
            matched_rules TEXT,
            reason TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)

        print("Creating agent_executions table...")
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS agent_executions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            request_id VARCHAR(100) NOT NULL,
            subtask_id INTEGER,
            agent_name VARCHAR(100) NOT NULL,
            status VARCHAR(100) NOT NULL,
            started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            completed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            input_summary TEXT,
            output_summary TEXT
        )
        """)

        conn.commit()
        print("Migration complete!")
    except Exception as e:
        print(f"Migration error: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    run_migration()
