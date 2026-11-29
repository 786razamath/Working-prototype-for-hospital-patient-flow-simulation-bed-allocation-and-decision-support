
import streamlit as st
import pandas as pd
import plotly.express as px

from hospital_model import (
    HospitalConfig,
    run_multi_ward_simulation,
    calculate_ward_performance
)


# ------------------------------------------------------------
# 1. PAGE CONFIGURATION
# ------------------------------------------------------------

st.set_page_config(
    page_title="Hospital Bed Management Simulator",
    page_icon="🏥",
    layout="wide"
)

st.title("Hospital Patient Flow & Bed Management Simulator")

st.write(
    "An interactive discrete-event simulation prototype "
    "for analysing hospital bed capacity and patient flow."
)

st.info(
    "Research prototype: all default patient demand and "
    "classification values are illustrative, not clinical data."
)


# ------------------------------------------------------------
# 2. SIDEBAR: HOSPITAL CONFIGURATION
# ------------------------------------------------------------

st.sidebar.header("Hospital Configuration")

general_beds = st.sidebar.number_input(
    "General Ward Beds",
    min_value=1,
    max_value=200,
    value=10
)

icu_beds = st.sidebar.number_input(
    "ICU Beds",
    min_value=1,
    max_value=100,
    value=4
)

surgical_beds = st.sidebar.number_input(
    "Surgical Ward Beds",
    min_value=1,
    max_value=200,
    value=6
)

st.sidebar.divider()

st.sidebar.header("Patient Demand")

mean_interarrival = st.sidebar.slider(
    "Mean time between patient arrivals (hours)",
    min_value=1.0,
    max_value=20.0,
    value=5.0,
    step=0.5
)

st.sidebar.caption(
    "A smaller value means patients arrive more frequently."
)

st.sidebar.divider()

st.sidebar.header("Simulation Settings")

warm_up = st.sidebar.number_input(
    "Warm-up period (hours)",
    min_value=0,
    max_value=1000,
    value=100
)

collection = st.sidebar.number_input(
    "Data collection period (hours)",
    min_value=100,
    max_value=10000,
    value=1000
)

replications = st.sidebar.slider(
    "Number of replications",
    min_value=1,
    max_value=30,
    value=5
)

seed = st.sidebar.number_input(
    "Random seed",
    min_value=0,
    max_value=100000,
    value=42
)


# ------------------------------------------------------------
# 3. RUN HOSPITAL SIMULATION
# ------------------------------------------------------------

run_button = st.button(
    "Run Hospital Simulation",
    type="primary"
)

