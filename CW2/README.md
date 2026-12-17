## Accessibility

This application follows the following accessibility pratices:

- All pages use semantic HTML landmarks: `header`, `nav`,`main`, and `footer`.
- Every form control has an associated visible label.
- Validation errors appear in a summary, and submitted values are preserved when a form needs correction.
- Tables include descriptive `<caption>` elements.
- Repeated links include hidden text identifying the student or module.
- Links and buttons retain visible keyboard focus indicators.
- A skip link allows keyboard users to bypass the navigation. 
- The layout remains usable at 200% browser zoom.
-  All form validation and navigation work using the keyboard.
- Search results are paginated for easier review.

## Keyboard testing

Tested with:
- Tab and Shift + Tab for navigation
- Enter to activate links and submit forms 
- Space to activate buttons
- Browswer zoom set to 200%

## Standalone query console

The query console is a separate command-line tool and is not part of the Flask
website. Run `python query_console.py` for interactive mode, or pass one SQL
query as an argument:

```text
python query_console.py "SELECT student_number, name FROM students LIMIT 10"
```

Only read-only SQLite `SELECT` or `WITH` queries are accepted. Results are
limited to 100 rows, and queries are limited to 4,000 characters and 2 seconds
of execution time.
