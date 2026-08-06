#!/bin/bash
#
# ftp-server-linux.sh — FTP Server Auto Installer (vsftpd - Ubuntu)
# Version: 2.0
#
# Features:
#   • Interactive or fully non-interactive (CLI args) installation
#   • Optional FTPS (TLS/SSL) encryption with auto self-signed certificate
#   • Optional SFTP backend (OpenSSH internal-sftp, chrooted) instead of vsftpd
#   • Optional virtual users (PAM + Berkley DB) instead of system users
#   • Custom control port, passive port range, and IPv6 toggle
#   • The password is read from $FTP_SERVER_PASSWORD (or --password / prompt);
#     the GUI always passes it via the environment, never on the command line.
#   • Pre-flight checks (root, OS, port conflicts, disk space)
#   • Post-install connection test
#   • Dry-run mode to preview changes
#   • Uninstall mode to cleanly remove everything
#   • External config file (/etc/ftp-server.conf) for persistent defaults
#   • Enhanced logging with rotation hints
#
# Usage:
#   sudo ./ftp-server-linux.sh                              # interactive
#   sudo FTP_SERVER_PASSWORD='S3cr3t!' ./ftp-server-linux.sh --user bob --ftps
#   sudo ./ftp-server-linux.sh --user bob --sftp            # SFTP backend
#   sudo ./ftp-server-linux.sh --dry-run                    # preview only
#   sudo ./ftp-server-linux.sh --uninstall                  # remove everything
#   sudo ./ftp-server-linux.sh --help
#
#   --password 'x' is still accepted for direct CLI use, but it is visible in
#   ps/proc/cmdline and shell history — prefer FTP_SERVER_PASSWORD instead.
#

set -o pipefail

# ============================
#   Metadata & Defaults
# ============================
SCRIPT_NAME="ftp-server-linux.sh"
SCRIPT_VERSION="2.0"
CONF_FILE="/etc/ftp-server.conf"
VSFTPD_CONF="/etc/vsftpd.conf"
VSFTPD_BACKUP="/etc/vsftpd.conf.backup"
VSFTPD_CERT_DIR="/etc/ssl/private"
VSFTPD_CERT="$VSFTPD_CERT_DIR/vsftpd.pem"
VSFTPD_USERLIST="/etc/vsftpd.userlist"
PAM_VSFTPD_VIRT="/etc/pam.d/vsftpd.virtual"
DB_DIR="/etc/vsftpd"
DB_FILE="$DB_DIR/vusers.db"
SSHD_CONF="/etc/ssh/sshd_config"
SFTP_USERS_GROUP="sftpusers"
SFTP_HOME_BASE="/srv/sftp"

# Default configuration (can be overridden by /etc/ftp-server.conf or CLI args)
PASV_MIN_PORT=30000
PASV_MAX_PORT=31000
CONTROL_PORT=21
ENABLE_FTPS=false
ENABLE_SFTP=false
ENABLE_VIRTUAL_USERS=false
ENABLE_IPV6=false
FTPS_CERT_DAYS=3650
FTP_USER=""
FTP_PASSWORD=""
FTP_HOME_BASE="/home"
DRY_RUN=false
UNINSTALL=false
YES=false
LOG_FILE="/var/log/ftp-server-install.log"

# Load external config file if present (does not override CLI args)
if [[ -f "$CONF_FILE" ]]; then
    # shellcheck disable=SC1090
    source "$CONF_FILE" 2>/dev/null && echo "Loaded configuration from $CONF_FILE"
fi

