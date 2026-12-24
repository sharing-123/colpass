<p align="center"><img src="assets/banner.webp" width="100%" alt="The word colpass in rose gold between marble columns with wax seals"></p>

<h1 align="center">colpass</h1>

<p align="center"><em>Units and file names that stay with a column across pandas, Polars, DuckDB and Parquet.</em></p>

<p align="center">
  <a href="https://github.com/sharing-123/colpass/actions/runs/51629170280"><img src="https://img.shields.io/badge/CI-Linux_Windows_macOS-8c1a30?style=for-the-badge&labelColor=1d080e" alt="CI on Linux, Windows and macOS"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/Python-3.11_to_3.14-a85a43?style=for-the-badge&labelColor=1d080e" alt="Python 3.11 to 3.14"></a>
  <a href="https://colab.research.google.com/github/sharing-123/colpass/blob/main/colpass.ipynb"><img src="https://img.shields.io/badge/Notebook-open_in_Colab-c98a6f?style=for-the-badge&labelColor=1d080e" alt="Open the notebook in Colab"></a>
  <a href="docs/spec-v1.md"><img src="https://img.shields.io/badge/Format-one_page-7d5a5c?style=for-the-badge&labelColor=1d080e" alt="The format fits on one page"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-5a2430?style=for-the-badge&labelColor=1d080e" alt="MIT license"></a>
</p>

<p align="center">
  <a href="https://sharing-123.github.io/colpass/">Walk through the hall</a> &nbsp;·&nbsp; <a href="#try-it">Try it</a> &nbsp;·&nbsp; <a href="#using-it">Using it</a> &nbsp;·&nbsp; <a href="#what-we-measured">What we measured</a> &nbsp;·&nbsp; <a href="#limits">Limits</a> &nbsp;·&nbsp; <a href="docs/spec-v1.md">The format</a>
</p>

<picture><source media="(prefers-color-scheme: light)" srcset="assets/stats-light.svg"><img src="assets/stats-dark.svg" width="100%" alt="A bare library keeps the unit in 9 of 32 cases, colpass keeps or refuses in 32 of 32, 96 of 96 engine crossings are intact, and 1,631 test runs pass"></picture>

One warehouse weighs parcels in kilograms and another in pounds. Both write a column called `weight`, somebody stacks the two files, and the mean comes out as 17.52. The right answer is 11.04 kg, so the report is 59% too high, and it looks perfectly ordinary.

<p align="center"><img src="assets/stack.webp" width="100%" alt="Eight marble columns as tall as the parcel weights. The mean falls from 17.52 to 11.04 once pounds become kilograms"></p>
<p align="center"><sub>The eight weights from the demo. The data is made up, the arithmetic is not.</sub></p>

## Try it

```bash
pip install colpass
colpass demo
```

