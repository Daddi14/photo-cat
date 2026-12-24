# Download and usage

## Download and get started with PHOTO-CAT

PHOTO-CAT is distributed as a project folder with platform launchers. Normal users should start from the root folder and do not need to open `src/` or `scripts/` manually.

For a first run with screenshots, follow the [Step-by-step guide](Step-by-step-guide.md). To regenerate the Gaia catalogue, run the pipeline, and create the coordinated paper-result plots, follow [Reproduce the paper results](REPRODUCE_PAPER_RESULT.md).

## Get started

1. Download the latest release archive.
2. Extract it to a normal user folder.
3. Run the starter for your operating system:
   - Windows: double-click `START_WINDOWS.bat`
   - macOS/Linux: open Terminal in the folder and run `sh START_UNIX.sh`
4. Wait for PHOTO-CAT to prepare its local environment.
5. Select your catalogue CSV in the graphical configurator.
6. Choose English or Italian from the language selector.
7. Pause over any setting, value, section, or action to read its tooltip; astronomy-specific fields explain the term and its practical effect.
8. Check the detected column names.
9. Choose the build/query options you need.
10. Click `Save and run pipeline`.

## First run

The first run may take a few minutes because PHOTO-CAT prepares a local environment and installs dependencies into `.venv/`.

PHOTO-CAT does not install dependencies into the user’s system Python. If no suitable Python is available, it uses a private runtime under `.runtime/`.

## Windows

Use:

`START_WINDOWS.bat`

The launcher opens a setup console, prepares the local runtime and environment, then opens the graphical configurator.

## macOS/Linux

Use:

`sh START_UNIX.sh`

On macOS, running the launcher from Terminal avoids issues caused by downloaded command files being blocked by Gatekeeper.

## Running the pipeline

After configuring the run, click `Save and run pipeline` in the GUI. PHOTO-CAT opens a pipeline console and shows the current stages, progress indicators, and output path.

Each build/query step displays a startup activity bar immediately after its heading while Python imports the stage and prepares its first detailed progress output. The startup bar hands over to the child stage as soon as that stage emits output.

Every command launched from a GUI tool panel also receives an animated row in the Tool output console. It shows the command name and elapsed time immediately, then remains as a completed or failed status even when the underlying command produced no intermediate messages.

Determinate percentages always represent measured completed items, rows, chunks, or targets. Operations whose libraries do not expose a reliable total use a moving indeterminate bar with the current activity and elapsed time instead of a fabricated percentage. Environment creation lists its actual phases, and dependency installation identifies the package currently being downloaded or installed.

## Command-line interface

After the package is installed, PHOTO-CAT also provides a unified command-line interface.

```bash
photo-cat configure
photo-cat run --config config.yaml
photo-cat build-index --config config.yaml
photo-cat query --config config.yaml
photo-cat doctor
```

Use the CLI for scripted runs, remote machines, clusters, or workflows where opening the GUI is not practical. For a complete override reference, see [Command-line usage](Command-line.md).

`photo-cat doctor` can be used after a normal package install to check Python, Tkinter, PHOTO-CAT, and required dependencies. When run inside a release/source project folder, it also checks project context such as `config.yaml` and `VERSION`.

## Updating PHOTO-CAT

To update an existing installation, replace the project files with the new release files while keeping your own data and output folders.

PHOTO-CAT may rebuild `.venv/` on the next startup if the existing environment is stale, broken, or tied to a previous project path.
