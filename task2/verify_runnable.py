import argparse
import csv
import json
import re
import subprocess
import uuid
from collections import Counter
from pathlib import Path
from datetime import datetime, timezone


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_DIR = PROJECT_ROOT / "dataset"
RESULTS_DIR = PROJECT_ROOT / "results"
LOGS_DIR = PROJECT_ROOT / "logs" / "task2"

INPUT_CSV = RESULTS_DIR / "typescript_repositories.csv"
OUTPUT_CSV = RESULTS_DIR / "execution_results.csv"
RUNNABLE_CSV = RESULTS_DIR / "runnable_repositories.csv"

DOCKER_IMAGE = "comp6710-runner:2.1"

INSTALL_TIMEOUT = 300
BUILD_TIMEOUT = 300
TEST_TIMEOUT = 180
ACTIVATION_TIMEOUT = 120
HARNESS_DIR = PROJECT_ROOT / "task2" / "harness"

FIELDS = [
    "RepositoryName",
    "RepositoryPath",
    "TypeScriptPercentage",
    "PackageManager",
    "InstallStatus",
    "BuildStatus",
    "RuntimeStatus",
    "TestStatus",
    "ActivationStatus",
    "VerificationMethod",
    "ExtensionID",
    "BuildCommand",
    "RuntimeCommand",
    "OverallStatus",
    "FailureReason",
    "LogFile",
    "Timestamp",
]


def docker_command(args, timeout, log):
    command = ["docker", *args]

    log.write("\nCOMMAND: " + repr(command) + "\n")
    log.flush()

    try:
        result = subprocess.run(
            command,
            stdout=log,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            check=False,
        )

        log.write(f"\nEXIT CODE: {result.returncode}\n")
        log.flush()

        return ("Passed" if result.returncode == 0 else
                "Timeout" if result.returncode == 124 else "Failed")

    except subprocess.TimeoutExpired:
        log.write(f"\nTIMEOUT: {timeout} seconds\n")
        log.flush()
        return "Timeout"

    except OSError as error:
        log.write(f"\nERROR: {error}\n")
        log.flush()
        return "Failed"


def detect_package_manager(repo_path, package):
    declared = str(package.get("packageManager", ""))

    for manager in ("npm", "yarn", "pnpm"):
        if declared.startswith(manager + "@"):
            return manager

    if (repo_path / "pnpm-lock.yaml").is_file():
        return "pnpm"

    if (repo_path / "yarn.lock").is_file():
        return "yarn"

    return "npm"


def install_command(manager, repo_path):
    if manager == "pnpm":
        command = ["pnpm", "install", "--ignore-scripts"]

        if (repo_path / "pnpm-lock.yaml").is_file():
            command.append("--frozen-lockfile")

        return command

    if manager == "yarn":
        if (repo_path / ".yarnrc.yml").is_file():
            return [
                "yarn", "install", "--immutable",
                "--mode=skip-builds"
            ]

        return [
            "yarn", "install",
            "--frozen-lockfile", "--ignore-scripts"
        ]

    if (
        (repo_path / "package-lock.json").is_file()
        or (repo_path / "npm-shrinkwrap.json").is_file()
    ):
        return [
            "npm", "ci", "--ignore-scripts",
            "--no-audit", "--no-fund"
        ]

    return [
        "npm", "install", "--ignore-scripts",
        "--no-audit", "--no-fund"
    ]


