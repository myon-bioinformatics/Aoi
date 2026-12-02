# Recorded range screening figure

`range_screen_figure(report)` displays a report produced by PythDRagoras `range_screen()` using the existing Plotly JSON format. `python -S dragowing.py --range-screen report.json > report.html` (or `--range-screen -` for stdin) produces the usual interactive HTML. The computation and source reference data belong to the producer.

Solid lines: hard constraints. Dashed lines: typical ranges. Filled and open endpoint markers denote inclusive and exclusive boundaries. An arrow in the rule label denotes its unbounded side; no invented endpoint is drawn. Hover shows recorded source and candidate exclusion reasons. Skipped assumptions are displayed separately. Candidate symbols represent recorded status, not correctness. Contradictory premises remain visibly marked; the renderer does not evaluate or correct them.

The default standalone HTML uses the existing Plotly CDN. Use the existing `--embed` option when a self-contained output is required. No additional Python dependency.