if run_button:

    ward_capacity = {
        "General": int(general_beds),
        "ICU": int(icu_beds),
        "Surgical": int(surgical_beds)
    }

    config = HospitalConfig(
        mean_interarrival=float(mean_interarrival),
        warm_up_period=float(warm_up),
        collection_period=float(collection),
        random_seed=int(seed)
    )

    all_results = []
    last_patient_records = None

    progress = st.progress(0)

    with st.spinner("Running hospital simulations..."):

        for replication in range(replications):

            replication_config = HospitalConfig(
                mean_interarrival=config.mean_interarrival,
                admission_min=config.admission_min,
                admission_mode=config.admission_mode,
                admission_max=config.admission_max,
                los_min=config.los_min,
                los_mode=config.los_mode,
                los_max=config.los_max,
                warm_up_period=config.warm_up_period,
                collection_period=config.collection_period,
                random_seed=config.random_seed + replication
            )

            patients, capacities = run_multi_ward_simulation(
                replication_config,
                ward_capacity
            )

            performance = calculate_ward_performance(
                patients,
                capacities,
                replication_config
            )

            performance["Replication"] = replication + 1

            all_results.append(performance)

            if replication == replications - 1:
                last_patient_records = patients

            progress.progress(
                (replication + 1) / replications
            )

    # --------------------------------------------------------
    # 4. COMBINE REPLICATION RESULTS
    # --------------------------------------------------------

    replication_results = pd.concat(
        all_results,
        ignore_index=True
    )

    summary = (
        replication_results
        .groupby("Ward")
        .agg({
            "Bed Capacity": "mean",
            "Patients Arrived": "mean",
            "Patients Allocated": "mean",
            "Average Waiting Time (Hours)": "mean",
            "Occupied Bed Hours": "mean",
            "Bed Utilisation (%)": "mean"
        })
        .reset_index()
    )

    st.success("Simulation completed successfully.")

    # --------------------------------------------------------
    # 5. OVERALL PERFORMANCE INDICATORS
    # --------------------------------------------------------

    st.header("Hospital Performance Summary")

    col1, col2, col3, col4 = st.columns(4)

    # Average total arrivals per replication
    total_arrivals = summary["Patients Arrived"].sum()

    # Average total allocated patients per replication
    total_allocated = summary["Patients Allocated"].sum()

    # Patient-weighted waiting time across all wards
    valid_waits = replication_results.dropna(
        subset=["Average Waiting Time (Hours)"]
    )

    valid_waits = valid_waits[
        valid_waits["Patients Allocated"] > 0
    ]

    total_waiting_time = (
        valid_waits["Average Waiting Time (Hours)"] *
        valid_waits["Patients Allocated"]
    ).sum()

    total_waiting_patients = valid_waits[
        "Patients Allocated"
    ].sum()

    average_wait = (
        total_waiting_time / total_waiting_patients
        if total_waiting_patients > 0 else 0
    )

    # Bed-capacity-weighted utilisation across replications
    total_occupied_hours = (
        replication_results["Occupied Bed Hours"].sum()
    )

    total_available_bed_hours = (
        replication_results["Bed Capacity"] *
        float(collection)
    ).sum()

    average_utilisation = (
        total_occupied_hours / total_available_bed_hours * 100
        if total_available_bed_hours > 0 else 0
    )

    col1.metric(
        "Average Patient Arrivals",
        f"{total_arrivals:.1f}"
    )

    col2.metric(
        "Average Patients Allocated",
        f"{total_allocated:.1f}"
    )

    col3.metric(
        "Average Waiting Time",
        f"{average_wait:.2f} hours"
    )

    col4.metric(
        "Average Bed Utilisation",
        f"{average_utilisation:.1f}%"
    )

    st.caption(
        "Overall waiting time is weighted by allocated patients. "
        "Bed utilisation is weighted by available bed-hours. "
        "Arrival and allocation counts are averages across replications."
    )

    # --------------------------------------------------------
    # 6. WARD-WISE PERFORMANCE TABLE
    # --------------------------------------------------------

    st.subheader("Ward-wise Performance")

    st.dataframe(
        summary.round(2),
        use_container_width=True,
        hide_index=True
    )

    # --------------------------------------------------------
    # 7. WAITING TIME CHART
    # --------------------------------------------------------

    st.subheader("Average Patient Waiting Time")

    wait_chart_data = summary.copy()

    wait_chart_data[
        "Average Waiting Time (Hours)"
    ] = wait_chart_data[
        "Average Waiting Time (Hours)"
    ].fillna(0)

    wait_chart = px.bar(
        wait_chart_data,
        x="Ward",
        y="Average Waiting Time (Hours)",
        color="Ward",
        title="Average Waiting Time by Ward",
        labels={
            "Average Waiting Time (Hours)": "Waiting Time (Hours)"
        }
    )

    st.plotly_chart(
        wait_chart,
        use_container_width=True
    )

    # --------------------------------------------------------
    # 8. BED UTILISATION CHART
    # --------------------------------------------------------

    st.subheader("Hospital Bed Utilisation")

    utilisation_chart = px.bar(
        summary,
        x="Ward",
        y="Bed Utilisation (%)",
        color="Ward",
        title="Bed Utilisation by Ward",
        labels={
            "Bed Utilisation (%)": "Bed Utilisation (%)"
        }
    )

    utilisation_chart.update_layout(
        yaxis_title="Bed Utilisation (%)"
    )

    st.plotly_chart(
        utilisation_chart,
        use_container_width=True
    )

    # --------------------------------------------------------
    # 9. REPLICATION RESULTS
    # --------------------------------------------------------

    st.subheader("Replication Results")

    st.dataframe(
        replication_results.round(2),
        use_container_width=True,
        hide_index=True
    )

    # --------------------------------------------------------
    # 10. PATIENT SIMULATION RECORDS
    # --------------------------------------------------------

    st.subheader("Patient Simulation Records")

    st.caption(
        "Patient records from the final simulation replication."
    )

    st.dataframe(
        last_patient_records.head(50),
        use_container_width=True,
        hide_index=True
    )

    # --------------------------------------------------------
    # 11. DOWNLOAD SIMULATION RESULTS
    # --------------------------------------------------------

    st.subheader("Download Simulation Results")

    patient_csv = last_patient_records.to_csv(
        index=False
    ).encode("utf-8")

    summary_csv = summary.to_csv(
        index=False
    ).encode("utf-8")

    replication_csv = replication_results.to_csv(
        index=False
    ).encode("utf-8")

    download_col1, download_col2, download_col3 = st.columns(3)

    with download_col1:
        st.download_button(
            "Download Patient Records",
            data=patient_csv,
            file_name="hospital_patient_records.csv",
            mime="text/csv"
        )

    with download_col2:
        st.download_button(
            "Download Performance Summary",
            data=summary_csv,
            file_name="hospital_performance_summary.csv",
            mime="text/csv"
        )

    with download_col3:
        st.download_button(
            "Download Replication Results",
            data=replication_csv,
            file_name="hospital_replication_results.csv",
            mime="text/csv"
        )