def verify_repository(row):
    name = row["RepositoryName"]
    repo_path = DATASET_DIR / name

    log_path = LOGS_DIR / f"{name}.log"

    result = {
        field: "" for field in FIELDS
    }

    result.update({
        "RepositoryName": name,
        "RepositoryPath": f"dataset/{name}",
        "TypeScriptPercentage": row["TypeScriptPercentage"],
        "InstallStatus": "NotAttempted",
        "BuildStatus": "NotAttempted",
        "RuntimeStatus": "NotAttempted",
        "TestStatus": "NotAttempted",
        "ActivationStatus": "NotAttempted",
        "OverallStatus": "ManualReview",
        "LogFile": str(log_path.relative_to(PROJECT_ROOT)),
        "Timestamp": datetime.now(timezone.utc).isoformat(),
    })

    container = f"comp6710-{uuid.uuid4().hex[:12]}"

    with log_path.open("w", encoding="utf-8") as log:
        log.write(f"Repository: {name}\n")

        package_path = repo_path / "package.json"

        if not package_path.is_file() or package_path.is_symlink():
            result["FailureReason"] = "No usable root package.json"
            log.write(result["FailureReason"] + "\n")
            return result

        try:
            package = json.loads(
                package_path.read_text(encoding="utf-8")
            )

            scripts = package.get("scripts", {})

            if not isinstance(scripts, dict):
                scripts = {}

        except (OSError, ValueError, AttributeError) as error:
            result["FailureReason"] = str(error)
            return result

        manager = detect_package_manager(repo_path, package)
        result["PackageManager"] = manager

        build_script = next(
            (
                script for script in
                ("build", "compile", "vscode:prepublish")
                if script in scripts
            ),
            None
        )

        test_script = scripts.get("test", "")

        has_test = (
            isinstance(test_script, str)
            and bool(test_script.strip())
            and "no test specified" not in test_script.lower()
        )

        engines = package.get("engines", {})
        is_extension = isinstance(engines, dict) and bool(engines.get("vscode"))
        has_main = isinstance(package.get("main"), str) and bool(package["main"].strip())
        has_browser = bool(package.get("browser"))
        if is_extension:
            result["ExtensionID"] = f"{package.get('publisher', '')}.{package.get('name', '')}"
        contributes = package.get("contributes", {})
        if (is_extension and not has_main and not has_browser
                and isinstance(contributes, dict) and contributes.get("themes")
                and not build_script and not has_test):
            result["OverallStatus"] = "DeclarativeExtension"
            result["FailureReason"] = "Theme manifest has no executable extension entry point"
            return result
        if not build_script and not has_test and not (is_extension and has_main):
            result["FailureReason"] = "No supported build, test or desktop extension entry point"
            return result

        try:
            # Create a restricted container without host credentials.
            status = docker_command(
                [
                    "run", "-d",
                    "--name", container,
                    "--memory", "3g",
                    "--cpus", "2",
                    "--pids-limit", "256",
                    "--cap-drop", "ALL",
                    "--security-opt", "no-new-privileges",
                    "--network", "bridge",
                    "--mount",
                    f"type=bind,source={repo_path.resolve()},"
                    "target=/source,readonly",
                    "--mount",
                    f"type=bind,source={HARNESS_DIR.resolve()},target=/tmp/comp6710-harness,readonly",
                    DOCKER_IMAGE,
                    "sleep", "infinity",
                ],
                60,
                log,
            )

            if status != "Passed":
                result["OverallStatus"] = "EnvironmentFailure"
                result["FailureReason"] = "Container startup failed"
                return result

            # Copy source into disposable container storage.
            status = docker_command(
                [
                    "exec", container,
                    "bash", "-c",
                    "set -o pipefail; "
                    "tar -C /source "
                    "--exclude=.git "
                    "--exclude=node_modules "
                    "-cf - . | "
                    "tar -C /workspace -xf -"
                ],
                120,
                log,
            )

            if status != "Passed":
                result["OverallStatus"] = "EnvironmentFailure"
                result["FailureReason"] = "Source copy failed"
                return result

            # Install dependencies.
            result["InstallStatus"] = docker_command(
                [
                    "exec", "-w", "/workspace", container,
                    *install_command(manager, repo_path)
                ],
                INSTALL_TIMEOUT,
                log,
            )

            if result["InstallStatus"] != "Passed":
                result["OverallStatus"] = (
                    "Timeout"
                    if result["InstallStatus"] == "Timeout"
                    else "DependencyFailure"
                )
                result["FailureReason"] = (
                    "Dependency installation unsuccessful"
                )
                return result

            # Handle recognized nested dependency installation.
            postinstall = scripts.get("postinstall", "")
            nested_path = repo_path / "packages"

            if (
                manager == "npm"
                and isinstance(postinstall, str)
                and postinstall.strip() == "cd packages && npm install"
                and (nested_path / "package.json").is_file()
                and not nested_path.is_symlink()
                and not (nested_path / "package.json").is_symlink()
            ):
                log.write("\nInstalling nested package dependencies\n")

                nested_status = docker_command(
                    [
                        "exec",
                        "-w", "/workspace/packages",
                        container,
                        "npm", "install",
                        "--ignore-scripts",
                        "--no-audit",
                        "--no-fund"
                    ],
                    INSTALL_TIMEOUT,
                    log,
                )

                if nested_status != "Passed":
                    result["InstallStatus"] = nested_status
                    result["OverallStatus"] = (
                        "Timeout"
                        if nested_status == "Timeout"
                        else "DependencyFailure"
                    )
                    result["FailureReason"] = (
                        "Nested dependency installation unsuccessful"
                    )
                    return result


            # Disable network access before running repository scripts.
            status = docker_command(
                ["network", "disconnect", "bridge", container],
                30,
                log,
            )

            if status != "Passed":
                result["OverallStatus"] = "EnvironmentFailure"
                result["FailureReason"] = (
                    "Could not disable container networking"
                )
                return result

            # Attempt compilation.
            if build_script:
                command = [manager, "run", build_script]
                result["BuildCommand"] = " ".join(command)

                result["BuildStatus"] = docker_command(
                    [
                        "exec", "-w", "/workspace",
                        container, *command
                    ],
                    BUILD_TIMEOUT,
                    log,
                )

                # Retry legacy Webpack/OpenSSL compatibility failures.
                log.flush()

                build_output = log_path.read_text(
                    encoding="utf-8",
                    errors="replace"
                )

                if (
                    result["BuildStatus"] == "Failed"
                    and "ERR_OSSL_EVP_UNSUPPORTED" in build_output
                ):
                    log.write(
                        "\nRetrying build with legacy OpenSSL provider\n"
                    )

                    result["BuildCommand"] = (
                        "NODE_OPTIONS=--openssl-legacy-provider "
                        + " ".join(command)
                    )

                    result["BuildStatus"] = docker_command(
                        [
                            "exec",
                            "-e",
                            "NODE_OPTIONS=--openssl-legacy-provider",
                            "-w", "/workspace",
                            container,
                            *command
                        ],
                        BUILD_TIMEOUT,
                        log,
                    )

                if result["BuildStatus"] != "Passed":
                    result["OverallStatus"] = (
                        "Timeout"
                        if result["BuildStatus"] == "Timeout"
                        else "BuildFailure"
                    )
                    result["FailureReason"] = (
                        "Build command unsuccessful"
                    )
                    return result

            # Activate desktop extensions before running repository tests.
            methods = []
            commands = []
            if is_extension and has_main:
                command = ["bash", "/tmp/comp6710-harness/run_activation.sh"]
                commands.append(" ".join(command))
                result["ActivationStatus"] = docker_command(
                    ["exec", "-w", "/workspace", container, *command],
                    ACTIVATION_TIMEOUT, log,
                )
                if result["ActivationStatus"] == "Passed":
                    methods.append("ExtensionActivation")

            # Do not run further scripts after an outer timeout: docker exec
            # may have left a process running in the container.
            if has_test and result["ActivationStatus"] != "Timeout":
                command = [manager, "run", "test"]
                environment = []
                if "--openssl-legacy-provider" in result["BuildCommand"]:
                    environment = ["-e", "NODE_OPTIONS=--openssl-legacy-provider"]
                commands.append(("NODE_OPTIONS=--openssl-legacy-provider " if environment else "")
                                + " ".join(command))
                result["TestStatus"] = docker_command(
                    ["exec", *environment, "-w", "/workspace", container,
                     "timeout", "170s", "xvfb-run", "-a", *command],
                    TEST_TIMEOUT, log,
                )
                if result["TestStatus"] == "Passed":
                    methods.append("ExistingTests")

            result["RuntimeCommand"] = "; ".join(commands)
            result["VerificationMethod"] = "; ".join(methods)
            statuses = [result["ActivationStatus"], result["TestStatus"]]
            if methods:
                result["RuntimeStatus"] = "Passed"
                result["OverallStatus"] = "Runnable"
                if any(x in statuses for x in ("Failed", "Timeout")):
                    result["FailureReason"] = "Partial verification: see separate runtime checks and log"
            elif "Timeout" in statuses:
                result["RuntimeStatus"] = "Timeout"
                result["OverallStatus"] = "Timeout"
                result["FailureReason"] = "Runtime verification timed out"
            elif "Failed" in statuses:
                result["RuntimeStatus"] = "Failed"
                result["OverallStatus"] = "RuntimeFailure"
                result["FailureReason"] = "Runtime verification unsuccessful; cause requires log review"
            elif result["BuildStatus"] == "Passed":
                result["OverallStatus"] = "BuildSuccessful"
                result["FailureReason"] = "Compilation verified; runtime not verified"

        finally:
            docker_command(
                ["rm", "-f", "-v", container],
                60,
                log,
            )

    return result


