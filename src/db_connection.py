
import mysql.connector
from mysql.connector import Error

def get_connection():
    try:
        connection = mysql.connector.connect(
            host="localhost",
            user="root",
            password="123456",  # Enter your MySQL password if configured
            database="agripulse",
            port=3306
        )

        if connection.is_connected():
            print("AgriPulse MySQL connection successful!")
            return connection

    except Error as e:
        print("MySQL connection failed:", e)

    return None


if __name__ == "__main__":
    connection = get_connection()

    if connection:
        connection.close()
        print("Database connection closed.")
