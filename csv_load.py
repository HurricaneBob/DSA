from cs50 import SQL
import csv

db = SQL("sqlite:///classes.db")

with open("university_courses_1000.csv", newline="", encoding="utf-8") as file:
    reader = csv.DictReader(file)

    for row in reader:
        db.execute(
            """
            INSERT INTO classes
            (name, day, period, teacher, year, semester, credit, classroom, difficulty)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            row["name"],
            row["day"],
            int(row["period"]),
            row["teacher"],
            int(row["year"]),
            row["semester"],
            int(row["credit"]),
            row["classroom"],
            int(row["difficulty"])
        )

print("Courses imported successfully.")
