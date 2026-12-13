"""Offline, mocked safety checks for the GA10x core parity harness.

No GPU, CUDA, NVML, sysfs or driver access is required.  Every external effect
is patched, so these tests pin the bounded-phase, identity-gate, fail-fast and
truthful-PASS contract without touching hardware.
"""

import contextlib
import ctypes
import importlib.util
import io
import os
import pathlib
import subprocess
import sys
import types
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools" / "vm" / "ga10x_core_parity.py"

BDF = "0000:02:00.0"
UUID = "GPU-12345678-1234-1234-1234-123456789abc"

CHECK_NAMES = (
    "check_nvml_pcie",
    "check_nvml_memory",
    "check_nvml_clocks_pstate_util",
    "check_nvml_thermal",
    "check_nvml_power",
    "check_device_traits",
    "check_vec_add",
    "check_fp64_int32_shfl",
    "check_streams_pinned",
    "check_async_alloc",
    "check_managed",
    "check_graph",
    "check_vmm",
    "check_ipc",
    "check_hwmon",
    "check_proc",
    "check_rc_fault_and_recovery",
)


def load(name="ga10x_core_parity_harness"):
    spec = importlib.util.spec_from_file_location(name, SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PARITY = load()


class FakeGpu:
    instances = []

    def __init__(self, bdf=None, gpu_uuid=None):
        self.bdf, self.uuid = bdf, gpu_uuid
        self.name = "NVIDIA RTX A400"
        self.sm = (8, 6)
        self.sm_count = 6
        self.closed = False
        FakeGpu.instances.append(self)

    def close(self):
        self.closed = True


class FakeNvml:
    instances = []

    def __init__(self, bdf=None):
        self.bdf = bdf
        FakeNvml.instances.append(self)


def fake_identity(nv, st, bdf, gpu_uuid, expect_device=None, expect_subsystem=None):
    st.update(busid=bdf, nvml_name="NVIDIA RTX A400")
    return "nvml identity ok"


def run_main(argv, overrides=None):
    mocks = {name: mock.Mock(return_value="ok") for name in CHECK_NAMES}
    mocks["check_source_identity"] = mock.Mock(return_value="source identity ok")
    mocks["check_nvml_identity"] = mock.Mock(side_effect=fake_identity)
    patches = dict(mocks)
    patches.update({"Nvml": FakeNvml, "Gpu": FakeGpu})
    patches.update(overrides or {})
    FakeGpu.instances, FakeNvml.instances = [], []
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.multiple(PARITY, **patches), \
            mock.patch.object(sys, "argv", [str(SCRIPT)] + argv), \
            contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            rc = PARITY.main()
        except SystemExit as exc:
            rc = exc.code
    return types.SimpleNamespace(rc=rc, out=out.getvalue(), err=err.getvalue(), mocks=mocks)


class ImportIsInert(unittest.TestCase):
    def test_import_and_help_never_open_gpu_libraries(self):
        with mock.patch.object(
                ctypes, "CDLL",
                side_effect=AssertionError("GPU library was loaded")):
            fresh = load("ga10x_core_parity_inert")
            out = io.StringIO()
            with mock.patch.object(sys, "argv", [str(SCRIPT), "--help"]), \
                    contextlib.redirect_stdout(out), \
                    self.assertRaises(SystemExit) as caught:
                fresh.main()
        self.assertEqual(caught.exception.code, 0)
        self.assertIn("--phase", out.getvalue())
        self.assertIn("--allow-xid31", out.getvalue())


class PhaseSelection(unittest.TestCase):
    def test_default_runs_only_the_identity_gate(self):
        res = run_main(["--bdf", BDF, "--uuid", UUID])
        self.assertEqual(res.rc, 0, res.out)
        self.assertIn("identity_source", res.out)
        self.assertIn("identity_nvml", res.out)
        self.assertEqual(FakeGpu.instances, [])
        self.assertNotIn("rc_xid31", res.out)
        self.assertNotIn("cuda_vec_add", res.out)
        self.assertIn("GA10X_CORE_PARITY_SUBSET_PASS phases=identity", res.out)
        self.assertNotIn("GA10X_CORE_PARITY_PASS\n", res.out)

    def test_selected_phase_limits_work(self):
        res = run_main(["--bdf", BDF, "--uuid", UUID, "--phase", "hwmon"])
        self.assertEqual(res.rc, 0, res.out)
        res.mocks["check_hwmon"].assert_called_once()
        res.mocks["check_vec_add"].assert_not_called()
        res.mocks["check_ipc"].assert_not_called()
        res.mocks["check_rc_fault_and_recovery"].assert_not_called()
        self.assertEqual(FakeGpu.instances, [])

    def test_normalize_phases_defaults_to_identity_and_orders_fault_last(self):
        self.assertEqual(PARITY.normalize_phases(None), ["identity"])
        self.assertEqual(PARITY.normalize_phases(["fault", "cuda"]), ["cuda", "fault"])
        all_phases = PARITY.normalize_phases(["all"])
        self.assertIn("cuda", all_phases)
        self.assertEqual(all_phases[-1], "fault")


class FailFast(unittest.TestCase):
    def test_identity_mismatch_stops_before_cuda_and_later_phases(self):
        res = run_main(
            ["--bdf", BDF, "--uuid", UUID, "--phase", "all", "--allow-xid31"],
            {"check_nvml_identity": mock.Mock(side_effect=RuntimeError("uuid mismatch"))})
        self.assertEqual(res.rc, 1)
        self.assertIn("GA10X_CORE_PARITY_FAIL", res.out)
        self.assertEqual(FakeGpu.instances, [])
        res.mocks["check_hwmon"].assert_not_called()
        res.mocks["check_rc_fault_and_recovery"].assert_not_called()

    def test_child_timeout_stops_remaining_checks_without_reopening(self):
        res = run_main(
            ["--bdf", BDF, "--uuid", UUID, "--phase", "cuda"],
            {"check_vec_add": mock.Mock(side_effect=subprocess.TimeoutExpired("vec-add", 5))})
        self.assertEqual(res.rc, 1)
        res.mocks["check_fp64_int32_shfl"].assert_not_called()
        res.mocks["check_graph"].assert_not_called()
        self.assertEqual(len(FakeGpu.instances), 1)
        self.assertFalse(FakeGpu.instances[0].closed)
        self.assertIn("CLEANUP deferred", res.out)
        self.assertIn("no reset/unbind/reopen", res.out)

    def test_fault_requires_explicit_opt_in(self):
        for argv in (["--phase", "all"], ["--phase", "fault"]):
            res = run_main(["--bdf", BDF, "--uuid", UUID] + argv)
            self.assertEqual(res.rc, 2)
            self.assertIn("--allow-xid31", res.err)
            self.assertEqual(FakeGpu.instances, [])

    def test_phase_validation_rejects_child_and_pm_without_opt_in(self):
        res = run_main(["--child", "vec-add"])
        self.assertEqual(res.rc, 2)
        self.assertIn("--bdf and --uuid", res.err)

        res = run_main(["--bdf", BDF, "--uuid", UUID, "--child", "rc-fault"])
        self.assertEqual(res.rc, 2)
        self.assertIn("--allow-xid31", res.err)

        res = run_main(["--bdf", BDF, "--uuid", UUID, "--phase", "pm"])
        self.assertEqual(res.rc, 2)
        self.assertIn("--test-pm-suspend", res.err)


class TruthfulPass(unittest.TestCase):
    def test_partial_scope_never_prints_the_full_pass_token(self):
        res = run_main([
            "--bdf", BDF, "--uuid", UUID,
            "--phase", "identity", "--phase", "nvml", "--phase", "cuda",
            "--phase", "ipc", "--phase", "hwmon", "--phase", "proc",
        ])
        self.assertEqual(res.rc, 0, res.out)
        self.assertIn("GA10X_CORE_PARITY_SUBSET_PASS phases=", res.out)
        self.assertNotIn("GA10X_CORE_PARITY_PASS", res.out)

    def test_full_scope_runs_fault_last_and_then_prints_pass(self):
        res = run_main([
            "--bdf", BDF, "--uuid", UUID, "--phase", "all", "--allow-xid31",
        ])
        self.assertEqual(res.rc, 0, res.out)
        out = res.out
        self.assertIn("GA10X_CORE_PARITY_PASS", out)
        self.assertGreater(out.index("rc_xid31_illegal_address_recovery"),
                           out.index("hwmon_nvdriver"))
        self.assertGreater(out.index("rc_xid31_illegal_address_recovery"),
                           out.index("proc_driver_nvidia"))
        res.mocks["check_rc_fault_and_recovery"].assert_called_once()
        self.assertTrue(FakeGpu.instances[0].closed)


class ChildInvocation(unittest.TestCase):
    def test_extra_args_carry_identity_and_only_fault_gets_xid31(self):
        old = PARITY.ACTIVE_BDF, PARITY.ACTIVE_UUID, PARITY.ACTIVE_ALLOW_XID31
        try:
            PARITY.ACTIVE_BDF, PARITY.ACTIVE_UUID, PARITY.ACTIVE_ALLOW_XID31 = BDF, UUID, True
            self.assertEqual(PARITY._child_extra_args(["vec-add"]),
                             ["--bdf", BDF, "--uuid", UUID])
            self.assertEqual(PARITY._child_extra_args(["rc-fault"]),
                             ["--bdf", BDF, "--uuid", UUID, "--allow-xid31"])
        finally:
            PARITY.ACTIVE_BDF, PARITY.ACTIVE_UUID, PARITY.ACTIVE_ALLOW_XID31 = old


class SourceIdentity(unittest.TestCase):
    def setUp(self):
        self.pci = os.path.join("fake-sysfs-pci", BDF)
        self.proc = os.path.join("fake-proc-gpus", BDF)
        self.files = {
            os.path.join(self.pci, "vendor"): "0x10de",
            os.path.join(self.pci, "device"): "0x25b2",
            os.path.join(self.pci, "subsystem_vendor"): "0x10de",
            os.path.join(self.pci, "subsystem_device"): "0x1879",
            os.path.join(self.proc, "information"): (
                f"Model: \t\t NVIDIA RTX A400\nGPU UUID: \t {UUID}\n"),
        }

        def read_text(path):
            if path not in self.files:
                raise RuntimeError(f"unexpected read {path}")
            return self.files[path]

        self.patches = mock.patch.multiple(
            PARITY,
            SYSFS_PCI=os.path.dirname(self.pci),
            NV_PROC_GPU=os.path.dirname(self.proc),
            read_text=read_text)
        self.patches.start()

    def tearDown(self):
        self.patches.stop()

    def test_matching_sysfs_and_driver_uuid_pass(self):
        text = PARITY.check_source_identity(BDF, UUID, 0x25B2, 0x1879)
        self.assertIn("driver_uuid=" + UUID, text)

    def test_wrong_driver_uuid_fails(self):
        with self.assertRaises(RuntimeError):
            PARITY.check_source_identity(
                BDF, "GPU-00000000-0000-0000-0000-000000000000")

    def test_wrong_device_id_fails(self):
        with self.assertRaises(RuntimeError):
            PARITY.check_source_identity(BDF, UUID, expect_device=0x1234)


class Parsing(unittest.TestCase):
    def test_bdf_and_uuid_reject_non_canonical_input(self):
        self.assertEqual(PARITY.parse_bdf("0000:02:00.0"), (0, 2, 0, 0))
        with self.assertRaises(ValueError):
            PARITY.parse_bdf("02:00.0")
        self.assertEqual(PARITY.canonical_uuid(UUID), UUID)
        with self.assertRaises(ValueError):
            PARITY.canonical_uuid("GPU-not-a-uuid")


if __name__ == "__main__":
    unittest.main()