# ------------------------------------------------------------
# 12. ABOUT THE RESEARCH PROTOTYPE
# ------------------------------------------------------------

else:

    st.warning(
        "Configure the hospital settings in the sidebar "
        "and click 'Run Hospital Simulation' to begin."
    )

    st.markdown(
        """
        ### About this simulator

        This research prototype explores how hospital bed capacity
        and patient arrival rates affect:

        - Patient waiting times
        - Ward-level bed utilisation
        - Patient allocation
        - Hospital resource performance

        ### Simulation approach

        The model uses discrete-event simulation to represent
        patient arrivals, bed requests, admission processing,
        hospital stays and discharge.

        ### Research limitations

        Patient demand, classification probabilities and length-of-stay
        distributions are illustrative assumptions. They do not
        represent real hospital or clinical data.
        """
    )

    st.markdown("---")

    st.caption(
        "Developed by Ali Raza | Mathematics Research Prototype | Version 0.2"
    )



st.divider()
st.header("Developer Profile & Research Information")

col1, col2 = st.columns(2)

with col1:
    st.subheader("Developer Profile")
    st.write("**Ali Raza**")
    st.write("Lecturer in Mathematics (BPS-17)")
    st.write("Higher Education Department, Government of Punjab, Pakistan")
    st.write("MPhil Mathematics – University of the Punjab, Lahore")
    st.write("Research: Fuzzy Mathematics and Decision-Making")

with col2:
    st.subheader("Technical Expertise")
    st.write("Python, SimPy, Streamlit, NumPy, Pandas, Matplotlib and Plotly")
    st.write("Discrete-Event Simulation and Mathematical Modelling")
    st.write("Machine Learning and Data Analytics")
    st.write("Statistical Analysis and Data Visualisation")
    st.write("Healthcare Decision Support and Optimisation")

st.subheader("Research Interests")

research_interests = [
    "Machine Learning and Explainable Artificial Intelligence (XAI)",
    "Mathematical Modelling, Simulation and Healthcare Applications",
    "Decision Support Systems and Healthcare Optimisation",
    "Fuzzy Set Theory, Fuzzy Topology and Multi-Attribute Decision-Making",
    "Correlation Measures, Statistical Learning and Predictive Analytics",
    "Applied and Computational Mathematics"
]

for interest in research_interests:
    st.markdown(f"- {interest}")

st.subheader("Project Information")
st.write("**Hospital Patient Flow & Bed Management Simulator**")
st.write(
    "A Python-based research prototype designed to simulate hospital "
    "patient flow, analyse bed occupancy, evaluate hospital capacity, "
    "and support evidence-based decision-making in healthcare management."
)

st.write("**Core Technologies:** Python, SimPy, Pandas, NumPy, Streamlit and Plotly")

st.caption(
    "Hospital Patient Flow & Bed Management Simulator | "
    "Version 0.1 | Research Prototype | Developed by Ali Raza"
)



