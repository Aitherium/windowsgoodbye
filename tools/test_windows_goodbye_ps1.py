"""Offline contract tests for WindowsGoodbye.ps1, rootfs.yml, and README.md."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PS1 = ROOT / "WindowsGoodbye.ps1"
ROOTFS_YML = ROOT / ".github" / "workflows" / "rootfs.yml"
README = ROOT / "README.md"


def test_windows_goodbye_ps1_is_pure_ascii_and_declares_contract_params():
    raw = PS1.read_bytes()
    assert all(b < 128 for b in raw), "PS 5.1 misreads UTF-8 without BOM"
    text = raw.decode("ascii")
    assert "$DistroName" in text
    assert "$DryRun" in text
    assert "$WslVersion" in text
    assert "SecurityProtocolType]::Tls12" in text


def test_invoke_wsl_handles_ps51_stderr_without_terminating():
    text = PS1.read_text(encoding="ascii")
    start = text.index("function Invoke-Wsl")
    end = text.index("function Merge-WslConfIni")
    body = text[start:end]
    assert "$ErrorActionPreference = 'Continue'" in body
    assert "$ErrorActionPreference = $oldEap" in body
    assert "$env:WSL_UTF8 = '1'" in body
    assert "[Console]::OutputEncoding = [Text.Encoding]::UTF8" in body
    assert "[Text.Encoding]::Unicode" not in body
    assert "[Console]::OutputEncoding = $oldEnc" in body
    assert "Env:\\WSL_UTF8" in body
    assert '$out -replace "`0", \'\'' in body


def test_wsl_readiness_check_is_locale_neutral():
    text = PS1.read_text(encoding="ascii")
    assert "Default Version|Default Distribution" not in text
    assert "Invoke-Wsl @('--status')" in text
    assert "Invoke-Wsl @('--list', '--quiet')" in text


def test_download_hardening_numeric_sort_disk_check_progress_and_whole_sha():
    text = PS1.read_text(encoding="ascii")
    assert "[int]$Matches[1]" in text
    assert "Sort-Object name" not in text
    assert "10GB" in text
    assert "Get-FreeDriveBytes" in text
    assert "$ProgressPreference = 'SilentlyContinue'" in text
    assert "$want.ContainsKey('awnix-rootfs.tar.gz')" in text


def test_wsl_conf_systemd_and_wsl2_guarded_verification():
    text = PS1.read_text(encoding="ascii")
    assert "function Merge-WslConfIni" in text
    assert "systemd=true" in text
    assert "/etc/wsl.conf" in text
    assert "if ($WslVersion -eq '2')" in text
    wsl2_idx = text.index("if ($WslVersion -eq '2')")
    term_idx = text.index("--terminate")
    comm_idx = text.index("/proc/1/comm")
    assert wsl2_idx < term_idx < comm_idx


def test_uninstall_hint_uses_wsl_unregister_and_readme_fixes_path():
    text = PS1.read_text(encoding="ascii")
    assert "wsl --unregister $DistroName" in text
    assert ".\\WindowsGoodbye.ps1 -Uninstall" not in text.split("# -- 4. Import")[1]

    readme = README.read_text(encoding="utf-8")
    assert "%LOCALAPPDATA%\\awnix\\wsl" in readme
    assert "%LOCALAPPDATA% wnix\\wsl" not in readme
    assert "wsl --unregister awnix" in readme
    assert "systemd=true" in readme


def test_rootfs_workflow_uses_stable_bakes_wsl_conf_and_hashes_whole_tarball():
    wf = ROOTFS_YML.read_text(encoding="utf-8")
    assert "ghcr.io/aitherium/awnix:stable" in wf
    assert "ghcr.io/aitherium/awnix:beta" not in wf
    assert "ghcr.io/aitherium/awnix:latest" not in wf
    assert "/etc/wsl.conf" in wf
    assert "systemd=true" in wf
    assert "grep -q '^systemd=true' /etc/wsl.conf" in wf
    assert re.search(
        r"sha256sum\s+awnix-rootfs\.tar\.gz\s+awnix-rootfs\.tar\.gz\.part\*\s*>\s*SHA256SUMS",
        wf,
    )
    assert wf.index("sha256sum awnix-rootfs.tar.gz") < wf.index("rm awnix-rootfs.tar.gz")
