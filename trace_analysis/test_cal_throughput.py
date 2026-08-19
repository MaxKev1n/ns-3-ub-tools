import csv
import gzip
import importlib.util
import pathlib
import tempfile
import unittest


MODULE_PATH = pathlib.Path(__file__).with_name('cal_throughput.py')
SPEC = importlib.util.spec_from_file_location('cal_throughput', MODULE_PATH)
cal_throughput = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(cal_throughput)


class CsvPortTraceParsingTest(unittest.TestCase):
    def test_reads_csv_port_trace(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            trace = root / 'PortTrace_node_0_port_1.csv'
            trace.write_text(
                'time_ps,event,port_id,packet_size_bytes\n'
                '1000000,Port Rx,1,100\n'
                '2000000,Port Rx,1,200\n'
                '1000000,Port Tx,1,100\n'
                '2000000,Port Tx,1,200\n',
                encoding='utf-8',
            )
            output = root / 'throughput.csv'

            cal_throughput.process_files(str(root), str(output))

            with output.open(newline='') as output_file:
                rows = list(csv.DictReader(output_file))
            self.assertEqual([row['type'] for row in rows], ['Rx', 'Tx'])
            self.assertEqual(rows[0]['TotalBytes'], '200')
            self.assertEqual(rows[0]['throughput(Gbps)'], '1.6')
            self.assertEqual(rows[1]['TotalBytes'], '100')
            self.assertEqual(rows[1]['throughput(Gbps)'], '0.8')

    def test_prefers_csv_when_legacy_trace_has_same_basename(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            (root / 'PortTrace_node_0_port_1.csv').write_text(
                'time_ps,event,port_id,packet_size_bytes\n'
                '1000000,Port Rx,1,100\n'
                '2000000,Port Rx,1,200\n',
                encoding='utf-8',
            )
            (root / 'PortTrace_node_0_port_1.tr').write_text(
                '[1us] Port Rx, port ID: 1 PacketSize: 900\n'
                '[2us] Port Rx, port ID: 1 PacketSize: 900\n',
                encoding='utf-8',
            )
            output = root / 'throughput.csv'

            cal_throughput.process_files(str(root), str(output))

            with output.open(newline='') as output_file:
                rows = list(csv.DictReader(output_file))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['TotalBytes'], '200')

    def test_reads_compressed_csv_when_plain_traces_are_absent(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            with gzip.open(root / 'PortTrace_node_0_port_1.csv.gz', 'wt', newline='') as trace:
                trace.write(
                    'time_ps,event,port_id,packet_size_bytes\n'
                    '1000000,Port Rx,1,100\n'
                    '2000000,Port Rx,1,200\n'
                )
            with gzip.open(root / 'PortTrace_node_0_port_1.tr.gz', 'wt', newline='') as trace:
                trace.write(
                    '[1us] Port Rx, port ID: 1 PacketSize: 900\n'
                    '[2us] Port Rx, port ID: 1 PacketSize: 900\n'
                )
            output = root / 'throughput.csv'

            cal_throughput.process_files(str(root), str(output))

            with output.open(newline='') as output_file:
                rows = list(csv.DictReader(output_file))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['TotalBytes'], '200')


if __name__ == '__main__':
    unittest.main()
