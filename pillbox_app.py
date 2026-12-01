
import streamlit as st
import hashlib
import pandas as pd
from datetime import datetime
import plotly.express as px

from database import (
    initialize_database,
    get_medications,
    update_medication_status,
    save_event,
    get_events,
    verify_event_chain
)
st.divider()

st.subheader("3. SHA-256 Integrity Verification")

if st.button("🔐 Verify SHA-256 Chain"):
    is_valid, message = verify_event_chain()

    if is_valid:
        st.success("✅ " + message)
    else:
        st.error("🚨 " + message)

st.set_page_config(
    page_title="Smart Pillbox Novelty Log",
    layout="wide"
)

# --------------------------------------------------
# 1. DATABASE INITIALIZATION
# --------------------------------------------------

initialize_database()

# --------------------------------------------------
# 2. LOAD PERSISTENT DATA
# --------------------------------------------------

if "schedule" not in st.session_state:
    rows = get_medications()

    st.session_state.schedule = [
        {
            "Compartment": row["compartment"],
            "Medication": row["medication"],
            "Scheduled": row["scheduled"],
            "Base_Weight_g": row["base_weight"],
            "Status": row["status"]
        }
        for row in rows
    ]

if "novelty_log" not in st.session_state:
    rows = get_events()

    st.session_state.novelty_log = [
        {
            "Log #": row["log_id"],
            "Timestamp": row["timestamp"],
            "Event Type": row["event_type"],
            "Compartment": f"Slot {row['compartment']}",
            "Weight Drop (g)": row["weight_delta"],
            "Details": row["details"],
            "Prev Hash": row["prev_hash"][:14] + "...",
            "SHA-256 Hash": row["curr_hash"][:14] + "..."
        }
        for row in rows
    ]

if "prev_hash" not in st.session_state:
    rows = get_events()
    st.session_state.prev_hash = (
        rows[-1]["curr_hash"] if rows
        else "0" * 64
    )

# --------------------------------------------------
# 3. STATUS UPDATE
# --------------------------------------------------

def update_status(compartment, status):
    for med in st.session_state.schedule:
        if med["Compartment"] == compartment:
            med["Status"] = status
            break

    update_medication_status(compartment, status)


# --------------------------------------------------
# 4. SHA-256 CRYPTOGRAPHIC EVENT LOG
# --------------------------------------------------

def append_novelty_log(
    event_type,
    compartment,
    details,
    weight_delta
):
    timestamp = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    previous_hash = st.session_state.prev_hash

    raw_payload = (
        f"{previous_hash}|{timestamp}|COMP-{compartment}|"
        f"{event_type}|{weight_delta}|{details}"
    )

    current_hash = hashlib.sha256(
        raw_payload.encode("utf-8")
    ).hexdigest()

    # Save complete hash values permanently
    save_event(
        timestamp,
        event_type,
        compartment,
        weight_delta,
        details,
        previous_hash,
        current_hash
    )

    st.session_state.novelty_log.append({
        "Log #": len(st.session_state.novelty_log) + 1,
        "Timestamp": timestamp,
        "Event Type": event_type,
        "Compartment": f"Slot {compartment}",
        "Weight Drop (g)": weight_delta,
        "Details": details,
        "Prev Hash": previous_hash[:14] + "...",
        "SHA-256 Hash": current_hash[:14] + "..."
    })

    st.session_state.prev_hash = current_hash


# --------------------------------------------------
# 5. APPLICATION HEADER
# --------------------------------------------------

st.title("Smart Pillbox Reminder & Cryptographic Novelty Log")

st.markdown(
    "**Dual-Sensor Pill-Removal Verification "
    "(Hall-Effect Lid Sensor + HX711 Load Cell) "
    "with SHA-256 Hash Chaining**"
)


# ==========================================
# STEP 6: DASHBOARD ANALYTICS
# ==========================================

st.divider()
st.header("📊 Medication Analytics Dashboard")

# Medication statistics
total_meds = len(st.session_state.schedule)

on_time = sum(
    1 for med in st.session_state.schedule
    if med["Status"] == "VERIFIED_ON_TIME"
)

late = sum(
    1 for med in st.session_state.schedule
    if med["Status"] == "VERIFIED_LATE"
)

missed = sum(
    1 for med in st.session_state.schedule
    if med["Status"] == "MISSED_ESCALATED"
)

