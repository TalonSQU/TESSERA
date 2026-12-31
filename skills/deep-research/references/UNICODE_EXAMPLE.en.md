# Unicode research example

[Русский — оригинал](UNICODE_EXAMPLE.md) | **English — translation**

This is a retrospective example for #182. The plan was reconstructed after searching and was not preregistered. Search records reflect observed tool activity, without an independent log. Only the indicated sections of two documents from one publisher were inspected. Independence and completeness remain unestablished.

[UTS #39 revision 34](https://www.unicode.org/reports/tr39/tr39-34.html) defines skeleton with text direction. [UAX #15](https://www.unicode.org/reports/tr15/) describes normalization forms including NFKC. Normalization alone does not implement visual collision screening. The second document uses a mutable URL without a pinned version.

From the skill directory run:

```bash
python -B scripts/research_coverage.py < examples/unicode-screening.json
```

Reconciliation should show NO_FULL_SOURCE_RECORDED for both claims because the sources are marked PARTIAL. A structural result does not verify search or completeness. For the next study, pin the plan in advance and inspect the required sections and independent sources.