def read_csv(path):
    if not path.exists():
        return []

    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def write_csv(path, rows):
    temporary = path.with_suffix(".tmp")

    with temporary.open(
        "w", encoding="utf-8", newline=""
    ) as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    temporary.replace(path)


def generate_reports(results, total):
    runnable = [
        row for row in results
        if row["OverallStatus"] == "Runnable"
    ]

    write_csv(OUTPUT_CSV, results)
    write_csv(RUNNABLE_CSV, runnable)

    counts = Counter(
        row["OverallStatus"] for row in results
    )

    summary = [
        "COMP 6710 - Repository Execution Summary",
        "=" * 45,
        f"Qualifying repositories: {total}",
        f"Repositories processed: {len(results)}",
        f"Repositories remaining: {total - len(results)}",
        "",
    ]

    for status, count in sorted(counts.items()):
        summary.append(f"{status}: {count}")

    summary_text = "\n".join(summary) + "\n"

    (RESULTS_DIR / "execution_summary.txt").write_text(
        summary_text, encoding="utf-8"
    )

    markdown = [
        "# Runnable Repositories",
        "",
        "COMP 6710 - Software Quality Assurance",
        "",
        f"Qualifying repositories: {total}",
        f"Repositories processed: {len(results)}",
        f"Repositories passing runtime checks: {len(runnable)}",
        "",
        "A repository is provisionally classified as runnable "
        "when its existing test command or desktop extension activation succeeds.",
        "This is limited execution evidence, not proof of correctness.",
        "Build success alone is not considered runtime verification.",
        "",
        "| Repository | TypeScript % | Verification Method | Runtime Command |",
        "|---|---:|---|---|",
    ]

    for row in runnable:
        markdown.append(
            f"| {row['RepositoryName']} "
            f"| {row['TypeScriptPercentage']} "
            f"| {row.get('VerificationMethod', '')} "
            f"| `{row['RuntimeCommand']}` |"
        )

    (PROJECT_ROOT / "RUNNABLE.md").write_text(
        "\n".join(markdown) + "\n",
        encoding="utf-8"
    )

    return summary_text