anomalies = sum(
    1 for event in st.session_state.novelty_log
    if event["Event Type"] == "ANOMALY_FALSE_OPEN"
)
pending = sum(
    1 for med in st.session_state.schedule
    if med["Status"] == "PENDING"
)

# Security verification
chain_valid, chain_message = verify_event_chain()

# Dashboard metric cards
m1, m2, m3, m4, m5 = st.columns(5)

m1.metric("Total Medications", total_meds)
m2.metric("On-Time Doses", on_time)
m3.metric("Late / Missed", late + missed)
m4.metric("Pending Doses", pending)
m5.metric("Anomalies", anomalies)
# Medication adherence calculation
completed_doses = on_time + late
eligible_doses = on_time + late + missed

adherence_rate = (
    (completed_doses / eligible_doses) * 100
    if eligible_doses > 0 else 0
)

st.metric(
    "Medication Adherence Rate",
    f"{adherence_rate:.1f}%"
)
dose_data = pd.DataFrame({
    "Dose Status": ["On Time", "Late", "Missed"],
    "Count": [on_time, late, missed]
})

dose_data = dose_data[dose_data["Count"] > 0]

if not dose_data.empty:
    fig2 = px.pie(
        dose_data,
        names="Dose Status",
        values="Count",
        title="Medication Dose Distribution",
        hole=0.4
    )

    st.plotly_chart(fig2, use_container_width=True)
else:
    st.info("No completed or missed doses to display yet.")



# Security status
if chain_valid:
    st.success("🔐 Security Status: " + chain_message)
else:
    st.error("🚨 Security Alert: " + chain_message)

# Event history chart
st.subheader("Medication Event History")

if st.session_state.novelty_log:
    chart_df = pd.DataFrame(st.session_state.novelty_log)

    chart_df["Event Type"] = chart_df["Event Type"].replace({
            "DOSE_VERIFIED": "Dose Verified",
            "VERIFIED_LATE": "Late Dose",
            "ANOMALY_FALSE_OPEN": "False-Open Anomaly",
            "CAREGIVER_ALERT": "Caregiver Alert"
        })

    event_counts = (
        chart_df["Event Type"]
        .value_counts()
        .reset_index()
    )

    event_counts.columns = ["Event Type", "Count"]

    fig = px.bar(
        event_counts,
        x="Event Type",
        y="Count",
        color="Event Type",
        title="Distribution of Medication Events",
        text="Count"
    )

    fig.update_layout(
        xaxis_title="Event Category",
        yaxis_title="Number of Events",
        showlegend=False
    )

    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("No events available for visualization yet.")

st.divider()


col1, col2 = st.columns([1, 1.3])


# --------------------------------------------------
# 6. SENSOR HARDWARE SIMULATOR
# --------------------------------------------------