# ============================
#   Logging Helpers
# ============================
log()    { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "$LOG_FILE" 2>/dev/null || echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*"; }
info()   { echo -e "  \033[1;34mℹ\033[0m  $*"; log "INFO: $*"; }
ok()     { echo -e "  \033[1;32m✓\033[0m  $*"; log "OK:   $*"; }
warn()   { echo -e "  \033[1;33m⚠\033[0m  $*"; log "WARN: $*"; }
error()  { echo -e "  \033[1;31m✗\033[0m $*" >&2; log "ERROR: $*"; }
banner() { echo -e "\n\033[1;36m=====================================================\033[0m"; echo -e "\033[1;36m $* \033[0m"; echo -e "\033[1;36m=====================================================\033[0m"; log "BANNER: $*"; }

# ============================
#   Core Helpers
# ============================
# Run a command unless we are in dry-run mode.
#
# Arguments are executed directly as an argv array ("${@}"), never through a
# shell string — user-controlled values (CN, usernames, ...) can therefore
# never be interpreted as shell syntax.
run() {
    if $DRY_RUN; then
        printf '  \033[1;35m[dry-run]\033[0m %s\n' "$*"
        log "DRY: $*"
    else
        "$@"
    fi
}

# Check the exit status of the last command (only meaningful when not dry-run).
check_error() {
    local exit_code=$?
    if ! $DRY_RUN && [[ $exit_code -ne 0 ]]; then
        error "$1"
        error "The script will now exit."
        exit 1
    fi
}

# Prompt user for a value with an optional default.
#   prompt_value "Prompt text" "default" -> echoes user input or default
# On EOF (closed/non-interactive stdin) the read fails, so we must NOT loop
# forever: return empty so the caller can bail out with a proper error.
prompt_value() {
    local prompt="$1"
    local default="${2:-}"
    local value
    if [[ -n "$default" ]]; then
        if ! read -r -p "$prompt [$default]: " value; then
            # No input available (EOF) — fall back to the default.
            echo "$default"
            return 0
        fi
        echo "${value:-$default}"
    else
        while true; do
            if ! read -r -p "$prompt: " value; then
                # stdin is closed / not interactive — cannot prompt forever.
                echo "ERROR: no input available for '$prompt' and none was " \
                     "provided as an argument (stdin is closed)." >&2
                return 1
            fi
            [[ -n "$value" ]] && break
            echo "Value cannot be empty. Please try again." >&2
        done
        echo "$value"
    fi
}

# Prompt for a required value; on EOF (closed/non-interactive stdin) print an
# error and exit — callers must never loop forever waiting for input that will
# never arrive (e.g. CI, piped stdin).
#
# IMPORTANT: this sets the PROMPT_RESULT global instead of echoing, so that
# `exit 1` actually terminates the whole script. If it were called inside a
# command substitution, the exit would only kill the subshell and the caller
# would continue with an empty value.
#   prompt_required "Prompt text"   -> sets $PROMPT_RESULT or exits 1
PROMPT_RESULT=""
prompt_required() {
    local prompt="$1"
    local value
    if ! value=$(prompt_value "$prompt" ""); then
        error "No input available for '$prompt' (stdin is closed). " \
              "Provide it via the command-line argument or run interactively."
        exit 1
    fi
    PROMPT_RESULT="$value"
}

# ============================
#   Argument Parsing
# ============================
print_help() {
    cat <<HELP
$SCRIPT_NAME v$SCRIPT_VERSION — FTP Server Auto Installer (vsftpd)

USAGE:
  sudo $SCRIPT_NAME [OPTIONS]

OPTIONS:
  -u, --user <name>          FTP username (system or virtual)
  -p, --password <pass>      FTP password (non-interactive; enables system user)
      --ftps                 Enable FTPS (TLS/SSL) with a self-signed certificate
      --virtual-users        Use virtual users (PAM + Berkeley DB) instead of system users
      --sftp                 Use SFTP (OpenSSH internal-sftp, chrooted) instead of vsftpd
      --control-port <port>  FTP control port (default: 21)
      --pasv-min <port>      Passive port range start (default: 30000)
      --pasv-max <port>      Passive port range end   (default: 31000)
      --ipv6                 Enable IPv6 listening
      --dry-run              Preview actions without making changes
      --uninstall            Remove vsftpd, config, certs, and users created
  -y, --yes                  Skip confirmation prompts (non-interactive)
      --config <file>        Path to an external config file (default: $CONF_FILE)
  -h, --help                 Show this help message

EXAMPLES:
  Interactive install:
      sudo $SCRIPT_NAME
  Non-interactive with FTPS (password via env var):
      sudo FTP_SERVER_PASSWORD='W0nderland!' $SCRIPT_NAME --user alice --ftps
  SFTP backend:
      sudo FTP_SERVER_PASSWORD='S3cr3t!' $SCRIPT_NAME --user bob --sftp
  Virtual users:
      sudo $SCRIPT_NAME --virtual-users --user bob --password 'Builder42' --ftps
  Preview only:
      sudo $SCRIPT_NAME --dry-run --user alice
  Remove everything:
      sudo $SCRIPT_NAME --uninstall

NOTES:
  - Without --user, the script prompts interactively for a username.
  - The password is taken from $FTP_SERVER_PASSWORD, then --password, then prompt.
    Prefer FTP_SERVER_PASSWORD: --password is visible in ps/proc and shell history.
  - External config defaults can be set in $CONF_FILE.
HELP
}

parse_args() {
    while [[ $# -gt 0 ]]; do
        case "$1" in
            -u|--user)            FTP_USER="$2"; shift 2 ;;
            -p|--password)        FTP_PASSWORD="$2"; shift 2 ;;
            --ftps)               ENABLE_FTPS=true; shift ;;
            --virtual-users)      ENABLE_VIRTUAL_USERS=true; shift ;;
            --sftp)               ENABLE_SFTP=true; shift ;;
            --control-port)       CONTROL_PORT="$2"; shift 2 ;;
            --pasv-min)           PASV_MIN_PORT="$2"; shift 2 ;;
            --pasv-max)           PASV_MAX_PORT="$2"; shift 2 ;;
            --ipv6)               ENABLE_IPV6=true; shift ;;
            --dry-run)            DRY_RUN=true; shift ;;
            --uninstall)          UNINSTALL=true; shift ;;
            -y|--yes)             YES=true; shift ;;
            --config)             CONF_FILE="$2"; [[ -f "$CONF_FILE" ]] && source "$CONF_FILE"; shift 2 ;;
            -h|--help)            print_help; exit 0 ;;
            *)                    error "Unknown argument: $1"; print_help; exit 1 ;;
        esac
    done

    # Validate passive range
    if [[ "$PASV_MIN_PORT" -gt "$PASV_MAX_PORT" ]]; then
        error "Passive port range invalid: min ($PASV_MIN_PORT) > max ($PASV_MAX_PORT)."
        exit 1
    fi

    # SFTP uses real system users with a chroot; virtual users / FTPS do not apply.
    if $ENABLE_SFTP && $ENABLE_VIRTUAL_USERS; then
        error "--sftp and --virtual-users are mutually exclusive."
        exit 1
    fi
    if $ENABLE_SFTP && $ENABLE_FTPS; then
        error "--sftp and --ftps are mutually exclusive (SFTP already encrypts)."
        exit 1
    fi

    # Password: env var (safe) -> --password (legacy, visible in ps) -> prompt.
    FTP_PASSWORD="${FTP_PASSWORD:-$FTP_SERVER_PASSWORD}"
}

