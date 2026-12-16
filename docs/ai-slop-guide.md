# AI slop vs. engineered: how section 9 was completed (Zheena)

1. **Generate the slop version.** In a new, empty folder, give an AI tool one short prompt, for example:
   `Make a scholarship application dashboard with a form and a ranked list. Python Flask.`
   Accept the result as it is. Our result is saved in `ai-slop/index.html`. It is never deployed.
2. **Screenshots.** The slop version and the original presentation version of the engineered form were captured at the same sizes:
   desktop (1280 × 800) and phone (390 × 844), saved as `static/compare/slop-desktop.png`, `slop-phone.png`,
   `engineered-desktop.png`, `engineered-phone.png`. The `/compare` page shows them side by side.
3. **One feature before and after:** the application form (validation, error handling, document uploads).
4. **Proof with tests.** `tests/form_checks.py` defines nine checks. They run against the engineered form in
   `tests/test_form_quality.py` (9 / 9 pass) and against the slop form in `ai-slop/test_slop_form.py`:

   ```bash
   python -m unittest discover -s ai-slop -p "test_*.py" -v > docs/slop-test-results.txt 2>&1
   ```

   The slop version fails 8 of the 9 checks: no student number, no municipality, no document uploads, no live
   region for errors, uses `alert()`, asks for *monthly* instead of *annual* income, and, having no server,
   cannot reject GWA 9 or an empty name. Only the label check passes.
5. **Comparison table** (what was actually observed):

| Row | AI slop | Engineered (this system) |
|---|---|---|
| Code structure | One HTML file with inline CSS and script; no backend | Blueprints (`routes/`), `services/`, `pipeline/`, `models/` |
| Readability | Hard-coded province list and limits in the page | Small functions, docstrings, named constants in `config.py` |
| Validation | Only a browser-side GWA range check | Server-side `check_row` on every POST/PUT, image signature and size checks, plus form checks in the browser |
| Error handling | `alert()` pop-up; shows "submitted successfully" though nothing is saved | One `{"error": ...}` format, custom exceptions, inline messages, local PSGC directory with a clear error if unavailable |
| Security | No accounts, nothing stored | Hashed passwords, `?` placeholders, role checks, private document URLs, no secrets in code |
| Accessibility | Labels only | Labels on every input, `role="alert"` messages, focus moves to the bad field, visible focus, dark mode |
| Responsiveness | Single centered column | Grid layout, off-canvas sidebar, scrolling tables, tested at 390 px |
| Performance | Nothing cached | Verified local PSGC directory with 24-hour browser caching, indexes, self-hosted fonts |
| Tests | Fails 8 of 9 shared form checks | 185 unittest cases with external calls mocked |
| Documentation | None | README with 17 sections, architecture page, pipeline diagram |
