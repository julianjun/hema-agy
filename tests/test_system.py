import subprocess
from unittest.mock import patch

from lab.system import render_resources, system_status
from tests._util import ProjectCase


class SystemTest(ProjectCase):
    def test_usage_and_mapping(self):
        gpu = "0, RTX 3090, 11, 24576, 24565, 0, 34\n1, RTX 3090, 30, 24576, 24546, 14, 40\n"
        gpu += "2, RTX 3090, 2048, 24576, 22528, 1, 30\n3, RTX 3090, 12, 24576, 24564, 15, 36\n"
        gpu += "bad row\n4, Other, 1, 512, 511, N/A, N/A\n"
        records = [dict(round="R001", exp="E1", run="test", status="running", cuda="0, 2"),
                   dict(round="R001", exp="E2", run="cpu", status="running", cuda=""),
                   dict(round="R001", exp="E3", run="old", status="finished", cuda="1")]
        with patch("lab.system.subprocess.run") as smi, patch("lab.system.runs.list_runs", return_value=records), \
             patch("lab.system.os.getloadavg", return_value=(4, 3, 2)), patch("lab.system.os.cpu_count", return_value=8), \
             patch("lab.system.read_text", return_value="MemTotal: 4194304 kB\nMemAvailable: 1048576 kB"):
            smi.return_value.stdout = gpu
            s = system_status(self.p)
        self.assertEqual(smi.call_args.kwargs["timeout"], 3)
        self.assertEqual([g["idle"] for g in s["gpus"]], [False, True, False, False, False])
        self.assertEqual(len(s["active_runs"]), 2)
        self.assertEqual(s["gpus"][2]["active_runs"], s["active_runs"][:1])
        self.assertEqual(s["memory"]["used_pct"], 75)
        self.assertEqual(s["cpu"]["util_est_pct"], 50)
        self.assertIn("GPU 未指定", render_resources(s))

    def test_unavailable(self):
        with patch("lab.system.subprocess.run", side_effect=subprocess.TimeoutExpired("nvidia-smi", 3)), \
             patch("lab.system.os.getloadavg", side_effect=OSError), patch("lab.system.read_text", return_value=""):
            s = system_status(self.p)
        self.assertEqual(s["gpus"], [])
        self.assertIsNone(s["memory"]["used_pct"])
        self.assertIn("GPU 信息不可用", render_resources(s))