# ============================
#   Pre-flight Checks
# ============================
preflight_checks() {
    banner "Pre-flight Checks"

    # Root check
    if [[ $EUID -ne 0 ]]; then
        error "This script must be run as root (sudo)."
        exit 1
    fi
    ok "Running as root."

    # Dry-run banner
    if $DRY_RUN; then
        warn "DRY-RUN MODE: no changes will be made to the system."
    fi

    # OS check (best-effort, Ubuntu/Debian)
    if [[ -f /etc/os-release ]]; then
        # shellcheck disable=SC1091
        . /etc/os-release
        info "Detected OS: $PRETTY_NAME"
        if [[ "$ID" != "ubuntu" && "$ID" != "debian" ]]; then
            warn "This script targets Ubuntu/Debian. Detected '$ID' — continue at your own risk."
        fi
    else
        warn "Could not detect OS (/etc/os-release missing). Assuming Ubuntu/Debian."
    fi

    # Disk space check (need at least 200 MB free on root partition)
    local free_mb
    free_mb=$(df -m / | awk 'NR==2 {print $4}')
    if [[ "$free_mb" -lt 200 ]]; then
        error "Insufficient disk space: ${free_mb} MB free (need at least 200 MB)."
        exit 1
    fi
    ok "Disk space OK (${free_mb} MB free)."

    # Port conflict check (control port; irrelevant for the SFTP backend)
    if ! $ENABLE_SFTP && command -v ss &>/dev/null; then
        if ss -tlnp | awk '{print $4}' | grep -q ":${CONTROL_PORT}\$"; then
            warn "Port ${CONTROL_PORT} appears to be in use already. vsftpd may fail to bind."
        else
            ok "Control port ${CONTROL_PORT} is free."
        fi
    elif ! $ENABLE_SFTP; then
        warn "'ss' not found; skipping port conflict check."
    fi
}

# ============================
#   Package Installation
# ============================
install_packages() {
    banner "Installing Packages"

    info "Updating package lists..."
    run apt update -y
    check_error "Failed to update package lists. Check your internet connection."

    local -a pkgs=(vsftpd)
    if $ENABLE_FTPS; then
        pkgs+=(openssl)
    fi
    if $ENABLE_VIRTUAL_USERS; then
        pkgs+=(libdb-dev db-util)
    fi
    if $ENABLE_SFTP; then
        pkgs=(openssh-server)
    fi
    info "Installing: ${pkgs[*]}"
    run apt install -y "${pkgs[@]}"
    check_error "Failed to install packages (${pkgs[*]})."
    ok "Packages installed."
}

# ============================
#   Backup Configuration
# ============================
backup_config() {
    banner "Backing Up Configuration"

    if [[ ! -f "$VSFTPD_BACKUP" ]]; then
        info "Creating first-time backup of $VSFTPD_CONF ..."
        run cp "$VSFTPD_CONF" "$VSFTPD_BACKUP"
        check_error "Could not create backup of $VSFTPD_CONF."
        ok "Backup created at $VSFTPD_BACKUP."
    else
        ok "Backup already exists at $VSFTPD_BACKUP — preserving the original config."
    fi
}

