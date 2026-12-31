# Changelog

The notable changes to this project. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

No release has been tagged yet, so the entries are grouped by the date of the commits. The version in `pyproject.toml` has been 1.0.0 since the first commit.

## [Unreleased]

### Added

- Tests for the error and how weeks are pooled, the limits of the alarm, the input shift score worked out by hand, the week numbers and units of the data, the size limit of the download, the model inputs, the weighted fit, the 2% rule of the release test, the comparison of policies, the alarm study, the command line and the summary of the timing.
- `CHANGELOG.md`, `CONTRIBUTING.md` and `SECURITY.md`.

### Fixed

- The service stopped following the registry for good when `live.json` named something other than a number as the live version. It now keeps the old version, reports the problem, and follows again once the file is repaired.

## 2026-12-31

### Changed

- The project has its own look and new pictures.

## 2026-12-30

### Added

- A research paper about the project, linked from the documentation.

### Changed

- The site was rebuilt as a monitoring tool with its documentation inside.
- The documentation pages about the data and the registry are kept in the repository.
- The site is uploaded and published in separate jobs.
- The generated documentation pages are left out of the search for repeated code.

## 2026-12-29

### Added

- The pipeline, the registry, the alarm, the service, the container and the page.
- The demo's own address, and the unpacked size of the container among the measurements.
- The measured service times in the README and the documentation.

### Changed

- The humidity warning names the sensor.
- The hash of every installed package is checked.
- The measurements were saved four times.
