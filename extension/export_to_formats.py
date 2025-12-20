import sqlite3
import csv
import os

# Configuration
# Paths are relative to the 'wordnet-extension' folder
SOURCE_DB = '../sqlite3/dictionary_wordnet.db'
OUTPUT_CSV = '../csv/dictionary_wordnet.csv'
OUTPUT_MYSQL = '../mysql/dictionaryStudyTool_wordnet.sql'

TABLE_NAME = 'entries'
BATCH_SIZE = 1000  # How many rows per INSERT statement in SQL

def escape_sql_string(value):
    """
    Escapes characters for MySQL SQL statements.
    Replaces single quotes with escaped single quotes.
    Handles None/Null values.
    """
    if value is None:
        return "NULL"
    # Standard SQL escaping for single quotes is usually two single quotes (' -> '')
    # This works in MySQL by default unless NO_BACKSLASH_ESCAPES is enabled.
    # It is safer/more standard than backslash escaping for generic SQL dumps.
    escaped = str(value).replace("'", "''")
    return f"'{escaped}'"

def main():
    if not os.path.exists(SOURCE_DB):
        print(f"Error: Source database not found at {SOURCE_DB}")
        print("Please run sync_wordnet_sql.py first.")
        return

    print(f"Reading from {SOURCE_DB}...")
    conn = sqlite3.connect(SOURCE_DB)
    cursor = conn.cursor()

    try:
        cursor.execute(f"SELECT word, wordtype, definition FROM {TABLE_NAME}")
        rows = cursor.fetchall()
    except sqlite3.OperationalError as e:
        print(f"Database error: {e}")
        return
    finally:
        conn.close()

    total_rows = len(rows)
    print(f"Loaded {total_rows} entries. Starting export...")

    # --- 1. Export to CSV ---
    print(f"Exporting to CSV: {OUTPUT_CSV} ...")
    try:
        with open(OUTPUT_CSV, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f, quoting=csv.QUOTE_ALL)
            # Write Header
            writer.writerow(['word', 'wordtype', 'definition'])
            # Write Rows
            writer.writerows(rows)
    except Exception as e:
        print(f"Failed to write CSV: {e}")

    # --- 2. Export to MySQL ---
    print(f"Exporting to MySQL: {OUTPUT_MYSQL} ...")
    try:
        with open(OUTPUT_MYSQL, 'w', encoding='utf-8') as f:
            f.write(f"-- Auto-generated export from {os.path.basename(SOURCE_DB)}\n")
            f.write("-- Contains enriched WordNet data\n\n")

            # Optional: Add table creation if you want the script to be standalone
            f.write(f"-- Table structure for table `{TABLE_NAME}`\n")
            f.write(f"CREATE TABLE IF NOT EXISTS `{TABLE_NAME}` (\n")
            f.write("  `word` varchar(255) DEFAULT NULL,\n")
            f.write("  `wordtype` varchar(50) DEFAULT NULL,\n")
            f.write("  `definition` text\n")
            f.write(") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n\n")

            f.write(f"-- Dumping data for table `{TABLE_NAME}`\n")
            f.write(f"LOCK TABLES `{TABLE_NAME}` WRITE;\n")
            f.write("/*!40000 ALTER TABLE `{TABLE_NAME}` DISABLE KEYS */;\n")

            # Batch Insert Loop
            for i in range(0, total_rows, BATCH_SIZE):
                batch = rows[i:i + BATCH_SIZE]
                values_list = []

                for row in batch:
                    word = escape_sql_string(row[0])
                    wordtype = escape_sql_string(row[1])
                    definition = escape_sql_string(row[2])
                    values_list.append(f"({word}, {wordtype}, {definition})")

                # Join all values with commas
                values_str = ",\n".join(values_list)
                insert_stmt = f"INSERT INTO `{TABLE_NAME}` VALUES \n{values_str};\n"
                f.write(insert_stmt)

            f.write("/*!40000 ALTER TABLE `{TABLE_NAME}` ENABLE KEYS */;\n")
            f.write(f"UNLOCK TABLES;\n")

    except Exception as e:
        print(f"Failed to write SQL: {e}")

    print("Export complete!")

if __name__ == "__main__":
    main()
