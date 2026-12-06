# Project 2 Handover Summary: Enterprise Order-to-Billing Integration Hub

## 1. Candidate Profile & Strict Engineering Rules
- **Profile**: BACS graduating March 2026; targeting Healthcare Interface / Integration Engineer roles in the US & Canada (e.g., Northwell Health).
- **Rule 1 (Zero Manual Fabrication)**: Never manually fill or fake missing clinical/patient identifiers (MRN, NPI, ICD-10). All invalid payloads must be rejected upstream via `MSA|AE` NACK, logged into an incident queue, remediated upstream, and auto-closed upon resend (true end-to-end closed loop).
- **Rule 2 (100% English Codebase)**: All scripts, comments, logs, and GitHub deliverables must be strictly in English.
- **Rule 3 (Production-Grade Volume)**: Simulate real major hospital daily peak volume (**50,000+ concurrent HL7 v2.5 messages**).

## 2. Current Environment & Architecture
- **Workspace Path**: `D:\Job\Interface capstone\Project_2\order-to-billing-hub`
- **Docker Containers**:
  - `mirth-billing-mysql` (Port `3307`, Database: `hospital_revenue_hub`, Password: `1111`)
  - `mirth-billing-engine` (Mirth Connect 4.5.2, Web Admin: `https://localhost:8444`)
- **MySQL Tables (`01_init_enterprise_schema.sql`)**:
  - `cpt_terminology`, `clinical_orders`, `financial_transactions`, `interface_incident_queue`, `hipaa_audit_trail`
- **Deployed Mirth Channels (Both set to `Metadata` Storage Mode & Rhino-safe SHA-256)**:
  1. `Channel_1_ORM_Order_Intake` (Port `6662`): Validates 10-digit Provider NPI (`ORC-12`) & ICD-10 (`DG1-3`), hashes MRN with SHA-256, logs HIPAA audit trail, rejects invalid orders (`MSA|AE`) into `interface_incident_queue`, and auto-closes incidents (`RESOLVED_RESENT`) upon valid resend.
  2. `Channel_2_DFT_Billing_Engine` (Port `6663`): Enforces anti-duplicate billing idempotency (`FT1-2`), verifies order status is `CM` (Completed) before billing, maps standard CPT codes/charges, logs HIPAA audit trail, and auto-closes billing incidents upon valid rebilling.

## 3. Exact Next Steps Upon Resuming
1. Run the tuned 6-worker Python stress & closed-loop simulator (`simulator\enterprise_load_simulator.py` with `TOTAL_PATIENTS = 25000` -> 50,000+ HL7 messages + 3 fault injections + automated upstream remediation) after setting MySQL `SET GLOBAL max_connections = 1000;`.
2. Verify final terminal audit report (`NetErrors=0`) and Mirth Dashboard statistics.
3. Export sanitized Mirth channel XMLs, redact credentials (`1111` -> placeholders), generate GitHub `README.md`, and draft North American resume bullets & interview talking points.
