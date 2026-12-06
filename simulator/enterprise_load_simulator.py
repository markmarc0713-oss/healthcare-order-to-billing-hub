import socket
import time
import random
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import mysql.connector

VT = b'\x0b'
FS = b'\x1c'
CR = b'\x0d'

MIRTH_HOST = '127.0.0.1'
PORT_ORM = 6662
PORT_DFT = 6663

DB_CONFIG = {
    'host': '127.0.0.1',
    'port': 3307,
    'user': 'root',
    'password': 'YOUR_DB_PASSWORD',
    'database': 'hospital_revenue_hub'
}

ORDER_CATALOG = [
    ('CT-HEAD', 'CT Head without contrast', 'I63.9'),
    ('MRI-BRAIN', 'MRI Brain without contrast', 'G43.909'),
    ('US-ABD', 'Ultrasound Abdominal', 'R10.9'),
    ('XR-CHEST', 'X-Ray Chest 2 views', 'J18.9'),
    ('ECG-12', 'Electrocardiogram 12 leads', 'I20.9')
]

stats_lock = threading.Lock()
metrics = {'orm_aa': 0, 'orm_ae': 0, 'dft_aa': 0, 'dft_ae': 0, 'errors': 0}
thread_local = threading.local()
order_catalog_map = {}

def get_socket(port):
    if not hasattr(thread_local, 'sockets'):
        thread_local.sockets = {}
    sock = thread_local.sockets.get(port)
    if sock is None:
        sock = socket.create_connection((MIRTH_HOST, port), timeout=15)
        thread_local.sockets[port] = sock
    return sock

def reset_socket(port):
    if hasattr(thread_local, 'sockets') and port in thread_local.sockets:
        try:
            thread_local.sockets[port].close()
        except Exception:
            pass
        del thread_local.sockets[port]

def send_mllp(port, hl7_str):
    payload = VT + hl7_str.replace('\n', '\r').encode('utf-8') + FS + CR
    for attempt in range(3):
        try:
            sock = get_socket(port)
            sock.sendall(payload)
            resp = b''
            while True:
                chunk = sock.recv(4096)
                if not chunk:
                    raise ConnectionError("Socket closed")
                resp += chunk
                if FS + CR in resp:
                    break
            ack_text = resp.decode('utf-8', errors='ignore')
            if 'MSA|AA' in ack_text:
                return 'AA'
            elif 'MSA|AE' in ack_text:
                return 'AE'
        except Exception:
            reset_socket(port)
            time.sleep(0.05 * (attempt + 1))
    return 'NET_ERR'

def build_orm(msg_id, mrn, order_num, npi, order_code, order_desc, icd10, status='CM'):
    ts = datetime.now().strftime('%Y%m%d%H%M%S')
    return (
        f"MSH|^~\\&|EPIC_EHR|NYU_MAIN|MIRTH_HUB|NYU_FIN|{ts}||ORM^O01|{msg_id}|P|2.5\r"
        f"PID|1||{mrn}^^^MRN||DOE^JOHN||19800512|M\r"
        f"ORC|NW|{order_num}|||{status}|||||||{npi}^SMITH^JANE^^^DR\r"
        f"OBR|1|{order_num}||{order_code}^{order_desc}\r"
        f"DG1|1|I10|{icd10}^Primary Diagnosis\r"
    )

def build_dft(msg_id, mrn, tx_id, order_num, order_code):
    ts = datetime.now().strftime('%Y%m%d%H%M%S')
    return (
        f"MSH|^~\\&|RIS_SYS|NYU_RAD|MIRTH_HUB|NYU_FIN|{ts}||DFT^P03|{msg_id}|P|2.5\r"
        f"PID|1||{mrn}^^^MRN||DOE^JOHN||19800512|M\r"
        f"FT1|1|{tx_id}|{order_num}|{ts}|CG||{order_code}\r"
    )

def stage_1a_send_orders(idx):
    mrn = f"MRN{100000 + idx}"
    order_num = f"ORD-{idx:04d}"
    code, desc, icd10 = order_catalog_map[idx]
    npi = f"{1000000000 + idx}"

    # Fault Scenario A at #74: Missing 10-digit Provider NPI
    if idx == 74:
        orm_msg = build_orm(f"MSG-ORM-{idx}", mrn, "ORD-FAULT-NPI-074", "", code, desc, icd10, 'CM')
        res = send_mllp(PORT_ORM, orm_msg)
        with stats_lock:
            metrics['orm_ae' if res == 'AE' else 'errors'] += 1
        return

    # Fault Scenario B at #168: Order stays 'NW' (Not Completed)
    if idx == 168:
        orm_msg = build_orm(f"MSG-ORM-{idx}", mrn, "ORD-FAULT-UNCM-168", npi, code, desc, icd10, 'NW')
        res = send_mllp(PORT_ORM, orm_msg)
        with stats_lock:
            metrics['orm_aa' if res == 'AA' else 'errors'] += 1
        return

    orm_msg = build_orm(f"MSG-ORM-{idx}", mrn, order_num, npi, code, desc, icd10, 'CM')
    res = send_mllp(PORT_ORM, orm_msg)
    with stats_lock:
        metrics['orm_aa' if res == 'AA' else 'errors'] += 1

