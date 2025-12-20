import nltk
from nltk.corpus import wordnet as wn
# FIX: Import the frame strings directly from the reader module
from nltk.corpus.reader.wordnet import VERB_FRAME_STRINGS
import sqlite3
import os
import shutil

# Configuration
ORIGINAL_DB_PATH = '../sqlite3/dictionary.db'
NEW_DB_PATH = '../sqlite3/dictionary_wordnet.db'

# Mapping WordNet POS tags to your Dictionary's format
POS_MAP = {
    'n': 'n.',    # Noun
    'a': 'a.',    # Adjective
    'r': 'adv.',  # Adverb
    's': 'a.'     # Satellite Adjective
}

def setup_new_database():
    """
    Creates a copy of the database to work on, preserving the original.
    """
    if not os.path.exists(ORIGINAL_DB_PATH):
        print(f"Error: Original database not found at {ORIGINAL_DB_PATH}")
        return None

    print(f"Creating backup copy: {NEW_DB_PATH} ...")
    shutil.copy2(ORIGINAL_DB_PATH, NEW_DB_PATH)
    print("Copy created. Connecting to new database...")
    return sqlite3.connect(NEW_DB_PATH)

def get_existing_entries(conn):
    """
    Returns a set of (word, wordtype) to ensure fast lookup.
    """
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT word, wordtype FROM entries")
    except sqlite3.OperationalError:
        print("Table 'entries' not found. Creating it...")
        cursor.execute("CREATE TABLE entries (word TEXT, wordtype TEXT, definition TEXT)")
        return set()

    existing = set()
    for row in cursor.fetchall():
        word = row[0].strip().lower() if row[0] else ""
        wtype = row[1].strip().lower() if row[1] else ""
        existing.add((word, wtype))
    return existing

def get_verb_transitivity_types(word):
    """
    Returns a set of strings: {'v. t.', 'v. i.'} or just {'v.'}.
    """
    types = set()
    synsets = wn.synsets(word, pos=wn.VERB)

    if not synsets:
        return {'v.'}

    for synset in synsets:
        for frame_id in synset.frame_ids():
            # FIX: Use the imported constant directly
            frame_string = VERB_FRAME_STRINGS[frame_id]

            # Logic: If the frame expects an object, it's transitive
            if "something" in frame_string or "somebody" in frame_string:
                types.add("v. t.")
            else:
                types.add("v. i.")

    return types if types else {'v.'}

def main():
    # 1. Setup DB Copy
    conn = setup_new_database()
    if not conn:
        return

    # 2. Load Existing Data
    existing_entries = get_existing_entries(conn)
    print(f"Loaded {len(existing_entries)} existing entries from the new DB.")

    new_entries_batch = []
    session_added = set()

    print("Scanning WordNet (this may take a moment)...")

    for synset in wn.all_synsets():
        raw_pos = synset.pos()
        # Escape single quotes for SQL safety, though parameterized queries handle most of it
        definition = synset.definition()

        for lemma in synset.lemmas():
            word_clean = lemma.name().replace('_', ' ')
            word_lower = word_clean.lower()

            types_to_add = []

            if raw_pos == 'v':
                types_to_add = list(get_verb_transitivity_types(word_lower))
            else:
                mapped_type = POS_MAP.get(raw_pos)
                if mapped_type:
                    types_to_add = [mapped_type]

            for word_type in types_to_add:
                # Check DB and current batch for duplicates
                if (word_lower, word_type) in existing_entries:
                    continue
                if (word_lower, word_type) in session_added:
                    continue

                new_entries_batch.append((word_clean, word_type, definition))
                session_added.add((word_lower, word_type))

    # 3. Insert and Save
    if new_entries_batch:
        print(f"Found {len(new_entries_batch)} new entries. Inserting into {NEW_DB_PATH}...")
        cursor = conn.cursor()
        cursor.executemany("INSERT INTO entries (word, wordtype, definition) VALUES (?, ?, ?)", new_entries_batch)
        conn.commit()
        print("Success! Database updated.")
    else:
        print("No new words found.")

    conn.close()

if __name__ == "__main__":
    main()
