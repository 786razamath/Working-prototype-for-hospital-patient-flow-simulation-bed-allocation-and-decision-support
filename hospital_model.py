
import simpy
import numpy as np
import pandas as pd

from dataclasses import dataclass
from itertools import count
from numbers import Integral


# ------------------------------------------------------------
# 1. HOSPITAL CONFIGURATION
# ------------------------------------------------------------

@dataclass
class HospitalConfig:

    mean_interarrival: float = 5.0

    admission_min: float = 0.25
    admission_mode: float = 0.50
    admission_max: float = 1.00

    los_min: float = 12.0
    los_mode: float = 24.0
    los_max: float = 72.0

    warm_up_period: float = 100.0
    collection_period: float = 1000.0

    random_seed: int = 42


# Standard patient-record structure
PATIENT_COLUMNS = [
    "Patient_ID",
    "Ward",
    "Arrival_Time",
    "Bed_Allocation_Time",
    "Admission_Completion_Time",
    "Discharge_Time",
    "Waiting_Time",
    "Length_of_Stay"
]


# ------------------------------------------------------------
# 2. INPUT VALIDATION
# ------------------------------------------------------------

def validate_config(config):

    if not isinstance(config, HospitalConfig):
        raise TypeError("config must be a HospitalConfig object.")

    positive_values = [
        config.mean_interarrival,
        config.admission_min,
        config.admission_mode,
        config.admission_max,
        config.los_min,
        config.los_mode,
        config.los_max,
        config.collection_period
    ]

    nonnegative_values = [
        config.warm_up_period
    ]

    if not all(np.isfinite(v) for v in
               positive_values + nonnegative_values):
        raise ValueError("Simulation settings must be finite numbers.")

    if any(v <= 0 for v in positive_values):
        raise ValueError("Required simulation values must be positive.")

    if any(v < 0 for v in nonnegative_values):
        raise ValueError("Warm-up period cannot be negative.")

    if not (
        config.admission_min <= config.admission_mode
        <= config.admission_max
    ):
        raise ValueError("Invalid admission distribution parameters.")

    if not (
        config.los_min <= config.los_mode <= config.los_max
    ):
        raise ValueError("Invalid length-of-stay parameters.")

    if (
        isinstance(config.random_seed, bool)
        or not isinstance(config.random_seed, Integral)
        or config.random_seed < 0
    ):
        raise ValueError("Random seed must be a non-negative integer.")


# ------------------------------------------------------------
# 3. RANDOM DISTRIBUTIONS
# ------------------------------------------------------------

class ExponentialDistribution:

    def __init__(self, mean, seed):
        self.mean = mean
        self.rng = np.random.default_rng(seed)

    def sample(self):
        return self.rng.exponential(scale=self.mean)


class TriangularDistribution:

    def __init__(self, minimum, mode, maximum, seed):
        self.minimum = minimum
        self.mode = mode
        self.maximum = maximum
        self.rng = np.random.default_rng(seed)

    def sample(self):
        return self.rng.triangular(
            self.minimum,
            self.mode,
            self.maximum
        )


# ------------------------------------------------------------
# 4. PATIENT ADMISSION PROCESS
# ------------------------------------------------------------

def patient_admission(
    env,
    patient_id,
    ward_name,
    hospital_wards,
    admission_distribution,
    stay_distribution,
    patient_records
):

    arrival_time = env.now

    record = {
        "Patient_ID": patient_id,
        "Ward": ward_name,
        "Arrival_Time": arrival_time,
        "Bed_Allocation_Time": None,
        "Admission_Completion_Time": None,
        "Discharge_Time": None,
        "Waiting_Time": None,
        "Length_of_Stay": None
    }

    patient_records.append(record)

    required_ward = hospital_wards[ward_name]

    with required_ward.request() as request:

        yield request

        allocation_time = env.now

        record["Bed_Allocation_Time"] = allocation_time

        record["Waiting_Time"] = allocation_time - arrival_time

        admission_duration = admission_distribution.sample()

        yield env.timeout(admission_duration)

        record["Admission_Completion_Time"] = env.now

        length_of_stay = stay_distribution.sample()

        record["Length_of_Stay"] = length_of_stay

        yield env.timeout(length_of_stay)

        record["Discharge_Time"] = env.now


# ------------------------------------------------------------
# 5. PATIENT ARRIVAL GENERATOR
# ------------------------------------------------------------

def patient_arrival_generator(
    env,
    config,
    hospital_wards,
    arrival_distribution,
    admission_distribution,
    stay_distribution,
    patient_records,
    patient_id_generator,
    classification_rng
):

    while True:

        arrival_interval = arrival_distribution.sample()

        yield env.timeout(arrival_interval)

        patient_id = next(patient_id_generator)

        ward_name = classification_rng.choice(
            ["General", "ICU", "Surgical"],
            p=[0.60, 0.15, 0.25]
        )

        env.process(
            patient_admission(
                env,
                patient_id,
                ward_name,
                hospital_wards,
                admission_distribution,
                stay_distribution,
                patient_records
            )
        )


