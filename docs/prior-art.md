# What already exists

Checked on 24 December 2026. The first three were installed and run by `showcase/rivals.py`, and the output is in `showcase/rivals.json`.

| Package | What it does well | Where it stops |
|---|---|---|
| polars-units 0.1.0a4 | Refuses to stack minutes on hours, converts in `unit.add`, and its columns come back from Parquet with their unit. | Polars only. Converting to pandas gives plain float64. `sum` is not supported, and the registry has no pound and no currencies. |
| pint-pandas 0.8.0 | Correct arithmetic on pandas columns, with conversion. | Writing Parquet raises ArrowTypeError. Stacking kg on lb gives a column of dtype object. |
| polars-config-meta 0.3.4 | Metadata for a whole Polars frame. | Nothing per column. After stacking kg on lb the sum is 224 and the metadata is empty. |
| UnitArrow, commit of 20 August 2026 | The most careful format of the lot, with a registry, a grammar and a conformance suite. Computes units for SQL expressions. | The PyPI release only reserves the name. We read its source and tests but did not build or run it, so this row rests on reading. It tags tables when they leave an engine and does not carry units through dataframe operations. |
| typedframes 0.17.0 | Static checks of column names. | Not run. Its description says nothing about units. |
| df_file_interchange 0.0.16a0 | Column units in a YAML file beside a pandas file. | Not run on this case. The metadata lives in a second file. |

Polars issue 5117 asks for frame metadata and is still open. pandas issue 10349 asks for units and is closed. We found no canonical Arrow extension type for units.

The difference in one sentence. polars-units keeps units inside Polars and UnitArrow writes them at the exit, while colpass carries units and file names through the same operations on four engines and refuses the operation when they disagree.
