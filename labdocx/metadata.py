"""Semantic cover metadata; no saved literal year or Word DATE field."""
import copy
from datetime import date


def cover_data(metadata, defaults, generation_date: date):
    if not isinstance(metadata, dict):
        raise ValueError("metadata must be an object")
    allowed = {"department", "work_type", "work_title", "work_number", "discipline", "students", "reviewer", "institution", "city", "document_title"}
    extra = set(metadata) - allowed
    if extra:
        raise ValueError(f"Unknown metadata keys: {sorted(extra)}; year is derived from the generation date")
    values = {**copy.deepcopy(defaults), **metadata}
    for key in ("department", "work_type", "work_title"):
        if not isinstance(values.get(key), str) or not values[key].strip():
            raise ValueError(f"metadata.{key} is required")
    institution = values.get("institution")
    if not isinstance(institution, list) or not institution or not all(isinstance(line, str) and line.strip() for line in institution):
        raise ValueError("metadata.institution must contain nonempty text lines")
    for key in ("city", "document_title"):
        if not isinstance(values.get(key), str) or not values[key].strip():
            raise ValueError(f"metadata.{key} cannot be blank")
    if "discipline" in values and not isinstance(values["discipline"], str):
        raise ValueError("metadata.discipline must be text")
    students = values.get("students")
    if not isinstance(students, list) or not students:
        raise ValueError("metadata.students must contain at least one {name, group}")
    groups = {}
    for student in students:
        if not isinstance(student, dict) or set(student) != {"name", "group"}:
            raise ValueError("Each student must contain name and group")
        if not all(isinstance(student[k], str) and student[k].strip() for k in ("name", "group")):
            raise ValueError("Student name and group cannot be blank")
        groups.setdefault(student["group"].strip(), []).append(student["name"].strip())
    reviewer = values.get("reviewer")
    if isinstance(reviewer, str):
        reviewer = {"name": reviewer, "role": "Преподаватель"}
    if not isinstance(reviewer, dict) or not isinstance(reviewer.get("name"), str) or not reviewer["name"].strip():
        raise ValueError("metadata.reviewer must provide a name")
    if not isinstance(reviewer.get("role", "Преподаватель"), str) or not reviewer.get("role", "Преподаватель").strip():
        raise ValueError("metadata.reviewer.role cannot be blank")
    rows = []
    for group, names in groups.items():
        label = ("Студент" if len(names) == 1 else "Студенты") + " гр. " + group
        rows.extend([[label if i == 0 else "", "", name] for i, name in enumerate(names)])
    rows.append([reviewer.get("role", "Преподаватель"), "", reviewer["name"].strip()])
    kind = values["work_type"].strip()
    work_label = {"лабораторная работа": "по лабораторной работе", "практическая работа": "по практической работе",
                  "курсовая работа": "по курсовой работе", "курсовой проект": "по курсовому проекту"}.get(kind.lower(), "Тип работы: " + kind)
    if values.get("work_number") is not None:
        work_label += " № " + str(values["work_number"])
    return {"institution": values["institution"], "department": values["department"],
            "document_title": values.get("document_title", "ОТЧЕТ"), "work_label": work_label,
            "discipline": ("по дисциплине «" + values["discipline"].strip("«»") + "»") if values.get("discipline") else "",
            "topic": "Тема: " + values["work_title"], "author_rows": rows,
            "city": values["city"], "year": generation_date.year}
