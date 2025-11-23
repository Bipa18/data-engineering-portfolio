import os, importlib.util
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PIPE = os.path.join(ROOT, "pipeline", "cademycode_pipeline.py")

spec = importlib.util.spec_from_file_location("pipe", PIPE)
pipe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pipe)

def test_clean_and_build():
    src_db = os.path.join(ROOT, "dev", "cademycode.db")
    dfs = pipe.load_tables(src_db)
    students = pipe.clean_students(dfs["cademycode_students"])
    courses = pipe.clean_courses(dfs["cademycode_courses"])
    jobs = pipe.clean_jobs(dfs["cademycode_student_jobs"])
    analytics, metrics = pipe.build_analytics(students, courses, jobs)
    pipe.unit_test_join_integrity(students, analytics)
    assert metrics["analytics_rows_after_join"] >= metrics["students_rows_before_join"]
