from flask import Flask, abort, flash, jsonify, redirect, render_template, request, url_for
from sqlalchemy import func
from sqlalchemy.orm import joinedload, sessionmaker
from models import Base, Student, Modules, Enrolment, engine
import json
import os
from pathlib import Path
import secrets

from models import Base, Student, Modules, Enrolment, engine

DATA_PATH = Path(__file__).with_name("university.json")
Base.metadata.create_all(bind=engine)
SessionLocal = sessionmaker(bind=engine)


def load_json_data():
    with open(DATA_PATH, encoding="utf-8") as file:
        data = json.load(file)["data"]

    with SessionLocal() as session:
        # Avoid adding duplicate records each time the app starts.
        if session.query(Student).first() is not None:
            return

        session.add_all(Student(**row) for row in data["students"])
        session.add_all(
            Modules(**row, max_students=60)
            for row in data["modules"]
        )
        session.flush()

        session.add_all(Enrolment(**row) for row in data["enrolments"])
        session.commit()


load_json_data()

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)


@app.get("/")
def home():
    with SessionLocal() as session:
        counts = {
            "students": session.query(func.count(Student.id)).scalar(),
            "modules": session.query(func.count(Modules.id)).scalar(),
            "enrolments": session.query(func.count(Enrolment.id)).scalar(),
        }
    return render_template("home.html", counts=counts)


