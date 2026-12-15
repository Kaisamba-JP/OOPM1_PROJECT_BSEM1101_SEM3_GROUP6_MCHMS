MATERNAL AND CHILD HEALTH MANAGEMENT SYSTEM (MCHMS)

A desktop application that can support or even replace paper maternal and child health records in Sierra Leone, built with Python object-oriented programming and PyQt6, and linked to a PostgreSQL database hosted on Supabase.

ABOUT THE PROJECT

Paper health books and cards can easily be lost, damaged or left at home. MCHMS keeps the records of mothers and children in one shared database, so that patients and health staff can work from the same information. It supports appointments, reminders, health records, vaccinations, referrals and emergencies.

PORTALS

Patient: python mchms_patient.py (appointments, reminders, health book, emergency)

Receptionist: python mchms_receptionist.py (accounts, appointments, arrival codes, emergencies)

Health Giver: python mchms_health_giver.py (appointments, patient records, referrals)

Administrator: python mchms_admin.py (approvals, accounts, reports, settings)

DATABASE

The Python classes and portals are connected to PostgreSQL through psycopg2. The database has 39 tables in six groups: core records, appointments and communication, maternal health, child health, vaccination, and security and system management. It also includes views, indexes, stored procedures, triggers and transactions.

The main files are mchms_models.py (domain classes), mchms_storage.py and the role storage files (operations), and mchms_postgres.py (database connection).

SETUP

Install Python 3, then run: pip install PyQt6 psycopg2-binary
Create a project on Supabase, or a local PostgreSQL database, and run PROJECT.sql on it.
Create a file called db_url.txt in the project folder containing one line: postgresql://USER:PASSWORD@HOST:****/DATABASE
Run any portal using the commands above.

Keep db_url.txt private and do not upload it to GitHub.

EXAMPLE USAGE

Input: A patient selects an appointment type, describes the issue and submits.

Output: The request is saved in the database and appears on the receptionist's Requests page.

Object demonstration: python mchms_models.py

Sample output: Refused: A Nurse cannot handle a Antenatal Check-up appointment.

OOP CONCEPTS

Classes and objects: Patient, HealthGiver, Receptionist, Admin, Child and Appointment.

Data structures: lists, dictionaries and tuples.

Encapsulation: private attributes, getters and setters.

Inheritance and polymorphism: the four user roles inherit from Person and override its methods.

Abstract classes: Person and DataStore.

DPG AND SDG ALIGNMENT

SDGs: 3 (good health), 5 (gender equality), 9 (innovation) and 16 (strong institutions).

Openness: Uses Python, PyQt6 and PostgreSQL, which are open source.

Privacy: Hashed passwords, role-based access, approval codes and audit logs.

Data: Can be exported from PostgreSQL as SQL or CSV.

Still needed: A privacy notice, consent process and further security testing.

FUTURE WORK

Web and mobile versions, offline use with cloud synchronisation, and two-way SMS.

LICENSE

MIT License