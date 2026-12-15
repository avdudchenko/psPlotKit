# psPlotKit — Copilot Instructions

The full project guide for coding agents is **[AGENTS.md](../AGENTS.md)** at the repository root. It is the single source of truth; read it before making changes.

Key rules:

- Use the canonical PascalCase class names (`PsDataManager`, `FigureGenerator`, `LinePlotter`, ...). Legacy aliases and the old costing tool were removed; do not reintroduce them.
- Units go through the `quantities` library; loggers come from `psPlotKit.util.logger.define_logger(__name__, "Name")`.
- Put tests in a `tests/` folder next to the module, run them with `MPLBACKEND=Agg pytest src`, and keep `PYTHONPATH=src mkdocs build --strict` warning-free when you change docs or docstrings.
