import json
from pathlib import Path

from sqlalchemy.orm import Session

from models import Base, Enrolment, Modules, Student, engine


DATA_PATH = Path(__file__).with_name("university.json")


def create_database():
    with DATA_PATH.open(encoding="utf-8") as file:
        data = json.load(file)["data"]


    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    with Session(engine) as session, session.begin():
        session.add_all(Student(**row) for row in data["students"])
        session.add_all(
            Modules(**row, max_students=60)
            for row in data["modules"]
        )
        session.add_all(Enrolment(**row) for row in data["enrolments"])

    print(
        "Rebuilt university_data.db with "
        f"{len(data['students'])} students, "
        f"{len(data['modules'])} modules, and "
        f"{len(data['enrolments'])} enrolments."
    )



if __name__ == "__main__":
    create_database()
