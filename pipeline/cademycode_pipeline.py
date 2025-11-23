#!/usr/bin/env python3
"""
Cademycode Data Pipeline (Portfolio Version)
- Load messy SQLite tables from ./dev/cademycode.db
- Clean & join into analytics table
- Run unit tests (schema, join integrity, new-data check)
- Write outputs to ./dev/
- Append changelog to ./dev/changelog.csv
- Log info/errors to ./logs/

All paths default to repo-relative locations but can be overridden via CLI.
"""
import argparse, json, logging, os, sqlite3
from datetime import datetime
from typing import Dict, Tuple, List
import pandas as pd

# ---------- Utils ----------
def ensure_dir(p: str) -> None:
    if p and not os.path.isdir(p):
        os.makedirs(p, exist_ok=True)

def setup_loggers(log_dir: str) -> None:
    ensure_dir(log_dir)
    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    # Console
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)
    root.addHandler(ch)
    # Info log
    fh_info = logging.FileHandler(os.path.join(log_dir, "pipeline.log"), encoding="utf-8")
    fh_info.setLevel(logging.INFO); fh_info.setFormatter(fmt); root.addHandler(fh_info)
    # Error log
    fh_err = logging.FileHandler(os.path.join(log_dir, "pipeline_error.log"), encoding="utf-8")
    fh_err.setLevel(logging.ERROR); fh_err.setFormatter(fmt); root.addHandler(fh_err)

def load_tables(src_db: str) -> Dict[str, pd.DataFrame]:
    with sqlite3.connect(src_db) as conn:
        names = pd.read_sql_query("SELECT name FROM sqlite_master WHERE type='table';", conn)["name"].tolist()
        return {t: pd.read_sql_query(f"SELECT * FROM {t};", conn) for t in names}

def _parse_contact(rec) -> dict:
    try:
        d = json.loads(rec) if isinstance(rec, str) else (rec or {})
        if not isinstance(d, dict): return {}
        wanted = ["mailing_address","phone","email","city","state","zip","country"]
        return {k: d.get(k) for k in wanted}
    except Exception:
        return {}

def _norm_sex(x) -> str:
    if pd.isna(x): return "U"
    s = str(x).strip().upper()
    if s in {"M","MALE"}: return "M"
    if s in {"F","FEMALE"}: return "F"
    return "U"