# ============================
#   FTPS Certificate Generation
# ============================
generate_cert() {
    if ! $ENABLE_FTPS; then
        return
    fi
    banner "Generating FTPS Certificate"

    run mkdir -p "$VSFTPD_CERT_DIR"
    check_error "Could not create certificate directory $VSFTPD_CERT_DIR."

    if [[ -f "$VSFTPD_CERT" ]] && ! $DRY_RUN; then
        ok "Certificate already exists at $VSFTPD_CERT — keeping it."
        return
    fi

    local cn
    cn=$(prompt_value "Enter certificate Common Name (CN)" "$(hostname -f 2>/dev/null || echo 'ftp.local')")
    if [[ -z "$cn" ]]; then
        error "Could not determine a certificate Common Name (CN) — " \
              "no input available (stdin is closed)."
        exit 1
    fi
    info "Generating self-signed certificate (valid ${FTPS_CERT_DAYS} days) for CN=$cn ..."
    run openssl req -x509 -nodes -days "$FTPS_CERT_DAYS" -newkey rsa:2048 \
        -keyout "$VSFTPD_CERT" -out "$VSFTPD_CERT" \
        -subj "/CN=$cn" 2>/dev/null
    check_error "Failed to generate TLS certificate."
    run chmod 600 "$VSFTPD_CERT"
    ok "Certificate generated at $VSFTPD_CERT."
}

# ============================
#   Write vsftpd Configuration
# ============================
write_config() {
    banner "Writing vsftpd Configuration"

    info "Writing to $VSFTPD_CONF ..."

    # Build optional directives conditionally
    local ftps_block=""
    if $ENABLE_FTPS; then
        ftps_block="ssl_enable=YES
allow_anon_ssl=NO
force_local_data_ssl=YES
force_local_logins_ssl=YES
ssl_tlsv1_2=YES
ssl_tlsv1_3=YES
require_ssl_reuse=NO
rsa_cert_file=$VSFTPD_CERT
rsa_private_key_file=$VSFTPD_CERT"
    fi

    local virtual_block=""
    if $ENABLE_VIRTUAL_USERS; then
        virtual_block="guest_enable=YES
guest_username=ftp
virtual_use_local_privs=YES
user_config_dir=/etc/vsftpd_user_conf"
    fi

    local listen_ipv6="NO"
    $ENABLE_IPV6 && listen_ipv6="YES"
    # When IPv6 is enabled, vsftpd requires listen=NO (dual stack handled by v6 socket)
    local listen_val="YES"
    $ENABLE_IPV6 && listen_val="NO"

    if $DRY_RUN; then
        printf '  \033[1;35m[dry-run]\033[0m %s\n' \
            "Write generated vsftpd configuration to $VSFTPD_CONF"
        log "DRY: write config $VSFTPD_CONF"
    else
    # heredoc unquoted so variables expand; \$USER stays literal for vsftpd
    cat <<EOF | tee "$VSFTPD_CONF" >/dev/null
# Generated by $SCRIPT_NAME v$SCRIPT_VERSION on $(date 2>/dev/null || echo 'unknown')
listen=$listen_val
listen_ipv6=$listen_ipv6
anonymous_enable=NO
local_enable=YES
write_enable=YES
local_umask=022
dirmessage_enable=YES
use_localtime=YES
xferlog_enable=YES
xferlog_std_format=YES
xferlog_file=/var/log/vsftpd.log
log_ftp_protocol=YES
connect_from_port_20=YES
chroot_local_user=YES
allow_writeable_chroot=YES
secure_chroot_dir=/var/run/vsftpd/empty
pam_service_name=vsftpd
userlist_enable=YES
userlist_file=$VSFTPD_USERLIST
userlist_deny=NO
user_sub_token=\$USER
local_root=$FTP_HOME_BASE/\$USER/ftp
pasv_enable=YES
pasv_min_port=$PASV_MIN_PORT
pasv_max_port=$PASV_MAX_PORT
$ftps_block
$virtual_block
EOF
    fi
    check_error "Failed to write new vsftpd configuration."
    ok "Configuration written."
}

