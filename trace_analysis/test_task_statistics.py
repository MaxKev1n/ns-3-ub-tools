import importlib.util
import gzip
import pathlib
import csv
import tempfile
import unittest


MODULE_PATH = pathlib.Path(__file__).with_name("task_statistics.py")
SPEC = importlib.util.spec_from_file_location("task_statistics", MODULE_PATH)
task_statistics = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(task_statistics)


class FilterRedundantDataTest(unittest.TestCase):
    def test_uses_earliest_first_send_and_latest_last_ack(self):
        packet_data = {
            "403": [
                {"event": "First Packet Sends", "timestamp": "212.970000"},
                {"event": "Last Packet ACKs", "timestamp": "700.000000"},
                {"event": "First Packet Sends", "timestamp": "0.000000"},
                {"event": "Last Packet ACKs", "timestamp": "784.438860"},
            ]
        }

        reduced = task_statistics.filterRedundantData(packet_data)

        self.assertEqual(reduced["403"]["First Packet Sends"], 0.0)
        self.assertEqual(reduced["403"]["Last Packet ACKs"], 784.43886)


class CsvTraceParsingTest(unittest.TestCase):
    def test_accepts_canonical_and_legacy_mem_task_event_casing(self):
        for event in ('MEM Task Starts', 'Mem Task Starts'):
            parsed = task_statistics.extract_task_fields_csv(
                {'time_ps': '1000000', 'event': event, 'task_id': '7'}
            )
            self.assertEqual(parsed['event'], 'Starts')

        for event in ('MEM Task Completes', 'Mem Task Completes'):
            parsed = task_statistics.extract_task_fields_csv(
                {'time_ps': '5000000', 'event': event, 'task_id': '7'}
            )
            self.assertEqual(parsed['event'], 'Completes')

    def test_accepts_legacy_mem_task_prose_events(self):
        parsed = task_statistics.extract_task_fields(
            '[1.000000us] Mem Task Starts, taskId: 7\n'
        )
        self.assertEqual(parsed['event'], 'Starts')

    def test_reads_csv_traces_and_converts_ns_to_us(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            runlog = root / 'runlog'
            runlog.mkdir()
            (runlog / 'TaskTrace_node_0.csv').write_text(
                'time_ps,event,task_id,jetty_num,ta_ssn\n'
                '1000000,WQE Starts,7,2,\n'
                '5000000,WQE Completes,7,2,\n',
                encoding='utf-8',
            )
            (runlog / 'PacketTrace_node_0.csv').write_text(
                'time_ps,event,task_id,transport,src_tpn,dst_tpn,tp_msn,psn,port_id,src_node,dst_node,src_entity,dst_entity,vl,ta_ssn,out_port,payload_bytes,ta_opcode,packet_type,peer_type\n'
                '1500000,First Packet Sends,7,TP,,,,,,,,,,,,,,,\n'
                '6000000,Last Packet ACKs,7,TP,,,,,,,,,,,,,,,\n',
                encoding='utf-8',
            )
            traffic = root / 'traffic.csv'
            traffic.write_text('taskId,dataSize(Byte)\n7,1000\n', encoding='utf-8')
            output = root / 'task_statistics.csv'

            task_statistics.process_files_to_csv(str(runlog), str(traffic), str(output))

            with output.open(newline='') as output_file:
                row = next(csv.DictReader(output_file))
            self.assertEqual(row['taskStartTime(us)'], '1.0')
            self.assertEqual(row['taskCompletesTime(us)'], '5.0')
            self.assertEqual(row['firstPacketSends(us)'], '1.5')
            self.assertEqual(row['lastPacketACKs(us)'], '6.0')
            self.assertEqual(row['taskThroughput(Gbps)'], '2.0')

    def test_keeps_legacy_tr_parsing(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            runlog = root / 'runlog'
            runlog.mkdir()
            (runlog / 'TaskTrace_node_0.tr').write_text(
                '[1.000000us] WQE Starts, jettyNum: 2 taskId: 7\n'
                '[5.000000us] WQE Completes, jettyNum: 2 taskId: 7\n',
                encoding='utf-8',
            )
            (runlog / 'PacketTrace_node_0.tr').write_text(
                '[1.500000us] First Packet Sends, taskId: 7 transport: TP\n'
                '[6.000000us] Last Packet ACKs, taskId: 7 transport: TP\n',
                encoding='utf-8',
            )
            traffic = root / 'traffic.csv'
            traffic.write_text('taskId,dataSize(Byte)\n7,1000\n', encoding='utf-8')
            output = root / 'task_statistics.csv'

            task_statistics.process_files_to_csv(str(runlog), str(traffic), str(output))

            with output.open(newline='') as output_file:
                row = next(csv.DictReader(output_file))
            self.assertEqual(row['taskStartTime(us)'], '1.0')
            self.assertEqual(row['lastPacketACKs(us)'], '6.0')

    def test_prefers_csv_when_legacy_trace_has_same_basename(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            runlog = root / 'runlog'
            runlog.mkdir()
            (runlog / 'TaskTrace_node_0.csv').write_text(
                'time_ps,event,task_id,jetty_num,ta_ssn\n'
                '1000000,WQE Starts,7,2,\n'
                '5000000,WQE Completes,7,2,\n',
                encoding='utf-8',
            )
            (runlog / 'TaskTrace_node_0.tr').write_text(
                '[10.000000us] WQE Starts, jettyNum: 2 taskId: 7\n'
                '[50.000000us] WQE Completes, jettyNum: 2 taskId: 7\n',
                encoding='utf-8',
            )
            traffic = root / 'traffic.csv'
            traffic.write_text('taskId,dataSize(Byte)\n7,1000\n', encoding='utf-8')
            output = root / 'task_statistics.csv'

            task_statistics.process_files_to_csv(str(runlog), str(traffic), str(output))

            with output.open(newline='') as output_file:
                row = next(csv.DictReader(output_file))
            self.assertEqual(row['taskStartTime(us)'], '1.0')
            self.assertEqual(row['taskCompletesTime(us)'], '5.0')

    def test_reads_compressed_csv_and_prefers_it_over_compressed_legacy_trace(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            runlog = root / 'runlog'
            runlog.mkdir()
            with gzip.open(runlog / 'TaskTrace_node_0.csv.gz', 'wt', newline='') as trace:
                trace.write(
                    'time_ps,event,task_id,jetty_num,ta_ssn\n'
                    '1000000,WQE Starts,7,2,\n'
                    '5000000,WQE Completes,7,2,\n'
                )
            with gzip.open(runlog / 'TaskTrace_node_0.tr.gz', 'wt', newline='') as trace:
                trace.write(
                    '[10.000000us] WQE Starts, jettyNum: 2 taskId: 7\n'
                    '[50.000000us] WQE Completes, jettyNum: 2 taskId: 7\n'
                )
            traffic = root / 'traffic.csv'
            traffic.write_text('taskId,dataSize(Byte)\n7,1000\n', encoding='utf-8')
            output = root / 'task_statistics.csv'

            task_statistics.process_files_to_csv(str(runlog), str(traffic), str(output))

            with output.open(newline='') as output_file:
                row = next(csv.DictReader(output_file))
            self.assertEqual(row['taskStartTime(us)'], '1.0')
            self.assertEqual(row['taskCompletesTime(us)'], '5.0')


if __name__ == "__main__":
    unittest.main()
