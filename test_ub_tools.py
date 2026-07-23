import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from traffic_maker.v2 import TrafficRequest, write_traffic


REPO_ROOT = Path(__file__).resolve().parent
CLI = REPO_ROOT / "ub_tools.py"


class UbToolsCliTest(unittest.TestCase):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(CLI), *args],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_allreduce_ring_writes_expected_two_rank_schedule(self):
        with tempfile.TemporaryDirectory() as directory:
            output_dir = Path(directory) / "case"
            result = self.run_cli(
                "traffic",
                "allreduce",
                "--host-count",
                "2",
                "--data-size",
                "4B",
                "--algorithm",
                "ring",
                "--output-dir",
                str(output_dir),
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            with (output_dir / "traffic.csv").open(newline="", encoding="utf-8") as traffic_file:
                rows = list(csv.reader(traffic_file))

            self.assertEqual(
                rows,
                [
                    [
                        "taskId",
                        "sourceNodeId",
                        "destNodeId",
                        "dataSize(Byte)",
                        "opType",
                        "priority",
                        "delay",
                        "phaseId",
                        "dependOnPhases",
                    ],
                    ["0", "0", "1", "0", "URMA_WRITE", "7", "0ns", "0", ""],
                    ["1", "1", "0", "4", "URMA_WRITE", "7", "0ns", "0", ""],
                    ["2", "0", "1", "4", "URMA_WRITE", "7", "0ns", "1", "0"],
                    ["3", "1", "0", "0", "URMA_WRITE", "7", "0ns", "1", "0"],
                ],
            )

    def test_allreduce_rejects_an_incomplete_contiguous_group_with_repair_advice(self):
        with tempfile.TemporaryDirectory() as directory:
            output_dir = Path(directory) / "case"
            result = self.run_cli(
                "traffic",
                "allreduce",
                "--host-count",
                "5",
                "--group-size",
                "2",
                "--data-size",
                "1KB",
                "--algorithm",
                "ring",
                "--output-dir",
                str(output_dir),
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("host-count must be divisible by group-size", result.stderr)
            self.assertIn("choose a group-size that divides 5", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertFalse((output_dir / "traffic.csv").exists())

    def test_direct_request_rejects_non_positive_counts_and_data_size_before_writing(self):
        for field in ("host_count", "group_size", "data_size"):
            for invalid_value in (0, -1):
                with self.subTest(
                    field=field, value=invalid_value
                ), tempfile.TemporaryDirectory() as directory:
                    output_dir = Path(directory) / "case"
                    request_values = {
                        "collective": "allreduce",
                        "host_count": 2,
                        "group_size": 2,
                        "data_size": 1024,
                        "algorithm": "ring",
                        "output_dir": output_dir,
                    }
                    request_values[field] = invalid_value

                    message = f"{field.replace('_', '-')} must be positive"
                    with self.assertRaisesRegex(ValueError, message):
                        write_traffic(TrafficRequest(**request_values))

                    self.assertFalse((output_dir / "traffic.csv").exists())

    def test_cli_rejects_non_positive_counts_and_data_size_without_a_traceback_or_csv(self):
        option_names = {
            "host-count": "--host-count",
            "group-size": "--group-size",
            "data-size": "--data-size",
        }
        for field, option in option_names.items():
            for invalid_value in ("0", "-1"):
                with self.subTest(
                    field=field, value=invalid_value
                ), tempfile.TemporaryDirectory() as directory:
                    output_dir = Path(directory) / "case"
                    arguments = [
                        "traffic",
                        "allreduce",
                        "--host-count",
                        "2",
                        "--group-size",
                        "2",
                        "--data-size",
                        "1KB",
                        "--algorithm",
                        "ring",
                        "--output-dir",
                        str(output_dir),
                    ]
                    option_index = arguments.index(option)
                    arguments[option_index + 1] = invalid_value

                    result = self.run_cli(*arguments)

                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(field, result.stderr)
                    self.assertIn("positive", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertFalse((output_dir / "traffic.csv").exists())

    def test_direct_request_rejects_a_non_contiguous_group_layout_before_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            output_dir = Path(directory) / "case"
            request = TrafficRequest(
                collective="allreduce",
                host_count=4,
                group_size=2,
                data_size=1024,
                algorithm="ring",
                group_layout="interleaved",
                output_dir=output_dir,
            )

            with self.assertRaisesRegex(ValueError, "group-layout must be contiguous"):
                write_traffic(request)

            self.assertFalse((output_dir / "traffic.csv").exists())

    def test_allreduce_rejects_an_unknown_data_size_unit_with_repair_advice(self):
        with tempfile.TemporaryDirectory() as directory:
            output_dir = Path(directory) / "case"
            result = self.run_cli(
                "traffic",
                "allreduce",
                "--host-count",
                "2",
                "--data-size",
                "1KiB",
                "--algorithm",
                "ring",
                "--output-dir",
                str(output_dir),
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("data-size must be a positive integer", result.stderr)
            self.assertIn("for example 1024B, 1KB, 1MB, or 1GB", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertFalse((output_dir / "traffic.csv").exists())

    def test_allreduce_rejects_a_phase_delay_without_a_time_unit(self):
        with tempfile.TemporaryDirectory() as directory:
            output_dir = Path(directory) / "case"
            result = self.run_cli(
                "traffic",
                "allreduce",
                "--host-count",
                "2",
                "--data-size",
                "1KB",
                "--algorithm",
                "ring",
                "--phase-delay",
                "10",
                "--output-dir",
                str(output_dir),
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("phase-delay must include a time unit", result.stderr)
            self.assertIn("for example 0ns, 5us, or 1ms", result.stderr)
            self.assertFalse((output_dir / "traffic.csv").exists())

    def test_allreduce_maps_contiguous_groups_to_independent_phase_chains(self):
        with tempfile.TemporaryDirectory() as directory:
            output_dir = Path(directory) / "case"
            result = self.run_cli(
                "traffic",
                "allreduce",
                "--host-count",
                "4",
                "--group-size",
                "2",
                "--data-size",
                "1KB",
                "--algorithm",
                "ring",
                "--group-layout",
                "contiguous",
                "--phase-delay",
                "5us",
                "--output-dir",
                str(output_dir),
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            with (output_dir / "traffic.csv").open(newline="", encoding="utf-8") as traffic_file:
                rows = list(csv.DictReader(traffic_file))

            self.assertEqual(
                [
                    (
                        row["sourceNodeId"],
                        row["destNodeId"],
                        row["dataSize(Byte)"],
                        row["delay"],
                        row["phaseId"],
                        row["dependOnPhases"],
                    )
                    for row in rows
                ],
                [
                    ("0", "1", "512", "0ns", "0", ""),
                    ("1", "0", "512", "0ns", "0", ""),
                    ("0", "1", "512", "5us", "1", "0"),
                    ("1", "0", "512", "5us", "1", "0"),
                    ("2", "3", "512", "0ns", "2", ""),
                    ("3", "2", "512", "0ns", "2", ""),
                    ("2", "3", "512", "5us", "3", "2"),
                    ("3", "2", "512", "5us", "3", "2"),
                ],
            )

    def test_version_and_each_available_help_level_are_discoverable(self):
        version = self.run_cli("--version")
        top_help = self.run_cli("--help")
        traffic_help = self.run_cli("traffic", "--help")
        allreduce_help = self.run_cli("traffic", "allreduce", "--help")

        self.assertEqual(version.returncode, 0, version.stderr)
        self.assertIn("interface v2", version.stdout)
        self.assertIn("tools 2.0.0", version.stdout)
        for result in (top_help, traffic_help, allreduce_help):
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Example:", result.stdout)
        self.assertIn("traffic", top_help.stdout)
        self.assertIn("allreduce", traffic_help.stdout)
        self.assertIn("--group-size", allreduce_help.stdout)
        self.assertIn("default: host-count", allreduce_help.stdout)
        self.assertIn("ring", allreduce_help.stdout)

    def test_missing_commands_show_complete_help_for_the_current_level(self):
        missing_top_command = self.run_cli()
        missing_traffic_command = self.run_cli("traffic")

        self.assertNotEqual(missing_top_command.returncode, 0)
        self.assertIn("Prepare ns-3-ub input artifacts", missing_top_command.stderr)
        self.assertIn("traffic", missing_top_command.stderr)
        self.assertIn("options:", missing_top_command.stderr)
        self.assertIn("Example:", missing_top_command.stderr)

        self.assertNotEqual(missing_traffic_command.returncode, 0)
        self.assertIn("Generate traffic.csv from a collective schedule", missing_traffic_command.stderr)
        self.assertIn("allreduce", missing_traffic_command.stderr)
        self.assertIn("options:", missing_traffic_command.stderr)
        self.assertIn("Example:", missing_traffic_command.stderr)

    def test_allreduce_does_not_overwrite_an_existing_traffic_file(self):
        with tempfile.TemporaryDirectory() as directory:
            output_dir = Path(directory) / "case"
            output_dir.mkdir()
            traffic_path = output_dir / "traffic.csv"
            traffic_path.write_text("owned by another tool\n", encoding="utf-8")

            result = self.run_cli(
                "traffic",
                "allreduce",
                "--host-count",
                "2",
                "--data-size",
                "1KB",
                "--algorithm",
                "ring",
                "--output-dir",
                str(output_dir),
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("traffic.csv already exists", result.stderr)
            self.assertIn("choose an empty output-dir", result.stderr)
            self.assertEqual(traffic_path.read_text(encoding="utf-8"), "owned by another tool\n")


if __name__ == "__main__":
    unittest.main()