If you would rather click than install, the [notebook](https://colab.research.google.com/github/sharing-123/colpass/blob/main/colpass.ipynb) runs in the browser and goes from two small files to your own in twelve short steps.

The demo writes those two Parquet files to a temporary folder and stacks them twice. With colpass the second attempt ends here.

```
UnitMismatch: Cannot stack these frames. 'weight' is in kg (rotterdam.parquet) and 'weight' is in lb (memphis.parquet). convert(weight='kg') on the second one multiplies by 0.45359237.
```

For files of your own, label a copy once and compare it with the next delivery. The original is never overwritten.

```bash
colpass tag january.parquet weight=kg price=USD/kg -o january.tagged.parquet
colpass check january.tagged.parquet february.tagged.parquet
```

`check` reads schemas only. It exits with 1 when two files disagree about a column, and takes `--json` for CI and `--require-units` if an unlabelled number should fail as well.

<p align="center"><img src="assets/journey.webp" width="100%" alt="One camera move through the whole hall"></p>
<p align="center"><sub>The whole hall in one take. Counts, heights and colours come from <a href="docs/evidence.json">evidence.json</a>.</sub></p>

## Using it

Say what the columns measure, once, and save. From then on the file knows its own units.

```python
import colpass as cp
import pandas as pd

df = pd.DataFrame({"parcel": [1, 2], "weight": [12.4, 8.1]})
f = cp.tag(df, {"weight": "kg"}, source="rotterdam.csv")

f.convert(weight="lb").native       # the same rows in pounds, as a pandas frame
f.write_parquet("rotterdam.parquet")
cp.read_parquet("rotterdam.parquet").units["weight"]    # 'kg'
```

colpass works on the libraries you already have, so install pandas, Polars or DuckDB as you need them. A fuller job on Polars looks like this, with files that also carry a depot and a price.

```python
a = cp.read_parquet("rotterdam.parquet", engine="polars")
b = cp.read_parquet("memphis.parquet", engine="polars").convert(weight="kg")

parcels = cp.concat([a, b])
parcels = parcels.assign(cost=parcels["weight"] * parcels["price"])   # kg * USD/kg gives USD
total = parcels.agg("depot", cost=("cost", "sum"))

total.units["cost"]                 # 'USD'
total.passports["cost"].source      # ('rotterdam.parquet', 'memphis.parquet')
total.native                        # an ordinary Polars frame
total.to("duckdb")                  # the same thing as a DuckDB relation
```

`cp.tag` wraps a frame you already have. Your frame is not modified, and `.native` hands back the plain object at any point.

The supported operations are `select`, `drop`, `rename`, `filter`, `assign`, `join`, `agg`, `concat`, `convert` and `to`. Adding, subtracting and comparing need equal units. Multiplying and dividing work out the new one. Averages of temperatures are fine and their sums are refused, since 20 °C plus 20 °C is not 40 °C of anything.

When a unit is missing, colpass does not guess. Adding a labelled column to an unlabelled one gives a result without a unit and an `UnknownUnitWarning` that names the culprit. Anything you do outside these operations comes back through `adopt`, where you list the columns you still vouch for.

Money has no fixed conversion, so dollars and rupiah will not add up until you state a rate and its date. The rate is then kept with the column.

```python
rate = cp.Rate("USD", "IDR", 16_000, "2026-12-01")
orders = bandung.convert(price="USD", rate=rate)
orders.passports["price"].rates     # ('1 USD = 16000 IDR on 2026-12-01',)
```

[examples/orders.py](examples/orders.py) runs that case from start to finish, and the [notebook](https://colab.research.google.com/github/sharing-123/colpass/blob/main/colpass.ipynb) ends with a table of every call on one page.

<p align="center"><img src="assets/passport.webp" width="100%" alt="Fifty marble tiles spell out the JSON of one passport and a wax seal is pressed below"></p>
<p align="center"><sub>One tile per byte. This is everything colpass adds to the weight column in Rotterdam.</sub></p>

The label itself is JSON in the metadata of the Arrow field, 50 bytes in this case.

```json
{"v":1,"unit":"kg","source":["rotterdam.parquet"]}
```

The [format](docs/spec-v1.md) is one page, versioned, and does not depend on this package. If you write a reader in another language, that page is all you need.

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#2a0c13","primaryTextColor":"#faf1ea","primaryBorderColor":"#f0b9a3","lineColor":"#a85a43","fontFamily":"Georgia"}}}%%
flowchart LR
  F[Parquet file] -->|field metadata| P[Passports]
  F -->|rows| N[Native frame]
  P --> C{Units agree}
  C -->|yes| O[Operation runs on the native frame]
  C -->|no| E[UnitMismatch, nothing runs]
  N --> O
  O --> W[Parquet file with new passports]
```

## What we measured

We asked each library to carry a unit through eight operations and a Parquet file. Arrow field metadata was used where the library reads it, and `DataFrame.attrs` for pandas. The unit came back in 9 of 32 cases, 22 lost it, and PyArrow once labelled a mix of kilograms and pounds as kilograms.

| | pandas | Polars | DuckDB | PyArrow | through colpass, on all four |
|---|---|---|---|---|---|
| write and read | kept | lost | lost | kept | kept |
| select | kept | lost | lost | kept | kept |
| rename | lost | lost | lost | kept | kept |
| filter | kept | lost | lost | kept | kept |
| join | kept | lost | lost | lost | kept |
| sum by group | kept | lost | lost | lost | kept |
| multiply | lost | lost | lost | lost | kept |
| stack kg on lb | lost | lost | lost | wrong | refused |

<p align="center"><img src="assets/survival.webp" width="100%" alt="The same table as two panels of wax seals"></p>

We also sent one table through the engines in all 24 orders, writing a Parquet file at every border. After 96 crossings the units, sources, description and values were what they had been at the start.

<table>
<tr>
<td width="50%"><img src="assets/borders.webp" width="100%" alt="A glass case passes four marble gates while 96 seals are set above them"><br><sub>96 crossings, one seal for each.</sub></td>
<td width="50%"><img src="assets/verdicts.webp" width="100%" alt="A board of 676 tiles whose height is the verdict on a pair of units"><br><sub>676 ordered pairs of units and whether they may be added.</sub></td>
</tr>
<tr>
<td><img src="assets/registry.webp" width="100%" alt="A sphere of 1,217 pearls above a crown of 156 coins"><br><sub>1,217 units survive being stored as text. The 156 currency codes are the coins.</sub></td>
<td><img src="assets/proof.webp" width="100%" alt="Seven towers of beads, one for each CI environment"><br><sub>1,631 test runs on <a href="https://github.com/sharing-123/colpass/actions/runs/51629170280">seven environments</a>, one bead each.</sub></td>
</tr>
</table>

The unit rules lean on [pint](https://github.com/hgrecco/pint), and property tests compare conversions and products with pint's own answers on random values. Running on four engines is the work of [Narwhals](https://github.com/narwhals-dev/narwhals).

Stacking, adding and aggregating two million rows took a median of 0.6 ms on pandas and 1.4 ms on Polars longer than the same code without colpass. Importing the package takes 32 ms, and the first unit you parse costs another 220 ms while pint loads its registry.

<picture><source media="(prefers-color-scheme: light)" srcset="assets/cost-light.svg"><img src="assets/cost-dark.svg" width="100%" alt="Median time with and without colpass on pandas and Polars"></picture>

## What else is out there

[polars-units](https://pypi.org/project/polars-units/) also refuses to stack mismatched units and keeps them in Parquet, as long as you stay inside Polars. [pint-pandas](https://github.com/hgrecco/pint-pandas) does careful arithmetic but could not write our column to Parquet. [UnitArrow](https://github.com/micahpw/UnitArrow) has a more thorough format than ours and is not released yet. We ran the first two and only read the third. The [notes](docs/prior-art.md) say exactly what happened.

## Limits

This is an alpha. Only the operations listed above are covered, and going through `.native` drops the passports until you call `adopt`.

Some mistakes are invisible to dimensional analysis. Newton metres of torque and joules of energy look identical to it, and so do gross and net weight. Multiplying a column by 2.2046 by hand leaves the label on kg, because a bare number counts as a ratio. Use `convert` for that.

Other metadata on your Arrow fields and tables does not survive a trip through a frame. `colpass tag` does keep it. PyArrow only estimates medians, so colpass refuses them there and suggests moving to Polars. Grouped results come back in whatever order the engine likes. Frames with a MultiIndex on the columns are not accepted.

Passports store file names, never full paths, and those names travel with the file you share. Pass `source=` if a name says too much. Nothing is sent anywhere.

## On a phone, and from scratch

<p align="center"><img src="assets/phone.webp" width="38%" alt="The showcase on a narrow screen"></p>

The [hall](https://sharing-123.github.io/colpass/) is a static page in [docs](docs) that you can also serve locally with `python -m http.server -d docs`. To rebuild the numbers and pictures, install the test extra and run these in order. The third one needs Chrome, playwright and Pillow, and the last one also checks each number in this file against the evidence.

```bash
pytest
python showcase/evidence.py
python showcase/record.py
python showcase/figures.py
```

MIT licensed. See [CONTRIBUTING.md](CONTRIBUTING.md) if you want an operation we do not have.