# ============================================================
# STAGE 2: BED CAPACITY SCENARIO COMPARISON
# ============================================================

# STAGE2_SCENARIO_COMPARISON_V1

st.divider()
st.header("Bed Capacity Scenario Comparison")

st.write(
    "Compare the current hospital bed capacity with an "
    "alternative configuration under the same patient-demand "
    "assumptions."
)

st.caption(
    "Both scenarios use identical random seeds for each "
    "replication to support a fair comparison. "
    "Results are illustrative, not clinical predictions."
)

with st.expander("Configure alternative hospital scenario", expanded=True):

    st.write("Baseline capacity is taken from the main sidebar settings.")

    alt_col1, alt_col2, alt_col3 = st.columns(3)

    with alt_col1:
        alt_general = st.number_input(
            "Alternative General beds",
            min_value=1,
            max_value=200,
            value=min(200, int(general_beds) + 2),
            key="stage2_alt_general"
        )

    with alt_col2:
        alt_icu = st.number_input(
            "Alternative ICU beds",
            min_value=1,
            max_value=100,
            value=min(100, int(icu_beds) + 1),
            key="stage2_alt_icu"
        )

    with alt_col3:
        alt_surgical = st.number_input(
            "Alternative Surgical beds",
            min_value=1,
            max_value=200,
            value=min(200, int(surgical_beds) + 1),
            key="stage2_alt_surgical"
        )

    compare_button = st.button(
        "Run Scenario Comparison",
        type="primary",
        key="stage2_compare_button"
    )


def run_capacity_scenario(capacity, scenario_name):

    results = []

    for rep in range(int(replications)):

        scenario_config = HospitalConfig(
            mean_interarrival=float(mean_interarrival),
            warm_up_period=float(warm_up),
            collection_period=float(collection),
            random_seed=int(seed) + rep
        )

        patients, capacities = run_multi_ward_simulation(
            scenario_config,
            ward_capacity=capacity
        )

        performance = calculate_ward_performance(
            patients,
            capacities,
            scenario_config
        )

        performance["Replication"] = rep + 1
        performance["Scenario"] = scenario_name

        results.append(performance)

    return pd.concat(results, ignore_index=True)


def calculate_scenario_summary(results, scenario_name):

    allocated = results["Patients Allocated"].sum()
    arrivals = results["Patients Arrived"].sum()

    weighted_wait = (
        results["Average Waiting Time (Hours)"].fillna(0)
        * results["Patients Allocated"]
    ).sum()

    average_wait = (
        weighted_wait / allocated if allocated > 0 else 0
    )

    occupied_hours = results["Occupied Bed Hours"].sum()

    available_hours = (
        results["Bed Capacity"] * float(collection)
    ).sum()

    utilisation = (
        occupied_hours / available_hours * 100
        if available_hours > 0 else 0
    )

    return {
        "Scenario": scenario_name,
        "Total Beds": int(results.groupby("Replication")["Bed Capacity"].sum().mean()),
        "Average Patient Arrivals": arrivals / int(replications),
        "Average Patients Allocated": allocated / int(replications),
        "Average Waiting Time (Hours)": average_wait,
        "Bed Utilisation (%)": utilisation
    }


