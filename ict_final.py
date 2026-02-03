import sqlite3
from cryptography.fernet import Fernet
from datetime import date  # For date handling, optional

# Step 1: Generate or load encryption key (in production, store securely in a file/env var)
# For demo, generate a new key each run (but in practice, use the same key for encrypt/decrypt)
key = Fernet.generate_key()
fernet = Fernet(key)
print("Encryption key (keep secret!):", key.decode())  # Print for demo; remove in production

# Encryption/Decryption functions
def encrypt_data(data, fernet):
    if data is None:
        return None
    return fernet.encrypt(data.encode()).decode()

def decrypt_data(encrypted_data, fernet):
    if encrypted_data is None:
        return None
    return fernet.decrypt(encrypted_data.encode()).decode()

# Step 2: Connect to database
conn = sqlite3.connect('biomed_study.db')
cur = conn.cursor()

# Step 3: Create tables
cur.execute('''
CREATE TABLE IF NOT EXISTS Patients (
    patient_id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    age INTEGER CHECK(age >= 18 AND age <= 90),
    gender TEXT CHECK(gender IN ('Male', 'Female', 'Other')),
    enrollment_date TEXT NOT NULL
)
''')

cur.execute('''
CREATE TABLE IF NOT EXISTS Clinical_Visits (
    visit_id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL,
    visit_date TEXT NOT NULL,
    systolic_bp INTEGER,
    diastolic_bp INTEGER,
    blood_glucose_mmol_L REAL,
    notes TEXT,
    FOREIGN KEY (patient_id) REFERENCES Patients(patient_id) ON DELETE CASCADE
)
''')

cur.execute('''
CREATE TABLE IF NOT EXISTS Samples (
    sample_id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL,
    collection_date TEXT NOT NULL,
    sample_type TEXT CHECK(sample_type IN ('Blood', 'Serum', 'Plasma', 'Urine')),
    storage_location TEXT,
    FOREIGN KEY (patient_id) REFERENCES Patients(patient_id) ON DELETE CASCADE
)
''')

# Commit table creation
conn.commit()

# Step 4: CRUD Operations

# Create: Insert 3 patients (encrypt full_name)
patients = [
    ('John Doe', 45, 'Male', '2026-01-01'),
    ('Jane Smith', 60, 'Female', '2026-01-15'),
    ('Alex Johnson', 30, 'Other', '2026-02-01')
]
for name, age, gender, date in patients:
    encrypted_name = encrypt_data(name, fernet)
    cur.execute("INSERT INTO Patients (full_name, age, gender, enrollment_date) VALUES (?, ?, ?, ?)",
                (encrypted_name, age, gender, date))

# Create: Insert 4 clinical visits (encrypt notes; distribute across patients)
visits = [
    (1, '2026-01-10', 130, 85, 5.5, 'Patient feeling well'),
    (1, '2026-02-10', 145, 90, 6.0, 'Slight headache reported'),
    (2, '2026-01-20', 120, 80, 4.8, None),
    (3, '2026-02-05', 150, 95, 7.2, 'High BP noted')
]
for patient_id, v_date, sys_bp, dia_bp, glucose, notes in visits:
    encrypted_notes = encrypt_data(notes, fernet)
    cur.execute("INSERT INTO Clinical_Visits (patient_id, visit_date, systolic_bp, diastolic_bp, blood_glucose_mmol_L, notes) VALUES (?, ?, ?, ?, ?, ?)",
                (patient_id, v_date, sys_bp, dia_bp, glucose, encrypted_notes))

# Create: Insert 5 samples (distribute across patients)
samples = [
    (1, '2026-01-10', 'Blood', 'Fridge A-03'),
    (1, '2026-02-10', 'Serum', 'Biobank Rack 5'),
    (2, '2026-01-20', 'Plasma', 'Fridge A-03'),
    (3, '2026-02-05', 'Urine', 'Biobank Rack 5'),
    (2, '2026-01-25', 'Blood', 'Fridge B-01')
]
for patient_id, c_date, s_type, location in samples:
    cur.execute("INSERT INTO Samples (patient_id, collection_date, sample_type, storage_location) VALUES (?, ?, ?, ?)",
                (patient_id, c_date, s_type, location))

conn.commit()

# Read: List all patients with age and enrollment date (decrypt full_name)
print("\nAll Patients:")
cur.execute("SELECT patient_id, full_name, age, enrollment_date FROM Patients")
for row in cur.fetchall():
    decrypted_name = decrypt_data(row[1], fernet)
    print(f"ID: {row[0]}, Name: {decrypted_name}, Age: {row[2]}, Enrollment: {row[3]}")

# Read: Show all visits for a specific patient (e.g., patient_id=1) using JOIN (decrypt name and notes)
print("\nVisits for Patient ID 1:")
cur.execute('''
SELECT p.full_name, v.visit_date, v.systolic_bp, v.diastolic_bp, v.blood_glucose_mmol_L, v.notes
FROM Clinical_Visits v JOIN Patients p ON v.patient_id = p.patient_id
WHERE v.patient_id = ?
''', (1,))
for row in cur.fetchall():
    decrypted_name = decrypt_data(row[0], fernet)
    decrypted_notes = decrypt_data(row[5], fernet)
    print(f"Name: {decrypted_name}, Date: {row[1]}, Sys BP: {row[2]}, Dia BP: {row[3]}, Glucose: {row[4]}, Notes: {decrypted_notes}")

# Read: Find patients with systolic BP > 140 in any visit (using JOIN, decrypt name)
print("\nPatients with Systolic BP > 140:")
cur.execute('''
SELECT DISTINCT p.patient_id, p.full_name
FROM Patients p JOIN Clinical_Visits v ON p.patient_id = v.patient_id
WHERE v.systolic_bp > 140
''')
for row in cur.fetchall():
    decrypted_name = decrypt_data(row[1], fernet)
    print(f"ID: {row[0]}, Name: {decrypted_name}")

# Update: Change storage location of one sample (e.g., sample_id=1)
cur.execute("UPDATE Samples SET storage_location = ? WHERE sample_id = ?", ('New Fridge C-02', 1))
conn.commit()
print("\nUpdated sample storage location.")

# Delete: Remove one patient (e.g., patient_id=3; cascading deletes visits/samples)
cur.execute("DELETE FROM Patients WHERE patient_id = ?", (3,))
conn.commit()
print("\nDeleted patient ID 3 (cascading delete applied).")

# Step 5: Print results of two SELECT queries (one simple, one with JOIN)
# Simple: Patients list (already printed above)
# With JOIN: Visits for patient (already printed above)

# Close connection
conn.close()