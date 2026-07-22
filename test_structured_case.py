import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent))

from net_sim_builder import NetworkSimulationGraph
from prepare_structured_case import main as prepare_main
from structured_case import (
    compile_structured_routes,
    export_structured_config,
    prepare_structured_case,
    serialize_structured_config,
    write_structured_config,
)
from test_topology_recognition import build_dimension_fullmesh


class StructuredCaseTest(unittest.TestCase):
    def test_compiles_without_writing_intermediate_files(self):
        with tempfile.TemporaryDirectory() as directory:
            graph = build_dimension_fullmesh(rows=2, columns=2)
            graph.output_dir = str(Path(directory) / "unused-output")

            result = compile_structured_routes(
                graph,
                use_cache=False,
            )

            self.assertEqual(result.config.mode, "rule")
            self.assertFalse(Path(graph.output_dir).exists())

    def test_reuses_content_addressed_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            graph = build_dimension_fullmesh(rows=2, columns=2)

            first = compile_structured_routes(graph, cache_dir=directory)
            second = compile_structured_routes(graph, cache_dir=directory)

            self.assertFalse(first.cache_hit)
            self.assertTrue(second.cache_hit)
            self.assertEqual(first.cache_key, second.cache_key)
            self.assertEqual(first.config, second.config)
            self.assertEqual(len(list(Path(directory).glob("*.json"))), 1)

    def test_cache_key_is_stable_after_networkx_dispatch_compiles(self):
        with tempfile.TemporaryDirectory() as directory:
            first = compile_structured_routes(
                build_dimension_fullmesh(rows=2, columns=2),
                cache_dir=directory,
            )
            second = compile_structured_routes(
                build_dimension_fullmesh(rows=2, columns=2),
                cache_dir=directory,
            )

            self.assertFalse(first.cache_hit)
            self.assertTrue(second.cache_hit)
            self.assertEqual(first.cache_key, second.cache_key)

    def test_serializes_counted_internal_protocol(self):
        graph = build_dimension_fullmesh(rows=2, columns=2)
        result = compile_structured_routes(graph, use_cache=False)

        payload = serialize_structured_config(graph, result.config)

        self.assertTrue(payload.startswith("NS3_UB_STRUCTURED 3\nNODES 4\n"))
        self.assertIn("\nLINKS 4\n", payload)
        self.assertIn("\nTABLE 0\n", payload)
        self.assertIn("\nPORT_GROUPS ", payload)
        self.assertIn("\nRULE_RANGES ", payload)
        self.assertIn("\nTOPOLOGY_RULES 1\n", payload)
        self.assertIn("dimension 2 2 2 2 fullMesh fullMesh 4\n", payload)
        self.assertTrue(payload.endswith("END\n"))

    def test_stream_writer_matches_string_serializer(self):
        graph = build_dimension_fullmesh(rows=2, columns=2)
        result = compile_structured_routes(graph, use_cache=False)
        with tempfile.TemporaryFile(mode="w+", encoding="utf-8") as output:
            write_structured_config(graph, result.config, output)
            output.seek(0)
            self.assertEqual(
                output.read(),
                serialize_structured_config(graph, result.config),
            )

    def test_prepares_reusable_case_without_running_simulator(self):
        with tempfile.TemporaryDirectory() as directory:
            case_path = Path(directory) / "case"
            case_path.mkdir()
            sentinel = case_path / "traffic.csv"
            sentinel.write_text("existing workload\n", encoding="utf-8")

            prepared = prepare_structured_case(
                build_dimension_fullmesh(rows=2, columns=2),
                case_path,
                use_cache=False,
            )

            self.assertEqual(prepared.case_path, case_path.resolve())
            self.assertTrue(prepared.topology_path.is_file())
            self.assertTrue(prepared.summary_path.is_file())
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "existing workload\n")
            self.assertTrue(
                prepared.topology_path.read_text(encoding="utf-8").endswith("END\n")
            )
            summary = json.loads(
                prepared.summary_path.read_text(encoding="utf-8")
            )
            self.assertEqual(summary["protocolVersion"], 3)
            self.assertEqual(summary["compilerVersion"], 6)

    def test_prepare_cli_accepts_python_builder(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            builder = root / "topology_builder.py"
            builder.write_text(
                """\
from net_sim_builder import NetworkSimulationGraph


def build_topology():
    graph = NetworkSimulationGraph()
    graph.add_netisim_host(0, allocation_delay=\"1ns\", forward_delay=\"0ns\")
    graph.add_netisim_host(1, allocation_delay=\"1ns\", forward_delay=\"0ns\")
    graph.add_netisim_edge(0, 1)
    graph.build_graph_config()
    return graph
""",
                encoding="utf-8",
            )
            case_path = root / "python-case"

            with contextlib.redirect_stdout(io.StringIO()):
                status = prepare_main([
                    f"{builder}:build_topology",
                    "--case-path",
                    str(case_path),
                    "--no-cache",
                ])

            self.assertEqual(status, 0)
            self.assertTrue((case_path / "structured_topology.txt").is_file())
            self.assertTrue((case_path / "structured_summary.json").is_file())

    def test_prepare_cli_accepts_yaml_topology(self):
        import yaml

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            topology_path = root / "topology.yaml"
            topology_path.write_text(
                yaml.safe_dump({
                    "version": 1,
                    "defaults": {
                        "node": {"allocationDelay": "1ns", "forwardDelay": "0ns"},
                        "link": {"bandwidth": "400Gbps", "delay": "20ns"},
                    },
                    "nodeGroups": [
                        {"name": "device", "type": "device", "count": 2},
                    ],
                    "groupConnections": [{
                        "pattern": "fullMesh",
                        "endpoints": [{"group": "device"}],
                    }],
                }),
                encoding="utf-8",
            )
            case_path = root / "yaml-case"

            with contextlib.redirect_stdout(io.StringIO()):
                status = prepare_main([
                    str(topology_path),
                    "--case-path",
                    str(case_path),
                    "--no-cache",
                ])

            self.assertEqual(status, 0)
            self.assertTrue((case_path / "structured_topology.txt").is_file())
            self.assertTrue((case_path / "structured_summary.json").is_file())

    def test_diagnostic_export_is_a_snapshot_of_compiled_config(self):
        with tempfile.TemporaryDirectory() as directory:
            graph = build_dimension_fullmesh(rows=2, columns=2)
            result = compile_structured_routes(graph, use_cache=False)

            export_structured_config(graph, result, directory)

            output = Path(directory)
            self.assertEqual(
                {path.name for path in output.iterdir()},
                {
                    "node.csv",
                    "topology.csv",
                    "routing_table.csv",
                    "routing_port_groups.csv",
                    "routing_rules.csv",
                    "routing_rule_ranges.csv",
                    "routing_topology_rules.csv",
                    "structured_summary.json",
                },
            )
            self.assertEqual(
                len((output / "routing_rules.csv").read_text().splitlines()) - 1,
                len(result.config.routing_rules),
            )
            self.assertEqual(
                len((output / "routing_topology_rules.csv").read_text().splitlines()) - 1,
                sum(len(rule.nodes) for rule in result.config.topology_rules),
            )

    def test_node_delay_fields_are_independent(self):
        graph = NetworkSimulationGraph()
        graph.add_netisim_host(0, allocation_delay="3ns", forward_delay="7ns")
        graph.add_netisim_host(1, allocation_delay="5ns", forward_delay="11ns")
        graph.add_netisim_edge(0, 1)
        graph.build_graph_config()

        topology = graph.get_physical_topology()
        self.assertEqual(topology.nodes[0].allocation_delay, "3ns")
        self.assertEqual(topology.nodes[0].forward_delay, "7ns")

    def test_custom_path_finder_keeps_the_baseline_verification_path(self):
        calls = []

        def custom_paths(graph, source, destination):
            calls.append((source, destination))
            return nx.all_shortest_paths(graph, source, destination)

        result = compile_structured_routes(
            build_dimension_fullmesh(rows=2, columns=2),
            path_finding_algo=custom_paths,
            use_cache=False,
        )

        self.assertTrue(calls)
        self.assertEqual(result.config.mode, "rule")


if __name__ == "__main__":
    unittest.main()