# ---------- Cleaning ----------
def clean_students(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy().drop_duplicates(subset=["uuid"])
    for col in ["job_id","num_course_taken","current_career_path_id","time_spent_hrs"]:
        if col in out.columns: out[col] = pd.to_numeric(out[col], errors="coerce")
    if "dob" in out.columns: out["dob"] = pd.to_datetime(out["dob"], errors="coerce")
    if "contact_info" in out.columns:
        contact = out["contact_info"].apply(_parse_contact).apply(pd.Series)
        out = pd.concat([out.drop(columns=["contact_info"]), contact], axis=1)
    if "sex" in out.columns: out["sex"] = out["sex"].apply(_norm_sex)
    today = pd.Timestamp(datetime.utcnow().date())
    if "dob" in out.columns: out["age_years"] = ((today - out["dob"]).dt.days // 365)
    if {"num_course_taken","time_spent_hrs"}.issubset(out.columns):
        def cph(r):
            n, t = r.get("num_course_taken"), r.get("time_spent_hrs")
            if pd.notna(n) and pd.notna(t) and float(t) > 0: return float(n)/float(t)
            return pd.NA
        out["courses_per_hour"] = out.apply(cph, axis=1)
    logging.info("Students cleaned: %d rows", len(out))
    return out

def clean_courses(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy().drop_duplicates(subset=["career_path_id"])
    logging.info("Courses cleaned: %d rows", len(out)); return out

def clean_jobs(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy().drop_duplicates(subset=["job_id"])
    logging.info("Jobs cleaned: %d rows", len(out)); return out

# ---------- Build analytics ----------
def build_analytics(students: pd.DataFrame, courses: pd.DataFrame, jobs: pd.DataFrame) -> Tuple[pd.DataFrame, dict]:
    pre = len(students)
    s, c, j = students.copy(), courses.copy(), jobs.copy()
    s["_career_key"] = pd.to_numeric(s["current_career_path_id"], errors="coerce")
    c["_career_key"] = pd.to_numeric(c["career_path_id"], errors="coerce")
    s["_job_key"] = pd.to_numeric(s["job_id"], errors="coerce")
    j["_job_key"] = pd.to_numeric(j["job_id"], errors="coerce")
    analytics = s.merge(
        c.rename(columns={"career_path_name":"current_career_path_name","hours_to_complete":"current_path_hours_to_complete"})[
            ["_career_key","current_career_path_name","current_path_hours_to_complete"]
        ],
        on="_career_key", how="left"
    ).merge(
        j[["_job_key","job_category","avg_salary"]],
        on="_job_key", how="left"
    )
    analytics = analytics.drop(columns=["_career_key","_job_key"], errors="ignore")
    post = len(analytics)
    metrics = {
        "students_rows_before_join": pre,
        "analytics_rows_after_join": post,
        "row_count_equal": pre == post,
        "rows_lost_on_join": pre - post,
        "missing_current_career_path_name": int(analytics["current_career_path_name"].isna().sum()),
        "missing_job_category": int(analytics["job_category"].isna().sum()),
    }
    logging.info("Built analytics table with %d rows", post)
    return analytics, metrics

# ---------- Unit tests ----------
def schema_signature(df: pd.DataFrame) -> List[str]:
    return list(df.columns)

def unit_test_schema_match(old_df: pd.DataFrame, new_df: pd.DataFrame) -> None:
    old_cols, new_cols = schema_signature(old_df), schema_signature(new_df)
    assert old_cols == new_cols, f"Schema mismatch.\nOLD: {old_cols}\nNEW: {new_cols}"

def unit_test_join_integrity(students_df: pd.DataFrame, analytics_df: pd.DataFrame) -> None:
    assert len(analytics_df) >= len(students_df), f"Join lost rows. students={len(students_df)} analytics={len(analytics_df)}"

def unit_test_new_data(prev_df: pd.DataFrame, new_df: pd.DataFrame) -> None:
    if prev_df is None or len(prev_df) == 0: return
    if len(new_df) == len(prev_df):
        logging.warning("No new rows detected compared to previous analytics.")

# ---------- IO ----------
def write_outputs(analytics: pd.DataFrame, courses: pd.DataFrame, jobs: pd.DataFrame, clean_db: str, out_csv: str) -> None:
    with sqlite3.connect(clean_db) as conn:
        analytics.to_sql("cademycode_analytics", conn, if_exists="replace", index=False)
        courses.to_sql("cademycode_courses_clean", conn, if_exists="replace", index=False)
        jobs.to_sql("cademycode_student_jobs_clean", conn, if_exists="replace", index=False)
    analytics.to_csv(out_csv, index=False)
    logging.info("Wrote outputs: %s (DB), %s (CSV)", clean_db, out_csv)

def append_changelog(changelog_path: str, payload: dict) -> None:
    import csv
    ensure_dir(os.path.dirname(changelog_path) or ".")
    exists = os.path.isfile(changelog_path)
    with open(changelog_path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(payload.keys()))
        if not exists: w.writeheader()
        w.writerow(payload)

def load_prev_analytics(clean_db: str) -> pd.DataFrame:
    if not os.path.isfile(clean_db): return None
    try:
        with sqlite3.connect(clean_db) as conn:
            return pd.read_sql_query("SELECT * FROM cademycode_analytics;", conn)
    except Exception:
        return None

# ---------- Main ----------
def main():
    parser = argparse.ArgumentParser(description="Cademycode Data Pipeline")
    parser.add_argument("--src-db", default="./dev/cademycode.db")
    parser.add_argument("--clean-db", default="./dev/cademycode_clean.db")
    parser.add_argument("--out-csv", default="./dev/cademycode_analytics.csv")
    parser.add_argument("--changelog", default="./dev/changelog.csv")
    parser.add_argument("--log-dir", default="./logs")
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args()

    setup_loggers(args.log_dir)
    logging.info("Starting pipeline")

    # Source DB mtime
    try:
        src_mtime = os.path.getmtime(args.src_db)
    except Exception:
        src_mtime = None

    try:
        dfs = load_tables(args.src_db)
        students = clean_students(dfs.get("cademycode_students"))
        courses  = clean_courses(dfs.get("cademycode_courses"))
        jobs     = clean_jobs(dfs.get("cademycode_student_jobs"))

        analytics, metrics = build_analytics(students, courses, jobs)

        prev = load_prev_analytics(args.clean_db)
        if prev is not None:
            unit_test_schema_match(prev, analytics)
            unit_test_join_integrity(students, analytics)
            unit_test_new_data(prev, analytics)
        else:
            unit_test_join_integrity(students, analytics)

        write_outputs(analytics, courses, jobs, args.clean_db, args.out_csv)

        version = datetime.utcnow().strftime("%Y.%m.%d-%H%M%S")
        payload = {
            "version": version,
            "src_db_path": args.src_db,
            "src_db_mtime": src_mtime,
            "students_rows_before_join": metrics["students_rows_before_join"],
            "analytics_rows_after_join": metrics["analytics_rows_after_join"],
            "rows_lost_on_join": metrics["rows_lost_on_join"],
            "missing_current_career_path_name": metrics["missing_current_career_path_name"],
            "missing_job_category": metrics["missing_job_category"],
            "null_dob": int(analytics["dob"].isna().sum()) if "dob" in analytics.columns else None,
            "null_email": int(analytics["email"].isna().sum()) if "email" in analytics.columns else None,
            "null_city": int(analytics["city"].isna().sum()) if "city" in analytics.columns else None,
            "distinct_sex_values": ",".join(sorted(map(str, analytics["sex"].dropna().unique()))) if "sex" in analytics.columns else "",
            "notes": "tests passed"
        }
        append_changelog(args.changelog, payload)

        print("\\n=== Analytics Build Report ===")
        for k, v in metrics.items(): print(f"{k}: {v}")
        print("\\nWrote:")
        print(" - Clean DB:", args.clean_db)
        print(" - CSV:", args.out_csv)
        print(" - Updated changelog:", args.changelog)
        print("\\nDone.")

    except Exception as e:
        logging.exception("Pipeline failed")
        version = datetime.utcnow().strftime("%Y.%m.%d-%H%M%S")
        payload = {
            "version": version,
            "src_db_path": args.src_db,
            "src_db_mtime": src_mtime,
            "students_rows_before_join": None,
            "analytics_rows_after_join": None,
            "rows_lost_on_join": None,
            "missing_current_career_path_name": None,
            "missing_job_category": None,
            "null_dob": None, "null_email": None, "null_city": None,
            "distinct_sex_values": "",
            "notes": f"FAILED: {e}"
        }
        append_changelog(args.changelog, payload)
        raise

if __name__ == "__main__":
    main()
