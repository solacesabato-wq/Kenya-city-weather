# testing database connection and table creation
from load import get_connection, create_tables

conn = get_connection()

print("Connected to PostgreSQL successfully!")

create_tables(conn)

conn.close()