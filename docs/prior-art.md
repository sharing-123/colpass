# What already exists

Checked on 24 and 25 December 2026. Every package here except UnitArrow was installed and run on the kilogram and pound case, or the nearest thing it could express. The scripts are `showcase/rivals.py` and `showcase/rivals_files.py`, and what they printed is in `showcase/rivals.json`.

| Package | What it does well | Where it stops |
|---|---|---|
| polars-units 0.1.0a4 | Refuses to stack minutes on hours, converts in `unit.add`, and its columns come back from Parquet with their unit. | Polars only. Converting to pandas gives plain float64. `sum` is not supported, and the registry has no pound and no currencies. |
| pint-pandas 0.8.0 | Correct arithmetic on pandas columns, with conversion. | Writing Parquet raises ArrowTypeError. Stacking kg on lb gives a column of dtype object. |
| polars-config-meta 0.3.4 | Metadata for a whole Polars frame. | Nothing per column. After stacking kg on lb the sum is 224 and the metadata is empty. |
| UnitArrow, commit of 20 August 2026 | The most careful format of the lot, with a registry, a grammar and a conformance suite. Computes units for SQL expressions. | The PyPI release only reserves the name. We read its source and tests but did not build or run it, so this row rests on reading. It tags tables when they leave an engine and does not carry units through dataframe operations. |
| typedframes 0.17.0 | Finds misspelt column names before the code runs. In our test file it caught `wieght` and suggested `weight`. | Units are outside its scope. With one schema described as kg and the other as lb, adding and stacking the two passes in strict mode. |
| df_file_interchange 0.0.16a0 | Brings a pandas frame back from disk with a unit for each column, kept in a YAML file beside the data. | The frame it returns is plain pandas, so stacking kg on lb sums to 224 without a word. The Parquet file itself carries no unit. Kilograms need its generic unit class, which cannot be read back until you pass a context, and which accepts banana as a unit. |

Polars issue 5117 asks for frame metadata and is still open. pandas issue 10349 asks for units and is closed. We found no canonical Arrow extension type for units.

The difference in one sentence. polars-units keeps units inside Polars and UnitArrow writes them at the exit, while colpass carries units and file names through the same operations on four engines and refuses the operation when they disagree.
