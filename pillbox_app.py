import io
import streamlit as st
import sqlite3
import hashlib
import pandas as pd
import matplotlib.pyplot as plt
from datetime import datetime, timedelta

st.set_page_config(page_title="Pillora- ", layout="wide")

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_FILE = str(BASE_DIR / "pillguard_nl_ledger.db")
CAREGIVER_PIN = "4321"
GENESIS_HASH = "0" * 64

# ==============================================================================
# INVENTION 1: CRYPTOGRAPHIC TAMPER-EVIDENT NOVELTY LOG (SQLITE SHA-256 LEDGER)
# ==============================================================================
class NoveltyLedger:
    def __init__(self, db_path=DB_FILE):
        self.db_path = db_path
        self._init_schema()

    def _init_schema(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS novelty_log (
                    seq_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    slot_id INTEGER NOT NULL,
                    event_type TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    ewma_latency REAL NOT NULL,
                    escalation_tier TEXT NOT NULL,
                    details TEXT NOT NULL,
                    prev_hash TEXT NOT NULL,
                    curr_hash TEXT NOT NULL
                )
            """)

    @staticmethod
    def _compute_digest(prev_hash, timestamp, slot_id, event_type, confidence, ewma_latency, tier, details):
        canonical_payload = (
            f"{prev_hash}|{timestamp}|SLOT-{slot_id}|{event_type}|"
            f"{confidence:.3f}|{ewma_latency:.2f}|{tier}|{details}"
        )
        return hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()

    def commit_event(self, slot_id, event_type, confidence, ewma_latency, tier, details):
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute("SELECT curr_hash FROM novelty_log ORDER BY seq_id DESC LIMIT 1").fetchone()
            prev_hash = row[0] if row else GENESIS_HASH
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
            curr_hash = self._compute_digest(
                prev_hash, timestamp, slot_id, event_type, confidence, ewma_latency, tier, details
            )
            conn.execute("""
                INSERT INTO novelty_log
                (timestamp, slot_id, event_type, confidence, ewma_latency, escalation_tier, details, prev_hash, curr_hash)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (timestamp, slot_id, event_type, confidence, ewma_latency, tier, details, prev_hash, curr_hash))
        return curr_hash

    def verify_chain(self):
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute("""
                SELECT seq_id, timestamp, slot_id, event_type, confidence, ewma_latency,
                       escalation_tier, details, prev_hash, curr_hash
                FROM novelty_log ORDER BY seq_id ASC
            """).fetchall()

        if not rows:
            return True, None, "Genesis Ready (0 Committed Records)"

        expected_prev = GENESIS_HASH
        for r in rows:
            seq_id, ts, slot_id, ev, conf, ewma, tier, det, p_hash, c_hash = r
            if p_hash != expected_prev:
                return False, seq_id, f"Chain Linkage Broken at Sequence #{seq_id}"
            recomputed = self._compute_digest(p_hash, ts, slot_id, ev, conf, ewma, tier, det)
            if recomputed != c_hash:
                return False, seq_id, f"Payload Forgery Detected at Sequence #{seq_id}"
            expected_prev = c_hash

        return True, None, f"Chain Intact ({len(rows)} Verified SHA-256 Blocks)"

    def fetch_all(self):
        with sqlite3.connect(self.db_path) as conn:
            return pd.read_sql_query("SELECT * FROM novelty_log ORDER BY seq_id DESC", conn)

    def clear_for_demo(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DELETE FROM novelty_log")
            conn.execute("DELETE FROM sqlite_sequence WHERE name='novelty_log'")


# ==============================================================================
# INVENTION 2: DUAL-MODAL PHYSICAL INTAKE VERIFIER (DualModalVerifier)
# ==============================================================================
class DualModalVerifier:
    @staticmethod
    def evaluate(lid_open, dwell_sec, ir_interrupted, mass_delta_g, expected_mass_g, shock_g):
        # 1. Mechanical Tamper / Drop Shock Filter (> 1.8g)
        if shock_g > 1.8:
            return "TAMPER_SHOCK", 0.0, f"Triaxial shock exceeded limit ({shock_g:.2f}g > 1.8g)."

        # 2. Lid Closed Check
        if not lid_open:
            return "NO_ACCESS", 0.0, "Hall-effect lid switch remained closed."

        # 3. Over-Removal Safety Check (> 1.45x expected tablet mass)
        if mass_delta_g > 1.45 * expected_mass_g:
            return "OVER_REMOVAL_WARNING", 0.25, (
                f"Excess mass removed ({mass_delta_g:.2f}g > {1.45 * expected_mass_g:.2f}g limit)."
            )

        # 4. Multi-Sensor Confidence Fusion C in [0, 1]
        s_hall = 0.25 if dwell_sec >= 1.2 else 0.05
        s_ir = 0.25 if ir_interrupted else 0.0
        rel_error = abs(mass_delta_g - expected_mass_g) / expected_mass_g
        s_mass = 0.50 if rel_error <= 0.18 else (0.15 if mass_delta_g > 0 else 0.0)

        confidence = round(s_hall + s_ir + s_mass, 3)

        if confidence >= 0.75:
            return "VERIFIED_INTAKE", confidence, (
                f"Genuine intake verified (C={confidence:.2f}, Δm={mass_delta_g:.2f}g, dwell={dwell_sec:.1f}s)."
            )
        return "FALSE_OPEN_NO_REMOVAL", confidence, (
            f"Lid opened without valid tablet extraction (C={confidence:.2f} < 0.75)."
        )


# ==============================================================================
# INVENTION 3: RISK-WEIGHTED EWMA ADAPTIVE ESCALATION (AdaptiveEscalationEngine)
# ==============================================================================
class AdaptiveEscalationEngine:
    CRITICALITY_WEIGHTS = {"CRITICAL": 1.40, "HIGH": 1.20, "ROUTINE": 1.00}

    @classmethod
    def compute_escalation(cls, prev_ewma, current_latency_min, criticality):
        # L_hat_t = 0.35 * L_t + 0.65 * L_hat_{t-1}
        updated_ewma = round(0.35 * current_latency_min + 0.65 * prev_ewma, 2)
        risk_adjusted_latency = updated_ewma * cls.CRITICALITY_WEIGHTS[criticality]

        if risk_adjusted_latency <= 5.0:
            tier = "T0: Local Box LED/Buzzer"
            lead_advance_min = 0
        elif risk_adjusted_latency <= 15.0:
            tier = "T1: Patient Push/Voice"
            lead_advance_min = 5
        elif risk_adjusted_latency <= 25.0:
            tier = "T2: Caregiver SMS Alert"
            lead_advance_min = 10
        else:
            tier = "T3: Clinician Escalation"
            lead_advance_min = 15

        return updated_ewma, tier, lead_advance_min


# ==============================================================================
# STREAMLIT TELEMETRY & INTERLOCK CONTROLLER (INVENTION 4 + UI)
# ==============================================================================
ledger = NoveltyLedger()

if "slots" not in st.session_state:
    st.session_state.slots = [
        {"Slot": 1, "Medication": "Warfarin 5mg", "Criticality": "CRITICAL", "Expected_g": 0.40,
         "min_interval_hours": 12, "Last_Verified_Time": None, "EWMA_min": 4.0, "Lead_Advance_min": 0,
         "Tier": "T0: Local Box LED/Buzzer", "Status": "PENDING"},
        {"Slot": 2, "Medication": "Metformin 500mg", "Criticality": "HIGH", "Expected_g": 0.60,
         "min_interval_hours": 8, "Last_Verified_Time": None, "EWMA_min": 6.0, "Lead_Advance_min": 0,
         "Tier": "T0: Local Box LED/Buzzer", "Status": "PENDING"},
        {"Slot": 3, "Medication": "Atorvastatin 20mg", "Criticality": "ROUTINE", "Expected_g": 0.35,
         "min_interval_hours": 24, "Last_Verified_Time": None, "EWMA_min": 3.0, "Lead_Advance_min": 0,
         "Tier": "T0: Local Box LED/Buzzer", "Status": "PENDING"},
    ]

st.title("🛡️ Pilloara: Cryptographic Dual-Modal Smart Pillbox")
st.caption("Implementation of DualModalVerifier, EWMA Adaptive Escalation, Anti-Double-Dose PIN Lock & SQLite SHA-256 Ledger")

ledger_df = ledger.fetch_all()
is_valid, bad_seq, chain_status = ledger.verify_chain()

# Restore medication status from persistent SQLite ledger
if not ledger_df.empty:
    for slot in st.session_state.slots:

        intake_events = ledger_df[
            (ledger_df["slot_id"] == slot["Slot"]) &
            (ledger_df["event_type"] == "VERIFIED_INTAKE")
        ]

        if not intake_events.empty:
            latest = intake_events.sort_values("timestamp").iloc[-1]

            verified_at = datetime.fromisoformat(
                str(latest["timestamp"])
            )

            slot["Last_Verified_Time"] = verified_at.strftime("%H:%M:%S")

            elapsed_hours = (
                datetime.now() - verified_at
            ).total_seconds() / 3600

            if elapsed_hours < slot["min_interval_hours"]:
                slot["Status"] = "VERIFIED_INTAKE"
            else:
                slot["Status"] = "PENDING"

# Top KPI Ribbon
total_meds = len(st.session_state.slots)
verified_cnt = sum(1 for s in st.session_state.slots if s["Status"] == "VERIFIED_INTAKE")
blocked_cnt = int((ledger_df["event_type"] == "DOUBLE_DOSE_BLOCKED").sum()) if not ledger_df.empty else 0
anomaly_cnt = int(ledger_df["event_type"].isin(["FALSE_OPEN_NO_REMOVAL", "OVER_REMOVAL_WARNING", "TAMPER_SHOCK"]).sum()) if not ledger_df.empty else 0
adherence_pct = int((verified_cnt / total_meds) * 100)

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Total Medications", total_meds)
k2.metric("Adherence Rate", f"{adherence_pct}%", f"{verified_cnt}/{total_meds} Verified")
k3.metric("Double-Doses Blocked", blocked_cnt)
k4.metric("Sensor Anomalies", anomaly_cnt)
k5.metric("SHA-256 Chain", "VERIFIED" if is_valid else f"TAMPERED #{bad_seq}")

if is_valid:
    st.success(f"**Ledger Integrity Status:** {chain_status}")
else:
    st.error(f"**CRITICAL SECURITY BREACH:** {chain_status}")

st.divider()

col_left, col_right = st.columns([1.05, 1.35])

with col_left:
    st.subheader("⚙️ Hardware Sensor & Interlock Simulator")
    selected_slot = st.selectbox("Target Compartment Slot", [1, 2, 3])
    slot = next(s for s in st.session_state.slots if s["Slot"] == selected_slot)

    s_c1, s_c2 = st.columns(2)
    lid_open = s_c1.checkbox("Hall-Effect Lid Open", value=True)
    ir_break = s_c2.checkbox("IR Beam Interrupted", value=True)
    dwell_sec = st.slider("Hall Lid Dwell Time (s) [≥ 1.2s]", 0.0, 8.0, 2.2, 0.2)
    mass_delta = st.number_input(
        f"Load-Cell Δm (g) [Target: {slot['Expected_g']}g ±18%]", 0.00, 3.00, float(slot["Expected_g"]), 0.05
    )
    shock_g = st.slider("Triaxial Shock Sensor (g) [Limit ≤ 1.8g]", 0.0, 3.0, 0.15, 0.05)
    resp_latency = st.number_input("Observed Patient Response Latency (mins)", 0.0, 60.0, 4.0, 1.0)
    pin_entry = st.text_input("Caregiver Override PIN (Default: 4321)", type="password")
    btn1, btn2, btn3 = st.columns(3)

    if btn1.button("Execute Access", type="primary", use_container_width=True):
        locked = slot["Status"] == "VERIFIED_INTAKE"        ""

        if locked and pin_entry != CAREGIVER_PIN:
            ledger.commit_event(
                selected_slot, "DOUBLE_DOSE_BLOCKED", 0.0,
                slot["EWMA_min"], slot["Tier"],
                f"Blocked repeat access within {slot['min_interval_hours']}h cooldown window."
            )
            st.rerun()

        else:
            if locked and pin_entry == CAREGIVER_PIN:
                ledger.commit_event(
                    selected_slot, "CAREGIVER_OVERRIDE", 1.0,
                    slot["EWMA_min"], slot["Tier"],
                    f"Authorized PIN override accepted for {slot['Medication']}."
                )

            ev_type, conf, diag = DualModalVerifier.evaluate(
                lid_open, dwell_sec, ir_break,
                mass_delta, slot["Expected_g"], shock_g
            )

            new_ewma, next_tier, lead_adv = AdaptiveEscalationEngine.compute_escalation(
                slot["EWMA_min"], resp_latency, slot["Criticality"]
            )

            slot["EWMA_min"] = new_ewma
            slot["Tier"] = next_tier
            slot["Lead_Advance_min"] = lead_adv

            if ev_type == "VERIFIED_INTAKE":
                slot["Status"] = "VERIFIED_INTAKE"
                slot["Last_Verified_Time"] = datetime.now().strftime("%H:%M:%S")

            ledger.commit_event(
                selected_slot, ev_type, conf, new_ewma, next_tier, diag
            )
            st.rerun()

    if btn2.button("Simulate Forgery", use_container_width=True):
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute("""
                UPDATE novelty_log
                SET confidence = CASE
                    WHEN confidence = 0.999 THEN 0.123
                    ELSE 0.999
                END
                WHERE seq_id = 1
            """)
        st.rerun()

    if btn3.button("Reset Ledger", use_container_width=True):
        ledger.clear_for_demo()
        st.session_state.clear()
        st.rerun()

with col_right:
    st.subheader("📊 Telemetry & Dose Distribution")
    v1, v2 = st.columns(2)
    with v1:
        if not ledger_df.empty:
            counts = ledger_df["event_type"].value_counts().reset_index()
            counts.columns = ["Event", "Count"]
            st.bar_chart(counts, x="Event", y="Count", color="#1d4ed8", height=220)
        else:
            st.info("Execute an access event to populate charts.")
    with v2:
        pending_cnt = total_meds - verified_cnt
        fig, ax = plt.subplots(figsize=(3.4, 2.6), facecolor="none")
        vals = [verified_cnt, pending_cnt, anomaly_cnt, blocked_cnt]
        lbls = ["Verified", "Pending", "Anomalies", "Blocked"]
        clrs = ["#16a34a", "#64748b", "#dc2626", "#f59e0b"]
        filt = [(l, v, c) for l, v, c in zip(lbls, vals, clrs) if v > 0]
        if filt:
            fl, fv, fc = zip(*filt)
            ax.pie(fv, labels=fl, autopct="%1.0f%%", startangle=140, colors=fc, pctdistance=0.75,
                   wedgeprops=dict(width=0.42, edgecolor="white"), textprops=dict(fontsize=8, fontweight="bold"))
            ax.text(0, 0, f"{adherence_pct}%", ha="center", va="center", fontsize=11, fontweight="bold")
        buf = io.BytesIO()
        fig.savefig(buf, format="png", transparent=True, bbox_inches="tight", dpi=200)
        buf.seek(0)
        st.image(buf, width="stretch")

    st.subheader("🗄️ Compartment Cooldown & EWMA State Table")
    st.dataframe(pd.DataFrame(st.session_state.slots), use_container_width=True, hide_index=True)

st.subheader("⛓️ Append-Only SQLite SHA-256 Novelty Ledger")
if not ledger_df.empty:
    disp = ledger_df.copy()
    disp["prev_hash"] = disp["prev_hash"].str[:10] + "..."
    disp["curr_hash"] = disp["curr_hash"].str[:14] + "..."
    st.dataframe(disp, use_container_width=True, hide_index=True)
