# AI slop vs. engineered: how to complete section 9 (Zheena)

1. **Generate the slop version.** In a new, empty folder, give an AI tool one short prompt, for example:
   `Make a scholarship application dashboard with a form and a ranked list. Python Flask.`
   Accept the result as it is. Do not fix anything. Save it in `ai-slop/` (or a branch named `ai-slop`). Never deploy it.
2. **Screenshots.** Run the slop version and this system at the same sizes: desktop (1366x768) and phone (390x844).
   Save them as `static/compare/slop-desktop.png`, `slop-phone.png`, `engineered-desktop.png`, `engineered-phone.png`.
   The `/compare` page shows them side by side.
3. **One feature before and after.** Use the application form (validation, error handling).
4. **Proof with tests.** Copy `tests/test_api.py` style tests and run them against the slop version.
   Save the output: `python -m unittest discover -s tests -v 2> docs/test-results.txt`. Write down which tests the slop fails.
5. **Fill the table** below with what you actually observed in the slop version. The right column is already true for this system.

| Row | AI slop (fill in) | Engineered (this system) |
|---|---|---|
| Code structure | | Blueprints (`routes/`), `services/`, `pipeline/`, `models/` |
| Readability | | Small functions, docstrings, named constants in `config.py` |
| Validation | | Server-side `check_row` on every POST/PUT, plus form checks in the browser |
| Error handling | | One `{"error": ...}` format, custom exceptions, friendly API-down messages |
| Security | | Hashed passwords, `?` placeholders, role checks, no secrets in code |
| Accessibility | | Labels on every input, `aria-live` messages, visible focus, dark mode |
| Responsiveness | | Grid layout, scrolling tables, tested at 390px width |
| Performance | | 24-hour cache for PSGC, indexed unique student numbers |
| Tests | | 50+ unittest cases, external calls mocked |
| Documentation | | README with 17 sections, architecture page, pipeline diagram |