# ============================
#   User Management — System Users
# ============================
create_system_user() {
    banner "Creating FTP System User"

    # Prompt for username if not provided
    if [[ -z "$FTP_USER" ]]; then
        prompt_required "Enter FTP username"
        FTP_USER="$PROMPT_RESULT"
        while [[ "$FTP_USER" =~ [^a-zA-Z0-9_] ]]; do
            echo "Username contains invalid characters. Use only letters, numbers, and underscores." >&2
            prompt_required "Enter FTP username"
            FTP_USER="$PROMPT_RESULT"
        done
    fi

    # Validate username format
    if [[ "$FTP_USER" =~ [^a-zA-Z0-9_] ]]; then
        error "Invalid username '$FTP_USER'. Use only letters, numbers, and underscores."
        exit 1
    fi

    info "Checking if user '$FTP_USER' already exists..."
    if id "$FTP_USER" &>/dev/null; then
        ok "User '$FTP_USER' already exists. Using existing user."
    else
        info "Creating user '$FTP_USER'..."
        if [[ -n "$FTP_PASSWORD" ]]; then
            # Non-interactive creation
            run adduser --gecos "" --disabled-password "$FTP_USER"
            check_error "Failed to create user $FTP_USER."
            # Set the password safely (printf passes it as an argument, so
            # special characters in the password cannot break the command).
            if $DRY_RUN; then
                run printf '%s' "$FTP_USER:$FTP_PASSWORD" "| chpasswd"
            else
                printf '%s' "$FTP_USER:$FTP_PASSWORD" | chpasswd
            fi
            check_error "Failed to set password for $FTP_USER."
            ok "User '$FTP_USER' created with provided password."
        else
            # Interactive: adduser prompts for password twice
            run adduser --gecos "" "$FTP_USER"
            check_error "Failed to create user $FTP_USER."
            ok "User '$FTP_USER' created. Use the password you just entered."
        fi
    fi

    # Add to vsftpd userlist (allowlist since userlist_deny=NO)
    if ! $DRY_RUN; then
        if ! grep -qx "$FTP_USER" "$VSFTPD_USERLIST" 2>/dev/null; then
            echo "$FTP_USER" >> "$VSFTPD_USERLIST"
        fi
    else
        run echo "$FTP_USER" ">> $VSFTPD_USERLIST"
    fi

    setup_directories "$FTP_USER"
}

# ============================
#   User Management — Virtual Users
# ============================
create_virtual_user() {
    banner "Creating FTP Virtual User"

    # Ensure ftp system account exists (guest mapping target)
    if ! id "ftp" &>/dev/null; then
        info "Creating system 'ftp' account for virtual-user guest mapping..."
        run adduser --gecos "" --disabled-password --no-create-home ftp
        check_error "Failed to create 'ftp' guest account."
    fi

    # Prompt for virtual username
    if [[ -z "$FTP_USER" ]]; then
        prompt_required "Enter virtual FTP username"
        FTP_USER="$PROMPT_RESULT"
        while [[ -z "$FTP_USER" || "$FTP_USER" =~ [^a-zA-Z0-9_] ]]; do
            echo "Invalid username. Use only letters, numbers, underscores." >&2
            prompt_required "Enter virtual FTP username"
            FTP_USER="$PROMPT_RESULT"
        done
    fi

    # Prompt for password
    if [[ -z "$FTP_PASSWORD" ]]; then
        while true; do
            # EOF (closed/non-interactive stdin) must abort, never loop forever.
            if ! read -r -s -p "Enter password for '$FTP_USER': " FTP_PASSWORD; then
                echo >&2
                error "No password input available (stdin is closed). " \
                      "Set FTP_SERVER_PASSWORD or use --password."
                exit 1
            fi
            echo
            if ! read -r -s -p "Confirm password: " confirm; then
                echo >&2
                error "No password input available (stdin is closed). " \
                      "Set FTP_SERVER_PASSWORD or use --password."
                exit 1
            fi
            echo
            if [[ "$FTP_PASSWORD" == "$confirm" && -n "$FTP_PASSWORD" ]]; then
                break
            fi
            echo "Passwords do not match or are empty. Try again." >&2
        done
    fi

    # Create DB directory
    run mkdir -p "$DB_DIR"

    # Write the plaintext username/password pairs to a temp file, then load into a Berkeley DB.
    # The key format vsftpd expects: username as key, password as value.
    if ! $DRY_RUN; then
        local tmpcred
        tmpcred=$(mktemp)
        # Preserve existing users if the DB already exists
        if [[ -f "$DB_FILE" ]]; then
            db_dump -p "$DB_FILE" 2>/dev/null | awk '/^ data/ {getline; print}' > "$tmpcred.cred" 2>/dev/null || true
        fi
        printf '%s\n%s\n' "$FTP_USER" "$FTP_PASSWORD" > "$tmpcred"
        db_load -T -t hash -f "$tmpcred" "$DB_FILE"
        rm -f "$tmpcred"
        chmod 600 "$DB_FILE"
    else
        run db_load -T -t hash /path/to/creds "$DB_FILE"
    fi

    # Configure PAM for virtual users
    if ! $DRY_RUN; then
        cat > "$PAM_VSFTPD_VIRT" <<PAM
auth required pam_userdb.so db=$DB_DIR/vusers
account required pam_userdb.so db=$DB_DIR/vusers
PAM
        chmod 644 "$PAM_VSFTPD_VIRT"
    else
        run echo "write PAM file $PAM_VSFTPD_VIRT"
    fi

    # Point vsftpd at the virtual-user PAM service
    if ! $DRY_RUN; then
        sed -i "s/^pam_service_name=.*/pam_service_name=vsftpd.virtual/" "$VSFTPD_CONF"
    fi

    ok "Virtual user '$FTP_USER' created."
    setup_directories "ftp"
}

