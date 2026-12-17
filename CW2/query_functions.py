from models import Student, Modules, Enrolment


def search_modules(session, term):
    """Return modules whose title contains the search term."""
    if not term or not term.strip():
        return []

    return (
        session.query(Modules)
        .filter(Modules.title.ilike(f"%{term.strip()}%"))
        .order_by(Modules.code.asc())
        .all()
    )


def get_student_modules(session, student_number):
    """Return (student, enrolled_modules), or None if the student is missing."""
    student = (
        session.query(Student)
        .filter(Student.student_number == student_number)
        .first()
    )
    if student is None:
        return None

    modules = (
        session.query(Modules)
        .join(Enrolment, Enrolment.module_id == Modules.id)
        .filter(Enrolment.student_id == student.id)
        .order_by(Modules.code.asc())
        .all()
    )

    return student, modules


def get_module_enrolments(session, module_id):
    """Return (module, enrolled_students), or None if the module is missing."""
    module = session.get(Modules, module_id)
    if module is None:
        return None

    students = (
        session.query(Student)
        .join(Enrolment, Enrolment.student_id == Student.id)
        .filter(Enrolment.module_id == module_id)
        .order_by(Student.name.asc())
        .all()
    )

    return module, students