# Zippto Night Owl — Completed Data Analyst Project

## Executive summary
The cleaned dataset contains **316,981 delivered orders** across all 16 weeks. Since the night-delivery launch on **28 September 2026**, 173,726 delivered orders remain after cleaning, of which **16.89%** were placed from 00:00 to 03:59 IST.

Night orders have lower average GMV (₹475.08 vs ₹575.30), but a higher on-time rate (80.31% vs 66.58%). After rider, packaging and night-store costs, night contribution is **-₹21.52 per order**, compared with **₹97.17 per day order**. Hyderabad has the most negative city-level night contribution at **-₹52.14 per night order**.

The free-delivery experiment group placed **0.7467 night orders per assigned user**, versus **0.6501** for control, a **14.85% lift**. This is a descriptive comparison; the workbook does not claim statistical significance.

## Cleaning and assumptions
- Duplicate handling: `order_id` is the transaction key. When the same ID appears from both systems, one row is retained, preferring the `app` copy. Refund rows use separate IDs ending in `-R` and are not treated as duplicates.
- Test orders are excluded. Delivered-order KPIs use `status = DELIVERED`; refunds remain separate negative rows and are linked to the parent order by removing `-R`.
- A timestamp ending in `Z` is parsed as UTC and converted to IST. Naive timestamps are treated as IST.
- City aliases are standardized: BLR/Bangalore → Bengaluru; Bombay → Mumbai; Gurgaon → Gurugram; Hyd → Hyderabad.
- Night is IST hour 00:00–03:59. Launch period begins 2026-09-28 00:00 IST.
- The analysis period for night-store costs runs from 28 Sep through the last observed order date (22 Nov 2026): 56 calendar nights. There are 16 night-enabled stores, so fixed night-store cost is ₹2,060,800, including store-nights with no orders.
- Contribution per order uses the supplied definition: 22% × (GMV − discount) + delivery fee − rider cost by order hour − ₹7 packaging. Night contribution additionally bears night-store fixed costs.

## Deliverables
- `Zippto_Night_Owl_Answers.xlsx`: answer table for all 12 questions.
- `answer_table.csv`: same answer table in CSV format.
- `analysis.py`: reproducible Python analysis script.
- `data/`: original input dataset and instructions.
- `generated/`: created when the script is run; contains refreshed answers and cleaned delivered-order extract.

## Reproduce
Install Python 3.10+ and pandas, extract this project ZIP, open a terminal in the extracted `Zippto_Night_Owl_Completed` folder and run:

```bash
python -m pip install pandas
python analysis.py
```

The script writes the refreshed output files into `generated/`.
