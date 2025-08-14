# VPS Backup Recovery Guide

## Overview
This guide explains how to recover backups created by the VPS backup system, including both single-file and multi-part backups.

## Backup Types

### Single File Backups (< 60MB unencrypted)
- **File**: `backup-YYYY-MM-DD-HH-MM.tar.gz.encrypted`
- **Recovery**: Simple single-file decryption
- **Note**: Files under 60MB are not split (encrypted size will be ~80MB, safely under GitHub's 100MB limit)

### Multi-Part Backups (> 60MB unencrypted)
- **Files**: `backup-YYYY-MM-DD-HH-MM_part_aa.encrypted`, `backup-YYYY-MM-DD-HH-MM_part_ab.encrypted`, etc.
- **Recovery**: Multi-step process (decrypt → reassemble → extract)
- **Note**: Each part is max 60MB unencrypted (~80MB encrypted), staying within GitHub's 100MB file limit

## Recovery Process

### Step 1: Download Backup Files
```bash
# Clone your backup repository
git clone git@github.com:YOUR-USERNAME/vps-backups.git
cd vps-backups

# List available backups
ls -la *.encrypted
```

### Step 2: Single File Recovery
For single encrypted files:
```bash
# Decrypt the backup
python3 -c "
from modules.crypto_utils import decrypt_file
import os

# Set your encryption password
password = os.environ.get('BACKUP_ENCRYPTION_KEY') or input('Enter backup password: ')

# Decrypt the backup
success = decrypt_file('backup-YYYY-MM-DD-HH-MM.tar.gz.encrypted', 'backup.tar.gz', password)
if success:
    print('Decryption successful')
else:
    print('Decryption failed')
"

# Extract the backup
tar -xzf backup.tar.gz
```

### Step 3: Multi-Part Recovery
For multi-part encrypted backups:

#### 3.1: Decrypt All Parts
```bash
# Create a script to decrypt all parts
cat > decrypt_parts.py << 'EOF'
import os
import glob
from modules.crypto_utils import decrypt_file

# Get encryption password
password = os.environ.get('BACKUP_ENCRYPTION_KEY') or input('Enter backup password: ')

# Find all encrypted parts for a specific backup
backup_date = "YYYY-MM-DD-HH-MM"  # Replace with your backup date
encrypted_parts = sorted(glob.glob(f"backup-{backup_date}_part_*.encrypted"))

if not encrypted_parts:
    print(f"No encrypted parts found for backup {backup_date}")
    exit(1)

print(f"Found {len(encrypted_parts)} encrypted parts")

# Decrypt each part
decrypted_parts = []
for i, encrypted_part in enumerate(encrypted_parts, 1):
    decrypted_part = encrypted_part.replace('.encrypted', '')
    print(f"Decrypting part {i}/{len(encrypted_parts)}: {encrypted_part}")
    
    if decrypt_file(encrypted_part, decrypted_part, password):
        decrypted_parts.append(decrypted_part)
        print(f"  ✓ Decrypted: {decrypted_part}")
    else:
        print(f"  ✗ Failed to decrypt: {encrypted_part}")
        exit(1)

print(f"All {len(decrypted_parts)} parts decrypted successfully")
print("Decrypted parts:", decrypted_parts)
EOF

python3 decrypt_parts.py
```

#### 3.2: Reassemble the Archive
```bash
# Reassemble the split parts into original archive
backup_date="YYYY-MM-DD-HH-MM"  # Replace with your backup date
cat backup-${backup_date}_part_* > backup-${backup_date}.tar.gz

# Verify the reassembled archive
if tar -tzf backup-${backup_date}.tar.gz > /dev/null 2>&1; then
    echo "✓ Archive reassembly successful"
else
    echo "✗ Archive reassembly failed - corrupted archive"
    exit 1
fi
```

#### 3.3: Extract the Backup
```bash
# Extract the reassembled backup
tar -xzf backup-${backup_date}.tar.gz

# Clean up intermediate files
rm backup-${backup_date}_part_*
```

## Backup Structure

After extraction, you'll find:
```
backup/
├── docker/           # Docker volume backups
│   ├── volume1/      # Individual volume data
│   └── volume2/
├── home/             # Home directory backups
│   ├── .ssh/         # SSH keys
│   ├── .pm2/         # PM2 configurations
│   ├── .logs/        # Log files
│   └── .bashrc       # Shell configuration
└── system/           # System configuration
    └── system_config.json  # UFW, cron, packages
```

## Automated Recovery Script

Create an automated recovery script:

```bash
cat > recover_backup.sh << 'EOF'
#!/bin/bash

# VPS Backup Recovery Script
set -e

if [ $# -ne 1 ]; then
    echo "Usage: $0 <backup-date> (format: YYYY-MM-DD-HH-MM)"
    exit 1
fi

BACKUP_DATE="$1"
echo "Recovering backup: $BACKUP_DATE"

# Check for encryption password
if [ -z "$BACKUP_ENCRYPTION_KEY" ]; then
    echo "Error: BACKUP_ENCRYPTION_KEY environment variable not set"
    echo "Set it with: export BACKUP_ENCRYPTION_KEY='your-password'"
    exit 1
fi

# Check if single file or multi-part
if [ -f "backup-${BACKUP_DATE}.tar.gz.encrypted" ]; then
    echo "Single file backup detected"
    python3 -c "
from modules.crypto_utils import decrypt_file
import os
password = os.environ['BACKUP_ENCRYPTION_KEY']
success = decrypt_file('backup-${BACKUP_DATE}.tar.gz.encrypted', 'backup-${BACKUP_DATE}.tar.gz', password)
exit(0 if success else 1)
"
    echo "✓ Backup decrypted"
else
    # Multi-part backup
    PARTS=(backup-${BACKUP_DATE}_part_*.encrypted)
    if [ ${#PARTS[@]} -eq 0 ] || [ ! -f "${PARTS[0]}" ]; then
        echo "Error: No backup parts found for date $BACKUP_DATE"
        exit 1
    fi
    
    echo "Multi-part backup detected (${#PARTS[@]} parts)"
    
    # Decrypt all parts
    for part in "${PARTS[@]}"; do
        decrypted="${part%.encrypted}"
        echo "Decrypting: $part"
        python3 -c "
from modules.crypto_utils import decrypt_file
import os
password = os.environ['BACKUP_ENCRYPTION_KEY']
success = decrypt_file('$part', '$decrypted', password)
exit(0 if success else 1)
"
    done
    
    # Reassemble
    echo "Reassembling archive..."
    cat backup-${BACKUP_DATE}_part_* > backup-${BACKUP_DATE}.tar.gz
    
    # Clean up parts
    rm backup-${BACKUP_DATE}_part_*
fi

# Extract backup
echo "Extracting backup..."
tar -xzf backup-${BACKUP_DATE}.tar.gz

echo "✓ Backup recovery completed"
echo "Backup extracted to: ./backup/"
EOF

chmod +x recover_backup.sh
```

## Usage Examples

### Recover Latest Backup
```bash
# List backups and find the latest
ls -la *.encrypted | tail -1

# Recover specific backup
./recover_backup.sh 2024-01-15-14-30
```

### Verify Backup Integrity
```bash
# Check if archive is valid before extraction
tar -tzf backup-2024-01-15-14-30.tar.gz | head -10
```

## Troubleshooting

### Common Issues

1. **"Decryption failed"**
   - Verify BACKUP_ENCRYPTION_KEY is correct
   - Check if encrypted file is corrupted

2. **"Archive reassembly failed"**
   - Ensure all parts are downloaded
   - Verify part naming is consistent
   - Check disk space

3. **"Permission denied" during extraction**
   - Run with appropriate permissions
   - Extract to writable directory

### Emergency Recovery
If the crypto_utils module is not available:
```bash
# Manual decryption using system tools (if you have the salt/key)
# This requires understanding the encryption format
# Recommend using the proper crypto_utils module
```

## Security Notes

- **Keep encryption password secure** - backups are useless without it
- **Store password separately** from backup repository
- **Test recovery process** periodically to ensure it works
- **Verify backup integrity** after recovery

## Support

For issues with backup recovery:
1. Check this documentation
2. Verify all backup parts are present
3. Confirm encryption password is correct
4. Test with a known-good backup first