# ============================
#   Directory & Permissions Setup
# ============================
setup_directories() {
    local user="$1"
    banner "Setting Up Directories for '$user'"

    local user_home="$FTP_HOME_BASE/$user"
    local ftp_base="$user_home/ftp"
    local upload_dir="$ftp_base/upload"

    run mkdir -p "$upload_dir"
    check_error "Failed to create FTP directories at $upload_dir."

    info "Setting ownership and permissions..."
    run chown -R "$user:$user" "$ftp_base"
    check_error "Failed to assign ownership of $ftp_base to $user."

    # Base dir read-only (555): chroot-safe, forces uploads into upload/
    run chmod 555 "$ftp_base"
    check_error "Failed to set permissions for $ftp_base."

    # Upload dir writable by the owner only (750): other system users cannot
    # list or read uploaded files. 750 (not 755) keeps the group able to
    # cooperate while locking everyone else out.
    run chmod 750 "$upload_dir"
    check_error "Failed to set permissions for $upload_dir."

    ok "Directory structure ready:"
    info "  Root:    $ftp_base  (555)"
    info "  Upload:  $upload_dir (750)"
}

# ============================
#   SFTP Backend (OpenSSH internal-sftp, chrooted)
# ============================
# Dedicated, chrooted SFTP-only accounts: user is jailed in
# $SFTP_HOME_BASE/<user>, can only use the sftp subsystem (no shell/port
# forwarding), and the upload/ directory is the only writable spot.

create_sftp_group() {
    if ! getent group "$SFTP_USERS_GROUP" >/dev/null 2>&1; then
        info "Creating sftp-only group '$SFTP_USERS_GROUP'..."
        run groupadd "$SFTP_USERS_GROUP"
        check_error "Failed to create group $SFTP_USERS_GROUP."
    else
        ok "Group '$SFTP_USERS_GROUP' already exists."
    fi
}

configure_sftp() {
    banner "Configuring SFTP (OpenSSH internal-sftp)"

    create_sftp_group

    # Prompt for / validate the username (same rules as FTP users).
    if [[ -z "$FTP_USER" ]]; then
        prompt_required "Enter SFTP username"
        FTP_USER="$PROMPT_RESULT"
        while [[ "$FTP_USER" =~ [^a-zA-Z0-9_] ]]; do
            echo "Username contains invalid characters. Use only letters, numbers, and underscores." >&2
            prompt_required "Enter SFTP username"
            FTP_USER="$PROMPT_RESULT"
        done
    fi
    if [[ "$FTP_USER" =~ [^a-zA-Z0-9_] ]]; then
        error "Invalid username '$FTP_USER'. Use only letters, numbers, and underscores."
        exit 1
    fi
    if [[ -z "$FTP_PASSWORD" ]]; then
        error "SFTP install needs a password — set FTP_SERVER_PASSWORD or use --password."
        exit 1
    fi

    # Chroot root must be root-owned and NOT writable by the jailed user.
    local user_home="$SFTP_HOME_BASE/$FTP_USER"
    local upload_dir="$user_home/upload"

    run mkdir -p "$upload_dir"
    check_error "Failed to create SFTP directories at $upload_dir."
    run chown -R root:root "$user_home"
    run chmod 755 "$SFTP_HOME_BASE"
    run chmod 750 "$user_home"
    check_error "Failed to set SFTP directory permissions."

    # Create the user (or add an existing one to the sftp group).
    if ! id "$FTP_USER" &>/dev/null; then
        info "Creating user '$FTP_USER'..."
        run useradd --home-dir "$user_home" --shell /usr/sbin/nologin \
            --gid "$SFTP_USERS_GROUP" --no-create-home "$FTP_USER"
        check_error "Failed to create user $FTP_USER."
        if $DRY_RUN; then
            run printf '%s' "$FTP_USER:$FTP_PASSWORD" "| chpasswd"
        else
            printf '%s' "$FTP_USER:$FTP_PASSWORD" | chpasswd
        fi
        check_error "Failed to set password for $FTP_USER."
        ok "User '$FTP_USER' created with provided password."
    else
        ok "User '$FTP_USER' already exists — adding to '$SFTP_USERS_GROUP'."
        run usermod -aG "$SFTP_USERS_GROUP" "$FTP_USER"
    fi

    # Upload dir ownership must happen AFTER the user exists (chown cannot
    # resolve a name that is not yet in /etc/passwd).
    run chown "$FTP_USER:$SFTP_USERS_GROUP" "$upload_dir"
    run chmod 770 "$upload_dir"
    check_error "Failed to set upload permissions for $upload_dir."

    # Append a per-user Match block to sshd_config (idempotent, anchored by a
    # marker comment so uninstall can remove exactly these lines).
    if ! $DRY_RUN; then
        if grep -q "# Managed by $SCRIPT_NAME for $FTP_USER" "$SSHD_CONF" 2>/dev/null; then
            ok "sshd_config already has a block for '$FTP_USER'."
        else
            cat >> "$SSHD_CONF" <<EOF

# Managed by $SCRIPT_NAME for $FTP_USER
Match User $FTP_USER
    ChrootDirectory $user_home
    ForceCommand internal-sftp
    PasswordAuthentication yes
    AllowTcpForwarding no
    X11Forwarding no
# End of managed block for $FTP_USER
EOF
            ok "sshd_config updated for '$FTP_USER'."
        fi
    else
        run echo "Append sshd_config Match block for $FTP_USER (ChrootDirectory $user_home, internal-sftp)"
    fi

    # Validate config and restart sshd (never restart on a broken config).
    if ! $DRY_RUN; then
        if command -v sshd >/dev/null 2>&1 && ! sshd -t 2>/dev/null; then
            error "sshd_config validation failed — refusing to restart sshd."
            exit 1
        fi
        systemctl restart ssh 2>/dev/null || systemctl restart sshd 2>/dev/null
        check_error "Failed to restart sshd."
        systemctl enable ssh 2>/dev/null || systemctl enable sshd 2>/dev/null
        ok "sshd restarted and enabled."
    fi

    ok "SFTP user '$FTP_USER' ready — connect with: sftp $FTP_USER@<server-ip>"
}

