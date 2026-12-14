PROJECT 

--SECTION 1 STARTING
--CODE TO CREATE DATABASE  
create database maternal_child_health_management_system;


--CODE TO CREATE ENCRYPTION 
-- Needed for crypt() / gen_salt() (password hashing in the sample data)
CREATE EXTENSION IF NOT EXISTS pgcrypto;



--SECTION 2 TABLE

-- PART 1: CORE (7 tables)

-- TABLE 1: FACILITY
-- Clinics, health centers and hospitals. Used for appointment locations and referral
-- destinations. Rows with accepts_referrals = TRUE fill the referral dropdown
-- (Choithram, 34 Military, Connaught, Lumley Government).
CREATE TABLE facility (
    facility_id       SERIAL PRIMARY KEY,
    facility_name     VARCHAR(150) NOT NULL UNIQUE,
    facility_type     VARCHAR(50)  NOT NULL,
    district          VARCHAR(100),
    chiefdom          VARCHAR(100),
    town              VARCHAR(100),
    address           TEXT,
    phone_number      VARCHAR(20),
    email             VARCHAR(150),
    accepts_referrals BOOLEAN   NOT NULL DEFAULT FALSE,
    is_active         BOOLEAN   NOT NULL DEFAULT TRUE,
    created_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- TABLE 2: PROVIDER_TYPE
-- Care giver types: Doctor, Midwife, Nurse, Paediatrician, Community Health Worker
CREATE TABLE provider_type (
    provider_type_id SERIAL PRIMARY KEY,
    type_name        VARCHAR(100) NOT NULL UNIQUE,
    description      TEXT,
    is_active        BOOLEAN NOT NULL DEFAULT TRUE
);


-- TABLE 3: CONTACT_PERSON (next of kin / emergency contact)
-- Required for EVERY user (admin, receptionist, care giver, patient) at registration.
-- Created before user_account because user_account points to it.
-- Stores date of birth (optional), not age. Age is calculated when needed.
CREATE TABLE contact_person (
    contact_person_id  SERIAL PRIMARY KEY,
    full_name          VARCHAR(150) NOT NULL,
    relationship       VARCHAR(50)  NOT NULL,
    date_of_birth      DATE CHECK (date_of_birth IS NULL OR date_of_birth <= CURRENT_DATE),
    phone_number       VARCHAR(20)  NOT NULL,
    occupation         VARCHAR(100),
    educational_status VARCHAR(100),
    address            TEXT,
    created_at         TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- TABLE 4: USER_ACCOUNT
-- One row for every person who can log in: admin, caregiver (Health Giver),
-- receptionist, patient. This is the ONLY place names, gender, date of birth,
-- marital status, address, phone and email are stored (the patient table does not repeat them).
-- username holds the generated ID (MCH-000001, HGV-000001, REC-000001, ADM-000001).
CREATE TABLE user_account (
    user_id            SERIAL PRIMARY KEY,
    facility_id        INT REFERENCES facility(facility_id),
    provider_type_id   INT REFERENCES provider_type(provider_type_id),
    contact_person_id  INT NOT NULL REFERENCES contact_person(contact_person_id),  -- required for every user

    username           VARCHAR(20)  NOT NULL UNIQUE,
    password_hash      TEXT         NOT NULL,
    role               VARCHAR(20)  NOT NULL
        CHECK (role IN ('admin','caregiver','receptionist','patient')),

    first_name         VARCHAR(100) NOT NULL,
    last_name          VARCHAR(100) NOT NULL,
    date_of_birth      DATE         NOT NULL,
    gender             VARCHAR(10)  NOT NULL CHECK (gender IN ('Male','Female')),
    marital_status     VARCHAR(20)  CHECK (marital_status IN ('Single','Married','Divorced','Widowed')),
    address            TEXT,
    phone_number       VARCHAR(20)  UNIQUE,      -- optional, but unique when present
    email              VARCHAR(150) UNIQUE,      -- optional, but unique when present

    licence_number     VARCHAR(50),              -- care givers only
    default_room       VARCHAR(50),              -- e.g. Room 2, Theater 2
    on_duty            BOOLEAN NOT NULL DEFAULT FALSE,
    portal_code_hash   TEXT,                     -- admin 4-digit portal code (hashed)

    account_status     VARCHAR(20)  NOT NULL DEFAULT 'pending'
        CHECK (account_status IN ('pending','active','declined','suspended','deactivated')),
    failed_attempts    INT NOT NULL DEFAULT 0 CHECK (failed_attempts >= 0),
    locked_until       TIMESTAMP,                -- temporary lock after too many wrong attempts

    blocked_reason     TEXT,
    blocked_date       TIMESTAMP,
    blocked_by         INT REFERENCES user_account(user_id),

    created_by         INT REFERENCES user_account(user_id),   -- NULL = signed up on their own
    last_login         TIMESTAMP,
    created_at         TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_username_matches_role CHECK (
           (role = 'patient'      AND username ~ '^MCH-[0-9]{6}$')
        OR (role = 'caregiver'    AND username ~ '^HGV-[0-9]{6}$')
        OR (role = 'receptionist' AND username ~ '^REC-[0-9]{6}$')
        OR (role = 'admin'        AND username ~ '^ADM-[0-9]{6}$')
    ),
    CONSTRAINT chk_dob_not_future CHECK (date_of_birth <= CURRENT_DATE),
    CONSTRAINT chk_patient_address CHECK (role <> 'patient' OR address IS NOT NULL),
    CONSTRAINT chk_caregiver_fields CHECK (
        (role = 'caregiver' AND provider_type_id IS NOT NULL AND licence_number IS NOT NULL)
        OR (role <> 'caregiver' AND provider_type_id IS NULL AND licence_number IS NULL)
    ),
    CONSTRAINT chk_admin_portal_code CHECK (
        (role = 'admin' AND portal_code_hash IS NOT NULL)
        OR (role <> 'admin' AND portal_code_hash IS NULL)
    ),
    CONSTRAINT chk_on_duty_staff_only CHECK (on_duty = FALSE OR role = 'caregiver'),
    CONSTRAINT chk_blocked_details CHECK (
        account_status NOT IN ('suspended','deactivated')
        OR (blocked_reason IS NOT NULL AND blocked_date IS NOT NULL)
    )
);


-- TABLE 5: PATIENT (the mother)
-- Only patient-specific details live here. Name, gender, date of birth, marital status,
-- phone, address and the contact person are read from user_account through user_id.
CREATE TABLE patient (
    patient_id         SERIAL PRIMARY KEY,
    user_id            INT NOT NULL UNIQUE REFERENCES user_account(user_id),
    created_by         INT REFERENCES user_account(user_id),   -- receptionist, or NULL if self sign-up

    religion           VARCHAR(100),
    educational_status VARCHAR(100),
    occupation         VARCHAR(100),

    -- Location information
    district           VARCHAR(100),
    chiefdom           VARCHAR(100),
    town               VARCHAR(100),

    -- Sign-up questions. These are notes, not medical facts.
    children_declared  INT NOT NULL DEFAULT 0 CHECK (children_declared >= 0),
    pregnancy_answer   VARCHAR(10) NOT NULL DEFAULT 'No'
        CHECK (pregnancy_answer IN ('Yes','No','Not sure')),

    registration_date  DATE NOT NULL DEFAULT CURRENT_DATE,
    is_active          BOOLEAN NOT NULL DEFAULT TRUE
);


-- TABLE 6: CHILD
-- Stores date of birth only. Age is never stored; it is calculated when needed.
CREATE TABLE child (
    child_id                 SERIAL PRIMARY KEY,
    patient_id               INT NOT NULL REFERENCES patient(patient_id),
    registration_number      VARCHAR(100) NOT NULL UNIQUE,
    child_name               VARCHAR(150) NOT NULL,
    sex                      VARCHAR(10)  NOT NULL CHECK (sex IN ('Male','Female')),
    date_of_birth            DATE NOT NULL CHECK (date_of_birth <= CURRENT_DATE),
    birth_certificate_number VARCHAR(100),
    place_of_birth           VARCHAR(150),
    district                 VARCHAR(100),
    chiefdom                 VARCHAR(100),
    town                     VARCHAR(100),
    date_first_seen          DATE,
    is_active                BOOLEAN NOT NULL DEFAULT TRUE,
    created_at               TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- TABLE 7: HEALTH_CARD (maternal card or child card)
-- Tracks whether each card is active, lost or replaced.
CREATE TABLE health_card (
    health_card_id     SERIAL PRIMARY KEY,
    card_number        VARCHAR(100) NOT NULL UNIQUE,
    card_type          VARCHAR(20)  NOT NULL CHECK (card_type IN ('maternal','child')),
    patient_id         INT REFERENCES patient(patient_id),
    child_id           INT REFERENCES child(child_id),
    issue_date         DATE NOT NULL DEFAULT CURRENT_DATE,
    card_status        VARCHAR(20) NOT NULL DEFAULT 'active'
        CHECK (card_status IN ('active','lost','replaced')),
    replacement_reason TEXT,
    CONSTRAINT chk_card_owner CHECK (
        (card_type = 'maternal' AND patient_id IS NOT NULL AND child_id IS NULL)
        OR
        (card_type = 'child'    AND patient_id IS NULL     AND child_id IS NOT NULL)
    ),
    CONSTRAINT chk_card_reason CHECK (
        card_status = 'active' OR replacement_reason IS NOT NULL
    )
);



-- SECTION 2: APPOINTMENTS AND COMMUNICATION (7 tables)


-- TABLE 8: APPOINTMENT_TYPE
-- Antenatal Check-up, Postnatal Check-up, Consultation, Treatment, Vaccination,
-- Delivery, Growth Monitoring, Family Planning, Emergency.
-- applies_lateness_rules = FALSE for Delivery and Emergency (never "late" or "missed")
CREATE TABLE appointment_type (
    appointment_type_id    SERIAL PRIMARY KEY,
    type_name              VARCHAR(100) NOT NULL UNIQUE,
    description            TEXT,
    applies_lateness_rules BOOLEAN NOT NULL DEFAULT TRUE,
    is_active              BOOLEAN NOT NULL DEFAULT TRUE
);


-- TABLE 9: APPOINTMENT_TYPE_PROVIDER
-- Which care giver types handle which appointment type
-- (this is how the receptionist only sees the right care givers).
-- Example: Vaccination -> Nurse, Delivery -> Midwife.
CREATE TABLE appointment_type_provider (
    appointment_type_id INT NOT NULL REFERENCES appointment_type(appointment_type_id),
    provider_type_id    INT NOT NULL REFERENCES provider_type(provider_type_id),
    PRIMARY KEY (appointment_type_id, provider_type_id)
);


-- TABLE 10: APPOINTMENT
-- Starts as a patient's booking request (Requested) and becomes a real
-- appointment when the receptionist assigns a care giver, date and room.
-- An appointment belongs to the mother (patient_id) OR to one of her children (child_id).
CREATE TABLE appointment (
    appointment_id        SERIAL PRIMARY KEY,

    patient_id            INT REFERENCES patient(patient_id),
    child_id              INT REFERENCES child(child_id),
    caregiver_id          INT REFERENCES user_account(user_id),
    facility_id           INT REFERENCES facility(facility_id),
    appointment_type_id   INT NOT NULL REFERENCES appointment_type(appointment_type_id),

    appointment_date      TIMESTAMP,                 -- NULL until the receptionist schedules it
    room                  VARCHAR(50),
    appointment_status    VARCHAR(30) NOT NULL DEFAULT 'Requested'
        CHECK (appointment_status IN (
            'Requested','Declined','Scheduled','Completed','Cancelled','Missed',
            'Rescheduled','Referred','Awaiting Reassignment','Reassigned')),

    urgency               VARCHAR(20) NOT NULL DEFAULT 'Routine'
        CHECK (urgency IN ('Routine','Soon','Urgent')),
    issue_description     TEXT,
    is_emergency          BOOLEAN NOT NULL DEFAULT FALSE,
    assigned_by           INT REFERENCES user_account(user_id),   -- receptionist who approved the request

    -- Arrival (by 4-digit code, or confirmed by the receptionist as a fallback)
    patient_arrived_at        TIMESTAMP,
    patient_arrival_method    VARCHAR(20) CHECK (patient_arrival_method IN ('code','receptionist')),
    patient_confirmed_by      INT REFERENCES user_account(user_id),
    provider_arrived_at       TIMESTAMP,
    provider_arrival_method   VARCHAR(20) CHECK (provider_arrival_method IN ('code','receptionist')),
    provider_confirmed_by     INT REFERENCES user_account(user_id),
    consultation_ended_at     TIMESTAMP,

    -- Cancellation
    cancelled_by          INT REFERENCES user_account(user_id),
    cancel_reason         TEXT,
    cancelled_at          TIMESTAMP,

    rescheduled_from      INT REFERENCES appointment(appointment_id),
    notes                 TEXT,
    created_at            TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    -- An appointment belongs to the mother OR to one of her children
    CONSTRAINT chk_appt_one_owner CHECK (
        (patient_id IS NOT NULL AND child_id IS NULL)
        OR (patient_id IS NULL AND child_id IS NOT NULL)
    ),
    -- A request has no date yet; everything else does
    CONSTRAINT chk_appt_has_date CHECK (
        appointment_status IN ('Requested','Declined','Cancelled') OR appointment_date IS NOT NULL
    ),
    -- Once scheduled, a care giver must be assigned
    -- (except while the appointment is waiting to be reassigned)
    CONSTRAINT chk_appt_has_caregiver CHECK (
        appointment_status IN ('Requested','Declined','Cancelled','Awaiting Reassignment')
        OR caregiver_id IS NOT NULL
    ),
    -- An emergency is always urgent
    CONSTRAINT chk_emergency_urgent CHECK (is_emergency = FALSE OR urgency = 'Urgent'),
    -- Arrival time and method always come together
    CONSTRAINT chk_patient_arrival_pair CHECK (
        (patient_arrived_at IS NULL) = (patient_arrival_method IS NULL)
    ),
    CONSTRAINT chk_provider_arrival_pair CHECK (
        (provider_arrived_at IS NULL) = (provider_arrival_method IS NULL)
    ),
    -- Arrival confirmed by the receptionist must record which receptionist
    CONSTRAINT chk_patient_confirmed CHECK (
        patient_arrival_method IS DISTINCT FROM 'receptionist' OR patient_confirmed_by IS NOT NULL
    ),
    CONSTRAINT chk_provider_confirmed CHECK (
        provider_arrival_method IS DISTINCT FROM 'receptionist' OR provider_confirmed_by IS NOT NULL
    ),
    -- End consultation is only possible when both people have arrived
    CONSTRAINT chk_end_needs_both CHECK (
        consultation_ended_at IS NULL
        OR (patient_arrived_at IS NOT NULL AND provider_arrived_at IS NOT NULL)
    ),
    -- A cancellation always records who, when and why
    CONSTRAINT chk_cancel_details CHECK (
        appointment_status <> 'Cancelled'
        OR (cancelled_by IS NOT NULL AND cancelled_at IS NOT NULL AND cancel_reason IS NOT NULL)
    )
);


-- TABLE 11: APPOINTMENT_CHANGE
-- Reassign (admin asks, or a care giver cancels, or an emergency) and
-- Reschedule (a care giver requests). The receptionist completes them.
CREATE TABLE appointment_change (
    change_id          SERIAL PRIMARY KEY,
    appointment_id     INT NOT NULL REFERENCES appointment(appointment_id),
    change_type        VARCHAR(20) NOT NULL CHECK (change_type IN ('Reassign','Reschedule')),
    source             VARCHAR(30) NOT NULL
        CHECK (source IN ('Admin','Caregiver Cancelled','Caregiver Request','Emergency')),
    requested_by       INT NOT NULL REFERENCES user_account(user_id),
    handled_by         INT REFERENCES user_account(user_id),
    from_caregiver_id  INT REFERENCES user_account(user_id),
    to_caregiver_id    INT REFERENCES user_account(user_id),
    proposed_date      TIMESTAMP,            -- the care giver's preferred new time (optional)
    new_date           TIMESTAMP,            -- the time the receptionist chose
    new_appointment_id INT REFERENCES appointment(appointment_id),
    reason             TEXT,
    change_status      VARCHAR(20) NOT NULL DEFAULT 'Pending'
        CHECK (change_status IN ('Pending','Completed','Declined')),
    created_at         TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    handled_at         TIMESTAMP,
    CONSTRAINT chk_change_completed CHECK (
        change_status <> 'Completed' OR (handled_by IS NOT NULL AND handled_at IS NOT NULL)
    ),
    -- A completed reassignment names the new care giver; a completed reschedule has the new date
    CONSTRAINT chk_change_result CHECK (
        change_status <> 'Completed'
        OR (change_type = 'Reassign'   AND to_caregiver_id IS NOT NULL)
        OR (change_type = 'Reschedule' AND new_date IS NOT NULL)
    ),
    CONSTRAINT chk_change_different_caregiver CHECK (
        from_caregiver_id IS NULL OR to_caregiver_id IS NULL OR from_caregiver_id <> to_caregiver_id
    )
);


-- TABLE 12: ARRIVAL_CODE
-- A patient or care giver requests a 4-digit code, the receptionist
-- generates it, and entering it records the arrival.
-- Tracks generated codes, used codes and failed attempts.
CREATE TABLE arrival_code (
    arrival_code_id  SERIAL PRIMARY KEY,
    appointment_id   INT NOT NULL REFERENCES appointment(appointment_id),
    for_role         VARCHAR(10) NOT NULL CHECK (for_role IN ('patient','caregiver')),
    requested_by     INT NOT NULL REFERENCES user_account(user_id),
    generated_by     INT REFERENCES user_account(user_id),
    code             VARCHAR(4) CHECK (code ~ '^[0-9]{4}$'),
    code_status      VARCHAR(20) NOT NULL DEFAULT 'Requested'
        CHECK (code_status IN ('Requested','Generated','Used','Expired')),
    failed_attempts  INT NOT NULL DEFAULT 0 CHECK (failed_attempts BETWEEN 0 AND 4),
    created_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    generated_at     TIMESTAMP,
    used_at          TIMESTAMP,
    CONSTRAINT chk_arrival_code_present CHECK (
        code_status IN ('Requested','Expired') OR code IS NOT NULL
    ),
    CONSTRAINT chk_arrival_code_generated CHECK (
        code_status = 'Requested' OR code IS NULL OR (generated_by IS NOT NULL AND generated_at IS NOT NULL)
    ),
    CONSTRAINT chk_arrival_code_used CHECK (
        (code_status = 'Used') = (used_at IS NOT NULL)
    )
);


-- TABLE 13: REMINDER
-- Stores only reminders that were SENT (manual ones, and event notices such as
-- "appointment rescheduled"). The timed reminders (1 week, 1 day, 6 hours,
-- 1 hour, starting now, 10/30/45/60 minutes late) are worked out by the app.
CREATE TABLE reminder (
    reminder_id       SERIAL PRIMARY KEY,
    recipient_user_id INT NOT NULL REFERENCES user_account(user_id),
    appointment_id    INT REFERENCES appointment(appointment_id),
    sent_by           INT REFERENCES user_account(user_id),    -- NULL = sent by the system
    reminder_type     VARCHAR(30) NOT NULL
        CHECK (reminder_type IN (
            'Upcoming','Late','Starting Now','Assigned','Rescheduled','Cancelled',
            'Provider Unavailable','Reassigned','Emergency Call','Referral','General')),
    reminder_message  TEXT NOT NULL,
    channel           VARCHAR(20) NOT NULL DEFAULT 'in_app' CHECK (channel IN ('in_app','sms')),
    sent_status       VARCHAR(20) NOT NULL DEFAULT 'Sent'
        CHECK (sent_status IN ('Pending','Sent','Failed')),
    is_read           BOOLEAN NOT NULL DEFAULT FALSE,
    read_at           TIMESTAMP,
    reminder_date     TIMESTAMP,
    created_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_read_time CHECK (is_read = TRUE OR read_at IS NULL)
);


-- TABLE 14: USER_MESSAGE (internal messages between users)
CREATE TABLE user_message (
    message_id   SERIAL PRIMARY KEY,
    sender_id    INT NOT NULL REFERENCES user_account(user_id),
    receiver_id  INT NOT NULL REFERENCES user_account(user_id),
    subject      VARCHAR(200),
    message_body TEXT NOT NULL,
    is_read      BOOLEAN NOT NULL DEFAULT FALSE,
    sent_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_message_not_self CHECK (sender_id <> receiver_id)
);


-- PART 3: MATERNAL HEALTH BOOK (10 tables)
-- The ANTENATAL and POSTNATAL parts of the book.

-- TABLE 15: PREGNANCY (current and past pregnancies recorded at this clinic)
-- Gestational age is NOT stored. It is calculated from estimated_delivery_date.
CREATE TABLE pregnancy (
    pregnancy_id            SERIAL PRIMARY KEY,
    patient_id              INT NOT NULL REFERENCES patient(patient_id),
    pregnancy_number        INT NOT NULL CHECK (pregnancy_number > 0),
    first_visit_date        DATE,
    estimated_delivery_date DATE,
    pregnancy_status        VARCHAR(20) NOT NULL DEFAULT 'active'
        CHECK (pregnancy_status IN ('active','delivered','terminated')),
    birth_preparedness_plan TEXT,
    blood_donor_name        VARCHAR(150),
    blood_donor_phone       VARCHAR(20),
    remarks                 TEXT,
    created_at              TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_pregnancy_number UNIQUE (patient_id, pregnancy_number),
    CONSTRAINT chk_edd_after_first_visit CHECK (
        first_visit_date IS NULL OR estimated_delivery_date IS NULL
        OR estimated_delivery_date >= first_visit_date
    )
);


-- TABLE 16: PREGNANCY_HISTORY (earlier pregnancies: includes miscarriages and stillbirths)
-- These never appear in the child list. They only appear in the book.
-- gestational_age_weeks is kept here because an old pregnancy has no estimated delivery date to calculate from.
CREATE TABLE pregnancy_history (
    history_id             SERIAL PRIMARY KEY,
    patient_id             INT NOT NULL REFERENCES patient(patient_id),
    pregnancy_number       INT NOT NULL CHECK (pregnancy_number > 0),
    pregnancy_year         INT CHECK (pregnancy_year BETWEEN 1950 AND 2100),
    pregnancy_outcome      VARCHAR(50) NOT NULL
        CHECK (pregnancy_outcome IN ('Live Birth','Miscarriage','Stillbirth','Other')),
    delivery_type          VARCHAR(50),
    baby_weight            DECIMAL(4,2) CHECK (baby_weight IS NULL OR baby_weight BETWEEN 0 AND 9),
    gestational_age_weeks  INT CHECK (gestational_age_weeks IS NULL OR gestational_age_weeks BETWEEN 0 AND 45),
    preterm_birth          BOOLEAN NOT NULL DEFAULT FALSE,
    retained_placenta      BOOLEAN NOT NULL DEFAULT FALSE,
    pre_eclampsia          BOOLEAN NOT NULL DEFAULT FALSE,
    antepartum_haemorrhage BOOLEAN NOT NULL DEFAULT FALSE,
    postpartum_haemorrhage BOOLEAN NOT NULL DEFAULT FALSE,
    other_complications    TEXT,
    created_at             TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_pregnancy_history_number UNIQUE (patient_id, pregnancy_number)
);


-- TABLE 17: MEDICAL_HISTORY (one record per mother)
CREATE TABLE medical_history (
    medical_history_id       SERIAL PRIMARY KEY,
    patient_id               INT NOT NULL UNIQUE REFERENCES patient(patient_id),
    diabetes                 BOOLEAN NOT NULL DEFAULT FALSE,
    diabetes_type            VARCHAR(50),
    sickle_cell              BOOLEAN NOT NULL DEFAULT FALSE,
    cardiac_disease          BOOLEAN NOT NULL DEFAULT FALSE,
    blood_transfusion        BOOLEAN NOT NULL DEFAULT FALSE,
    blood_transfusion_reason TEXT,
    previous_surgery         BOOLEAN NOT NULL DEFAULT FALSE,
    surgery_details          TEXT,
    other_medical_conditions TEXT,
    regular_medication       BOOLEAN NOT NULL DEFAULT FALSE,
    medication_details       TEXT,
    created_at               TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_diabetes_type CHECK (diabetes = TRUE OR diabetes_type IS NULL),
    CONSTRAINT chk_transfusion_reason CHECK (blood_transfusion = TRUE OR blood_transfusion_reason IS NULL),
    CONSTRAINT chk_surgery_details CHECK (previous_surgery = TRUE OR surgery_details IS NULL),
    CONSTRAINT chk_medication_details CHECK (regular_medication = TRUE OR medication_details IS NULL)
);


-- TABLE 18: ANC_VISIT (antenatal visits)
-- Gestational age is NOT stored. It is calculated from the pregnancy's estimated
-- delivery date and visit_date.
CREATE TABLE anc_visit (
    anc_visit_id      SERIAL PRIMARY KEY,
    pregnancy_id      INT NOT NULL REFERENCES pregnancy(pregnancy_id),
    visit_number      INT NOT NULL CHECK (visit_number > 0),
    visit_date        DATE NOT NULL,
    weight_kg         DECIMAL(5,2) CHECK (weight_kg IS NULL OR weight_kg > 0),
    blood_pressure    VARCHAR(20),
    pulse_rate        INT CHECK (pulse_rate IS NULL OR pulse_rate BETWEEN 30 AND 220),
    temperature       DECIMAL(4,1) CHECK (temperature IS NULL OR temperature BETWEEN 30 AND 45),
    foetal_heart_rate INT CHECK (foetal_heart_rate IS NULL OR foetal_heart_rate BETWEEN 60 AND 220),
    fundal_height_cm  DECIMAL(5,2) CHECK (fundal_height_cm IS NULL OR fundal_height_cm > 0),
    urine_protein     VARCHAR(30),
    urine_sugar       VARCHAR(30),
    remarks           TEXT,
    caregiver_id      INT REFERENCES user_account(user_id),
    CONSTRAINT uq_anc_visit_number UNIQUE (pregnancy_id, visit_number)
);


-- TABLE 19: PREVENTIVE_SERVICE (iron/folic acid, tetanus toxoid, IPT, other services)
CREATE TABLE preventive_service (
    preventive_service_id SERIAL PRIMARY KEY,
    pregnancy_id          INT NOT NULL REFERENCES pregnancy(pregnancy_id),
    service_name          VARCHAR(150) NOT NULL,
    service_date          DATE NOT NULL,
    dose_number           INT CHECK (dose_number IS NULL OR dose_number > 0),
    remarks               TEXT,
    caregiver_id          INT REFERENCES user_account(user_id)
);


-- TABLE 20: DELIVERY (one per pregnancy)
-- Gestational age is NOT stored. It is calculated from the pregnancy's estimated
-- delivery date and delivery_date.
CREATE TABLE delivery (
    delivery_id              SERIAL PRIMARY KEY,
    pregnancy_id             INT NOT NULL UNIQUE REFERENCES pregnancy(pregnancy_id),
    facility_id              INT REFERENCES facility(facility_id),
    delivery_date            TIMESTAMP NOT NULL,
    place_of_delivery        VARCHAR(150),
    duration_of_labour_hours DECIMAL(5,2) CHECK (duration_of_labour_hours IS NULL OR duration_of_labour_hours >= 0),
    type_of_delivery         VARCHAR(50),
    number_of_babies         INT NOT NULL DEFAULT 1 CHECK (number_of_babies BETWEEN 1 AND 5),
    baby_sex                 VARCHAR(10) CHECK (baby_sex IN ('Male','Female')),
    postpartum_haemorrhage   BOOLEAN NOT NULL DEFAULT FALSE,
    retained_placenta        BOOLEAN NOT NULL DEFAULT FALSE,
    perineal_tear            BOOLEAN NOT NULL DEFAULT FALSE,
    infection                BOOLEAN NOT NULL DEFAULT FALSE,
    other_complications      TEXT,
    caregiver_id             INT REFERENCES user_account(user_id),
    remarks                  TEXT,
    CONSTRAINT chk_baby_sex_single CHECK (number_of_babies = 1 OR baby_sex IS NULL)
);


-- TABLE 21: POSTNATAL_VISIT_MOTHER (the mother's visits after the birth)
CREATE TABLE postnatal_visit_mother (
    mother_pnc_id               SERIAL PRIMARY KEY,
    pregnancy_id                INT NOT NULL REFERENCES pregnancy(pregnancy_id),
    visit_number                INT NOT NULL CHECK (visit_number > 0),
    visit_date                  DATE NOT NULL,
    weight_kg                   DECIMAL(5,2) CHECK (weight_kg IS NULL OR weight_kg > 0),
    blood_pressure              VARCHAR(20),
    pulse_rate                  INT CHECK (pulse_rate IS NULL OR pulse_rate BETWEEN 30 AND 220),
    urine_protein               VARCHAR(30),
    urine_sugar                 VARCHAR(30),
    lochia_status               VARCHAR(100),
    uterus_status               VARCHAR(100),
    breast_condition            VARCHAR(100),
    iron_folic_acid_given       BOOLEAN NOT NULL DEFAULT FALSE,
    family_planning_counselling BOOLEAN NOT NULL DEFAULT FALSE,
    family_planning_method      VARCHAR(100),
    remarks                     TEXT,
    caregiver_id                INT REFERENCES user_account(user_id),
    CONSTRAINT uq_mother_pnc_number UNIQUE (pregnancy_id, visit_number),
    CONSTRAINT chk_fp_method CHECK (family_planning_counselling = TRUE OR family_planning_method IS NULL)
);


-- TABLE 22: TREATMENT_RECORD (illness visits for a mother or a child)
-- Signs, symptoms, diagnosis and treatment given.
CREATE TABLE treatment_record (
    treatment_id       SERIAL PRIMARY KEY,
    patient_id         INT REFERENCES patient(patient_id),
    child_id           INT REFERENCES child(child_id),
    facility_id        INT REFERENCES facility(facility_id),
    caregiver_id       INT REFERENCES user_account(user_id),
    treatment_date     DATE NOT NULL,
    signs_and_symptoms TEXT,
    blood_pressure     VARCHAR(20),
    pulse_rate         INT CHECK (pulse_rate IS NULL OR pulse_rate BETWEEN 30 AND 220),
    respiration_rate   INT CHECK (respiration_rate IS NULL OR respiration_rate BETWEEN 5 AND 80),
    temperature        DECIMAL(4,1) CHECK (temperature IS NULL OR temperature BETWEEN 30 AND 45),
    dehydration_status VARCHAR(50),
    diagnosis          TEXT,
    treatment_given    TEXT,
    remarks            TEXT,
    CONSTRAINT chk_treatment_one_owner CHECK (
        (patient_id IS NOT NULL AND child_id IS NULL)
        OR (patient_id IS NULL AND child_id IS NOT NULL)
    )
);


-- TABLE 23: REFERRAL (an emergency or a routine visit can end in a referral)
-- appointment_id links an emergency case to its referral.
-- referred_to_facility must be a facility with accepts_referrals = TRUE
-- (the app dropdown only offers those; a trigger can enforce it in the database).
CREATE TABLE referral (
    referral_id          SERIAL PRIMARY KEY,
    appointment_id       INT REFERENCES appointment(appointment_id),
    patient_id           INT REFERENCES patient(patient_id),
    child_id             INT REFERENCES child(child_id),
    referred_by_facility INT REFERENCES facility(facility_id),
    referred_to_facility INT NOT NULL REFERENCES facility(facility_id),
    caregiver_id         INT REFERENCES user_account(user_id),
    referral_date        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    urgency_level        VARCHAR(20) NOT NULL DEFAULT 'Normal'
        CHECK (urgency_level IN ('Normal','Urgent','Emergency')),
    referral_reason      TEXT NOT NULL,
    referral_status      VARCHAR(20) NOT NULL DEFAULT 'Pending'
        CHECK (referral_status IN ('Pending','Accepted','Completed','Cancelled')),
    feedback_notes       TEXT,
    CONSTRAINT chk_referral_one_owner CHECK (
        (patient_id IS NOT NULL AND child_id IS NULL)
        OR (patient_id IS NULL AND child_id IS NOT NULL)
    ),
    CONSTRAINT chk_referral_different_facility CHECK (
        referred_by_facility IS NULL OR referred_by_facility <> referred_to_facility
    )
);


-- TABLE 24: NEWBORN_ASSESSMENT
-- Birth weight, APGAR scores, abnormalities, vitamin K and cord care.
CREATE TABLE newborn_assessment (
    newborn_assessment_id     SERIAL PRIMARY KEY,
    child_id                  INT NOT NULL UNIQUE REFERENCES child(child_id),
    delivery_id               INT NOT NULL REFERENCES delivery(delivery_id),
    birth_weight              DECIMAL(4,2) CHECK (birth_weight IS NULL OR birth_weight BETWEEN 0.3 AND 9),
    birth_length_cm           DECIMAL(5,2) CHECK (birth_length_cm IS NULL OR birth_length_cm > 0),
    head_circumference_cm     DECIMAL(5,2) CHECK (head_circumference_cm IS NULL OR head_circumference_cm > 0),
    apgar_score_1min          INT CHECK (apgar_score_1min IS NULL OR apgar_score_1min BETWEEN 0 AND 10),
    apgar_score_5min          INT CHECK (apgar_score_5min IS NULL OR apgar_score_5min BETWEEN 0 AND 10),
    congenital_abnormality    BOOLEAN NOT NULL DEFAULT FALSE,
    abnormality_details       TEXT,
    vitamin_k_given           BOOLEAN NOT NULL DEFAULT FALSE,
    eye_care_given            BOOLEAN NOT NULL DEFAULT FALSE,
    cord_care_given           BOOLEAN NOT NULL DEFAULT FALSE,
    skin_to_skin_care         BOOLEAN NOT NULL DEFAULT FALSE,
    discharge_date            DATE,
    breastfeeding_established BOOLEAN NOT NULL DEFAULT FALSE,
    remarks                   TEXT,
    CONSTRAINT chk_abnormality_details CHECK (congenital_abnormality = TRUE OR abnormality_details IS NULL)
);


-- PART 4: CHILD HEALTH BOOK (5 tables)
-- The child pages of the book. Age is never stored; it is calculated from the child's date of birth.

-- TABLE 25: CHILD_RISK_FLAG
CREATE TABLE child_risk_flag (
    risk_flag_id                     SERIAL PRIMARY KEY,
    child_id                         INT NOT NULL UNIQUE REFERENCES child(child_id),
    low_birth_weight                 BOOLEAN NOT NULL DEFAULT FALSE,
    birth_interval_less_than_2_years BOOLEAN NOT NULL DEFAULT FALSE,
    multiple_birth                   BOOLEAN NOT NULL DEFAULT FALSE,
    teen_parent                      BOOLEAN NOT NULL DEFAULT FALSE,
    single_parent                    BOOLEAN NOT NULL DEFAULT FALSE,
    malnourished_sibling             BOOLEAN NOT NULL DEFAULT FALSE,
    maternal_death                   BOOLEAN NOT NULL DEFAULT FALSE,
    sibling_death                    BOOLEAN NOT NULL DEFAULT FALSE,
    other_risk_factor                TEXT,
    created_at                       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- TABLE 26: HIV_EXPOSED_FOLLOWUP (sensitive: care givers only)
-- PCR tests, HIV follow-up and ART referrals.
CREATE TABLE hiv_exposed_followup (
    followup_id                 SERIAL PRIMARY KEY,
    child_id                    INT NOT NULL UNIQUE REFERENCES child(child_id),
    pcr_test_date               DATE,
    pcr_result                  VARCHAR(50),
    rapid_test_9_months_date    DATE,
    rapid_test_9_months_result  VARCHAR(50),
    rapid_test_18_months_date   DATE,
    rapid_test_18_months_result VARCHAR(50),
    cotrimoxazole_given         BOOLEAN NOT NULL DEFAULT FALSE,
    art_referral_date           DATE,
    art_start_date              DATE,
    remarks                     TEXT,
    CONSTRAINT chk_art_dates CHECK (
        art_referral_date IS NULL OR art_start_date IS NULL OR art_start_date >= art_referral_date
    )
);


-- TABLE 27: GROWTH_RECORD
-- Age is NOT stored. It is calculated from the child's date of birth and record_date.
CREATE TABLE growth_record (
    growth_record_id         SERIAL PRIMARY KEY,
    child_id                 INT NOT NULL REFERENCES child(child_id),
    caregiver_id             INT REFERENCES user_account(user_id),
    record_date              DATE NOT NULL,
    weight_kg                DECIMAL(5,2) CHECK (weight_kg IS NULL OR weight_kg > 0),
    height_cm                DECIMAL(5,2) CHECK (height_cm IS NULL OR height_cm > 0),
    weight_for_height_zscore DECIMAL(5,2),
    weight_for_age_zscore    DECIMAL(5,2),
    muac_status              VARCHAR(20) CHECK (muac_status IN ('Green','Yellow','Red')),
    oedema                   BOOLEAN NOT NULL DEFAULT FALSE,
    remarks                  TEXT,
    next_visit_date          DATE,
    CONSTRAINT uq_growth_record_date UNIQUE (child_id, record_date),
    CONSTRAINT chk_growth_next_visit CHECK (next_visit_date IS NULL OR next_visit_date >= record_date)
);


-- TABLE 28: BREASTFEEDING_RECORD (exclusive breastfeeding and complementary feeding, by month)
CREATE TABLE breastfeeding_record (
    breastfeeding_record_id       SERIAL PRIMARY KEY,
    child_id                      INT NOT NULL REFERENCES child(child_id),
    month_number                  INT NOT NULL CHECK (month_number >= 0),
    exclusive_breastfeeding       BOOLEAN NOT NULL DEFAULT FALSE,
    complementary_feeding_started BOOLEAN NOT NULL DEFAULT FALSE,
    feeding_remarks               TEXT,
    recorded_date                 DATE NOT NULL DEFAULT CURRENT_DATE,
    CONSTRAINT uq_breastfeeding_month UNIQUE (child_id, month_number),
    -- A baby cannot be exclusively breastfed and on complementary feeding in the same month
    CONSTRAINT chk_feeding_exclusive CHECK (
        NOT (exclusive_breastfeeding = TRUE AND complementary_feeding_started = TRUE)
    )
);


-- TABLE 29: POSTNATAL_VISIT_BABY (child postnatal visits)
CREATE TABLE postnatal_visit_baby (
    baby_pnc_id               SERIAL PRIMARY KEY,
    child_id                  INT NOT NULL REFERENCES child(child_id),
    visit_number              INT NOT NULL CHECK (visit_number > 0),
    visit_date                DATE NOT NULL,
    heart_rate                INT CHECK (heart_rate IS NULL OR heart_rate BETWEEN 60 AND 220),
    respiratory_rate          INT CHECK (respiratory_rate IS NULL OR respiratory_rate BETWEEN 10 AND 90),
    temperature               DECIMAL(4,1) CHECK (temperature IS NULL OR temperature BETWEEN 30 AND 45),
    breastfeeding_established BOOLEAN NOT NULL DEFAULT FALSE,
    jaundice_status           VARCHAR(20),
    head_status               VARCHAR(20),
    eye_status                VARCHAR(20),
    abdomen_status            VARCHAR(20),
    hip_status                VARCHAR(20),
    back_status               VARCHAR(20),
    cord_status               VARCHAR(20),
    skin_status               VARCHAR(20),
    dbs_test_done             BOOLEAN NOT NULL DEFAULT FALSE,
    remarks                   TEXT,
    caregiver_id              INT REFERENCES user_account(user_id),
    next_visit_date           DATE,
    CONSTRAINT uq_baby_pnc_number UNIQUE (child_id, visit_number),
    CONSTRAINT chk_baby_next_visit CHECK (next_visit_date IS NULL OR next_visit_date >= visit_date)
);


-- PART 5: VACCINATION (3 tables)

-- TABLE 30: VACCINE
CREATE TABLE vaccine (
    vaccine_id       SERIAL PRIMARY KEY,
    vaccine_name     VARCHAR(100) NOT NULL UNIQUE,
    alternative_name VARCHAR(100),
    vaccine_category VARCHAR(50),
    maximum_doses    INT NOT NULL CHECK (maximum_doses > 0),
    description      TEXT,
    is_active        BOOLEAN NOT NULL DEFAULT TRUE
);


-- TABLE 31: VACCINE_SCHEDULE (the official schedule: BCG, OPV, Penta, Measles and so on)
CREATE TABLE vaccine_schedule (
    schedule_id          SERIAL PRIMARY KEY,
    vaccine_id           INT NOT NULL REFERENCES vaccine(vaccine_id),
    dose_number          INT NOT NULL CHECK (dose_number > 0),
    recommended_age_days INT NOT NULL CHECK (recommended_age_days >= 0),
    minimum_gap_days     INT CHECK (minimum_gap_days IS NULL OR minimum_gap_days >= 0),
    description          TEXT,
    CONSTRAINT uq_vaccine_dose UNIQUE (vaccine_id, dose_number)
);


-- TABLE 32: VACCINATION_RECORD
-- A vaccination is Requested, then Approved, then Administered (or Cancelled).
-- The date, care giver and dose are only required once it is Administered.
CREATE TABLE vaccination_record (
    vaccination_record_id SERIAL PRIMARY KEY,
    patient_id            INT REFERENCES patient(patient_id),
    child_id              INT REFERENCES child(child_id),
    vaccine_id            INT NOT NULL REFERENCES vaccine(vaccine_id),
    schedule_id           INT REFERENCES vaccine_schedule(schedule_id),
    administered_date     DATE,
    next_visit_date       DATE,
    batch_number          VARCHAR(100),
    administered_by       INT REFERENCES user_account(user_id),
    facility_id           INT REFERENCES facility(facility_id),
    observation_notes     TEXT,
    dose_number_given     INT CHECK (dose_number_given IS NULL OR dose_number_given > 0),
    administration_status VARCHAR(20) NOT NULL DEFAULT 'Requested'
        CHECK (administration_status IN ('Requested','Approved','Administered','Cancelled')),
    created_at            TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_vaccination_one_owner CHECK (
        (patient_id IS NOT NULL AND child_id IS NULL)
        OR (patient_id IS NULL AND child_id IS NOT NULL)
    ),
    CONSTRAINT chk_vaccination_administered CHECK (
        administration_status <> 'Administered'
        OR (administered_date IS NOT NULL AND administered_by IS NOT NULL AND dose_number_given IS NOT NULL)
    ),
    CONSTRAINT chk_vaccination_next_visit CHECK (
        next_visit_date IS NULL OR administered_date IS NULL OR next_visit_date >= administered_date
    )
);


-- PART 6: SECURITY AND SYSTEM MANAGEMENT (7 tables)

-- TABLE 33: AUDIT_LOG (filled by triggers: who changed which row, old and new value)
CREATE TABLE audit_log (
    audit_id         SERIAL PRIMARY KEY,
    user_id          INT REFERENCES user_account(user_id),
    action_performed VARCHAR(200) NOT NULL,
    table_affected   VARCHAR(100),
    record_id        INT,
    action_date      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    old_value        TEXT,
    new_value        TEXT
);


-- TABLE 34: ACTIVITY_LOG (logins, logouts, book views and other system activities)
CREATE TABLE activity_log (
    activity_id          SERIAL PRIMARY KEY,
    user_id              INT REFERENCES user_account(user_id),
    activity_type        VARCHAR(100) NOT NULL,
    activity_description TEXT,
    activity_time        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ip_address           VARCHAR(100)
);


-- TABLE 35: STAFF_REGISTRATION_REQUEST
-- The care giver or receptionist account is created straight away with
-- account_status = 'pending'. This table keeps the admin's review of each
-- attempt, so a declined person can apply again and the history is kept.
CREATE TABLE staff_registration_request (
    request_id     SERIAL PRIMARY KEY,
    user_id        INT NOT NULL REFERENCES user_account(user_id),
    request_status VARCHAR(20) NOT NULL DEFAULT 'Pending'
        CHECK (request_status IN ('Pending','Approved','Declined')),
    request_date   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reviewed_by    INT REFERENCES user_account(user_id),
    review_date    TIMESTAMP,
    decline_reason TEXT,            -- kept for the admin only; the applicant sees a fixed message
    CONSTRAINT chk_decline_reason CHECK (request_status <> 'Declined' OR decline_reason IS NOT NULL),
    CONSTRAINT chk_review_details CHECK (
        request_status = 'Pending' OR (reviewed_by IS NOT NULL AND review_date IS NOT NULL)
    )
);


-- TABLE 36: EDIT_CODE
-- purpose 'edit'  : a care giver unlocks a patient's book for editing.
-- purpose 'view'  : a receptionist unlocks a book (read only); always needs the admin.
-- Supports admin approval, auto approval ("Admin away" switch) and failed attempts.
CREATE TABLE edit_code (
    edit_code_id    SERIAL PRIMARY KEY,
    patient_id      INT NOT NULL REFERENCES patient(patient_id),
    requested_by    INT NOT NULL REFERENCES user_account(user_id),
    appointment_id  INT REFERENCES appointment(appointment_id),
    purpose         VARCHAR(10) NOT NULL DEFAULT 'edit' CHECK (purpose IN ('edit','view')),
    code            VARCHAR(4) CHECK (code ~ '^[0-9]{4}$'),
    code_status     VARCHAR(20) NOT NULL DEFAULT 'Requested'
        CHECK (code_status IN ('Requested','Approved','Declined','Used')),
    auto_approved   BOOLEAN NOT NULL DEFAULT FALSE,
    approved_by     INT REFERENCES user_account(user_id),   -- NULL when the system approved it
    failed_attempts INT NOT NULL DEFAULT 0 CHECK (failed_attempts BETWEEN 0 AND 4),
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    decided_at      TIMESTAMP,
    used_at         TIMESTAMP,
    CONSTRAINT chk_code_present CHECK (code_status IN ('Requested','Declined') OR code IS NOT NULL),
    CONSTRAINT chk_view_never_auto CHECK (purpose = 'edit' OR auto_approved = FALSE),
    CONSTRAINT chk_auto_needs_appointment CHECK (auto_approved = FALSE OR appointment_id IS NOT NULL),
    -- An approved or used code was approved by the admin or by the system (auto)
    CONSTRAINT chk_code_approver CHECK (
        code_status NOT IN ('Approved','Used') OR auto_approved = TRUE OR approved_by IS NOT NULL
    ),
    -- Any decision records when it was made
    CONSTRAINT chk_code_decided CHECK (
        code_status = 'Requested' OR decided_at IS NOT NULL
    ),
    CONSTRAINT chk_code_used CHECK ((code_status = 'Used') = (used_at IS NOT NULL))
);


-- TABLE 37: PROFILE_CHANGE_REQUEST
-- Name, date of birth, gender, marital status, care giver type, licence number
-- and contact person information can only be changed after the admin approves a request.
CREATE TABLE profile_change_request (
    request_id     SERIAL PRIMARY KEY,
    user_id        INT NOT NULL REFERENCES user_account(user_id),
    submitted_by   INT NOT NULL REFERENCES user_account(user_id),   -- the user, or a receptionist for them
    field_name     VARCHAR(30) NOT NULL
        CHECK (field_name IN ('name','date_of_birth','gender','marital_status',
                              'caregiver_type','licence_number','contact_person')),
    old_value      TEXT NOT NULL,
    new_value      TEXT NOT NULL,
    reason         TEXT NOT NULL,
    request_status VARCHAR(20) NOT NULL DEFAULT 'Pending'
        CHECK (request_status IN ('Pending','Approved','Declined')),
    reviewed_by    INT REFERENCES user_account(user_id),
    decline_reason TEXT,
    created_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reviewed_at    TIMESTAMP,
    CONSTRAINT chk_pcr_decline CHECK (request_status <> 'Declined' OR decline_reason IS NOT NULL),
    CONSTRAINT chk_pcr_reviewed CHECK (
        request_status = 'Pending' OR (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL)
    ),
    CONSTRAINT chk_pcr_changed CHECK (old_value <> new_value)
);


-- TABLE 38: ACCOUNT_STATUS_LOG (history of approvals, declines, suspensions, reinstatements, deactivations)
CREATE TABLE account_status_log (
    log_id     SERIAL PRIMARY KEY,
    user_id    INT NOT NULL REFERENCES user_account(user_id),
    action     VARCHAR(20) NOT NULL
        CHECK (action IN ('Approved','Declined','Suspended','Reinstated','Deactivated')),
    reason     TEXT,
    done_by    INT REFERENCES user_account(user_id),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_status_reason CHECK (action NOT IN ('Suspended','Deactivated') OR reason IS NOT NULL)
);


-- TABLE 39: SYSTEM_SETTINGS (always exactly one row)
-- demo_clock_offset lets you jump the clock during the presentation
-- (the app uses now() + demo_clock_offset), e.g. INTERVAL '50 minutes'.
CREATE TABLE system_settings (
    setting_id                  INT PRIMARY KEY DEFAULT 1 CHECK (setting_id = 1),
    auto_approve_edit_codes     BOOLEAN  NOT NULL DEFAULT FALSE,   -- "Admin away" switch
    hospital_phone              VARCHAR(20),
    late_grace_minutes          INT NOT NULL DEFAULT 5   CHECK (late_grace_minutes >= 0),
    missed_after_minutes        INT NOT NULL DEFAULT 120 CHECK (missed_after_minutes > 0),
    reassign_after_minutes      INT NOT NULL DEFAULT 60  CHECK (reassign_after_minutes > 0),
    arrival_code_minutes_before INT NOT NULL DEFAULT 30  CHECK (arrival_code_minutes_before >= 0),
    code_expiry_minutes         INT NOT NULL DEFAULT 10  CHECK (code_expiry_minutes > 0),
    max_attempts                INT NOT NULL DEFAULT 4   CHECK (max_attempts > 0),
    lockout_minutes             INT NOT NULL DEFAULT 5   CHECK (lockout_minutes > 0),
    demo_clock_offset           INTERVAL NOT NULL DEFAULT INTERVAL '0 seconds',
    updated_by                  INT REFERENCES user_account(user_id),
    updated_at                  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_missed_after_late CHECK (missed_after_minutes > late_grace_minutes)
);

--SECTION 3 SAMPLE DATA


--SAMPLE DATA FOR PART 1: CORE (7 tables)



--TABLE 1: FACILITY 
INSERT INTO facility (facility_name, facility_type, district, chiefdom, town, address, phone_number, email, accepts_referrals)
VALUES
('Connaught Hospital','Government Hospital','Western Area Urban','Central','Freetown','Wallace Johnson Street','+23276000001','connaught@mchms.sl',TRUE),
('PCMH Hospital','Maternity Hospital','Western Area Urban','Central','Freetown','PCMH Road','+23276000002','pcmh@mchms.sl',FALSE),
('Kissy Community Health Centre','Community Health Centre','Western Area Urban','Kissy','Freetown','Kissy Road','+23276000003','kissy@mchms.sl',FALSE),
('Lumley Health Centre','Health Centre','Western Area Urban','Lumley','Freetown','Lumley Beach Road','+23276000004','lumley@mchms.sl',FALSE),
('Makeni Government Hospital','Government Hospital','Bombali','Makeni','Makeni','Station Road','+23276000005','makeni@mchms.sl',FALSE),
('Choithram Hospital','Private Hospital','Western Area Urban','West III','Freetown','Wilkinson Road','+23276000006','choithram@mchms.sl',TRUE),
('34 Military Hospital','Military Hospital','Western Area Urban','West III','Freetown','Wilberforce Barracks','+23276000007','military34@mchms.sl',TRUE),
('Lumley Government Hospital','Government Hospital','Western Area Urban','Lumley','Freetown','Lumley Road','+23276000008','lumleygov@mchms.sl',TRUE);


--TABLE 2: PROVIDER_TYPE (the 5 care giver types; ids 1 to 5 in this order)
INSERT INTO provider_type (type_name, description)
VALUES
('Doctor','Diagnoses and treats mothers and children, handles complications and emergencies'),
('Midwife','Antenatal care, delivery and postnatal care for mothers and newborns'),
('Nurse','Vaccinations, routine checks, treatment support and patient monitoring'),
('Paediatrician','Specialist care for newborns, infants and children'),
('Community Health Worker','Community follow-up, health education and growth monitoring');


--TABLE 3: CONTACT_PERSON (one for every user, so 19 rows for 19 users. Date of birth is stored, not age)
--
INSERT INTO contact_person (full_name, relationship, date_of_birth, phone_number, occupation, educational_status, address)
VALUES
('Mohamed Sankoh','Brother','1980-06-15','+23278000008','Accountant','Degree','Freetown'),
('Aminata Kamara','Wife','1983-03-22','+23278000009','Teacher','Degree','Makeni'),
('Alusine Sesay','Husband','1985-11-02','+23278000010','Engineer','Degree','Kissy'),
('Abu Koroma','Husband','1988-07-19','+23278000011','Driver','Secondary','Lumley'),
('Salamatu Bangura','Mother','1962-01-30','+23278000012','Trader','Primary','Kissy'),
('Ibrahim Kaisamba','Husband','1992-03-14','+23278000001','Businessman','Secondary','Waterloo'),
('Mohamed Alimu Jalloh','Brother','1997-06-08','+23278000002','Teacher','Diploma','Kissy'),
('Sorie Conteh','Husband','1995-01-25','+23278000006','Mechanic','Secondary','Hastings'),
('Amadu Kamara','Father','1971-09-12','+23278000003','Farmer','Primary','Makeni'),
('Mr Abdul Kallon','Husband','1988-04-30','+23278000004','Engineer','Degree','Lumley'),
('Mr Santigie Kamara','Guardian','1984-10-03','+23278000005','Driver','Secondary','Bo'),
('Musa Mansaray','Husband','1990-12-18','+23278000007','Shopkeeper','Secondary','Aberdeen'),
('Sulaiman Turay','Husband','1990-05-21','+23278000013','Trader','Secondary','Congo Town'),
('Hassan Fofanah','Husband','1980-08-09','+23278000020','Businessman','Degree','Wilberforce'),
('Marie Mansaray','Mother','1960-02-11','+23278000021','Trader','Primary','Kissy'),
('Alhaji Kamara','Father','1958-12-01','+23278000022','Farmer','Primary','Port Loko'),
('Sia Conteh','Sister','1990-06-17','+23278000023','Nurse','Diploma','Makeni'),
('Fatu Turay','Mother','1965-04-04','+23278000024','Trader','Primary','Freetown'),
('Mohamed Kargbo','Brother','1987-09-27','+23278000025','Teacher','Degree','Makeni');


--TABLE 4: USER_ACCOUNT (passwords are hashed)
--Users 1 to 5: admin, 2 care givers, receptionist, nurse. Users 6 to 12: the 7 patients (6 to 8 signed up alone, 9 to 12 registered by receptionist user 4).
--User 13: Kadiatu Turay, a walk-in emergency, registered by the receptionist after treatment.
--Users 14 and 15: active Paediatrician and Community Health Worker.
--Users 16 to 18: PENDING staff waiting for the admin. User 19: a DECLINED application.
--Usernames follow the generated IDs: ADM-, HGV-, REC-, MCH-. The admin portal code is 1234 (hashed).
INSERT INTO user_account (facility_id, provider_type_id, contact_person_id, username, password_hash, role,
                          first_name, last_name, date_of_birth, gender, marital_status, address, phone_number, email,
                          licence_number, default_room, on_duty, portal_code_hash, account_status, created_by)
VALUES
(1,NULL,1,'ADM-000001',crypt('admin123', gen_salt('bf')),'admin','System','Admin','1982-05-10','Male','Married','Freetown','+23270000001','admin@mchms.sl',NULL,NULL,FALSE,crypt('1234', gen_salt('bf')),'active',NULL),
(2,1,2,'HGV-000001',crypt('pass123', gen_salt('bf')),'caregiver','Amadu','Kamara','1978-03-15','Male','Married','Freetown','+23270000002','amadu@mchms.sl','DOC-SL-0001','Room 2',TRUE,NULL,'active',NULL),
(3,2,3,'HGV-000002',crypt('pass123', gen_salt('bf')),'caregiver','Fatmata','Sesay','1986-09-21','Female','Married','Kissy','+23270000003','fatmata@mchms.sl','MID-SL-0001','Room 3',TRUE,NULL,'active',NULL),
(4,NULL,4,'REC-000001',crypt('pass123', gen_salt('bf')),'receptionist','Mariama','Koroma','1990-12-04','Female','Single','Lumley','+23270000004','mariama@mchms.sl',NULL,NULL,FALSE,NULL,'active',NULL),
(5,3,5,'HGV-000003',crypt('pass123', gen_salt('bf')),'caregiver','Ibrahim','Bangura','1992-02-17','Male','Single','Makeni','+23270000005','ibrahim@mchms.sl','NUR-SL-0001','Room 4',FALSE,NULL,'active',NULL),
(1,NULL,6,'MCH-000001',crypt('pass123', gen_salt('bf')),'patient','Franklina','Nylander','1998-05-12','Female','Married','Waterloo','+23279000001',NULL,NULL,NULL,FALSE,NULL,'active',NULL),
(2,NULL,7,'MCH-000002',crypt('pass123', gen_salt('bf')),'patient','Fatim','Jalloh','1997-09-20','Female','Married','Kissy','+23279000002',NULL,NULL,NULL,FALSE,NULL,'active',NULL),
(1,NULL,8,'MCH-000006',crypt('pass123', gen_salt('bf')),'patient','Mabinty','Conteh','1999-02-14','Female','Married','Hastings','+23279000006',NULL,NULL,NULL,FALSE,NULL,'active',NULL),
(5,NULL,9,'MCH-000003',crypt('pass123', gen_salt('bf')),'patient','Jariatu','Bachilly','2000-04-18','Female','Married','Makeni','+23279000003',NULL,NULL,NULL,FALSE,NULL,'active',4),
(4,NULL,10,'MCH-000004',crypt('pass123', gen_salt('bf')),'patient','Lisa','Wurie','1995-11-10','Female','Married','Lumley','+23279000004',NULL,NULL,NULL,FALSE,NULL,'active',4),
(3,NULL,11,'MCH-000005',crypt('pass123', gen_salt('bf')),'patient','Patricia','Fornah','1999-07-05','Female','Single','Bo','+23279000005',NULL,NULL,NULL,FALSE,NULL,'active',4),
(4,NULL,12,'MCH-000007',crypt('pass123', gen_salt('bf')),'patient','Isata','Mansaray','1996-08-30','Female','Married','Aberdeen','+23279000007',NULL,NULL,NULL,FALSE,NULL,'active',4),
(1,NULL,13,'MCH-000008',crypt('pass123', gen_salt('bf')),'patient','Kadiatu','Turay','1994-03-09','Female','Married','Congo Town','+23279000008',NULL,NULL,NULL,FALSE,NULL,'active',4),
(2,4,14,'HGV-000004',crypt('pass123', gen_salt('bf')),'caregiver','Mabel','Fofanah','1984-06-12','Female','Married','Wilberforce','+23270000006','mabel@mchms.sl','PAE-SL-0001','Room 5',TRUE,NULL,'active',NULL),
(3,5,15,'HGV-000005',crypt('pass123', gen_salt('bf')),'caregiver','Joseph','Mansaray','1990-10-05','Male','Single','Kissy','+23270000007','joseph@mchms.sl','CHW-SL-0001','Community Room',FALSE,NULL,'active',NULL),
(1,3,16,'HGV-000006',crypt('Temp@1234', gen_salt('bf')),'caregiver','John','Kamara','1993-01-20','Male','Single','Freetown','+23270000008','john.kamara@mchms.sl','NUR-SL-0002',NULL,FALSE,NULL,'pending',NULL),
(2,5,17,'HGV-000007',crypt('Temp@1234', gen_salt('bf')),'caregiver','Isatu','Conteh','1991-07-14','Female','Single','Makeni','+23270000009','isatu.conteh@mchms.sl','CHW-SL-0002',NULL,FALSE,NULL,'pending',NULL),
(3,NULL,18,'REC-000002',crypt('Temp@1234', gen_salt('bf')),'receptionist','Alie','Turay','1995-05-02','Male','Single','Kissy','+23270000010','alie.turay@mchms.sl',NULL,NULL,FALSE,NULL,'pending',NULL),
(5,1,19,'HGV-000008',crypt('Temp@1234', gen_salt('bf')),'caregiver','Sorie','Kargbo','1989-11-30','Male','Single','Makeni','+23270000011','sorie.kargbo@mchms.sl','DOC-SL-0002',NULL,FALSE,NULL,'declined',NULL);


--TABLE 5: PATIENT (user_id links to user_account)
--Name, date of birth, gender, marital status, phone, address and contact person are read from user_account.
--children_declared = children the mother already had when she registered (before the current pregnancy).
--Patient 8 (Kadiatu) was a critical walk-in: treated first, registered afterwards, so pregnancy_answer is 'Not sure'.
INSERT INTO patient (user_id, created_by, religion, educational_status, occupation, district, chiefdom, town,
                     children_declared, pregnancy_answer, registration_date)
VALUES
(6,NULL,'Islam','Secondary','Trader','Western Area Rural','Waterloo','Waterloo',0,'Yes','2025-07-05'),
(7,NULL,'Islam','Diploma','Teacher','Western Area Urban','Kissy','Freetown',1,'Yes','2025-08-03'),
(9,4,'Christianity','Secondary','Hairdresser','Bombali','Makeni','Makeni',0,'Yes','2025-08-21'),
(10,4,'Islam','Degree','Nurse','Western Area Urban','Lumley','Freetown',2,'Yes','2025-10-20'),
(11,4,'Islam','Secondary','Tailor','Bo','Bo','Bo',0,'Yes','2025-10-31'),
(8,NULL,'Islam','Secondary','Trader','Western Area Rural','Koya','Hastings',0,'Yes','2026-05-25'),
(12,4,'Islam','Diploma','Teacher','Western Area Urban','Lumley','Freetown',1,'Yes','2026-10-12'),
(13,4,'Islam','Secondary','Trader','Western Area Urban','West III','Freetown',1,'Not sure','2026-11-28');


--TABLE 6: CHILD (date of birth only, no age; place of birth matches the facility names)
INSERT INTO child (patient_id, registration_number, child_name, sex, date_of_birth, birth_certificate_number,
                   place_of_birth, district, chiefdom, town, date_first_seen)
VALUES
(1,'CH001','Aminata Kaisamba','Female','2026-01-10','BC001','Connaught Hospital','Western Area Urban','Central','Freetown','2026-01-10'),
(2,'CH002','Mohamed Jalloh','Male','2026-02-15','BC002','PCMH Hospital','Western Area Urban','Central','Freetown','2026-02-15'),
(3,'CH003','Alhaji Bachilly','Male','2026-03-12','BC003','Makeni Government Hospital','Bombali','Makeni','Makeni','2026-03-12'),
(4,'CH004','Hawa Kallon','Female','2026-04-20','BC004','Lumley Health Centre','Western Area Urban','Lumley','Freetown','2026-04-20'),
(5,'CH005','Issa Fornah','Male','2026-05-08','BC005','Kissy Community Health Centre','Western Area Urban','Kissy','Freetown','2026-05-08');


--TABLE 7: HEALTH_CARD (maternal card issue date = first visit; child card issue date = date of birth)
--CC003 was lost and replaced by CC003R, so a replaced card carries a reason.
INSERT INTO health_card (card_number, card_type, patient_id, child_id, issue_date, card_status, replacement_reason)
VALUES
('MC001','maternal',1,NULL,'2025-07-05','active',NULL),
('MC002','maternal',2,NULL,'2025-08-03','active',NULL),
('MC003','maternal',3,NULL,'2025-08-21','active',NULL),
('MC004','maternal',4,NULL,'2025-10-20','active',NULL),
('MC005','maternal',5,NULL,'2025-10-31','active',NULL),
('MC006','maternal',6,NULL,'2026-05-25','active',NULL),
('MC007','maternal',7,NULL,'2026-10-12','active',NULL),
('MC008','maternal',8,NULL,'2026-11-28','active',NULL),
('CC001','child',NULL,1,'2026-01-10','active',NULL),
('CC002','child',NULL,2,'2026-02-15','active',NULL),
('CC003','child',NULL,3,'2026-03-12','replaced','Card was lost, a new card was issued'),
('CC003R','child',NULL,3,'2026-06-20','active',NULL),
('CC004','child',NULL,4,'2026-04-20','active',NULL),
('CC005','child',NULL,5,'2026-05-08','active',NULL);

--SAMPLE DATA FOR PART 2: APPOINTMENTS AND COMMUNICATION (7 tables)
--Run these in this order: appointment_type, appointment_type_provider, appointment, appointment_change, arrival_code, reminder, user_message.
--Today is 2026-11-30. All reminders below are inserted by hand. Create the triggers AFTER the sample data is loaded, so they do not add duplicates.


--SAMPLE DATA FOR TABLE 8: APPOINTMENT_TYPE (the 9 types; ids 1 to 9 in this order)
--Delivery and Emergency are never "late" or "missed", so applies_lateness_rules = FALSE.
INSERT INTO appointment_type (type_name, description, applies_lateness_rules)
VALUES
('Antenatal Check-up','Routine visit during pregnancy',TRUE),
('Postnatal Check-up','Visit for the mother or baby after the birth',TRUE),
('Consultation','General consultation for a mother or a child',TRUE),
('Treatment','Treatment of an illness',TRUE),
('Vaccination','Routine vaccination of a child or mother',TRUE),
('Delivery','Labour and delivery',FALSE),
('Growth Monitoring','Weight, height and MUAC check for a child',TRUE),
('Family Planning','Family planning counselling and methods',TRUE),
('Emergency','Critical case attended to immediately',FALSE);


--SAMPLE DATA FOR TABLE 9: APPOINTMENT_TYPE_PROVIDER
--Provider types: 1 Doctor, 2 Midwife, 3 Nurse, 4 Paediatrician, 5 Community Health Worker
INSERT INTO appointment_type_provider (appointment_type_id, provider_type_id)
VALUES
(1,1),(1,2),
(2,1),(2,2),(2,3),
(3,1),(3,4),
(4,1),(4,3),(4,4),
(5,3),(5,5),
(6,1),(6,2),
(7,3),(7,4),(7,5),
(8,2),(8,3),
(9,1),(9,2);


--SAMPLE DATA FOR TABLE 10: APPOINTMENT (19 rows; every status appears at least once)
--Each row is written on 3 lines: the booking details, the 7 arrival columns, then cancellation, rescheduled_from and notes.
--Ids: 1 Rescheduled (old) | 2 Scheduled (new date of id 1) | 3 Completed ANC | 4 and 5 Scheduled ANC | 6 Scheduled, reschedule pending
--     7 Completed vaccination | 8 Cancelled | 9 Missed (child) | 10 Missed (mother) | 11 Referred (child, Red MUAC)
--     12 Emergency walk-in (Kadiatu) | 13 Emergency (Lisa) | 14 and 15 Requested | 16 Declined
--     17 Awaiting Reassignment | 18 Reassigned | 19 Scheduled today (arrival code demo)
INSERT INTO appointment (patient_id, child_id, caregiver_id, facility_id, appointment_type_id, appointment_date, room,
                         appointment_status, urgency, issue_description, is_emergency, assigned_by,
                         patient_arrived_at, patient_arrival_method, patient_confirmed_by,
                         provider_arrived_at, provider_arrival_method, provider_confirmed_by, consultation_ended_at,
                         cancelled_by, cancel_reason, cancelled_at, rescheduled_from, notes)
VALUES
(2,NULL,2,2,3,'2026-11-24 10:00:00','Room 2','Rescheduled','Routine','Diabetes review and blood sugar check',FALSE,4,
 NULL,NULL,NULL,NULL,NULL,NULL,NULL,
 NULL,NULL,NULL,NULL,'Doctor was away, moved to 10 December'),
(2,NULL,2,2,3,'2026-12-10 10:30:00','Room 2','Scheduled','Routine','Diabetes review and blood sugar check',FALSE,4,
 NULL,NULL,NULL,NULL,NULL,NULL,NULL,
 NULL,NULL,NULL,1,'Moved from 24 November'),
(6,NULL,3,3,1,'2026-11-09 09:00:00','Room 3','Completed','Routine','Routine antenatal visit',FALSE,4,
 '2026-11-09 08:40:00','code',NULL,'2026-11-09 08:30:00','code',NULL,'2026-11-09 09:35:00',
 NULL,NULL,NULL,NULL,NULL),
(6,NULL,3,3,1,'2026-12-03 10:00:00','Room 3','Scheduled','Routine','Weekly visit near term, review delivery plan',FALSE,4,
 NULL,NULL,NULL,NULL,NULL,NULL,NULL,
 NULL,NULL,NULL,NULL,NULL),
(7,NULL,3,3,1,'2026-12-08 11:00:00','Room 3','Scheduled','Routine','Second antenatal visit',FALSE,4,
 NULL,NULL,NULL,NULL,NULL,NULL,NULL,
 NULL,NULL,NULL,NULL,NULL),
(1,NULL,3,3,8,'2026-12-04 09:00:00','Room 3','Scheduled','Routine','Family planning follow-up after delivery',FALSE,4,
 NULL,NULL,NULL,NULL,NULL,NULL,NULL,
 NULL,NULL,NULL,NULL,NULL),
(NULL,1,15,3,5,'2026-10-15 09:00:00','Community Room','Completed','Routine','Measles-Rubella dose due at 9 months',FALSE,4,
 '2026-10-15 08:50:00','receptionist',4,'2026-10-15 08:40:00','code',NULL,'2026-10-15 09:25:00',
 NULL,NULL,NULL,NULL,'Mother failed the arrival code 4 times, receptionist confirmed arrival'),
(NULL,3,15,3,7,'2026-11-05 11:00:00','Community Room','Cancelled','Routine','Monthly growth monitoring',FALSE,4,
 NULL,NULL,NULL,NULL,NULL,NULL,NULL,
 9,'Mother was travelling','2026-11-04 16:00:00',NULL,NULL),
(NULL,4,14,2,3,'2026-11-10 14:00:00','Room 5','Missed','Routine','Child check-up',FALSE,4,
 NULL,NULL,NULL,NULL,NULL,NULL,NULL,
 NULL,NULL,NULL,NULL,'Mother did not attend'),
(5,NULL,3,3,8,'2026-11-12 10:00:00','Room 3','Missed','Routine','Family planning and postnatal review',FALSE,4,
 NULL,NULL,NULL,NULL,NULL,NULL,NULL,
 NULL,NULL,NULL,NULL,'Mother did not attend'),
(NULL,5,14,2,7,'2026-11-04 10:00:00','Room 5','Referred','Soon','Growth monitoring, child looks thin',FALSE,4,
 '2026-11-04 09:50:00','code',NULL,'2026-11-04 09:40:00','code',NULL,'2026-11-04 10:50:00',
 NULL,NULL,NULL,NULL,'Red MUAC found, referred for nutrition support'),
(8,NULL,2,2,9,'2026-11-28 14:20:00','Emergency Room','Referred','Urgent','Collapsed on arrival with heavy vaginal bleeding',TRUE,4,
 '2026-11-28 14:20:00','receptionist',4,'2026-11-28 14:23:00','receptionist',4,'2026-11-28 15:10:00',
 NULL,NULL,NULL,NULL,'Critical walk-in treated first, registered by the receptionist after treatment'),
(4,NULL,3,4,9,'2026-04-21 18:30:00','Emergency Room','Referred','Urgent','Severe headache and very high blood pressure after delivery',TRUE,4,
 '2026-04-21 18:30:00','receptionist',4,'2026-04-21 18:34:00','receptionist',4,'2026-04-21 19:10:00',
 NULL,NULL,NULL,NULL,'Emergency alert sent from the patient dashboard'),
(NULL,2,NULL,NULL,5,NULL,NULL,'Requested','Routine','Measles-Rubella dose due at 9 months',FALSE,NULL,
 NULL,NULL,NULL,NULL,NULL,NULL,NULL,
 NULL,NULL,NULL,NULL,NULL),
(3,NULL,NULL,NULL,8,NULL,NULL,'Requested','Routine','Wants family planning advice',FALSE,NULL,
 NULL,NULL,NULL,NULL,NULL,NULL,NULL,
 NULL,NULL,NULL,NULL,NULL),
(NULL,4,NULL,NULL,5,NULL,NULL,'Declined','Routine','Vaccination request',FALSE,4,
 NULL,NULL,NULL,NULL,NULL,NULL,NULL,
 NULL,NULL,NULL,NULL,'Declined: the requested vaccine is not due yet'),
(NULL,1,NULL,2,7,'2026-12-02 10:00:00','Room 5','Awaiting Reassignment','Routine','Monthly growth monitoring',FALSE,4,
 NULL,NULL,NULL,NULL,NULL,NULL,NULL,
 NULL,NULL,NULL,NULL,'Care giver cannot attend, waiting for the receptionist to reassign'),
(NULL,3,14,2,4,'2026-12-01 11:00:00','Room 5','Reassigned','Routine','Follow-up treatment for diarrhoea',FALSE,4,
 NULL,NULL,NULL,NULL,NULL,NULL,NULL,
 NULL,NULL,NULL,NULL,'Reassigned from the doctor to the paediatrician'),
(4,NULL,2,2,3,'2026-11-30 14:00:00','Room 2','Scheduled','Routine','Blood pressure review',FALSE,4,
 NULL,NULL,NULL,NULL,NULL,NULL,NULL,
 NULL,NULL,NULL,NULL,'Today: use this one for the arrival code demo');


--SAMPLE DATA FOR TABLE 11: APPOINTMENT_CHANGE (completed, pending and declined; both types and 3 of the 4 sources)
INSERT INTO appointment_change (appointment_id, change_type, source, requested_by, handled_by, from_caregiver_id,
                                to_caregiver_id, proposed_date, new_date, new_appointment_id, reason,
                                change_status, created_at, handled_at)
VALUES
(1,'Reschedule','Caregiver Request',2,4,2,NULL,'2026-12-10 10:30:00','2026-12-10 10:30:00',2,'Doctor attending a training workshop','Completed','2026-11-20 09:00:00','2026-11-21 11:00:00'),
(6,'Reschedule','Caregiver Request',3,NULL,3,NULL,'2026-12-07 09:00:00',NULL,NULL,'Midwife has a delivery booked that morning','Pending','2026-11-29 15:00:00',NULL),
(17,'Reassign','Caregiver Cancelled',14,NULL,14,NULL,NULL,NULL,NULL,'Paediatrician cannot attend','Pending','2026-11-29 10:00:00',NULL),
(18,'Reassign','Emergency',4,4,2,14,NULL,NULL,NULL,'Doctor was called to an emergency','Completed','2026-11-27 16:00:00','2026-11-27 16:30:00'),
(5,'Reassign','Admin',1,4,3,NULL,NULL,NULL,NULL,'Admin asked for another care giver, but only midwives and doctors take antenatal visits','Declined','2026-11-25 09:00:00','2026-11-25 12:00:00');


--SAMPLE DATA FOR TABLE 12: ARRIVAL_CODE (Used, Expired after 4 failed attempts, Generated, and Requested)
INSERT INTO arrival_code (appointment_id, for_role, requested_by, generated_by, code, code_status, failed_attempts,
                          created_at, generated_at, used_at)
VALUES
(3,'patient',8,4,'4821','Used',0,'2026-11-09 08:20:00','2026-11-09 08:25:00','2026-11-09 08:40:00'),
(3,'caregiver',3,4,'7305','Used',0,'2026-11-09 08:15:00','2026-11-09 08:18:00','2026-11-09 08:30:00'),
(7,'patient',6,4,'1593','Expired',4,'2026-10-15 08:30:00','2026-10-15 08:32:00',NULL),
(7,'caregiver',15,4,'2086','Used',0,'2026-10-15 08:25:00','2026-10-15 08:28:00','2026-10-15 08:40:00'),
(19,'patient',10,NULL,NULL,'Requested',0,'2026-11-30 13:35:00',NULL,NULL),
(19,'caregiver',2,4,'6048','Generated',0,'2026-11-30 13:20:00','2026-11-30 13:25:00',NULL);


--SAMPLE DATA FOR TABLE 13: REMINDER (only SENT reminders; the timed ones are worked out by the app)
--sent_by NULL = sent by the system. All 11 reminder types are used.
INSERT INTO reminder (recipient_user_id, appointment_id, sent_by, reminder_type, reminder_message, channel,
                      sent_status, is_read, read_at, reminder_date)
VALUES
(8,4,4,'Assigned','Your antenatal check-up is booked for 3 December 2026 at 10:00 in Room 3 with Fatmata Sesay.','in_app','Sent',FALSE,NULL,'2026-11-27 10:00:00'),
(3,4,4,'Assigned','Antenatal check-up with Mabinty Conteh on 3 December 2026 at 10:00 in Room 3.','in_app','Sent',TRUE,'2026-11-27 11:30:00','2026-11-27 10:00:00'),
(7,2,4,'Rescheduled','Your diabetes review has moved from 24 November to 10 December 2026 at 10:30.','in_app','Sent',TRUE,'2026-11-21 14:00:00','2026-11-21 11:05:00'),
(15,8,NULL,'Cancelled','The growth monitoring of Alhaji Bachilly on 5 November 2026 was cancelled by the mother.','in_app','Sent',TRUE,'2026-11-04 17:00:00','2026-11-04 16:00:00'),
(6,17,NULL,'Provider Unavailable','The care giver for the growth monitoring of Aminata Kaisamba on 2 December 2026 cannot attend. We will assign another care giver.','in_app','Sent',FALSE,NULL,'2026-11-29 10:05:00'),
(9,18,4,'Reassigned','The treatment appointment for Alhaji Bachilly on 1 December 2026 at 11:00 is now with Mabel Fofanah.','in_app','Sent',FALSE,NULL,'2026-11-27 16:35:00'),
(14,18,4,'Reassigned','You have been assigned the treatment appointment for Alhaji Bachilly on 1 December 2026 at 11:00.','in_app','Sent',TRUE,'2026-11-27 17:00:00','2026-11-27 16:35:00'),
(2,12,4,'Emergency Call','Emergency: a critical walk-in patient has arrived at the Emergency Room. Please come immediately.','in_app','Sent',TRUE,'2026-11-28 14:22:00','2026-11-28 14:20:00'),
(13,12,4,'Referral','You have been referred to Connaught Hospital for further emergency care.','sms','Sent',FALSE,NULL,'2026-11-28 15:05:00'),
(11,10,NULL,'Late','You are 30 minutes late for your family planning appointment.','in_app','Sent',TRUE,'2026-11-12 10:40:00','2026-11-12 10:30:00'),
(8,3,NULL,'Starting Now','Your appointment is starting now in Room 3.','in_app','Sent',TRUE,'2026-11-09 09:00:00','2026-11-09 09:00:00'),
(10,19,NULL,'Upcoming','Reminder: your blood pressure review is today at 14:00 in Room 2.','in_app','Sent',FALSE,NULL,'2026-11-30 08:00:00'),
(10,NULL,1,'General','Please bring your health book to every visit.','sms','Sent',FALSE,NULL,'2026-11-25 09:00:00'),
(12,5,NULL,'Upcoming','Your antenatal check-up is on 8 December 2026 at 11:00.','sms','Failed',FALSE,NULL,'2026-11-29 09:00:00');


--SAMPLE DATA FOR TABLE 14: USER_MESSAGE (the cashier message is removed)
INSERT INTO user_message (sender_id, receiver_id, subject, message_body, is_read, sent_at)
VALUES
(4,2,'Patient waiting','Patient Lisa Wurie has arrived and is waiting to see you.',TRUE,'2026-11-26 13:50:00'),
(2,4,'Re: Patient waiting','Thank you, please send her in.',TRUE,'2026-11-26 13:52:00'),
(1,3,'Account review','Please confirm your contact details in the system.',FALSE,'2026-11-27 09:00:00'),
(3,1,'Re: Account review','My details are correct. Thank you.',TRUE,'2026-11-27 10:15:00'),
(14,4,'Cannot attend','I cannot attend the growth monitoring of Aminata Kaisamba on 2 December. Please reassign it.',TRUE,'2026-11-29 10:05:00'),
(4,1,'View code request','Please approve the view code for the book of Isata Mansaray.',FALSE,'2026-11-30 09:10:00');


--SAMPLE DATA FOR PART 3: MATERNAL HEALTH BOOK (10 tables)
--Run these in this order: pregnancy, pregnancy_history, medical_history, anc_visit, preventive_service,
--delivery, postnatal_visit_mother, treatment_record, referral, newborn_assessment.


--SAMPLE DATA FOR TABLE 15: PREGNANCY (ids 1 to 5 delivered, 6 and 7 active, 8 terminated)
--Gestational age is not stored; it is calculated from estimated_delivery_date.
--Pregnancy 6 (Mabinty) has no delivery yet, so use it for the "register a birth" transaction.
--Pregnancy 8 (Kadiatu) ended in a miscarriage after her emergency admission, so it has no estimated delivery date.
INSERT INTO pregnancy (patient_id, pregnancy_number, first_visit_date, estimated_delivery_date, pregnancy_status,
                       birth_preparedness_plan, blood_donor_name, blood_donor_phone, remarks)
VALUES
(1,1,'2025-07-05','2026-01-17','delivered','Hospital delivery planned','Jarieu Jalloh','+23278000001','Normal pregnancy'),
(2,2,'2025-08-03','2026-03-01','delivered','Hospital delivery planned','Mohamed Alimu Jalloh','+23278000002','Previous pregnancy successful'),
(3,1,'2025-08-21','2026-04-02','delivered','Hospital delivery planned','Amadu Kamara','+23278000003','Required monitoring'),
(4,3,'2025-10-20','2026-04-20','delivered','Hospital delivery planned','Mr Abdul Kallon','+23278000004','History of hypertension'),
(5,1,'2025-10-31','2026-05-15','delivered','Hospital delivery planned','Mr Santigie Kamara','+23278000005','First pregnancy'),
(6,1,'2026-05-25','2026-12-07','active','Hospital delivery planned at Connaught Hospital','Alie Conteh','+23278000016','Normal pregnancy, due soon'),
(7,2,'2026-10-12','2027-05-10','active','Hospital delivery planned','Alhaji Bangura','+23278000017','Previous delivery was normal'),
(8,3,'2026-11-28',NULL,'terminated',NULL,NULL,NULL,'Came in as an emergency with heavy bleeding. Pregnancy ended in a miscarriage, referred to Connaught Hospital');


--SAMPLE DATA FOR TABLE 16: PREGNANCY_HISTORY (earlier pregnancies only; these never appear in the child list)
--gestational_age_weeks is kept here because an old pregnancy has no estimated delivery date to calculate from.
--Kadiatu: pregnancy 1 was a miscarriage, pregnancy 2 a live birth (children_declared = 1), pregnancy 3 is the current record above.
INSERT INTO pregnancy_history (patient_id, pregnancy_number, pregnancy_year, pregnancy_outcome, delivery_type, baby_weight,
                               gestational_age_weeks, preterm_birth, retained_placenta, pre_eclampsia,
                               antepartum_haemorrhage, postpartum_haemorrhage, other_complications)
VALUES
(2,1,2023,'Live Birth','Normal Delivery',3.00,38,FALSE,FALSE,FALSE,FALSE,FALSE,NULL),
(4,1,2020,'Live Birth','Normal Delivery',3.50,40,FALSE,FALSE,TRUE,FALSE,TRUE,'Blood transfusion needed after delivery'),
(4,2,2022,'Live Birth','Normal Delivery',3.10,39,FALSE,FALSE,FALSE,FALSE,FALSE,NULL),
(7,1,2023,'Live Birth','Normal Delivery',3.00,39,FALSE,FALSE,FALSE,FALSE,FALSE,NULL),
(8,1,2019,'Miscarriage',NULL,NULL,10,FALSE,FALSE,FALSE,FALSE,FALSE,'Heavy bleeding, womb evacuated'),
(8,2,2022,'Live Birth','Normal Delivery',3.20,39,FALSE,FALSE,FALSE,FALSE,FALSE,NULL);


--SAMPLE DATA FOR TABLE 17: MEDICAL_HISTORY (one record per mother; detail fields only when the yes/no answer is TRUE)
INSERT INTO medical_history (patient_id, diabetes, diabetes_type, sickle_cell, cardiac_disease, blood_transfusion,
                             blood_transfusion_reason, previous_surgery, surgery_details, other_medical_conditions,
                             regular_medication, medication_details)
VALUES
(1,FALSE,NULL,FALSE,FALSE,FALSE,NULL,FALSE,NULL,NULL,FALSE,NULL),
(2,TRUE,'Type 2',FALSE,FALSE,FALSE,NULL,FALSE,NULL,NULL,TRUE,'Metformin'),
(3,FALSE,NULL,TRUE,FALSE,FALSE,NULL,FALSE,NULL,NULL,FALSE,NULL),
(4,FALSE,NULL,FALSE,TRUE,TRUE,'Heavy bleeding after first delivery',TRUE,'Appendicectomy in 2015','Hypertension',TRUE,'Blood pressure medication'),
(5,FALSE,NULL,FALSE,FALSE,FALSE,NULL,FALSE,NULL,NULL,FALSE,NULL),
(6,FALSE,NULL,FALSE,FALSE,FALSE,NULL,FALSE,NULL,NULL,FALSE,NULL),
(7,FALSE,NULL,FALSE,FALSE,FALSE,NULL,FALSE,NULL,NULL,FALSE,NULL),
(8,FALSE,NULL,FALSE,FALSE,FALSE,NULL,TRUE,'Womb evacuation after miscarriage in 2019','Anaemia',TRUE,'Iron tablets');


--SAMPLE DATA FOR TABLE 18: ANC_VISIT (no gestational age; mothers 1 and 6 have 3 visits)
--Visit 3 of pregnancy 6 matches appointment 3 (2026-11-09).
INSERT INTO anc_visit (pregnancy_id, visit_number, visit_date, weight_kg, blood_pressure, pulse_rate, temperature,
                       foetal_heart_rate, fundal_height_cm, urine_protein, urine_sugar, remarks, caregiver_id)
VALUES
(1,1,'2025-07-05',58.50,'120/80',78,36.7,145,12,'Negative','Negative','Normal',2),
(1,2,'2025-09-27',61.50,'118/76',80,36.7,146,24,'Negative','Negative','Normal growth',2),
(1,3,'2025-11-22',65.00,'120/78',82,36.8,142,31,'Negative','Negative','Baby head down',3),
(2,1,'2025-08-03',60.00,'118/78',80,36.8,148,10,'Negative','Negative','Normal',3),
(3,1,'2025-08-21',55.50,'115/75',76,36.6,142,8,'Negative','Negative','Normal',2),
(4,1,'2025-10-20',65.00,'135/85',84,36.9,150,14,'Trace','Negative','Monitor BP',3),
(5,1,'2025-10-31',57.00,'120/80',79,36.7,144,12,'Negative','Negative','Normal',2),
(6,1,'2026-05-25',54.00,'112/72',78,36.6,148,12,'Negative','Negative','Normal',2),
(6,2,'2026-08-17',59.50,'115/75',80,36.7,146,24,'Negative','Negative','Normal',3),
(6,3,'2026-11-09',66.00,'118/78',84,36.8,140,35,'Negative','Negative','Due soon, plan delivery',3),
(7,1,'2026-10-12',63.00,'120/80',82,36.7,150,10,'Negative','Negative','Normal',3);


--SAMPLE DATA FOR TABLE 19: PREVENTIVE_SERVICE (tetanus toxoid, iron/folic acid, IPT)
INSERT INTO preventive_service (pregnancy_id, service_name, service_date, dose_number, remarks, caregiver_id)
VALUES
(1,'Tetanus Toxoid','2025-07-05',1,'Administered successfully',2),
(1,'Iron/Folic Acid','2025-07-05',1,'Daily iron and folic acid started',2),
(1,'IPT','2025-09-27',1,'First IPT dose',2),
(1,'IPT','2025-11-22',2,'Second IPT dose',3),
(2,'Tetanus Toxoid','2025-08-03',1,'Administered successfully',3),
(3,'Tetanus Toxoid','2025-08-21',1,'Administered successfully',2),
(4,'Tetanus Toxoid','2025-10-20',1,'Administered successfully',3),
(5,'Tetanus Toxoid','2025-10-31',1,'Administered successfully',2),
(5,'Iron/Folic Acid','2025-10-31',1,'Daily iron and folic acid started',2),
(6,'Tetanus Toxoid','2026-05-25',1,'Administered successfully',2),
(6,'Iron/Folic Acid','2026-05-25',1,'Daily iron and folic acid started',2),
(6,'IPT','2026-08-17',1,'First IPT dose',3),
(6,'Tetanus Toxoid','2026-08-17',2,'Second dose given',3),
(7,'Tetanus Toxoid','2026-10-12',1,'Administered successfully',3);


--SAMPLE DATA FOR TABLE 20: DELIVERY (pregnancies 1 to 5 only; delivery ids 1 to 5 match child ids 1 to 5)
--Gestational age is not stored; it is calculated from the pregnancy's estimated delivery date and delivery_date.
INSERT INTO delivery (pregnancy_id, facility_id, delivery_date, place_of_delivery, duration_of_labour_hours,
                      type_of_delivery, number_of_babies, baby_sex, postpartum_haemorrhage, retained_placenta,
                      perineal_tear, infection, other_complications, caregiver_id, remarks)
VALUES
(1,1,'2026-01-10 08:30:00','Connaught Hospital',8.50,'Normal Delivery',1,'Female',FALSE,FALSE,FALSE,FALSE,NULL,2,'Mother and baby in good condition'),
(2,2,'2026-02-15 14:10:00','PCMH Hospital',12.00,'Caesarean Section',1,'Male',FALSE,FALSE,FALSE,FALSE,NULL,3,'Planned caesarean, mother has diabetes'),
(3,5,'2026-03-12 06:45:00','Makeni Government Hospital',6.00,'Normal Delivery',1,'Male',FALSE,FALSE,TRUE,FALSE,'Minor perineal tear repaired',2,'Stable after repair'),
(4,4,'2026-04-20 21:20:00','Lumley Health Centre',10.50,'Normal Delivery',1,'Female',TRUE,FALSE,FALSE,FALSE,'Postpartum bleeding controlled',3,'Blood pressure monitored'),
(5,3,'2026-05-08 11:05:00','Kissy Community Health Centre',7.25,'Normal Delivery',1,'Male',FALSE,FALSE,FALSE,FALSE,NULL,2,'Baby small but healthy');


--SAMPLE DATA FOR TABLE 21: POSTNATAL_VISIT_MOTHER (family planning method only when counselling is TRUE)
INSERT INTO postnatal_visit_mother (pregnancy_id, visit_number, visit_date, weight_kg, blood_pressure, pulse_rate,
                                    urine_protein, urine_sugar, lochia_status, uterus_status, breast_condition,
                                    iron_folic_acid_given, family_planning_counselling, family_planning_method,
                                    remarks, caregiver_id)
VALUES
(1,1,'2026-01-11',62.00,'118/76',76,'Negative','Negative','Normal','Contracted','Normal',TRUE,TRUE,'Implant','Recovering well',2),
(1,2,'2026-02-21',60.50,'116/74',74,'Negative','Negative','Normal','Contracted','Normal',TRUE,TRUE,'Implant','Implant site healed well',3),
(2,1,'2026-02-16',70.50,'122/80',82,'Negative','Trace','Normal','Contracted','Normal',TRUE,TRUE,'Injectable','Blood sugar monitored',3),
(3,1,'2026-03-13',58.00,'115/75',74,'Negative','Negative','Normal','Contracted','Normal',TRUE,FALSE,NULL,'Perineal wound healing well',2),
(4,1,'2026-04-21',72.00,'138/88',88,'Trace','Negative','Heavy','Slow to contract','Normal',TRUE,TRUE,'Pills','Blood pressure follow-up needed',3),
(4,2,'2026-05-05',70.00,'132/84',84,'Negative','Negative','Normal','Contracted','Normal',TRUE,TRUE,'Pills','Blood pressure improving',2),
(5,1,'2026-05-09',60.50,'112/72',72,'Negative','Negative','Normal','Contracted','Normal',TRUE,TRUE,'Condoms','Doing well',2);


--SAMPLE DATA FOR TABLE 22: TREATMENT_RECORD (mother or child; rows 6 and 7 are the two emergencies)
INSERT INTO treatment_record (patient_id, child_id, facility_id, caregiver_id, treatment_date, signs_and_symptoms,
                              blood_pressure, pulse_rate, respiration_rate, temperature, dehydration_status,
                              diagnosis, treatment_given, remarks)
VALUES
(1,NULL,1,2,'2026-02-10','Fever, headache and body pains','110/70',88,20,38.4,'None','Uncomplicated malaria','Artemether-Lumefantrine for 3 days','Advised to rest and drink fluids'),
(4,NULL,4,2,'2026-03-05','Headache and blurred vision','145/95',90,20,36.8,'None','Hypertension','Antihypertensive medication started','Review in one week'),
(2,NULL,2,2,'2026-04-18','Excessive thirst and tiredness','125/82',84,18,36.7,'None','Diabetes review','Metformin continued with diet advice','Blood sugar test at next visit'),
(NULL,3,5,5,'2026-06-14','Watery stool and vomiting',NULL,130,38,37.9,'Some','Acute diarrhoea','ORS and zinc supplements','Mother shown how to prepare ORS'),
(NULL,5,2,14,'2026-07-02','Cough and fast breathing',NULL,140,48,38.1,'None','Pneumonia','Amoxicillin for 5 days','Return if not improving'),
(8,NULL,2,2,'2026-11-28','Collapsed, heavy vaginal bleeding, pale','85/50',124,26,36.2,'Severe','Incomplete miscarriage with severe blood loss','IV fluids and bleeding control, stabilised then referred','Critical walk-in treated before registration'),
(4,NULL,4,3,'2026-04-21','Severe headache after delivery','160/105',96,22,36.9,'None','Postpartum hypertension','Antihypertensive given and blood pressure monitored','Referred for specialist care');


--SAMPLE DATA FOR TABLE 23: REFERRAL (every receiving facility has accepts_referrals = TRUE: facilities 1, 6, 7, 8)
--Emergency cases link to their appointment. Routine referrals have no appointment.
INSERT INTO referral (appointment_id, patient_id, child_id, referred_by_facility, referred_to_facility, caregiver_id,
                      referral_date, urgency_level, referral_reason, referral_status, feedback_notes)
VALUES
(13,4,NULL,4,1,3,'2026-04-21 19:15:00','Emergency','High blood pressure after delivery, needs specialist care','Completed','Admitted at Connaught Hospital, blood pressure brought under control'),
(12,8,NULL,2,1,2,'2026-11-28 15:00:00','Emergency','Incomplete miscarriage with severe blood loss, needs surgical care and blood transfusion','Pending',NULL),
(NULL,2,NULL,2,1,2,'2026-04-18 12:00:00','Urgent','Diabetes needs specialist review','Accepted','Appointment given at Connaught Hospital'),
(NULL,NULL,3,5,1,5,'2026-10-14 10:00:00','Normal','Infant with slow weight gain needs paediatric review','Completed','Child reviewed and feeding plan given'),
(NULL,5,NULL,3,6,3,'2026-11-10 10:00:00','Normal','Family planning and postnatal review','Pending',NULL),
(NULL,NULL,5,3,7,3,'2026-05-12 11:00:00','Normal','Poor feeding after birth, needs paediatric review','Completed','Feeding plan given and baby gaining weight'),
(11,NULL,5,2,1,14,'2026-11-04 11:00:00','Urgent','Red MUAC and severe wasting, needs nutrition support','Pending',NULL);


--SAMPLE DATA FOR TABLE 24: NEWBORN_ASSESSMENT (all birth weights are 2.50 or more, so the low birth weight trigger adds no flags)
INSERT INTO newborn_assessment (child_id, delivery_id, birth_weight, birth_length_cm, head_circumference_cm,
                                apgar_score_1min, apgar_score_5min, congenital_abnormality, abnormality_details,
                                vitamin_k_given, eye_care_given, cord_care_given, skin_to_skin_care,
                                discharge_date, breastfeeding_established, remarks)
VALUES
(1,1,3.20,50.00,34.00,8,9,FALSE,NULL,TRUE,TRUE,TRUE,TRUE,'2026-01-12',TRUE,'Healthy newborn'),
(2,2,3.10,51.00,35.00,7,9,FALSE,NULL,TRUE,TRUE,TRUE,TRUE,'2026-02-18',TRUE,'Healthy newborn after caesarean'),
(3,3,2.80,49.00,33.50,8,9,FALSE,NULL,TRUE,TRUE,TRUE,TRUE,'2026-03-13',TRUE,'Healthy newborn'),
(4,4,3.50,52.00,35.20,8,10,FALSE,NULL,TRUE,TRUE,TRUE,TRUE,'2026-04-21',TRUE,'Healthy newborn'),
(5,5,2.60,48.50,33.80,7,8,FALSE,NULL,TRUE,TRUE,TRUE,TRUE,'2026-05-09',FALSE,'Breastfeeding support given');

--SAMPLE DATA FOR PART 4: CHILD HEALTH BOOK (5 tables)
--Run these in this order: child_risk_flag, hiv_exposed_followup, growth_record, breastfeeding_record, postnatal_visit_baby.
--Today is 2026-11-30. Age is never stored; it is calculated from the child's date of birth.
--Child ids: 1 Aminata (born 2026-01-10), 2 Mohamed (2026-02-15), 3 Alhaji (2026-03-12), 4 Hawa (2026-04-20), 5 Issa (2026-05-08).
--Child 1 has no risk flag row and child 4 has no growth record, so v_child_summary shows children with and without them.


--SAMPLE DATA FOR TABLE 25: CHILD_RISK_FLAG (one row per child; all birth weights are 2.50 or more, so no low birth weight flag)
INSERT INTO child_risk_flag (child_id, low_birth_weight, birth_interval_less_than_2_years, multiple_birth, teen_parent,
                             single_parent, malnourished_sibling, maternal_death, sibling_death, other_risk_factor)
VALUES
(2,FALSE,FALSE,FALSE,FALSE,FALSE,FALSE,FALSE,FALSE,'Mother has diabetes'),
(3,FALSE,FALSE,FALSE,FALSE,FALSE,FALSE,FALSE,FALSE,'Mother has sickle cell'),
(4,FALSE,FALSE,FALSE,FALSE,FALSE,TRUE,FALSE,FALSE,'Mother has hypertension'),
(5,FALSE,FALSE,FALSE,FALSE,TRUE,FALSE,FALSE,FALSE,'Red MUAC found on 4 November 2026, nutrition support needed');


--SAMPLE DATA FOR TABLE 26: HIV_EXPOSED_FOLLOWUP (sensitive: care givers only; one row per child)
--ART start is never before the ART referral date.
INSERT INTO hiv_exposed_followup (child_id, pcr_test_date, pcr_result, rapid_test_9_months_date, rapid_test_9_months_result,
                                  rapid_test_18_months_date, rapid_test_18_months_result, cotrimoxazole_given,
                                  art_referral_date, art_start_date, remarks)
VALUES
(1,'2026-02-25','Negative','2026-10-10','Negative',NULL,NULL,TRUE,NULL,NULL,'Negative at 9 months, continue follow-up'),
(2,'2026-04-01','Negative','2026-11-15','Negative',NULL,NULL,TRUE,NULL,NULL,'Continue follow-up to 18 months'),
(3,'2026-04-25','Positive',NULL,NULL,NULL,NULL,TRUE,'2026-05-02','2026-05-10','Referred and started on ART'),
(4,'2026-06-01','Negative',NULL,NULL,NULL,NULL,TRUE,NULL,NULL,'9 month rapid test not yet due'),
(5,'2026-06-20','Negative',NULL,NULL,NULL,NULL,TRUE,NULL,NULL,'Repeat testing as scheduled');


--SAMPLE DATA FOR TABLE 27: GROWTH_RECORD (no age column; one record per child per date)
--Caregivers: 5 Nurse, 14 Paediatrician, 15 Community Health Worker. Child 4 has no growth record.
--Child 5's record of 2026-11-04 matches appointment 11 and its referral (Red MUAC).
INSERT INTO growth_record (child_id, caregiver_id, record_date, weight_kg, height_cm,
                           weight_for_height_zscore, weight_for_age_zscore, muac_status, oedema, remarks, next_visit_date)
VALUES
(1,15,'2026-04-10',6.10,60.50,0.10,0.00,'Green',FALSE,'Growing well','2026-07-10'),
(1,15,'2026-07-10',7.90,67.00,0.20,-0.10,'Green',FALSE,'Growing well, started complementary feeding','2026-10-20'),
(1,15,'2026-10-20',8.60,70.50,0.20,-0.10,'Green',FALSE,'Growing well','2026-11-20'),
(2,5,'2026-05-15',5.90,59.50,-0.20,-0.30,'Green',FALSE,'Normal growth','2026-08-15'),
(2,5,'2026-10-15',8.00,68.00,-0.30,-0.50,'Green',FALSE,'Normal growth','2026-11-15'),
(3,15,'2026-06-14',5.40,59.00,-1.20,-1.30,'Green',FALSE,'Recovering from diarrhoea','2026-10-12'),
(3,15,'2026-10-12',6.50,64.00,-1.80,-1.90,'Yellow',FALSE,'Weight is low, feeding advice given','2026-11-12'),
(5,5,'2026-06-08',3.90,52.00,-0.50,-0.60,'Green',FALSE,'Small baby, breastfeeding support continued','2026-10-05'),
(5,14,'2026-11-04',5.80,60.00,-2.40,-2.60,'Red',FALSE,'Severe wasting, referred for nutrition support','2026-11-11');


--SAMPLE DATA FOR TABLE 28: BREASTFEEDING_RECORD (by month; never both exclusive and complementary in the same month)
INSERT INTO breastfeeding_record (child_id, month_number, exclusive_breastfeeding, complementary_feeding_started,
                                  feeding_remarks, recorded_date)
VALUES
(1,1,TRUE,FALSE,'Exclusive breastfeeding going well','2026-02-10'),
(1,3,TRUE,FALSE,'Feeds on demand','2026-04-10'),
(1,6,FALSE,TRUE,'Started pap and mashed vegetables with breast milk','2026-07-10'),
(1,9,FALSE,TRUE,'Eating family foods three times a day with breast milk','2026-10-10'),
(2,1,TRUE,FALSE,'Exclusive breastfeeding going well','2026-03-15'),
(2,4,TRUE,FALSE,'Exclusive breastfeeding, no other food','2026-06-15'),
(2,6,FALSE,TRUE,'Complementary foods started with breast milk','2026-08-15'),
(3,1,TRUE,FALSE,'Exclusive breastfeeding after mild jaundice','2026-04-12'),
(3,3,TRUE,FALSE,'Exclusive breastfeeding going well','2026-06-12'),
(3,6,FALSE,TRUE,'Complementary feeding started, weight is low','2026-09-12'),
(4,1,TRUE,FALSE,'Good attachment','2026-05-20'),
(4,2,TRUE,FALSE,'Feeds on demand with good attachment','2026-06-20'),
(5,1,TRUE,FALSE,'Mother counselled on exclusive breastfeeding','2026-06-08'),
(5,5,TRUE,FALSE,'Still exclusively breastfed, nutrition support planned','2026-10-08'),
(5,6,FALSE,TRUE,'Complementary feeding started after nutrition counselling','2026-11-08');


--SAMPLE DATA FOR TABLE 29: POSTNATAL_VISIT_BABY (one row per child per visit number)
--Caregivers: 2 Doctor, 3 Midwife, 5 Nurse. Next visit is never before the visit date.
INSERT INTO postnatal_visit_baby (child_id, visit_number, visit_date, heart_rate, respiratory_rate, temperature,
                                  breastfeeding_established, jaundice_status, head_status, eye_status, abdomen_status,
                                  hip_status, back_status, cord_status, skin_status, dbs_test_done, remarks,
                                  caregiver_id, next_visit_date)
VALUES
(1,1,'2026-01-11',140,42,36.8,TRUE,'None','Normal','Normal','Normal','Normal','Normal','Clean and dry','Normal',TRUE,'Healthy newborn',2,'2026-01-17'),
(1,2,'2026-01-17',138,40,36.7,TRUE,'None','Normal','Normal','Normal','Normal','Normal','Cord separated','Normal',FALSE,'Gaining weight, cord separated',3,'2026-02-21'),
(1,3,'2026-02-21',136,38,36.7,TRUE,'None','Normal','Normal','Normal','Normal','Normal','Healed','Normal',FALSE,'Six week check normal',5,'2026-03-21'),
(2,1,'2026-02-16',138,40,36.7,TRUE,'None','Normal','Normal','Normal','Normal','Normal','Clean and dry','Normal',TRUE,'Healthy newborn after caesarean',3,'2026-02-22'),
(2,2,'2026-02-22',140,41,36.8,TRUE,'None','Normal','Normal','Normal','Normal','Normal','Cord separated','Normal',FALSE,'Feeding well',3,'2026-03-29'),
(3,1,'2026-03-13',142,44,36.9,TRUE,'Mild','Normal','Normal','Normal','Normal','Normal','Clean and dry','Normal',FALSE,'Mild jaundice, sunlight advice given',2,'2026-03-16'),
(3,2,'2026-03-16',140,42,36.8,TRUE,'None','Normal','Normal','Normal','Normal','Normal','Cord separated','Normal',TRUE,'Jaundice cleared',2,'2026-05-01'),
(4,1,'2026-04-21',136,40,36.6,TRUE,'None','Normal','Normal','Normal','Normal','Normal','Clean and dry','Normal',TRUE,'Normal examination',3,'2026-04-27'),
(5,1,'2026-05-09',145,46,36.8,FALSE,'None','Normal','Normal','Normal','Normal','Normal','Clean and dry','Normal',FALSE,'Breastfeeding support given',2,'2026-05-12'),
(5,2,'2026-05-12',142,44,36.8,TRUE,'None','Normal','Normal','Normal','Normal','Normal','Cord separated','Normal',TRUE,'Breastfeeding now established',5,'2026-06-08');


--SAMPLE DATA FOR PART 5: VACCINATION (3 tables)
--Run these in this order: vaccine, vaccine_schedule, vaccination_record.


--SAMPLE DATA FOR TABLE 30: VACCINE (ids 1 to 5 in this order)
INSERT INTO vaccine (vaccine_name, alternative_name, vaccine_category, maximum_doses, description)
VALUES
('BCG','Bacillus Calmette-Guerin','Routine',1,'Protects against severe forms of tuberculosis'),
('OPV','Oral Polio Vaccine','Routine',4,'Protects against polio'),
('Pentavalent','DPT-HepB-Hib','Routine',3,'Protects against diphtheria, pertussis, tetanus, hepatitis B and Hib'),
('PCV','Pneumococcal Conjugate Vaccine','Routine',3,'Protects against pneumococcal disease'),
('Measles-Rubella','MR','Routine',2,'Protects against measles and rubella');


--SAMPLE DATA FOR TABLE 31: VACCINE_SCHEDULE (13 rows; ids 1 to 5 are dose 1, ids 6 to 13 are the later doses)
--Ids: 1 BCG d1 | 2 OPV d1 | 3 Pentavalent d1 | 4 PCV d1 | 5 MR d1 | 6 OPV d2 | 7 OPV d3 | 8 OPV d4
--     9 Pentavalent d2 | 10 Pentavalent d3 | 11 PCV d2 | 12 PCV d3 | 13 MR d2
INSERT INTO vaccine_schedule (vaccine_id, dose_number, recommended_age_days, minimum_gap_days, description)
VALUES
(1,1,0,NULL,'Given at birth'),
(2,1,42,NULL,'Given at 6 weeks'),
(3,1,42,NULL,'Given at 6 weeks'),
(4,1,42,NULL,'Given at 6 weeks'),
(5,1,270,NULL,'Given at 9 months'),
(2,2,70,28,'OPV dose 2 at 10 weeks'),
(2,3,98,28,'OPV dose 3 at 14 weeks'),
(2,4,270,28,'OPV dose 4 at 9 months'),
(3,2,70,28,'Pentavalent dose 2 at 10 weeks'),
(3,3,98,28,'Pentavalent dose 3 at 14 weeks'),
(4,2,70,28,'PCV dose 2 at 10 weeks'),
(4,3,98,28,'PCV dose 3 at 14 weeks'),
(5,2,540,180,'Measles-Rubella dose 2 at 18 months');


--SAMPLE DATA FOR TABLE 32: VACCINATION_RECORD (26 rows, all for children; the vaccination views only count 'Administered')
--Ids 1 to 12  : Child 1, ALL 12 doses due so far given         -> Fully vaccinated
--Ids 13 to 19 : Child 2, 6 of 12 due doses given, MR requested -> Partially vaccinated
--Ids 20 to 22 : Child 3, 2 of 10 due doses given, 1 Approved   -> Partially vaccinated
--Ids 23 to 25 : Child 4, 2 of 10 due doses given, 1 Cancelled  -> Partially vaccinated
--Id 26        : Child 5, nothing given, 1 Requested           -> Not vaccinated
--Care givers: 5 Nurse, 15 Community Health Worker (the vaccination appointment types are handled by these two).
--Child 1 has already received the maximum doses of BCG (1) and OPV (4): use it for the bad-dose rollback demo.
--Id 11 matches appointment 7 (Measles-Rubella given on 2026-10-15 by Joseph Mansaray, user 15).
--Requested, Approved and Cancelled rows have no date or care giver yet, so they never hide a due dose.
INSERT INTO vaccination_record (child_id, vaccine_id, schedule_id, administered_date, next_visit_date, batch_number,
                                administered_by, facility_id, observation_notes, dose_number_given, administration_status)
VALUES
(1,1,1,'2026-01-10','2026-02-21','BCG2026-001',5,1,'Given at birth, no reaction',1,'Administered'),
(1,2,2,'2026-02-21','2026-03-21','OPV2026-004',5,3,'No reaction',1,'Administered'),
(1,3,3,'2026-02-21','2026-03-21','PEN2026-005',5,3,'No reaction',1,'Administered'),
(1,4,4,'2026-02-21','2026-03-21','PCV2026-003',5,3,'No reaction',1,'Administered'),
(1,2,6,'2026-03-21','2026-04-18','OPV2026-009',5,3,'No reaction',2,'Administered'),
(1,3,9,'2026-03-21','2026-04-18','PEN2026-010',5,3,'No reaction',2,'Administered'),
(1,4,11,'2026-03-21','2026-04-18','PCV2026-007',5,3,'No reaction',2,'Administered'),
(1,2,7,'2026-04-18','2026-10-07','OPV2026-013',5,3,'No reaction',3,'Administered'),
(1,3,10,'2026-04-18','2026-10-07','PEN2026-014',5,3,'No reaction',3,'Administered'),
(1,4,12,'2026-04-18','2026-10-07','PCV2026-011',5,3,'No reaction',3,'Administered'),
(1,5,5,'2026-10-15',NULL,'MR2026-014',15,3,'No reaction',1,'Administered'),
(1,2,8,'2026-10-15',NULL,'OPV2026-031',15,3,'No reaction',4,'Administered'),
(2,1,1,'2026-02-15','2026-03-29','BCG2026-003',5,2,'No reaction',1,'Administered'),
(2,2,2,'2026-03-29','2026-04-27','OPV2026-006',5,2,'No reaction',1,'Administered'),
(2,3,3,'2026-03-29','2026-04-27','PEN2026-007',5,2,'No reaction',1,'Administered'),
(2,4,4,'2026-03-29','2026-04-27','PCV2026-005',5,2,'No reaction',1,'Administered'),
(2,2,6,'2026-04-27','2026-05-24','OPV2026-016',15,2,'No reaction',2,'Administered'),
(2,3,9,'2026-04-27','2026-05-24','PEN2026-017',15,2,'No reaction',2,'Administered'),
(2,5,5,NULL,NULL,NULL,NULL,NULL,'Mother requested the 9 month vaccine from the dashboard',NULL,'Requested'),
(3,1,1,'2026-03-12','2026-04-23','BCG2026-005',5,5,'Given at birth, no reaction',1,'Administered'),
(3,2,2,'2026-05-01','2026-05-29','OPV2026-021',5,5,'No reaction',1,'Administered'),
(3,3,3,NULL,NULL,NULL,NULL,5,'Approved by the receptionist, waiting for the visit',NULL,'Approved'),
(4,1,1,'2026-04-20','2026-06-01','BCG2026-008',15,4,'Given at birth, no reaction',1,'Administered'),
(4,4,4,'2026-06-10','2026-07-08','PCV2026-009',15,4,'Mild fever for one day',1,'Administered'),
(4,5,5,NULL,NULL,NULL,NULL,NULL,'Request declined: the vaccine is not due yet',NULL,'Cancelled'),
(5,3,3,NULL,NULL,NULL,NULL,NULL,'Requested by the mother, not yet approved',NULL,'Requested');


--SAMPLE DATA FOR PART 6: SECURITY AND SYSTEM MANAGEMENT (7 tables)
--Run these in this order: audit_log, activity_log, staff_registration_request, edit_code,
--profile_change_request, account_status_log, system_settings.
--Today is 2026-11-30. User ids: 1 admin, 2 doctor, 3 midwife, 4 receptionist, 5 nurse, 14 paediatrician, 15 CHW,
--16 to 18 pending staff, 19 declined staff. Patient users: 6, 7, 8, 9, 10, 11, 12, 13.
--Patient ids: 1 Franklina, 2 Fatim, 3 Jariatu, 4 Lisa, 5 Patricia, 6 Mabinty, 7 Isata, 8 Kadiatu.


--SAMPLE DATA FOR TABLE 33: AUDIT_LOG
--These rows are typed by hand so the audit screen has history. Create the audit triggers AFTER loading
--the sample data; from then on the triggers fill this table themselves.
INSERT INTO audit_log (user_id, action_performed, table_affected, record_id, action_date, old_value, new_value)
VALUES
(1,'UPDATE','user_account',11,'2026-10-20 10:15:00','marital_status=Married','marital_status=Single'),
(1,'UPDATE','user_account',13,'2026-11-29 09:40:00','date_of_birth=1994-09-03','date_of_birth=1994-03-09'),
(1,'UPDATE','user_account',5,'2026-09-10 08:00:00','account_status=active','account_status=suspended'),
(1,'UPDATE','user_account',5,'2026-09-17 08:00:00','account_status=suspended','account_status=active'),
(4,'INSERT','patient',8,'2026-11-28 16:30:00',NULL,'Kadiatu Turay registered after emergency treatment'),
(4,'UPDATE','appointment',1,'2026-11-21 11:00:00','appointment_status=Scheduled','appointment_status=Rescheduled'),
(4,'UPDATE','appointment',18,'2026-11-27 16:30:00','caregiver_id=2','caregiver_id=14'),
(9,'UPDATE','appointment',8,'2026-11-04 16:00:00','appointment_status=Scheduled','appointment_status=Cancelled'),
(2,'UPDATE','appointment',12,'2026-11-28 15:10:00','appointment_status=Scheduled','appointment_status=Referred'),
(1,'UPDATE','edit_code',1,'2026-11-09 08:52:00','code_status=Requested','code_status=Approved');


--SAMPLE DATA FOR TABLE 34: ACTIVITY_LOG (logins, logouts, book views and other activities)
INSERT INTO activity_log (user_id, activity_type, activity_description, activity_time, ip_address)
VALUES
(2,'Login','Doctor logged in','2026-11-30 07:55:00','192.168.1.21'),
(1,'Login','Admin logged in with the portal code','2026-11-30 08:30:00','192.168.1.10'),
(4,'Login','Receptionist logged in','2026-11-30 08:45:00','192.168.1.12'),
(6,'Login','Patient logged in','2026-11-30 09:05:00','10.0.0.15'),
(4,'Request View Code','Asked the admin for a view code for the book of Isata Mansaray','2026-11-30 09:10:00','192.168.1.12'),
(1,'Approve View Code','Approved a view code for the book of Lisa Wurie','2026-11-30 09:30:00','192.168.1.10'),
(10,'Request Arrival Code','Requested an arrival code for the blood pressure review','2026-11-30 13:35:00','10.0.0.22'),
(3,'View Book','Viewed the book of Mabinty Conteh with an approved edit code','2026-11-09 08:55:00','192.168.1.22'),
(3,'Edit Book','Saved antenatal visit 3 for Mabinty Conteh','2026-11-09 09:30:00','192.168.1.22'),
(2,'View Child Record','Viewed the record of child CH001','2026-11-26 10:00:00','192.168.1.21'),
(3,'View Vaccination History','Viewed the vaccination history of child CH002','2026-11-26 11:00:00','192.168.1.22'),
(2,'View HIV Follow-up','Viewed the HIV follow-up of child CH003','2026-11-26 11:30:00','192.168.1.21'),
(9,'Cancel Appointment','Cancelled the growth monitoring of child CH003','2026-11-04 16:00:00','10.0.0.30'),
(4,'Register Patient','Registered Kadiatu Turay (MCH-000008) after emergency treatment','2026-11-28 16:30:00','192.168.1.12'),
(1,'Logout','Admin logged out','2026-11-30 12:00:00','192.168.1.10');


--SAMPLE DATA FOR TABLE 35: STAFF_REGISTRATION_REQUEST
--Users 16, 17 and 18 stay Pending for sp_approve_staff_registration. User 19 was declined.
--The decline reason is for the admin only; the applicant sees a fixed message.
INSERT INTO staff_registration_request (user_id, request_status, request_date, reviewed_by, review_date, decline_reason)
VALUES
(2,'Approved','2025-06-01 09:00:00',1,'2025-06-02 10:00:00',NULL),
(3,'Approved','2025-06-01 09:30:00',1,'2025-06-02 10:05:00',NULL),
(4,'Approved','2025-06-01 10:00:00',1,'2025-06-02 10:10:00',NULL),
(5,'Approved','2025-06-03 08:30:00',1,'2025-06-04 09:00:00',NULL),
(14,'Approved','2026-09-01 09:00:00',1,'2026-09-02 10:00:00',NULL),
(15,'Approved','2026-09-01 09:30:00',1,'2026-09-02 10:05:00',NULL),
(16,'Pending','2026-11-27 11:00:00',NULL,NULL,NULL),
(17,'Pending','2026-11-28 09:15:00',NULL,NULL,NULL),
(18,'Pending','2026-11-29 14:20:00',NULL,NULL,NULL),
(19,'Declined','2026-11-17 15:00:00',1,'2026-11-18 10:00:00','Incomplete documents');


--SAMPLE DATA FOR TABLE 36: EDIT_CODE
--Covers: Used (admin approved), Used (auto approved, "Admin away"), Declined, view code Approved,
--view code Requested, edit code Approved with 4 failed attempts, and an edit code Requested.
--Row 1 matches appointment 3, row 3 matches appointment 12 (Kadiatu's emergency).
INSERT INTO edit_code (patient_id, requested_by, appointment_id, purpose, code, code_status, auto_approved,
                       approved_by, failed_attempts, created_at, decided_at, used_at)
VALUES
(6,3,3,'edit','5172','Used',FALSE,1,0,'2026-11-09 08:50:00','2026-11-09 08:52:00','2026-11-09 08:55:00'),
(2,2,NULL,'edit',NULL,'Declined',FALSE,1,0,'2026-11-22 10:00:00','2026-11-22 10:20:00',NULL),
(8,2,12,'edit','9034','Used',TRUE,NULL,0,'2026-11-28 14:40:00','2026-11-28 14:40:00','2026-11-28 14:45:00'),
(7,4,NULL,'view',NULL,'Requested',FALSE,NULL,0,'2026-11-30 09:10:00',NULL,NULL),
(4,4,NULL,'view','3318','Approved',FALSE,1,0,'2026-11-30 09:20:00','2026-11-30 09:30:00',NULL),
(3,3,NULL,'edit','2750','Approved',FALSE,1,4,'2026-11-27 10:00:00','2026-11-27 10:05:00',NULL),
(6,3,4,'edit',NULL,'Requested',FALSE,NULL,0,'2026-11-30 10:00:00',NULL,NULL);


--SAMPLE DATA FOR TABLE 37: PROFILE_CHANGE_REQUEST
--Approved requests match the current user_account data. Pending ones feed the admin's Profile Change Requests screen.
INSERT INTO profile_change_request (user_id, submitted_by, field_name, old_value, new_value, reason,
                                    request_status, reviewed_by, decline_reason, created_at, reviewed_at)
VALUES
(11,4,'marital_status','Married','Single','Wrong answer entered at registration','Approved',1,NULL,'2026-10-19 14:00:00','2026-10-20 10:15:00'),
(13,4,'date_of_birth','1994-09-03','1994-03-09','Day and month were swapped when she was registered after the emergency','Approved',1,NULL,'2026-11-28 17:00:00','2026-11-29 09:40:00'),
(3,3,'licence_number','MID-SL-0001','MID-SL-0010','Licence was renewed with a new number','Pending',NULL,NULL,'2026-11-29 11:00:00',NULL),
(9,4,'contact_person','Amadu Kamara (Father)','Mohamed Kargbo (Brother)','Her father has moved away and cannot be reached','Pending',NULL,NULL,'2026-11-30 08:50:00',NULL),
(8,8,'date_of_birth','1999-02-14','1998-02-14','Wants it to match her old documents','Declined',1,'No supporting document was provided','2026-11-15 10:00:00','2026-11-16 09:00:00');


--SAMPLE DATA FOR TABLE 38: ACCOUNT_STATUS_LOG
--Suspended needs a reason. User 5 was suspended and then reinstated, which matches audit_log.
INSERT INTO account_status_log (user_id, action, reason, done_by, created_at)
VALUES
(2,'Approved',NULL,1,'2025-06-02 10:00:00'),
(3,'Approved',NULL,1,'2025-06-02 10:05:00'),
(4,'Approved',NULL,1,'2025-06-02 10:10:00'),
(5,'Approved',NULL,1,'2025-06-04 09:00:00'),
(14,'Approved',NULL,1,'2026-09-02 10:00:00'),
(15,'Approved',NULL,1,'2026-09-02 10:05:00'),
(5,'Suspended','Repeated absence without notice',1,'2026-09-10 08:00:00'),
(5,'Reinstated','Explained the absence and returned to duty',1,'2026-09-17 08:00:00'),
(19,'Declined','Incomplete documents',1,'2026-11-18 10:00:00');


--SAMPLE DATA FOR TABLE 39: SYSTEM_SETTINGS (always exactly one row)
--Defaults: late after 5 minutes, missed after 120, reassign after 60, arrival code 30 minutes before,
--code expires after 10 minutes, lock out after 4 wrong attempts for 5 minutes. demo_clock_offset is 0 for now.
INSERT INTO system_settings (setting_id, auto_approve_edit_codes, hospital_phone, late_grace_minutes, missed_after_minutes,
                             reassign_after_minutes, arrival_code_minutes_before, code_expiry_minutes, max_attempts,
                             lockout_minutes, demo_clock_offset, updated_by)
VALUES
(1,FALSE,'+23276000001',5,120,60,30,10,4,5,INTERVAL '0 seconds',1);



--SECTION 4 VIEWS (5)

-- VIEW 1: VACCINATED_CHILDREN_VIEW
-- Children with at least one ADMINISTERED vaccine (sample data: children 1 to 4)
CREATE OR REPLACE VIEW vaccinated_children_view AS
SELECT c.child_id,
       c.registration_number,
       c.child_name,
       c.sex,
       c.date_of_birth,
       (CURRENT_DATE - c.date_of_birth)          AS age_days,
       u.first_name || ' ' || u.last_name        AS mother_name,
       COUNT(vr.vaccination_record_id)           AS doses_given,
       MIN(vr.administered_date)                 AS first_dose_date,
       MAX(vr.administered_date)                 AS last_dose_date
FROM child c
JOIN patient p        ON p.patient_id = c.patient_id
JOIN user_account u   ON u.user_id    = p.user_id
JOIN vaccination_record vr
                      ON vr.child_id = c.child_id
                     AND vr.administration_status = 'Administered'
GROUP BY c.child_id, u.user_id;


-- VIEW 2: UNVACCINATED_CHILDREN_VIEW
-- Children with NO administered vaccine (sample data: child 5; its Requested row does not count)
CREATE OR REPLACE VIEW unvaccinated_children_view AS
SELECT c.child_id,
       c.registration_number,
       c.child_name,
       c.sex,
       c.date_of_birth,
       (CURRENT_DATE - c.date_of_birth)          AS age_days,
       u.first_name || ' ' || u.last_name        AS mother_name,
       u.phone_number                            AS mother_phone
FROM child c
JOIN patient p        ON p.patient_id = c.patient_id
JOIN user_account u   ON u.user_id    = p.user_id
WHERE NOT EXISTS (
    SELECT 1
    FROM vaccination_record vr
    WHERE vr.child_id = c.child_id
      AND vr.administration_status = 'Administered'
);


-- VIEW 3: CHILD_VACCINATION_STATUS_VIEW
-- Every child with doses due (from the child's age and vaccine_schedule), doses given and a status.
-- Sample data: child 1 Fully | children 2, 3, 4 Partially | child 5 Not vaccinated
CREATE OR REPLACE VIEW child_vaccination_status_view AS
SELECT c.child_id,
       c.registration_number,
       c.child_name,
       c.date_of_birth,
       (CURRENT_DATE - c.date_of_birth)          AS age_days,
       u.first_name || ' ' || u.last_name        AS mother_name,
       due.doses_due,
       given.doses_given,
       CASE
           WHEN given.doses_given = 0                THEN 'Not vaccinated'
           WHEN given.doses_given >= due.doses_due   THEN 'Fully vaccinated'
           ELSE 'Partially vaccinated'
       END                                       AS vaccination_status
FROM child c
JOIN patient p        ON p.patient_id = c.patient_id
JOIN user_account u   ON u.user_id    = p.user_id
CROSS JOIN LATERAL (
    SELECT COUNT(*)::INT AS doses_due
    FROM vaccine_schedule vs
    WHERE vs.recommended_age_days <= (CURRENT_DATE - c.date_of_birth)
) due
CROSS JOIN LATERAL (
    SELECT COUNT(DISTINCT vr.schedule_id)::INT AS doses_given
    FROM vaccination_record vr
    WHERE vr.child_id = c.child_id
      AND vr.administration_status = 'Administered'
) given;


-- VIEW 4: UPCOMING_APPOINTMENTS_VIEW
-- All future appointments. Uses the system clock plus demo_clock_offset from system_settings.
CREATE OR REPLACE VIEW upcoming_appointments_view AS
SELECT a.appointment_id,
       a.appointment_date,
       a.room,
       a.appointment_status,
       a.urgency,
       atp.type_name                             AS appointment_type,
       CASE WHEN a.patient_id IS NOT NULL THEN 'Mother' ELSE 'Child' END AS appointment_for,
       COALESCE(mu.first_name || ' ' || mu.last_name,
                cu.first_name || ' ' || cu.last_name)            AS mother_name,
       ch.child_name,
       cg.first_name || ' ' || cg.last_name      AS caregiver_name,
       pt.type_name                              AS caregiver_type,
       f.facility_name,
       a.issue_description
FROM appointment a
JOIN appointment_type atp       ON atp.appointment_type_id = a.appointment_type_id
LEFT JOIN patient mp            ON mp.patient_id  = a.patient_id
LEFT JOIN user_account mu       ON mu.user_id     = mp.user_id
LEFT JOIN child ch              ON ch.child_id    = a.child_id
LEFT JOIN patient cp            ON cp.patient_id  = ch.patient_id
LEFT JOIN user_account cu       ON cu.user_id     = cp.user_id
LEFT JOIN user_account cg       ON cg.user_id     = a.caregiver_id
LEFT JOIN provider_type pt      ON pt.provider_type_id = cg.provider_type_id
LEFT JOIN facility f            ON f.facility_id  = a.facility_id
WHERE a.appointment_date >= (SELECT LOCALTIMESTAMP + demo_clock_offset
                             FROM system_settings WHERE setting_id = 1)
  AND a.appointment_status IN ('Scheduled','Reassigned','Awaiting Reassignment')
ORDER BY a.appointment_date;


-- VIEW 5: MATERNAL_SUMMARY_VIEW
-- Pregnancy status and ANC visit count for every mother (one row per pregnancy)
CREATE OR REPLACE VIEW maternal_summary_view AS
SELECT p.patient_id,
       u.username,
       u.first_name || ' ' || u.last_name        AS mother_name,
       EXTRACT(YEAR FROM age(CURRENT_DATE, u.date_of_birth))::INT AS age_years,
       pr.pregnancy_id,
       pr.pregnancy_number,
       pr.pregnancy_status,
       pr.first_visit_date,
       pr.estimated_delivery_date,
       CASE
           WHEN pr.pregnancy_status = 'active' AND pr.estimated_delivery_date IS NOT NULL
           THEN GREATEST(0, LEAST(42, 40 - CEIL((pr.estimated_delivery_date - CURRENT_DATE) / 7.0)))::INT
       END                                       AS gestational_weeks,
       COUNT(av.anc_visit_id)                    AS anc_visit_count,
       MAX(av.visit_date)                        AS last_anc_visit
FROM patient p
JOIN user_account u        ON u.user_id      = p.user_id
LEFT JOIN pregnancy pr     ON pr.patient_id  = p.patient_id
LEFT JOIN anc_visit av     ON av.pregnancy_id = pr.pregnancy_id
GROUP BY p.patient_id, u.user_id, pr.pregnancy_id;


--SECTION 5 INDEXES (5)

-- Search a patient by phone (phone is stored in user_account, so this covers patient accounts only)
CREATE INDEX IF NOT EXISTS idx_patient_phone
    ON user_account (phone_number) WHERE role = 'patient';

-- Find a mother's children quickly
CREATE INDEX IF NOT EXISTS idx_child_patient
    ON child (patient_id);

-- Search appointments by date
CREATE INDEX IF NOT EXISTS idx_appointment_date
    ON appointment (appointment_date);

-- Search a patient's appointments
CREATE INDEX IF NOT EXISTS idx_appointment_patient
    ON appointment (patient_id);

-- Search a child's vaccination history
CREATE INDEX IF NOT EXISTS idx_vaccination_child
    ON vaccination_record (child_id);
	


--SECTION 6 STORED PROCEDURES (6)

-- PROCEDURE 1: SP_REGISTER_PATIENT
-- Creates contact_person + user_account + patient. Generates the next MCH-000000 username.
CREATE OR REPLACE PROCEDURE sp_register_patient(
    p_cp_full_name        VARCHAR,
    p_cp_relationship     VARCHAR,
    p_cp_date_of_birth    DATE,
    p_cp_phone            VARCHAR,
    p_cp_occupation       VARCHAR,
    p_cp_education        VARCHAR,
    p_cp_address          TEXT,
    p_first_name          VARCHAR,
    p_last_name           VARCHAR,
    p_date_of_birth       DATE,
    p_gender              VARCHAR,
    p_marital_status      VARCHAR,
    p_address             TEXT,
    p_phone_number        VARCHAR,
    p_email               VARCHAR,
    p_password            TEXT,
    p_facility_id         INT,
    p_religion            VARCHAR,
    p_educational_status  VARCHAR,
    p_occupation          VARCHAR,
    p_district            VARCHAR,
    p_chiefdom            VARCHAR,
    p_town                VARCHAR,
    p_children_declared   INT,
    p_pregnancy_answer    VARCHAR,
    p_created_by          INT,            -- receptionist user_id, or NULL for self sign-up
    INOUT p_username      VARCHAR,        -- pass NULL, returns the new MCH- ID
    INOUT p_patient_id    INT             -- pass NULL, returns the new patient_id
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_cp_id   INT;
    v_user_id INT;
    v_next    INT;
BEGIN
    IF p_address IS NULL OR btrim(p_address) = '' THEN
        RAISE EXCEPTION 'A patient must have an address';
    END IF;

    IF p_created_by IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM user_account
        WHERE user_id = p_created_by AND role = 'receptionist' AND account_status = 'active') THEN
        RAISE EXCEPTION 'created_by must be an active receptionist';
    END IF;

    -- Generate the next patient ID (lock so two registrations cannot get the same number)
    PERFORM pg_advisory_xact_lock(hashtext('mchms_patient_username'));
    SELECT COALESCE(MAX(substring(username FROM 5)::INT), 0) + 1
      INTO v_next
      FROM user_account WHERE role = 'patient';
    p_username := 'MCH-' || lpad(v_next::TEXT, 6, '0');

    INSERT INTO contact_person (full_name, relationship, date_of_birth, phone_number,
                                occupation, educational_status, address)
    VALUES (p_cp_full_name, p_cp_relationship, p_cp_date_of_birth, p_cp_phone,
            p_cp_occupation, p_cp_education, p_cp_address)
    RETURNING contact_person_id INTO v_cp_id;

    INSERT INTO user_account (facility_id, contact_person_id, username, password_hash, role,
                              first_name, last_name, date_of_birth, gender, marital_status,
                              address, phone_number, email, account_status, created_by)
    VALUES (p_facility_id, v_cp_id, p_username, crypt(p_password, gen_salt('bf')), 'patient',
            p_first_name, p_last_name, p_date_of_birth, p_gender, p_marital_status,
            p_address, p_phone_number, p_email, 'active', p_created_by)
    RETURNING user_id INTO v_user_id;

    INSERT INTO patient (user_id, created_by, religion, educational_status, occupation,
                         district, chiefdom, town, children_declared, pregnancy_answer)
    VALUES (v_user_id, p_created_by, p_religion, p_educational_status, p_occupation,
            p_district, p_chiefdom, p_town,
            COALESCE(p_children_declared, 0), COALESCE(p_pregnancy_answer, 'No'))
    RETURNING patient_id INTO p_patient_id;
END;
$$;


-- PROCEDURE 2: SP_BOOK_APPOINTMENT
-- Creates an appointment REQUEST (status 'Requested'); the receptionist schedules it later.
-- Give EITHER p_patient_id OR p_child_id, never both.
CREATE OR REPLACE PROCEDURE sp_book_appointment(
    p_patient_id          INT,
    p_child_id            INT,
    p_appointment_type_id INT,
    p_urgency             VARCHAR,
    p_issue_description   TEXT,
    p_is_emergency        BOOLEAN,
    INOUT p_appointment_id INT            -- pass NULL, returns the new appointment_id
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_urgency VARCHAR;
BEGIN
    IF (p_patient_id IS NULL) = (p_child_id IS NULL) THEN
        RAISE EXCEPTION 'An appointment belongs to the mother OR to one child, give exactly one';
    END IF;

    IF p_patient_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM patient WHERE patient_id = p_patient_id AND is_active) THEN
        RAISE EXCEPTION 'Patient % not found or not active', p_patient_id;
    END IF;

    IF p_child_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM child WHERE child_id = p_child_id AND is_active) THEN
        RAISE EXCEPTION 'Child % not found or not active', p_child_id;
    END IF;

    IF NOT EXISTS (SELECT 1 FROM appointment_type
                   WHERE appointment_type_id = p_appointment_type_id AND is_active) THEN
        RAISE EXCEPTION 'Appointment type % not found or not active', p_appointment_type_id;
    END IF;

    -- An emergency is always urgent
    v_urgency := CASE WHEN COALESCE(p_is_emergency, FALSE) THEN 'Urgent'
                      ELSE COALESCE(p_urgency, 'Routine') END;

    INSERT INTO appointment (patient_id, child_id, appointment_type_id, urgency,
                             issue_description, is_emergency)
    VALUES (p_patient_id, p_child_id, p_appointment_type_id, v_urgency,
            p_issue_description, COALESCE(p_is_emergency, FALSE))
    RETURNING appointment_id INTO p_appointment_id;
END;
$$;


-- PROCEDURE 3: SP_GENERATE_ARRIVAL_CODE
-- The receptionist answers a 'Requested' arrival_code row with a random 4-digit code.
CREATE OR REPLACE PROCEDURE sp_generate_arrival_code(
    p_arrival_code_id INT,
    p_receptionist_id INT,
    INOUT p_code      VARCHAR             -- pass NULL, returns the 4-digit code
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_code_status VARCHAR;
    v_appt_status VARCHAR;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM user_account
                   WHERE user_id = p_receptionist_id AND role = 'receptionist'
                     AND account_status = 'active') THEN
        RAISE EXCEPTION 'Only an active receptionist can generate an arrival code';
    END IF;

    SELECT ac.code_status, a.appointment_status
      INTO v_code_status, v_appt_status
      FROM arrival_code ac
      JOIN appointment a ON a.appointment_id = ac.appointment_id
     WHERE ac.arrival_code_id = p_arrival_code_id
       FOR UPDATE OF ac;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Arrival code request % not found', p_arrival_code_id;
    END IF;
    IF v_code_status <> 'Requested' THEN
        RAISE EXCEPTION 'This request is already %', v_code_status;
    END IF;
    IF v_appt_status NOT IN ('Scheduled','Reassigned') THEN
        RAISE EXCEPTION 'An arrival code cannot be generated for an appointment that is %', v_appt_status;
    END IF;

    p_code := lpad(floor(random() * 10000)::INT::TEXT, 4, '0');

    UPDATE arrival_code
       SET code = p_code,
           code_status = 'Generated',
           generated_by = p_receptionist_id,
           generated_at = CURRENT_TIMESTAMP
     WHERE arrival_code_id = p_arrival_code_id;
END;
$$;


-- PROCEDURE 4: SP_APPROVE_STAFF_REGISTRATION
CREATE OR REPLACE PROCEDURE sp_approve_staff_registration(
    p_request_id     INT,
    p_admin_id       INT,
    p_decision       VARCHAR,
    p_decline_reason TEXT
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_user_id  INT;
    v_status   VARCHAR;
    v_decision VARCHAR := initcap(btrim(p_decision));
BEGIN
    IF NOT EXISTS (SELECT 1 FROM user_account
                   WHERE user_id = p_admin_id AND role = 'admin' AND account_status = 'active') THEN
        RAISE EXCEPTION 'Only an active admin can review staff registrations';
    END IF;

    IF v_decision NOT IN ('Approved','Declined') THEN
        RAISE EXCEPTION 'Decision must be Approved or Declined';
    END IF;

    SELECT user_id, request_status INTO v_user_id, v_status
      FROM staff_registration_request
     WHERE request_id = p_request_id
       FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Staff registration request % not found', p_request_id;
    END IF;
    IF v_status <> 'Pending' THEN
        RAISE EXCEPTION 'This request was already %', v_status;
    END IF;

    IF v_decision = 'Declined' AND (p_decline_reason IS NULL OR btrim(p_decline_reason) = '') THEN
        RAISE EXCEPTION 'A decline reason is required';
    END IF;

    -- Tell trigger trg_account_status_history who is acting
    PERFORM set_config('mchms.user_id', p_admin_id::TEXT, TRUE);

    UPDATE staff_registration_request
       SET request_status = v_decision,
           reviewed_by    = p_admin_id,
           review_date    = CURRENT_TIMESTAMP,
           decline_reason = CASE WHEN v_decision = 'Declined' THEN p_decline_reason END
     WHERE request_id = p_request_id;

    -- The trigger trg_account_status_history writes the account_status_log row
    UPDATE user_account
       SET account_status = CASE WHEN v_decision = 'Approved' THEN 'active' ELSE 'declined' END
     WHERE user_id = v_user_id;
END;
$$;


-- PROCEDURE 5: SP_APPROVE_PROFILE_CHANGE
-- Admin approves or declines a profile_change_request. On approval the new value is applied to user_account
-- (or to contact_person for field_name = 'contact_person', written as 'Full Name (Relationship)').
CREATE OR REPLACE PROCEDURE sp_approve_profile_change(
    p_request_id     INT,
    p_admin_id       INT,
    p_decision       VARCHAR,
    p_decline_reason TEXT
)
LANGUAGE plpgsql
AS $$
DECLARE
    r          profile_change_request%ROWTYPE;
    v_decision VARCHAR := initcap(btrim(p_decision));
    v_first    VARCHAR;
    v_last     VARCHAR;
    v_type_id  INT;
    v_cp_name  VARCHAR;
    v_cp_rel   VARCHAR;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM user_account
                   WHERE user_id = p_admin_id AND role = 'admin' AND account_status = 'active') THEN
        RAISE EXCEPTION 'Only an active admin can review profile changes';
    END IF;

    IF v_decision NOT IN ('Approved','Declined') THEN
        RAISE EXCEPTION 'Decision must be Approved or Declined';
    END IF;

    SELECT * INTO r FROM profile_change_request WHERE request_id = p_request_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Profile change request % not found', p_request_id;
    END IF;
    IF r.request_status <> 'Pending' THEN
        RAISE EXCEPTION 'This request was already %', r.request_status;
    END IF;

    IF v_decision = 'Declined' THEN
        IF p_decline_reason IS NULL OR btrim(p_decline_reason) = '' THEN
            RAISE EXCEPTION 'A decline reason is required';
        END IF;
    ELSE
        -- Apply the approved change
        IF r.field_name = 'name' THEN
            v_first := split_part(btrim(r.new_value), ' ', 1);
            v_last  := btrim(substr(btrim(r.new_value), length(v_first) + 1));
            IF v_last = '' THEN
                RAISE EXCEPTION 'New name must have a first name and a last name';
            END IF;
            UPDATE user_account SET first_name = v_first, last_name = v_last
             WHERE user_id = r.user_id;

        ELSIF r.field_name = 'date_of_birth' THEN
            UPDATE user_account SET date_of_birth = r.new_value::DATE WHERE user_id = r.user_id;

        ELSIF r.field_name = 'gender' THEN
            UPDATE user_account SET gender = r.new_value WHERE user_id = r.user_id;

        ELSIF r.field_name = 'marital_status' THEN
            UPDATE user_account SET marital_status = r.new_value WHERE user_id = r.user_id;

        ELSIF r.field_name = 'licence_number' THEN
            UPDATE user_account SET licence_number = r.new_value WHERE user_id = r.user_id;

        ELSIF r.field_name = 'caregiver_type' THEN
            SELECT provider_type_id INTO v_type_id
              FROM provider_type WHERE lower(type_name) = lower(btrim(r.new_value));
            IF NOT FOUND THEN
                RAISE EXCEPTION 'Care giver type "%" does not exist', r.new_value;
            END IF;
            UPDATE user_account SET provider_type_id = v_type_id WHERE user_id = r.user_id;

        ELSIF r.field_name = 'contact_person' THEN
            v_cp_name := btrim(regexp_replace(r.new_value, '\s*\(.*\)\s*$', ''));
            v_cp_rel  := substring(r.new_value FROM '\(([^)]*)\)');
            UPDATE contact_person
               SET full_name    = v_cp_name,
                   relationship = COALESCE(v_cp_rel, relationship)
             WHERE contact_person_id = (SELECT contact_person_id FROM user_account
                                        WHERE user_id = r.user_id);
        END IF;
    END IF;

    UPDATE profile_change_request
       SET request_status = v_decision,
           reviewed_by    = p_admin_id,
           reviewed_at    = CURRENT_TIMESTAMP,
           decline_reason = CASE WHEN v_decision = 'Declined' THEN p_decline_reason END
     WHERE request_id = p_request_id;
END;
$$;


-- PROCEDURE 6: SP_CHANGE_ACCOUNT_STATUS
-- p_action = 'Suspend', 'Reactivate' or 'Deactivate'. Suspend and Deactivate need a reason.
CREATE OR REPLACE PROCEDURE sp_change_account_status(
    p_user_id  INT,
    p_action   VARCHAR,
    p_reason   TEXT,
    p_admin_id INT
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_action  VARCHAR := lower(btrim(p_action));
    v_current VARCHAR;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM user_account
                   WHERE user_id = p_admin_id AND role = 'admin' AND account_status = 'active') THEN
        RAISE EXCEPTION 'Only an active admin can change an account status';
    END IF;
    IF p_user_id = p_admin_id THEN
        RAISE EXCEPTION 'An admin cannot change their own account status';
    END IF;

    SELECT account_status INTO v_current FROM user_account WHERE user_id = p_user_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'User % not found', p_user_id;
    END IF;

    -- Tell trigger trg_account_status_history who is acting and why
    PERFORM set_config('mchms.user_id', p_admin_id::TEXT, TRUE);
    PERFORM set_config('mchms.reason', COALESCE(p_reason, ''), TRUE);

    IF v_action = 'suspend' THEN
        IF v_current <> 'active' THEN
            RAISE EXCEPTION 'Only an active account can be suspended (current: %)', v_current;
        END IF;
        IF p_reason IS NULL OR btrim(p_reason) = '' THEN
            RAISE EXCEPTION 'A reason is required to suspend an account';
        END IF;
        UPDATE user_account
           SET account_status = 'suspended', blocked_reason = p_reason,
               blocked_date = CURRENT_TIMESTAMP, blocked_by = p_admin_id, on_duty = FALSE
         WHERE user_id = p_user_id;

    ELSIF v_action = 'reactivate' THEN
        IF v_current NOT IN ('suspended','deactivated') THEN
            RAISE EXCEPTION 'Only a suspended or deactivated account can be reactivated (current: %)', v_current;
        END IF;
        UPDATE user_account
           SET account_status = 'active', blocked_reason = NULL, blocked_date = NULL,
               blocked_by = NULL, failed_attempts = 0, locked_until = NULL
         WHERE user_id = p_user_id;

    ELSIF v_action = 'deactivate' THEN
        IF v_current NOT IN ('active','suspended') THEN
            RAISE EXCEPTION 'Only an active or suspended account can be deactivated (current: %)', v_current;
        END IF;
        IF p_reason IS NULL OR btrim(p_reason) = '' THEN
            RAISE EXCEPTION 'A reason is required to deactivate an account';
        END IF;
        UPDATE user_account
           SET account_status = 'deactivated', blocked_reason = p_reason,
               blocked_date = CURRENT_TIMESTAMP, blocked_by = p_admin_id, on_duty = FALSE
         WHERE user_id = p_user_id;

    ELSE
        RAISE EXCEPTION 'Action must be Suspend, Reactivate or Deactivate';
    END IF;
END;
$$;

--SECTION 7 TRIGGERS

-- ============================================================
-- TRIGGER 1: trg_validate_caregiver_type (BEFORE INSERT / UPDATE on appointment)
-- Only allow a care giver whose type is allowed for the appointment type
-- ============================================================
CREATE OR REPLACE FUNCTION fn_validate_caregiver_type()
RETURNS TRIGGER AS $$
DECLARE
    v_provider_type_id INT;
BEGIN
    -- A request has no care giver yet
    IF NEW.caregiver_id IS NULL THEN
        RETURN NEW;
    END IF;

    SELECT provider_type_id INTO v_provider_type_id
      FROM user_account
     WHERE user_id = NEW.caregiver_id AND role = 'caregiver';

    IF NOT FOUND THEN
        RAISE EXCEPTION 'User % is not a care giver', NEW.caregiver_id
            USING ERRCODE = 'check_violation';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM appointment_type_provider
         WHERE appointment_type_id = NEW.appointment_type_id
           AND provider_type_id    = v_provider_type_id) THEN
        RAISE EXCEPTION '% cannot handle a % appointment',
            (SELECT type_name FROM provider_type WHERE provider_type_id = v_provider_type_id),
            (SELECT type_name FROM appointment_type WHERE appointment_type_id = NEW.appointment_type_id)
            USING ERRCODE = 'check_violation';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validate_caregiver_type
    BEFORE INSERT OR UPDATE OF caregiver_id, appointment_type_id ON appointment
    FOR EACH ROW EXECUTE FUNCTION fn_validate_caregiver_type();


-- ============================================================
-- TRIGGER 2: trg_audit_log_insert (AFTER INSERT)
-- Records who did it, which table, and the new values
-- ============================================================
CREATE OR REPLACE FUNCTION fn_audit_log_insert()
RETURNS TRIGGER AS $$
DECLARE
    v_row    JSONB := to_jsonb(NEW) - 'password_hash' - 'portal_code_hash';
    v_user   INT;
    v_values TEXT;
BEGIN
    -- Who: the user set by the app, otherwise the row's own created_by
    v_user := COALESCE(NULLIF(current_setting('mchms.user_id', TRUE), '')::INT,
                       (v_row ->> 'created_by')::INT);

    SELECT string_agg(key || '=' || value, ', ' ORDER BY key)
      INTO v_values
      FROM jsonb_each_text(v_row)
     WHERE value IS NOT NULL;

    INSERT INTO audit_log (user_id, action_performed, table_affected, record_id, new_value)
    VALUES (v_user, 'INSERT', TG_TABLE_NAME, (v_row ->> TG_ARGV[0])::INT, v_values);

    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

-- Attach to the main tables (second column = the table's primary key)
DO $$
DECLARE
    t RECORD;
BEGIN
    FOR t IN
        SELECT * FROM (VALUES
            ('patient',                    'patient_id'),
            ('child',                      'child_id'),
            ('health_card',                'health_card_id'),
            ('appointment',                'appointment_id'),
            ('pregnancy',                  'pregnancy_id'),
            ('pregnancy_history',          'history_id'),
            ('medical_history',            'medical_history_id'),
            ('anc_visit',                  'anc_visit_id'),
            ('preventive_service',         'preventive_service_id'),
            ('delivery',                   'delivery_id'),
            ('postnatal_visit_mother',     'mother_pnc_id'),
            ('treatment_record',           'treatment_id'),
            ('referral',                   'referral_id'),
            ('newborn_assessment',         'newborn_assessment_id'),
            ('child_risk_flag',            'risk_flag_id'),
            ('hiv_exposed_followup',       'followup_id'),
            ('growth_record',              'growth_record_id'),
            ('breastfeeding_record',       'breastfeeding_record_id'),
            ('postnatal_visit_baby',       'baby_pnc_id'),
            ('vaccination_record',         'vaccination_record_id'),
            ('user_account',               'user_id'),
            ('staff_registration_request', 'request_id')
        ) AS x(tbl, pk)
    LOOP
        EXECUTE format('DROP TRIGGER IF EXISTS trg_audit_log_insert ON %I', t.tbl);
        EXECUTE format('CREATE TRIGGER trg_audit_log_insert AFTER INSERT ON %I
                        FOR EACH ROW EXECUTE FUNCTION fn_audit_log_insert(%L)', t.tbl, t.pk);
    END LOOP;
END $$;


-- ============================================================
-- TRIGGER 3: trg_audit_log_update (AFTER UPDATE)
-- Records old values, new values and the user, for the columns that changed
-- ============================================================
CREATE OR REPLACE FUNCTION fn_audit_log_update()
RETURNS TRIGGER AS $$
DECLARE
    v_o   JSONB := to_jsonb(OLD) - 'password_hash' - 'portal_code_hash';
    v_n   JSONB := to_jsonb(NEW) - 'password_hash' - 'portal_code_hash';
    v_old TEXT;
    v_new TEXT;
BEGIN
    SELECT string_agg(o.key || '=' || COALESCE(o.value, 'NULL'), ', ' ORDER BY o.key),
           string_agg(n.key || '=' || COALESCE(n.value, 'NULL'), ', ' ORDER BY n.key)
      INTO v_old, v_new
      FROM jsonb_each_text(v_o) o
      JOIN jsonb_each_text(v_n) n ON n.key = o.key
     WHERE o.value IS DISTINCT FROM n.value;

    -- Nothing changed, nothing to log
    IF v_old IS NULL THEN
        RETURN NULL;
    END IF;

    INSERT INTO audit_log (user_id, action_performed, table_affected, record_id, old_value, new_value)
    VALUES (NULLIF(current_setting('mchms.user_id', TRUE), '')::INT,
            'UPDATE', TG_TABLE_NAME, (v_n ->> TG_ARGV[0])::INT, v_old, v_new);

    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

-- Attach to the main tables (user_account, appointment and the request tables have their own triggers)
DO $$
DECLARE
    t RECORD;
BEGIN
    FOR t IN
        SELECT * FROM (VALUES
            ('patient',                'patient_id'),
            ('child',                  'child_id'),
            ('health_card',            'health_card_id'),
            ('pregnancy',              'pregnancy_id'),
            ('pregnancy_history',      'history_id'),
            ('medical_history',        'medical_history_id'),
            ('anc_visit',              'anc_visit_id'),
            ('preventive_service',     'preventive_service_id'),
            ('delivery',               'delivery_id'),
            ('postnatal_visit_mother', 'mother_pnc_id'),
            ('treatment_record',       'treatment_id'),
            ('referral',               'referral_id'),
            ('newborn_assessment',     'newborn_assessment_id'),
            ('child_risk_flag',        'risk_flag_id'),
            ('hiv_exposed_followup',   'followup_id'),
            ('growth_record',          'growth_record_id'),
            ('breastfeeding_record',   'breastfeeding_record_id'),
            ('postnatal_visit_baby',   'baby_pnc_id'),
            ('vaccination_record',     'vaccination_record_id')
        ) AS x(tbl, pk)
    LOOP
        EXECUTE format('DROP TRIGGER IF EXISTS trg_audit_log_update ON %I', t.tbl);
        EXECUTE format('CREATE TRIGGER trg_audit_log_update AFTER UPDATE ON %I
                        FOR EACH ROW EXECUTE FUNCTION fn_audit_log_update(%L)', t.tbl, t.pk);
    END LOOP;
END $$;


-- ============================================================
-- TRIGGER 4: trg_account_status_history (AFTER UPDATE on user_account)
-- Writes account_status_log when an account is Approved, Declined,
-- Suspended, Reinstated or Deactivated
-- ============================================================
CREATE OR REPLACE FUNCTION fn_account_status_history()
RETURNS TRIGGER AS $$
DECLARE
    v_action VARCHAR(20);
    v_reason TEXT;
    v_by     INT;
    v_actor  INT := NULLIF(current_setting('mchms.user_id', TRUE), '')::INT;
BEGIN
    IF OLD.account_status = 'pending' AND NEW.account_status = 'active' THEN
        v_action := 'Approved';
        SELECT reviewed_by INTO v_by FROM staff_registration_request
         WHERE user_id = NEW.user_id AND reviewed_by IS NOT NULL
         ORDER BY request_id DESC LIMIT 1;
        v_by := COALESCE(v_actor, v_by);

    ELSIF OLD.account_status = 'pending' AND NEW.account_status = 'declined' THEN
        v_action := 'Declined';
        SELECT reviewed_by, decline_reason INTO v_by, v_reason FROM staff_registration_request
         WHERE user_id = NEW.user_id AND reviewed_by IS NOT NULL
         ORDER BY request_id DESC LIMIT 1;
        v_by := COALESCE(v_actor, v_by);

    ELSIF NEW.account_status = 'suspended' THEN
        v_action := 'Suspended';
        v_reason := NEW.blocked_reason;
        v_by     := COALESCE(v_actor, NEW.blocked_by);

    ELSIF NEW.account_status = 'deactivated' THEN
        v_action := 'Deactivated';
        v_reason := NEW.blocked_reason;
        v_by     := COALESCE(v_actor, NEW.blocked_by);

    ELSIF OLD.account_status IN ('suspended','deactivated') AND NEW.account_status = 'active' THEN
        v_action := 'Reinstated';
        v_reason := NULLIF(current_setting('mchms.reason', TRUE), '');
        v_by     := v_actor;

    ELSE
        RETURN NULL;     -- any other change is not part of the status history
    END IF;

    INSERT INTO account_status_log (user_id, action, reason, done_by)
    VALUES (NEW.user_id, v_action, v_reason, v_by);

    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_account_status_history
    AFTER UPDATE OF account_status ON user_account
    FOR EACH ROW
    WHEN (OLD.account_status IS DISTINCT FROM NEW.account_status)
    EXECUTE FUNCTION fn_account_status_history();


-- ============================================================
-- TRIGGER 5: trg_profile_change_tracking (AFTER UPDATE on profile_change_request)
-- When the admin approves a request, record the old and new value in audit_log
-- ============================================================
CREATE OR REPLACE FUNCTION fn_profile_change_tracking()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO audit_log (user_id, action_performed, table_affected, record_id, old_value, new_value)
    VALUES (NEW.reviewed_by, 'UPDATE', 'user_account', NEW.user_id,
            NEW.field_name || '=' || NEW.old_value,
            NEW.field_name || '=' || NEW.new_value);
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_profile_change_tracking
    AFTER UPDATE OF request_status ON profile_change_request
    FOR EACH ROW
    WHEN (OLD.request_status = 'Pending' AND NEW.request_status = 'Approved')
    EXECUTE FUNCTION fn_profile_change_tracking();


-- ============================================================
-- TRIGGER 6: trg_appointment_change_tracking (AFTER UPDATE on appointment)
-- Tracks status changes (Rescheduled, Referred, Cancelled, Completed ...),
-- reassignments (care giver changed) and date changes
-- ============================================================
CREATE OR REPLACE FUNCTION fn_appointment_change_tracking()
RETURNS TRIGGER AS $$
DECLARE
    v_actor INT;
BEGIN
    v_actor := COALESCE(
        NULLIF(current_setting('mchms.user_id', TRUE), '')::INT,
        CASE WHEN NEW.appointment_status = 'Cancelled'                THEN NEW.cancelled_by END,
        CASE WHEN NEW.appointment_status IN ('Referred','Completed')  THEN NEW.caregiver_id END,
        NEW.assigned_by);

    IF NEW.appointment_status IS DISTINCT FROM OLD.appointment_status THEN
        INSERT INTO audit_log (user_id, action_performed, table_affected, record_id, old_value, new_value)
        VALUES (v_actor, 'UPDATE', 'appointment', NEW.appointment_id,
                'appointment_status=' || OLD.appointment_status,
                'appointment_status=' || NEW.appointment_status);
    END IF;

    IF NEW.caregiver_id IS DISTINCT FROM OLD.caregiver_id THEN
        INSERT INTO audit_log (user_id, action_performed, table_affected, record_id, old_value, new_value)
        VALUES (v_actor, 'UPDATE', 'appointment', NEW.appointment_id,
                'caregiver_id=' || COALESCE(OLD.caregiver_id::TEXT, 'none'),
                'caregiver_id=' || COALESCE(NEW.caregiver_id::TEXT, 'none'));
    END IF;

    IF NEW.appointment_date IS DISTINCT FROM OLD.appointment_date THEN
        INSERT INTO audit_log (user_id, action_performed, table_affected, record_id, old_value, new_value)
        VALUES (v_actor, 'UPDATE', 'appointment', NEW.appointment_id,
                'appointment_date=' || COALESCE(OLD.appointment_date::TEXT, 'none'),
                'appointment_date=' || COALESCE(NEW.appointment_date::TEXT, 'none'));
    END IF;

    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_appointment_change_tracking
    AFTER UPDATE OF appointment_status, caregiver_id, appointment_date ON appointment
    FOR EACH ROW EXECUTE FUNCTION fn_appointment_change_tracking();
	
	
--SECTION 8 TRANSACTIONS (6)


-- TRANSACTION 1: PATIENT REGISTRATION
-- Creates contact_person + user_account + patient. All or nothing.

-- SUCCESS
BEGIN;
CALL sp_register_patient(
    'Sulaiman Sesay','Husband','1991-04-10','+23278000031','Driver','Secondary','Freetown',
    'Haja','Sesay','1999-06-15','Female','Married','Freetown','+23279000020',NULL,'pass123',
    1,'Islam','Secondary','Trader','Western Area Urban','Central','Freetown',0,'Yes',4,
    NULL, NULL);
COMMIT;

-- ROLLBACK DEMO: +23279000001 already belongs to Franklina, so the user_account insert fails
-- AFTER the contact_person was inserted. Everything is undone.
BEGIN;
CALL sp_register_patient(
    'Rollback Test','Husband','1991-04-10','+23278000032','Driver','Secondary','Freetown',
    'Test','Patient','1999-06-15','Female','Married','Freetown','+23279000001',NULL,'pass123',
    1,'Islam','Secondary','Trader','Western Area Urban','Central','Freetown',0,'Yes',4,
    NULL, NULL);                                   -- ERROR: duplicate key (phone_number)
ROLLBACK;

SELECT COUNT(*) AS rows_saved FROM contact_person WHERE full_name = 'Rollback Test';   -- 0


-- TRANSACTION 2: APPOINTMENT BOOKING
-- Creates the appointment request + the request record in activity_log. All or nothing.

-- SUCCESS: Mabinty (patient 6, user 8) requests a Consultation (type 3)
BEGIN;
DO $$
DECLARE
    v_appointment_id INT;
BEGIN
    PERFORM set_config('mchms.user_id', '8', TRUE);

    CALL sp_book_appointment(6, NULL, 3, 'Soon', 'Back pain and swollen feet', FALSE, v_appointment_id);

    INSERT INTO activity_log (user_id, activity_type, activity_description, ip_address)
    VALUES (8, 'Request Appointment',
            'Requested appointment ' || v_appointment_id || ' (Consultation)', '10.0.0.15');
END $$;
COMMIT;

-- ROLLBACK DEMO: user 999 does not exist, so the request record fails
-- AFTER the appointment was inserted. The appointment is undone too.
BEGIN;
DO $$
DECLARE
    v_appointment_id INT;
BEGIN
    CALL sp_book_appointment(6, NULL, 3, 'Soon', 'Rollback demo', FALSE, v_appointment_id);

    INSERT INTO activity_log (user_id, activity_type, activity_description, ip_address)
    VALUES (999, 'Request Appointment', 'Requested appointment ' || v_appointment_id, '10.0.0.15');
END $$;                                            -- ERROR: foreign key violation
ROLLBACK;

SELECT COUNT(*) AS rows_saved FROM appointment WHERE issue_description = 'Rollback demo';   -- 0


-- TRANSACTION 3: VACCINATION RECORDING
-- Records the vaccination + updates the schedule (next visit date). All or nothing.

-- SUCCESS: child 3, Pentavalent dose 1 (schedule 3). Completes the Approved row (record id 22).
BEGIN;
DO $$
DECLARE
    v_child_id    INT := 3;          -- ROLLBACK DEMO: change these three to 1, 1, 1
    v_vaccine_id  INT := 3;          --                (child 1 already has the maximum BCG dose)
    v_schedule_id INT := 3;
    v_given_by    INT := 5;          -- Nurse
    v_facility_id INT := 5;
    v_batch       VARCHAR := 'PEN2026-030';
    v_date        DATE := CURRENT_DATE;

    v_max         INT;
    v_given       INT;
    v_dose        INT;
    v_next_gap    INT;
    v_record_id   INT;
BEGIN
    PERFORM set_config('mchms.user_id', v_given_by::TEXT, TRUE);

    -- 1. Validate
    SELECT maximum_doses INTO v_max FROM vaccine WHERE vaccine_id = v_vaccine_id AND is_active;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Vaccine % not found or not active', v_vaccine_id;
    END IF;

    SELECT dose_number INTO v_dose
      FROM vaccine_schedule WHERE schedule_id = v_schedule_id AND vaccine_id = v_vaccine_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Schedule % does not belong to vaccine %', v_schedule_id, v_vaccine_id;
    END IF;

    IF NOT EXISTS (SELECT 1 FROM user_account
                   WHERE user_id = v_given_by AND role = 'caregiver' AND account_status = 'active') THEN
        RAISE EXCEPTION 'Vaccines can only be given by an active care giver';
    END IF;

    SELECT COUNT(*) INTO v_given
      FROM vaccination_record
     WHERE child_id = v_child_id AND vaccine_id = v_vaccine_id AND administration_status = 'Administered';
    IF v_given >= v_max THEN
        RAISE EXCEPTION 'Child % already received the maximum % dose(s) of vaccine %',
                        v_child_id, v_max, v_vaccine_id;
    END IF;

    IF EXISTS (SELECT 1 FROM vaccination_record
               WHERE child_id = v_child_id AND schedule_id = v_schedule_id
                 AND administration_status = 'Administered') THEN
        RAISE EXCEPTION 'This dose was already given to child %', v_child_id;
    END IF;

    -- 2. Record the vaccination (complete the open request if there is one, otherwise insert)
    UPDATE vaccination_record
       SET administered_date = v_date, batch_number = v_batch, administered_by = v_given_by,
           facility_id = v_facility_id, dose_number_given = v_dose,
           observation_notes = 'No reaction', administration_status = 'Administered'
     WHERE vaccination_record_id = (SELECT vaccination_record_id FROM vaccination_record
                                     WHERE child_id = v_child_id AND schedule_id = v_schedule_id
                                       AND administration_status IN ('Requested','Approved')
                                     ORDER BY vaccination_record_id LIMIT 1)
    RETURNING vaccination_record_id INTO v_record_id;

    IF v_record_id IS NULL THEN
        INSERT INTO vaccination_record (child_id, vaccine_id, schedule_id, administered_date, batch_number,
                                        administered_by, facility_id, observation_notes,
                                        dose_number_given, administration_status)
        VALUES (v_child_id, v_vaccine_id, v_schedule_id, v_date, v_batch,
                v_given_by, v_facility_id, 'No reaction', v_dose, 'Administered')
        RETURNING vaccination_record_id INTO v_record_id;
    END IF;

    -- 3. Schedule update: next visit = date given + minimum gap of the NEXT dose (none after the last dose)
    SELECT minimum_gap_days INTO v_next_gap
      FROM vaccine_schedule WHERE vaccine_id = v_vaccine_id AND dose_number = v_dose + 1;
    IF FOUND THEN
        UPDATE vaccination_record
           SET next_visit_date = v_date + COALESCE(v_next_gap, 28)
         WHERE vaccination_record_id = v_record_id;
    END IF;
END $$;
COMMIT;

-- ROLLBACK DEMO: change the three variables above to 1, 1, 1, then run the block with ROLLBACK instead of COMMIT:
--   ERROR: Child 1 already received the maximum 1 dose(s) of vaccine 1
-- ROLLBACK;
SELECT COUNT(*) AS child_1_doses FROM vaccination_record
 WHERE child_id = 1 AND administration_status = 'Administered';          -- still 12


-- TRANSACTION 4: REGISTER A BIRTH
-- Creates delivery + child + newborn_assessment + child health card, and closes the pregnancy. All or nothing.

-- SUCCESS: Mabinty (pregnancy 6) delivers a baby girl
BEGIN;
DO $$
DECLARE
    v_pregnancy_id INT := 6;                         -- ROLLBACK DEMO: change to 7 (Isata, still active)
    v_baby_weight  DECIMAL := 3.10;                  -- ROLLBACK DEMO: change to 0.10
    v_caregiver    INT := 3;                         -- Midwife
    v_facility_id  INT := 1;                         -- Connaught Hospital
    v_birth_time   TIMESTAMP := '2026-12-01 07:30:00';
    v_baby_sex     VARCHAR := 'Female';

    v_patient_id   INT;
    v_delivery_id  INT;
    v_child_id     INT;
    v_reg_number   VARCHAR;
    v_fac          facility%ROWTYPE;
BEGIN
    PERFORM set_config('mchms.user_id', v_caregiver::TEXT, TRUE);

    -- 1. The pregnancy must still be active
    SELECT patient_id INTO v_patient_id
      FROM pregnancy WHERE pregnancy_id = v_pregnancy_id AND pregnancy_status = 'active';
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Pregnancy % is not active, a birth cannot be registered', v_pregnancy_id;
    END IF;

    SELECT * INTO v_fac FROM facility WHERE facility_id = v_facility_id;

    -- 2. Delivery
    INSERT INTO delivery (pregnancy_id, facility_id, delivery_date, place_of_delivery, duration_of_labour_hours,
                          type_of_delivery, number_of_babies, baby_sex, caregiver_id, remarks)
    VALUES (v_pregnancy_id, v_facility_id, v_birth_time, v_fac.facility_name, 9.00,
            'Normal Delivery', 1, v_baby_sex, v_caregiver, 'Mother and baby in good condition')
    RETURNING delivery_id INTO v_delivery_id;

    -- 3. Child (next registration number: CH006, CH007 ...)
    SELECT 'CH' || lpad((COALESCE(MAX(substring(registration_number FROM 3)::INT), 0) + 1)::TEXT, 3, '0')
      INTO v_reg_number FROM child;

    INSERT INTO child (patient_id, registration_number, child_name, sex, date_of_birth, place_of_birth,
                       district, chiefdom, town, date_first_seen)
    VALUES (v_patient_id, v_reg_number, 'Baby Conteh', v_baby_sex, v_birth_time::DATE, v_fac.facility_name,
            v_fac.district, v_fac.chiefdom, v_fac.town, v_birth_time::DATE)
    RETURNING child_id INTO v_child_id;

    -- 4. Newborn assessment
    INSERT INTO newborn_assessment (child_id, delivery_id, birth_weight, birth_length_cm, head_circumference_cm,
                                    apgar_score_1min, apgar_score_5min, vitamin_k_given, eye_care_given,
                                    cord_care_given, skin_to_skin_care, breastfeeding_established, remarks)
    VALUES (v_child_id, v_delivery_id, v_baby_weight, 50.00, 34.00, 8, 9, TRUE, TRUE, TRUE, TRUE, TRUE,
            'Healthy newborn');

    -- 5. Child health card (issue date = date of birth)
    INSERT INTO health_card (card_number, card_type, child_id, issue_date)
    VALUES ('CC' || substring(v_reg_number FROM 3), 'child', v_child_id, v_birth_time::DATE);

    -- 6. Close the pregnancy
    UPDATE pregnancy SET pregnancy_status = 'delivered' WHERE pregnancy_id = v_pregnancy_id;
END $$;
COMMIT;

-- ROLLBACK DEMO: change the two variables above (7 and 0.10) and run the block with ROLLBACK instead of COMMIT.
-- The newborn_assessment insert fails (weight must be 0.3 to 9) AFTER the delivery and child were inserted.
-- ROLLBACK;
SELECT COUNT(*) AS deliveries FROM delivery WHERE pregnancy_id = 7;                 -- 0
SELECT pregnancy_status FROM pregnancy WHERE pregnancy_id = 7;                      -- still 'active'


-- TRANSACTION 5: EMERGENCY HANDLING
-- Creates the emergency appointment + reminders + treatment_record + referral. All or nothing.
-- Follows the emergency flow: Patient -> Receptionist -> Care giver -> Treatment or Referral.

-- SUCCESS: Lisa Wurie (patient 4, user 10) is an emergency, treated by the Doctor, referred to Connaught Hospital
BEGIN;
DO $$
DECLARE
    v_patient_id     INT := 4;
    v_caregiver      INT := 2;                 -- Doctor
    v_receptionist   INT := 4;
    v_from_facility  INT := 2;                 -- PCMH Hospital
    v_to_facility    INT := 1;                 -- ROLLBACK DEMO: change to 3 (Kissy does not accept referrals)
    v_issue          VARCHAR := 'Severe abdominal pain and dizziness';   -- ROLLBACK DEMO: 'Rollback demo emergency'

    v_patient_user   INT;
    v_appt_id        INT;
BEGIN
    PERFORM set_config('mchms.user_id', v_receptionist::TEXT, TRUE);

    SELECT user_id INTO v_patient_user FROM patient WHERE patient_id = v_patient_id AND is_active;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Patient % not found or not active', v_patient_id;
    END IF;

    -- 1. Emergency appointment (type 9). Both people are confirmed by the receptionist.
    INSERT INTO appointment (patient_id, caregiver_id, facility_id, appointment_type_id, appointment_date, room,
                             appointment_status, urgency, issue_description, is_emergency, assigned_by,
                             patient_arrived_at, patient_arrival_method, patient_confirmed_by,
                             provider_arrived_at, provider_arrival_method, provider_confirmed_by, notes)
    VALUES (v_patient_id, v_caregiver, v_from_facility, 9, CURRENT_TIMESTAMP, 'Emergency Room',
            'Scheduled', 'Urgent', v_issue, TRUE, v_receptionist,
            CURRENT_TIMESTAMP, 'receptionist', v_receptionist,
            CURRENT_TIMESTAMP, 'receptionist', v_receptionist,
            'Emergency alert sent from the patient dashboard')
    RETURNING appointment_id INTO v_appt_id;

    -- 2. Call the care giver
    INSERT INTO reminder (recipient_user_id, appointment_id, sent_by, reminder_type, reminder_message, channel)
    VALUES (v_caregiver, v_appt_id, v_receptionist, 'Emergency Call',
            'Emergency: a critical patient has arrived at the Emergency Room. Please come immediately.', 'in_app');

    -- 3. Treatment
    INSERT INTO treatment_record (patient_id, facility_id, caregiver_id, treatment_date, signs_and_symptoms,
                                  blood_pressure, pulse_rate, respiration_rate, temperature, dehydration_status,
                                  diagnosis, treatment_given, remarks)
    VALUES (v_patient_id, v_from_facility, v_caregiver, CURRENT_DATE,
            'Severe abdominal pain, dizziness, pale', '100/60', 110, 24, 37.0, 'Some',
            'Suspected internal bleeding', 'IV fluids given and patient stabilised', 'Needs specialist care');

    -- 4. Referral: only to a facility that accepts referrals
    IF NOT EXISTS (SELECT 1 FROM facility WHERE facility_id = v_to_facility AND accepts_referrals) THEN
        RAISE EXCEPTION 'Facility % does not accept referrals', v_to_facility;
    END IF;

    INSERT INTO referral (appointment_id, patient_id, referred_by_facility, referred_to_facility, caregiver_id,
                          urgency_level, referral_reason, referral_status)
    VALUES (v_appt_id, v_patient_id, v_from_facility, v_to_facility, v_caregiver,
            'Emergency', 'Suspected internal bleeding, needs specialist care', 'Pending');

    INSERT INTO reminder (recipient_user_id, appointment_id, sent_by, reminder_type, reminder_message, channel)
    VALUES (v_patient_user, v_appt_id, v_receptionist, 'Referral',
            'You have been referred to ' || (SELECT facility_name FROM facility WHERE facility_id = v_to_facility)
            || ' for further emergency care.', 'sms');

    -- 5. End the consultation and mark the appointment as Referred
    UPDATE appointment
       SET consultation_ended_at = clock_timestamp(), appointment_status = 'Referred'
     WHERE appointment_id = v_appt_id;
END $$;
COMMIT;

-- ROLLBACK DEMO: change v_to_facility to 3 and v_issue to 'Rollback demo emergency', run the block with
-- ROLLBACK instead of COMMIT. The check fails AFTER the appointment, reminder and treatment were inserted.
-- ROLLBACK;
SELECT COUNT(*) AS rows_saved FROM appointment WHERE issue_description = 'Rollback demo emergency';   -- 0


-- TRANSACTION 6: APPOINTMENT CHANGE (REASSIGN OR RESCHEDULE)
-- The receptionist completes a pending appointment_change. All or nothing.
-- Change 2 = pending Reschedule (appointment 6). Change 3 = pending Reassign (appointment 17).

-- SUCCESS: reschedule appointment 6 to 7 December 2026 at 09:00 (the date the care giver asked for)
BEGIN;
DO $$
DECLARE
    v_change_id     INT := 2;                          -- ROLLBACK DEMO: change to 3 (Reassign)
    v_new_date      TIMESTAMP := '2026-12-07 09:00';   -- Reschedule only
    v_new_caregiver INT := 5;                          -- Reassign only. ROLLBACK DEMO: change to 2
    v_receptionist  INT := 4;

    c               appointment_change%ROWTYPE;
    a               appointment%ROWTYPE;
    v_patient_user  INT;
    v_new_appt      INT;
BEGIN
    PERFORM set_config('mchms.user_id', v_receptionist::TEXT, TRUE);

    SELECT * INTO c FROM appointment_change WHERE change_id = v_change_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Change request % not found', v_change_id;
    END IF;
    IF c.change_status <> 'Pending' THEN
        RAISE EXCEPTION 'This change request is already %', c.change_status;
    END IF;

    SELECT * INTO a FROM appointment WHERE appointment_id = c.appointment_id FOR UPDATE;
    SELECT user_id INTO v_patient_user FROM patient
     WHERE patient_id = COALESCE(a.patient_id, (SELECT patient_id FROM child WHERE child_id = a.child_id));

    IF c.change_type = 'Reassign' THEN
        -- 1. Complete the request
        UPDATE appointment_change
           SET to_caregiver_id = v_new_caregiver, handled_by = v_receptionist,
               handled_at = CURRENT_TIMESTAMP, change_status = 'Completed'
         WHERE change_id = v_change_id;

        -- 2. Give the appointment to the new care giver
        --    (trigger trg_validate_caregiver_type rejects a care giver type that cannot take this appointment)
        UPDATE appointment
           SET caregiver_id = v_new_caregiver, appointment_status = 'Reassigned'
         WHERE appointment_id = a.appointment_id;

        -- 3. Tell the patient and the new care giver
        INSERT INTO reminder (recipient_user_id, appointment_id, sent_by, reminder_type, reminder_message)
        VALUES (v_patient_user, a.appointment_id, v_receptionist, 'Reassigned',
                'Your appointment on ' || to_char(a.appointment_date, 'DD Mon YYYY HH24:MI')
                || ' is now with another care giver.'),
               (v_new_caregiver, a.appointment_id, v_receptionist, 'Reassigned',
                'You have been assigned the appointment on ' || to_char(a.appointment_date, 'DD Mon YYYY HH24:MI') || '.');

    ELSE  -- Reschedule
        -- 1. New appointment at the new time, linked to the old one
        INSERT INTO appointment (patient_id, child_id, caregiver_id, facility_id, appointment_type_id,
                                 appointment_date, room, appointment_status, urgency, issue_description,
                                 assigned_by, rescheduled_from, notes)
        VALUES (a.patient_id, a.child_id, a.caregiver_id, a.facility_id, a.appointment_type_id,
                v_new_date, a.room, 'Scheduled', a.urgency, a.issue_description,
                v_receptionist, a.appointment_id,
                'Moved from ' || to_char(a.appointment_date, 'DD Mon YYYY'))
        RETURNING appointment_id INTO v_new_appt;

        -- 2. Old appointment becomes Rescheduled
        UPDATE appointment SET appointment_status = 'Rescheduled' WHERE appointment_id = a.appointment_id;

        -- 3. Complete the request
        UPDATE appointment_change
           SET new_date = v_new_date, new_appointment_id = v_new_appt, handled_by = v_receptionist,
               handled_at = CURRENT_TIMESTAMP, change_status = 'Completed'
         WHERE change_id = v_change_id;

        -- 4. Tell the patient and the care giver
        INSERT INTO reminder (recipient_user_id, appointment_id, sent_by, reminder_type, reminder_message)
        VALUES (v_patient_user, v_new_appt, v_receptionist, 'Rescheduled',
                'Your appointment has moved from ' || to_char(a.appointment_date, 'DD Mon YYYY HH24:MI')
                || ' to ' || to_char(v_new_date, 'DD Mon YYYY HH24:MI') || '.'),
               (a.caregiver_id, v_new_appt, v_receptionist, 'Rescheduled',
                'Your appointment has moved to ' || to_char(v_new_date, 'DD Mon YYYY HH24:MI') || '.');
    END IF;
END $$;
COMMIT;

-- ROLLBACK DEMO: change v_change_id to 3 and v_new_caregiver to 2, run the block with ROLLBACK instead of COMMIT.
-- A Doctor cannot take Growth Monitoring. The change request was already marked Completed when
-- trigger trg_validate_caregiver_type rejects the appointment update, so everything is undone.
-- ROLLBACK;
SELECT change_status FROM appointment_change WHERE change_id = 3;                  -- still 'Pending'
SELECT appointment_status FROM appointment WHERE appointment_id = 17;              -- still 'Awaiting Reassignment'



 