if compare_button:

    baseline_capacity = {
        "General": int(general_beds),
        "ICU": int(icu_beds),
        "Surgical": int(surgical_beds)
    }

    alternative_capacity = {
        "General": int(alt_general),
        "ICU": int(alt_icu),
        "Surgical": int(alt_surgical)
    }

    with st.spinner("Running both hospital scenarios..."):

        baseline_results = run_capacity_scenario(
            baseline_capacity,
            "Baseline"
        )

        alternative_results = run_capacity_scenario(
            alternative_capacity,
            "Alternative"
        )

    overall = pd.DataFrame([
        calculate_scenario_summary(
            baseline_results, "Baseline"
        ),
        calculate_scenario_summary(
            alternative_results, "Alternative"
        )
    ])

    st.success("Scenario comparison completed successfully.")

    st.subheader("Overall Scenario Comparison")

    st.dataframe(
        overall.round(2),
        use_container_width=True,
        hide_index=True
    )

    st.subheader("Performance Changes")

    baseline_wait = overall.iloc[0]["Average Waiting Time (Hours)"]
    alternative_wait = overall.iloc[1]["Average Waiting Time (Hours)"]

    baseline_util = overall.iloc[0]["Bed Utilisation (%)"]
    alternative_util = overall.iloc[1]["Bed Utilisation (%)"]

    change_col1, change_col2, change_col3 = st.columns(3)

    wait_change = alternative_wait - baseline_wait
    util_change = alternative_util - baseline_util

    wait_reduction = (
        (baseline_wait - alternative_wait) / baseline_wait * 100
        if baseline_wait > 0 else None
    )

    change_col1.metric(
        "Waiting Time Change",
        f"{wait_change:+.3f} hours",
        delta=(
            f"{wait_reduction:.1f}% reduction"
            if wait_reduction is not None
            else "Baseline waiting time is zero"
        ),
        delta_color="inverse"
    )

    change_col2.metric(
        "Bed Utilisation Change",
        f"{util_change:+.2f} percentage points"
    )

    change_col3.metric(
        "Additional Beds",
        int(alternative_capacity["General"]
            + alternative_capacity["ICU"]
            + alternative_capacity["Surgical"]
            - sum(baseline_capacity.values()))
    )

    st.subheader("Ward-wise Scenario Comparison")

    ward_comparison = []

    for scenario_name, data in [
        ("Baseline", baseline_results),
        ("Alternative", alternative_results)
    ]:

        for ward, group in data.groupby("Ward"):

            ward_allocated = group["Patients Allocated"].sum()

            ward_wait = (
                (
                    group["Average Waiting Time (Hours)"].fillna(0)
                    * group["Patients Allocated"]
                ).sum() / ward_allocated
                if ward_allocated > 0 else 0
            )

            ward_available = (
                group["Bed Capacity"] * float(collection)
            ).sum()

            ward_utilisation = (
                group["Occupied Bed Hours"].sum()
                / ward_available * 100
                if ward_available > 0 else 0
            )

            ward_comparison.append({
                "Scenario": scenario_name,
                "Ward": ward,
                "Average Waiting Time (Hours)": ward_wait,
                "Bed Utilisation (%)": ward_utilisation
            })

    ward_comparison = pd.DataFrame(ward_comparison)

    st.dataframe(
        ward_comparison.round(2),
        use_container_width=True,
        hide_index=True
    )

    st.subheader("Waiting Time Comparison")

    wait_chart = px.bar(
        overall,
        x="Scenario",
        y="Average Waiting Time (Hours)",
        color="Scenario",
        title="Overall Average Patient Waiting Time"
    )

    st.plotly_chart(wait_chart, use_container_width=True)

    st.subheader("Bed Utilisation Comparison")

    utilisation_chart = px.bar(
        overall,
        x="Scenario",
        y="Bed Utilisation (%)",
        color="Scenario",
        title="Overall Hospital Bed Utilisation"
    )

    st.plotly_chart(
        utilisation_chart,
        use_container_width=True
    )

    st.subheader("Decision Support Interpretation")

    if alternative_wait < baseline_wait:

        st.success(
            f"Under the selected assumptions, the alternative "
            f"capacity reduced average waiting time by "
            f"{baseline_wait - alternative_wait:.3f} hours."
        )

    elif alternative_wait > baseline_wait:

        st.warning(
            "The alternative configuration produced a higher "
            "average waiting time. Review the ward-level results."
        )

    else:

        st.info(
            "Both configurations produced the same average "
            "waiting time under the selected assumptions."
        )

    st.caption(
        "This comparison is a preliminary decision-support "
        "experiment. It does not establish an optimal bed "
        "allocation or a clinically validated recommendation."
    )

    st.subheader("Download Scenario Results")

    combined_results = pd.concat(
        [baseline_results, alternative_results],
        ignore_index=True
    )

    scenario_csv = combined_results.to_csv(
        index=False
    ).encode("utf-8")

    st.download_button(
        "Download Scenario Comparison Results",
        data=scenario_csv,
        file_name="hospital_scenario_comparison.csv",
        mime="text/csv"
    )