configure_sftp_firewall() {
    banner "Configuring Firewall for SFTP (ufw)"
    if command -v ufw &>/dev/null; then
        run ufw allow 22/tcp comment 'SFTP (OpenSSH)'
    else
        warn "ufw not found — ensure TCP 22 is open for SFTP."
    fi
}

# ============================
#   Service Management
# ============================
restart_service() {
    banner "Restarting & Enabling vsftpd"

    run systemctl restart vsftpd
    check_error "Failed to restart vsftpd. Check: sudo systemctl status vsftpd"

    run systemctl enable vsftpd
    check_error "Could not enable vsftpd to start automatically."

    if ! $DRY_RUN; then
        if systemctl is-active --quiet vsftpd; then
            ok "vsftpd service is running."
        else
            error "vsftpd service is not running after setup."
            error "Check: sudo systemctl status vsftpd"
            exit 1
        fi
    fi
}

# ============================
#   Firewall Configuration
# ============================
configure_firewall() {
    banner "Configuring Firewall (ufw)"

    if ! command -v ufw &>/dev/null; then
        warn "ufw not found. Ensure ports are open manually:"
        warn "  - TCP ${CONTROL_PORT} (control)"
        warn "  - TCP 20 (data)"
        warn "  - TCP ${PASV_MIN_PORT}-${PASV_MAX_PORT} (passive)"
        return
    fi

    info "Opening FTP ports in ufw..."
    run ufw allow "${CONTROL_PORT}/tcp" comment 'FTP control port'
    run ufw allow 20/tcp comment 'FTP data port'
    run ufw allow "${PASV_MIN_PORT}:${PASV_MAX_PORT}/tcp" comment 'FTP passive ports'

    if ! $DRY_RUN; then
        if ufw status | grep -q 'Status: active'; then
            ufw reload
            check_error "Failed to reload ufw."
            ok "Firewall rules applied (ufw reloaded)."
        else
            warn "ufw is inactive. Ports opened but not applied to active rules."
            warn "Enable with: sudo ufw enable"
        fi
    fi
}

# ============================
#   Connection Test
# ============================
test_connection() {
    if $DRY_RUN; then
        info "Skipping connection test in dry-run mode."
        return
    fi
    banner "Connection Test"

    if ! command -v ftp &>/dev/null; then
        warn "'ftp' client not installed; skipping automated connection test."
        warn "You can test manually with: ftp <server-ip>"
        return
    fi

    local server_ip
    server_ip=$(hostname -I | awk '{print $1}')
    info "Testing anonymous/listing connection to $server_ip:${CONTROL_PORT} ..."

    # We only verify the control connection responds; a full auth test would
    # echo the password into ftp, which we avoid for security.
    if timeout 10 bash -c "exec 3<>/dev/tcp/${server_ip}/${CONTROL_PORT}" 2>/dev/null; then
        ok "Control connection to $server_ip:${CONTROL_PORT} succeeded."
        exec 3>&- 3<&-
    else
        warn "Could not establish a TCP connection to ${CONTROL_PORT}. Check firewall/service."
    fi
}

