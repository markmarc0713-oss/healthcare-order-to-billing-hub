# Enterprise Healthcare Order-to-Billing Integration Hub (HL7 v2.5 / Mirth Connect)

## Overview
A production-grade healthcare interoperability and revenue cycle integration platform built with **Mirth Connect (NextGen Connect 4.5.2)**, **MySQL 8.0**, and **Python**. This system simulates an end-to-end clinical order intake (ORM^O01) and financial charge posting (DFT^P03) pipeline between an EHR (e.g., Epic) and a hospital billing repository, enforcing **HIPAA § 164.312(b)** audit controls, clinical compliance gates, and automated closed-loop exception remediation.

## Key Enterprise & Regulatory Features
1. **Clinical & Financial Compliance Gates**: Rejects ORM^O01 messages missing valid 10-digit Ordering Provider NPIs (ORC-12) or ICD-10 diagnosis codes (DG1-3) with an immediate MSA|AE NACK; blocks premature DFT^P03 billing charges if the underlying clinical order is not in CM (Completed) status.
2. **Strict Financial Idempotency (Anti-Duplicate Billing)**: Enforces transactional idempotency on FT1-2 (Transaction ID) to prevent double-billing caused by upstream network retries.
3. **End-to-End Closed-Loop Incident Remediation**: Rejected payloads automatically open a tracked ticket (OPEN_REJECTED) in interface_incident_queue. Once remediated and replayed by upstream staff, Mirth validates the payload and auto-closes the ticket (RESOLVED_RESENT).
4. **HIPAA § 164.312(b) Tamper-Evident Audit Trail & De-Identification**: Computes SHA-256 cryptographic hashes for every raw HL7 message and patient MRN, ensuring zero plaintext PHI exposure in audit logs.

## Quick Start
1. Replace YOUR_DB_PASSWORD in docker-compose.yml, mirth-channels/*.xml, and simulator/enterprise_load_simulator.py.
2. Run: docker-compose up -d
3. Import channel XMLs from mirth-channels/ into Mirth Connect (https://localhost:8444) and deploy.
4. Run: python simulator/enterprise_load_simulator.py
