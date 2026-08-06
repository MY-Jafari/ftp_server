<#
.SYNOPSIS
    FTP Server Auto Installer for Windows using IIS FTP Server
.VERSION
    2.0
.DESCRIPTION
    This script installs and configures an FTP server using IIS FTP Server on Windows.
    Features:
    - Interactive or fully non-interactive (CLI args) installation
    - Optional FTPS (TLS/SSL) encryption with auto self-signed certificate
    - Optional SFTP backend (OpenSSH Server, internal-sftp)
    - System user management
    - Custom control port, passive port range
    - Pre-flight checks (admin rights, OS, port conflicts, disk space)
    - Post-install connection test
    - Dry-run mode to preview changes
    - Uninstall mode to cleanly remove everything
    - Enhanced logging
    - The password is read from the FTP_SERVER_PASSWORD environment variable
      (preferred; never visible in process lists) or the -Password switch.
.NOTES
    Requires: Windows 10/11 Pro/Enterprise or Windows Server 2016+
    Run as Administrator
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File ftp-server-windows.ps1
    powershell -ExecutionPolicy Bypass -File ftp-server-windows.ps1 -User alice -Password 'S3cr3t!' -EnableFTPS
#>

param(
    [string]$User = "",
    [string]$Password = "",
    [switch]$EnableFTPS,
    [int]$ControlPort = 21,
    [int]$PasvMinPort = 30000,
    [int]$PasvMaxPort = 31000,
    [string]$FtpHomeBase = "C:\ftp",
    [string]$SiteName = "FTP Server",
    [string]$CertSubject = "CN=ftp.local",
    [switch]$Sftp,
    [switch]$DryRun,
    [switch]$Uninstall,
    [switch]$Yes,
    [string]$ConfigFile = "",
    [switch]$Help
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# ============================
#   Metadata & Defaults
# ============================
$ScriptName = "ftp-server-windows.ps1"
$ScriptVersion = "2.0"
$ConfFile = "$env:ProgramData\ftp-server\ftp-server.conf"
$LogFile = "$env:ProgramData\ftp-server\ftp-server-install.log"

$CertStoreLocation = "Cert:\LocalMachine\My"

# Colors for output
$ColorInfo = "Cyan"
$ColorOk = "Green"
$ColorWarn = "Yellow"
$ColorError = "Red"
$ColorBanner = "Magenta"
$ColorDryRun = "DarkMagenta"

# ============================
#   Logging Helpers
# ============================
function Initialize-Log {
    $logDir = Split-Path $LogFile -Parent
    if (-not (Test-Path $logDir)) {
        New-Item -ItemType Directory -Path $logDir -Force | Out-Null
    }
    if (-not $DryRun) {
        "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] $ScriptName v$ScriptVersion - started" | Out-File -FilePath $LogFile -Encoding utf8
    }
}

function Write-Log {
    param([string]$Message)
    if (-not $DryRun) {
        "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] $Message" | Out-File -FilePath $LogFile -Encoding utf8 -Append
    }
}

function Write-Banner {
    param([string]$Message)
    $line = "=" * 55
    Write-Host ""
    Write-Host $line -ForegroundColor $ColorBanner
    Write-Host " $Message " -ForegroundColor $ColorBanner
    Write-Host $line -ForegroundColor $ColorBanner
    Write-Log "BANNER: $Message"
}

function Write-Info {
    param([string]$Message)
    Write-Host "  i  $Message" -ForegroundColor $ColorInfo
    Write-Log "INFO: $Message"
}

function Write-Ok {
    param([string]$Message)
    Write-Host "  [OK]  $Message" -ForegroundColor $ColorOk
    Write-Log "OK: $Message"
}

function Write-Warn {
    param([string]$Message)
    Write-Host "  [!]  $Message" -ForegroundColor $ColorWarn
    Write-Log "WARN: $Message"
}

function Write-FtpError {
    param([string]$Message)
    Write-Host "  [X]  $Message" -ForegroundColor $ColorError
    Write-Log "ERROR: $Message"
}

function Write-DryRun {
    param([string]$Message)
    Write-Host "  [dry-run] $Message" -ForegroundColor $ColorDryRun
    Write-Log "DRY: $Message"
}

function Test-AdminRights {
    $currentPrincipal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    return $currentPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

# Run a command unless we are in dry-run mode
function Invoke-Action {
    param([scriptblock]$Action, [string]$Description, [string]$ErrorMessage)
    if ($DryRun) {
        Write-DryRun $Description
        Write-Log "DRY: $Description"
    } else {
        try {
            & $Action
            Write-Log "EXECUTED: $Description"
        } catch {
            Write-FtpError $ErrorMessage
            Write-Log "ERROR: $ErrorMessage - $_"
            throw $_
        }
    }
}

# ============================
#   Argument Parsing / Help
# ============================
function Show-Help {
    @"
$ScriptName v$ScriptVersion - FTP Server Auto Installer (IIS FTP - Windows)

USAGE:
  powershell -ExecutionPolicy Bypass -File $ScriptName [OPTIONS]

OPTIONS:
  -User <name>              FTP username (Windows local user)
  -Password <pass>          FTP password (non-interactive)
  -EnableFTPS               Enable FTPS (TLS/SSL) with a self-signed certificate
  -Sftp                     Use SFTP (OpenSSH Server, internal-sftp) instead of IIS FTP
  -ControlPort <port>       FTP control port (default: 21)
  -PasvMinPort <port>       Passive port range start (default: 30000)
  -PasvMaxPort <port>       Passive port range end   (default: 31000)
  -FtpHomeBase <path>       Base directory for FTP users (default: C:\ftp)
  -SiteName <name>          IIS FTP site name (default: "FTP Server")
  -CertSubject <subject>    Certificate subject for FTPS (default: "CN=ftp.local")
  -DryRun                   Preview actions without making changes
  -Uninstall                Remove IIS FTP, config, certs, and users created
  -Yes                      Skip confirmation prompts (non-interactive)
  -ConfigFile <path>        Path to an external config file (default: $ConfFile)
  -Help                     Show this help message

EXAMPLES:
  Interactive install:
      powershell -ExecutionPolicy Bypass -File $ScriptName

  Non-interactive with FTPS:
      powershell -ExecutionPolicy Bypass -File $ScriptName -User alice -Password 'W0nderland!' -EnableFTPS

  Preview only:
      powershell -ExecutionPolicy Bypass -File $ScriptName -DryRun -User alice

  Remove everything:
      powershell -ExecutionPolicy Bypass -File $ScriptName -Uninstall

NOTES:
  - Without -User, the script prompts interactively for a username.
  - The password is taken from $env:FTP_SERVER_PASSWORD, then -Password, then prompt.
    Prefer FTP_SERVER_PASSWORD: -Password is visible in process lists.
  - External config defaults can be set in the config file.
  - Requires Administrator privileges.
"@
}

# Load external config file if present (does not override CLI args)
if ($ConfigFile -and (Test-Path $ConfigFile)) {
    try {
        $configContent = Get-Content $ConfigFile -Raw
        Invoke-Expression $configContent
        Write-Host "Loaded configuration from $ConfigFile" -ForegroundColor $ColorInfo
    } catch {
        Write-Warn "Could not load config file: $_"
    }
} elseif (Test-Path $ConfFile) {
    try {
        $configContent = Get-Content $ConfFile -Raw
        Invoke-Expression $configContent
        Write-Host "Loaded configuration from $ConfFile" -ForegroundColor $ColorInfo
    } catch {
        Write-Warn "Could not load default config file: $_"
    }
}

# Override with CLI parameters if provided
$PSBoundParameters.Keys | ForEach-Object {
    if ($_ -ne 'ConfigFile' -and $_ -ne 'Help') {
        Set-Variable -Name $_ -Value $PSBoundParameters[$_] -Force
    }
}

# The user-management code below speaks in terms of $FtpUser; seed it from
# the -User argument (or a config-file default) once at script scope.
$FtpUser = $User

# Password from the environment (used by the GUI, never on the command line).
# Precedence: -Password switch > $env:FTP_SERVER_PASSWORD > config file > prompt.
if (-not $Password) { $Password = $env:FTP_SERVER_PASSWORD }

if ($Help) {
    Show-Help
    exit 0
}

# Validate passive range
if ($PasvMinPort -gt $PasvMaxPort) {
    Write-FtpError "Passive port range invalid: min ($PasvMinPort) > max ($PasvMaxPort)."
    exit 1
}

# ============================
#   Pre-flight Checks
# ============================
function Test-PreflightChecks {
    Write-Banner "Pre-flight Checks"

    # Admin check
    if (-not (Test-AdminRights)) {
        Write-FtpError "This script must be run as Administrator."
        exit 1
    }
    Write-Ok "Running as Administrator."

    # Dry-run banner
    if ($DryRun) {
        Write-Warn "DRY-RUN MODE: no changes will be made to the system."
    }

    # OS check
    $osInfo = Get-CimInstance -ClassName Win32_OperatingSystem
    Write-Info "Detected OS: $($osInfo.Caption) $($osInfo.Version)"
    if ($osInfo.Caption -notmatch "Windows 10|Windows 11|Windows Server") {
        Write-Warn "This script targets Windows 10/11 or Windows Server. Continue at your own risk."
    }

    # Disk space check (need at least 500 MB free on system drive)
    $systemDrive = $env:SystemDrive
    $freeSpaceGB = (Get-PSDrive -Name $systemDrive.TrimEnd(':')).Free / 1GB
    if ($freeSpaceGB -lt 0.5) {
        Write-FtpError "Insufficient disk space: $([math]::Round($freeSpaceGB, 2)) GB free (need at least 0.5 GB)."
        exit 1
    }
    Write-Ok "Disk space OK ($([math]::Round($freeSpaceGB, 2)) GB free)."

    # Port conflict check (control port)
    $portInUse = Get-NetTCPConnection -LocalPort $ControlPort -State Listen -ErrorAction SilentlyContinue
    if ($portInUse) {
        Write-Warn "Port $ControlPort appears to be in use already. FTP service may fail to bind."
    } else {
        Write-Ok "Control port $ControlPort is free."
    }

    # Check if IIS FTP is already installed
    $ftpFeature = Get-WindowsOptionalFeature -Online -FeatureName "IIS-FTPServer" -ErrorAction SilentlyContinue
    if ($ftpFeature -and $ftpFeature.State -eq "Enabled") {
        Write-Info "IIS FTP Server is already installed."
    }
}

# ============================
#   Feature Installation
# ============================
function Install-IISFeatures {
    Write-Banner "Installing IIS FTP Features"

    $features = @(
        "IIS-WebServerRole",
        "IIS-WebServer",
        "IIS-CommonHttpFeatures",
        "IIS-StaticContent",
        "IIS-DefaultDocument",
        "IIS-DirectoryBrowsing",
        "IIS-HttpErrors",
        "IIS-HealthAndDiagnostics",
        "IIS-HttpLogging",
        "IIS-LoggingLibraries",
        "IIS-RequestMonitor",
        "IIS-HttpTracing",
        "IIS-Security",
        "IIS-RequestFiltering",
        "IIS-Performance",
        "IIS-HttpCompressionStatic",
        "IIS-WebServerManagementTools",
        "IIS-ManagementConsole",
        "IIS-FTPServer",
        "IIS-FTPSvc",
        "IIS-FTPExtensibility"
    )

    if ($EnableFTPS) {
        $features += "IIS-CertProvider"
    }

    foreach ($feature in $features) {
        $state = Get-WindowsOptionalFeature -Online -FeatureName $feature -ErrorAction SilentlyContinue
        if ($state -and $state.State -eq "Disabled") {
            Write-Info "Enabling $feature..."
            Invoke-Action -Action { Enable-WindowsOptionalFeature -Online -FeatureName $feature -NoRestart } `
                -Description "Enable Windows feature: $feature" `
                -ErrorMessage "Failed to enable $feature."
            Write-Ok "Enabled $feature."
        } elseif ($state -and $state.State -eq "Enabled") {
            Write-Info "$feature is already enabled."
        } else {
            Write-Warn "Feature $feature not found, skipping."
        }
    }

    Write-Ok "IIS FTP features installation complete."
}

# ============================
#   FTPS Certificate Generation
# ============================
function Generate-FTPSCertificate {
    if (-not $EnableFTPS) { return }

    Write-Banner "Generating FTPS Certificate"

    # Check if certificate already exists
    $existingCert = Get-ChildItem $CertStoreLocation | Where-Object { $_.Subject -like "*$CertSubject*" } | Select-Object -First 1
    if ($existingCert -and -not $DryRun) {
        Write-Ok "Certificate already exists with subject '$CertSubject' - keeping it. Thumbprint: $($existingCert.Thumbprint)"
        $script:CertThumbprint = $existingCert.Thumbprint
        return
    }

    Write-Info "Generating self-signed certificate for $CertSubject ..."

    Invoke-Action -Action {
        $cert = New-SelfSignedCertificate `
            -DnsName (($CertSubject -replace "CN=", "")).Trim() `
            -CertStoreLocation $CertStoreLocation `
            -NotAfter (Get-Date).AddYears(10) `
            -KeyAlgorithm RSA `
            -KeyLength 2048 `
            -HashAlgorithm SHA256 `
            -FriendlyName "FTP Server FTPS Certificate"
        $script:CertThumbprint = $cert.Thumbprint
    } -Description "Generate self-signed certificate for FTPS" `
      -ErrorMessage "Failed to generate TLS certificate."

    $thumbprint = if ($DryRun) { "(dry-run preview)" } else { $script:CertThumbprint }
    Write-Ok "Certificate generated with thumbprint: $thumbprint"
}

# ============================
#   FTP Site Configuration
# ============================
function Configure-FTPSite {
    Write-Banner "Configuring FTP Site"

    # Remove existing site if it exists (in non-dry-run mode)
    if (-not $DryRun) {
        $existingSite = Get-WebSite -Name $SiteName -ErrorAction SilentlyContinue
        if ($existingSite) {
            Write-Info "Removing existing site: $SiteName"
            Remove-Website -Name $SiteName -Confirm:$false
        }
    } else {
        Write-DryRun "Would remove existing site: $SiteName (if exists)"
    }

    # Create FTP root directory
    Invoke-Action -Action {
        if (-not (Test-Path $FtpHomeBase)) {
            New-Item -ItemType Directory -Path $FtpHomeBase -Force | Out-Null
        }
    } -Description "Create FTP base directory: $FtpHomeBase" `
      -ErrorMessage "Failed to create FTP base directory."

    # Create the FTP site (HTTP binding) and add the FTP protocol binding
    # so FTPSVC actually listens on the control port
    Invoke-Action -Action {
        New-WebSite -Name $SiteName -Port $ControlPort -PhysicalPath $FtpHomeBase -HostHeader "" -ErrorAction Stop
        New-WebBinding -Name $SiteName -Protocol "ftp" -Port $ControlPort -ErrorAction Stop
    } -Description "Create FTP site: $SiteName on port $ControlPort (HTTP + FTP bindings)" `
      -ErrorMessage "Failed to create FTP site."

    # Configure FTP site settings
    Invoke-Action -Action {
        # The FTP site is enabled by its FTP binding, so there is no per-site
        # "enabled" attribute to set.

        # Configure security - disable anonymous, enable basic auth
        Set-WebConfigurationProperty -Filter "system.applicationHost/sites/site[@name='$SiteName']/ftpServer/security/authentication/anonymousAuthentication" `
            -Name "enabled" -Value $false -PSPath "MACHINE/WEBROOT/APPHOST"

        Set-WebConfigurationProperty -Filter "system.applicationHost/sites/site[@name='$SiteName']/ftpServer/security/authentication/basicAuthentication" `
            -Name "enabled" -Value $true -PSPath "MACHINE/WEBROOT/APPHOST"

        # Configure authorization - IIS denies every FTP login when no rule
        # exists, so an explicit Allow rule must be added (it is a collection
        # entry, not a settable property). Access is further restricted by the
        # per-user NTFS permissions set in Setup-FTPDirectories.
        Add-WebConfigurationProperty -Filter "system.applicationHost/sites/site[@name='$SiteName']/ftpServer/security/authorization" `
            -Name "." -Value @{ accessType = 'Allow'; users = '*'; permissions = 'Read, Write' } `
            -PSPath "MACHINE/WEBROOT/APPHOST"

        # Configure passive port range - this is a GLOBAL setting in the FTP
        # schema (system.ftpServer/firewallSupport), not a per-site one.
        Set-WebConfigurationProperty -Filter "system.ftpServer/firewallSupport" `
            -Name "lowDataChannelPort" -Value $PasvMinPort -PSPath "MACHINE/WEBROOT/APPHOST"
        Set-WebConfigurationProperty -Filter "system.ftpServer/firewallSupport" `
            -Name "highDataChannelPort" -Value $PasvMaxPort -PSPath "MACHINE/WEBROOT/APPHOST"

        # Configure logging
        Set-WebConfigurationProperty -Filter "system.applicationHost/sites/site[@name='$SiteName']/ftpServer/logFile" `
            -Name "period" -Value "Daily" -PSPath "MACHINE/WEBROOT/APPHOST"
        Set-WebConfigurationProperty -Filter "system.applicationHost/sites/site[@name='$SiteName']/ftpServer/logFile" `
            -Name "enabled" -Value $true -PSPath "MACHINE/WEBROOT/APPHOST"

        # Configure FTPS if enabled
        if ($EnableFTPS) {
            Set-WebConfigurationProperty -Filter "system.applicationHost/sites/site[@name='$SiteName']/ftpServer/security/ssl" `
                -Name "controlChannelPolicy" -Value "SslRequire" -PSPath "MACHINE/WEBROOT/APPHOST"
            Set-WebConfigurationProperty -Filter "system.applicationHost/sites/site[@name='$SiteName']/ftpServer/security/ssl" `
                -Name "dataChannelPolicy" -Value "SslRequire" -PSPath "MACHINE/WEBROOT/APPHOST"
            Set-WebConfigurationProperty -Filter "system.applicationHost/sites/site[@name='$SiteName']/ftpServer/security/ssl" `
                -Name "serverCertHash" -Value $script:CertThumbprint -PSPath "MACHINE/WEBROOT/APPHOST"
            Set-WebConfigurationProperty -Filter "system.applicationHost/sites/site[@name='$SiteName']/ftpServer/security/ssl" `
                -Name "serverCertStoreName" -Value "MY" -PSPath "MACHINE/WEBROOT/APPHOST"
        }
    } -Description "Configure FTP site settings (auth, passive ports, logging, FTPS)" `
      -ErrorMessage "Failed to configure FTP site settings."

    Write-Ok "FTP site configured."
}

# ============================
#   User Management
# ============================
function Create-FTPUser {
    Write-Banner "Creating FTP User"

    # Prompt for username if not provided
    if (-not $FtpUser) {
        $FtpUser = Read-Host "Enter FTP username"
        while (-not $FtpUser -or $FtpUser -match '[^a-zA-Z0-9_]') {
            Write-FtpError "Invalid username. Use only letters, numbers, and underscores."
            $FtpUser = Read-Host "Enter FTP username"
        }
        # Propagate the interactive value to script scope so the summary and
        # uninstall messages see it too (functions otherwise shadow it locally).
        $script:FtpUser = $FtpUser
    }

    # Validate username format
    if ($FtpUser -match '[^a-zA-Z0-9_]') {
        Write-FtpError "Invalid username '$FtpUser'. Use only letters, numbers, and underscores."
        exit 1
    }

    Write-Info "Checking if user '$FtpUser' already exists..."
    $existingUser = Get-LocalUser -Name $FtpUser -ErrorAction SilentlyContinue

    if ($existingUser) {
        Write-Ok "User '$FtpUser' already exists. Using existing user."
    } else {
        Write-Info "Creating user '$FtpUser'..."
        if ($Password) {
            # Non-interactive creation
            $securePassword = ConvertTo-SecureString $Password -AsPlainText -Force
            Invoke-Action -Action {
                New-LocalUser -Name $FtpUser -Password $securePassword -Description "FTP User" -AccountNeverExpires -PasswordNeverExpires
            } -Description "Create local user: $FtpUser" `
              -ErrorMessage "Failed to create user $FtpUser."
            Write-Ok "User '$FtpUser' created with provided password."
        } else {
            # Interactive: prompt for password
            $securePassword = Read-Host -AsSecureString "Enter password for '$FtpUser'"
            $confirmPassword = Read-Host -AsSecureString "Confirm password"
            $pwd1 = [System.Runtime.InteropServices.Marshal]::PtrToStringAuto([System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword))
            $pwd2 = [System.Runtime.InteropServices.Marshal]::PtrToStringAuto([System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($confirmPassword))
            if ($pwd1 -ne $pwd2 -or -not $pwd1) {
                Write-FtpError "Passwords do not match or are empty."
                exit 1
            }
            Invoke-Action -Action {
                New-LocalUser -Name $FtpUser -Password $securePassword -Description "FTP User" -AccountNeverExpires -PasswordNeverExpires
            } -Description "Create local user: $FtpUser" `
              -ErrorMessage "Failed to create user $FtpUser."
            Write-Ok "User '$FtpUser' created."
        }
    }

    Setup-FTPDirectories $FtpUser
}

function Setup-FTPDirectories {
    param([string]$UserName)

    Write-Banner "Setting Up Directories for '$UserName'"

    $userHome = Join-Path $FtpHomeBase $UserName
    $ftpRoot = Join-Path $userHome "ftp"
    $uploadDir = Join-Path $ftpRoot "upload"

    Invoke-Action -Action {
        if (-not (Test-Path $uploadDir)) {
            New-Item -ItemType Directory -Path $uploadDir -Force | Out-Null
        }
    } -Description "Create FTP directories for $UserName" `
      -ErrorMessage "Failed to create FTP directories."

    # Set NTFS permissions - user needs read on root, read/write on upload
    Invoke-Action -Action {
        $acl = Get-Acl $ftpRoot
        $rule = New-Object System.Security.AccessControl.FileSystemAccessRule($UserName, "ReadAndExecute", "ContainerInherit,ObjectInherit", "None", "Allow")
        $acl.SetAccessRule($rule)
        Set-Acl $ftpRoot $acl

        $aclUpload = Get-Acl $uploadDir
        $ruleUpload = New-Object System.Security.AccessControl.FileSystemAccessRule($UserName, "Modify", "ContainerInherit,ObjectInherit", "None", "Allow")
        $aclUpload.SetAccessRule($ruleUpload)
        Set-Acl $uploadDir $aclUpload

        # Also ensure SYSTEM and Administrators have full control
        $sysRule = New-Object System.Security.AccessControl.FileSystemAccessRule("SYSTEM", "FullControl", "ContainerInherit,ObjectInherit", "None", "Allow")
        $adminRule = New-Object System.Security.AccessControl.FileSystemAccessRule("Administrators", "FullControl", "ContainerInherit,ObjectInherit", "None", "Allow")
        $acl.SetAccessRule($sysRule)
        $acl.SetAccessRule($adminRule)
        $aclUpload.SetAccessRule($sysRule)
        $aclUpload.SetAccessRule($adminRule)
        Set-Acl $ftpRoot $acl
        Set-Acl $uploadDir $aclUpload
    } -Description "Set NTFS permissions for $UserName" `
      -ErrorMessage "Failed to set NTFS permissions."

    Write-Ok "Directory structure ready:"
    Write-Info "  Root:    $ftpRoot  (Read)"
    Write-Info "  Upload:  $uploadDir (Read/Write)"
}

# ============================
#   Firewall Configuration
# ============================
function Configure-Firewall {
    Write-Banner "Configuring Windows Firewall"

    $ruleNamePrefix = "FTP Server"

    Invoke-Action -Action {
        # Control port
        New-NetFirewallRule -DisplayName "$ruleNamePrefix - Control Port ($ControlPort)" `
            -Direction Inbound -LocalPort $ControlPort -Protocol TCP -Action Allow -Profile Any -ErrorAction Stop

        # Data port (20)
        New-NetFirewallRule -DisplayName "$ruleNamePrefix - Data Port (20)" `
            -Direction Inbound -LocalPort 20 -Protocol TCP -Action Allow -Profile Any -ErrorAction Stop

        # Passive port range
        New-NetFirewallRule -DisplayName "$ruleNamePrefix - Passive Ports ($PasvMinPort-$PasvMaxPort)" `
            -Direction Inbound -LocalPort "$PasvMinPort-$PasvMaxPort" -Protocol TCP -Action Allow -Profile Any -ErrorAction Stop

        # FTPS specific (if enabled) - port 990 for implicit FTPS
        if ($EnableFTPS) {
            New-NetFirewallRule -DisplayName "$ruleNamePrefix - FTPS Implicit (990)" `
                -Direction Inbound -LocalPort 990 -Protocol TCP -Action Allow -Profile Any -ErrorAction Stop
        }
    } -Description "Create Windows Firewall rules for FTP" `
      -ErrorMessage "Failed to create firewall rules."

    Write-Ok "Firewall rules created."
}

# ============================
#   Service Management
# ============================
function Restart-FTPService {
    Write-Banner "Restarting FTP Service"

    Invoke-Action -Action {
        # Restart FTP service
        Restart-Service -Name "FTPSVC" -Force -ErrorAction Stop
        # Ensure it starts automatically
        Set-Service -Name "FTPSVC" -StartupType Automatic -ErrorAction Stop
    } -Description "Restart and enable FTP service" `
      -ErrorMessage "Failed to restart FTP service."

    if (-not $DryRun) {
        $service = Get-Service -Name "FTPSVC"
        if ($service.Status -eq "Running") {
            Write-Ok "FTP service is running."
        } else {
            Write-FtpError "FTP service is not running after setup."
            exit 1
        }
    }
}

# ============================
#   Connection Test
# ============================
function Test-FTPConnection {
    if ($DryRun) {
        Write-Info "Skipping connection test in dry-run mode."
        return
    }

    Write-Banner "Connection Test"

    $ipObj = Get-NetIPAddress -AddressFamily IPv4 -InterfaceAlias "*" | Where-Object { $_.IPAddress -notmatch "^127\.|^169\.254\." } | Select-Object -First 1
    $serverIp = if ($ipObj) { $ipObj.IPAddress } else { "localhost" }

    Write-Info "Testing connection to ${serverIp}:${ControlPort} ..."

    try {
        $tcpClient = New-Object System.Net.Sockets.TcpClient
        $tcpClient.Connect($serverIp, $ControlPort)
        $tcpClient.Close()
        Write-Ok "Control connection to ${serverIp}:${ControlPort} succeeded."
    } catch {
        Write-Warn "Could not establish TCP connection to $ControlPort. Check firewall/service."
    }
}

# ============================
#   Summary
# ============================
function Print-Summary {
    Write-Banner "FTP Setup Completed Successfully!"

    $ipObj = Get-NetIPAddress -AddressFamily IPv4 -InterfaceAlias "*" | Where-Object { $_.IPAddress -notmatch "^127\.|^169\.254\." } | Select-Object -First 1
    $serverIp = if ($ipObj) { $ipObj.IPAddress } else { "localhost" }

    Write-Host "Server Information:"
    Write-Host "  - Server IP:          $serverIp"
    if ($Sftp) {
        Write-Host "  - Protocol:           SFTP (OpenSSH internal-sftp)"
        Write-Host "  - SFTP Port:          22 (tcp)"
        Write-Host "  - SFTP Home:          $SftpRoot\$FtpUser"
    } else {
        Write-Host "  - Control Port:       $ControlPort"
        Write-Host "  - FTP Username:       $FtpUser"
        Write-Host "  - User Type:          Windows Local User"
        Write-Host "  - FTPS (TLS/SSL):     $(if ($EnableFTPS) { 'Enabled' } else { 'Disabled' })"
        Write-Host "  - Passive Port Range: $PasvMinPort-$PasvMaxPort"
        Write-Host "  - FTP Root:           $FtpHomeBase\$FtpUser\ftp"
    }
    Write-Host ""
    Write-Host "  Log file: $LogFile"
}

# ============================
#   Uninstall
# ============================
function Do-Uninstall {
    Write-Banner "Uninstalling FTP Server"

    if ($DryRun) {
        Write-Warn "Dry-run mode cannot preview uninstall safely."
        Write-Warn "Remove -DryRun and run: powershell -ExecutionPolicy Bypass -File $ScriptName -Uninstall"
        exit 0
    }

    # Admin check
    if (-not (Test-AdminRights)) {
        Write-FtpError "This script must be run as Administrator."
        exit 1
    }

    if (-not $Yes) {
        $confirm = Read-Host "This will remove IIS FTP site, config, certs, firewall rules, and FTP user. Continue? (y/N)"
        if ($confirm -notmatch "^[Yy]") {
            Write-Info "Uninstall cancelled."
            exit 0
        }
    } else {
        Write-Info "Skipping confirmation (-Yes)."
    }

    Write-Info "Stopping FTP service..."
    Stop-Service -Name "FTPSVC" -Force -ErrorAction SilentlyContinue
    Set-Service -Name "FTPSVC" -StartupType Disabled -ErrorAction SilentlyContinue

    Write-Info "Removing FTP site..."
    Remove-Website -Name $SiteName -Confirm:$false -ErrorAction SilentlyContinue

    Write-Info "Removing FTP user (if created by this script)..."
    Write-Warn "FTP user '$FtpUser' and directory '$FtpHomeBase\$FtpUser' were NOT removed (to protect data)."
    Write-Warn "Remove them manually if needed: Remove-LocalUser -Name '$FtpUser'; Remove-Item '$FtpHomeBase\$FtpUser' -Recurse -Force"

    Write-Info "Removing firewall rules..."
    Get-NetFirewallRule -DisplayName "FTP Server*" | Remove-NetFirewallRule -ErrorAction SilentlyContinue

    Write-Info "Removing certificate (if created by this script)..."
    $cert = Get-ChildItem $CertStoreLocation | Where-Object { $_.Subject -like "*$CertSubject*" } | Select-Object -First 1
    if ($cert) {
        Remove-Item -Path "Cert:\LocalMachine\My\$($cert.Thumbprint)" -ErrorAction SilentlyContinue
    }

    Write-Info "Disabling IIS FTP features (optional - keeping IIS core)..."
    Write-Warn "IIS FTP features were NOT disabled (may be used by other sites)."
    Write-Warn "To disable: Disable-WindowsOptionalFeature -Online -FeatureName IIS-FTPSvc,IIS-FTPExtensibility -NoRestart"

    # Remove SFTP bits this script may have added (best-effort, marker-anchored)
    if (Test-Path $SshdConfig) {
        Write-Info "Removing managed SFTP blocks from sshd_config..."
        $text = Get-Content $SshdConfig -Raw
        $pattern = "(?ms)^# Managed by $([regex]::Escape($ScriptName)) for .*?^# End of managed block for .*?$([Environment]::NewLine)?"
        $cleaned = [regex]::Replace($text, $pattern, "")
        if ($cleaned -ne $text) {
            Set-Content -Path $SshdConfig -Value $cleaned
            if (Test-Path $SshdExe) {
                & $SshdExe -t
                if ($LASTEXITCODE -eq 0) { Restart-Service sshd -Force -ErrorAction SilentlyContinue }
            }
        }
    }
    Get-NetFirewallRule -DisplayName "$ScriptName - SFTP*" -ErrorAction SilentlyContinue | Remove-NetFirewallRule -ErrorAction SilentlyContinue
    Write-Warn "SFTP user, group 'sftpusers', and $SftpRoot were NOT removed (to protect data)."
    Write-Warn "Remove manually: Remove-LocalUser -Name '$FtpUser'; Remove-LocalGroup -Name 'sftpusers'"

    Write-Ok "Uninstall complete."
    exit 0
}

# ============================
#   SFTP Backend (OpenSSH Server, internal-sftp)
# ============================
$SftpUsersGroup = "sftpusers"
$SshdConfig = "$env:ProgramData\ssh\sshd_config"
$SshdExe = "$env:SystemRoot\System32\OpenSSH\sshd.exe"
$SftpRoot = "$env:ProgramData\sftp"

function Install-SftpServer {
    Write-Banner "Installing OpenSSH Server (SFTP)"

    Invoke-Action -Action {
        $cap = Get-WindowsCapability -Online -Name "OpenSSH.Server*" | Select-Object -First 1
        if ($cap -and $cap.State -ne "Installed") {
            Add-WindowsCapability -Online -Name $cap.Name
        }
    } -Description "Install OpenSSH.Server Windows capability" `
      -ErrorMessage "Failed to install OpenSSH Server."

    Invoke-Action -Action {
        Set-Service -Name "sshd" -StartupType Automatic -ErrorAction SilentlyContinue
        Start-Service -Name "sshd" -ErrorAction SilentlyContinue
    } -Description "Start and enable sshd service" `
      -ErrorMessage "Failed to start sshd."

    Write-Ok "OpenSSH Server installed and running."
}

function Configure-SftpUser {
    param([string]$UserName)

    Write-Banner "Configuring SFTP User '$UserName'"

    if (-not $UserName) {
        $UserName = Read-Host "Enter SFTP username"
        while (-not $UserName -or $UserName -match '[^a-zA-Z0-9_]') {
            Write-FtpError "Invalid username. Use only letters, numbers, and underscores."
            $UserName = Read-Host "Enter SFTP username"
        }
        $script:FtpUser = $UserName
    }
    if ($UserName -match '[^a-zA-Z0-9_]') {
        Write-FtpError "Invalid username '$UserName'. Use only letters, numbers, and underscores."
        exit 1
    }
    if (-not $Password) {
        Write-FtpError "SFTP install needs a password (-Password or FTP_SERVER_PASSWORD)."
        exit 1
    }

    $group = Get-LocalGroup -Name $SftpUsersGroup -ErrorAction SilentlyContinue
    if (-not $group) {
        Invoke-Action -Action { New-LocalGroup -Name $SftpUsersGroup } `
            -Description "Create local group $SftpUsersGroup" `
            -ErrorMessage "Failed to create group $SftpUsersGroup."
    }

    $existingUser = Get-LocalUser -Name $UserName -ErrorAction SilentlyContinue
    if (-not $existingUser) {
        $securePassword = ConvertTo-SecureString $Password -AsPlainText -Force
        Invoke-Action -Action {
            New-LocalUser -Name $UserName -Password $securePassword -Description "SFTP User" -AccountNeverExpires -PasswordNeverExpires
        } -Description "Create local user: $UserName" `
          -ErrorMessage "Failed to create user $UserName."
        Write-Ok "User '$UserName' created with provided password."
    } else {
        Write-Ok "User '$UserName' already exists."
    }

    Invoke-Action -Action { Add-LocalGroupMember -Group $SftpUsersGroup -Member $UserName } `
        -Description "Add $UserName to group $SftpUsersGroup" `
        -ErrorMessage "Failed to add $UserName to $SftpUsersGroup."

    $userHome = Join-Path $SftpRoot $UserName
    $uploadDir = Join-Path $userHome "upload"
    Invoke-Action -Action {
        New-Item -ItemType Directory -Path $uploadDir -Force | Out-Null
        $aclHome = Get-Acl $userHome
        $ruleHome = New-Object System.Security.AccessControl.FileSystemAccessRule("Administrators", "FullControl", "ContainerInherit,ObjectInherit", "None", "Allow")
        $aclHome.SetAccessRule($ruleHome)
        Set-Acl $userHome $aclHome
        $aclUp = Get-Acl $uploadDir
        $ruleUp = New-Object System.Security.AccessControl.FileSystemAccessRule($UserName, "FullControl", "ContainerInherit,ObjectInherit", "None", "Allow")
        $aclUp.SetAccessRule($ruleUp)
        Set-Acl $uploadDir $aclUp
    } -Description "Create SFTP home + upload directories for $UserName" `
      -ErrorMessage "Failed to create SFTP directories."

    Invoke-Action -Action {
        New-Item -ItemType Directory -Path (Split-Path $SshdConfig -Parent) -Force | Out-Null
        $content = ""
        if (Test-Path $SshdConfig) { $content = Get-Content $SshdConfig -Raw }
        $marker = "# Managed by $ScriptName for $UserName"
        if ($content -notmatch [regex]::Escape($marker)) {
            $nl = [Environment]::NewLine
            $block = $nl + $marker + $nl + "Match User $UserName" + $nl + `
                "    ChrootDirectory $userHome" + $nl + "    ForceCommand internal-sftp" + $nl + `
                "    PasswordAuthentication yes" + $nl + "    AllowTcpForwarding no" + $nl + `
                "    X11Forwarding no" + $nl + "# End of managed block for $UserName" + $nl
            Add-Content -Path $SshdConfig -Value $block
        }
        if (Test-Path $SshdExe) {
            & $SshdExe -t
            if ($LASTEXITCODE -eq 0) {
                Restart-Service sshd -Force -ErrorAction SilentlyContinue
            } else {
                Write-Warn "sshd config invalid - not restarting. Review $SshdConfig"
            }
        }
    } -Description "Append sshd_config Match block for $UserName" `
      -ErrorMessage "Failed to update sshd_config."

    Write-Ok "SFTP user '$UserName' ready - connect with: sftp $UserName@<server-ip>"
    Write-Warn "Windows OpenSSH ChrootDirectory has strict ownership requirements; "
    Write-Warn "if login fails, verify ACLs on $userHome (SYSTEM/Administrators full control, user none on the root)."
}

function Configure-SftpFirewall {
    Write-Banner "Configuring Windows Firewall for SFTP"
    Invoke-Action -Action {
        New-NetFirewallRule -DisplayName "$ScriptName - SFTP (22)" `
            -Direction Inbound -LocalPort 22 -Protocol TCP -Action Allow -Profile Any -ErrorAction Stop
    } -Description "Open TCP 22 for SFTP" `
      -ErrorMessage "Failed to create SFTP firewall rule."
    Write-Ok "Firewall rule created."
}

# ============================
#   Main
# ============================
function Main {
    Initialize-Log

    if ($Uninstall) {
        Do-Uninstall
    }

    if ($Sftp -and $EnableFTPS) {
        Write-FtpError "-Sftp and -EnableFTPS are mutually exclusive (SFTP already encrypts)."
        exit 1
    }

    if ($Sftp) {
        Write-Banner "SFTP Server Auto Installer v$ScriptVersion (OpenSSH - Windows)"
        Test-PreflightChecks
        Install-SftpServer
        Configure-SftpUser -UserName $FtpUser
        Configure-SftpFirewall
        Print-Summary
        exit 0
    }

    Write-Banner "FTP Server Auto Installer v$ScriptVersion (IIS FTP - Windows)"

    Test-PreflightChecks
    Install-IISFeatures

    if ($EnableFTPS) {
        Generate-FTPSCertificate
    }

    Configure-FTPSite
    Create-FTPUser
    Restart-FTPService
    Configure-Firewall
    Test-FTPConnection
    Print-Summary

    exit 0
}

Main
