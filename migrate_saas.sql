-- Create new tables for SaaS billing
CREATE TABLE IF NOT EXISTS plans (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) UNIQUE NOT NULL,
    description TEXT,
    monthly_price NUMERIC(10,2) NOT NULL DEFAULT 0,
    currency VARCHAR(3) DEFAULT 'EUR',
    consultations_limit INTEGER NOT NULL DEFAULT 100,
    doctors_limit INTEGER NOT NULL DEFAULT 5,
    rooms_limit INTEGER NOT NULL DEFAULT 3,
    storage_limit_gb INTEGER NOT NULL DEFAULT 10,
    excess_consultation_price NUMERIC(10,2) NOT NULL DEFAULT 0,
    excess_doctor_price NUMERIC(10,2) NOT NULL DEFAULT 0,
    excess_room_price NUMERIC(10,2) NOT NULL DEFAULT 0,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS clinic_usage (
    id SERIAL PRIMARY KEY,
    clinic_id INTEGER NOT NULL REFERENCES clinics(id),
    month VARCHAR(7) NOT NULL,
    consultations_count INTEGER DEFAULT 0,
    active_doctors INTEGER DEFAULT 0,
    video_minutes INTEGER DEFAULT 0,
    storage_mb INTEGER DEFAULT 0,
    yellow_alert_sent BOOLEAN DEFAULT false,
    red_alert_sent BOOLEAN DEFAULT false,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS clinic_limit_overrides (
    id SERIAL PRIMARY KEY,
    clinic_id INTEGER NOT NULL REFERENCES clinics(id),
    override_type VARCHAR(20) NOT NULL,
    extra_limit INTEGER NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    reason TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    created_by_id INTEGER REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS invoices (
    id SERIAL PRIMARY KEY,
    clinic_id INTEGER NOT NULL REFERENCES clinics(id),
    month VARCHAR(7) NOT NULL,
    plan_base_price NUMERIC(10,2) NOT NULL DEFAULT 0,
    excess_consultations INTEGER DEFAULT 0,
    excess_doctors INTEGER DEFAULT 0,
    excess_charges NUMERIC(10,2) NOT NULL DEFAULT 0,
    total_amount NUMERIC(10,2) NOT NULL DEFAULT 0,
    currency VARCHAR(3) DEFAULT 'EUR',
    status VARCHAR(20) NOT NULL DEFAULT 'draft',
    due_date TIMESTAMP NOT NULL,
    paid_at TIMESTAMP,
    pdf_url VARCHAR,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Fix clinics.plan_id FK
ALTER TABLE clinics DROP CONSTRAINT IF EXISTS clinics_plan_id_fkey;
ALTER TABLE clinics ADD CONSTRAINT clinics_plan_id_fkey FOREIGN KEY (plan_id) REFERENCES plans(id);

-- Seed default plans
INSERT INTO plans (name, description, monthly_price, consultations_limit, doctors_limit, rooms_limit, storage_limit_gb, excess_consultation_price, excess_doctor_price, excess_room_price)
VALUES 
    ('Starter', 'Plan básico para clínicas pequeñas', 99.00, 50, 3, 2, 5, 2.00, 15.00, 10.00),
    ('Professional', 'Plan para clínicas en crecimiento', 199.00, 200, 10, 5, 20, 1.50, 12.00, 8.00),
    ('Enterprise', 'Plan para grandes clínicas', 499.00, 1000, 50, 20, 100, 1.00, 10.00, 5.00)
ON CONFLICT (name) DO NOTHING;

-- Assign Starter plan to existing clinic
UPDATE clinics SET plan_id = (SELECT id FROM plans WHERE name = 'Starter'), status = 'active' WHERE plan_id IS NULL;

-- Assign clinic_id to doctor
UPDATE users SET clinic_id = (SELECT id FROM clinics LIMIT 1) WHERE email = 'beatrizjc87@gmail.com' AND clinic_id IS NULL;

-- Assign clinic_id to existing records
UPDATE patients SET clinic_id = (SELECT id FROM clinics LIMIT 1) WHERE clinic_id IS NULL;
UPDATE consultations SET clinic_id = (SELECT u.clinic_id FROM users u WHERE u.id = consultations.doctor_id) WHERE clinic_id IS NULL;
UPDATE payments SET clinic_id = (SELECT c.clinic_id FROM consultations c WHERE c.id = payments.consultation_id) WHERE clinic_id IS NULL;
UPDATE clinical_records SET clinic_id = (SELECT p.clinic_id FROM patients p WHERE p.id = clinical_records.patient_id) WHERE clinic_id IS NULL;
UPDATE clinical_templates SET clinic_id = (SELECT u.clinic_id FROM users u WHERE u.id = clinical_templates.created_by_id) WHERE clinic_id IS NULL;
