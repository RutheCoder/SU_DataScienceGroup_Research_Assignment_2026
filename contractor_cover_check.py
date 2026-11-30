# ==== Standalone check: were the contractors standing in for absent drivers, or adding capacity? ====
# Replaces relief_cover_check.py. For every 2024 day on which a contractor (or relief driver) was on tour, each employee is
# checked against four pieces of evidence for that day:
#   leave shift  - a leave shift in the clocking extract (isLeaveShift = 1)
#   absent       - no clocking and no tour on a weekday the employee usually works (worked that weekday in >= 70% of the
#                  same weekdays within 8 weeks), while still active (worked on at least 6 of the 14 surrounding days)
#   same truck   - drove the contractor's truck (Fleet Number) on at least 3 tours in the 30 days either side
#   payroll leave- leave earnings in the payroll extract for that month (supporting evidence only: monthly, not daily)
# Each contractor day is then classified:
#   strong cover   - a regular driver of the same truck was on a leave shift or absent that day
#   possible cover - no same-truck driver was away, but more regular drivers were away than is normal for that weekday
#                    (normal = the 2024 median for the weekday; with ~50 drivers someone is on leave on most days)
#   extra capacity - no same-truck driver away and no more drivers away than normal: the contractor added capacity on top
#                    of a normally staffed day, i.e. the demand exceeded what the employed drivers could cover
# "Regular driver" = an employee with at least 20 days on tour in 2024. Output uses surrogate codes only.
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
import matplotlib.pyplot as plt

RAW_DIR = Path.cwd().parent / "00. Raw Data"
CHECK_DIR = Path.cwd() / "outputs_Checks" / "checks_restricted"
ROLES = {"C01": "contractor", "C02": "peak contractor", "C03": "peak contractor", "C04": "contractor",
         "C06": "contractor", "C07": "peak contractor", "C08": "peak contractor", "C10": "contractor",
         "C05": "relief", "C11": "relief"}                     # codes from contractor_codes_restricted.csv
TRUCK_WINDOW_DAYS, AROUND_DAYS, MIN_DAYS_AROUND, MIN_TRUCK_TOURS, REGULAR_MIN_DAYS = 30, 7, 6, 3, 20
USUAL_SHARE = 0.7
WINDOW_START, WINDOW_END = pd.Timestamp("2024-01-01"), pd.Timestamp("2024-12-31")
CLASSES = ["strong cover", "possible cover", "extra capacity"]
COLOURS = {"strong cover": "#B5452B", "possible cover": "#E0A458", "extra capacity": "#1F3A5F"}

YEAR_FIRST = r"^\s*\d{4}[-/.]\d{1,2}[-/.]\d{1,2}"
def parse_dates(s, dayfirst=True):
    s = pd.Series(s).astype("string").str.strip()
    yf = s.str.match(YEAR_FIRST, na=False)
    a = pd.to_datetime(s.where(yf).str.replace(r"^(\s*\d{4})[/.](\d{1,2})[/.](\d{1,2})", r"\1-\2-\3", regex=True),
                       format="mixed", yearfirst=True, dayfirst=False, errors="coerce")
    return a.fillna(pd.to_datetime(s.where(~yf), dayfirst=dayfirst, errors="coerce", format="mixed"))

def to_num(s):
    s = pd.Series(s).astype("string").str.strip().str.replace(" ", "", regex=False).str.replace(r"^(-?\d+),(\d+)$", r"\1.\2", regex=True)
    return pd.to_numeric(s, errors="coerce").astype("float64")

def read_csv_auto(fn):
    for enc in ("utf-8-sig", "cp1252"):
        try:
            header = open(fn, encoding=enc).readline()
            return pd.read_csv(fn, sep=max([";", ",", "\t", "|"], key=header.count), encoding=enc, dtype=str)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"Could not decode {fn}")

worked = pd.read_excel(RAW_DIR / "EmployeeHoursWorked.xlsx", dtype=str)
earned = pd.read_excel(RAW_DIR / "EmployeeHoursEarned.xlsx", dtype=str)
tms = read_csv_auto(RAW_DIR / "TMS_data.csv")
for df in (worked, earned, tms):
    df.columns = df.columns.str.strip(); df["EmployeeNumberHash"] = df["EmployeeNumberHash"].astype("string").str.strip()

codes = pd.read_csv(CHECK_DIR / "employee_codes_restricted.csv", dtype=str).set_index("EmployeeNumberHash")["code"].to_dict()
ccodes = pd.read_csv(CHECK_DIR / "contractor_codes_restricted.csv", dtype=str).set_index("EmployeeNumberHash")["code"].to_dict()
con_hash = {c: h for h, c in ccodes.items() if c in ROLES}
missing = sorted(set(ROLES) - set(con_hash))
if missing:
    print("Not found in contractor_codes_restricted.csv:", missing)