@app.get("/students")
def show_students():
    term = request.args.get("q", "").strip()
    page_text = request.args.get("page", "1")
    if not page_text.isdigit():
        page = 1
    else:
        page = max(1, int(page_text))
    per_page = 10
    with SessionLocal() as session:
        query = session.query(Student)
        if term:
            query = query.filter(
                Student.name.ilike(f"%{term}%")
                | Student.student_number.ilike(f"%{term}%")
                | Student.course.ilike(f"%{term}%")
            )
        total = query.count()
        page_count = max(1, (total + per_page - 1) // per_page)
        page = min(page, page_count)
        students = query.order_by(Student.student_number.asc()).offset((page - 1) * per_page).limit(per_page).all()
        return render_template("students.html", students=students, term=term, page=page, page_count=page_count)


@app.get("/students/edit")
def choose_student_to_edit():
    with SessionLocal() as session:
        students = session.query(Student).order_by(Student.student_number.asc()).all()
        return render_template("edit_student_select.html", students=students)


@app.get("/api/students")
def api_students():
    with SessionLocal() as session:
        students = (
            session.query(Student)
            .order_by(Student.student_number.asc())
            .all()
        )
        return jsonify([
            {
                "student_number": student.student_number,
                "name": student.name,
                "email": student.email,
                "course": student.course,
                "year_of_study": student.year_of_study,
            }
            for student in students
        ])


@app.get("/api/students/<string:student_number>")
def api_student(student_number):
    with SessionLocal() as session:
        student = (
            session.query(Student)
            .options(joinedload(Student.enrolments).joinedload(Enrolment.module))
            .filter(Student.student_number == student_number)
            .first()
        )
        if student is None:
            abort(404, description="Student not found")

        return jsonify({
            "student_number": student.student_number,
            "name": student.name,
            "email": student.email,
            "course": student.course,
            "year_of_study": student.year_of_study,
            "enrolments": [
                {
                    "academic_year": enrolment.academic_year,
                    "mark": enrolment.mark,
                    "module": {
                        "module_code": enrolment.module.code,
                        "title": enrolment.module.title,
                        "credits": enrolment.module.credits,
                    } if enrolment.module is not None else None,
                }
                for enrolment in student.enrolments
            ],
        })


@app.put("/api/students/<string:student_number>")
def update_api_student(student_number):
    if not request.is_json:
        return jsonify({"error": "Request body must be JSON"}), 400

    values, error = validate_api_student_data(request.get_json(silent=True))
    if error:
        return jsonify(error), 400
    if values["student_number"] != student_number:
        return jsonify({
            "error": "student_number in the body must match the URL"
        }), 400

    with SessionLocal() as session:
        student = (
            session.query(Student)
            .filter(Student.student_number == student_number)
            .first()
        )
        if student is None:
            abort(404, description="Student not found")

        duplicate_email = (
            session.query(Student)
            .filter(Student.email == values["email"], Student.id != student.id)
            .first()
        )
        if duplicate_email is not None:
            return jsonify({"error": "That email address is already in use"}), 400

        student.name = values["name"]
        student.email = values["email"]
        student.course = values["course"]
        student.year_of_study = values["year_of_study"]
        session.commit()

    return jsonify(values), 200


@app.delete("/api/students/<string:student_number>")
def delete_api_student(student_number):
    with SessionLocal() as session:
        student = (
            session.query(Student)
            .filter(Student.student_number == student_number)
            .first()
        )
        if student is None:
            abort(404, description="Student not found")

        session.query(Enrolment).filter(
            Enrolment.student_id == student.id
        ).delete(synchronize_session=False)
        session.delete(student)
        session.commit()

    return jsonify({
        "message": "Student deleted",
        "student_number": student_number,
    }), 200


@app.get("/students/<string:student_number>")
def show_student(student_number):
    with SessionLocal() as session:
        student = (
            session.query(Student)
            .options(joinedload(Student.enrolments).joinedload(Enrolment.module))
            .filter(Student.student_number == student_number)
            .first()
        )
        if student is None:
            abort(404, description="Student not found")

        total = sum(
            enrolment.module.credits
            for enrolment in student.enrolments
            if enrolment.module is not None
        )

        return render_template(
            "student.html",
            student=student,
            enrolments=student.enrolments,
            total=total,
        )
@app.get("/students/<string:student_number>/edit")
def edit_student(student_number):
    with SessionLocal() as session:
        student = (
            session.query(Student)
            .filter(Student.student_number == student_number)
            .first()
        )
        if student is None:
            abort(404, description="Student not found")

        values = {
            "student_number": student.student_number,
            "name": student.name,
            "email": student.email,
            "course" : student.course,
            "year_of_study": str(student.year_of_study),
        }
    return render_template(
        "edit_student.html",
        values = values,
        errors = [],
    )
@app.post("/students/<string:student_number>/edit")
def update_student(student_number):
    values,errors = check_student(request.form)

    if values["student_number"] != student_number:
        errors.append("The student number cannot be changed")

    if not errors:
        with SessionLocal() as session:
            student = (
                session.query(Student)
                .filter(Student.student_number == student_number)
                .first()
            )
            if student is None:
                abort(404, description="Student not found")

            duplicate_email = (
                session.query(Student)
                .filter(
                    Student.email == values["email"],
                    Student.id != student.id,
                )
                .first()
            )
            if duplicate_email is not None:
                errors.append("That email address is already in use.")

            if not errors:
                student.name = values["name"]
                student.email = values["email"]
                student.course = values["course"]
                student.year_of_study = int(values["year_of_study"])
                session.commit()
    if errors:
        return render_template(
            "edit_student.html",
            values = values,
            errors = errors,
        )
    flash(f"Student {values['name']} updated successfully.", "success")
    return redirect(url_for("show_student", student_number=student_number))


@app.post("/students/<string:student_number>/delete")
def delete_student(student_number):
    with SessionLocal() as session:
        student = (
            session.query(Student)
            .filter(Student.student_number == student_number)
            .first()
        )
        if student is None:
            abort(404, description="Student not found")

        student_name = student.name
        session.query(Enrolment).filter(
            Enrolment.student_id == student.id
        ).delete(synchronize_session=False)
        session.delete(student)
        session.commit()

    flash(f"Student {student_name} removed successfully.", "success")
    return redirect(url_for("show_students"))


@app.get("/modules")
def show_modules():
    with SessionLocal() as session:
        modules = (
            session.query(Modules)
            .order_by(Modules.code.asc())
            .all()
        )
        return render_template("modules.html", modules=modules, term="")


@app.get("/modules/new")
def new_module():
    values = {
        "code": "",
        "title": "",
        "credits": "",
        "lecturer": "",
        "course": "",
        "max_students": "",
    }
    return render_template(
        "add_rows_to_modules_form.html",
        values=values,
        errors=[],
    )


@app.post("/modules/new")
def create_module():
    values, errors = check_module(request.form)
    if not errors:
        with SessionLocal() as session:
            if session.query(Modules).filter_by(code=values["code"]).first():
                errors.append("That module code is already in use.")

            if not errors:
                session.add(
                    Modules(
                        code=values["code"],
                        title=values["title"],
                        credits=int(values["credits"]),
                        lecturer=values["lecturer"],
                        course=values["course"],
                        max_students=int(values["max_students"]),
                    )
                )
                session.commit()

    if errors:
        return render_template(
            "add_rows_to_modules_form.html",
            values=values,
            errors=errors,
        )

    flash(f"Module {values['code']} added successfully.", "success")
    return redirect(url_for("show_modules"))


@app.get("/api/modules")
def api_modules():
    with SessionLocal() as session:
        modules = (
            session.query(Modules)
            .order_by(Modules.code.asc())
            .all()
        )
        return jsonify([
            {
                "id": module.id,
                "module_code": module.code,
                "title": module.title,
                "credits": module.credits,
                "lecturer": module.lecturer,
                "course": module.course,
            }
            for module in modules
        ])


@app.put("/api/modules/<int:module_id>")
def update_api_module_capacity(module_id):
    if not request.is_json:
        return jsonify({"error": "Request body must be JSON"}), 400

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a JSON object"}), 400

    capacity = data.get("max_students")
    if type(capacity) is not int or not 10 <= capacity <= 200:
        return jsonify({
            "error": "max_students must be a whole number from 10 to 200"
        }), 400

    with SessionLocal() as session:
        module = session.get(Modules, module_id)
        if module is None:
            abort(404, description="Module not found")

        module.max_students = capacity
        session.commit()

        return jsonify({
            "id": module.id,
            "module_code": module.code,
            "max_students": module.max_students,
        }), 200


@app.get("/modules/search")
def search_modules():
    term = request.args.get("q", "").strip()
    minimum_text = request.args.get("min_max_students", "").strip()
    filter_error = None


    with SessionLocal() as session:
        query = session.query(Modules)
        if term:
            query = query.filter(
                Modules.title.ilike(f"%{term}%")
                | Modules.code.ilike(f"%{term}%")
                | Modules.course.ilike(f"%{term}%")
            )
        if minimum_text:
            if not minimum_text.isdigit():
                filter_error = "Enter a whole number for the minimum capacity."
            else:
                query = query.filter(
                    Modules.max_students >= int(minimum_text)
                )
        modules = query.order_by(Modules.code.asc()).all()
        return render_template("modules.html", modules=modules, term="", 
                               min_max_students="",filter_error=None,)


@app.get("/modules/<int:module_id>/enrolments")
def show_module_enrolments(module_id):
    with SessionLocal() as session:
        module = session.get(Modules, module_id)
        if module is None:
            abort(404, description="Module not found")

        enrolments = (
            session.query(Enrolment)
            .options(joinedload(Enrolment.student))
            .filter(Enrolment.module_id == module_id)
            .order_by(Enrolment.academic_year, Enrolment.id)
            .all()
        )
        return render_template(
            "module.html",
            module=module,
            enrolments=enrolments,
        )


@app.get("/api/modules/search")
def api_search_modules():
    term = request.args.get("q", "").strip()
    if not term:
        return jsonify({"error": "Search term 'q' is required"}), 400

    with SessionLocal() as session:
        modules = (
            session.query(Modules)
            .filter(Modules.title.ilike(f"%{term}%"))
            .order_by(Modules.code.asc())
            .all()
        )
        return jsonify([
            {
                "id": module.id,
                "module_code": module.code,
                "title": module.title,
                "credits": module.credits,
                "lecturer": module.lecturer,
                "course": module.course,
            }
            for module in modules
        ])


@app.get("/api/modules/<int:module_id>/enrolments")
def api_module_enrolments(module_id):
    with SessionLocal() as session:
        module = session.get(Modules, module_id)
        if module is None:
            abort(404, description="Module not found")

        enrolments = (
            session.query(Enrolment)
            .options(joinedload(Enrolment.student))
            .filter(Enrolment.module_id == module_id)
            .order_by(Enrolment.academic_year, Enrolment.id)
            .all()
        )
        return jsonify({
            "module": {
                "id": module.id,
                "module_code": module.code,
                "title": module.title,
                "credits": module.credits,
                "lecturer": module.lecturer,
                "course": module.course,
            },
            "enrolments": [
                {
                    "academic_year": enrolment.academic_year,
                    "mark": enrolment.mark,
                    "student": {
                        "student_number": enrolment.student.student_number,
                        "name": enrolment.student.name,
                        "email": enrolment.student.email,
                    },
                }
                for enrolment in enrolments
            ],
        })


@app.errorhandler(404)
def not_found(_error):
    return jsonify({"error": "Not Found"}), 404


@app.get("/students/new")
def new_student():
    values = {
        "student_number": "",
        "name": "",
        "email": "",
        "course": "",
        "year_of_study": "",
    }
    return render_template("student_form.html", values=values, errors=[])


@app.post("/students/new")
def create_student():
    values, errors = check_student(request.form)
    if errors:
        return render_template("student_form.html", values=values, errors=errors)

    with SessionLocal() as session:
        if session.query(Student).filter_by(
            student_number=values["student_number"]
        ).first():
            errors.append("That student number is already in use.")
        if session.query(Student).filter_by(email=values["email"]).first():
            errors.append("That email address is already in use.")

        if errors:
            return render_template("student_form.html", values=values, errors=errors)

        session.add(
            Student(
                student_number=values["student_number"],
                name=values["name"],
                email=values["email"],
                course=values["course"],
                year_of_study=int(values["year_of_study"]),
            )
        )
        session.commit()

    flash(f"Student {values['name']} added successfully.", "success")
    return redirect(url_for("show_students"))


def check_student(form):
    student_number = form.get("student_number", "").strip()
    name = form.get("name", "").strip()
    email = form.get("email", "").strip()
    course = form.get("course", "").strip()
    year_of_study = form.get("year_of_study", "").strip()
    errors = []

    if student_number == "":
        errors.append("Please enter a student number.")
    elif len(student_number) > 20:
        errors.append("The student number must be 20 characters or fewer.")
    if name == "":
        errors.append("Please enter the name of a student.")
    elif len(name) > 120:
        errors.append("The name must be 120 characters or fewer.")
    if "@" not in email:
        errors.append("Please enter a valid email address that includes an @.")
    elif len(email) > 120:
        errors.append("The email address must be 120 characters or fewer.")
    if course == "":
        errors.append("Please enter the name of a course.")
    elif len(course) > 120:
        errors.append("The course name must be 120 characters or fewer.")
    if not year_of_study.isdigit():
        errors.append("The year of study must be a whole number between 1 and 4.")
    elif not 1 <= int(year_of_study) <= 4:
        errors.append("The year of study must be from 1 to 4.")

    return {
        "student_number": student_number,
        "name": name,
        "email": email,
        "course": course,
        "year_of_study": year_of_study,
    }, errors


def check_module(form):
    values = {
        "code": form.get("code", "").strip(),
        "title": form.get("title", "").strip(),
        "credits": form.get("credits", "").strip(),
        "lecturer": form.get("lecturer", "").strip(),
        "course": form.get("course", "").strip(),
        "max_students": form.get("max_students", "").strip(),
    }
    errors = []

    if not values["code"]:
        errors.append("Please enter a module code.")
    elif len(values["code"]) > 20:
        errors.append("The module code must be 20 characters or fewer.")
    if not values["title"]:
        errors.append("Please enter a module title.")
    elif len(values["title"]) > 120:
        errors.append("The title must be 120 characters or fewer.")
    if values["credits"] not in {"20", "40"}:
        errors.append("Credits must be either 20 or 40.")
    if not values["lecturer"]:
        errors.append("Please enter the lecturer's name.")
    elif len(values["lecturer"]) > 120:
        errors.append("The lecturer name must be 120 characters or fewer.")
    if not values["course"]:
        errors.append("Please enter the course name.")
    elif len(values["course"]) > 120:
        errors.append("The course name must be 120 characters or fewer.")
    if not values["max_students"].isdigit():
        errors.append("Maximum students must be a whole number from 10 to 200.")
    elif not 10 <= int(values["max_students"]) <= 200:
        errors.append("Maximum students must be a whole number from 10 to 200.")

    return values, errors


def validate_api_student_data(student_data):
    if not isinstance(student_data, dict):
        return None, {"error": "Request body must be a JSON object"}

    string_fields = ("student_number", "name", "email", "course")
    if any(not isinstance(student_data.get(field), str) for field in string_fields):
        return None, {"error": "Student text fields must be strings"}

    year_of_study = student_data.get("year_of_study")
    if (
        isinstance(year_of_study, bool)
        or not isinstance(year_of_study, int)
        or not 1 <= year_of_study <= 4
    ):
        return None, {"error": "year_of_study must be an integer from 1 to 4"}

    values, errors = check_student({
        **student_data,
        "year_of_study": str(year_of_study),
    })
    if errors:
        return None, {"errors": errors}

    values["year_of_study"] = year_of_study
    return values, None


@app.post("/api/students")
def create_api_student():
    if not request.is_json:
        return jsonify({"error": "Request body must be JSON"}), 400

    values, error = validate_api_student_data(request.get_json(silent=True))
    if error:
        return jsonify(error), 400

    with SessionLocal() as session:
        if session.query(Student).filter_by(
            student_number=values["student_number"]
        ).first():
            return jsonify({"error": "That student number is already in use"}), 400
        if session.query(Student).filter_by(email=values["email"]).first():
            return jsonify({"error": "That email address is already in use"}), 400

        student = Student(
            student_number=values["student_number"],
            name=values["name"],
            email=values["email"],
            course=values["course"],
            year_of_study=values["year_of_study"],
        )
        session.add(student)
        session.commit()

    return jsonify(values), 201


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    app.run(debug=True)
