import shutil
from pathlib import Path

from invoke import task


# --------------------------------------------------------------------------- #
# Fetch
# --------------------------------------------------------------------------- #
@task(help={
    "source": "Path to already-present 'papers' data to symlink instead of downloading.",
    "copy": "Copy the source data instead of symlinking it.",
})
def fetch_papers(c, source=None, copy=False):
    """
    Retrieve the 'papers' asset (download, or symlink/copy existing data).
    """
    from airoh.acquisition import fetch_data
    fetch_data(c, "papers", source=source, copy=copy)

@task(help={
    "papers_source": "Path to existing 'papers' data to symlink instead of downloading.",
    "copy": "Copy source data instead of symlinking it.",
})
def fetch(c, papers_source=None, copy=False):
    """
    Retrieve all data assets. Each asset has its own fetch-{name} task; this
    umbrella task routes a per-asset --{name}-source flag to the matching one.

    Records what each asset actually resolved to in source_data/MANIFEST.json,
    so the inputs a later run consumed stay identifiable — including the commit
    of a symlinked external checkout. See CLAUDE.md, "Recording asset versions".
    """
    from airoh.provenance import record_sources

    fetch_papers(c, source=papers_source, copy=copy)
    record_sources(c)

# --------------------------------------------------------------------------- #
# Analysis steps
# --------------------------------------------------------------------------- #
@task
def run_simulation(c):
    """
    Run a small simulation.

    Skipped when its output already exists — every run step caches that way, so
    a repeated `invoke run` costs nothing. Use `invoke clean-simulation` (or
    `invoke run --force`) to redo it.
    """
    from analysis.simulation import simulation

    output_dir = Path(c.config.get("output_data_dir"))
    if (output_dir / "simulation_output.csv").is_file():
        print("🫧 Skipping simulation (output exists)")
        return
    simulation(output_dir)

@task(pre=[run_simulation])
def run_notebooks(c):
    """
    Generate figures from the simulation output using a notebook.
    """
    from airoh.utils import ensure_dir_exist
    from airoh.utils import run_notebooks as airoh_run_notebooks

    notebooks_dir = Path(c.config.get("notebooks_dir"))
    output_dir = Path(c.config.get("output_data_dir")).resolve()

    ensure_dir_exist(c, "output_data_dir")
    airoh_run_notebooks(c, notebooks_dir, output_dir, keys=["source_data_dir", "output_data_dir"])

# --------------------------------------------------------------------------- #
# Pipeline
# --------------------------------------------------------------------------- #
@task(help={
    "force": "Delete every computed output first, then run from scratch.",
})
def run(c, force=False):
    """
    Full pipeline: simulation → notebooks.

    Steps are called directly rather than through `pre=`, so that flags like
    --force reach them: a `pre=` chain runs before this body, which would be
    too late.

    Every step caches by checking whether its output already exists, so a
    repeated `run` does nothing. That is deliberate — but it also means an
    edited script or notebook will NOT re-run on its own. `--force` is the
    sledgehammer: clean everything, then start over. To redo one step, call its
    `clean-{name}` task and run again.
    """
    from airoh.provenance import record_run

    if force:
        print("💥 --force: removing every computed output before running")
        clean(c)
    run_simulation(c)
    run_notebooks(c)
    record_run(c, tasks="run-simulation,run-notebooks")
    print("all analyses completed")

@task
def run_smoke(c):
    """
    Smoke test: a minimal end-to-end pass over the whole pipeline.

    Calls the steps directly (rather than via `pre=`) so each can be given a
    reduced workload. The point is to exercise the plumbing quickly, not to
    produce real results.
    """
    fetch(c)
    run_simulation(c)
    run_notebooks(c)
    print("✅ Smoke test complete.")

@task(help={
    "skip": "Comma-separated check names to skip.",
    "strict": "Treat warnings as failures.",
})
def verify(c, skip=None, strict=False):
    """
    Check that the code, config, data and docs still agree.

    Run this before committing. It is deliberately NOT part of `run`:
    reproducing results should never depend on documentation hygiene. See
    CLAUDE.md, "Verification", for what each check covers.
    """
    from airoh.verify import verify as airoh_verify
    airoh_verify(c, skip=skip, strict=strict)

# --------------------------------------------------------------------------- #
# Clean
# --------------------------------------------------------------------------- #
@task
def clean_simulation(c):
    """
    Remove the simulation outputs.
    """
    from airoh.utils import clean_folder
    clean_folder(c, "output_data_dir", "*.csv")

@task
def clean_figures(c):
    """
    Remove generated figures and the per-notebook "already ran" sentinels.

    The sentinel is the output folder airoh creates for each notebook; leaving
    it behind would make the next `run` skip that notebook even though its
    figures are gone.
    """
    from airoh.utils import clean_folder

    clean_folder(c, "output_data_dir", "*.png")
    output_dir = Path(c.config.get("output_data_dir"))
    for notebook in sorted(Path(c.config.get("notebooks_dir")).glob("*.ipynb")):
        sentinel = output_dir / notebook.stem
        if sentinel.is_dir():
            shutil.rmtree(sentinel)
            print(f"🧹 Removed: {sentinel}")

@task
def clean(c):
    """
    Remove all computed outputs.

    The steps are called in the body rather than declared as `pre=`, because a
    `pre=` chain only fires when invoke runs the task from the command line.
    Calling `clean(c)` from Python — which is what `run --force` does — would
    otherwise execute an empty function and silently delete nothing.
    """
    clean_simulation(c)
    clean_figures(c)

@task
def clean_papers(c):
    """
    Remove the 'papers' source asset (the downloaded or symlinked file).

    Not called by `clean` or `run --force` — those only touch output_data/.
    Use this (or the umbrella `clean-source`) before `invoke fetch-papers` when
    you need to point a stale symlink somewhere new: fetch never overwrites a
    real file or existing symlink sitting at the destination.
    """
    papers_file = Path(c.config.get("files")["papers"]["output_file"])
    if papers_file.is_symlink() or papers_file.exists():
        papers_file.unlink()
        print(f"🧹 Removed: {papers_file}")
    else:
        print(f"🫧 Skipping: {papers_file} does not exist.")

@task
def clean_source(c):
    """
    Remove all source data assets. Body calls each clean-{name} task.
    """
    clean_papers(c)
