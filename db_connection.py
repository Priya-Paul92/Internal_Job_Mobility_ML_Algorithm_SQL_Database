import mysql.connector
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

def get_connection():
    """Returns a new MySQL database connection."""
    try:
        conn = mysql.connector.connect(
            host=os.getenv("DB_HOST", "localhost"),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME", "internal_mobility_db")
        )
        return conn
    except mysql.connector.Error as e:
        print(f"❌ Database connection failed: {e}")
        return None


def test_connection():
    """Test if the database connection works."""
    conn = get_connection()
    if conn and conn.is_connected():
        print("✅ Database connected successfully!")
        cursor = conn.cursor()
        cursor.execute("SELECT DATABASE();")
        db = cursor.fetchone()
        print(f"✅ Connected to database: {db[0]}")
        cursor.close()
        conn.close()
    else:
        print("❌ Failed to connect to database.")


# Run test when file is executed directly
if __name__ == "__main__":
    test_connection()