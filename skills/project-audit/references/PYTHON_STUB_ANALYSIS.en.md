# Python stub syntax analysis

[Русский — оригинал](PYTHON_STUB_ANALYSIS.md) | [English](PYTHON_STUB_ANALYSIS.en.md)

`python scripts/python_stub_analysis.py` reads JSON with one `source` field containing Python text from stdin. It parses the AST without execution, project access or network access. Limits are 1 MiB of UTF-8 source, 2 MiB of JSON, 100,000 nodes and 5,000 candidates.

The result includes the UTF-8 text SHA-256, function count and candidate lines for PASS, ELLIPSIS, DOCSTRING_ONLY, NOT_IMPLEMENTED or MIXED_STUB. The declaration_hint flags known spellings of abstractmethod and overload. Names and decorators can be rebound. Review intent, reachability and context. Zero candidates does not prove implementation completeness. Exit 0 means parsing succeeded, and exit 2 means refusal. Source text is never printed.

The CLI parses in a separate process with an eight-second timeout. On POSIX it also sets CPU and address-space limits. Windows has only the timeout here. For untrusted inputs use an externally isolated environment with memory and CPU limits. Parsing does not establish executable validity. [Python AST warnings](https://docs.python.org/3/library/ast.html).