# ---- tours (one row per tour; the export has one row per consignment) and days on tour
tms["start"], tms["end"] = parse_dates(tms["Tour start (actual)"]), parse_dates(tms["Tour end (actual)"])
tours = tms.dropna(subset=["start"]).drop_duplicates(["Tour number"]).copy()
tours["end"] = tours["end"].where(tours["end"] >= tours["start"], tours["start"]).fillna(tours["start"])
rows = []
for e, s, f, truck in zip(tours["EmployeeNumberHash"], tours["start"], tours["end"], tours["Fleet Number"]):
    for d in pd.date_range(s.normalize(), f.normalize()):
        rows.append((e, d, truck))
TD = pd.DataFrame(rows, columns=["EmployeeNumberHash", "date", "truck"]).drop_duplicates()
ON_TOUR = set(zip(TD["EmployeeNumberHash"], TD["date"]))

# ---- clocking: hours and leave shifts per employee and day
worked["date"] = parse_dates(worked["date"]).dt.normalize()
PROD = ["TotalNormalTime", "TotalOvertime1", "TotalOvertime15", "TotalOvertime2", "TotalOvertimeOther"]
for c in PROD + ["isLeaveShift"]:
    worked[c] = to_num(worked[c])
worked["h"] = worked[PROD].sum(axis=1, min_count=1).where(worked["isLeaveShift"].fillna(0) == 0, 0.0)
day = worked.groupby(["EmployeeNumberHash", "date"]).agg(h=("h", "sum"), leave=("isLeaveShift", "max")).reset_index()
CLOCKED = {(e, d) for e, d, h in zip(day["EmployeeNumberHash"], day["date"], day["h"].fillna(0)) if h > 0}
LEAVE_DAY = {(e, d) for e, d, l in zip(day["EmployeeNumberHash"], day["date"], day["leave"]) if l == 1}

# ---- payroll leave per employee and month (supporting evidence)
lv_text = (earned.get("EarningTypeDetail1", "").fillna("") + " " + earned.get("EarningTypeDetail2", "").fillna("")).str.lower()
earned["month"] = pd.to_datetime(earned["yearMonth"].astype(str).str[:6], format="%Y%m", errors="coerce").dt.to_period("M")
PAY_LEAVE = set(zip(earned.loc[lv_text.str.contains("leave|vacation|annual|sick|family resp", regex=True), "EmployeeNumberHash"],
                    earned.loc[lv_text.str.contains("leave|vacation|annual|sick|family resp", regex=True), "month"]))

def working(e, d):
    return (e, d) in CLOCKED or (e, d) in ON_TOUR

# regular drivers: employees (not contractors) with at least REGULAR_MIN_DAYS days on tour in 2024
in_win = TD[TD["date"].between(WINDOW_START, WINDOW_END)]
tour_days = in_win[in_win["EmployeeNumberHash"].isin(codes)].groupby("EmployeeNumberHash")["date"].nunique()
REGULAR = list(tour_days[tour_days >= REGULAR_MIN_DAYS].index)
print(f"Regular drivers (>= {REGULAR_MIN_DAYS} days on tour in 2024): {len(REGULAR)}")

_away = {}
def usual_workday(e, d):
    """True if the employee worked on this weekday in at least USUAL_SHARE of the same weekdays within 8 weeks either side,
    so a normal rest day is not mistaken for an absence."""
    same = [d + pd.Timedelta(weeks=i) for i in range(-8, 9) if i != 0]
    return np.mean([working(e, x) for x in same]) >= USUAL_SHARE

def away(e, d):
    """'leave' (leave shift), 'absent' (not working on a day the employee usually works, while still active: worked on at
    least MIN_DAYS_AROUND of the 14 surrounding days) or ''."""
    k = (e, d)
    if k not in _away:
        if k in LEAVE_DAY:
            _away[k] = "leave"
        elif working(e, d):
            _away[k] = ""
        else:
            around = [d + pd.Timedelta(days=i) for i in range(-AROUND_DAYS, AROUND_DAYS + 1) if i != 0]
            active = sum(working(e, x) for x in around) >= MIN_DAYS_AROUND
            _away[k] = "absent" if active and usual_workday(e, d) else ""
    return _away[k]

# how many regular drivers are away on each day of 2024, against the normal level for that weekday (median for the year)
ALL_DAYS = pd.date_range(WINDOW_START, WINDOW_END, freq="D")
AWAY_N = pd.Series([sum(bool(away(e, d)) for e in REGULAR) for d in ALL_DAYS], index=ALL_DAYS)
NORMAL = AWAY_N.groupby(AWAY_N.index.dayofweek).transform("median")
EXCESS = AWAY_N - NORMAL                                        # > 0: more drivers away than usual for that weekday

