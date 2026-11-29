# Hospital Patient Flow and Bed Management Simulator

**Research Prototype | Python | SimPy | Streamlit**

## 1. Project Overview

This project presents a Python-based discrete-event simulation
prototype for analysing hospital patient flow and bed capacity.

It explores how patient arrival rates and available ward beds
influence patient allocation, waiting times and bed utilisation.

The prototype is intended as an initial research and decision-support
demonstration for hospital bed management.

## 2. Main Features

- Discrete-event simulation of hospital patient flow.
- Three hospital wards: General, ICU and Surgical.
- Configurable ward bed capacities.
- Adjustable patient arrival rates.
- Patient admission and length-of-stay modelling.
- Ward-level waiting time and bed utilisation analysis.
- Baseline versus alternative capacity comparison.
- Multiple simulation replications.
- CSV export of simulation results.
- Interactive Streamlit dashboard.

## 3. Technologies

- Python
- SimPy
- Pandas
- NumPy
- Streamlit
- Plotly

## 4. Simulation Methodology

The model uses discrete-event simulation to represent patient
arrivals, ward requests, admission processing, hospital stays
and discharge.

Illustrative assumptions are used for patient classification,
arrival rates, admission processing times and length of stay.

Three ward categories are represented:

- General Ward
- Intensive Care Unit (ICU)
- Surgical Ward

## 5. Experimental Evaluation

### Patient Demand Sensitivity

Three patient-demand scenarios were examined.

| Demand | Mean Arrival Interval |
|---|---:|
| Low | 10 hours |
| Medium | 5 hours |
| High | 2.5 hours |

The experiments showed increasing bed utilisation and waiting
times as patient demand increased.

### Bed Capacity Sensitivity

Three capacity configurations were examined.

| Scenario | Total Beds |
|---|---:|
| Reduced Capacity | 16 |
| Baseline Capacity | 20 |
| Increased Capacity | 24 |

Increasing bed capacity reduced waiting time and overall
bed utilisation under the selected simulation assumptions.

Detailed experimental results are available in the results folder.

## 6. Reliability Testing

The prototype was tested for:

- Reproducibility using identical random seeds.
- Non-negative patient waiting times.
- Bed utilisation within the expected 0–100% range.
- Patient allocations not exceeding patient arrivals.

All four implemented reliability checks passed.


## 7. Installation

Install the required dependencies:

```bash
pip install -r requirements.txt
```

---

## Project Screenshots

![Hospital Performance Summary](Hospital%20Performance%20Summary.png)