# ------------------------------------------------------------
# 6. MAIN MULTI-WARD SIMULATION
# ------------------------------------------------------------

def run_multi_ward_simulation(config, ward_capacity=None):

    validate_config(config)

    if ward_capacity is None:
        ward_capacity = {
            "General": 10,
            "ICU": 4,
            "Surgical": 6
        }

    required_wards = {"General", "ICU", "Surgical"}

    if not isinstance(ward_capacity, dict):
        raise TypeError("Ward capacity must be a dictionary.")

    if set(ward_capacity) != required_wards:
        raise ValueError(
            "Provide General, ICU and Surgical capacities."
        )

    for value in ward_capacity.values():

        if (
            isinstance(value, bool)
            or not isinstance(value, Integral)
            or value < 1
        ):
            raise ValueError(
                "Ward capacities must be positive integers."
            )

    # Create simulation environment
    env = simpy.Environment()

    hospital_wards = {
        name: simpy.Resource(env, capacity=int(capacity))
        for name, capacity in ward_capacity.items()
    }

    # Independent random number streams
    seed_sequence = np.random.SeedSequence(config.random_seed)

    (
        arrival_seed,
        admission_seed,
        stay_seed,
        classification_seed
    ) = seed_sequence.spawn(4)

    arrival_distribution = ExponentialDistribution(
        config.mean_interarrival,
        arrival_seed
    )

    admission_distribution = TriangularDistribution(
        config.admission_min,
        config.admission_mode,
        config.admission_max,
        admission_seed
    )

    stay_distribution = TriangularDistribution(
        config.los_min,
        config.los_mode,
        config.los_max,
        stay_seed
    )

    classification_rng = np.random.default_rng(
        classification_seed
    )

    patient_id_generator = count(start=1)

    patient_records = []

    env.process(
        patient_arrival_generator(
            env,
            config,
            hospital_wards,
            arrival_distribution,
            admission_distribution,
            stay_distribution,
            patient_records,
            patient_id_generator,
            classification_rng
        )
    )

    total_time = (
        config.warm_up_period +
        config.collection_period
    )

    env.run(until=total_time)

    # Preserve column structure even if no patients arrive
    patient_results = pd.DataFrame(
        patient_records,
        columns=PATIENT_COLUMNS
    )

    return patient_results, ward_capacity.copy()


# ------------------------------------------------------------
# 7. WARD PERFORMANCE ANALYSIS
# ------------------------------------------------------------

def calculate_ward_performance(
    patients,
    ward_capacity,
    config
):

    validate_config(config)

    if not isinstance(patients, pd.DataFrame):
        raise TypeError("patients must be a pandas DataFrame.")

    if not set(PATIENT_COLUMNS).issubset(patients.columns):
        raise ValueError("Patient records have an invalid structure.")

    start = config.warm_up_period
    end = start + config.collection_period

    results = []

    for ward_name, capacity in ward_capacity.items():

        ward_patients = patients[
            patients["Ward"] == ward_name
        ]

        # Patients arriving during the collection period
        arrivals = ward_patients[
            (ward_patients["Arrival_Time"] >= start) &
            (ward_patients["Arrival_Time"] < end)
        ]

        # Patients allocated beds during the collection period
        allocated = ward_patients[
            ward_patients["Bed_Allocation_Time"].notna() &
            (ward_patients["Bed_Allocation_Time"] >= start) &
            (ward_patients["Bed_Allocation_Time"] < end)
        ]

        waiting_time = allocated["Waiting_Time"].mean()

        # Calculate occupied bed hours within the collection period
        occupied_hours = 0.0

        for _, patient in ward_patients.iterrows():

            allocation = patient["Bed_Allocation_Time"]

            if pd.isna(allocation):
                continue

            discharge = patient["Discharge_Time"]

            if pd.isna(discharge):
                discharge = end

            occupied_hours += max(
                0.0,
                min(discharge, end) - max(allocation, start)
            )

        available_hours = capacity * config.collection_period

        utilisation = (
            occupied_hours / available_hours
        ) * 100

        results.append({
            "Ward": ward_name,
            "Bed Capacity": capacity,
            "Patients Arrived": len(arrivals),
            "Patients Allocated": len(allocated),
            "Average Waiting Time (Hours)": waiting_time,
            "Occupied Bed Hours": occupied_hours,
            "Bed Utilisation (%)": utilisation
        })

    return pd.DataFrame(results)
