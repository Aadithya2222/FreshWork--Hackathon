import sqlite3

def run_migration():
    conn = sqlite3.connect("actionmesh.db")
    cursor = conn.cursor()
    try:
        print("Altering tickets table to add request_id...")
        cursor.execute("ALTER TABLE tickets ADD COLUMN request_id VARCHAR(100)")
        conn.commit()
        print("Successfully added request_id column to tickets table!")
    except Exception as e:
        print(f"Migration status: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    run_migration()
