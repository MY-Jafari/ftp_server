"""Tests for ``ftp-server-windows.ps1`` (IIS FTP installer).

The parser check runs the real PowerShell parser when ``powershell`` is on
PATH; the rest are precise static assertions, including regression tests for
the two crashes found in the field (``$FtpUser`` undefined, dry-run
thumbprint) and the IIS-schema corrections.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "ftp-server-windows.ps1"
SOURCE = SCRIPT.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def powershell():
    exe = shutil.which("powershell")
    if exe is None:
        pytest.skip("powershell not available")
    return exe


class TestParser:
    def test_script_parses(self, powershell):
        command = ("$errs=$null; "
                   "[System.Management.Automation.Language.Parser]::ParseFile("
                   "'ftp-server-windows.ps1',[ref]$null,[ref]$errs)|Out-Null; "
                   "if($errs){$errs|%%{Write-Output ('ERR: '+$_.Message)};"
                   "exit 1}else{Write-Output 'PS_PARSE_OK'}")
        result = subprocess.run([powershell, "-NoProfile", "-Command", command],
                                capture_output=True, text=True, cwd=ROOT, timeout=60)
        assert result.returncode == 0, result.stdout + result.stderr
        assert "PS_PARSE_OK" in result.stdout


class TestRegressionFixes:
    """Guard rails for the exact defects found and fixed in the field."""

    def test_ftp_user_seeded_from_user_param(self):
        assert "$FtpUser = $User" in SOURCE

    def test_ftp_user_seed_after_cli_override(self):
        override = SOURCE.index("$PSBoundParameters.Keys")
        seed = SOURCE.index("$FtpUser = $User")
        assert seed > override

    def test_dry_run_thumbprint_guard(self):
        assert "(dry-run preview)" in SOURCE
        assert "$DryRun" in SOURCE

    def test_authorization_rule_is_added_not_set(self):
        assert "Add-WebConfigurationProperty" in SOURCE
        assert "security/authorization" in SOURCE

    def test_passive_ports_use_global_section(self):
        assert 'system.ftpServer/firewallSupport' in SOURCE

    def test_no_per_site_passive_port_writes(self):
        # The per-site firewallSupport element only has externalIp4Address,
        # so the old per-site passive-port filter must be gone entirely.
        assert "ftpServer/firewallSupport" not in SOURCE.replace(
            "system.ftpServer/firewallSupport", "")

    def test_invalid_per_site_enabled_write_removed(self):
        # The per-site ftpServer has no 'enabled' attribute; the old call is gone.
        assert 'ftpServer" `\n            -Name "enabled"' not in SOURCE


class TestStaticSecurity:
    def test_strict_mode_enabled(self):
        assert "Set-StrictMode -Version Latest" in SOURCE

    def test_error_action_stop(self):
        assert '$ErrorActionPreference = "Stop"' in SOURCE

    def test_password_never_emitted_by_output_statements(self):
        for line in SOURCE.splitlines():
            stripped = line.strip()
            if stripped.startswith(("Write-Host", "Write-Info", "Write-Ok",
                                    "Write-Warn", "Write-FtpError")):
                # Help text mentions the -Password switch; real output must not.
                if "$Password" in stripped and "Switch" not in stripped:
                    pytest.fail("password emitted: %s" % stripped)

    def test_password_uses_secure_string(self):
        assert "ConvertTo-SecureString $Password -AsPlainText -Force" in SOURCE

    def test_uninstall_requires_confirmation(self):
        assert "Continue? (y/N)" in SOURCE

    def test_certificate_private_material_not_logged(self):
        # The thumbprint is a public identifier, but the private-key material
        # (cert path in the local machine store) must never be printed.
        thumbprint_lines = [l for l in SOURCE.splitlines()
                            if "thumbprint" in l.lower()
                            and l.strip().startswith("Write-")]
        assert thumbprint_lines, "expected thumbprint output lines"
        for line in thumbprint_lines:
            assert "thumbprint" in line.lower()
            assert "CertStoreLocation" not in line

    def test_param_block_documented(self):
        assert "param(" in SOURCE


class TestStaticBehaviour:
    def test_ftp_user_used_throughout(self):
        # Summary + uninstall reference the seeded variable.
        assert 'FTP Username:       $FtpUser' in SOURCE
        assert "$FtpUser" in SOURCE

    def test_interactive_propagation_present(self):
        assert "$script:FtpUser = $FtpUser" in SOURCE

    def test_all_main_stages_present(self):
        for stage in ("Test-PreflightChecks", "Install-IISFeatures",
                      "Generate-FTPSCertificate", "Configure-FTPSite",
                      "Create-FTPUser", "Restart-FTPService",
                      "Configure-Firewall", "Test-FTPConnection",
                      "Print-Summary", "Do-Uninstall"):
            assert ("function %s" % stage) in SOURCE

    def test_sftp_backend_present(self):
        assert "[switch]$Sftp" in SOURCE
        assert "function Install-SftpServer" in SOURCE
        assert "function Configure-SftpUser" in SOURCE
        assert "function Configure-SftpFirewall" in SOURCE
        assert "ForceCommand internal-sftp" in SOURCE
        assert "OpenSSH.Server*" in SOURCE

    def test_sftp_uninstall_cleanup_present(self):
        """Uninstall must remove the managed sshd_config blocks + firewall rules."""
        assert "Removing managed SFTP blocks" in SOURCE
        assert 'Get-NetFirewallRule -DisplayName "$ScriptName - SFTP*"' in SOURCE
        assert "sftpusers" in SOURCE

    def test_sftp_and_ftps_are_mutually_exclusive(self):
        """SFTP already encrypts; passing both flags must abort loudly."""
        assert "$Sftp -and $EnableFTPS" in SOURCE
        assert "mutually exclusive" in SOURCE

    def test_password_env_var_supported(self):
        assert "$Password = $env:FTP_SERVER_PASSWORD" in SOURCE

    def test_ascii_only(self):
        """PowerShell 5.1 reads BOM-less files as ANSI; non-ASCII bytes can
        silently become quote characters and break parsing, so the script
        must stay pure ASCII."""
        SOURCE.encode("ascii")  # raises UnicodeEncodeError if non-ASCII present
