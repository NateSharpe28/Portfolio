from pathlib import Path

from sqlalchemy import (
    CheckConstraint,
    create_engine,
    Column,
    Integer,
    String,
    ForeignKey,
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class Student(Base):
    __tablename__ = "students"
    __table_args__ = (
        CheckConstraint(
            "year_of_study BETWEEN 1 AND 4",
            name="ck_students_year_of_study",
        ),
    )

    id = Column(Integer, primary_key=True)
    student_number = Column(String(20), nullable=False, unique=True)
    name = Column(String(120), nullable=False)
    email = Column(String(120), nullable=False, unique=True)
    course = Column(String(120), nullable=False)
    year_of_study = Column(Integer, nullable=False)

    enrolments = relationship("Enrolment", back_populates="student")


class Modules(Base):
    __tablename__ = "modules"
    __table_args__ = (
        CheckConstraint("credits IN (20, 40)", name="ck_modules_credits"),
        CheckConstraint(
            "max_students BETWEEN 10 AND 200",
            name="ck_modules_max_students",
        ),
    )

    id = Column(Integer, primary_key=True)
    code = Column(String(20), nullable=False, unique=True)
    title = Column(String(120), nullable=False)
    credits = Column(Integer, nullable=False)
    lecturer = Column(String(120), nullable=False)
    course = Column(String(120), nullable=False)
    max_students = Column(Integer, nullable=False)
    enrolments = relationship("Enrolment", back_populates="module")


class Enrolment(Base):
    __tablename__ = "enrolments"
    __table_args__ = (
        CheckConstraint(
            "mark IS NULL OR mark BETWEEN 0 AND 100",
            name="ck_enrolments_mark",
        ),
    )


    id = Column(Integer, primary_key=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    module_id = Column(Integer, ForeignKey("modules.id"), nullable=False)
    academic_year = Column(String(20), nullable=False)
    mark = Column(Integer, nullable=True)

    student = relationship("Student", back_populates="enrolments")
    module = relationship("Modules", back_populates="enrolments")


database_path = Path(__file__).with_name("university_data.db")
engine = create_engine(f"sqlite:///{database_path.as_posix()}")