def main():
    parser = argparse.ArgumentParser(
        description="COMP 6710 repository execution validator"
    )

    parser.add_argument("--limit", type=int)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--retry-failed", action="store_true")

    args = parser.parse_args()

    for filename in ("activation_test.js", "run_activation.sh"):
        if not (HARNESS_DIR / filename).is_file():
            parser.error(f"Missing harness file: {filename}")

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    repositories = read_csv(INPUT_CSV)

    if not repositories:
        parser.error("No qualifying repositories found")

    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")

    # Verify that Docker and the testing image are available.
    subprocess.run(
        ["docker", "info"],
        stdout=subprocess.DEVNULL,
        check=True,
    )

    subprocess.run(
        ["docker", "image", "inspect", DOCKER_IMAGE],
        stdout=subprocess.DEVNULL,
        check=True,
    )

    existing = read_csv(OUTPUT_CSV)

    results = {
        row["RepositoryName"]: {field: row.get(field, "") for field in FIELDS}
        for row in existing
    }

    if args.retry_failed:
        pending = [
            row for row in repositories
            if row["RepositoryName"] in results
            and results[row["RepositoryName"]]["OverallStatus"]
            != "Runnable"
        ]
    else:
        pending = [
            row for row in repositories
            if row["RepositoryName"] not in results
        ]

    if args.limit is not None:
        pending = pending[:args.limit]

    print("=" * 65)
    print("COMP 6710 - Automated Repository Execution")
    print("=" * 65)
    print(f"Qualifying repositories: {len(repositories)}")
    print(f"Previously processed: {len(results)}")
    print(f"Scheduled for this run: {len(pending)}")
    print("=" * 65)

    for index, row in enumerate(pending, start=1):
        name = row["RepositoryName"]

        print(
            f"\n[{index}/{len(pending)}] Testing {name}",
            flush=True
        )

        result = verify_repository(row)
        results[name] = result

        # Save progress after every repository.
        generate_reports(
            list(results.values()),
            len(repositories)
        )

        print(
            f"Install: {result['InstallStatus']} | "
            f"Build: {result['BuildStatus']} | "
            f"Runtime: {result['RuntimeStatus']} | "
            f"Activation: {result['ActivationStatus']} | Tests: {result['TestStatus']}"
        )

        print(f"Overall: {result['OverallStatus']}")

        if result["FailureReason"]:
            print(f"Reason: {result['FailureReason']}")

    print(
        generate_reports(
            list(results.values()),
            len(repositories)
        )
    )


if __name__ == "__main__":
    main()