with col1:

    st.subheader("1. Sensor Hardware Simulator")

    selected_slot = st.selectbox(
        "Select Pillbox Compartment",
        [med["Compartment"]
         for med in st.session_state.schedule]
    )

    sim_time = st.text_input(
        "Simulated Access Time (HH:MM)",
        value="08:04"
    )

    lid_opened = st.checkbox(
        "Hall-Effect Sensor: Lid Opened",
        value=True
    )

    weight_drop = st.number_input(
        "Load-Cell Mass Differential (grams)",
        min_value=0.00,
        max_value=5.00,
        value=0.45,
        step=0.05
    )

    if st.button(
        "Simulate Patient Access",
        type="primary"
    ):

        try:
            act_dt = datetime.strptime(
                sim_time.strip(), "%H:%M"
            )

        except ValueError:
            st.error("Enter a valid time in HH:MM format.")

        else:
            med = next(
                item for item in st.session_state.schedule
                if item["Compartment"] == selected_slot
            )

            sched_dt = datetime.strptime(
                med["Scheduled"], "%H:%M"
            )

            delay_mins = (
                act_dt - sched_dt
            ).total_seconds() / 60.0

            # Handle a schedule close to midnight
            delay_mins = (
                (delay_mins + 720) % 1440
            ) - 720

            if not lid_opened:

                st.warning(
                    "No lid actuation detected."
                )

            elif weight_drop < 0.05:

                update_status(
                    selected_slot,
                    "FALSE_OPEN_ALERT"
                )

                append_novelty_log(
                    "ANOMALY_FALSE_OPEN",
                    selected_slot,
                    f"Lid opened for {med['Medication']} "
                    "with zero mass drop.",
                    weight_drop
                )

                st.error(
                    "Anomaly Logged: Lid opened "
                    "without detectable pill removal!"
                )

            elif abs(delay_mins) <= 15:

                update_status(
                    selected_slot,
                    "VERIFIED_ON_TIME"
                )

                append_novelty_log(
                    "DOSE_VERIFIED",
                    selected_slot,
                    f"{med['Medication']} removed on time "
                    f"(Delay: {delay_mins:.0f}m).",
                    weight_drop
                )

                st.success(
                    "Pill-removal event verified "
                    "and hash-chained!"
                )

            else:

                update_status(
                    selected_slot,
                    "VERIFIED_LATE"
                )

                append_novelty_log(
                    "LATE_DOSE_LOGGED",
                    selected_slot,
                    f"{med['Medication']} removed late "
                    f"(Delay: {delay_mins:.0f}m).",
                    weight_drop
                )

                st.info(
                    "Late pill-removal event logged."
                )


    # --------------------------------------------------
    # 7. MISSED-DOSE ESCALATION
    # --------------------------------------------------

    st.divider()

    st.subheader("2. Missed-Dose Escalation Check")

    check_time = st.text_input(
        "Current System Clock (HH:MM)",
        value="20:45"
    )

    if st.button("Run Escalation Scan"):

        try:
            curr_dt = datetime.strptime(
                check_time.strip(), "%H:%M"
            )

        except ValueError:
            st.error(
                "Enter a valid time in HH:MM format."
            )

        else:
            escalated_count = 0

            for med in st.session_state.schedule:

                if med["Status"] == "PENDING":

                    sched_dt = datetime.strptime(
                        med["Scheduled"], "%H:%M"
                    )

                    overdue_minutes = (
                        curr_dt - sched_dt
                    ).total_seconds() / 60.0

                    if 30 < overdue_minutes < 1440:

                        update_status(
                            med["Compartment"],
                            "MISSED_ESCALATED"
                        )

                        append_novelty_log(
                            "CAREGIVER_ALERT",
                            med["Compartment"],
                            f"MISSED: {med['Medication']} "
                            "exceeded 30-minute window.",
                            0.0
                        )

                        escalated_count += 1

            st.warning(
                f"Escalation scan completed. "
                f"{escalated_count} missed dose(s) detected."
            )


# --------------------------------------------------
# 8. LIVE COMPARTMENT STATUS
# --------------------------------------------------

with col2:

    st.subheader("3. Live Compartment Status")

    st.dataframe(
        pd.DataFrame(st.session_state.schedule),
        use_container_width=True,
        hide_index=True
    )

    # --------------------------------------------------
    # 9. PERSISTENT CRYPTOGRAPHIC LOG
    # --------------------------------------------------

    st.subheader(
        "4. Tamper-Evident Novelty Log (SHA-256 Chain)"
    )

    if st.session_state.novelty_log:

        st.dataframe(
            pd.DataFrame(st.session_state.novelty_log),
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info(
            "No sensor events recorded yet. "
            "Trigger a simulation on the left."
        )


# --------------------------------------------------
# 10. DATABASE SUMMARY
# --------------------------------------------------

st.divider()

st.subheader("5. System Summary")

total_medicines = len(st.session_state.schedule)

verified = sum(
    1 for med in st.session_state.schedule
    if med["Status"] == "VERIFIED_ON_TIME"
)

missed = sum(
    1 for med in st.session_state.schedule
    if med["Status"] == "MISSED_ESCALATED"
)

anomalies = sum(
    1 for med in st.session_state.schedule
    if med["Status"] == "FALSE_OPEN_ALERT"
)
# Count pending medications
pending = sum(
    1 for med in st.session_state.schedule
    if med["Status"] == "PENDING"
)

c1, c2, c3, c4 = st.columns(4)

c1.metric("Total Compartments", total_medicines)
c2.metric("Verified Events", verified)
c3.metric("Missed Doses", missed)
c4.metric("Anomalies", anomalies)

st.caption(
    f"Total persistent cryptographic events: "
    f"{len(st.session_state.novelty_log)}"
)
