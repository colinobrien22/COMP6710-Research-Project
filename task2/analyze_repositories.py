import csv
import json
import os
from pathlib import Path


# Project configuration
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_DIR = PROJECT_ROOT / "dataset"
RESULTS_DIR = PROJECT_ROOT / "results"

TYPESCRIPT_EXTENSIONS = {".ts", ".tsx", ".mts", ".cts"}
TYPESCRIPT_THRESHOLD = 5.0

EXCLUDED_DIRECTORIES = {
    ".git",
    "node_modules",
    "dist",
    "build",
    "out",
    "coverage",
    "__pycache__",
}

EXCLUDED_FILES = {
    ".DS_Store",
}


def analyze_repository(repo_path):
    total_files = 0
    typescript_files = 0
    package_json_count = 0
    has_tsconfig = False
    scan_errors = []

    for root, dirs, files in os.walk(
        repo_path,
        followlinks=False,
        onerror=lambda error: scan_errors.append(str(error))
    ):
        dirs[:] = [
            directory for directory in dirs
            if directory not in EXCLUDED_DIRECTORIES
            and not (Path(root) / directory).is_symlink()
        ]

        for filename in files:
            file_path = Path(root) / filename

            if filename in EXCLUDED_FILES:
                continue

            if file_path.is_symlink() or not file_path.is_file():
                continue

            total_files += 1

            if file_path.suffix.lower() in TYPESCRIPT_EXTENSIONS:
                typescript_files += 1

            if filename == "package.json":
                package_json_count += 1

            if filename.startswith("tsconfig") and filename.endswith(".json"):
                has_tsconfig = True

    percentage = (
        typescript_files / total_files * 100
        if total_files > 0 else 0.0
    )

    # Inspect the root package.json without executing code
    package_path = repo_path / "package.json"
    package_data = {}
    package_error = ""

    if package_path.is_file() and not package_path.is_symlink():
        try:
            with package_path.open(encoding="utf-8") as file:
                package_data = json.load(file)

            if not isinstance(package_data, dict):
                raise ValueError("Expected a JSON object")

        except (OSError, ValueError) as error:
            package_error = str(error)
            package_data = {}

    scripts = package_data.get("scripts", {})
    engines = package_data.get("engines", {})

    if not isinstance(scripts, dict):
        scripts = {}

    if not isinstance(engines, dict):
        engines = {}

    meets_threshold = (
        percentage >= TYPESCRIPT_THRESHOLD
        and not scan_errors
    )

    return {
        "RepositoryName": repo_path.name,
        "RepositoryPath": str(repo_path.resolve()),
        "TotalFiles": total_files,
        "TypeScriptFiles": typescript_files,
        "TypeScriptPercentage": round(percentage, 4),
        "MeetsThreshold": "Y" if meets_threshold else "N",
        "HasPackageJson": "Y" if package_path.is_file() else "N",
        "PackageJsonCount": package_json_count,
        "HasTSConfig": "Y" if has_tsconfig else "N",
        "HasBuildScript": (
            "Y" if any(
                name in scripts
                for name in ["build", "compile", "vscode:prepublish"]
            ) else "N"
        ),
        "HasTestScript": "Y" if "test" in scripts else "N",
        "HasVSCodeManifest": "Y" if "vscode" in engines else "N",
        "PackageManager": package_data.get("packageManager", ""),
        "AvailableScripts": ", ".join(sorted(scripts)),
        "ScanError": "; ".join(scan_errors),
        "PackageError": package_error,
    }


def write_csv(output_path, rows, fieldnames):
    with output_path.open(
        "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main():
    if not DATASET_DIR.is_dir():
        print(f"Dataset directory not found: {DATASET_DIR}")
        return

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    repositories = sorted(
        [
            path for path in DATASET_DIR.iterdir()
            if path.is_dir()
            and not path.is_symlink()
            and not path.name.startswith(".")
        ],
        key=lambda path: path.name.lower()
    )

    if not repositories:
        print("No repositories found.")
        return

    results = []

    print("=" * 65)
    print("COMP 6710 - VS Code Repository Analysis")
    print("=" * 65)
    print(f"Dataset: {DATASET_DIR}")
    print(f"Repositories found: {len(repositories)}")
    print(f"TypeScript threshold: {TYPESCRIPT_THRESHOLD}%")
    print("=" * 65)

    for index, repository in enumerate(repositories, start=1):
        result = analyze_repository(repository)
        results.append(result)

        print(
            f"[{index}/{len(repositories)}] "
            f"{repository.name}: "
            f"{result['TypeScriptPercentage']:.2f}% "
            f"| Qualifies: {result['MeetsThreshold']}"
        )

    qualifying = [
        result for result in results
        if result["MeetsThreshold"] == "Y"
    ]

    fieldnames = list(results[0].keys())

    write_csv(
        RESULTS_DIR / "repository_analysis.csv",
        results,
        fieldnames
    )

    write_csv(
        RESULTS_DIR / "typescript_repositories.csv",
        qualifying,
        fieldnames
    )

    summary = (
        "\n"
        "COMP 6710 - Repository Analysis Summary\n"
        "======================================\n"
        f"Total repositories: {len(results)}\n"
        f"Qualifying repositories: {len(qualifying)}\n"
        f"Non-qualifying repositories: "
        f"{len(results) - len(qualifying)}\n"
        f"Total eligible files: "
        f"{sum(r['TotalFiles'] for r in results):,}\n"
        f"Total TypeScript files: "
        f"{sum(r['TypeScriptFiles'] for r in results):,}\n"
        f"Repositories with scan errors: "
        f"{sum(bool(r['ScanError']) for r in results)}\n"
        f"Repositories with package errors: "
        f"{sum(bool(r['PackageError']) for r in results)}\n"
    )

    summary_path = RESULTS_DIR / "repository_summary.txt"
    summary_path.write_text(summary, encoding="utf-8")

    print(summary)
    print(f"Results saved to: {RESULTS_DIR}")


if __name__ == "__main__":
    main()