# ---- classify every contractor day
out = []
for code, h in con_hash.items():
    cd = in_win[in_win["EmployeeNumberHash"] == h]
    for d, g in cd.groupby("date"):
        trucks = set(g["truck"].dropna())
        near = TD[TD["truck"].isin(trucks) & TD["date"].between(d - pd.Timedelta(days=TRUCK_WINDOW_DAYS), d + pd.Timedelta(days=TRUCK_WINDOW_DAYS))
                  & TD["EmployeeNumberHash"].isin(codes)]
        same_truck = near.groupby("EmployeeNumberHash")["date"].nunique()
        same_truck = list(same_truck[same_truck >= MIN_TRUCK_TOURS].index)
        st_away = [(e, away(e, d)) for e in same_truck if away(e, d)]
        reg_away = [(e, away(e, d)) for e in REGULAR if away(e, d)]
        cls = "strong cover" if st_away else ("possible cover" if EXCESS.get(d, 0) > 0 else "extra capacity")
        m = d.to_period("M")
        fmt = lambda lst: "; ".join(f"{codes[e]} ({a}{', payroll leave' if (e, m) in PAY_LEAVE else ''})" for e, a in lst)
        out.append(dict(contractor=code, role=ROLES[code], date=d, month=str(m), cls=cls, trucks="; ".join(map(str, sorted(trucks))),
                        same_truck_drivers=len(same_truck), same_truck_away=fmt(st_away),
                        regular_drivers_on_leave=sum(a == "leave" for _, a in reg_away),
                        regular_drivers_absent=sum(a == "absent" for _, a in reg_away),
                        regular_drivers_away_vs_normal=float(EXCESS.get(d, np.nan)),
                        regular_drivers_working=sum(working(e, d) for e in REGULAR),
                        covered=[codes[e] for e, _ in st_away]))
DAYS = pd.DataFrame(out).sort_values(["contractor", "date"])
DAYS.drop(columns="covered").to_csv(CHECK_DIR / "contractor_cover_days.csv", index=False)

# ---- summaries
S = pd.crosstab([DAYS["contractor"], DAYS["role"]], DAYS["cls"]).reindex(columns=CLASSES, fill_value=0)
S["days"] = S.sum(axis=1)
for c in CLASSES:
    S[f"{c} %"] = (100 * S[c] / S["days"]).round(0)
def top_covered(g, n=3):
    strong = g[g["cls"] == "strong cover"]
    vc = pd.Series([e for lst in strong["covered"] for e in lst]).value_counts()
    return ", ".join(f"{k} ({v} d)" for k, v in vc.head(n).items())
S["most often covered (strong-cover days)"] = DAYS.groupby(["contractor", "role"]).apply(top_covered, include_groups=False)
S = S.reset_index()
tot = S[CLASSES + ["days"]].sum()
S.loc[len(S)] = dict(contractor="All", role="", **tot.to_dict(), **{f"{c} %": round(100 * tot[c] / tot["days"]) for c in CLASSES},
                     **{"most often covered (strong-cover days)": ""})
S.to_csv(CHECK_DIR / "contractor_cover_summary.csv", index=False)

M = pd.crosstab([DAYS["month"]], [DAYS["cls"]]).reindex(columns=CLASSES, fill_value=0)
M["peak contractor days"] = DAYS[DAYS["role"] == "peak contractor"].groupby("month").size().reindex(M.index).fillna(0).astype(int)
M["extra capacity %"] = (100 * M["extra capacity"] / M[CLASSES].sum(axis=1)).round(0)
M["regular drivers away per day (mean)"] = AWAY_N.groupby(AWAY_N.index.to_period("M").astype(str)).mean().reindex(M.index).round(1)
_cd = DAYS.groupby("date").size().reindex(ALL_DAYS, fill_value=0)
print(f"Correlation, contractors driving per day vs drivers away above normal: {_cd.corr(EXCESS):.2f}")
M.to_csv(CHECK_DIR / "contractor_cover_by_month.csv")

pd.set_option("display.width", 220); pd.set_option("display.max_columns", 20)
print("\nContractor days by classification\n", S.to_string(index=False))
print("\nBy month\n", M.to_string())

# ---- figure: contractor days per month by classification
fig, ax = plt.subplots(figsize=(10, 3.4))
bottom = np.zeros(len(M))
for c in CLASSES:
    ax.bar(M.index, M[c], bottom=bottom, color=COLOURS[c], label=c, width=0.75); bottom += M[c].values
ax.set_xticks(range(len(M))); ax.set_xticklabels(pd.PeriodIndex(M.index, freq="M").strftime("%b"))
ax.set_ylabel("Contractor days on tour"); ax.legend(frameon=False, fontsize=8, ncol=3, loc="upper left")
for sp in ("top", "right"): ax.spines[sp].set_visible(False)
ax.set_title("Contractor days by month: cover for absent drivers or extra capacity, 2024", fontsize=10)
fig.tight_layout(); fig.savefig(CHECK_DIR / "contractor_cover_by_month.png", dpi=200); plt.show()
print(f"\nWritten to {CHECK_DIR}: contractor_cover_days.csv, contractor_cover_summary.csv, contractor_cover_by_month.csv/.png "
      "(surrogate codes only).")
