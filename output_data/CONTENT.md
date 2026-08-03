# 📁 Output Data Contents

Once the pipeline is run, this folder will contain the following:

- `simulation_output.csv` — simulated data table with random values, written by
  `invoke run-simulation`.
- `figure_simulation/scatter.png` — a plot of the simulated data.
- `summary/authors.csv` — a list of authors from papers found in a spreadsheet
  retrieved from figshare.
- `PROVENANCE.json` — what produced everything above: the project's git commit,
  the environment, the input manifest it consumed, and a checksum of every
  output file. Written by `invoke run`.

📝 Note: each notebook writes into a folder named after itself
(`figure_simulation/`, `summary/`). That folder doubles as the "already ran"
marker `run-notebooks` checks, so a notebook that wrote anywhere else would
re-run on every `invoke run`.

📝 Note: csv and png files in this folder are **ignored by Git** (see
`.gitignore`), so outputs won't be tracked by default. `PROVENANCE.json` is the
deliberate exception — it is small, and it is the record of where the untracked
results came from. It changes on every run, by design.