def stage_1b_send_billing(idx):
    if idx == 74:
        return

    mrn = f"MRN{100000 + idx}"
    order_num = f"ORD-{idx:04d}"
    tx_id = f"TX-{idx:04d}"
    code, _, _ = order_catalog_map[idx]

    # Fault Scenario B at #168: Premature billing on 'NW' order
    if idx == 168:
        dft_msg = build_dft(f"MSG-DFT-{idx}", mrn, "TX-FAULT-UNCM-168", "ORD-FAULT-UNCM-168", code)
        res = send_mllp(PORT_DFT, dft_msg)
        with stats_lock:
            metrics['dft_ae' if res == 'AE' else 'errors'] += 1
        return

    dft_msg = build_dft(f"MSG-DFT-{idx}", mrn, tx_id, order_num, code)
    res = send_mllp(PORT_DFT, dft_msg)
    with stats_lock:
        metrics['dft_aa' if res == 'AA' else 'errors'] += 1

    # Fault Scenario C at #235: Network retry duplicate billing
    if idx == 235:
        dup_dft = build_dft(f"MSG-DFT-DUP-{idx}", mrn, tx_id, order_num, code)
        res_dup = send_mllp(PORT_DFT, dup_dft)
        with stats_lock:
            metrics['dft_ae' if res_dup == 'AE' else 'errors'] += 1

def run_closed_loop_remediation():
    print("\n[PHASE 2] Simulating Upstream Clinical & Revenue Cycle Remediation (Resending Corrected HL7)...")
    time.sleep(1)

    fixed_orm_a = build_orm("MSG-FIX-074", "MRN100074", "ORD-FAULT-NPI-074", "1999999999", "CT-HEAD", "CT Head", "I63.9", "CM")
    res_a = send_mllp(PORT_ORM, fixed_orm_a)
    print(f"  -> Resent Corrected Order [ORD-FAULT-NPI-074] with valid NPI: ACK={res_a}")

    fixed_orm_b = build_orm("MSG-FIX-168-ORD", "MRN100168", "ORD-FAULT-UNCM-168", "1888888888", "MRI-BRAIN", "MRI Brain", "G43.909", "CM")
    res_b1 = send_mllp(PORT_ORM, fixed_orm_b)
    time.sleep(0.5)
    fixed_dft_b = build_dft("MSG-FIX-168-DFT", "MRN100168", "TX-FAULT-UNCM-168", "ORD-FAULT-UNCM-168", "MRI-BRAIN")
    res_b2 = send_mllp(PORT_DFT, fixed_dft_b)
    print(f"  -> Completed Order [ORD-FAULT-UNCM-168] (ACK={res_b1}) & Rebilled [TX-FAULT-UNCM-168] (ACK={res_b2})")

def print_audit_report():
    conn = mysql.connector.connect(**DB_CONFIG)
    cur = conn.cursor(dictionary=True)

    cur.execute("SELECT COUNT(*) AS total FROM clinical_orders")
    orders_cnt = cur.fetchone()['total']

    cur.execute("SELECT COUNT(*) AS total, COALESCE(SUM(charge_amount), 0) AS rev FROM financial_transactions")
    fin_row = cur.fetchone()

    cur.execute("SELECT ack_status, COUNT(*) AS cnt FROM hipaa_audit_trail GROUP BY ack_status")
    audits = {r['ack_status']: r['cnt'] for r in cur.fetchall()}

    cur.execute("SELECT incident_id, business_key, violation_type, status FROM interface_incident_queue ORDER BY incident_id")
    incidents = cur.fetchall()

    print("\n" + "="*82)
    print("ENTERPRISE HEALTHCARE INTEGRATION HUB - CONCURRENT COMPLIANCE & LOAD REPORT")
    print("="*82)
    print(f"Total Validated Clinical Orders Persisted : {orders_cnt:,}")
    print(f"Total Validated Billing Charges Posted    : {fin_row['total']:,} (${float(fin_row['rev']):,.2f} Total Revenue)")
    print(f"HIPAA Audit Trail Records                 : AA (Accepted)={audits.get('AA', 0):,} | AE (Rejected)={audits.get('AE', 0):,}")
    print("-"*82)
    print("CLOSED-LOOP INCIDENT QUEUE AUDIT (Fault Detection -> Upstream Fix -> Auto-Close):")
    for inc in incidents:
        print(f"  [Incident #{inc['incident_id']}] Key: {inc['business_key']:<22} | Type: {inc['violation_type']:<25} | Status: {inc['status']}")
    print("="*82)
    cur.close()
    conn.close()

if __name__ == '__main__':
    TOTAL_PATIENTS = 250
    for i in range(1, TOTAL_PATIENTS + 1):
        order_catalog_map[i] = random.choice(ORDER_CATALOG)

    print(f"[PHASE 1] Starting Concurrent Load Test ({TOTAL_PATIENTS * 2:,}+ HL7 Messages, 4 Persistent Workers)...")
    start_time = time.time()

    with ThreadPoolExecutor(max_workers=4) as executor:
        list(executor.map(stage_1a_send_orders, range(1, TOTAL_PATIENTS + 1)))

    time.sleep(1)

    with ThreadPoolExecutor(max_workers=4) as executor:
        list(executor.map(stage_1b_send_billing, range(1, TOTAL_PATIENTS + 1)))

    elapsed = time.time() - start_time
    total_msgs = sum(metrics.values())
    print(f"[PHASE 1 COMPLETE] Processed {total_msgs:,} HL7 messages in {elapsed:.2f}s ({total_msgs/max(elapsed,0.1):.1f} msgs/sec)")
    print(f"  -> ORM^O01: Accepted(AA)={metrics['orm_aa']:,}, Rejected(AE)={metrics['orm_ae']:,}")
    print(f"  -> DFT^P03: Accepted(AA)={metrics['dft_aa']:,}, Rejected(AE)={metrics['dft_ae']:,}, NetErrors={metrics['errors']:,}")

    run_closed_loop_remediation()
    print_audit_report()