# ============================
#   Summary
# ============================
print_summary() {
    banner "FTP Setup Completed Successfully!"

    local server_ip
    server_ip=$(hostname -I | awk '{print $1}')

    echo "Server Information:"
    echo "  • Server IP:          $server_ip"
    if $ENABLE_SFTP; then
        echo "  • Protocol:           SFTP (OpenSSH internal-sftp, chrooted)"
        echo "  • SFTP Port:          22 (tcp)"
        echo "  • SFTP Home:          $SFTP_HOME_BASE/$FTP_USER (chroot)"
    else
        echo "  • Control Port:       ${CONTROL_PORT}"
        echo "  • User Type:          $(${ENABLE_VIRTUAL_USERS} && echo 'Virtual (PAM+DB)' || echo 'System')"
        echo "  • FTPS (TLS/SSL):     $(${ENABLE_FTPS} && echo 'Enabled' || echo 'Disabled')"
        echo "  • IPv6:               $(${ENABLE_IPV6} && echo 'Enabled' || echo 'Disabled')"
        echo "  • Passive Port Range: ${PASV_MIN_PORT}-${PASV_MAX_PORT}"
    fi
    echo ""
    echo "  Log file: $LOG_FILE"
}

# ============================
#   Uninstall
# ============================
do_uninstall() {
    banner "Uninstalling FTP Server"

    if $DRY_RUN; then
        warn "Dry-run mode cannot preview uninstall safely."
        warn "Remove --dry-run and run: sudo $SCRIPT_NAME --uninstall"
        exit 0
    fi

    if [[ $EUID -ne 0 ]]; then
        error "Uninstall must be run as root (sudo)."
        exit 1
    fi

    if $YES; then
        info "Skipping confirmation (--yes)."
    else
        read -r -p "This will remove vsftpd, config, certs, and virtual-user DB. Continue? (y/N): " confirm
        [[ "$confirm" =~ ^[Yy] ]] || { info "Uninstall cancelled."; exit 0; }
    fi

    info "Stopping and disabling vsftpd service..."
    systemctl stop vsftpd 2>/dev/null
    systemctl disable vsftpd 2>/dev/null

    info "Removing packages..."
    apt purge -y vsftpd 2>/dev/null
    apt autoremove -y 2>/dev/null

    info "Removing configuration and certificates..."
    rm -f "$VSFTPD_CONF" "$VSFTPD_BACKUP" "$VSFTPD_CERT" "$VSFTPD_USERLIST" "$PAM_VSFTPD_VIRT" "$DB_FILE"
    rm -rf /etc/vsftpd_user_conf 2>/dev/null

    info "Removing firewall rules (best-effort)..."
    ufw delete allow "${CONTROL_PORT}"/tcp 2>/dev/null
    ufw delete allow 20/tcp 2>/dev/null
    ufw delete allow "${PASV_MIN_PORT}:${PASV_MAX_PORT}"/tcp 2>/dev/null

    # Remove any managed sshd_config block (best-effort, marker-anchored).
    if [[ -f "$SSHD_CONF" ]] && grep -q "# Managed by $SCRIPT_NAME" "$SSHD_CONF" 2>/dev/null; then
        info "Removing managed SFTP blocks from $SSHD_CONF ..."
        sed -i "/^# Managed by $SCRIPT_NAME for /,/^# End of managed block for /d" "$SSHD_CONF" 2>/dev/null
        if command -v sshd >/dev/null 2>&1 && ! sshd -t 2>/dev/null; then
            warn "sshd_config invalid after cleanup — review $SSHD_CONF manually."
        else
            systemctl restart ssh 2>/dev/null || systemctl restart sshd 2>/dev/null
        fi
    fi
    ufw delete allow 22/tcp 2>/dev/null

    warn "System users, group 'sftpusers', and /home + $SFTP_HOME_BASE were NOT removed."
    warn "Remove them manually if needed: sudo deluser <username> --remove-home"

    ok "Uninstall complete."
    exit 0
}

# ============================
#   Main
# ============================
main() {
    parse_args "$@"

    # Initialize log file
    if ! $DRY_RUN; then
        : > "$LOG_FILE" 2>/dev/null || LOG_FILE="/tmp/ftp-server-install.log"
        echo "$SCRIPT_NAME v$SCRIPT_VERSION — started $(date 2>/dev/null || echo 'now')" > "$LOG_FILE"
    fi

    if $UNINSTALL; then
        do_uninstall
    fi

    if $ENABLE_SFTP; then
        banner "SFTP Server Auto Installer v$SCRIPT_VERSION (OpenSSH - Ubuntu)"
    else
        banner "FTP Server Auto Installer v$SCRIPT_VERSION (vsftpd - Ubuntu)"
    fi

    preflight_checks
    install_packages

    if $ENABLE_SFTP; then
        configure_sftp
        configure_sftp_firewall
        print_summary
        exit 0
    fi

    backup_config

    if $ENABLE_FTPS; then
        generate_cert
    fi

    write_config

    if $ENABLE_VIRTUAL_USERS; then
        create_virtual_user
    else
        create_system_user
    fi

    restart_service
    configure_firewall
    test_connection
    print_summary

    exit 0
}

main "$@"
