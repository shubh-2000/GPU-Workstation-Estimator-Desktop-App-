# GPU Workstation Estimator (Desktop App)

A PySide6 desktop app to design multi‑GPU AI/compute workstations, estimate power & monthly OPEX, and plan ROI for rentals.

## Features
- Choose **CPU platforms** (consumer/workstation/server) with auto motherboard + max RAM.
- Add up to **4 GPUs** (includes RTX 30/40/50 series, RTX 6000 Ada, L40S, A100/H100/H200).
- **Storage planner** (NVMe + HDD cost per TB).
- **PSU sizing & price** via dropdown (advice via total IT watts).
- **Power calculator** → IT load, wall power, **PUE**, **kWh/month**, **₹/month**.
- **ROI tab** → set hourly rate & utilization to see revenue, OPEX and break‑even months.
- **Import pricing CSV** to refresh component prices.
- **Export BOM** (CSV) with totals.
- **Scripts** for JupyterLab/JupyterHub deployment (Docker, Ansible).

## Install & Run
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app/main.py
```

## Data Files
- `app/data/gpus.csv`
- `app/data/platforms.csv`
- `app/data/psus.csv`
- `app/data/benchmarks.csv` (reference only)

You can update prices by **File → Import Pricing CSV** (merge by name columns).

## Notes
- Prices & power are **estimates**. Adjust via CSV or UI.
- PSU recommendation includes efficiency + headroom; verify cable connectors for high‑end GPUs.
- For 4× 3.5‑slot GPUs, check your **chassis** for slot spacing and airflow.
- Consider **colocation** costs if hosting publicly.

## Roadmap ideas
- Live pricing API, PSU cable check, chassis slot map visual, temperature estimator, PDF export, usage metering & billing.
