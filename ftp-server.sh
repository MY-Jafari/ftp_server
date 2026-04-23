#!/bin/bash

# ============================
#   Helper Function
# ============================
# This function checks the exit status of the last command.
# If the exit status is non-zero (indicating an error), it prints an error message
# and exits the script.
check_error() {
    if [ $? -ne 0 ]; then
        echo "ERROR: $1" >&2 
        echo "The script will now exit." >&2
        exit 1
    fi
}

echo "====================================================="
echo "        FTP Server Auto Installer (vsftpd - Ubuntu)"
echo "====================================================="

# Check for root permissions.
if [[ $EUID -ne 0 ]]; then
    echo "ERROR: This script must be run as root (sudo)." >&2
    exit 1
fi

echo "Updating package lists..."
apt update -y
check_error "Failed to update package lists. Check your internet connection."

echo "Installing vsftpd..."
apt install vsftpd -y
check_error "Failed to install vsftpd. Package manager error."

echo "Backing up original config file..."
cp /etc/vsftpd.conf /etc/vsftpd.conf.backup
check_error "Could not create backup of /etc/vsftpd.conf."

echo "Writing new configuration..."
# Using tee to write to the file and capture potential errors
cat <<EOF | tee /etc/vsftpd.conf >/dev/null
listen=YES
listen_ipv6=NO
anonymous_enable=NO
local_enable=YES
write_enable=YES
local_umask=022
dirmessage_enable=YES
use_localtime=YES
xferlog_enable=YES
connect_from_port_20=YES
chroot_local_user=YES
allow_writeable_chroot=YES
pam_service_name=vsftpd
user_sub_token=\$USER
local_root=/home/\$USER/ftp
pasv_enable=YES
pasv_min_port=30000
pasv_max_port=31000
EOF
# Check error specifically for the tee command writing to the file
check_error "Failed to write new vsftpd configuration."

echo "====================================================="
echo "             Create FTP User"
echo "-----------------------------------------------------"

# Prompt for FTP username with a loop for validation
while true; do
    read -p "Enter FTP username: " ftpuser
    if [[ -z "$ftpuser" ]]; then
        echo "Username cannot be empty. Please try again." >&2
    elif [[ "$ftpuser" =~ [^a-zA-Z0-9_] ]]; then
        # Basic check for invalid characters in username
        echo "Username contains invalid characters. Use only letters, numbers, and underscores." >&2
    else
        break # Exit loop if username is valid
    fi
done

echo "Checking if user '$ftpuser' already exists..."
if id "$ftpuser" &>/dev/null; then
    echo "User '$ftpuser' already exists. Using existing user."
else
    echo "Creating user '$ftpuser'..."
    # Using adduser with --disabled-password to avoid interactive password prompt if not needed
    # If you need password prompt, remove --disabled-password and handle it.
    # For simplicity here, we assume password will be set separately or handled by the system.
    adduser --gecos "" "$ftpuser"
    check_error "Failed to create user $ftpuser."
    echo "Please set a password for the new user '$ftpuser' using 'sudo passwd $ftpuser'."
fi

echo "Creating FTP directory structure for '$ftpuser'..."
FTP_USER_HOME="/home/$ftpuser"
FTP_BASE_DIR="$FTP_USER_HOME/ftp"
UPLOAD_DIR="$FTP_BASE_DIR/upload"

# Create directories
mkdir -p "$UPLOAD_DIR"
check_error "Failed to create FTP directories at $UPLOAD_DIR."

# Set ownership and permissions
echo "Setting ownership and permissions..."
chown -R "$ftpuser":"$ftpuser" "$FTP_BASE_DIR"
check_error "Failed to assign ownership of $FTP_BASE_DIR to $ftpuser."

# Remove write permission for others on the base FTP directory
chmod a-w "$FTP_BASE_DIR"
check_error "Failed to set write permissions for $FTP_BASE_DIR."

# Set base directory to be executable for traversal
chmod 755 "$FTP_BASE_DIR"
check_error "Failed to set execute permissions for $FTP_BASE_DIR."

echo "Restarting vsftpd service..."
systemctl restart vsftpd
check_error "Failed to restart vsftpd. Check the service logs with 'sudo systemctl status vsftpd'."

echo "Enabling vsftpd on system startup..."
systemctl enable vsftpd
check_error "Could not enable vsftpd to start automatically."

echo "Checking service status..."
if systemctl is-active --quiet vsftpd; then
    echo "vsftpd service is running."
else
    echo "ERROR: vsftpd service is not running after setup." >&2
    echo "Check the service status with: sudo systemctl status vsftpd" >&2
    exit 1
fi

# --- Firewall Configuration ---
echo "Configuring firewall (ufw)..."
if command -v ufw &>/dev/null; then
    echo "Opening FTP ports in ufw..."
    ufw allow 20/tcp comment 'FTP data port'
    ufw allow 21/tcp comment 'FTP control port'
    ufw allow 30000:31000/tcp comment 'FTP passive ports'
    # Reload ufw to apply changes if it's active
    if ufw status | grep -q 'Status: active'; then
        ufw reload
        check_error "Failed to reload ufw."
    else
        echo "ufw is inactive. Ports opened but not applied to active rules."
    fi
    check_error "Failed to configure firewall rules."
    echo "Firewall rules updated."
else
    echo "ufw command not found. Skipping firewall configuration."
    echo "Please ensure ports 20, 21, and 30000-31000 are open in your firewall if it's active."
fi
# --- End Firewall Configuration ---


echo "====================================================="
echo "         FTP Setup Completed Successfully!"
echo "-----------------------------------------------------"
SERVER_IP=$(hostname -I | awk '{print $1}') # Get the first IP address
echo "Server Information:"
echo "  • Server IP: $SERVER_IP"
echo "  • FTP Username: $ftpuser"
echo "  • FTP Root Directory: $FTP_BASE_DIR"
echo "  • FTP Upload Directory: $UPLOAD_DIR"
echo "====================================================="

exit 0
